# compound-core — Agent Orientation

You are working inside **`compound-core`**, the shared Hub repository synced into downstream spoke projects via `.agents/core.lock` and `just sync-core`.

## Commands (Deterministic Tier-1)

- `just check` — Run the full self-test suite (`tests/test_core.py`), validate `adapters/dsh/cordis.patch.yml` against local `dsh`, and verify all JSON/skill frontmatter.
- `just test` — Run Python unit tests (`python3 -m unittest discover -s tests -v`).
- `just xray` — Generate `docs/harness-xray.html` inspecting this repo's harness topology.
- `just bootstrap <target_dir> <project_name>` — Day-0 bootstrap a new spoke repository pinned to this Hub.
- `just smoke-dsh-patch` — Validate `adapters/dsh/cordis.patch.yml` via `dsh --profile headless --patch ... --dump-config`.

## Directory Map

- `skills/<name>/SKILL.md` — Universal AAIF skills copied into spoke repos as `.agents/skills/core-<name>/`. Keep each `SKILL.md` focused, high-altitude, and free of vendor lock-in.
- `engine/` — Reusable Feynman Alignment Whiteboard (`feynman-map-engine.html`) and JSON-to-HTML compiler (`render_map.py`).
- `scripts/` — Zero-dependency Python 3 stdlib tools (`sync_core.py`, `verify_math.py`, `build_xray.py`, `handoff_dsh.py`, `bootstrap_project.py`).
- `guards/` — Shell guards (`block-secrets.sh` for Antigravity `PreToolUse` + staged git checks; `compact-output.sh` for noisy test runners).
- `templates/` — Starter files stamped out by `bootstrap_project.py`.
- `adapters/` — Thin harness-specific configs (`antigravity/`, `dsh/`). Never let harness-specific logic bleed into `skills/`.
- `glossary.json` — Shared concept glossary injected into interactive visual specs and Harness X-Rays.

## Hard Invariants

1. **Zero third-party Python dependencies:** Every script under `scripts/` and `engine/` must run on stock macOS/Linux Python 3 stdlib.
2. **Dual-harness portability:** Skills under `skills/` must work identically in Antigravity and `dsh` without assuming proprietary tools.
3. **Empirically validate before claiming green:** Run `just check` after every change; never modify `adapters/dsh/cordis.patch.yml` without passing `just smoke-dsh-patch`.
4. **Two-Bucket discipline:** Only universal process/tooling belongs in `compound-core`. Project-specific domain rules belong in spoke repos.
5. **Preserve `.agents/worktrees/` in `.gitignore`:** Never commit linked `dsh` worktrees.
