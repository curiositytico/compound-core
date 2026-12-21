---
name: core-arch-map
description: "Build or refresh a Living System Architecture Map (docs/architecture.html) by combining deterministic repo scanning (build_arch.py) with semantic Commodity I/O flows and linked map portals."
---

# Living System Architecture Map (`core-arch-map`)

Use this skill to give humans a clear, always-truthful visual walkthrough of how a repository works end-to-end — and how a Digital Commodity transforms across every stage.

## Hybrid Two-Step Workflow (Zero Hallucination)

1. **Step 1 — Deterministic Skeleton (Tier 1 · 0 Tokens):**
   ```bash
   python3 .agents/core-tools/scripts/build_arch.py --repo . --skeleton-out docs/architecture.skeleton.json
   ```
   This extracts real directories, line counts, file roles, and existing visual maps (`harness-xray.html`, `specs/*.map.html`, `reviews/*.review.html`) so no module path can ever be hallucinated.

2. **Step 2 — Semantic Teaching Enrichment (`docs/architecture.map.json`):**
   Build or update `docs/architecture.map.json` from the skeleton:
   - Structure L0 episodes around the **actual Commodity Transformation Flow** (`Frame → Explore → Produce → Verify → Compound`, or the app's real runtime data flow).
   - Add an **`io` block** to every L0 episode explicitly showing:
     - `input` — what artifact enters this stage
     - `transform` — what mechanism/agent processes it
     - `output` — what concrete artifact exits
     - `humanReview` — what the human verifies before advancing
   - Use **L1/L2 containers (`kind: "container"`)** and **clickable `detail: { what, why, how }`** popovers for complex subsystems.
   - Wire **`linkedMaps`** and **`kind: "linked"` cards (`href: "harness-xray.html"`, `href: "reviews/..."`)** so the human can seamlessly jump between Architecture, Harness X-Ray, Specs, and Change Reviews with automatic `← Back` navigation.

3. **Compile & Commit:**
   ```bash
   just render-map docs/architecture.map.json docs/architecture.html
   ```
