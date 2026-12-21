---
name: core-spec-visual
description: "Create right-sized specs and interactive Feynman Alignment Whiteboard maps with ? decisions, ! keystones, i glossary chips, and structured human feedback ingestion."
---

# Spec & Visual Alignment (`core-spec-visual`)

Use this skill during **Stage 1 (Frame)** to align human and AI mental models before writing code, deep research, or long-form documents.

## 1. Choose the Right Spec Depth

- **Light Spec (~20–40 lines Markdown):** Use for routine features in well-understood domains. Include:
  1. **Goal & Consumer**
  2. **Non-Goals & Hard Boundaries**
  3. **Invariants & Frozen Interface Seam** *(explicitly state `SINGLE-THREADED` or freeze exact schemas/traits to unlock parallel worktrees)*
  4. **Default-FAIL Acceptance Criteria**
- **Feynman Alignment Map (Interactive HTML):** Use for new architectures, unfamiliar domains, cross-module handoffs, or complex multi-stage plans.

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
