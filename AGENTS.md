# compound-core — Agent Orientation

You are working inside **`compound-core`**, the shared Hub repository synced into downstream spoke projects via `.agents/core.lock` and `just sync-core`. For full JSON map schemas, alignment state contracts, and harness quirks, read `docs/AGENT_GUIDE.md` on demand.

## One-URL Agent Entry Protocol (If User Pointed You Here From Scratch)

1. Ensure this Hub is cloned (default `~/projects/compound-core`) and run `just setup` (installs `playwright-core`, checks tools via `just doctor --strict`, runs `just check`).
2. To create a new project: `just bootstrap ~/projects/<name> <name>` (add `--kiro` for Kiro IDE).
3. To onboard an existing repo non-destructively: `just onboard ~/projects/<repo>` (preserves existing `README.md`, `AGENTS.md`, `justfile`, `.gitignore`). Then switch to that spoke repo and run `just check`.

## Deterministic Tier-1 Commands

- `just setup` — First-time checkout setup (`npm ci` inside `visual-inspector/`, `just doctor`, and `just check`).
- `just doctor` — Verify environment prerequisites (`python3 >= 3.10`, `git`, `just`, `node >= 18`, `playwright-core`, Chrome/Chromium, optional `dsh`).
- `just check` — Full Hub gate: 16 unit test suites (`tests/test_core.py`, including live Chromium Playwright checks), JSON validation, `just verify-alignment`, and live `dsh` patch check (`headless` + `web`).
- `just inspect-ui [target]` — Run the 2-layer Playwright Visual Inspector (`visual-inspector/`) in real headless Chromium (`1440×900` + `1280×800` layout, occlusion, overlaps, autonomous state crawl, dead controls).
- `just telemetry` — Aggregate Human-AI alignment & steering telemetry (`scripts/telemetry_digest.py`) across `docs/alignment/*.state.json`.
- `just verify-alignment` — Enforces Commodity → Model freshness (`STALE_HTML`, `STALE_XRAY`, `UNMAPPED_MODULE`, `BROKEN_LINK`, `ORPHAN_BADGE`). Pass `--strict` to also block unresolved `?`/`!` or active pins/shapes.
- `just test` — Run Python unit tests (`python3 -m unittest discover -s tests -v`).
- `just xray` — Rebuild `docs/harness-xray.html` from live repo files.
- `just index` — Rebuild static offline Workspace Atlas (`docs/index.html`).
- `just maps` — Start local loopback server (`http://127.0.0.1:4173/`) for Visual Atlas + zero-copy-paste auto-save to `docs/alignment/`.
- `just render-map <data.json> <out.html>` — Compile any Feynman Alignment Map JSON with `sourceSha256` stamp and Option D state hydration.
- `just review-map <range> <out.html>` — Generate ground-truth Visual Change Review Map from a git range.
- `just bootstrap <target_dir> <project_name>` — Day-0 bootstrap a new spoke repository pinned to this Hub.
- `just onboard <target_dir> [project_name]` — Safely onboard an existing folder or Git repo without overwriting existing `README.md`, `AGENTS.md`, or `justfile`.
- `just smoke-dsh-patch` — Validate `adapters/dsh/cordis.patch.yml` against installed `dsh` (`headless` + `web`).

## Directory Map

- `skills/<name>/SKILL.md` — 10 universal AAIF skills copied into spokes as `.agents/skills/core-<name>/`. Always quote `description: "..."` (strict YAML required by `dsh`).
- `visual-inspector/` — Reusable 2-layer Playwright Visual Inspector (`inspect.mjs` + `lib/`) invoked via `scripts/inspect_ui.py` (`just inspect-ui`) from both Hub and synced spokes.
- `engine/` — Reusable Feynman Alignment Whiteboard (`feynman-map-engine.html`) and compiler (`render_map.py`).
- `scripts/` — Zero-dependency Python 3 stdlib tooling (`doctor.py`, `bootstrap_project.py`, `sync_core.py`, `verify_math.py`, `verify_alignment.py`, `telemetry_digest.py`, `inspect_ui.py`, `build_xray.py`, `build_arch.py`, `build_diff_map.py`, `build_index.py`, `map_server.py`, `handoff_dsh.py`).
- `guards/` — Shell guards (`block-secrets.sh`, `compact-output.sh`).
- `templates/` — Starter files stamped out by `bootstrap_project.py`.
- `adapters/` — Thin harness-specific configs (`antigravity/hooks.json`, `dsh/cordis.patch.yml`).
- `docs/` — Human & agent guides (`USER_GUIDE.md`, `AGENT_GUIDE.md`), `architecture.map.json` + compiled `.html` maps, `reviews/`, and `alignment/*.state.json`.
- `glossary.json` — Shared concept definitions injected into all visual maps.
- `tests/test_core.py` — Tier-1 regression suite guarding every script, guard, strict YAML rule, link integrity, and engine invariant.

## Execution & Handoff Lanes (Zero Vendor Lock-In)

1. **In-Antigravity Fresh Subagent:** Spawn an isolated subagent (`Workspace: "branch"` or `"inherit"`, optionally a different model) reading ONLY the committed spec and `git diff`.
2. **Direct Autonomous `dsh`:** Invoke headless `dsh` directly inside Seatbelt via `just handoff-dsh <spec> --auto` (`cordis.patch.yml` reuses saved credentials; launcher `--patch` MUST precede headless app-args).
3. **Human-Assisted App / Web:** Open in `DeepSeek Harness.app` or `dsh web --patch ...`.

## Hard Invariants

1. **Zero third-party Python dependencies:** Every script under `scripts/` and `engine/` runs on stock Python 3 stdlib.
2. **Dual-harness portability:** Skills in `skills/` must work identically in Antigravity and `dsh` (quoted YAML descriptions, zero proprietary assumptions).
3. **Bi-directional alignment freshness:** After editing `AGENTS.md`, skills, `justfile`, `engine/`, or any `.map.json`, always re-run affected map compilers (`just render-map`, `just xray`, `just index`) and verify `just check` exits `0`.
4. **Zero-copy-paste human feedback:** When the user reviews via `just maps`, read `git status` / `docs/alignment/*.state.json` directly, promote resolved decisions into `"history"` (`H`) records, and bump `round` / `revision`.
5. **Checkpoints over chat-replacement UI:** Present a concise 5-Point Alignment Brief in chat before non-trivial work, and reserve interactive Feynman Alignment Maps for high-leverage checkpoints (Specs, Architecture, Diff Reviews, X-Ray) — never turn-by-turn browser chat loops.
6. **Two-Bucket discipline & Git hygiene:** Keep only universal process/tooling here; never commit `.agents/worktrees/` or secrets.
