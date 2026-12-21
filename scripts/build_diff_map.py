#!/usr/bin/env python3
"""Deterministic Git Diff Collector & Visual Change Review Map Compiler (Option 2B).

Grounds every Change Review Map in real Git truth (0 LLM tokens):
  1. Runs `git diff --numstat`, `git diff -U3`, and `git log --oneline <range>`.
  2. Auto-classifies every changed file into architectural layers.
  3. Extracts exact `+`/`-` diff hunks per file into clickable `detail.diff` tabs.
  4. Auto-wires Linked Map Portals back to `architecture.html` and `harness-xray.html`.
  5. Can output:
     - `--skeleton-out <path.json>`: ground-truth JSON for `core-change-review` semantic enrichment
     - `--out <path.html>`: compiled self-contained interactive Change Review Map HTML

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

MAX_DIFF_LINES_PER_FILE = 90


def run_git(repo: Path, args: list[str]) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True, stderr=subprocess.DEVNULL)


def classify_layer(filepath: str) -> tuple[str, int, str]:
    """Return (layer_key, lane_idx, color) for a changed file path."""
    p = filepath.replace("\\", "/")
    if p.startswith(("tests/", "crates/")) and ("test" in p or p.startswith("tests/")):
        return ("tests", 3, "var(--warning)")
    if p.startswith(("scripts/", "guards/", "engine/", "adapters/")) or p == "justfile":
        return ("tier1", 0, "var(--success)")
    if p.startswith(("skills/", ".agents/skills/")):
        return ("tier2", 1, "var(--primary)")
    if p.endswith("AGENTS.md") or p.startswith(("templates/", ".agents/")) or p == ".gitignore":
        return ("tier3", 2, "var(--chart-2)")
    if p.startswith(("crates/", "src/", "web/", "app/", "packages/")):
        return ("app", 0, "var(--primary)")
    return ("docs", 2, "var(--chart-3)")


def parse_file_diffs(raw_diff: str) -> dict[str, str]:
    per_file: dict[str, list[str]] = {}
    cur_file: str | None = None
    for line in raw_diff.splitlines():
        if line.startswith("diff --git "):
            m = re.search(r" b/(.+)$", line)
            cur_file = m.group(1).strip() if m else None
            if cur_file:
                per_file[cur_file] = []
            continue
        if cur_file is None:
            continue
        if line.startswith(("index ", "--- ", "+++ ")):
            continue
        per_file[cur_file].append(line)

    trimmed: dict[str, str] = {}
    for fp, lines in per_file.items():
        if len(lines) > MAX_DIFF_LINES_PER_FILE:
            lines = lines[:MAX_DIFF_LINES_PER_FILE] + [f"... ({len(lines) - MAX_DIFF_LINES_PER_FILE} more diff lines truncated)"]
        trimmed[fp] = "\n".join(lines)
    return trimmed


def relative_href(from_dir: Path, target_file: Path) -> str | None:
    if not target_file.exists():
        return None
    try:
        return Path(target_file).resolve().relative_to(from_dir.resolve()).as_posix()
    except ValueError:
        # Compute relative path with ../ segments
        from_parts = from_dir.resolve().parts
        tgt_parts = target_file.resolve().parts
        common = 0
        for a, b in zip(from_parts, tgt_parts):
            if a == b:
                common += 1
            else:
                break
        up = [".."] * (len(from_parts) - common)
        down = list(tgt_parts[common:])
        return "/".join(up + down)


def build_diff_map_data(repo: Path, git_range: str, title: str | None, out_html: Path | None) -> dict:
    commits = [ln.strip() for ln in run_git(repo, ["log", "--oneline", git_range]).splitlines() if ln.strip()]
    numstat_raw = run_git(repo, ["diff", "--numstat", git_range])
    raw_diff = run_git(repo, ["diff", "-U3", git_range])
    file_diffs = parse_file_diffs(raw_diff)

    files: list[dict] = []
    total_add = 0
    total_del = 0
    for line in numstat_raw.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        add_s, del_s, fp = parts[0], parts[1], parts[2]
        adds = int(add_s) if add_s.isdigit() else 0
        dels = int(del_s) if del_s.isdigit() else 0
        # Skip generated HTML artifacts from diff noise unless nothing else changed
        if fp.endswith(".html") and fp.startswith("docs/"):
            continue
        total_add += adds
        total_del += dels
        layer_key, lane_idx, color = classify_layer(fp)
        files.append({
            "path": fp,
            "adds": adds,
            "dels": dels,
            "layer": layer_key,
            "lane": lane_idx,
            "color": color,
            "diff": file_diffs.get(fp, ""),
        })

    if not files:
        raise SystemExit(f"✗ No non-generated source changes found in git range '{git_range}'.")

    layer_meta = {
        "tier1": ("Tier 1 · Scripts & Engine", "0-token scripts, guards, engine & adapters", "var(--success)", 0),
        "app": ("App · Core Code", "Application implementation modules", "var(--primary)", 0),
        "tier2": ("Tier 2 · Portable Skills", "AAIF SKILL.md behavioral playbooks", "var(--primary)", 1),
        "tier3": ("Tier 3 · Context & Templates", "AGENTS.md, templates & repo config", "var(--chart-2)", 2),
        "docs": ("Docs & Specs", "Specifications, ADRs & guides", "var(--chart-3)", 2),
        "tests": ("Verification & Tests", "Automated unit tests & regressions", "var(--warning)", 3),
    }

    grouped: dict[str, list[dict]] = {}
    for f in files:
        grouped.setdefault(f["layer"], []).append(f)

    out_dir = out_html.parent if out_html else (repo / "docs/reviews")
    linked_maps = []
    arch_href = relative_href(out_dir, repo / "docs/architecture.html")
    if arch_href:
        linked_maps.append({"label": "System Architecture", "href": arch_href})
    xray_href = relative_href(out_dir, repo / "docs/harness-xray.html")
    if xray_href:
        linked_maps.append({"label": "Harness X-Ray", "href": xray_href})

    episodes = []
    views = {}
    order = ["tier1", "app", "tier2", "tier3", "docs", "tests"]
    present_layers = [k for k in order if k in grouped]

    for idx, lk in enumerate(present_layers):
        lfiles = grouped[lk]
        lname, lsub, lcol, lane_idx = layer_meta[lk]
        l_add = sum(f["adds"] for f in lfiles)
        l_del = sum(f["dels"] for f in lfiles)
        z_id = f"z_{lk}"

        episodes.append({
            "id": f"ep_{lk}",
            "short": f"{idx + 1} · {lname.split('·')[-1].strip()}",
            "title": f"{lname}: {len(lfiles)} file(s) changed (+{l_add} / −{l_del})",
            "driver": git_range,
            "badge": f"+{l_add} / −{l_del}",
            "color": lcol,
            "lane": lane_idx,
            "nodeTitle": lname.split("·")[-1].strip(),
            "nodeSub": f"{len(lfiles)} file(s) · +{l_add}/−{l_del}",
            "teach": f"Modified {len(lfiles)} file(s) in **{lname}**: " + ", ".join(f"`{f['path']}`" for f in lfiles[:5]) + ". Click to inspect exact `+`/`-` diff hunks.",
            "io": {
                "input": f"Base ref `{git_range.split('..')[0]}`",
                "transform": f"Edited {len(lfiles)} file(s) in {lname}",
                "output": f"+{l_add} / −{l_del} lines on `{git_range.split('..')[-1]}`",
                "humanReview": "Inspect diff hunks & confirm zero unintended blast radius",
            },
            "labTitle": f"{lname.upper()} DIFF SUMMARY",
            "labSteps": [
                {"label": git_range.split("..")[0] or "Base", "sub": "Before", "color": "var(--muted-foreground)"},
                {"label": f"+{l_add}/−{l_del}", "sub": f"{len(lfiles)} file(s)", "color": lcol},
                {"label": git_range.split("..")[-1] or "HEAD", "sub": "Verified", "color": "var(--success)"},
            ],
            "questionId": "q1" if idx == len(present_layers) - 1 else None,
            "keystoneId": "k1" if idx == 0 else None,
            "zoomId": z_id,
        })

        cards = [
            {
                "id": f"fc_{lk}_{i}",
                "title": f["path"],
                "tag": f"+{f['adds']} / −{f['dels']}",
                "color": lcol,
                "kind": "leaf",
                "body": f"Changed `{f['path']}` (+{f['adds']} additions, −{f['dels']} deletions). Click to inspect exact `+`/`-` diff hunks.",
                "detail": {
                    "what": f"Modified `{f['path']}` (+{f['adds']} / −{f['dels']} lines) within `{git_range}`.",
                    "why": "Part of commit(s): " + "; ".join(f"`{c}`" for c in commits[:3]),
                    "how": "Open the `+/− Diff` tab right here to audit every modified line without leaving the map.",
                    "diff": f["diff"],
                },
            }
            for i, f in enumerate(lfiles)
        ]
        if arch_href and idx == 0:
            cards.append({
                "id": f"link_arch_{lk}",
                "title": "System Architecture Map",
                "tag": "Linked Model",
                "color": "var(--success)",
                "kind": "linked",
                "href": arch_href,
                "body": "Jump straight into the full repo architecture map to see where these changed modules sit end-to-end.",
            })

        views[z_id] = {
            "id": z_id,
            "mapFile": out_html.relative_to(repo).as_posix() if (out_html and out_html.is_relative_to(repo)) else f"docs/reviews/{git_range}.review.html",
            "parent": None,
            "epIdx": idx,
            "label": lname,
            "title": f"{lname} — Exact File Changes (+{l_add} / −{l_del})",
            "subtitle": "Click any file card to inspect its exact `+`/`-` diff hunks and context.",
            "cards": cards,
        }

    rev_hash = hashlib.sha256(raw_diff.encode("utf-8")).hexdigest()[:8]
    safe_id = re.sub(r"[^a-z0-9-]+", "-", f"{repo.name}-review-{git_range}".lower()).strip("-")

    return {
        "mapId": safe_id,
        "round": 1,
        "revision": rev_hash,
        "kicker": f"Visual Change Review · {git_range}",
        "title": title or f"{repo.name} — Change Review ({git_range})",
        "rootLabel": f"Review {git_range}",
        "mapFile": out_html.relative_to(repo).as_posix() if (out_html and out_html.is_relative_to(repo)) else f"docs/reviews/{git_range}.review.html",
        "linkedMaps": linked_maps,
        "lanes": [
            {"label": "TIER 1 / CODE", "sub": "Deterministic logic & scripts", "color": "var(--success)"},
            {"label": "TIER 2 · SKILLS", "sub": "Portable AAIF playbooks", "color": "var(--primary)"},
            {"label": "TIER 3 / DOCS", "sub": "AGENTS.md & templates", "color": "var(--chart-2)"},
            {"label": "VERIFICATION", "sub": "Tests & regression gates", "color": "var(--warning)"},
        ],
        "questions": {
            "q1": {
                "id": "q1",
                "ep": len(present_layers) - 1,
                "shortTitle": "Change Sign-Off",
                "question": f"Approve this change set `{git_range}` ({len(files)} file(s), +{total_add}/−{total_del}) as understood and verified?",
                "context": "Commits included: " + "; ".join(f"`{c}`" for c in commits[:5]),
                "extended": "Inspect each layer's clickable `+/− Diff` hunks and verify `just check` passes before signing off.",
                "recommendation": "Approve change set after inspecting modified diff hunks and confirming Tier-1 tests cover the new behavior.",
                "why": "Closes the Human–AI alignment loop with a committed visual audit trail under `docs/reviews/`.",
            }
        },
        "keystones": {
            "k1": {
                "id": "k1",
                "ep": 0,
                "title": "Ground-Truth Diff Integrity & Zero Hidden Files",
                "summary": f"Every non-generated file in `git diff {git_range}` ({len(files)} file(s), +{total_add}/−{total_del}) is extracted mechanically by `build_diff_map.py`.",
                "why": "Agents summarizing their own edits in prose can accidentally omit risky lines or side-effect files. Deterministic diff extraction eliminates blind spots.",
                "breaks": "Relying purely on LLM prose summaries causes silent Comprehension Debt and missed edge cases.",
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
    parser = argparse.ArgumentParser(description="Build ground-truth Visual Change Review Map from a git diff range.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Git repository root.")
    parser.add_argument("--range", dest="git_range", default="HEAD~1..HEAD", help="Git revision range (e.g., main..HEAD or v1.2.2..v1.3.0).")
    parser.add_argument("--title", default=None, help="Optional human-friendly review title.")
    parser.add_argument("--skeleton-out", type=Path, default=None, help="Optional JSON output path for agent semantic enrichment.")
    parser.add_argument("--out", type=Path, default=None, help="Optional HTML output path (e.g., docs/reviews/v1.3.0.review.html).")
    parser.add_argument("--core", type=Path, default=None, help="Optional compound-core or core-tools root.")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    out_html = (args.out if args.out.is_absolute() else (repo / args.out)) if args.out else None
    map_data = build_diff_map_data(repo, args.git_range, args.title, out_html)

    if args.skeleton_out:
        sk = args.skeleton_out if args.skeleton_out.is_absolute() else (repo / args.skeleton_out)
        sk.parent.mkdir(parents=True, exist_ok=True)
        sk.write_text(json.dumps(map_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"✓ Wrote diff review skeleton JSON -> {sk}")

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
        print(f"✓ Built Visual Change Review Map -> {out_html} (range={args.git_range})")

    if not args.skeleton_out and not out_html:
        print(json.dumps(map_data, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
