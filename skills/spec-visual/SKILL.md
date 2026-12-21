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
   - `views` (zoomable L1/L2 detail cards with domain summaries — **zero meta-UI clutter**)
   - `questions` (`?` open design decisions with `context`, `extended`, `recommendation`, `why`)
   - `keystones` (`!` critical invariants with `summary`, `why`, `breaks`)
   - Inline `[[glossary-id|Label]]` chips for domain concepts
2. Compile into a self-contained offline HTML map via `compound-core/engine/render_map.py` (or `.agents/core-tools/engine/render_map.py`):
   ```bash
   python3 .agents/core-tools/engine/render_map.py --data docs/specs/NNN.map.json --out docs/specs/NNN.map.html
   ```
3. Present the map and stop to collect the user's exported feedback before mutating production files.

## 3. Ingesting Exported Human Feedback

When the human pastes back their `Overall Feedback` export:
- Lock every `ACCEPTED REC` and `CUSTOM OVERRIDE` decision into `docs/specs/NNN.md`.
- Incorporate `👍 Likes` as explicit design constraints to preserve.
- Resolve every pinned comment and annotated shape before starting Stage 3 (Produce).
- Log glossary hotspots and revisit loops from the Telemetry Digest for Stage 5 compounding.
