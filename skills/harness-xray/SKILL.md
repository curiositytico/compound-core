---
name: core-harness-xray
description: "Generate and audit docs/harness-xray.html to inspect AGENTS.md token budgets, synced core skills, local skills, hooks, and Tier-1 gates visually."
---

# Repo Harness X-Ray (`core-harness-xray`)

Keep your repository's agent rules, skills, and guards visible and auditable instead of letting `.agents/` become an opaque junk drawer.

## Command

```bash
just xray
```

This runs `build_xray.py` and writes a live, interactive Feynman Alignment Map to `docs/harness-xray.html` (viewable in Antigravity, Safari, or Chrome).

## Audit Checklist When Reviewing the X-Ray

1. **Tier-3 Context Budget (`AGENTS.md`):**
   - Root `AGENTS.md` should stay lean (~60–150 lines) and well under Antigravity's 24 KB per-file cap.
   - Move detailed runbooks out of `AGENTS.md` into on-demand `.agents/skills/*/SKILL.md` files.
2. **Tier-2 Skill Hygiene (`.agents/skills/`):**
   - Verify `core-*` skills match `.agents/core.lock` with zero unexpected drift (`just core-status`).
   - Confirm dev-link mode is NOT accidentally left on when shipping.
3. **Tier-1 Enforcement (`justfile` + Guards):**
   - Confirm `.agents/worktrees/` is ignored in `.gitignore`.
   - Look for any prose rule repeated in `AGENTS.md` that can be promoted up to a deterministic `just check` command or shell guard.
