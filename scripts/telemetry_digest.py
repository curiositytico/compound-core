#!/usr/bin/env python3
"""Human-AI Alignment & Steering Telemetry Scorecard (`just telemetry`).

Aggregates first-class alignment telemetry from `docs/alignment/*.state.json` and
compiled/source Feynman maps (`docs/**/*.map.json`, `docs/reviews/*.review.json`,
`docs/**/*.html`) into an actionable Stage-5 Compounding scorecard:
  - Convergence & Rounds-to-Lock (avg/max rounds, multi-round maps, aligned ratio)
  - Decision & Override Mix (`?` accepted vs. custom override rate, `!` keystones, `H` history lineage)
  - Steering Signals (`👍` likes, active + archived pins/shapes, semantic stamps)
  - Attention & Cognitive Friction (cumulative dwell time, revisit loops, glossary hotspots)

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PAYLOAD_RE = re.compile(r"const INJECTED_PAYLOAD = (\{.*?\});\s*\n", re.DOTALL)
SKIP_DIRS = {".git", ".agents", "archive", "node_modules", "__pycache__", "target", "inspection-report"}


def extract_map_data_from_html(html_path: Path) -> dict | None:
    try:
        m = PAYLOAD_RE.search(html_path.read_text(encoding="utf-8", errors="replace"))
        if not m:
            return None
        payload = json.loads(m.group(1).replace("<\\/", "</"))
        return payload.get("mapData")
    except Exception:  # noqa: BLE001
        return None


def discover_repo_maps(repo: Path) -> dict[str, dict]:
    """Return {mapId: map_meta} across source JSON maps and compiled HTML maps (e.g. harness-xray.html)."""
    maps: dict[str, dict] = {}
    docs_dir = repo / "docs"
    if not docs_dir.is_dir():
        return maps

    for jf in sorted(list(docs_dir.rglob("*.map.json")) + list(docs_dir.rglob("*.review.json"))):
        if any(part in SKIP_DIRS for part in jf.parts):
            continue
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        mid = str(data.get("mapId") or jf.stem)
        maps[mid] = {
            "mapId": mid,
            "title": data.get("title") or mid,
            "source": jf.relative_to(repo).as_posix(),
            "round": int(data.get("round") or 1),
            "questions": data.get("questions") or {},
            "keystones": data.get("keystones") or {},
            "history": data.get("history") or {},
        }

    for hf in sorted(docs_dir.rglob("*.html")):
        if any(part in SKIP_DIRS for part in hf.parts):
            continue
        data = extract_map_data_from_html(hf)
        if not data:
            continue
        mid = str(data.get("mapId") or hf.stem)
        if mid not in maps:
            maps[mid] = {
                "mapId": mid,
                "title": data.get("title") or mid,
                "source": hf.relative_to(repo).as_posix(),
                "round": int(data.get("round") or 1),
                "questions": data.get("questions") or {},
                "keystones": data.get("keystones") or {},
                "history": data.get("history") or {},
            }
    return maps


def analyze_repo(repo: Path) -> dict:
    maps = discover_repo_maps(repo)
    align_dir = repo / "docs/alignment"
    states: dict[str, dict] = {}
    if align_dir.is_dir():
        for sf in sorted(align_dir.glob("*.state.json")):
            try:
                st = json.loads(sf.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            mid = sf.name[: -len(".state.json")]
            states[mid] = st
            if mid not in maps:
                maps[mid] = {
                    "mapId": mid,
                    "title": mid,
                    "source": sf.relative_to(repo).as_posix(),
                    "round": int(st.get("round") or 1),
                    "questions": {},
                    "keystones": {},
                    "history": {},
                }

    per_map: list[dict] = []
    rounds: list[int] = []
    q_total = 0
    q_resolved = 0
    accepted_count = 0
    override_count = 0
    k_total = 0
    k_reviewed = 0
    k_notes = 0
    h_total = 0

    likes_total = 0
    liked_targets: list[str] = []
    open_pins = 0
    archived_pins = 0
    open_shapes = 0
    archived_shapes = 0
    stamp_counts: dict[str, int] = {}

    dwell_ms_total = 0
    events_total = 0
    revisit_loops_total = 0
    glossary_counts: dict[str, int] = {}
    view_dwell_sec: list[tuple[str, float]] = []

    for mid in sorted(maps):
        meta = maps[mid]
        st = states.get(mid) or {}
        has_state = mid in states

        qs = meta["questions"]
        ks = meta["keystones"]
        hs = meta["history"]
        decisions = st.get("decisions") or {}
        rev_k = st.get("reviewedKeystones") or {}

        # Count questions (if standalone state fixture has decisions without map JSON, include them)
        effective_q_ids = set(qs.keys()) | set(decisions.keys())
        effective_k_ids = set(ks.keys()) | set(rev_k.keys())
        mq_total = len(effective_q_ids)
        mk_total = len(effective_k_ids)

        mq_res = 0
        for qid in effective_q_ids:
            dec = decisions.get(qid)
            if not dec:
                continue
            if qid in qs and dec.get("qText") and dec.get("qText") != qs[qid].get("question"):
                continue
            mq_res += 1
            mode = str(dec.get("mode") or "accepted").lower()
            if mode in ("custom", "override"):
                override_count += 1
            else:
                accepted_count += 1

        mk_rev = 0
        for kid in effective_k_ids:
            rk = rev_k.get(kid)
            if rk and rk.get("reviewed", True):
                mk_rev += 1
                if str(rk.get("note") or "").strip():
                    k_notes += 1

        m_round = max(int(meta.get("round") or 1), int(st.get("round") or 1))
        rounds.append(m_round)
        q_total += mq_total
        q_resolved += mq_res
        k_total += mk_total
        k_reviewed += mk_rev
        h_total += len(hs)

        m_likes = st.get("likes") or {}
        if isinstance(m_likes, dict):
            likes_total += len(m_likes)
            liked_targets.extend(f"{mid}:{t}" for t in m_likes.keys())
        elif isinstance(m_likes, list):
            likes_total += len(m_likes)

        cur_comments = st.get("comments") or []
        cur_shapes = [s for arr in (st.get("sketchesByView") or {}).values() for s in (arr or [])]
        open_pins += len(cur_comments)
        open_shapes += len(cur_shapes)

        for item in [*cur_comments, *cur_shapes]:
            for stamp in item.get("stamps") or []:
                stamp_counts[stamp] = stamp_counts.get(stamp, 0) + 1

        arch_p = 0
        arch_s = 0
        for ar in st.get("archivedRounds") or []:
            ac = ar.get("comments") or []
            ash = ar.get("sketches") or []
            arch_p += len(ac)
            arch_s += len(ash)
            for item in [*ac, *ash]:
                for stamp in item.get("stamps") or []:
                    stamp_counts[stamp] = stamp_counts.get(stamp, 0) + 1
        archived_pins += arch_p
        archived_shapes += arch_s

        tel = st.get("telemetry") or {}
        dwell_by_view = tel.get("dwellMsByView") or {}
        m_dwell_ms = sum(int(v or 0) for v in dwell_by_view.values())
        dwell_ms_total += m_dwell_ms
        for vk, ms in dwell_by_view.items():
            if ms:
                view_dwell_sec.append((f"{mid}:{vk}", round(float(ms) / 1000.0, 1)))

        visits = tel.get("visitCountsByView") or {}
        m_revisits = sum(max(0, int(c or 0) - 1) for c in visits.values())
        revisit_loops_total += m_revisits

        evs = tel.get("events") or []
        events_total += len(evs)
        for ev in evs:
            if ev.get("type") == "glossary_click" and ev.get("target"):
                gt = str(ev["target"])
                glossary_counts[gt] = glossary_counts.get(gt, 0) + 1

        is_aligned = (
            mq_res == mq_total
            and mk_rev == mk_total
            and len(cur_comments) == 0
            and len(cur_shapes) == 0
            and (has_state or (mq_total == 0 and mk_total == 0))
        )

        per_map.append({
            "mapId": mid,
            "source": meta["source"],
            "round": m_round,
            "hasState": has_state,
            "aligned": is_aligned,
            "questions": f"{mq_res}/{mq_total}",
            "keystones": f"{mk_rev}/{mk_total}",
            "history": len(hs),
            "openFeedback": len(cur_comments) + len(cur_shapes),
            "archivedFeedback": arch_p + arch_s,
            "dwellSec": round(m_dwell_ms / 1000.0, 1),
            "revisitLoops": m_revisits,
        })

    override_rate = round(override_count / q_resolved, 3) if q_resolved else 0.0
    avg_round = round(sum(rounds) / len(rounds), 2) if rounds else 0.0
    max_round = max(rounds) if rounds else 0
    multi_round_maps = sum(1 for r in rounds if r >= 2)
    aligned_maps = sum(1 for m in per_map if m["aligned"])

    sorted_glossary = sorted(glossary_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    sorted_stamps = sorted(stamp_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    top_views = sorted(view_dwell_sec, key=lambda kv: (-kv[1], kv[0]))[:5]

    recs: list[str] = []
    if aligned_maps < len(per_map) or (open_pins + open_shapes) > 0:
        recs.append(
            f"Resolve remaining alignment items ({len(per_map) - aligned_maps} unaligned map(s), "
            f"{open_pins} open pin(s), {open_shapes} open shape(s)) before running `just verify-alignment --strict`."
        )
    if q_resolved and override_rate >= 0.35:
        recs.append(
            f"Custom override rate is {round(override_rate * 100)}% ({override_count}/{q_resolved}) — "
            "inspect overridden recommendations and encode preferred defaults into `AGENTS.md` or domain `SKILL.md`."
        )
    if sorted_glossary:
        top_terms = ", ".join(f"{k}({v})" for k, v in sorted_glossary[:3])
        recs.append(
            f"Glossary lookup hotspots [{top_terms}] — consider adding inline context or card `detail` popovers where readers paused."
        )
    if any("disagree" in s.lower() for s, _ in sorted_stamps):
        recs.append(
            "Disagreement stamps recorded — ensure rejected alternatives and rationale are preserved in `history` (`H`) lineage."
        )
    if not recs:
        recs.append(
            "100% map convergence with low steering friction — pair with `dsh` Trajectory View and check your Tier-1 Oracle Catch Ratio."
        )

    # Load machine execution telemetry (.agents/telemetry/events.jsonl)
    exec_events: list[dict] = []
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import load_events  # noqa: PLC0415

        exec_events = load_events(repo)
    except Exception:  # noqa: BLE001
        exec_events = []

    gate_runs = [e for e in exec_events if e.get("event") == "gate_run"]
    gate_passes = sum(1 for e in gate_runs if e.get("passed"))
    gate_fails = len(gate_runs) - gate_passes
    by_gate: dict[str, dict[str, int]] = {}
    error_codes: dict[str, int] = {}
    for g in gate_runs:
        gname = str(g.get("gate") or "unknown")
        bucket = by_gate.setdefault(gname, {"pass": 0, "fail": 0})
        if g.get("passed"):
            bucket["pass"] += 1
        else:
            bucket["fail"] += 1
        for code in g.get("codes") or []:
            c = str(code)
            error_codes[c] = error_codes.get(c, 0) + 1

    handoffs = [e for e in exec_events if e.get("event") == "handoff_run"]
    handoff_lanes: dict[str, int] = {}
    loop_vals: list[int] = []
    hard_stops = 0
    for h in handoffs:
        ln = str(h.get("lane") or "unknown")
        handoff_lanes[ln] = handoff_lanes.get(ln, 0) + 1
        lp = int(h.get("loop") or 1)
        loop_vals.append(lp)
        if lp > 3:
            hard_stops += 1

    core_syncs = sum(1 for e in exec_events if e.get("event") == "core_sync")
    drift_incidents = sum(1 for e in exec_events if e.get("event") == "core_status" and not e.get("passed"))
    guard_triggers = sum(1 for e in exec_events if e.get("event") == "guard_trigger")

    auto_catches = gate_fails + guard_triggers
    human_catches = open_pins + archived_pins + open_shapes + archived_shapes
    total_catches = auto_catches + human_catches
    oracle_catch_ratio = round(auto_catches / total_catches, 3) if total_catches else None

    return {
        "repo": repo.name,
        "repoPath": str(repo),
        "coverage": {
            "mapsTotal": len(per_map),
            "mapsWithState": len(states),
            "mapsAligned": aligned_maps,
            "avgRound": avg_round,
            "maxRound": max_round,
            "multiRoundMaps": multi_round_maps,
        },
        "decisions": {
            "questionsTotal": q_total,
            "questionsResolved": q_resolved,
            "acceptedCount": accepted_count,
            "overrideCount": override_count,
            "overrideRate": override_rate,
            "keystonesTotal": k_total,
            "keystonesReviewed": k_reviewed,
            "keystoneNotesCount": k_notes,
            "historyCount": h_total,
        },
        "feedback": {
            "likesTotal": likes_total,
            "likedTargets": liked_targets,
            "openPins": open_pins,
            "archivedPins": archived_pins,
            "totalPins": open_pins + archived_pins,
            "openShapes": open_shapes,
            "archivedShapes": archived_shapes,
            "totalShapes": open_shapes + archived_shapes,
            "stamps": dict(sorted_stamps),
        },
        "attention": {
            "totalDwellSec": round(dwell_ms_total / 1000.0, 1),
            "totalEvents": events_total,
            "revisitLoops": revisit_loops_total,
            "glossaryHotspots": dict(sorted_glossary),
            "topDwellViews": [{"view": k, "dwellSec": v} for k, v in top_views],
        },
        "execution": {
            "eventsTotal": len(exec_events),
            "gateRunsTotal": len(gate_runs),
            "gatePassCount": gate_passes,
            "gateFailCount": gate_fails,
            "byGate": by_gate,
            "topErrorCodes": dict(sorted(error_codes.items(), key=lambda kv: (-kv[1], kv[0]))),
            "handoffsTotal": len(handoffs),
            "handoffLanes": handoff_lanes,
            "avgBounceLoop": round(sum(loop_vals) / len(loop_vals), 2) if loop_vals else 0.0,
            "hardStops": hard_stops,
            "coreSyncs": core_syncs,
            "driftIncidents": drift_incidents,
            "guardTriggers": guard_triggers,
            "oracleCatchRatio": oracle_catch_ratio,
        },
        "maps": per_map,
        "recommendations": recs,
    }


def merge_workspace(root: Path) -> dict:
    repos: list[Path] = []
    if (root / "docs").is_dir() and ((root / "justfile").is_file() or (root / ".git").exists()):
        repos.append(root)
    else:
        for child in sorted(root.iterdir()):
            if child.is_dir() and child.name not in SKIP_DIRS and (child / "docs").is_dir():
                repos.append(child)
    reports = [analyze_repo(r) for r in repos]
    return {
        "workspace": str(root),
        "repoCount": len(reports),
        "repos": reports,
    }


def format_markdown(report: dict) -> str:
    if "repos" in report:
        blocks = [f"# Workspace Alignment & Steering Telemetry ({report['repoCount']} repo(s))\n"]
        for rep in report["repos"]:
            blocks.append(format_markdown(rep))
        return "\n---\n\n".join(blocks)

    cov = report["coverage"]
    dec = report["decisions"]
    fb = report["feedback"]
    att = report["attention"]

    gloss = ", ".join(f"`{k}` ({v})" for k, v in att["glossaryHotspots"].items()) or "none"
    stamps = ", ".join(f"{k} ({v})" for k, v in fb["stamps"].items()) or "none"
    override_pct = f"{round(dec['overrideRate'] * 100)}%" if dec["questionsResolved"] else "0%"
    ex = report.get("execution") or {}
    err_codes = ", ".join(f"`{k}` ({v})" for k, v in (ex.get("topErrorCodes") or {}).items()) or "none"
    lanes = ", ".join(f"`{k}` ({v})" for k, v in (ex.get("handoffLanes") or {}).items()) or "none"
    ocr = ex.get("oracleCatchRatio")
    ocr_str = f"{round(ocr * 100)}% automated Tier-1" if ocr is not None else "n/a (0 catches logged)"

    lines = [
        f"## Alignment & Steering Telemetry — `{report['repo']}`",
        "",
        f"- **Convergence:** {cov['mapsAligned']}/{cov['mapsTotal']} maps aligned "
        f"({cov['mapsWithState']} saved state file(s)) · **Rounds-to-Lock:** avg `{cov['avgRound']}` / max `{cov['maxRound']}` "
        f"({cov['multiRoundMaps']} multi-round map(s))",
        f"- **Decisions (`?`):** {dec['questionsResolved']}/{dec['questionsTotal']} resolved "
        f"(`{dec['acceptedCount']}` accepted · `{dec['overrideCount']}` custom override · override rate `{override_pct}`)",
        f"- **Keystones (`!`) & Lineage (`H`):** {dec['keystonesReviewed']}/{dec['keystonesTotal']} keystones reviewed "
        f"({dec['keystoneNotesCount']} note(s)) · `{dec['historyCount']}` permanent `H` history decision(s)",
        f"- **Feedback Mix:** `{fb['likesTotal']}` likes · `{fb['totalPins']}` pins "
        f"({fb['openPins']} open, {fb['archivedPins']} archived) · `{fb['totalShapes']}` shapes "
        f"({fb['openShapes']} open, {fb['archivedShapes']} archived) · Stamps: {stamps}",
        f"- **Attention & Friction:** `{att['totalDwellSec']}s` cumulative dwell · `{att['totalEvents']}` events · "
        f"`{att['revisitLoops']}` revisit loop(s) · Glossary hotspots: {gloss}",
        f"- **Execution & Gates (`.agents/telemetry/`):** `{ex.get('gateRunsTotal', 0)}` gate run(s) "
        f"(`{ex.get('gatePassCount', 0)}` pass, `{ex.get('gateFailCount', 0)}` fail) · Error codes: {err_codes}",
        f"- **Handoffs & Hygiene:** `{ex.get('handoffsTotal', 0)}` handoff(s) (lanes: {lanes} · avg loop `{ex.get('avgBounceLoop', 0.0)}`) · "
        f"`{ex.get('coreSyncs', 0)}` sync(s) · `{ex.get('driftIncidents', 0)}` drift · `{ex.get('guardTriggers', 0)}` guard block(s) · **Oracle Catch Ratio:** {ocr_str}",
        "",
        "### Stage-5 Compounding Signals",
    ]
    for rec in report["recommendations"]:
        lines.append(f"- {rec}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Aggregate Human-AI Alignment & Steering Telemetry.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository root to analyze.")
    parser.add_argument("--workspace", type=Path, default=None, help="Optional workspace directory containing multiple repos.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON scorecard.")
    parser.add_argument("--save", action="store_true", help="Save Markdown snapshot to docs/alignment/telemetry-summary.md.")
    parser.add_argument("--out", type=Path, default=None, help="Optional file path to save the scorecard (.json or .md).")
    args = parser.parse_args(argv)

    repo_res = args.repo.resolve()
    report = merge_workspace(args.workspace.resolve()) if args.workspace else analyze_repo(repo_res)
    rendered = json.dumps(report, indent=2) + "\n" if args.as_json else format_markdown(report)

    if args.save:
        snap = (args.workspace.resolve() if args.workspace else repo_res) / "docs/alignment/telemetry-summary.md"
        snap.parent.mkdir(parents=True, exist_ok=True)
        snap.write_text(format_markdown(report), encoding="utf-8")

    if args.out:
        out_path = args.out.resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if out_path.suffix.lower() == ".json":
            out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        else:
            out_path.write_text(format_markdown(report), encoding="utf-8")

    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
