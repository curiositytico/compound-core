---
name: core-math-audit
description: "Deterministic Tier-1 math verification for spreadsheets (.xlsx, .csv) and analytical Markdown documents (.md) using verify_math.py."
---

# Generic Math Verification Layer (`core-math-audit`)

LLMs should never eyeball arithmetic, spreadsheet formulas, or summary tables. Run the deterministic zero-dependency `verify_math.py` oracle on every quantitative artifact.

## Command

```bash
just verify-math
# or target specific paths:
python3 .agents/core-tools/scripts/verify_math.py docs/
```

## What `verify_math.py` Enforces (Default-FAIL)

1. **Spreadsheets (`.xlsx`):**
   - Zero Excel error tokens (`#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`, `#NUM!`, `#NULL!`) across every worksheet.
   - Flags formula cells missing cached values.
2. **CSV Tables (`.csv`):**
   - Zero `NaN`, `Inf`, or Excel error tokens.
   - Automatically cross-foots any bottom row labeled `Total` / `Sum` / `Subtotal` against the rows above it.
3. **Markdown Documents (`.md`):**
   - Automatically verifies `Total` / `Sum` / `Subtotal` rows in Markdown pipe tables.
   - Evaluates explicit inline math assertions embedded in comments:
     `<!-- math-check: 120 * 12 == 1440 -->`
   - Flags leaked error strings (`#REF!`, `#DIV/0!`, `NaN`) in document prose.

## Authoring Tip

Whenever an analytical doc cites a computed ratio, growth rate, or totals table, add an explicit `<!-- math-check: ... -->` assertion next to the figure so `just verify-math` guards it forever at zero LLM token cost.
