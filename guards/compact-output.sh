#!/usr/bin/env bash
# Deterministic Tier-1 Output Compressor (Context Hygiene Guard).
# Wraps noisy build/test commands so agents never waste tokens on 500 lines of passing logs.
# Usage: bash guards/compact-output.sh "Label" <command...>

set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: compact-output.sh <label> <command...>" >&2
  exit 2
fi

LABEL="$1"
shift

TMP_LOG="$(mktemp)"
trap 'rm -f "$TMP_LOG"' EXIT

set +e
"$@" >"$TMP_LOG" 2>&1
STATUS=$?
set -e

LINE_COUNT="$(wc -l < "$TMP_LOG" | tr -d ' ')"

if [[ $STATUS -eq 0 ]]; then
  echo "✓ ${LABEL} PASSED (${LINE_COUNT} log lines suppressed)"
  exit 0
fi

echo "✗ ${LABEL} FAILED (exit ${STATUS}, ${LINE_COUNT} lines):" >&2
if [[ "$LINE_COUNT" -le 80 ]]; then
  cat "$TMP_LOG" >&2
else
  head -n 30 "$TMP_LOG" >&2
  echo "... [$((LINE_COUNT - 70)) middle lines omitted for context hygiene] ..." >&2
  tail -n 40 "$TMP_LOG" >&2
fi
exit "$STATUS"
