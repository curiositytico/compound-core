#!/usr/bin/env python3
"""Bi-Directional Tier-1 Alignment & Model-Freshness Verifier (`just verify-alignment`).

Closes BOTH halves of Human-AI alignment mechanically at 0 LLM tokens:

Direction B (Commodity -> Model Freshness — ALWAYS enforced in `just check`):
  1. STALE_HTML      : Every `docs/**/*.map.json` / `docs/reviews/*.review.json` matches its compiled `.html` SHA-256.
  2. STALE_XRAY      : Live `build_xray.py` scan fingerprint matches `docs/harness-xray.html` revision.
  3. UNMAPPED_MODULE : Every real top-level code/module directory with tracked files appears in `docs/architecture.*`.
  4. BROKEN_LINK     : Every relative `.html` href in maps/reviews resolves to an existing file on disk.
  5. ORPHAN_BADGE    : Every `?` question and `!` keystone is attached to an episode or card (no ghost pendings).

Direction A (Model -> Commodity Gate — enforced in `--strict` and `--spec <spec.md>`):
  6. UNRESOLVED_ALIGNMENT : Blocks if `?` decisions or `!` keystones are unresolved in `docs/alignment/*.state.json`.
  7. UNADDRESSED_FEEDBACK : Blocks if active (current-round) Pins or Sketch Shapes remain unaddressed.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

PAYLOAD_RE = re.compile(r"const INJECTED_PAYLOAD = (\{.*?\});\s*\n", re.DOTALL)
TRACKED_MODULE_DIRS = ("crates", "src", "web", "scripts", "engine", "skills", "guards", "templates", "adapters", "tests", "visual-inspector")


def load_module(path: Path, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"✗ Unable to load module {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_core_root(repo: Path, explicit_core: Path | None) -> Path:
    candidates = []
    if explicit_core:
        candidates.append(explicit_core.resolve())
    candidates.append(Path(__file__).resolve().parent.parent)
    candidates.append(repo / ".agents/core-tools")
    for c in candidates:
        if (c / "engine/feynman-map-engine.html").exists():
            return c
    raise SystemExit("✗ Cannot locate feynman-map-engine.html. Run `just sync-core` or pass --core.")


def extract_payload(html_path: Path) -> dict | None:
    if not html_path.exists():
        return None
    try:
        m = PAYLOAD_RE.search(html_path.read_text(encoding="utf-8", errors="replace"))
        if not m:
            return None
        return json.loads(m.group(1).replace("<\\/", "</"))
    except Exception:  # noqa: BLE001
        return None


def compute_source_sha(map_data: dict, engine_bytes: bytes) -> str:
    canonical = json.dumps(map_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    h = hashlib.sha256()
    h.update(canonical)
    h.update(b"\n--ENGINE--\n")
    h.update(engine_bytes)
    return h.hexdigest()[:16]


def load_alignment_state(repo: Path, map_id: str) -> dict | None:
    safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", map_id).strip("-") or "map"
    p = repo / "docs/alignment" / f"{safe_id}.state.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def check_orphan_badges(map_data: dict, source_label: str, findings: list[dict]) -> None:
    attached_q: set[str] = set()
    attached_k: set[str] = set()
    for ep in map_data.get("episodes") or []:
        if ep.get("questionId"):
            attached_q.add(ep["questionId"])
        if ep.get("keystoneId"):
            attached_k.add(ep["keystoneId"])
    for view in (map_data.get("views") or {}).values():
        for card in view.get("cards") or []:
            if card.get("questionId"):
                attached_q.add(card["questionId"])
            if card.get("keystoneId"):
                attached_k.add(card["keystoneId"])

    for qid in (map_data.get("questions") or {}):
        if qid not in attached_q:
            findings.append({
                "code": "ORPHAN_BADGE",
                "file": source_label,
                "detail": f"Question `{qid}` is not attached to any episode or card (`questionId`).",
            })
    for kid in (map_data.get("keystones") or {}):
        if kid not in attached_k:
            findings.append({
                "code": "ORPHAN_BADGE",
                "file": source_label,
                "detail": f"Keystone `{kid}` is not attached to any episode or card (`keystoneId`).",
            })


def check_links(map_data: dict, base_dir: Path, source_label: str, findings: list[dict]) -> None:
    hrefs: list[str] = []
    for lm in map_data.get("linkedMaps") or []:
        if lm.get("href"):
            hrefs.append(lm["href"])
    for view in (map_data.get("views") or {}).values():
        for card in view.get("cards") or []:
            if card.get("href"):
                hrefs.append(card["href"])
    for h in (map_data.get("history") or {}).values():
        if h.get("diffHref"):
            hrefs.append(h["diffHref"])
    for href in hrefs:
        clean = href.split("?")[0].split("#")[0].strip()
        if not clean or clean.startswith(("http://", "https://", "/")):
            continue
        resolved = (base_dir / clean).resolve()
        if not resolved.exists():
            findings.append({
                "code": "BROKEN_LINK",
                "file": source_label,
                "detail": f"Linked map href `{href}` does not exist on disk ({resolved}).",
            })


def check_strict_alignment(repo: Path, map_data: dict, source_label: str, findings: list[dict]) -> None:
    map_id = str(map_data.get("mapId") or "")
    qs = map_data.get("questions") or {}
    ks = map_data.get("keystones") or {}
    rev_key = f"{int(map_data.get('round') or 1)}:{map_data.get('revision') or ''}"

    state = load_alignment_state(repo, map_id)
    if state is None:
        if qs or ks:
            findings.append({
                "code": "UNRESOLVED_ALIGNMENT",
                "file": source_label,
                "detail": f"No saved alignment state in `docs/alignment/{map_id}.state.json` ({len(qs)} unresolved ?, {len(ks)} unreviewed !).",
            })
        return

    decisions = state.get("decisions") or {}
    reviewed_k = state.get("reviewedKeystones") or {}
    missing_q = [
        qid for qid, q in qs.items()
        if qid not in decisions or (decisions[qid].get("qText") and decisions[qid].get("qText") != q.get("question"))
    ]
    missing_k = [kid for kid in ks if kid not in reviewed_k]
    if missing_q or missing_k:
        findings.append({
            "code": "UNRESOLVED_ALIGNMENT",
            "file": source_label,
            "detail": f"Pending alignment in `{map_id}`: unresolved ?=({', '.join(missing_q) or 'none'}), unreviewed !=({', '.join(missing_k) or 'none'}).",
        })

    # Active Pins/Shapes on the CURRENT map revision block strict handoff/merge until rolled into next round!
    if (state.get("activeRevKey") or f"{state.get('round', 1)}:") == rev_key:
        pins = state.get("comments") or []
        shapes = [s for arr in (state.get("sketchesByView") or {}).values() for s in arr]
        if pins or shapes:
            findings.append({
                "code": "UNADDRESSED_FEEDBACK",
                "file": source_label,
                "detail": f"Active unaddressed feedback in `{map_id}`: {len(pins)} open pin(s), {len(shapes)} open shape(s). Apply feedback and bump round/revision.",
            })


def verify_repo(repo: Path, core_root: Path, strict: bool, spec_path: Path | None) -> tuple[list[dict], list[str]]:
    findings: list[dict] = []
    checks: list[str] = []
    engine_bytes = (core_root / "engine/feynman-map-engine.html").read_bytes()
    docs_dir = repo / "docs"

    # -------------------------------------------------------------------------
    # TARGETED SPEC MODE (called automatically by handoff_dsh.py before build!)
    # -------------------------------------------------------------------------
    if spec_path is not None:
        spec_abs = (spec_path if spec_path.is_absolute() else (repo / spec_path)).resolve()
        stem = spec_abs.stem
        map_json = spec_abs.parent / f"{stem}.map.json"
        map_html = spec_abs.parent / f"{stem}.map.html"
        if not map_json.exists() and not map_html.exists():
            checks.append(f"Light spec `{spec_abs.name}` (no visual map required)")
            return findings, checks
        if map_json.exists():
            mdata = json.loads(map_json.read_text(encoding="utf-8"))
            expected_sha = compute_source_sha(mdata, engine_bytes)
            payload = extract_payload(map_html)
            if payload is None or payload.get("sourceSha256") != expected_sha:
                findings.append({
                    "code": "STALE_HTML",
                    "file": map_html.relative_to(repo).as_posix(),
                    "detail": f"Compiled HTML is missing or out of sync with `{map_json.relative_to(repo).as_posix()}`. Run `just render-map`.",
                })
            check_orphan_badges(mdata, map_json.relative_to(repo).as_posix(), findings)
            check_links(mdata, map_json.parent, map_json.relative_to(repo).as_posix(), findings)
            check_strict_alignment(repo, mdata, map_json.relative_to(repo).as_posix(), findings)
            checks.append(f"Spec visual map `{map_json.relative_to(repo).as_posix()}` audited strictly")
        return findings, checks

    # -------------------------------------------------------------------------
    # DIRECTION B: COMMODITY -> MODEL FRESHNESS (Runs on EVERY `just check`!)
    # -------------------------------------------------------------------------
    if docs_dir.is_dir():
        # 1. STALE_HTML + BROKEN_LINK + ORPHAN_BADGE across all *.map.json & *.review.json
        json_sources = sorted(list(docs_dir.rglob("*.map.json")) + list(docs_dir.rglob("*.review.json")))
        for jf in json_sources:
            rel_jf = jf.relative_to(repo).as_posix()
            mdata = json.loads(jf.read_text(encoding="utf-8"))
            declared_html = (repo / mdata["mapFile"]) if mdata.get("mapFile") else jf.with_suffix(".html")
            html_out = declared_html if declared_html.exists() or mdata.get("mapFile") else jf.with_suffix(".html")
            expected_sha = compute_source_sha(mdata, engine_bytes)
            payload = extract_payload(html_out)
            if payload is None:
                findings.append({
                    "code": "STALE_HTML",
                    "file": rel_jf,
                    "detail": f"Missing compiled HTML `{html_out.relative_to(repo).as_posix()}`. Run `just render-map {rel_jf} {html_out.relative_to(repo).as_posix()}`.",
                })
            elif payload.get("sourceSha256") != expected_sha:
                findings.append({
                    "code": "STALE_HTML",
                    "file": html_out.relative_to(repo).as_posix(),
                    "detail": f"HTML is stale vs `{rel_jf}` or engine template. Run `just render-map {rel_jf} {html_out.relative_to(repo).as_posix()}`.",
                })
            else:
                checks.append(f"fresh HTML `{html_out.relative_to(repo).as_posix()}`")

            check_orphan_badges(mdata, rel_jf, findings)
            check_links(mdata, jf.parent, rel_jf, findings)
            if strict:
                check_strict_alignment(repo, mdata, rel_jf, findings)

        # 2. STALE_XRAY: recompute build_xray.py scan fingerprint live in memory (~30ms)
        xray_html = docs_dir / "harness-xray.html"
        if xray_html.exists():
            xray_payload = extract_payload(xray_html)
            bx_path = core_root / "scripts/build_xray.py"
            if xray_payload and bx_path.exists():
                bx = load_module(bx_path, "build_xray_live")
                live_map = bx.build_xray_map(bx.scan_repo(repo))
                baked_rev = (xray_payload.get("mapData") or {}).get("revision")
                live_rev = live_map.get("revision")
                if baked_rev != live_rev:
                    findings.append({
                        "code": "STALE_XRAY",
                        "file": "docs/harness-xray.html",
                        "detail": f"Harness X-Ray is stale (baked `{baked_rev}` vs live `{live_rev}`). Run `just xray`.",
                    })
                else:
                    checks.append(f"fresh Harness X-Ray (`{live_rev}`)")
                check_orphan_badges(xray_payload.get("mapData") or {}, "docs/harness-xray.html", findings)
                check_links(xray_payload.get("mapData") or {}, xray_html.parent, "docs/harness-xray.html", findings)
                if strict:
                    check_strict_alignment(repo, xray_payload.get("mapData") or {}, "docs/harness-xray.html", findings)

        # 3. UNMAPPED_MODULE: ensure real top-level module directories appear in docs/architecture.*
        arch_json = docs_dir / "architecture.map.json"
        arch_html = docs_dir / "architecture.html"
        if arch_json.exists() or arch_html.exists():
            skip = {"__pycache__", "target", "node_modules", ".git"}
            real_modules: list[str] = []
            for d in TRACKED_MODULE_DIRS:
                dp = repo / d
                if dp.is_dir():
                    has_files = any(
                        p.is_file() and not p.name.startswith(".") and p.suffix != ".pyc" and not any(part in skip for part in p.parts)
                        for p in dp.rglob("*")
                    )
                    if has_files:
                        real_modules.append(d)

            if arch_json.exists():
                arch_text = arch_json.read_text(encoding="utf-8")
                arch_data = json.loads(arch_text)
                ignored = set(arch_data.get("ignoreModules") or [])
                arch_label = "docs/architecture.map.json"
            else:
                arch_payload = extract_payload(arch_html) or {}
                arch_data = arch_payload.get("mapData") or {}
                arch_text = json.dumps(arch_data)
                ignored = set(arch_data.get("ignoreModules") or [])
                arch_label = "docs/architecture.html"
                check_orphan_badges(arch_data, arch_label, findings)
                check_links(arch_data, arch_html.parent, arch_label, findings)
                if strict:
                    check_strict_alignment(repo, arch_data, arch_label, findings)

            for mod in real_modules:
                if mod in ignored:
                    continue
                if f"{mod}/" not in arch_text and f'"{mod}"' not in arch_text:
                    findings.append({
                        "code": "UNMAPPED_MODULE",
                        "file": arch_label,
                        "detail": f"Active module directory `{mod}/` is not represented in `{arch_label}`. Update architecture map or add to `ignoreModules`.",
                    })
            checks.append(f"architecture covers {len(real_modules)} real module(s)")

    return findings, checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bi-Directional Tier-1 Alignment & Model-Freshness Gate.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository root.")
    parser.add_argument("--core", type=Path, default=None, help="Optional path to compound-core or core-tools.")
    parser.add_argument("--strict", action="store_true", help="Also enforce Model->Commodity alignment (unresolved ?, !, or active pins/shapes).")
    parser.add_argument("--spec", type=Path, default=None, help="Check alignment strictly for a single spec before handoff.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON diagnostics.")
    args = parser.parse_args(argv)

    t0 = time.monotonic()
    repo = args.repo.resolve()
    core_root = find_core_root(repo, args.core)
    findings, checks = verify_repo(repo, core_root, strict=args.strict, spec_path=args.spec)
    elapsed_ms = int((time.monotonic() - t0) * 1000)

    mode = "strict" if (args.strict or args.spec) else "freshness"
    event_count = 0
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import emit_event, load_events  # noqa: PLC0415

        emit_event(
            repo,
            "gate_run",
            {
                "gate": "verify-alignment",
                "mode": mode,
                "passed": len(findings) == 0,
                "duration_ms": elapsed_ms,
                "codes": sorted({f["code"] for f in findings}),
                "checks_count": len(checks),
            },
        )
        event_count = len(load_events(repo))
    except Exception:  # noqa: BLE001
        pass

    if args.as_json:
        print(json.dumps({"passed": len(findings) == 0, "checks": checks, "findings": findings}, indent=2))
    else:
        if findings:
            print(f"✗ Alignment gate ({mode}) FAILED ({len(findings)} issue(s)):", file=sys.stderr)
            for f in findings:
                print(f"  - [{f['code']}] {f['file']} — {f['detail']}", file=sys.stderr)
        else:
            pulse = f" · telemetry: {event_count} event(s) (run `just telemetry`)" if event_count else ""
            print(f"✓ Alignment gate ({mode}) PASSED ({len(checks)} check(s) verified){pulse}")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
