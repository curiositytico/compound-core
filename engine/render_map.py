#!/usr/bin/env python3
"""Compile a Feynman Alignment Map JSON payload into a self-contained HTML artifact.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

PLACEHOLDER = "/*__FEYNMAN_PAYLOAD__*/ null"


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"✗ Failed to read JSON at {path}: {exc}") from exc


def validate_map_data(map_data: dict) -> None:
    required = ["mapId", "title", "episodes"]
    missing = [k for k in required if k not in map_data]
    if missing:
        raise SystemExit(f"✗ Map JSON missing required keys: {', '.join(missing)}")
    if not isinstance(map_data["episodes"], list) or len(map_data["episodes"]) == 0:
        raise SystemExit("✗ Map JSON 'episodes' must be a non-empty list.")


def render_map(
    map_data: dict,
    out_path: Path,
    engine_path: Path | None = None,
    glossary_path: Path | None = None,
) -> Path:
    validate_map_data(map_data)
    engine_dir = Path(__file__).resolve().parent
    template_path = engine_path or (engine_dir / "feynman-map-engine.html")
    if not template_path.exists():
        raise SystemExit(f"✗ Engine template not found: {template_path}")

    glossary: dict = {}
    default_glossary = engine_dir.parent / "glossary.json"
    gpath = glossary_path or (default_glossary if default_glossary.exists() else None)
    if gpath and gpath.exists():
        glossary.update(load_json(gpath))
    if isinstance(map_data.get("glossary"), dict):
        glossary.update(map_data["glossary"])

    payload = {"glossary": glossary, "mapData": map_data}
    # Escape closing script tags safely for inline HTML embedding
    serialized = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    template = template_path.read_text(encoding="utf-8")
    if PLACEHOLDER not in template:
        raise SystemExit(f"✗ Engine template missing injection placeholder: {PLACEHOLDER}")

    rendered = template.replace("__PAGE_TITLE__", html.escape(str(map_data["title"])))
    rendered = rendered.replace(PLACEHOLDER, serialized, 1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(rendered, encoding="utf-8")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile map JSON into Feynman Alignment Whiteboard HTML.")
    parser.add_argument("--data", required=True, type=Path, help="Path to map JSON data file.")
    parser.add_argument("--out", required=True, type=Path, help="Output HTML file path.")
    parser.add_argument("--engine", type=Path, default=None, help="Optional custom engine HTML template.")
    parser.add_argument("--glossary", type=Path, default=None, help="Optional glossary JSON file.")
    args = parser.parse_args(argv)

    map_data = load_json(args.data)
    out = render_map(map_data, args.out, engine_path=args.engine, glossary_path=args.glossary)
    print(f"✓ Rendered Feynman Alignment Map -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
