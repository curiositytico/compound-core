#!/usr/bin/env python3
"""Day-0 Project Bootstrapper (Playbook 0).

Stamps out a clean spoke repository ready for BOTH Google Antigravity and
DeepSeek Harness (dsh) in ~5 seconds:
  1. Creates `.gitignore` with `.agents/worktrees/` pre-ignored
  2. Writes `.agents/core.lock` pinned to `compound-core`
  3. Stamps lean `AGENTS.md`, `justfile`, `.agents/hooks.json`, `docs/specs/`, `docs/adr/`
  4. Runs `sync_core.py sync` to copy pinned `core-*` skills & tools
  5. Runs `build_xray.py` to generate initial `docs/harness-xray.html`
  6. Initializes Git (unless `--no-git`)
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


def render_template(src: Path, dst: Path, project_name: str) -> None:
    content = src.read_text(encoding="utf-8").replace("{{PROJECT_NAME}}", project_name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(content, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bootstrap a new spoke repo pinned to compound-core.")
    parser.add_argument("--core", type=Path, default=Path(__file__).resolve().parent.parent, help="Path to compound-core.")
    parser.add_argument("--target", required=True, type=Path, help="Target directory for the new repository.")
    parser.add_argument("--name", required=True, help="Human-readable project name.")
    parser.add_argument("--no-git", action="store_true", help="Skip git init.")
    args = parser.parse_args(argv)

    core = args.core.resolve()
    target = args.target.resolve()
    target.mkdir(parents=True, exist_ok=True)

    # 1. Git hygiene (.agents/worktrees/ MUST be ignored)
    gitignore = target / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(
            "# dsh parallel worktrees (MUST NEVER be staged)\n"
            ".agents/worktrees/\n\n"
            "# Build & OS hygiene\n"
            "__pycache__/\n*.pyc\n.DS_Store\ntarget/\nnode_modules/\n",
            encoding="utf-8",
        )

    # 2. Core lock file
    lock_file = target / ".agents/core.lock"
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(
        json.dumps({"core_path": str(core), "mode": "pinned-copy", "version": "pending-sync"}, indent=2) + "\n",
        encoding="utf-8",
    )

    # 3. Lean AGENTS.md, universal justfile, Antigravity hooks.json, docs/ dirs
    render_template(core / "templates/AGENTS.md.tmpl", target / "AGENTS.md", args.name)
    render_template(core / "templates/justfile.tmpl", target / "justfile", args.name)
    shutil.copy2(core / "adapters/antigravity/hooks.json", target / ".agents/hooks.json")

    (target / "docs/specs").mkdir(parents=True, exist_ok=True)
    (target / "docs/adr").mkdir(parents=True, exist_ok=True)
    if not (target / "docs/specs/.gitkeep").exists():
        (target / "docs/specs/.gitkeep").write_text("", encoding="utf-8")
    if not (target / "docs/adr/.gitkeep").exists():
        (target / "docs/adr/.gitkeep").write_text("", encoding="utf-8")

    # 4. Sync pinned core skills & tools
    subprocess.check_call([
        sys.executable,
        str(core / "scripts/sync_core.py"),
        "--repo", str(target),
        "--core", str(core),
        "sync",
    ])

    # 5. Build live Repo Harness X-Ray
    subprocess.check_call([
        sys.executable,
        str(target / ".agents/core-tools/scripts/build_xray.py"),
        "--repo", str(target),
        "--out", "docs/harness-xray.html",
    ])

    # 6. Initialize Git repository if not already inside one
    if not args.no_git and not (target / ".git").exists():
        subprocess.check_call(["git", "init", "-b", "main", str(target)], stdout=subprocess.DEVNULL)

    print(f"✓ Bootstrapped '{args.name}' at {target}")
    print(f"  Next: cd {target} && just core-status && just check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
