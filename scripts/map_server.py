#!/usr/bin/env python3
"""Zero-dependency Local Alignment Map Server (`just maps`).

Unlocks Option A + D Hybrid workflow for Chrome, Safari, Antigravity, and dsh:
  - Serves workspace HTML maps over `http://127.0.0.1:<port>/` (loopback only).
  - Auto-saves every decision, keystone, like, pin, shape, and telemetry event
    directly into Git-tracked `docs/alignment/<mapId>.state.json` (zero copy-paste!).
  - Stamps reviewer identity automatically from `git config user.name`.
  - Computes live Cross-Map Pending Roll-Ups (`/api/tree-status`) across linked
    parent/child mental models.
  - Aggregates and saves unified Multi-Map Exports (`/api/export-all`) directly
    to `docs/alignment/aggregated-feedback.md`.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import posixpath
import re
import subprocess
import sys
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

PAYLOAD_RE = re.compile(r"const INJECTED_PAYLOAD = (\{.*?\});\s*\n", re.DOTALL)


def get_git_reviewer(root: Path) -> str:
    try:
        name = subprocess.check_output(
            ["git", "-C", str(root), "config", "user.name"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if name:
            return name
    except Exception:  # noqa: BLE001
        pass
    try:
        name = subprocess.check_output(
            ["git", "config", "--global", "user.name"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if name:
            return name
    except Exception:  # noqa: BLE001
        pass
    return "Human Reviewer"


def safe_resolve(root: Path, url_path: str) -> Path | None:
    clean = posixpath.normpath(unquote(url_path)).lstrip("/")
    if clean.startswith("..") or "/../" in f"/{clean}/":
        return None
    candidate = (root / clean).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    return candidate


def find_repo_root_for_file(file_path: Path, serve_root: Path) -> Path:
    cur = file_path.parent if file_path.is_file() else file_path
    serve_res = serve_root.resolve()
    while True:
        if (cur / ".git").exists() or (cur / "justfile").exists():
            return cur
        if cur == serve_res or cur.parent == cur:
            return serve_res
        cur = cur.parent


def alignment_state_path(repo_root: Path, map_id: str) -> Path:
    safe_id = re.sub(r"[^a-zA-Z0-9._-]+", "-", map_id).strip("-") or "map"
    return repo_root / "docs" / "alignment" / f"{safe_id}.state.json"


def extract_map_data_from_html(html_path: Path) -> dict | None:
    if not html_path.exists() or html_path.suffix.lower() != ".html":
        return None
    try:
        text = html_path.read_text(encoding="utf-8", errors="replace")
        m = PAYLOAD_RE.search(text)
        if not m:
            return None
        raw_json = m.group(1).replace("<\\/", "</")
        payload = json.loads(raw_json)
        return payload.get("mapData")
    except Exception:  # noqa: BLE001
        return None


def collect_linked_hrefs(map_data: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for lm in map_data.get("linkedMaps") or []:
        href = (lm.get("href") or "").split("?")[0].strip()
        if href and href not in seen:
            seen.add(href)
            out.append((lm.get("label") or href, href))
    for view in (map_data.get("views") or {}).values():
        for card in view.get("cards") or []:
            href = (card.get("href") or "").split("?")[0].strip()
            if href and href not in seen:
                seen.add(href)
                out.append((card.get("title") or href, href))
    return out


def summarize_map_node(html_path: Path, serve_root: Path, is_current: bool) -> tuple[dict, dict, dict] | None:
    map_data = extract_map_data_from_html(html_path)
    if not map_data:
        return None
    repo_root = find_repo_root_for_file(html_path, serve_root)
    map_id = str(map_data.get("mapId") or html_path.stem)
    st_path = alignment_state_path(repo_root, map_id)
    state: dict = {}
    if st_path.exists():
        try:
            state = json.loads(st_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            state = {}

    questions = map_data.get("questions") or {}
    keystones = map_data.get("keystones") or {}
    history = map_data.get("history") or {}

    decisions = state.get("decisions") or {}
    reviewed_k = state.get("reviewedKeystones") or {}

    valid_dec = {
        qid: dec for qid, dec in decisions.items()
        if qid in questions and (not dec.get("qText") or dec.get("qText") == questions[qid].get("question"))
    }
    valid_k = {kid: rk for kid, rk in reviewed_k.items() if kid in keystones}

    pending_q_ids = [qid for qid in questions if qid not in valid_dec]
    pending_k_ids = [kid for kid in keystones if kid not in valid_k]

    url_href = "/" + html_path.resolve().relative_to(serve_root.resolve()).as_posix()
    sketches_count = sum(len(v) for v in (state.get("sketchesByView") or {}).values())

    area = {
        "mapId": map_id,
        "label": map_data.get("rootLabel") or map_data.get("title") or html_path.stem,
        "title": map_data.get("title") or html_path.stem,
        "href": url_href,
        "repo": repo_root.name,
        "isCurrent": is_current,
        "totalQ": len(questions),
        "pendingQ": len(pending_q_ids),
        "nextQ": pending_q_ids[0] if pending_q_ids else None,
        "totalK": len(keystones),
        "pendingK": len(pending_k_ids),
        "nextK": pending_k_ids[0] if pending_k_ids else None,
        "historyCount": len(history),
        "likes": len(state.get("likes") or {}),
        "pins": len(state.get("comments") or []),
        "shapes": sketches_count,
        "stateSaved": st_path.exists(),
    }
    return area, map_data, state


def walk_map_tree(start_html: Path, serve_root: Path) -> list[tuple[dict, dict, dict, Path]]:
    visited: set[Path] = set()
    queue: list[tuple[Path, bool]] = [(start_html.resolve(), True)]
    results: list[tuple[dict, dict, dict, Path]] = []

    while queue and len(results) < 25:
        cur_path, is_cur = queue.pop(0)
        if cur_path in visited:
            continue
        visited.add(cur_path)
        info = summarize_map_node(cur_path, serve_root, is_cur)
        if not info:
            continue
        area, map_data, state = info
        results.append((area, map_data, state, cur_path))
        for _, href in collect_linked_hrefs(map_data):
            if href.startswith("/"):
                child = safe_resolve(serve_root, href)
            else:
                child = (cur_path.parent / href).resolve()
                try:
                    child.relative_to(serve_root.resolve())
                except ValueError:
                    child = None
            if child and child.exists() and child not in visited:
                queue.append((child, False))
    return results


def build_aggregated_markdown(nodes: list[tuple[dict, dict, dict, Path]], reviewer: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Aggregated Multi-Map Alignment Export",
        "",
        f"- **Reviewer:** {reviewer}",
        f"- **Generated:** {now}",
        f"- **Maps Covered:** {len(nodes)}",
        "",
        "## Cross-Map Pending Summary",
        "| Area / Map | Pending `?` | Pending `!` | History (`H`) | Likes | Pins | Shapes |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for area, _, _, _ in nodes:
        lines.append(
            f"| {area['label']} | {area['pendingQ']}/{area['totalQ']} | "
            f"{area['pendingK']}/{area['totalK']} | {area['historyCount']} | "
            f"{area['likes']} | {area['pins']} | {area['shapes']} |"
        )
    lines.append("")

    for area, map_data, state, _ in nodes:
        lines.append(f"---\n\n## {area['title']} (`{area['mapId']}`)")
        questions = map_data.get("questions") or {}
        decisions = state.get("decisions") or {}
        if questions:
            lines.append("\n### Open Decisions (`?`)")
            for qid, q in questions.items():
                dec = decisions.get(qid)
                if dec:
                    tag = "ACCEPTED REC" if dec.get("mode") == "accepted" else "CUSTOM OVERRIDE"
                    lines.append(f"- **{qid.upper()} ({q.get('shortTitle', qid)}):** {tag} — {dec.get('text', '')}")
                else:
                    lines.append(f"- **{qid.upper()} ({q.get('shortTitle', qid)}):** [UNRESOLVED]")

        keystones = map_data.get("keystones") or {}
        rk = state.get("reviewedKeystones") or {}
        if keystones:
            rev_n = sum(1 for kid in keystones if kid in rk)
            lines.append(f"\n### Keystones Reviewed ({rev_n}/{len(keystones)})")
            for kid in keystones:
                note = (rk.get(kid) or {}).get("note")
                if note:
                    lines.append(f"- **{kid.upper()}:** {note}")

        history = map_data.get("history") or {}
        if history:
            lines.append(f"\n### Decision History (`H` · {len(history)})")
            for hid, h in history.items():
                lines.append(
                    f"- **{hid.upper()} ({h.get('version', '')} · {h.get('date', '')} · {h.get('reviewer', '')}):** "
                    f"{h.get('title', '')} — {h.get('decision', '')}"
                )

        likes = state.get("likes") or {}
        if likes:
            lines.append(f"\n### Likes ({len(likes)})")
            for target in likes:
                lines.append(f"- 👍 **{target}**")

        comments = state.get("comments") or []
        if comments:
            lines.append(f"\n### Pinned Feedback ({len(comments)})")
            for c in comments:
                stamps = f" [{', '.join(c.get('stamps') or [])}]" if c.get("stamps") else ""
                quote = f" (re: \"{c['quote']}\")" if c.get("quote") else ""
                lines.append(f"- **Pin #{c.get('id')} [{c.get('view')} → {c.get('target')}]{stamps}{quote}:** {c.get('text') or '(Stamp only)'}")

        shapes = [
            (vk, s)
            for vk, arr in (state.get("sketchesByView") or {}).items()
            for s in arr
        ]
        if shapes:
            lines.append(f"\n### Annotated Shapes ({len(shapes)})")
            for vk, s in shapes:
                covers = ", ".join(s.get("touchedTargets") or []) or "canvas"
                lines.append(f"- **S{s.get('id')} ({vk} · {s.get('inkName', '')} {s.get('kind', '')}) covering [{covers}]:** {s.get('note') or '(Highlighted)'}")

        overall = (state.get("overallFeedbackMd") or "").strip()
        if overall and len(overall.replace("-", "").replace("#", "").strip()) > 60:
            lines.append("\n### Overall Notes")
            lines.append(overall)
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def make_handler(serve_root: Path):
    serve_root = serve_root.resolve()
    reviewer = get_git_reviewer(serve_root)

    class MapHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # noqa: A002
            pass  # Quiet server logs unless explicit errors

        def _send_json(self, data: dict, status: int = 200) -> None:
            raw = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path == "/api/info":
                self._send_json({"ok": True, "server": "feynman-map-server", "reviewer": reviewer, "root": str(serve_root)})
                return

            if parsed.path == "/api/state":
                qs = parse_qs(parsed.query)
                map_id = (qs.get("mapId") or [""])[0]
                map_path = (qs.get("mapPath") or [""])[0]
                if not map_id:
                    self._send_json({"ok": False, "error": "missing mapId"}, 400)
                    return
                target_file = safe_resolve(serve_root, map_path) if map_path else serve_root
                repo_root = find_repo_root_for_file(target_file or serve_root, serve_root)
                st_path = alignment_state_path(repo_root, map_id)
                if st_path.exists():
                    try:
                        state = json.loads(st_path.read_text(encoding="utf-8"))
                        self._send_json({"ok": True, "found": True, "reviewer": reviewer, "path": str(st_path), "state": state})
                        return
                    except Exception as exc:  # noqa: BLE001
                        self._send_json({"ok": False, "error": str(exc)}, 500)
                        return
                self._send_json({"ok": True, "found": False, "reviewer": reviewer, "path": str(st_path), "state": None})
                return

            if parsed.path == "/api/tree-status":
                qs = parse_qs(parsed.query)
                map_path = (qs.get("mapPath") or [""])[0]
                target = safe_resolve(serve_root, map_path) if map_path else None
                if not target or not target.exists():
                    self._send_json({"ok": False, "error": "mapPath not found"}, 404)
                    return
                nodes = walk_map_tree(target, serve_root)
                self._send_json({"ok": True, "reviewer": reviewer, "areas": [n[0] for n in nodes]})
                return

            # Static file serving (directory listing index or HTML/asset)
            req_path = parsed.path
            if req_path in {"", "/"}:
                html_files = sorted(
                    p.relative_to(serve_root).as_posix()
                    for p in serve_root.rglob("*.html")
                    if "docs/" in p.relative_to(serve_root).as_posix() and ".agents/" not in p.relative_to(serve_root).as_posix()
                )
                items = "".join(f'<li><a href="/{h}" style="color:#58a6ff;font-family:monospace;">/{h}</a></li>' for h in html_files)
                page = (
                    "<!doctype html><html><body style='background:#0d1117;color:#e6edf3;font-family:sans-serif;padding:24px;'>"
                    f"<h2>Feynman Alignment Server (Git Live Sync · Reviewer: {reviewer})</h2>"
                    f"<ul style='line-height:2'>{items or '<li>No docs/*.html maps found yet.</li>'}</ul></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return

            target = safe_resolve(serve_root, req_path)
            if not target or not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8" if (mime or "").startswith("text/") else (mime or "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(min(length, 5_000_000))
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except Exception as exc:  # noqa: BLE001
                self._send_json({"ok": False, "error": f"invalid json: {exc}"}, 400)
                return

            if parsed.path == "/api/state":
                map_id = str(body.get("mapId") or "").strip()
                map_path = str(body.get("mapPath") or "").strip()
                state = body.get("state")
                if not map_id or not isinstance(state, dict):
                    self._send_json({"ok": False, "error": "missing mapId or state"}, 400)
                    return
                target_file = safe_resolve(serve_root, map_path) if map_path else serve_root
                repo_root = find_repo_root_for_file(target_file or serve_root, serve_root)
                st_path = alignment_state_path(repo_root, map_id)
                st_path.parent.mkdir(parents=True, exist_ok=True)
                state["lastSavedBy"] = reviewer
                state["lastSavedAt"] = datetime.now(timezone.utc).isoformat()
                tmp = st_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                tmp.replace(st_path)
                self._send_json({"ok": True, "reviewer": reviewer, "savedPath": str(st_path.relative_to(serve_root))})
                return

            if parsed.path == "/api/export-all":
                map_path = str(body.get("mapPath") or "").strip()
                target = safe_resolve(serve_root, map_path) if map_path else None
                if not target or not target.exists():
                    self._send_json({"ok": False, "error": "mapPath not found"}, 404)
                    return
                nodes = walk_map_tree(target, serve_root)
                md = build_aggregated_markdown(nodes, reviewer)
                repo_root = find_repo_root_for_file(target, serve_root)
                out_md = repo_root / "docs" / "alignment" / "aggregated-feedback.md"
                out_md.parent.mkdir(parents=True, exist_ok=True)
                out_md.write_text(md, encoding="utf-8")
                self._send_json({
                    "ok": True,
                    "reviewer": reviewer,
                    "savedPath": str(out_md.relative_to(serve_root)),
                    "mapsCount": len(nodes),
                    "markdown": md,
                })
                return

            self._send_json({"ok": False, "error": "unknown endpoint"}, 404)

    return MapHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve Feynman Alignment Maps with live Git JSON auto-save & cross-map roll-up.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Workspace root directory to serve.")
    parser.add_argument("--port", type=int, default=4173, help="Loopback port (default: 4173).")
    parser.add_argument("--open", dest="open_path", default=None, help="Optional relative HTML path to open in browser.")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    handler = make_handler(root)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    actual_port = server.server_address[1]
    base_url = f"http://127.0.0.1:{actual_port}"
    print(f"✓ Feynman Map Server running at {base_url}/ (root={root}, Git Live Sync active)", flush=True)
    if args.open_path:
        url = f"{base_url}/{args.open_path.lstrip('/')}"
        print(f"  Opening {url}", flush=True)
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
