#!/usr/bin/env python3
"""Zero-dependency Local Alignment Map Server & Visual Workspace Atlas (`just maps`).

Unlocks Option A + D Hybrid workflow for Chrome, Safari, Antigravity, and dsh:
  - Serves workspace HTML maps over `http://127.0.0.1:<port>/` (loopback only).
  - Auto-saves every decision, keystone, like, pin, shape, and telemetry event
    directly into Git-tracked `docs/alignment/<mapId>.state.json` (zero copy-paste!).
  - Computes live Workspace Dependency Tree (`/api/workspace-tree`) + Cross-Map
    Pending Roll-Up (`/api/tree-status`) powering both the collapsible `☰ Tree`
    drawer inside every map AND the Visual Workspace Atlas at `/`.
  - Aggregates and saves unified Multi-Map Exports (`/api/export-all` &
    `/api/export-workspace`) directly into `docs/alignment/`.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import html as html_lib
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
    for cmd in (["git", "-C", str(root), "config", "user.name"], ["git", "config", "--global", "user.name"]):
        try:
            name = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True).strip()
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


def has_hidden_segment(root: Path, target: Path) -> bool:
    try:
        rel = target.resolve().relative_to(root.resolve())
    except ValueError:
        return True
    return any(part.startswith(".") for part in rel.parts)


def is_allowed_loopback_host(host: str | None) -> bool:
    if not host:
        return True
    hostname = host.split(":", 1)[0].strip().lower()
    return hostname in {"127.0.0.1", "localhost", "[::1]", "::1"}


def is_allowed_loopback_origin(origin: str | None) -> bool:
    if not origin:
        return True
    parsed = urlparse(origin)
    return parsed.scheme in {"http", "https"} and (parsed.hostname or "").lower() in {"127.0.0.1", "localhost", "::1"}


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
    for h in (map_data.get("history") or {}).values():
        href = (h.get("diffHref") or "").split("?")[0].strip()
        if href and href not in seen:
            seen.add(href)
            out.append((h.get("title") or href, href))
    return out


def summarize_map_node(html_path: Path, serve_root: Path, is_current: bool, relative_to_dir: Path | None = None) -> tuple[dict, dict, dict] | None:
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

    rev_key = f"{int(map_data.get('round') or 1)}:{map_data.get('revision') or ''}"
    same_rev = (state.get("activeRevKey") or f"{state.get('round', 1)}:") == rev_key
    active_pins = len(state.get("comments") or []) if same_rev else 0
    active_shapes = sum(len(v) for v in (state.get("sketchesByView") or {}).values()) if same_rev else 0

    rel_from_serve = html_path.resolve().relative_to(serve_root.resolve()).as_posix()
    if relative_to_dir is not None:
        from_parts = relative_to_dir.resolve().parts
        tgt_parts = html_path.resolve().parts
        common = sum(1 for a, b in zip(from_parts, tgt_parts) if a == b)
        url_href = "/".join([".."] * (len(from_parts) - common) + list(tgt_parts[common:]))
    else:
        url_href = "/" + rel_from_serve

    area = {
        "mapId": map_id,
        "label": map_data.get("rootLabel") or map_data.get("title") or html_path.stem,
        "title": map_data.get("title") or html_path.stem,
        "quadrant": classify_quadrant(rel_from_serve, map_id),
        "href": url_href,
        "repo": repo_root.name,
        "round": int(map_data.get("round") or 1),
        "isCurrent": is_current,
        "totalQ": len(questions),
        "pendingQ": len(pending_q_ids),
        "nextQ": pending_q_ids[0] if pending_q_ids else None,
        "totalK": len(keystones),
        "pendingK": len(pending_k_ids),
        "nextK": pending_k_ids[0] if pending_k_ids else None,
        "historyCount": len(history),
        "likes": len(state.get("likes") or {}),
        "pins": active_pins,
        "shapes": active_shapes,
        "stateSaved": st_path.exists(),
    }
    return area, map_data, state


def walk_map_tree(start_html: Path, serve_root: Path) -> list[tuple[dict, dict, dict, Path]]:
    visited: set[Path] = set()
    queue: list[tuple[Path, bool]] = [(start_html.resolve(), True)]
    results: list[tuple[dict, dict, dict, Path]] = []

    while queue and len(results) < 30:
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


def scan_workspace_tree(serve_root: Path, relative_to_dir: Path | None = None) -> dict:
    serve_res = serve_root.resolve()
    skip = {".agents", ".git", "node_modules", "target", "__pycache__", "archive", "inspection-report"}
    html_files = sorted(
        p for p in serve_res.rglob("*.html")
        if p.name != "index.html"
        and "docs/" in p.relative_to(serve_res).as_posix()
        and not any(part in skip for part in p.relative_to(serve_res).parts)
    )

    nodes_by_path: dict[Path, tuple[dict, dict, dict]] = {}
    for hp in html_files:
        info = summarize_map_node(hp, serve_res, False, relative_to_dir=relative_to_dir)
        if info:
            nodes_by_path[hp.resolve()] = info

    edges: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    for hp, (area, mdata, _) in nodes_by_path.items():
        for _, href in collect_linked_hrefs(mdata):
            tgt = (hp.parent / href).resolve()
            if tgt in nodes_by_path:
                tgt_area = nodes_by_path[tgt][0]
                key = (area["href"], tgt_area["href"])
                if key not in seen_edges and key[0] != key[1]:
                    seen_edges.add(key)
                    edges.append({"from": key[0], "to": key[1], "fromId": area["mapId"], "toId": tgt_area["mapId"]})

    quad_rank = {"architecture": 0, "spec": 1, "investigation": 2, "review": 3, "xray": 4}
    all_nodes = sorted(
        (v[0] for v in nodes_by_path.values()),
        key=lambda n: (n["repo"], quad_rank.get(n["quadrant"], 9), n["label"]),
    )

    repos: dict[str, list[dict]] = {}
    for n in all_nodes:
        repos.setdefault(n["repo"], []).append(n)

    totals = {
        "maps": len(all_nodes),
        "mapsClear": sum(1 for n in all_nodes if (n["pendingQ"] + n["pendingK"] + n["pins"] + n["shapes"]) == 0),
        "pendingQ": sum(n["pendingQ"] for n in all_nodes),
        "pendingK": sum(n["pendingK"] for n in all_nodes),
        "openFeedback": sum(n["pins"] + n["shapes"] for n in all_nodes),
        "historyCount": sum(n["historyCount"] for n in all_nodes),
    }

    return {
        "ok": True,
        "reviewer": get_git_reviewer(serve_res),
        "root": serve_res.name or ".",
        "totals": totals,
        "repos": [{"name": k, "nodes": v} for k, v in repos.items()],
        "nodes": all_nodes,
        "edges": edges,
        "_raw": [(v[0], v[1], v[2], hp) for hp, v in nodes_by_path.items()],
    }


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
        "| Repo | Area / Map | Pending `?` | Pending `!` | History (`H`) | Likes | Pins | Shapes |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for area, _, _, _ in nodes:
        lines.append(
            f"| {area['repo']} | {area['label']} | {area['pendingQ']}/{area['totalQ']} | "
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


def render_atlas_html(tree_payload: dict, live_mode: bool = True) -> str:
    clean_data = {k: v for k, v in tree_payload.items() if k != "_raw"}
    clean_data["liveMode"] = live_mode
    serialized = json.dumps(clean_data, ensure_ascii=False).replace("</", "<\\/")
    title = html_lib.escape(f"Alignment Atlas — {Path(tree_payload['root']).name}")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    * {{ box-sizing: border-box; }}
    .hidden {{ display: none !important; }}
    html[data-theme="dark"] {{
      --background: #0d1117; --card: #161b22; --border: #30363d;
      --foreground: #e6edf3; --muted-foreground: #8b949e;
      --primary: #58a6ff; --primary-foreground: #0d1117;
      --secondary: #21262d; --success: #3fb950; --warning: #d29922; --error: #f85149; --chart-2: #22d3ee; --chart-3: #a371f7;
    }}
    html[data-theme="light"] {{
      --background: #f6f8fa; --card: #ffffff; --border: #d0d7de;
      --foreground: #1f2328; --muted-foreground: #59636e;
      --primary: #0969da; --primary-foreground: #ffffff;
      --secondary: #eaeef2; --success: #1a7f37; --warning: #9a6700; --error: #cf222e; --chart-2: #0891b2; --chart-3: #7c3aed;
    }}
    body {{ background: var(--background); color: var(--foreground); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 18px; }}
    .clickable {{ cursor: pointer; }}
    .atlas-edge {{ fill: none; stroke: var(--primary); stroke-width: 1.7; stroke-dasharray: 5 4; opacity: 0.6; }}
    .atlas-node:hover rect {{ stroke-width: 2.5; filter: drop-shadow(0 0 6px var(--primary)); }}
  </style>
</head>
<body>
  <div class="max-w-[1160px] mx-auto space-y-4">
    <header class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border)]">
      <div>
        <div class="text-xs font-mono uppercase tracking-wider text-[var(--primary)]">Feynman Alignment Atlas · {"● Git Live Sync" if live_mode else "Static Offline Snapshot"}</div>
        <h1 class="text-lg font-bold mt-0.5">Workspace Mental Model Tree &amp; Dependency Graph</h1>
      </div>
      <div class="flex flex-wrap items-center gap-2 text-xs font-mono">
        <button id="btn-theme" class="px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--card)] clickable">☀ Light</button>
        <div class="flex bg-[var(--card)] border border-[var(--border)] rounded-lg p-0.5">
          <button id="f-all" class="px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-bold clickable">All Maps</button>
          <button id="f-pend" class="px-2.5 py-1 rounded-md text-[var(--muted-foreground)] clickable">Pending Only</button>
        </div>
        <button id="btn-export-ws" class="{"hidden" if not live_mode else ""} px-3 py-1.5 rounded-lg border border-[var(--success)] text-[var(--success)] bg-[var(--card)] font-bold clickable">📦 Export Workspace → Git</button>
      </div>
    </header>

    <section id="summary-strip" class="grid grid-cols-2 md:grid-cols-5 gap-2.5 text-xs font-mono"></section>

    <section class="rounded-xl border border-[var(--border)] bg-[var(--card)] p-4 space-y-2">
      <div class="flex items-center justify-between">
        <h2 class="text-sm font-bold font-mono text-[var(--primary)]">Dependency Graph (Click any node to open map)</h2>
        <span class="text-xs font-mono text-[var(--muted-foreground)]">🏛 Architecture · 📐 Spec · 🔀 Review · 🔬 X-Ray</span>
      </div>
      <div id="graph-host" class="w-full overflow-x-auto"></div>
    </section>

    <section class="space-y-2.5">
      <div class="flex items-center justify-between px-1">
        <h2 class="text-sm font-bold font-mono text-[var(--primary)]">Workspace Document Tree</h2>
        <span class="text-xs font-mono text-[var(--muted-foreground)]">Click any repo header to collapse · Click any map to jump straight in</span>
      </div>
      <div id="tree-host" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
    </section>
  </div>

  <script>
    const ATLAS = {serialized};
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.dataset.theme = prefersDark ? 'dark' : 'light';
    const tBtn = document.getElementById('btn-theme');
    tBtn.textContent = prefersDark ? '☀ Light' : '☾ Dark';
    tBtn.onclick = () => {{
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      document.documentElement.dataset.theme = next;
      tBtn.textContent = next === 'dark' ? '☀ Light' : '☾ Dark';
    }};

    const Q_ICON = {{ architecture: '🏛', spec: '📐', review: '🔀', xray: '🔬', investigation: '🔎' }};
    const Q_COL = {{ architecture: 'var(--primary)', spec: 'var(--chart-2)', review: 'var(--warning)', xray: 'var(--success)', investigation: 'var(--chart-3)' }};
    let filterMode = 'all';

    function esc(s) {{ return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }}

    function renderSummary() {{
      const t = ATLAS.totals;
      const cards = [
        ['Maps Cleared', `${{t.mapsClear}} / ${{t.maps}}`, t.mapsClear === t.maps ? 'var(--success)' : 'var(--primary)'],
        ['Open Decisions (?)', String(t.pendingQ), t.pendingQ ? 'var(--warning)' : 'var(--success)'],
        ['Pending Keystones (!)', String(t.pendingK), t.pendingK ? 'var(--error)' : 'var(--success)'],
        ['Open Pins / Shapes', String(t.openFeedback), t.openFeedback ? 'var(--warning)' : 'var(--success)'],
        ['Decision History (H)', String(t.historyCount), 'var(--chart-2)']
      ];
      document.getElementById('summary-strip').innerHTML = cards.map(([lbl, val, col]) => `
        <div class="rounded-lg border border-[var(--border)] bg-[var(--card)] p-3">
          <div class="text-[var(--muted-foreground)]">${{lbl}}</div>
          <div class="text-lg font-bold mt-0.5" style="color:${{col}}">${{val}}</div>
        </div>`).join('');
    }}

    function shortNodeLabel(n) {{
      let lbl = String(n.label || '');
      const prefix = n.repo + ' ';
      if (lbl.toLowerCase().startsWith(prefix.toLowerCase())) lbl = lbl.slice(prefix.length);
      return lbl.trim() || n.label;
    }}

    function renderGraph() {{
      const repos = ATLAS.repos || [];
      const rowH = 122;
      const svgW = 1080;
      const svgH = Math.max(160, repos.length * rowH + 34);
      const posByHref = {{}};
      let rowsHtml = '';
      let nodesHtml = '';

      repos.forEach((repo, rIdx) => {{
        const y = 20 + rIdx * rowH;
        rowsHtml += `<rect x="8" y="${{y}}" width="${{svgW - 16}}" height="${{rowH - 14}}" rx="12" fill="rgba(88,166,255,0.04)" stroke="var(--border)" />`;
        rowsHtml += `<text x="22" y="${{y + 22}}" font-size="12" font-weight="700" font-family="monospace" fill="var(--primary)">📦 ${{esc(repo.name)}}</text>`;
        const nCount = repo.nodes.length || 1;
        const boxW = Math.min(238, Math.floor((svgW - 60 - (nCount - 1) * 24) / nCount));
        repo.nodes.forEach((n, i) => {{
          const nx = 24 + i * (boxW + 24);
          const ny = y + 38;
          posByHref[n.href] = {{ x: nx, y: ny, w: boxW, h: 54, cx: nx + boxW / 2, cy: ny + 27, row: rIdx }};
          const pend = n.pendingQ + n.pendingK + n.pins + n.shapes;
          const col = pend ? 'var(--warning)' : (Q_COL[n.quadrant] || 'var(--success)');
          const statusTxt = pend ? `${{n.pendingK ? n.pendingK + '! ' : ''}}${{n.pendingQ ? n.pendingQ + '? ' : ''}}${{(n.pins + n.shapes) ? '💬' + (n.pins + n.shapes) : ''}}`.trim() : '✓ Aligned';
          const jumpUrl = pend ? `${{n.href}}?focus=next-pending` : n.href;
          const cleanName = shortNodeLabel(n);
          nodesHtml += `<a href="${{esc(jumpUrl)}}" onclick="try{{sessionStorage.setItem('feynman-nav-trail-v1','[]')}}catch{{}}"><g class="atlas-node clickable">
            <rect x="${{nx}}" y="${{ny}}" width="${{boxW}}" height="54" rx="10" fill="var(--background)" stroke="${{col}}" stroke-width="1.6" />
            <text x="${{nx + 12}}" y="${{ny + 22}}" font-size="12" font-weight="700" fill="var(--foreground)">${{Q_ICON[n.quadrant] || '🗺'}} ${{esc(cleanName)}}</text>
            <text x="${{nx + 12}}" y="${{ny + 41}}" font-size="11" font-family="monospace" fill="${{pend ? 'var(--warning)' : 'var(--success)'}}">${{esc(statusTxt)}}${{n.historyCount ? ` · ${{n.historyCount}}H` : ''}}</text>
          </g></a>`;
        }});
      }});

      let edgesHtml = '';
      const edgeSet = new Set((ATLAS.edges || []).map(e => `${{e.from}}->${{e.to}}`));
      (ATLAS.edges || []).forEach(e => {{
        const a = posByHref[e.from], b = posByHref[e.to];
        if (!a || !b) return;
        const isBidirectional = edgeSet.has(`${{e.to}}->${{e.from}}`);
        if (a.row === b.row) {{
          const goRight = b.cx > a.cx;
          const x1 = goRight ? a.x + a.w : a.x;
          const x2 = goRight ? b.x : b.x + b.w;
          const curveLift = isBidirectional ? (goRight ? -22 : 22) : -24;
          const sy = a.cy + (isBidirectional ? (goRight ? -7 : 7) : 0);
          edgesHtml += `<path class="atlas-edge" marker-end="url(#atlas-arrow)" d="M ${{x1}} ${{sy}} Q ${{(x1 + x2) / 2}} ${{sy + curveLift}}, ${{x2}} ${{sy}}" />`;
        }} else {{
          const goDown = b.row > a.row;
          const y1 = goDown ? a.y + a.h : a.y;
          const y2 = goDown ? b.y : b.y + b.h;
          const cxShift = isBidirectional ? (goDown ? -16 : 16) : 0;
          edgesHtml += `<path class="atlas-edge" marker-end="url(#atlas-arrow)" d="M ${{a.cx + cxShift}} ${{y1}} C ${{a.cx + cxShift}} ${{(y1 + y2) / 2}}, ${{b.cx + cxShift}} ${{(y1 + y2) / 2}}, ${{b.cx + cxShift}} ${{y2}}" />`;
        }}
      }});

      const defs = `<defs><marker id="atlas-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="var(--primary)" /></marker></defs>`;
      document.getElementById('graph-host').innerHTML = `<svg viewBox="0 0 ${{svgW}} ${{svgH}}" class="w-full h-auto block">${{defs}}${{rowsHtml}}${{edgesHtml}}${{nodesHtml}}</svg>`;
    }}

    function renderTree() {{
      const host = document.getElementById('tree-host');
      host.innerHTML = (ATLAS.repos || []).map(repo => {{
        const list = repo.nodes.filter(n => filterMode === 'all' || (n.pendingQ + n.pendingK + n.pins + n.shapes) > 0);
        const repoPend = repo.nodes.reduce((a, n) => a + n.pendingQ + n.pendingK + n.pins + n.shapes, 0);
        return `
          <details open class="rounded-xl border border-[var(--border)] bg-[var(--card)] p-4 space-y-2.5">
            <summary class="flex items-center justify-between border-b border-[var(--border)] pb-2 cursor-pointer list-none">
              <h3 class="text-sm font-bold font-mono">▾ 📦 ${{esc(repo.name)}}</h3>
              <span class="text-xs font-mono px-2 py-0.5 rounded border" style="border-color:${{repoPend ? 'var(--warning)' : 'var(--success)'}}; color:${{repoPend ? 'var(--warning)' : 'var(--success)'}}">${{repoPend ? `${{repoPend}} pending` : '✓ 100% Aligned'}}</span>
            </summary>
            <div class="space-y-1.5 pt-1">
              ${{list.length ? list.map((n, idx) => {{
                const pend = n.pendingQ + n.pendingK + n.pins + n.shapes;
                const isRoot = n.quadrant === 'architecture';
                const branchPrefix = isRoot ? '' : (idx === list.length - 1 ? '└── ' : '├── ');
                const indent = isRoot ? '' : 'ml-3 pl-2';
                const href = pend ? `${{n.href}}?focus=next-pending` : n.href;
                return `<a href="${{esc(href)}}" onclick="try{{sessionStorage.setItem('feynman-nav-trail-v1','[]')}}catch{{}}" class="block rounded-lg border border-[var(--border)] bg-[var(--background)] px-3 py-2 hover:border-[var(--primary)] transition ${{indent}}">
                  <div class="flex items-center justify-between gap-2">
                    <div class="text-sm font-semibold truncate"><span class="font-mono text-[var(--muted-foreground)]">${{branchPrefix}}</span>${{Q_ICON[n.quadrant] || '🗺'}} ${{esc(shortNodeLabel(n))}}</div>
                    <div class="flex items-center gap-1.5 text-xs font-mono shrink-0">
                      ${{n.historyCount ? `<span class="px-1.5 py-0.5 rounded bg-[var(--secondary)] text-[var(--chart-2)]">${{n.historyCount}}H</span>` : ''}}
                      ${{n.pendingK ? `<span class="px-1.5 py-0.5 rounded bg-[var(--error)] text-white font-bold">${{n.pendingK}}!</span>` : ''}}
                      ${{n.pendingQ ? `<span class="px-1.5 py-0.5 rounded bg-[var(--warning)] text-[#0d1117] font-bold">${{n.pendingQ}}?</span>` : ''}}
                      ${{(n.pins + n.shapes) ? `<span class="px-1.5 py-0.5 rounded border border-[var(--primary)] text-[var(--primary)]">💬 ${{n.pins + n.shapes}}</span>` : ''}}
                      ${{!pend ? `<span class="text-[var(--success)] font-bold">✓</span>` : ''}}
                    </div>
                  </div>
                  <div class="text-xs font-mono text-[var(--muted-foreground)] mt-0.5">${{esc(n.quadrant)}} · round ${{n.round}} · ${{esc(n.href)}}</div>
                </a>`;
              }}).join('') : '<div class="text-xs font-mono text-[var(--success)] py-2">✓ No pending items in this repo!</div>'}}
            </div>
          </details>`;
      }}).join('');
    }}

    document.getElementById('f-all').onclick = () => {{
      filterMode = 'all';
      document.getElementById('f-all').className = 'px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-bold clickable';
      document.getElementById('f-pend').className = 'px-2.5 py-1 rounded-md text-[var(--muted-foreground)] clickable';
      renderTree();
    }};
    document.getElementById('f-pend').onclick = () => {{
      filterMode = 'pending';
      document.getElementById('f-pend').className = 'px-2.5 py-1 rounded-md bg-[var(--primary)] text-[var(--primary-foreground)] font-bold clickable';
      document.getElementById('f-all').className = 'px-2.5 py-1 rounded-md text-[var(--muted-foreground)] clickable';
      renderTree();
    }};

    const expBtn = document.getElementById('btn-export-ws');
    if (expBtn && ATLAS.liveMode) {{
      expBtn.onclick = async () => {{
        expBtn.textContent = 'Exporting...';
        try {{
          const res = await fetch('/api/export-workspace', {{ method: 'POST' }});
          const data = await res.json();
          if (data && data.ok) expBtn.textContent = `✓ Saved ${{data.mapsCount}} maps -> ${{data.savedPath}}`;
        }} catch {{ expBtn.textContent = 'Export failed'; }}
      }};
    }}

    renderSummary();
    renderGraph();
    renderTree();
  </script>
</body>
</html>"""


