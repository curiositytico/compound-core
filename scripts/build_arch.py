#!/usr/bin/env python3
"""Deterministic Repository Architecture Skeleton Scanner & Compiler (Option 1B).

Grounds every Living System Architecture Map in real repository files (0 LLM tokens):
  - Scans real top-level modules (`crates/`, `src/`, `scripts/`, `engine/`, `skills/`,
    `guards/`, `templates/`, `adapters/`, `tests/`, `docs/`), line counts, and first-line docstrings.
  - Auto-discovers existing interactive maps (`docs/harness-xray.html`, `docs/specs/*.map.html`,
    `docs/reviews/*.review.html`) to build real cross-document `LINKED MAP ↗` portals.
  - Outputs `--skeleton-out <json>` for `core-arch-map` semantic enrichment AND/OR compiles `--out <html`.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

MODULE_DIRS = [
    ("crates", "Application · Rust Crates", "var(--primary)", 0),
    ("src", "Application · Source", "var(--primary)", 0),
    ("web", "Application · Web UI", "var(--primary)", 0),
    ("apps", "Application · Apps", "var(--primary)", 0),
    ("packages", "Application · Packages", "var(--primary)", 0),
    ("tools", "Core Tooling · Tools", "var(--success)", 0),
    ("installers", "Installers & Setup", "var(--chart-2)", 2),
    ("scripts", "Core Tooling · Scripts", "var(--success)", 0),
    ("engine", "Visual Engine", "var(--chart-2)", 1),
    ("skills", "Portable AAIF Skills", "var(--primary)", 1),
    ("guards", "Deterministic Guards", "var(--error)", 2),
    ("templates", "Bootstrap Templates", "var(--chart-2)", 2),
    ("adapters", "Thin Harness Adapters", "var(--chart-3)", 2),
    ("docs", "Documentation & Specs", "var(--chart-2)", 1),
    ("tests", "Automated Test Suite", "var(--warning)", 3),
]


def extract_first_doc(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return ""
    lines = text.splitlines()
    if path.suffix == ".py":
        m = re.search(r'"""(.+?)"""', text, re.DOTALL)
        if m:
            return m.group(1).strip().splitlines()[0].strip()
    if path.suffix == ".md":
        for ln in lines:
            s = ln.strip()
            if s.startswith("description:"):
                return s.partition(":")[2].strip().strip("\"'")
            if s.startswith("# "):
                return s[2:].strip()
    for ln in lines[:6]:
        s = ln.strip()
        if s.startswith(("# ", "// ")) and not s.startswith("#!"):
            return s.lstrip("#/ ").strip()
    return f"Source artifact `{path.name}`."


def discover_linked_maps(repo: Path, out_dir: Path) -> list[dict]:
    found: list[dict] = []
    docs = repo / "docs"
    if not docs.is_dir():
        return found

    def rel_from_out(p: Path) -> str:
        from_parts = out_dir.resolve().parts
        tgt_parts = p.resolve().parts
        common = sum(1 for a, b in zip(from_parts, tgt_parts) if a == b)
        return "/".join([".."] * (len(from_parts) - common) + list(tgt_parts[common:]))

    candidates = [
        (docs / "harness-xray.html", "Harness X-Ray"),
        *[(p, f"Spec: {p.stem.replace('.map', '')}") for p in sorted((docs / "specs").glob("*.map.html")) if (docs / "specs").is_dir()],
        *[(p, f"Review: {p.stem.replace('.review', '')}") for p in sorted((docs / "reviews").glob("*.review.html")) if (docs / "reviews").is_dir()],
    ]
    for path, label in candidates:
        if path.exists():
            found.append({"label": label, "href": rel_from_out(path), "file": path.relative_to(repo).as_posix()})
    return found


def scan_architecture(repo: Path, out_html: Path | None) -> dict:
    skip = {"__pycache__", "target", "node_modules", ".git"}
    modules: list[dict] = []
    for dirname, label, color, lane in MODULE_DIRS:
        dpath = repo / dirname
        if not dpath.is_dir():
            continue
        files = []
        total_lines = 0
        for p in sorted(dpath.rglob("*")):
            if any(part in skip for part in p.parts) or not p.is_file() or p.name.startswith(".") or p.suffix == ".pyc":
                continue
            try:
                lc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            except Exception:  # noqa: BLE001
                lc = 0
            total_lines += lc
            files.append({
                "path": p.relative_to(repo).as_posix(),
                "name": p.name,
                "lines": lc,
                "doc": extract_first_doc(p),
            })
        if files:
            modules.append({
                "key": dirname,
                "label": label,
                "color": color,
                "lane": lane,
                "total_lines": total_lines,
                "files": files,
            })

    # Fallback 1: auto-discover top-level non-hidden directories on custom-layout repos
    if not modules:
        known_skip = skip | {"archive", "inspection-report", "sources raw"}
        for child in sorted(repo.iterdir()):
            if not child.is_dir() or child.name.startswith(".") or child.name in known_skip:
                continue
            files = []
            total_lines = 0
            for p in sorted(child.rglob("*")):
                if any(part in skip for part in p.parts) or not p.is_file() or p.name.startswith(".") or p.suffix == ".pyc":
                    continue
                try:
                    lc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
                except Exception:  # noqa: BLE001
                    lc = 0
                total_lines += lc
                files.append({
                    "path": p.relative_to(repo).as_posix(),
                    "name": p.name,
                    "lines": lc,
                    "doc": extract_first_doc(p),
                })
            if files:
                modules.append({
                    "key": child.name,
                    "label": f"Workspace · {child.name}",
                    "color": "var(--primary)",
                    "lane": 0,
                    "total_lines": total_lines,
                    "files": files,
                })

    # Fallback 2: root-only repo with top-level files
    if not modules:
        root_files = []
        total_lines = 0
        for p in sorted(repo.iterdir()):
            if not p.is_file() or p.name.startswith(".") or p.suffix == ".pyc":
                continue
            try:
                lc = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            except Exception:  # noqa: BLE001
                lc = 0
            total_lines += lc
            root_files.append({
                "path": p.name,
                "name": p.name,
                "lines": lc,
                "doc": extract_first_doc(p),
            })
        if root_files:
            modules.append({
                "key": "root",
                "label": "Workspace Root Files",
                "color": "var(--primary)",
                "lane": 0,
                "total_lines": total_lines,
                "files": root_files,
            })

    out_dir = out_html.parent if out_html else (repo / "docs")
    linked = discover_linked_maps(repo, out_dir)
    fp = hashlib.sha256(json.dumps(["k1-attached", [(m["key"], len(m["files"]), m["total_lines"]) for m in modules]]).encode()).hexdigest()[:8]

    episodes = []
    views = {}
    for idx, mod in enumerate(modules[:6]):
        zid = f"z_mod_{mod['key']}"
        episodes.append({
            "id": f"m_{mod['key']}",
            "short": f"{idx + 1} · {mod['key']}",
            "title": f"{mod['label']} ({len(mod['files'])} files · {mod['total_lines']} lines)",
            "driver": f"{mod['key']}/",
            "badge": f"{len(mod['files'])} files",
            "color": mod["color"],
            "lane": mod["lane"],
            "nodeTitle": f"{mod['key']}/",
            "nodeSub": f"{len(mod['files'])} files · {mod['total_lines']} L",
            "teach": f"Contains {len(mod['files'])} tracked file(s) totaling {mod['total_lines']} lines. Click to inspect each file's role.",
            "labTitle": f"{mod['key'].upper()} MODULE SURFACE",
            "labSteps": [
                {"label": f"{mod['key']}/", "sub": f"{len(mod['files'])} files", "color": mod["color"]},
                {"label": f"{mod['total_lines']} L", "sub": "Tracked", "color": "var(--primary)"},
            ],
            "keystoneId": "k1" if idx == 0 else None,
            "zoomId": zid,
        })
        cards = [
            {
                "id": f"f_{mod['key']}_{i}",
                "title": f["path"],
                "tag": f"{f['lines']} lines",
                "color": mod["color"],
                "kind": "leaf",
                "body": f["doc"],
                "detail": {
                    "what": f["doc"],
                    "why": f"Lives inside `{mod['key']}/` ({mod['label']}).",
                    "how": f"Inspect `{f['path']}` ({f['lines']} lines).",
                },
            }
            for i, f in enumerate(mod["files"][:12])
        ]
        views[zid] = {
            "id": zid,
            "mapFile": "docs/architecture.html",
            "parent": None,
            "epIdx": idx,
            "label": f"{mod['key']}/",
            "title": f"Inside `{mod['key']}/` — {mod['label']}",
            "subtitle": f"{len(mod['files'])} tracked files ({mod['total_lines']} lines). Click any card for details.",
            "cards": cards,
        }

    # Add linked mental models view if linked maps exist
    if linked:
        zid = "z_linked_maps"
        views[zid] = {
            "id": zid,
            "mapFile": "docs/architecture.html",
            "parent": None,
            "epIdx": 0,
            "label": "Linked Models",
            "title": "Connected Visual Mental Models in This Repository",
            "subtitle": "Click any dashed portal card to jump directly into that map (with automatic ← Back return).",
            "cards": [
                {
                    "id": f"lm_{i}",
                    "title": lm["label"],
                    "tag": "Linked Map",
                    "color": "var(--success)",
                    "kind": "linked",
                    "href": lm["href"],
                    "body": f"Opens `{lm['file']}` directly with seamless back-navigation.",
                }
                for i, lm in enumerate(linked)
            ],
        }

    return {
        "mapId": f"arch-{re.sub(r'[^a-z0-9-]+', '-', repo.name.lower())}",
        "round": 1,
        "revision": fp,
        "kicker": "Living System Architecture · Auto-Scanned Skeleton",
        "title": f"{repo.name} — System Architecture",
        "rootLabel": f"{repo.name} Architecture",
        "mapFile": "docs/architecture.html",
        "linkedMaps": [{"label": lm["label"], "href": lm["href"]} for lm in linked],
        "lanes": [
            {"label": "CORE EXECUTION", "sub": "Primary code & scripts", "color": "var(--success)"},
            {"label": "PLAYBOOKS & UI", "sub": "Skills & visual engine", "color": "var(--primary)"},
            {"label": "GUARDS & CONFIG", "sub": "Templates & thin adapters", "color": "var(--chart-2)"},
            {"label": "VERIFICATION", "sub": "Automated tests & proof", "color": "var(--warning)"},
        ],
        "questions": {},
        "keystones": {
            "k1": {
                "id": "k1",
                "ep": 0,
                "title": "Deterministic Architecture Grounding",
                "summary": f"Scanned {len(modules)} real module directories across `{repo.name}` (`rev {fp}`) with {len(linked)} linked visual map(s).",
                "why": "Grounding architecture docs in live repository scans prevents stale module names and hallucinated file paths.",
                "breaks": "Hand-maintained diagrams rot within weeks when files move or split.",
            }
        },
        "episodes": episodes,
        "returnLoops": [],
        "views": views,
    }


def load_render_module(engine_dir: Path):
    rm_path = engine_dir / "render_map.py"
    spec = importlib.util.spec_from_file_location("render_map", rm_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"✗ Unable to load render_map.py from {rm_path}")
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
        if (c / "engine/render_map.py").exists():
            return c
    raise SystemExit("✗ Cannot locate engine/render_map.py. Run `just sync-core` or pass --core.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan repository modules into a System Architecture Map skeleton or HTML.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository root.")
    parser.add_argument("--skeleton-out", type=Path, default=None, help="Optional JSON output path for agent semantic enrichment.")
    parser.add_argument("--out", type=Path, default=None, help="Optional HTML output path (e.g., docs/architecture.html).")
    parser.add_argument("--core", type=Path, default=None, help="Optional compound-core or core-tools root.")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    out_html = (args.out if args.out.is_absolute() else (repo / args.out)) if args.out else None
    map_data = scan_architecture(repo, out_html)

    if args.skeleton_out:
        sk = args.skeleton_out if args.skeleton_out.is_absolute() else (repo / args.skeleton_out)
        sk.parent.mkdir(parents=True, exist_ok=True)
        sk.write_text(json.dumps(map_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"✓ Wrote architecture skeleton JSON -> {sk}")

    if out_html:
        core_root = find_core_root(repo, args.core)
        rm = load_render_module(core_root / "engine")
        glossary = core_root / "glossary.json"
        rm.render_map(
            map_data,
            out_html,
            engine_path=core_root / "engine/feynman-map-engine.html",
            glossary_path=glossary if glossary.exists() else None,
        )
        print(f"✓ Built System Architecture Map -> {out_html}")

    if not args.skeleton_out and not out_html:
        print(json.dumps(map_data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
