# compound-core

The shared, tool-portable **Harness Core (Hub)** for the 5-stage Compound Production Engine (`Frame → Explore → Produce → Verify → Compound`), built on open AAIF standards (`AGENTS.md` + `.agents/skills/*/SKILL.md`) and empirically validated across **Google Antigravity** and **DeepSeek Harness (`dsh`)**.

## What Lives Here

| Directory | Purpose |
| :--- | :--- |
| `skills/` | 7 universal portable AAIF skills synced into project repos as `.agents/skills/core-*` |
| `engine/` | Reusable **Feynman Alignment Whiteboard Engine (v2.2 MLP)** + `render_map.py` compiler |
| `scripts/` | Zero-dependency Python 3 tooling (`sync_core.py`, `verify_math.py`, `build_xray.py`, `handoff_dsh.py`, `bootstrap_project.py`) |
| `guards/` | Deterministic Tier-1 shell guards (`block-secrets.sh`, `compact-output.sh`) |
| `templates/` | Clean starters for `AGENTS.md`, `justfile`, `spec.md`, `charter.md`, and `adr.md` |
| `adapters/` | Thin harness-specific configs (~10–15%): `antigravity/` (`hooks.json`, `skills.json`) and `dsh/` (`cordis.patch.yml`) |
| `glossary.json` | Canonical definitions auto-injected into Feynman Alignment Maps and Harness X-Rays |
| `tests/` | Self-test suite verifying every script, guard, and engine render path |

## Core Commands

```bash
just check                                    # Run full compound-core self-test + dsh patch validation
just xray                                     # Generate docs/harness-xray.html for compound-core itself
just bootstrap /path/to/new-repo my-project   # Day-0 bootstrap a new spoke repository
```

## Two-Bucket Promotion Rule

- **Stay Local:** Product logic, domain schemas, feature regression tests, business-specific docs.
- **Promote Here (`compound-core`):** Universal skills, deterministic scripts/guards, alignment map engine upgrades, and reusable templates. Always run `just check` and validate in BOTH Antigravity and `dsh` before tagging `v1.x.0`.
