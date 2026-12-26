---
name: core-compound-reflect
description: "Execute Stage 5 Compounding using dual telemetry (dsh Trajectory View + Whiteboard Telemetry Digest) and the Two-Bucket Filter to upgrade local repos or compound-core."
---

# Stage 5 Compounding Ritual (`core-compound-reflect`)

Run this 5–10 minute ritual after shipping any meaningful feature, investigation, or analytical commodity so every mistake permanently upgrades the factory.

## 1. Dual-Telemetry Forensics

Inspect **both** machine execution and human steering telemetry:
- **Machine Telemetry (`dsh web` Trajectory View / build logs):** Where did agents loop, burn tokens on verbose logs, or hit ambiguous specs?
- **Human Steering Telemetry (`just telemetry` / `scripts/telemetry_digest.py`):** Run `just telemetry` to inspect **Rounds-to-Lock**, **Recommendation Override Rate** (`accepted` vs. `custom`), **Pin/Shape Steering Count**, **Dwell & Revisit Loops**, and **Glossary Lookup Hotspots** across `docs/alignment/*.state.json`.
- **Oracle Catch Ratio:** For every defect found during the cycle, ask: *Did a deterministic Tier-1 oracle catch it at 0 tokens, or did human eyeballs have to catch it?* Every human eyeball catch is a prime candidate for a new Tier-1 test or verifier check.

## 2. Apply the Two-Bucket Filter

Route every actionable lesson to exactly one bucket:
- **Bucket 1 — Local Repo (Stay Here):** Domain invariants, product architecture notes, feature regression tests, local `.agents/skills/<local-skill>/`.
- **Bucket 2 — `compound-core` (Promote Globally):** Universal skill improvements, deterministic scripts (`verify_math.py`, `build_xray.py`, `handoff_dsh.py`), shell guards, and Feynman Map Engine upgrades.

## 3. Climb the Compounding Ladder

Always prefer the highest mechanical rung possible:
1. **Tier 1 (Best — 0 tokens):** Compiler flag, linter, unit test, `verify_math.py` check, or shell guard.
2. **Tier 2 (On-Demand):** Focused `SKILL.md` playbook update.
3. **Tier 3 (Last Resort):** One concise line in root or nested `AGENTS.md` (delete an obsolete line if bloated).

## 4. Rule-of-Two Release Gate (Core Promotions Only)

Before tagging a new `compound-core` release (`v1.x.0`):
1. Run `just check` inside `compound-core`.
2. Sync into a spoke repo (`just sync-core`) and verify discovery + execution in **both** Antigravity and `dsh`.
