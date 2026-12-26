---
name: core-visual-inspect
description: "Empirically audit any HTML UI, web app, or interactive map in real headless Chromium using the 2-layer Playwright Visual Inspector (layout, occlusion, overlaps, autonomous crawl, dead buttons, and screenshots)."
---

# Visual UI & Interaction Verification (`core-visual-inspect`)

Never declare an interactive HTML artifact, dashboard, or web app "done" based on static code reading alone. Run the deterministic 2-layer Playwright Visual Inspector in real headless Chromium and visually inspect captured screenshots before handing off to a human.

## When to Use
- After building or editing any HTML prototype, alignment map, studio view, or frontend web UI.
- Before claiming layout fixes, modal/sheet fixes, theme switches, or button interaction fixes are complete.
- Whenever a human reports visual overlap, clipping, dead controls, or broken state transitions.

## Execution Command (0-Setup in Hub & Synced Spokes)
Run from the repository root:
```bash
just inspect-ui <target.html-or-dir>
```
Or invoke directly with custom output / crawl limits:
```bash
python3 .agents/core-tools/scripts/inspect_ui.py --repo . --target <path-or-url> --out <report-dir> --max-clicks 120
```
Pass `--no-crawl` for fast Layer-1-only checks (desktop `1440×900` + laptop `1280×800` layout, overflow, occlusion, overlaps, and zero console/page errors).

## What the 2-Layer Inspector Enforces
1. **Layer 1 (Layout & Runtime Integrity):**
   - Verifies non-blank render, zero horizontal overflow (`<= 4px`), zero occluded controls, zero overlapping sibling buttons, and zero runtime `pageerror` / `console.error` / failed requests at both `1440×900` and `1280×800`.
2. **Layer 2 (Autonomous Exploratory State Crawler):**
   - Discovers clickable controls, respects open modal/drawer focus scopes (`[role='dialog'].open`), exercises form inputs and Light/Dark toggles, audits every newly reached sub-state, and flags dead/no-op controls.

## Mandatory Visual Sign-Off & Hygiene Rules
- Exit code `0` (`PASS`) is necessary, **not** sufficient on its own for high-craft UIs.
- Always open at least 2 key screenshots from `<report-dir>/screenshots/` (e.g., default state + Light/open-sheet state) to visually verify typography, SVG label spacing, and polish before reporting done.
- Enforce **Bounded Screen Density** (`<= 4` focal cards per view; push extra depth into progressive zoom/popovers) and **Honest Click Affordances** (never wire multiple buttons on one card to the exact same destination).
