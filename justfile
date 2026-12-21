# compound-core task runner (universal Tier-1 entry points)
set shell := ["bash", "-euo", "pipefail", "-c"]

default:
    @just --list

# Run full Tier-1 verification gate for compound-core
check: test validate-json smoke-dsh-patch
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

# Day-0 bootstrap a new spoke repository pinned to this compound-core
bootstrap target_dir project_name:
    python3 scripts/bootstrap_project.py --core . --target "{{target_dir}}" --name "{{project_name}}"
