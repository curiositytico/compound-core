# compound-core

The shared, tool-portable **Harness Hub** powering the 5-stage Compound Production Engine (`Frame → Explore → Produce → Verify → Compound`). Built on open AAIF conventions (`AGENTS.md` + `.agents/skills/*/SKILL.md`) and empirically validated across **Google Antigravity** and **DeepSeek Harness (`dsh 0.3.0-rc.3`)**.

- **Human Operating Manual:** [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
- **AI Agent Technical Reference:** [docs/AGENT_GUIDE.md](docs/AGENT_GUIDE.md)
- **Offline Visual Alignment Atlas:** [docs/index.html](docs/index.html)
- **Living System Architecture Map:** [docs/architecture.html](docs/architecture.html)
- **License:** [MIT](LICENSE)

---

## One-URL Agent Entry Protocol & Quickstart

> **Pointing a fresh AI agent (Antigravity, `dsh`, or Kiro) at this repository?**
> Give it `https://github.com/curiositytico/compound-core` and tell it whether to **create** a new project or **onboard** an existing one. The agent follows these 3 deterministic steps with safe defaults:
> 1. Clone into `~/projects/compound-core` (if not already present) and run `just setup` (installs `playwright-core`, verifies all tools via `just doctor --strict`, and runs `just check`).
> 2. Run `just bootstrap ~/projects/<name> <name>` (new repo) **or** `just onboard ~/projects/<repo>` (existing repo — preserves existing `README.md`, `AGENTS.md`, `justfile`, and `.gitignore`). Add `--kiro` if using Kiro IDE.
> 3. Open the spoke repo, verify `just check` exits `0`, and present a **5-Point Alignment Brief** before mutating code.

### Prerequisites
- **Required:** `python3` (`>= 3.10`), `git`, and [`just`](https://github.com/casey/just) (`brew install just`)
- **Full-Experience UI Gate:** `node` (`>= 18`), `npm`, and Google Chrome / Chromium (powers `just inspect-ui`)
- **Optional Second Harness:** `DeepSeek Harness.app` / `dsh` CLI (unlocks headless Lane B & Web Lane C; Lane A subagents run natively inside Antigravity)

### 1. Clone & Setup `compound-core`
```bash
git clone https://github.com/curiositytico/compound-core.git ~/projects/compound-core
cd ~/projects/compound-core
just setup
```
`just setup` installs `playwright-core` inside `visual-inspector/`, verifies all required + UI-gate tools via `just doctor --strict`, and executes the full `just check` Tier-1 verification suite.

### 2. Create or Onboard Your First Project
```bash
# Option A — Create a brand-new greenfield project (~5s):
just bootstrap ~/projects/my-first-project my-first-project

# Option B — Safely onboard an existing Git repository (preserves existing README.md, AGENTS.md, justfile & .gitignore):
just onboard ~/projects/existing-repo

# Add `--kiro` to either command to also sync `.kiro/skills/core-*` & `.kiro/hooks/` for Kiro IDE:
just onboard ~/projects/existing-repo "" --kiro
```
Then open `~/projects/my-first-project` (or `~/projects/existing-repo`) as your workspace in **Google Antigravity**, **DeepSeek Harness**, or **Kiro**, and run `just check`.

---

## Architecture at a Glance

### 1. The 4-Quadrant Interconnected Mental Model System
All four views compile through one reusable zero-build HTML engine (`engine/feynman-map-engine.html`), share Round-Aware Revision State, `H` Decision History badges, `☰ Tree` navigation, permanent `⌂ Atlas` Home navigation, and live Git auto-save to `docs/alignment/*.state.json`:

| Quadrant | Artifact Path | Generator / Skill | Purpose |
| :--- | :--- | :--- | :--- |
| **1. Visual Spec** *(Before Build)* | `docs/specs/NNN.map.html` | `core-spec-visual` + `render_map.py` | Align on goal, non-goals, `?` decisions, `!` keystones & Frozen Interface Seam before mutating code |
| **2. Living Architecture** *(System View)* | `docs/architecture.html` | `build_arch.py` + `core-arch-map` | Walk through real modules & the `IN → TRANSFORM → OUT · HUMAN REVIEWS` commodity lifecycle |
| **3. Change Review** *(Before Merge)* | `docs/reviews/<ref>.review.html` | `build_diff_map.py` + `core-change-review` | Review exact syntax-colored `+`/`-` diff hunks across layers with committed human sign-off |
| **4. Harness X-Ray** *(Meta View)* | `docs/harness-xray.html` | `build_xray.py` + `core-harness-xray` | Audit `AGENTS.md` byte budgets, synced vs. local skills, `just` recipes, hooks & worktree hygiene |

### 2. The 10 Universal Portable AAIF Skills (`skills/`)
Copied into spoke repositories as `.agents/skills/core-*` via `just sync-core` (all strictly quoted YAML frontmatter verified by Tier-1 tests for `dsh` + Antigravity parity):

| Skill (`core-*`) | Stage / Role |
| :--- | :--- |
| `core-project-bootstrap` | Playbook 0 — Day-0 greenfield setup (`just bootstrap`), existing-repo onboarding (`just onboard`) & `sync-core` |
| `core-empirical-spike` | Track A — Live validation scripts, CLI/API checks & primary-source fact ledgers |
| `core-spec-visual` | Stage 1 — 5-Point Chat Brief, right-sized specs, Feynman Alignment Maps, 3 Visual Hygiene Laws & `H` History |
| `core-arch-map` | System View — Hybrid deterministic + semantic Living Architecture Maps |
| `core-math-audit` | Track C — Deterministic `.xlsx`, `.csv`, and `.md` quantitative verification |
| `core-visual-inspect` | Stage 4 — 2-layer Playwright headless Chromium UI verification (`just inspect-ui`) |
| `core-adversarial-review` | Stage 4 — Fresh-context Software Audit (3 lanes, max 3× loop), Research Skeptic & 3-Persona Prose Critique |
| `core-change-review` | Stage 4 — Hybrid ground-truth Git diff hunks + visual merge sign-off under `docs/reviews/` |
| `core-harness-xray` | Observability — Auditing `AGENTS.md` budgets, skills & deterministic gates visually |
| `core-compound-reflect` | Stage 5 — Dual-telemetry forensics (`dsh` Trajectory + `just telemetry` + Oracle Catch Ratio) → Two-Bucket promotion |

### 3. Zero-Dependency Python 3 Stdlib Tooling (`scripts/`, `engine/`, `guards/`, `visual-inspector/`)
Every Python tool runs on stock macOS/Linux Python 3 with **zero third-party pip packages** (and `visual-inspector/` shares a single `playwright-core` install across all spokes via `.agents/core.lock`):

| Component | Purpose |
| :--- | :--- |
| `scripts/doctor.py` | Environment prerequisite checker (`just doctor` / `--strict`) for fresh checkouts |
| `scripts/bootstrap_project.py` | Stamps a fresh dual-harness spoke repo in ~5s (`just bootstrap`) or non-destructively onboards an existing repo (`just onboard` / `--onboard`) |
| `scripts/sync_core.py` | Pinned copy sync with SHA-256 lock (`.agents/core.lock`), single-pass Hub self-delegation, drift detection & `dev-link` mode |
| `scripts/verify_math.py` | Deterministic math verifier for `.xlsx` (OOXML XML), `.csv`, and `.md` pipe tables + safe-AST `<!-- math-check: ... -->` |
| `scripts/verify_alignment.py` | Bi-directional Tier-1 gate (`STALE_HTML`, `STALE_XRAY`, `UNMAPPED_MODULE`, `BROKEN_LINK`, `ORPHAN_BADGE` + `--strict` `UNRESOLVED_ALIGNMENT` & `UNADDRESSED_FEEDBACK`) |
| `scripts/inspect_ui.py` + `visual-inspector/` | 2-layer Playwright headless Chromium verifier (`1440×900` + `1280×800` layout/occlusion/overlaps + autonomous state crawl & dead-control audit) |
| `scripts/telemetry_digest.py` | Stage-5 Human-AI Alignment & Steering Telemetry scorecard (`just telemetry` / `--json`) across `docs/alignment/*.state.json` |
| `scripts/build_xray.py` | Scans live `AGENTS.md`, skills, hooks, `.gitignore` & `justfile` recipes into `docs/harness-xray.html` |
| `scripts/build_arch.py` | Deterministic repo module scanner + sibling map auto-linker |
| `scripts/build_diff_map.py` | Deterministic `git diff` extractor + Visual Change Review Map compiler |
| `scripts/build_index.py` | Compiles static offline Workspace Alignment Atlas (`docs/index.html`) |
| `scripts/map_server.py` | Loopback (`127.0.0.1`) Live Git Alignment Server powering `/`, `☰ Tree`, live auto-save to `docs/alignment/`, and workspace-wide export |
| `scripts/handoff_dsh.py` | Pre-flight Git/worktree/alignment/max-3×-loop gate + Mac App, `dsh web`, and `--auto` headless CLI launcher |
| `engine/feynman-map-engine.html` + `render_map.py` | Reusable interactive whiteboard engine with `sourceSha256` freshness stamps and Option D build-time state hydration |
| `guards/block-secrets.sh` | Antigravity `PreToolUse` hook + `--check-staged` credential/destructive-command blocker |
| `guards/compact-output.sh` | Context-hygiene log compressor (`✓ PASSED` on green, bounded head+tail on failure) |

### 4. Thin Harness Adapters (`adapters/`)
Only ~10–15% of the system is harness-specific:
- `adapters/antigravity/hooks.json` & `skills.json` — wires `block-secrets.sh` via Antigravity's camelCase `PreToolUse` contract.
- `adapters/dsh/cordis.patch.yml` — empirically validated overlay for `dsh 0.3.0-rc.3` (`headless` + `web` profiles), keeping `@deepseek-ai/dsh-credentials-local` enabled in headless mode so saved DeepSeek App credentials work seamlessly.

---

## Hub Commands (`justfile`)

```bash
just setup                                       # First-time setup: npm ci (playwright-core) + doctor + check
just doctor                                      # Verify Python, git, just, Node/Playwright/Chrome, and optional dsh
just check                                       # 16/16 unit tests + JSON check + verify-alignment + dsh patch validation
just verify-alignment --strict                   # Also enforce zero unresolved ?/! or active pins/shapes
just inspect-ui [target]                         # Run 2-layer Playwright headless Chromium visual & state crawler audit
just telemetry                                   # Print Stage-5 Human-AI Alignment & Steering Telemetry scorecard
just xray                                        # Rebuild docs/harness-xray.html
just index                                       # Rebuild offline docs/index.html Atlas
just maps                                        # Launch live Visual Atlas & Git Sync Server at http://127.0.0.1:4173/
just render-map <data.json> <out.html>           # Compile any Feynman Alignment Map JSON
just review-map <range> <out.html>               # Generate deterministic Visual Change Review Map from git diff
just bootstrap /path/to/new-repo my-project      # Day-0 bootstrap a new spoke repository
just onboard /path/to/existing-repo [name]       # Safely onboard an existing Git repository without overwriting files
```

---

## Release & Compounding Workflow

1. Edit universal skills, scripts, guards, or engine inside `compound-core/`.
2. Add a Tier-1 regression test in `tests/test_core.py` for every bug fixed.
3. Rebuild affected visual maps (`just render-map ...`, `just xray`, `just index`).
4. Verify **`just check`** and **`just verify-alignment --strict`** exit `0`.
5. Commit and tag a new semver release (`git tag v1.x.y`).
6. In downstream spokes, run `just sync-core && just xray && just index && just check` to pull the upgrade cleanly with zero drift.
