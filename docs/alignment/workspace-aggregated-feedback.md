# Aggregated Multi-Map Alignment Export

- **Reviewer:** Maintainer
- **Generated:** 2026-12-25 UTC
- **Maps Covered:** 3

## Cross-Map Pending Summary
| Repo | Area / Map | Pending `?` | Pending `!` | History (`H`) | Likes | Pins | Shapes |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| compound-core | compound-core Architecture | 0/1 | 0/3 | 4 | 0 | 0 | 0 |
| compound-core | compound-core Harness | 0/0 | 0/2 | 0 | 0 | 0 | 0 |
| compound-core | Review v1.2.2..v1.3.0 | 0/1 | 0/1 | 0 | 0 | 0 | 0 |

---

## compound-core — System Architecture & Commodity Flow (`compound-core-architecture`)

### Open Decisions (`?`)
- **Q1 (4-Quadrant Map Architecture):** ACCEPTED REC — Adopt this 4-quadrant linked map system as the standard production loop for your first real project.

### Keystones Reviewed (3/3)

### Decision History (`H` · 4)
- **H1 (v1.0.0 · 2026-12-21 · Maintainer):** Parallel Worktrees Require a Frozen Interface Seam — Stay single-threaded by default while exploring; unlock parallel `dsh` worktrees ONLY when `docs/specs/NNN.md` freezes an explicit module interface contract (schema, trait, or API boundary).
- **H2 (v1.3.0 · 2026-12-21 · Maintainer):** Direct Autonomous `dsh --auto` + 3-Lane Handoffs — Support three zero-lock-in execution lanes: (A) Fresh Antigravity subagent on another model, (B) Direct headless `dsh --auto` inside Seatbelt reusing saved credentials, and (C) Human-assisted DeepSeek Harness Mac App / `dsh web`.
- **H3 (v1.5.0 · 2026-12-21 · Maintainer):** Zero-Copy-Paste Git Alignment State & Cross-Map Roll-Up — Persist review decisions, pins, shapes, and telemetry directly into Git (`docs/alignment/<mapId>.state.json`) via zero-dep `just maps` with offline `file://` hydration fallback and aggregated multi-map export.
- **H4 (v1.8.0 · 2026-12-25 · Maintainer):** Visual Maps as Checkpoints (Not Turn-by-Turn Chat UI) + Steering Telemetry — Keep visual maps strictly as high-leverage stage checkpoints, paired with a fast 5-Point Chat Brief, Playwright Visual Inspector, `--onboard`, and `just telemetry`.

---

## compound-core — Harness X-Ray (`harness-xray-compound-core`)

### Keystones Reviewed (2/2)

---

## compound-core v1.3.0 — Direct dsh & 3-Lane Handoff Review (`compound-core-review-v1-2-2-v1-3-0`)

### Open Decisions (`?`)
- **Q1 (Change Sign-Off):** ACCEPTED REC — Approve change set after inspecting modified diff hunks and confirming Tier-1 tests cover the new behavior.

### Keystones Reviewed (1/1)
