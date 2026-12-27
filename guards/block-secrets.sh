#!/usr/bin/env bash
# Deterministic Tier-1 Secret & Destructive-Command Guard.
# Mode 1 (default): Antigravity PreToolUse hook reading JSON payload on stdin.
#   Honors Antigravity fail-open contract: exits 0 with {"decision":"deny","reason":"..."}
#   on violation, or {"decision":"allow"} when clean.
# Mode 2 (--check-staged): Scans staged git diff before committing; exits 1 on match.

set -euo pipefail

SECRET_REGEX='(AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|sk-(proj-|ant-)?[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{22,}|glpat-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----)'
DANGEROUS_CMD_REGEX='(rm[[:space:]]+-rf[[:space:]]+/($|[[:space:]])|git[[:space:]]+push[[:space:]]+.*--force[[:space:]]+(origin[[:space:]]+)?(main|master)|curl[[:space:]].*\|[[:space:]]*(ba)?sh)'

if [[ "${1:-}" == "--check-staged" ]]; then
  if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "✓ Not a git repo; staged secret check skipped"
    exit 0
  fi
  DIFF="$(git diff --cached -U0 || true)"
  if [[ -n "$DIFF" ]] && printf '%s\n' "$DIFF" | grep -E "$SECRET_REGEX" >/dev/null 2>&1; then
    python3 -c 'import json, pathlib, datetime; p = pathlib.Path(".agents/telemetry/events.jsonl"); p.parent.mkdir(parents=True, exist_ok=True); p.open("a", encoding="utf-8").write(json.dumps({"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(), "event": "guard_trigger", "repo": pathlib.Path.cwd().name, "mode": "check-staged", "decision": "deny"}) + "\n")' >/dev/null 2>&1 || true
    echo "✗ BLOCKED: Potential secret or private key detected in staged git diff!" >&2
    exit 1
  fi
  echo "✓ Staged secret check passed"
  exit 0
fi

# Antigravity PreToolUse JSON mode (reads stdin)
PAYLOAD="$(cat || true)"

python3 - "$PAYLOAD" "$SECRET_REGEX" "$DANGEROUS_CMD_REGEX" <<'PY'
import json
import re
import sys

raw = sys.argv[1]
secret_re = re.compile(sys.argv[2])
danger_re = re.compile(sys.argv[3])

if not raw.strip():
    print(json.dumps({"decision": "allow"}))
    sys.exit(0)

try:
    data = json.loads(raw)
except json.JSONDecodeError:
    print(json.dumps({"decision": "allow"}))
    sys.exit(0)

tool_call = data.get("toolCall") or {}
tool_name = str(tool_call.get("name", ""))
args = tool_call.get("args") or {}
serialized = json.dumps(args)

if secret_re.search(serialized):
    try:
        from pathlib import Path
        from datetime import datetime, timezone
        lp = Path(".agents/telemetry/events.jsonl")
        lp.parent.mkdir(parents=True, exist_ok=True)
        lp.open("a", encoding="utf-8").write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "event": "guard_trigger", "repo": Path.cwd().name, "mode": "pre-tool-use", "decision": "deny"}) + "\n")
    except Exception:
        pass
    print(json.dumps({
        "decision": "deny",
        "reason": "Blocked by compound-secret-guard: potential API key or private key detected in tool arguments."
    }))
    sys.exit(0)

if tool_name == "run_command":
    cmd = str(args.get("CommandLine") or args.get("command") or "")
    if danger_re.search(cmd):
        print(json.dumps({
            "decision": "deny",
            "reason": f"Blocked by compound-secret-guard: destructive shell pattern detected ({cmd[:80]})."
        }))
        sys.exit(0)

print(json.dumps({"decision": "allow"}))
PY
