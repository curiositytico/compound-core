# Human Operating Manual (`USER_GUIDE.md`)

A practical, step-by-step guide to building enterprise-quality **Software (Track B)**, **Investigations (Track A)**, and **Analytical/Narrative Commodities (Track C)** with **Google Antigravity** and **DeepSeek Harness (`dsh`)**.

---

## 1. Mental Model: Tool Shed vs. Houses

- **`compound-core`** (e.g., `~/work/compound-core`) is your permanent **Tool Shed (Hub)**. It holds universal skills, zero-dependency Python verification scripts, shell guards, templates, and the interactive Feynman Map Engine.
- **Every real project** you start is its own separate **House (Spoke)** in its own folder & Git repo (e.g., `~/work/invoice-parser`).
- **Two-Bucket Rule:** Domain code, business logic, and app tests stay inside each House. Universal workflow upgrades go back into `compound-core`, get tagged (`v1.x.y`), and sync cleanly into every House with one command: `just sync-core`.

---

## 2. Fresh Checkout, Setup & Starting Your First Project (~30 Seconds)

1. **Clone `compound-core` and run one-time environment setup:**
   ```bash
   git clone https://github.com/curiositytico/compound-core.git ~/projects/compound-core
   cd ~/projects/compound-core
   just setup
   ```
   `just setup` installs `playwright-core` inside `visual-inspector/` (for headless Chromium UI checks), runs `just doctor --strict` to verify `python3`, `git`, `just`, `node`, Chrome/Chromium (plus optional `dsh`), and runs the full `just check` Tier-1 gate.

2. **Bootstrap a greenfield repo OR onboard an existing repo:**
   ```bash
   cd ~/projects/compound-core

   # Option A — Brand-new project:
   just bootstrap ~/projects/<my-project> <my-project>

   # Option B — Existing Git repository (preserves existing README.md, AGENTS.md, justfile & .gitignore):
   just onboard ~/projects/<existing-repo>

   # Optional: pass `--kiro` to also sync `.kiro/skills/core-*` & `.kiro/hooks/` for Kiro IDE:
   just onboard ~/projects/<existing-repo> "" --kiro
   ```
   Bootstrap initializes Git (`main`), ignores `.agents/worktrees/` and `.agents/telemetry/`, pins `.agents/core.lock` (using a privacy-safe `~/...` path), copies all 10 `core-*` skills + zero-dependency tools, creates a lean `AGENTS.md` and `justfile` (or preserves existing ones in `onboard` mode), wires `.agents/hooks.json`, and builds `docs/harness-xray.html` (plus `docs/architecture.html` when onboarding existing code).

3. **Add your project folder in the Antigravity App (and/or DeepSeek Harness):**
   - Open the left sidebar (`◫`) → **Projects** → **New Project (`+`)** → **Add Folder** → select `~/work/<my-project>`.
   - Start a **New Conversation** inside that project.

3. **Customize `just check` for your stack:**
   Open `<my-project>/justfile` and add your stack's deterministic tests/linters (e.g., `cargo clippy -- -D warnings && cargo test`, `npm test`, `pytest`) alongside the pre-wired `verify-math`, `verify-alignment`, `check-secrets`, and `core-status`.

---

## 3. How to Run Each Track

### Track A — Investigation & Fact-Validation (Retire Unknowns First)
Use standalone for research briefs, OR before writing a risky Software Spec or data-backed document:
1. In Antigravity: *"Use `core-empirical-spike` to investigate `<topic>` and retire `<unknowns>`."*
2. The agent frames a charter (`docs/research/NNN-charter.md`), runs real 20–50 line validation scripts (`spikes/`) or primary-source fact ledgers (tagging anything untested `[UNVERIFIED]`), and runs a fresh **Skeptic** audit (`core-adversarial-review` Mode B).
3. Lock the conclusion in `docs/adr/NNN-decision.md`.

