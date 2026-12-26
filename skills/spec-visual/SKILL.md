---
name: core-spec-visual
description: "Create right-sized specs and interactive Feynman Alignment Whiteboard maps with ? decisions, ! keystones, i glossary chips, and structured human feedback ingestion."
---

# Spec & Visual Alignment (`core-spec-visual`)

Use this skill during **Stage 1 (Frame)** to align human and AI mental models before writing code, deep research, or long-form documents. Visual maps exist strictly as **high-leverage checkpoint artifacts**, never as a turn-by-turn browser replacement for chat.

## 0. Pre-Execution 5-Point Alignment Brief (Fast Chat Gate)

Before launching non-trivial implementation or mutating multiple files, present a concise **5-Point Alignment Brief** in normal chat:
1. **Understood Goal & Consumer:** What problem we are solving and who consumes the output.
2. **Station Plan & Harness/Model Split:** Ordered stations (`Frame → Explore → Produce → Verify`) + which lane/model executes each station (e.g., Antigravity vs. `dsh --auto` vs. fresh auditor subagent; single-threaded vs. frozen seam).
3. **Verification Oracle:** Exact deterministic Tier-1 commands (`just check`, `just verify-math`, `just inspect-ui`) + fresh-context critique that define `PASS`.
4. **Key Assumptions & Risks:** Any unverified assumptions (retire via `core-empirical-spike` first!) or non-goals.
5. **Output Commodity:** Exact deliverable shape (code branch, ADR/research ledger, spreadsheet/memo, or visual map).

## 1. Choose the Right Spec Depth

- **Chat Brief Only:** Trivial 1-file fixes or direct questions where all 5 points above are unambiguous.
- **Light Spec (~20–40 lines Markdown):** Routine features in well-understood domains (`docs/specs/NNN.md`), capturing Goal, Station/Model Plan, Non-Goals, **Invariants & Frozen Interface Seam**, and **Default-FAIL Acceptance Criteria**.
- **Feynman Alignment Map (Interactive HTML Checkpoint):** New architectures, unfamiliar domains, cross-module handoffs, or multi-stage designs where spatial zoom and `?`/`!` review eliminate comprehension debt.

## 2. Building an Interactive Feynman Alignment Map

1. Author a clean JSON map data file (e.g., `docs/specs/NNN.map.json`) defining:
   - `title`, `subtitle`, `mapId`
   - `episodes` (manual-advance guided steps — **never auto-run**)
   - `views` (multi-level L1/L2 zoomable views with pure domain summaries — **zero meta-UI clutter**)
   - **Depth & Explainability Rule:** Never leave a card representing a complex artifact or group of items as a dead-end summary:
     - For a **group of artifacts** (e.g., 7 skills, multiple tools, or `justfile` recipes), make the card `kind: "container"` with `zoomTarget: "z_..."` leading to an L2 view.
     - For **individual complex artifacts**, add `detail: { "what": "...", "why": "...", "how": "..." }` so clicking the card opens an anchored deep-dive popover (`What It Does` · `Why It Works` · `How To Use`).
   - `questions` (`?` open design decisions with clean IDs like `q1`, `q2` and `context`, `extended`, `recommendation`, `why`)
   - `keystones` (`!` critical invariants with clean IDs like `k1`, `k2` and `summary`, `why`, `breaks`)
   - `history` (`H` calm decision audit trail records: `id`, `ep`, `title`, `version`, `date`, `reviewer`, `decision`, `fix`, optional `diffHref`) — promote applied human decisions & fixes here so future agents and humans always know *why* a choice was made.
   - **Three Empirical Visual Hygiene Laws:**
     1. **Bounded Screen Density (`<= 4` focal cards per view):** Never dump walls of cards onto a single zoom level; group deeper items into L1/L2 `container` cards or `detail` popovers.
     2. **Honest Click Affordances:** Never wire two separate buttons/regions on a card to open the exact same popover or view.
     3. **Course-Correction Lineage (`H`):** Whenever human feedback rejects or pivots away from an approach, record *why* it was rejected in `"history"` (`H`) so future sessions never repeat the detour.
   - **Self-Explanatory Prose Rule:** Never leak opaque internal chat IDs like `(Q1)` or `(Q2)` into map text; use plain domain terms linked to glossary chips (e.g., `[[frozen-seam|Frozen Interface Seam]]`).
   - Inline `[[glossary-id|Label]]` chips for domain concepts
2. Compile into a self-contained offline HTML map via `compound-core/engine/render_map.py` (or `.agents/core-tools/engine/render_map.py`):
   ```bash
   python3 .agents/core-tools/engine/render_map.py --data docs/specs/NNN.map.json --out docs/specs/NNN.map.html
   ```
3. Present the map (optionally launching `just maps` for live Git auto-save) and stop to collect feedback before mutating production files.

## 3. Ingesting Feedback & Zero-Copy-Paste Git State (`docs/alignment/`)

Feedback arrives either via pasted Markdown OR automatically saved into **`docs/alignment/<mapId>.state.json`** (and `docs/alignment/aggregated-feedback.md`) when reviewing via `just maps`:
- Read `git diff docs/alignment/` (or the pasted export) directly — zero copy-paste required when `just maps` is active.
- Lock every `ACCEPTED REC` and `CUSTOM OVERRIDE` decision into `docs/specs/NNN.md`, and promote completed decisions/fixes into `"history"` (`H`) records with reviewer name, date, and version tag.
- Incorporate `👍 Likes` as explicit design constraints to preserve.
- Resolve every pinned comment and annotated shape before starting Stage 3 (Produce).
- **If regenerating the visual map for Round N+1:** Increment `"round": N + 1` and populate `"changelog": ["..."]` in `docs/specs/NNN.map.json` before re-running `just render-map`. The engine automatically carries forward locked decisions, reviewed keystones, likes, and cumulative telemetry while auto-archiving prior-round pins and shapes off the canvas.
- Log glossary hotspots and revisit loops from the Telemetry Digest for Stage 5 compounding.