def make_handler(serve_root: Path):
    serve_root = serve_root.resolve()
    reviewer = get_git_reviewer(serve_root)

    class MapHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # noqa: A002
            pass

        def _send_json(self, data: dict, status: int = 200) -> None:
            raw = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if not is_allowed_loopback_host(self.headers.get("Host")):
                self.send_error(HTTPStatus.FORBIDDEN, "Forbidden host")
                return
            parsed = urlparse(self.path)
            if parsed.path == "/api/info":
                self._send_json({"ok": True, "server": "feynman-map-server", "reviewer": reviewer, "root": str(serve_root)})
                return

            if parsed.path == "/api/workspace-tree":
                tree = scan_workspace_tree(serve_root)
                self._send_json({k: v for k, v in tree.items() if k != "_raw"})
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
                rel_st = st_path.relative_to(serve_root).as_posix() if st_path.is_relative_to(serve_root) else st_path.name
                if st_path.exists():
                    try:
                        state = json.loads(st_path.read_text(encoding="utf-8"))
                        self._send_json({"ok": True, "found": True, "reviewer": reviewer, "path": rel_st, "state": state})
                        return
                    except Exception as exc:  # noqa: BLE001
                        self._send_json({"ok": False, "error": str(exc)}, 500)
                        return
                self._send_json({"ok": True, "found": False, "reviewer": reviewer, "path": rel_st, "state": None})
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

            req_path = parsed.path
            if req_path in {"", "/"}:
                tree = scan_workspace_tree(serve_root)
                page = render_atlas_html(tree, live_mode=True).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(page)
                return

            target = safe_resolve(serve_root, req_path)
            if not target or has_hidden_segment(serve_root, target) or not target.exists() or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8" if (mime or "").startswith("text/") else (mime or "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self) -> None:  # noqa: N802
            if not is_allowed_loopback_host(self.headers.get("Host")) or not is_allowed_loopback_origin(self.headers.get("Origin")):
                self._send_json({"ok": False, "error": "forbidden cross-origin or non-loopback request"}, 403)
                return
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

            if parsed.path == "/api/export-workspace":
                tree = scan_workspace_tree(serve_root)
                nodes = tree["_raw"]
                md = build_aggregated_markdown(nodes, reviewer)
                first_repo = find_repo_root_for_file(nodes[0][3], serve_root) if nodes else serve_root
                out_md = first_repo / "docs" / "alignment" / "workspace-aggregated-feedback.md"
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
    parser = argparse.ArgumentParser(description="Serve Feynman Alignment Maps with Visual Atlas, live Git auto-save & cross-map roll-up.")
    parser.add_argument("--root", type=Path, default=Path("."), help="Workspace root directory to serve.")
    parser.add_argument("--port", type=int, default=4173, help="Loopback port (default: 4173).")
    parser.add_argument("--open", dest="open_path", default=None, help="Optional relative HTML path to open in browser.")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    handler = make_handler(root)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    actual_port = server.server_address[1]
    base_url = f"http://127.0.0.1:{actual_port}"
    print(f"✓ Feynman Map Server running at {base_url}/ (root={root}, Visual Atlas + Git Live Sync active)", flush=True)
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