### Track B — Software Engineering (`Antigravity ⇄ Git ⇄ dsh`)
1. **Stage 1 · Frame & Align:**
   - Before non-trivial builds, your agent first gives a concise **5-Point Alignment Brief** right in chat (*Understood Goal, Station & Harness/Model Split, Verification Oracle, Risks/Assumptions, Output Commodity*).
   - Small/routine task → ask for a **Light Spec** (`docs/specs/NNN.md`, ~25 lines).
   - Complex architecture or cross-module feature → say: *"Use `core-spec-visual` to design `docs/specs/NNN.md` and an interactive Feynman Alignment Map."* (Visual maps are used strictly as high-leverage checkpoints, never for turn-by-turn chat ping-pong.)
   - Launch `just maps` (or let Antigravity start it), open `http://127.0.0.1:4173/`, resolve `?` decisions and `!` keystones, drop pins/shapes wherever anything is unclear, then tell the agent: *"Read my saved feedback from `docs/alignment/` and apply it."*
   - Commit the aligned spec to Git.
2. **Stage 3 · Produce (Pick Any of 3 Zero-Lock-In Execution Lanes):**
   - **Lane A (Inside Antigravity):** Ask Antigravity to hand off implementation to a **fresh isolated subagent** (`Workspace: "branch"`, optionally a different model) reading ONLY `docs/specs/NNN.md`.
   - **Lane B (Direct Autonomous `dsh` — No Human Copy-Paste):** Tell Antigravity to run `just handoff-dsh docs/specs/NNN.md --auto` (validates clean Git + strict spec alignment, then runs headless `dsh` inside macOS Seatbelt reusing your saved DeepSeek credentials).
   - **Lane C (Interactive `DeepSeek Harness.app` / `dsh web`):** Run `just handoff-dsh docs/specs/NNN.md`, open the repo folder in **DeepSeek Harness.app** (or run the printed `dsh web --patch ...` command), and paste the cold-pickup prompt.
   - *(Note on parallelism: stays single-threaded by default; parallel `dsh` worktrees unlock ONLY when `spec.md` declares an explicit **Frozen Interface Seam**.)*
3. **Stage 4 · Verify & Visual Change Review (3-Minute Human Merge):**
   - Open a fresh Antigravity session (or fresh subagent) and say: *"Run `core-adversarial-review` against `docs/specs/NNN.md` and build a Visual Change Review Map (`core-change-review`) under `docs/reviews/`."*
   - If the auditor finds a defect, it commits a failing regression test and bounces back to the builder (strictly capped at **max 3 loops** before human escalation).
   - Once green, open the committed `docs/reviews/<pr>.review.html` via `just maps`, inspect the syntax-colored **`+/− Diff`** tabs, check `!` risks, approve `? Sign-Off`, run `just verify-alignment --strict`, and merge to `main`!

### Track C — Analytical, Math & Narrative Commodities (Spreadsheets, Papers, Memos)
No extra repo bureaucracy — use the exact same spoke structure:
1. Run `just verify-math` (`verify_math.py`) mechanically across all `.xlsx`, `.csv`, and `.md` files (catches `#REF!`/`#DIV/0!`, mismatched pipe-table/CSV `Total` rows, and safe-AST `<!-- math-check: ... -->` assertions).
2. Run **3-Persona Adversarial Critique** (`core-adversarial-review` Mode C: *Skeptical Executive*, *Domain Peer*, *Ruthless Editor*) in a fresh session to eliminate AI prose slop.

---

## 4. Navigating Interactive Maps & Zero-Copy-Paste Reviews

Run `just maps` from any repo (or `compound-core`) and open **http://127.0.0.1:4173/**:

- **Workspace Atlas Home (`/`):** Top global alignment strip, interactive SVG **Dependency Graph** with directional arrows, collapsible **Workspace Document Tree**, `All Maps` | `Pending Only` filter, and 1-click **`📦 Export Workspace → Git`**.
- **Inside Any Map:**
  - **`⌂ Atlas`** (top-left): Always returns straight to the Workspace Atlas Home (`/`).
  - **`← Back to ...`**: Multi-hop back trail to the previous map you came from.
  - **`☰ Tree` (or press `T`)**: Collapsible left sidebar showing the entire workspace tree with live pending badges (`!`, `?`, `💬`) and 1-click jumps straight to pending items.
  - **Badges:**
    - **`?` (Amber):** Open decision waiting for your call (`Accept Recommendation` or `Custom Override`).
    - **`!` (Red):** Critical keystone invariant to review & acknowledge.
    - **`H` (Teal):** Calm, non-blocking **Decision History** audit trail (shows *who* decided, *when*, *which version*, *what changed*, and links directly to the Change Review diff).
    - **`i` (Dotted chip):** Instant concept glossary (with `← Back` stack if clicked inside another popover).
  - **Feedback Capture Combo:** Right-click anywhere, highlight any phrase to quote, hover cards for `👍` / `💬`, or click **`✎ Sketch`** (`Rect` / `Ellipse` / `Freehand`) to circle visual regions.
  - **Live Git Auto-Save:** Look for **`● Git Live Sync (<your git name>)`** in the header — every click saves automatically to `docs/alignment/<mapId>.state.json`. Just close the tab and tell your agent *"read my feedback from `docs/alignment/`"*.
  - **Offline Fallback:** Even with `just maps` stopped, opening `docs/index.html` or any `docs/**/*.html` via `file://` still works offline with build-time hydrated Git state and `localStorage` + Copy Feedback.

---

## 5. Stage 5 — Compounding & Upgrading `compound-core`

After shipping a meaningful cycle:
1. Run **`just telemetry`** (or ask an agent: *"Run `core-compound-reflect` on this session."*).
2. Inspect both `dsh web` Trajectory View (machine waste/loops), **`just telemetry`** (Rounds-to-Lock, recommendation override rate, pin/shape steering loops, glossary hotspots), and your **Oracle Catch Ratio** (converting any human-caught bug into a new deterministic Tier-1 test or `just inspect-ui` check).
3. If an upgrade belongs in **`compound-core`**:
   - Open `compound-core`, make the fix, and **add a Tier-1 test** in `tests/test_core.py`.
   - Rebuild any affected maps (`just render-map ...`, `just xray`, `just index`).
   - Run `just check && just verify-alignment --strict`.
   - Commit and tag `git tag v1.x.y`.
4. Pull the upgrade into any spoke project:
   ```bash
   cd ~/work/<my-project>
   just sync-core && just xray && just index && just check
   ```
   *(If you ever move `compound-core` to a new folder, run `just sync-core --core ~/new-path/compound-core` once to update `.agents/core.lock`, or set `COMPOUND_CORE_PATH`.)*
   *(Tip: while actively editing Core skills and testing them live in a spoke, use `just dev-link-core` to symlink temporarily, then run `just sync-core` to restore pinned copies before shipping.)*

---

## 6. Quick Troubleshooting

| Symptom | Cause & 1-Line Fix |
| :--- | :--- |
| `just check` fails with `STALE_HTML` or `STALE_XRAY` | You edited a `.map.json`, `AGENTS.md`, skill, or `justfile` without refreshing HTML. Run the exact `just render-map` or `just xray` command printed by the error. |
| `just check` fails with `UNMAPPED_MODULE` | A new top-level code folder (e.g., `crates/` or `src/`) isn't mentioned in `docs/architecture.map.json`. Add it (or add to `"ignoreModules"`). |
| `just handoff-dsh` blocks with `UNRESOLVED_ALIGNMENT` or `UNADDRESSED_FEEDBACK` | Companion visual spec has unresolved `?`/`!` or unarchived pins/shapes. Resolve them, bump `"round"`, re-render, and commit. |
| `just core-status` reports drift | A synced `.agents/skills/core-*` file was edited locally. Move universal fixes to `compound-core` and run `just sync-core`. |
| Stopping the live map server | Press `Ctrl+C` in the terminal running `just maps` (or ask Antigravity to stop the background server). |
