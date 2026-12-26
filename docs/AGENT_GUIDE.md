# AI Agent Technical Reference (`AGENT_GUIDE.md`)

On-demand technical manual for **Google Antigravity**, **DeepSeek Harness (`dsh`)**, and future AAIF agents operating inside `compound-core` or any synced spoke repository.

---

## 1. Dual-Harness Compatibility Contracts (Empirically Verified)

| Surface | Antigravity | DeepSeek Harness (`dsh 0.3.0-rc.3`) | Mandatory Agent Rule |
| :--- | :--- | :--- | :--- |
| **Repo Orientation** | Root + nested `AGENTS.md` (24 KB/file cap, 20k-token aggregate) | `@deepseek-ai/dsh-agent-instructions` (`maxBytes: 65536`) | Keep root `AGENTS.md` lean (~60–120 lines); put deep docs in `docs/` |
| **Skills Discovery** | `.agents/skills/<name>/SKILL.md` (lenient YAML) | `@deepseek-ai/dsh-skill-filesystem` (**strict YAML!**) | **ALWAYS wrap `description: "..."` in double quotes.** Unquoted `: ` silently drops the skill in `dsh`! |
| **Git Worktrees** | Optional branch/share workspaces | `.agents/worktrees/` (`ctx.worktrees`) | `.agents/worktrees/` **MUST** remain in `.gitignore` of every repo |
| **Antigravity Hooks** | `.agents/hooks.json` — top-level keys are **named hooks** (NOT `"hooks": {...}`) | Ignored | `PreToolUse` scripts exit `0` and print `{"decision":"deny","reason":"..."}` or `{"decision":"allow"}` |
| **dsh Patch Overlay** | Ignored | `adapters/dsh/cordis.patch.yml` (array of patch entries) | Patch `config` replaces the **entire** entry config (not deep-merged). Always test on both `headless` and `web` via `just smoke-dsh-patch` |
| **dsh CLI Flag Order** | N/A | `dsh --profile <name> [--patch <file>] [app-args...] [prompt]` | Launcher flags (`--patch`) **MUST precede** app-args (`--permission-mode`, `--approval-policy`, `--json`). `tui` profile is NOT shipped on macOS Desktop installs (`web` and `headless` ARE shipped) |
| **dsh Headless Auth** | N/A | `@deepseek-ai/dsh-headless` disables `credentials` by default | `cordis.patch.yml` explicitly sets `id: credentials`, `disabled: false` so `just handoff-dsh <spec> --auto` reuses saved macOS App API keys automatically |

---

## 2. Feynman Alignment Map JSON Schema (`*.map.json` / `*.review.json`)

Compile any JSON map into a standalone HTML artifact via `just render-map <data.json> <out.html>`.

