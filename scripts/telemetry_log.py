#!/usr/bin/env python3
"""Zero-dependency, zero-PII Behavioral Telemetry Logger (`events.jsonl`).

Appends compact structured events into `<repo>/.agents/telemetry/events.jsonl`
during normal `just` gate, handoff, sync, and guard executions.

Privacy & Security Invariant (K2):
  - Logs ONLY structured metadata (timestamp, event, repo name, outcome,
    duration_ms, error codes, counts, harness/lane, version).
  - NEVER logs prompts, file contents, diffs, emails, home paths, or secrets.
  - Fails silently (best-effort) so telemetry never blocks a Tier-1 gate.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

TELEMETRY_REL = Path(".agents/telemetry/events.jsonl")
MAX_LOG_BYTES = 2_000_000
HOME_STR = str(Path.home())


def sanitize_value(val):
    if isinstance(val, str):
        # Strip any accidental local home path prefix
        if HOME_STR and HOME_STR in val:
            return "<redacted-path>"
        return val[:160]
    if isinstance(val, list):
        return [sanitize_value(v) for v in val[:25]]
    if isinstance(val, dict):
        return {str(k)[:40]: sanitize_value(v) for k, v in list(val.items())[:20]}
    return val


def emit_event(repo: Path, event_type: str, data: dict | None = None) -> None:
    try:
        repo_root = repo.resolve()
        log_path = repo_root / TELEMETRY_REL
        log_path.parent.mkdir(parents=True, exist_ok=True)

        # Rotate if log grows beyond MAX_LOG_BYTES
        if log_path.exists() and log_path.stat().st_size > MAX_LOG_BYTES:
            backup = log_path.with_suffix(".jsonl.1")
            log_path.replace(backup)

        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": str(event_type)[:40],
            "repo": repo_root.name or "repo",
        }
        if data:
            for k, v in data.items():
                if v is not None:
                    record[str(k)[:40]] = sanitize_value(v)

        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def load_events(repo: Path) -> list[dict]:
    log_path = repo.resolve() / TELEMETRY_REL
    if not log_path.is_file():
        return []
    events: list[dict] = []
    try:
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    except Exception:  # noqa: BLE001
        return []
    return events
