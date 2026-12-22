# Aggregated Multi-Map Alignment Export

- **Reviewer:** Maintainer
- **Generated:** 2026-12-22 01:09 UTC
- **Maps Covered:** 7

## Cross-Map Pending Summary
| Repo | Area / Map | Pending `?` | Pending `!` | History (`H`) | Likes | Pins | Shapes |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| compound-core | compound-core Architecture | 0/1 | 0/3 | 3 | 0 | 0 | 0 |
| compound-core | compound-core Harness | 0/0 | 0/2 | 0 | 0 | 0 | 0 |
| compound-core | Review v1.2.2..v1.3.0 | 0/1 | 0/1 | 0 | 0 | 0 | 0 |
| smoke-test-demo | smoke-test-demo Architecture | 0/0 | 0/1 | 0 | 0 | 0 | 0 |
| smoke-test-demo | smoke-test-demo Harness | 0/0 | 0/2 | 0 | 0 | 0 | 0 |
| smoke-test-demo | Review HEAD~3..HEAD~2 | 0/1 | 0/1 | 0 | 0 | 0 | 0 |
| smoke-test-demo | Smoke Test Flow | 0/1 | 0/1 | 0 | 0 | 0 | 0 |

---

## compound-core — System Architecture & Commodity Flow (`compound-core-architecture`)

### Open Decisions (`?`)
- **Q1 (4-Quadrant Map Architecture):** ACCEPTED REC — Adopt this 4-quadrant linked map system as the standard production loop for your first real project.

### Keystones Reviewed (3/3)

### Decision History (`H` · 3)
- **H1 (v1.0.0 · 2026-12-21 · Maintainer):** Parallel Worktrees Require a Frozen Interface Seam — Stay single-threaded by default while exploring; unlock parallel `dsh` worktrees ONLY when `docs/specs/NNN.md` freezes an explicit module interface contract (schema, trait, or API boundary).
- **H2 (v1.3.0 · 2026-12-21 · Maintainer):** Direct Autonomous `dsh --auto` + 3-Lane Handoffs — Support three zero-lock-in execution lanes: (A) Fresh Antigravity subagent on another model, (B) Direct headless `dsh --auto` inside Seatbelt reusing saved credentials, and (C) Human-assisted DeepSeek Harness Mac App / `dsh web`.
- **H3 (v1.5.0 · 2026-12-21 · Maintainer):** Zero-Copy-Paste Git Alignment State & Cross-Map Roll-Up — Persist review decisions, pins, shapes, and telemetry directly into Git (`docs/alignment/<mapId>.state.json`) via zero-dep `just maps` with offline `file://` hydration fallback and aggregated multi-map export.

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## compound-core — Harness X-Ray (`harness-xray-compound-core`)

### Keystones Reviewed (2/2)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## compound-core v1.3.0 — Direct dsh & 3-Lane Handoff Review (`compound-core-review-v1-2-2-v1-3-0`)

### Open Decisions (`?`)
- **Q1 (Change Sign-Off):** ACCEPTED REC — Approve change set after inspecting modified diff hunks and confirming Tier-1 tests cover the new behavior.

### Keystones Reviewed (1/1)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## smoke-test-demo — System Architecture (`arch-smoke-test-demo`)

### Keystones Reviewed (1/1)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## smoke-test-demo — Harness X-Ray (`harness-xray-smoke-test-demo`)

### Keystones Reviewed (2/2)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## smoke-test-demo — Change Review (HEAD~3..HEAD~2) (`smoke-test-demo-review-head-3-head-2`)

### Open Decisions (`?`)
- **Q1 (Change Sign-Off):** ACCEPTED REC — Approve change set after inspecting modified diff hunks and confirming Tier-1 tests cover the new behavior.

### Keystones Reviewed (1/1)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-

---

## Spec 001: Dual-Harness Smoke Validation (`smoke-test-001`)

### Open Decisions (`?`)
- **Q1 (Preferred dsh Entry Path):** ACCEPTED REC — Use **DeepSeek Harness.app** as the default human-assisted MLP baseline, with `dsh web` and `just handoff-dsh ... --run` ready whenever you want terminal automation.

### Keystones Reviewed (1/1)

### Overall Notes
### General Thoughts
- 

### Risks / Gaps / Tweaks
- 

### Deep Dives Requested
-
