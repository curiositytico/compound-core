---
name: core-project-bootstrap
description: "Bootstrap a new repository in ~5 minutes with Git hygiene, pinned compound-core sync, lean AGENTS.md, universal justfile, and live Harness X-Ray."
---

# Day-0 Project Bootstrap (`core-project-bootstrap`)

Use this skill to initialize any new software, research, or analytical commodity repo so **Antigravity** and **`dsh`** share one clean Git control plane from Commit #1.

## Fast Path (Automated)

From inside `compound-core`:
```bash
just bootstrap /path/to/new-project my-project
```

## What Day-0 Bootstrap Guarantees

1. **Git Hygiene:** Initializes Git and ensures `.agents/worktrees/` is in `.gitignore`.
2. **Pinned Core Sync (`Q1`):** Writes `.agents/core.lock` and copies pinned `core-*` skills + zero-dependency helper scripts via `just sync-core`.
   - Use `just dev-link-core` ONLY while actively editing `compound-core`, then return to `just sync-core` before shipping.
3. **Lean Orientation:** Creates a concise (~65-line) `AGENTS.md` with exact `just` commands and repo layout.
4. **Universal Task Runner:** Creates a `justfile` exposing `just check`, `just sync-core`, `just core-status`, `just xray`, `just verify-math`, and `just handoff-dsh`.
5. **Thin Adapters:** Wires `.agents/hooks.json` (Antigravity secret guard) and references `adapters/dsh/cordis.patch.yml` (`dsh`).
6. **Baseline Proof:** Runs `just xray` and `just check` before Commit #1 so the repository starts strictly green.
