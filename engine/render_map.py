#!/usr/bin/env python3
"""Compile a Feynman Alignment Map JSON payload into a self-contained HTML artifact.

Features:
  - Stamps deterministic `sourceSha256` (hash of canonical map JSON + engine template)
    so `verify_alignment.py` mechanically catches stale compiled HTML (`STALE_HTML`).
  - Option D Build-Time Hydration: auto-embeds committed `docs/alignment/<mapId>.state.json`
    and build-time cross-map tree snapshots for offline `file://` browsing.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = "/*__FEYNMAN_PAYLOAD__*/ null"
PAYLOAD_RE = re.compile(r"const INJECTED_PAYLOAD = (\{.*?\});\s*\n", re.DOTALL)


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


def compute_source_sha256(map_data: dict, template_bytes: bytes) -> str:
    canonical = json.dumps(map_data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    h = hashlib.sha256()
    h.update(canonical)
    h.update(b"\n--ENGINE--\n")
    h.update(template_bytes)
    return h.hexdigest()[:16]


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    while True:
        if (cur / ".git").exists() or (cur / "justfile").exists():
            return cur
        if cur.parent == cur:
            return start.resolve()
        cur = cur.parent


def load_saved_state(repo_root: Path, map_id: str) -> dict | None:
    safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", map_id).strip("-") or "map"
    st_file = repo_root / "docs" / "alignment" / f"{safe_id}.state.json"
    if st_file.exists():
        try:
            return json.loads(st_file.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
    return None


def classify_quadrant(rel_path: str, map_id: str) -> str:
    p = rel_path.lower()
    mid = map_id.lower()
    if "harness-xray" in p or "xray" in mid:
        return "xray"
    if "reviews/" in p or ".review." in p or "review" in mid:
        return "review"
    if "specs/" in p or "spec" in mid:
        return "spec"
    if "research/" in p or "investigat" in mid:
        return "investigation"
    return "architecture"


def compute_static_tree_status(map_data: dict, out_path: Path) -> list[dict]:
    areas: list[dict] = []
    out_dir = out_path.resolve().parent
    seen_hrefs: set[str] = set()
    linked_pairs: list[tuple[str, str]] = []

    for lm in map_data.get("linkedMaps") or []:
        h = (lm.get("href") or "").split("?")[0].strip()
        if h and h not in seen_hrefs:
            seen_hrefs.add(h)
            linked_pairs.append((lm.get("label") or h, h))
    for v in (map_data.get("views") or {}).values():
        for c in v.get("cards") or []:
            h = (c.get("href") or "").split("?")[0].strip()
            if h and h not in seen_hrefs:
                seen_hrefs.add(h)
                linked_pairs.append((c.get("title") or h, h))

    for label, href in linked_pairs:
        child_html = (out_dir / href).resolve()
        if not child_html.exists() or child_html.suffix.lower() != ".html":
            continue
        try:
            m = PAYLOAD_RE.search(child_html.read_text(encoding="utf-8", errors="replace"))
            if not m:
                continue
            child_data = json.loads(m.group(1).replace("<\\/", "</")).get("mapData") or {}
        except Exception:  # noqa: BLE001
            continue
        child_id = str(child_data.get("mapId") or child_html.stem)
        child_repo = find_repo_root(child_html.parent)
        st = load_saved_state(child_repo, child_id) or {}
        qs = child_data.get("questions") or {}
        ks = child_data.get("keystones") or {}
        decs = st.get("decisions") or {}
        rks = st.get("reviewedKeystones") or {}
        pq = [qid for qid in qs if qid not in decs]
        pk = [kid for kid in ks if kid not in rks]
        areas.append({
            "mapId": child_id,
            "label": child_data.get("rootLabel") or label,
            "quadrant": classify_quadrant(href, child_id),
            "repo": child_repo.name,
            "href": href,
            "isCurrent": False,
            "totalQ": len(qs),
            "pendingQ": len(pq),
            "nextQ": pq[0] if pq else None,
            "totalK": len(ks),
            "pendingK": len(pk),
            "nextK": pk[0] if pk else None,
            "pins": len(st.get("comments") or []),
            "shapes": sum(len(v) for v in (st.get("sketchesByView") or {}).values()),
            "historyCount": len(child_data.get("history") or {}),
        })
    return areas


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

    template_bytes = template_path.read_bytes()
    template = template_bytes.decode("utf-8")
    if PLACEHOLDER not in template:
        raise SystemExit(f"✗ Engine template missing injection placeholder: {PLACEHOLDER}")

    repo_root = find_repo_root(out_path.parent)
    hydrated_state = load_saved_state(repo_root, str(map_data["mapId"]))
    static_tree = compute_static_tree_status(map_data, out_path)
    source_sha = compute_source_sha256(map_data, template_bytes)

    payload = {
        "glossary": glossary,
        "mapData": map_data,
        "sourceSha256": source_sha,
        "hydratedState": hydrated_state,
        "staticTreeStatus": static_tree,
    }
    serialized = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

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