### Top-Level Fields
```json
{
  "mapId": "unique-kebab-id",
  "round": 1,
  "revision": "v1.0.0-r1",
  "changelog": ["Summary of fixes applied since prior round (triggers dismissible banner)"],
  "kicker": "Short uppercase subtitle",
  "title": "Human-readable map title",
  "rootLabel": "Short breadcrumb & Atlas label",
  "mapFile": "docs/specs/001-feature.map.html",
  "ignoreModules": [],
  "linkedMaps": [
    { "label": "System Architecture", "href": "../architecture.html" }
  ],
  "lanes": [
    { "label": "LANE NAME", "sub": "Short role", "color": "var(--primary)" }
  ],
  "questions": {
    "q1": {
      "id": "q1", "ep": 0, "shortTitle": "Concise Title",
      "question": "Clear decision question?",
      "context": "...", "extended": "...", "recommendation": "...", "why": "..."
    }
  },
  "keystones": {
    "k1": {
      "id": "k1", "ep": 0, "title": "Critical Invariant",
      "summary": "...", "why": "...", "breaks": "..."
    }
  },
  "history": {
    "h1": {
      "id": "h1", "ep": 0, "title": "Past Decision Title",
      "version": "v1.3.0", "date": "2026-12-21", "reviewer": "Maintainer",
      "decision": "What was locked in.", "fix": "How it was implemented.",
      "diffHref": "reviews/v1.3.0.review.html"
    }
  },
  "episodes": [
    {
      "id": "e0", "short": "1 · Frame", "title": "Full Step Title",
      "driver": "Actor / Tool", "badge": "Short Pill", "color": "var(--primary)", "lane": 0,
      "nodeTitle": "Compact Node Title", "nodeSub": "Short subtitle",
      "teach": "Rich text with `code` and [[frozen-seam|Glossary Chip]].",
      "io": {
        "input": "Input artifact", "transform": "Mechanism",
        "output": "Output artifact", "humanReview": "What human checks"
      },
      "labTitle": "MICRO-LAB TITLE",
      "labSteps": [{ "label": "In", "sub": "Sub", "color": "var(--primary)" }],
      "labLoop": { "fromIdx": 1, "toIdx": 0, "label": "Retry (max 3x)", "color": "var(--warning)" },
      "questionId": "q1", "keystoneId": "k1", "historyId": "h1", "zoomId": "z0"
    }
  ],
  "returnLoops": [{ "fromEp": 2, "toEp": 1, "label": "Audit Return (max 3x)", "color": "var(--error)" }],
  "views": {
    "z0": {
      "id": "z0", "mapFile": "docs/specs/001-feature.map.html", "parent": null, "epIdx": 0, "label": "1 · Frame",
      "title": "Zoom Header", "subtitle": "Pure domain summary (no meta-UI instructions)",
      "cards": [
        {
          "id": "c1", "title": "Group Card", "tag": "Container", "color": "var(--primary)",
          "kind": "container", "zoomTarget": "z0_sub", "body": "..."
        },
        {
          "id": "c2", "title": "Leaf Card", "tag": "Detail", "color": "var(--success)",
          "kind": "leaf", "historyId": "h1", "body": "...",
          "detail": { "what": "...", "why": "...", "how": "...", "diff": "@@ -1 +1 @@\n-old\n+new" }
        },
        {
          "id": "c3", "title": "Linked Map Portal", "tag": "Linked Model", "color": "var(--success)",
          "kind": "linked", "href": "../architecture.html", "body": "..."
        }
      ]
    }
  }
}
```

### Mandatory Map Authoring Invariants
- **Checkpoints Only (Not Chat Replacement):** Present a fast **5-Point Alignment Brief** in chat before mutating files, and author interactive Feynman Maps strictly for high-leverage checkpoints (Specs, Architecture, Change Reviews, X-Ray).
- **Three Visual Hygiene Laws:** (1) Bounded Screen Density (`<= 4` focal cards per view; push deeper items into L1/L2 containers or `detail` popovers), (2) Honest Click Affordances (never wire multiple buttons on one card to the exact same destination), and (3) Course-Correction Lineage (`H` records capturing *why* rejected paths were ruled out).
- **Clean IDs:** Use `q1`, `k1`, `h1` (never opaque prefixed IDs like `x_k1`). Never leak internal chat question numbers like `(Q2)` into prose — use plain domain terms with glossary chips (`[[frozen-seam|Frozen Interface Seam]]`).
- **No Orphan Badges:** Every key in `questions` and `keystones` MUST be referenced by at least one `episode` (`questionId`/`keystoneId`) or card.
- **Valid Relative `href`s:** Every `linkedMaps[].href`, card `href`, and `history[].diffHref` is relative to the compiled `.html` file's directory and MUST exist on disk.
- **Allowlisted Tailwind CDN:** `feynman-map-engine.html` MUST reference `https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js` and never declare color fallbacks on `:root` (standalone themes attach via `html[data-standalone]`).
- **Empirical Browser Verification (`core-visual-inspect`):** Run `just inspect-ui <target.html>` whenever editing `engine/feynman-map-engine.html` or building any custom interactive HTML artifact.

