---
name: core-empirical-spike
description: "Run live validation spikes, micro-benchmarks, CLI/API inspections, and primary-source fact-checking ledgers before writing specs, code, or analytical documents."
---

# Empirical Spike & Fact-Validation (`core-empirical-spike`)

Use this skill during **Track A (Discovery & Investigation)** and before locking any spec with unverified technical, numerical, or domain assumptions.

## Core Mandate

Never assume CLI flags, SDK signatures, library performance, or document statistics from training memory. Empirically test against live binaries, real fixtures, or primary sources first.

## Workflow

1. **Frame a Charter (`docs/research/NNN-charter.md`):**
   - Exact decision this investigation unlocks.
   - Explicit **Knowns vs. Unknowns** table.
   - **Default-FAIL evidence bar** (what concrete proof retires each unknown).
2. **Parallel Read-Only Recon:**
   - Fan out isolated read-only lookups across official docs, source code, or primary datasets.
   - Tag every untested claim `[UNVERIFIED]` until backed by a command output, file citation, or primary URL.
3. **Execute Concrete Proof:**
   - **Technical Unknowns:** Write and run a minimal 20–50 line validation script or micro-benchmark under `spikes/` against the real dependency or fixture. Capture exact exit codes and timings.
   - **Research / Document Claims:** Build an **Evidence Ledger** (`Claim | Primary Source / Dataset | Verified Value | Date`) and run `verify_math.py` on derived numbers.
4. **Skeptic Pass & Handoff:**
   - Run `core-adversarial-review` (Research Skeptic mode) on your findings.
   - Record the final decision in `docs/adr/NNN-decision.md` (if feeding into Track B/C) or ship the verified brief.
