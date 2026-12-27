#!/usr/bin/env python3
"""Day-0 Project Bootstrapper & Existing-Repo Onboarder (Playbook 0).

Stamps out a clean greenfield spoke repository OR safely onboards an existing
Git repository (`--onboard`) for BOTH Google Antigravity and DeepSeek Harness (dsh):
  1. Ensures `.gitignore` ignores `.agents/worktrees/` (appends non-destructively in `--onboard`)
  2. Writes `.agents/core.lock` pinned to `compound-core`
  3. Stamps lean `AGENTS.md`, `justfile`, `.agents/hooks.json`, `docs/specs/`, `docs/adr/`
     (in `--onboard` mode, NEVER overwrites existing `README.md`, `AGENTS.md`, `justfile`, or `.agents/hooks.json`)
  4. Runs `sync_core.py sync` to copy pinned `core-*` skills & tools
  5. Runs `build_xray.py` (and `build_arch.py` when `--onboard` finds no existing architecture map)
  6. Initializes Git (unless `--no-git` or `.git` already exists)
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


def ensure_worktree_gitignore(gitignore: Path) -> None:
    if not gitignore.exists():
        gitignore.write_text(
            "# dsh parallel worktrees & local behavioral telemetry (MUST NEVER be staged)\n"
            ".agents/worktrees/\n"
            ".agents/telemetry/\n\n"
            "# Build & OS hygiene\n"
            "__pycache__/\n*.pyc\n.DS_Store\ntarget/\nnode_modules/\n",
            encoding="utf-8",
        )
        return

    existing = gitignore.read_text(encoding="utf-8")
    additions: list[str] = []
    if ".agents/worktrees" not in existing:
        additions.append(".agents/worktrees/")
    if ".agents/telemetry" not in existing:
        additions.append(".agents/telemetry/")
    if additions:
        sep = "" if existing.endswith("\n") or not existing else "\n"
        gitignore.write_text(
            f"{existing}{sep}\n# dsh parallel worktrees & local behavioral telemetry (MUST NEVER be staged)\n"
            + "\n".join(additions)
            + "\n",
            encoding="utf-8",
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bootstrap a new spoke repo or onboard an existing repo to compound-core.")
    parser.add_argument("--core", type=Path, default=Path(__file__).resolve().parent.parent, help="Path to compound-core.")
    parser.add_argument("--target", required=True, type=Path, help="Target directory for the repository.")
    parser.add_argument("--name", default="", help="Human-readable project name (defaults to folder name in --onboard mode).")
    parser.add_argument("--onboard", action="store_true", help="Non-destructively onboard an existing folder/Git repository.")
    parser.add_argument("--kiro", action="store_true", help="Also wire native Kiro adapter (.kiro/skills/core-* & .kiro/hooks/).")
    parser.add_argument("--no-git", action="store_true", help="Skip git init.")
    args = parser.parse_args(argv)

    core = args.core.resolve()
    target = args.target.resolve()
    project_name = args.name.strip() or (target.name if args.onboard else "")
    if not project_name:
        parser.error("--name is required unless --onboard is set.")

    target.mkdir(parents=True, exist_ok=True)

    # 1. Git hygiene (.agents/worktrees/ MUST be ignored; existing lines preserved)
    ensure_worktree_gitignore(target / ".gitignore")

    # 2. Core lock file (store ~/... relative to home when possible so public repos never leak usernames)
    try:
        portable_core = f"~/{core.relative_to(Path.home().resolve()).as_posix()}"
    except ValueError:
        portable_core = str(core)
    lock_file = target / ".agents/core.lock"
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(
        json.dumps(
            {"core_path": portable_core, "mode": "pinned-copy", "version": "pending-sync", "kiro": bool(args.kiro)},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 3. Lean AGENTS.md, universal justfile, Antigravity hooks.json, docs/ dirs
    preserved: list[str] = []
    agents_md = target / "AGENTS.md"
    if args.onboard and agents_md.exists():
        preserved.append("AGENTS.md")
    else:
        render_template(core / "templates/AGENTS.md.tmpl", agents_md, project_name)

    justfile_path = target / "justfile"
    if args.onboard and justfile_path.exists():
        preserved.append("justfile")
    else:
        render_template(core / "templates/justfile.tmpl", justfile_path, project_name)

    hooks_dst = target / ".agents/hooks.json"
    if args.onboard and hooks_dst.exists():
        preserved.append(".agents/hooks.json")
    else:
        shutil.copy2(core / "adapters/antigravity/hooks.json", hooks_dst)

    (target / "docs/specs").mkdir(parents=True, exist_ok=True)
    (target / "docs/adr").mkdir(parents=True, exist_ok=True)
    if not (target / "docs/specs/.gitkeep").exists():
        (target / "docs/specs/.gitkeep").write_text("", encoding="utf-8")
    if not (target / "docs/adr/.gitkeep").exists():
        (target / "docs/adr/.gitkeep").write_text("", encoding="utf-8")

    # 4. Sync pinned core skills & tools
    sync_cmd = [
        sys.executable,
        str(core / "scripts/sync_core.py"),
        "--repo", str(target),
        "--core", str(core),
    ]
    if args.kiro:
        sync_cmd.append("--kiro")
    sync_cmd.append("sync")
    subprocess.check_call(sync_cmd)

    # 5. Build live Repo Harness X-Ray (+ deterministic Living Architecture Map when onboarding existing code)
    subprocess.check_call([
        sys.executable,
        str(target / ".agents/core-tools/scripts/build_xray.py"),
        "--repo", str(target),
        "--out", "docs/harness-xray.html",
    ])
    if args.onboard and not (target / "docs/architecture.map.json").exists() and not (target / "docs/architecture.html").exists():
        subprocess.check_call([
            sys.executable,
            str(target / ".agents/core-tools/scripts/build_arch.py"),
            "--repo", str(target),
            "--out", "docs/architecture.html",
        ])

    # 6. Initialize Git repository if not already inside one
    if not args.no_git and not (target / ".git").exists():
        subprocess.check_call(["git", "init", "-b", "main", str(target)], stdout=subprocess.DEVNULL)

    try:
        sys.path.insert(0, str(core / "scripts"))
        from telemetry_log import emit_event  # noqa: PLC0415

        emit_event(target, "project_init", {"mode": "onboard" if args.onboard else "bootstrap", "kiro": bool(args.kiro)})
    except Exception:  # noqa: BLE001
        pass

    verb = "Onboarded existing repo" if args.onboard else "Bootstrapped"
    print(f"✓ {verb} '{project_name}' at {target}")
    if preserved:
        print(f"  Preserved existing file(s): {', '.join(preserved)}")
    print(f"  Next: cd {target} && just core-status && just check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