---

## 3. Zero-Copy-Paste Alignment State Protocol (`docs/alignment/`)

When the human reviews maps via `just maps` (`http://127.0.0.1:4173/`), `map_server.py` atomically writes every change to `docs/alignment/<mapId>.state.json` (and optional aggregated exports to `docs/alignment/aggregated-feedback.md` or `workspace-aggregated-feedback.md`).

### How Agents Ingest Saved Feedback
1. Run `git status docs/alignment/` and read modified `.state.json` files (or `workspace-aggregated-feedback.md`).
2. Check:
   - `decisions` (`accepted` vs `custom`)
   - `reviewedKeystones` (`reviewed`, `note`)
   - `likes` (preserve these patterns!)
   - `comments` (active Pins — `view`, `target`, `quote`, `stamps`, `text`)
   - `sketchesByView` (active Shapes — `touchedTargets`, `note`, `stamps`)
   - `overallFeedbackMd` (non-template notes)
   - `telemetry` (dwell time, revisit loops, glossary hotspots for Stage 5 compounding)
3. After applying fixes:
   - Promote locked decisions/fixes into `"history"` (`H`) records using `lastSavedBy` as `reviewer` and the current date/version.
   - Increment `"round"` (or update `"revision"`) and populate `"changelog": [...]` in the `.map.json`.
   - Re-render (`just render-map ...`, `just xray`, `just index`) — on next load, the engine automatically archives resolved pins/shapes into `archivedRounds` while preserving decisions, keystones, likes, and cumulative telemetry.

---

## 4. `verify_alignment.py` Error Codes & Mechanical Remediation

| Error Code | Mode | Meaning & Exact Fix |
| :--- | :--- | :--- |
| `STALE_HTML` | `just check` | Compiled `.html` missing or `sourceSha256` differs from `.map.json` + engine template → run `just render-map <json> <html` |
| `STALE_XRAY` | `just check` | `AGENTS.md`, skills, hooks, `.gitignore`, or `justfile` changed without rebuilding X-Ray → run `just xray` |
| `UNMAPPED_MODULE` | `just check` | Active top-level module directory (`crates/`, `src/`, `scripts/`, etc.) missing from `docs/architecture.*` → update `docs/architecture.map.json` (or `ignoreModules`) and re-render |
| `BROKEN_LINK` | `just check` | Relative `.html` `href` in a map JSON does not exist on disk → fix path or compile target map first |
| `ORPHAN_BADGE` | `just check` | A `?` or `!` ID is defined in `questions`/`keystones` but never attached to an episode/card → attach `questionId`/`keystoneId` |
| `UNRESOLVED_ALIGNMENT` | `--strict` / `handoff-dsh` | Pending `?` decision or `!` keystone in `docs/alignment/<mapId>.state.json` → stop and get human alignment before building/merging |
| `UNADDRESSED_FEEDBACK` | `--strict` / `handoff-dsh` | Active pins/shapes still open on the current map revision → apply fixes, bump `round`/`revision`, re-render |

---

## 5. Multi-Agent Handoff Rules (3 Lanes)

1. **Lane A — Fresh Antigravity Subagent:** Use `invoke_subagent` (`TypeName: "self"`, `Workspace: "branch"` or `"inherit"`, optionally different `Model`). Pass ONLY the repo path, committed `docs/specs/NNN.md`, and objective verification commands—never leak builder chat history into an auditor.
2. **Lane B — Direct Headless `dsh`:** Run `just handoff-dsh docs/specs/NNN.md --auto`. Enforces clean Git tree, `.agents/worktrees/` ignore rule, and strict visual spec alignment before spawning Seatbelt `dsh`. For audit returns, pass `--mode audit-return --loop <1|2|3>` (hard-stops at loop 4 with exit `2`).
3. **Lane C — Human-Assisted App / Web:** Run `just handoff-dsh docs/specs/NNN.md` and present the printed prompt/command to the human.
