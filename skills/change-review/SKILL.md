---
name: core-change-review
description: "Generate a committed Visual Change Review Map (docs/reviews/<ref>.review.html) combining deterministic git diff hunks (build_diff_map.py) with semantic risk & merge alignment."
---

# Visual Change Review Map (`core-change-review`)

Use this skill during **Stage 4 (Verify → Human 3-Min Merge)** so humans review meaningful PRs, releases, or autonomous `dsh` branches visually instead of drowning in prose summaries or raw alphabetical diffs.

## Right-Sized Threshold (Avoid Review Fatigue)

- **Trivial diff** (1–2 files, <30 lines, obvious typo/config fix): concise text summary + `just check` output is enough.
- **Non-trivial change** (multi-file, cross-tier/module change, new feature, release tag, or autonomous `dsh` branch): generate a committed **Visual Change Review Map** under `docs/reviews/`.

## Hybrid Two-Step Workflow (Zero Hidden Files)

1. **Step 1 — Deterministic Ground-Truth Diff (Tier 1 · 0 Tokens):**
   ```bash
   python3 .agents/core-tools/scripts/build_diff_map.py --repo . --range main..HEAD --skeleton-out docs/reviews/<name>.review.json
   ```
   Every changed file, `+`/`-` line count, and real unified diff hunk (`detail.diff`) is captured mechanically from Git so no file or risky change can ever be hidden.

2. **Step 2 — Semantic Review Layer:**
   Enrich `docs/reviews/<name>.review.json` while keeping every file card and `detail.diff` intact:
   - Explain **Problem → Cross-Layer Transformation → Verification Proof** using `io: { input, transform, output, humanReview }` on each L0 step.
   - Flag behavioral risks or touched invariants as **Keystones (`!`)**.
   - Provide a clear **`?` Sign-Off / Merge Decision** (`q1`).
   - Keep `linkedMaps` pointing back to `../architecture.html` and `../harness-xray.html`.
   - If addressing Round-1 human feedback, bump `"round": 2` and add `"changelog": [...]` so Round-1 review pins auto-archive cleanly.

3. **Compile & Commit Audit Trail:**
   ```bash
   just render-map docs/reviews/<name>.review.json docs/reviews/<name>.review.html
   ```
   Commit under `docs/reviews/` as permanent proof of human understanding and sign-off.
