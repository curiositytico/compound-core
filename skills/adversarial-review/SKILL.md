---
name: core-adversarial-review
description: "Fresh-context adversarial verification across all 3 tracks: Cross-Model Software Audit (max 3x bounce loop), Research Skeptic, and 3-Persona Prose Critique."
---

# Adversarial Verification (`core-adversarial-review`)

Never let the same conversation context that drafted code, research, or prose be its sole judge. Run this skill in a **fresh session** using whichever handoff lane fits best:
- **Lane A (Inside Antigravity):** Invoke a fresh isolated subagent (`invoke_subagent` with a different model/tier when available, reading ONLY `docs/specs/NNN.md`, `git diff`, and `just check` output — zero builder chat history).
- **Lane B (Direct Headless `dsh`):** Antigravity can run `just handoff-dsh docs/specs/NNN.md --auto` directly from terminal (Seatbelt sandbox + saved local credentials via `cordis.patch.yml`, zero human copy-paste).
- **Lane C (Human-Assisted App / Web):** Open the repo in `DeepSeek Harness.app` or `dsh web` for interactive inspection and Trajectory View forensics.

## Mode A — Software Cross-Model Audit (Track B · E6)

1. Read ONLY `docs/specs/NNN.md`, `git diff main...HEAD`, and deterministic `just check` output — do not rely on author chat summaries.
2. Audit strictly against **Default-FAIL** criteria:
   - Missing edge cases, panics/unwraps, silent error drops, security/injection risks, or interface seam drift.
   - For UI work, verify live rendering, interactive flows, and zero console errors.
3. **Outcome:**
   - **PASS:** Deliver a concise 3-minute Executive Risk Summary (2–4 key risks verified + evidence links) ready for human merge.
   - **FAIL (Bounded Loop — max 3×):** Write a minimal failing regression test + 5-line audit note on the branch, then hand back to the builder harness. On loop > 3, **stop immediately** and escalate to the human to fix spec ambiguity.

## Mode B — Research Skeptic (Track A)

1. Attempt to falsify every major conclusion in the investigation.
2. Flag unsupported leaps, outdated sources, cherry-picked benchmarks, or missing error bars.
3. Require either a targeted empirical spike or an explicit `[UNKNOWN]` disclosure before passing.

## Mode C — 3-Persona Adversarial Critique (Track C Narratives & Docs)

Before finalizing any launch memo, paper, strategy doc, or marketing narrative, critique the draft independently through **3 fresh hostile personas**:
1. **Skeptical Executive:** Cuts fluff, challenges ROI/strategic clarity, asks *"So what? Why now?"*
2. **Domain Peer:** Attacks technical/methodological rigor, checks assumptions, demands primary evidence.
3. **Ruthless Editor:** Eliminates AI clichés, passive voice, repetitive transitions, and bloated paragraphs.

Grade each criterion **PASS / FAIL**; revise until all three pass without losing the human's authentic voice.
