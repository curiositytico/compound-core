#!/usr/bin/env python3
"""Compile a static offline Alignment Atlas (`docs/index.html`) for any repository (`just index`).

Reuses `map_server.py`'s exact tree scanner & Atlas HTML renderer so offline `file://`
navigation has the same Dependency Graph + Tree Index as `http://127.0.0.1:4173/`.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


def load_map_server():
    ms_path = Path(__file__).resolve().parent / "map_server.py"
    spec = importlib.util.spec_from_file_location("map_server", ms_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"✗ Unable to load map_server.py from {ms_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile static offline Visual Alignment Atlas (docs/index.html).")
    parser.add_argument("--root", type=Path, default=Path("."), help="Repository or workspace root to scan.")
    parser.add_argument("--out", type=Path, default=Path("docs/index.html"), help="Output HTML path.")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    out_path = args.out if args.out.is_absolute() else (Path.cwd() / args.out).resolve()
    ms = load_map_server()
    tree = ms.scan_workspace_tree(root, relative_to_dir=out_path.parent)
    tree["reviewer"] = "Offline Atlas"
    html_text = ms.render_atlas_html(tree, live_mode=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_text, encoding="utf-8")
    print(f"✓ Built Static Alignment Atlas -> {out_path} ({tree['totals']['maps']} maps, {len(tree['edges'])} dependency links)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
