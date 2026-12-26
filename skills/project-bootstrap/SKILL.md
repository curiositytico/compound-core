---
name: core-project-bootstrap
description: "Bootstrap a new repository in ~5 minutes with Git hygiene, pinned compound-core sync, lean AGENTS.md, universal justfile, and live Harness X-Ray."
---

# Day-0 Project Bootstrap (`core-project-bootstrap`)

Use this skill to initialize any new software, research, or analytical commodity repo so **Antigravity** and **`dsh`** share one clean Git control plane from Commit #1.

## Fast Paths (Automated)

From inside `compound-core`:
```bash
# A. Greenfield project (new folder + Git repo in ~5 seconds)
just bootstrap /path/to/new-project my-project

# B. Existing folder or Git repo (non-destructive: preserves existing README.md, AGENTS.md, justfile & .gitignore)
just onboard /path/to/existing-repo [optional-name]
```

## What Bootstrap & Onboard Guarantee

1. **Git Hygiene:** Initializes Git (if needed) and ensures `.agents/worktrees/` is present in `.gitignore` without clobbering existing rules.
2. **Pinned Core Sync (`Q1`):** Writes `.agents/core.lock` and copies pinned `core-*` skills + zero-dependency helper scripts via `just sync-core` (which self-delegates to Hub `sync_core.py` on future upgrades).
   - Use `just dev-link-core` ONLY while actively editing `compound-core`, then return to `just sync-core` before shipping.
3. **Lean Orientation (`AGENTS.md`):** Creates a concise `AGENTS.md` on greenfield repos, or preserves your existing `AGENTS.md` untouched during `--onboard`.
4. **Universal Task Runner (`justfile`):** Creates a `justfile` exposing `just check`, `just sync-core`, `just core-status`, `just xray`, `just verify-math`, `just inspect-ui`, `just telemetry`, and `just handoff-dsh` (preserved untouched if `justfile` already exists during `--onboard`).
5. **Thin Adapters:** Wires `.agents/hooks.json` (Antigravity secret guard) and references `adapters/dsh/cordis.patch.yml` (`dsh`).
6. **Baseline Visual Proof:** Runs `build_xray.py` (`docs/harness-xray.html`) — plus `build_arch.py` (`docs/architecture.html`) when onboarding an existing codebase — so the repository is immediately inspectable and verifiable.
