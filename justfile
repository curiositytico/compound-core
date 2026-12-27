# compound-core task runner (universal Tier-1 entry points)
set shell := ["bash", "-euo", "pipefail", "-c"]

default:
    @just --list

# First-time setup after a fresh git clone (installs playwright-core, checks ALL tools strictly, and runs Tier-1 gate)
setup:
    @if [ ! -d visual-inspector/node_modules/playwright-core ]; then \
        echo "→ Installing visual-inspector dependencies (playwright-core)..."; \
        (cd visual-inspector && npm ci); \
    fi
    just doctor --strict
    just check

# Verify environment prerequisites (Python, git, just, Node/Playwright/Chrome, and optional dsh)
doctor *args:
    python3 scripts/doctor.py {{args}}

# Run full Tier-1 verification gate for compound-core
check: test validate-json verify-alignment smoke-dsh-patch
    @echo "✓ compound-core Tier-1 gate PASSED"

# Run self-test suite
test:
    python3 -m unittest discover -s tests -v

# Validate JSON assets and skill frontmatter
validate-json:
    python3 -c 'import json, pathlib; [json.loads(p.read_text()) for p in [pathlib.Path("glossary.json"), pathlib.Path("adapters/antigravity/hooks.json"), pathlib.Path("adapters/antigravity/skills.json")]]; print("✓ JSON configs valid")'

# Empirically validate dsh Cordis patch overlay against installed dsh profiles (headless + web)
smoke-dsh-patch:
    @if command -v dsh >/dev/null 2>&1; then \
        dsh --profile headless --patch adapters/dsh/cordis.patch.yml --dump-config >/dev/null 2>&1 \
        && dsh --profile web --patch adapters/dsh/cordis.patch.yml --dump-config >/dev/null 2>&1 \
        && echo "✓ dsh cordis.patch.yml validated on headless + web profiles"; \
    else \
        echo "⚠ dsh binary not found on PATH; skipped live patch validation"; \
    fi

# Build visual Repo Harness X-Ray for compound-core itself
xray:
    python3 scripts/build_xray.py --repo . --core . --out docs/harness-xray.html

# Compile any visual map JSON into a self-contained Feynman Alignment Map HTML
render-map data out:
    python3 engine/render_map.py --data "{{data}}" --out "{{out}}"

# Scan deterministic repository architecture skeleton or compile docs/architecture.html
arch-map out="docs/architecture.html":
    python3 scripts/build_arch.py --repo . --core . --out "{{out}}"

# Build deterministic Visual Change Review Map from a git revision range (e.g. v1.2.2..v1.3.0)
review-map range="HEAD~1..HEAD" out="docs/reviews/latest.review.html":
    python3 scripts/build_diff_map.py --repo . --core . --range "{{range}}" --out "{{out}}"

# Bi-directional Tier-1 alignment & model-freshness gate (pass --strict before shipping)
verify-alignment *args:
    python3 scripts/verify_alignment.py --repo . --core . {{args}}

# Run 2-layer Playwright Visual Inspector on any HTML map, prototype, or URL
inspect-ui target="docs/architecture.html" out="docs/inspection-report" max_clicks="90":
    python3 scripts/inspect_ui.py --repo . --target "{{target}}" --out "{{out}}" --max-clicks "{{max_clicks}}"

# Aggregate Human-AI Alignment & Steering Telemetry scorecard from docs/alignment/
telemetry *args:
    python3 scripts/telemetry_digest.py --repo . {{args}}

# Compile static offline Alignment Atlas (docs/index.html; pass root=".." for multi-repo parent view)
index root=".":
    python3 scripts/build_index.py --root "{{root}}" --out docs/index.html

# Start Live Git Alignment Server (defaults to current repo; pass root="/path/to/workspace" for multi-repo view)
maps port="4173" open_path="" root=".":
    python3 scripts/map_server.py --root "{{root}}" --port "{{port}}" --open "{{open_path}}"

# Day-0 bootstrap a new spoke repository pinned to this compound-core (pass '--kiro' for Kiro IDE parity)
bootstrap target_dir project_name *args:
    python3 scripts/bootstrap_project.py --core . --target "{{target_dir}}" --name "{{project_name}}" {{args}}

# Safely onboard an existing folder or Git repository without overwriting README.md, AGENTS.md, or justfile
onboard target_dir project_name="" *args:
    python3 scripts/bootstrap_project.py --core . --target "{{target_dir}}" --name "{{project_name}}" --onboard {{args}}
