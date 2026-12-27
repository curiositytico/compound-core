#!/usr/bin/env python3
"""Sync pinned universal skills & core tools from compound-core into a spoke repository.

Implements Q1:
  - `sync` (default): Copies pinned skills into `.agents/skills/core-*` and helpers into
    `.agents/core-tools/`, recording SHA-256 digests in `.agents/core.lock`.
  - `dev-link`: Symlinks `.agents/skills/core-*` directly to `compound-core/skills/*`
    while actively iterating on Core itself.
  - `status`: Reports pin metadata, mode, and any file drift.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

LOCK_REL = Path(".agents/core.lock")
SKILLS_REL = Path(".agents/skills")
TOOLS_REL = Path(".agents/core-tools")
KIRO_SKILLS_REL = Path(".kiro/skills")
KIRO_HOOKS_REL = Path(".kiro/hooks")
CORE_SKILL_PREFIX = "core-"


def emit_sync_telemetry(repo: Path, event_type: str, data: dict) -> None:
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import emit_event  # noqa: PLC0415

        emit_event(repo, event_type, data)
    except Exception:  # noqa: BLE001
        pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_digest(root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    if not root.exists():
        return digests
    for p in sorted(root.rglob("*")):
        if (
            p.is_file()
            and "__pycache__" not in p.parts
            and "node_modules" not in p.parts
            and not p.name.endswith(".pyc")
        ):
            rel = p.relative_to(root).as_posix()
            digests[rel] = sha256_file(p)
    return digests


def git_core_revision(core_path: Path) -> str:
    try:
        tag = subprocess.check_output(
            ["git", "-C", str(core_path), "describe", "--tags", "--always", "--dirty"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if tag:
            return tag
    except Exception:  # noqa: BLE001
        pass
    return "untagged-local"


def load_lock(repo: Path) -> dict:
    lock_file = repo / LOCK_REL
    if not lock_file.exists():
        raise SystemExit(
            f"✗ Missing {lock_file}. Run bootstrap_project.py or create .agents/core.lock first."
        )
    return json.loads(lock_file.read_text(encoding="utf-8"))


def save_lock(repo: Path, data: dict) -> None:
    lock_file = repo / LOCK_REL
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def format_portable_core_path(core_path: Path) -> str:
    resolved = core_path.resolve()
    try:
        rel_home = resolved.relative_to(Path.home().resolve())
        return f"~/{rel_home.as_posix()}"
    except ValueError:
        return str(resolved)


def resolve_core_path_optional(repo: Path, lock: dict, override: Path | None) -> Path | None:
    env_override = os.environ.get("COMPOUND_CORE_PATH", "").strip()
    if override:
        candidate = override.expanduser().resolve()
    elif env_override:
        candidate = Path(env_override).expanduser().resolve()
    else:
        raw = str(lock.get("core_path") or "").strip()
        if not raw:
            return None
        expanded = Path(raw).expanduser()
        candidate = expanded.resolve() if expanded.is_absolute() else (repo / expanded).resolve()
    return candidate if (candidate / "skills").is_dir() else None


def resolve_core_path(repo: Path, lock: dict, override: Path | None) -> Path:
    core_path = resolve_core_path_optional(repo, lock, override)
    if core_path is None:
        raw = override or os.environ.get("COMPOUND_CORE_PATH") or lock.get("core_path") or "<unset>"
        raise SystemExit(
            f"✗ Cannot locate compound-core (checked: {raw}). "
            "Pass `--core /path/to/compound-core` or set `COMPOUND_CORE_PATH`."
        )
    return core_path


def remove_existing_core_skills(skills_dir: Path) -> None:
    if not skills_dir.exists():
        return
    for entry in skills_dir.iterdir():
        if entry.name.startswith(CORE_SKILL_PREFIX):
            if entry.is_symlink() or entry.is_file():
                entry.unlink()
            elif entry.is_dir():
                shutil.rmtree(entry)


def copy_core_tools(core_path: Path, repo: Path) -> dict[str, str]:
    tools_dir = repo / TOOLS_REL
    if tools_dir.exists():
        shutil.rmtree(tools_dir)
    tools_dir.mkdir(parents=True, exist_ok=True)

    for subdir in ("scripts", "guards", "engine", "visual-inspector"):
        src = core_path / subdir
        if src.is_dir():
            shutil.copytree(
                src,
                tools_dir / subdir,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "node_modules", "inspection-report"),
            )

    # Copy shared glossary and dsh patch overlay for offline spoke usage
    for rel_file in (Path("glossary.json"), Path("adapters/dsh/cordis.patch.yml")):
        src = core_path / rel_file
        if src.exists():
            dst = tools_dir / rel_file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    # Preserve executable bit on guard scripts
    for sh_file in (tools_dir / "guards").glob("*.sh"):
        sh_file.chmod(0o755)

    return dir_digest(tools_dir)


def copy_kiro_adapter(core_path: Path, repo: Path) -> tuple[dict[str, dict[str, str]], dict[str, str]]:
    kiro_skills_dir = repo / KIRO_SKILLS_REL
    kiro_skills_dir.mkdir(parents=True, exist_ok=True)
    remove_existing_core_skills(kiro_skills_dir)

    kiro_skills: dict[str, dict[str, str]] = {}
    for skill_src in sorted((core_path / "skills").iterdir()):
        if not skill_src.is_dir() or not (skill_src / "SKILL.md").exists():
            continue
        dst_name = f"{CORE_SKILL_PREFIX}{skill_src.name}"
        dst = kiro_skills_dir / dst_name
        shutil.copytree(
            skill_src,
            dst,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        kiro_skills[dst_name] = dir_digest(dst)

    kiro_hooks_dir = repo / KIRO_HOOKS_REL
    kiro_hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_src = core_path / "adapters/kiro/block-secrets.json"
    hook_digests: dict[str, str] = {}
    if hook_src.is_file():
        hook_dst = kiro_hooks_dir / "block-secrets.json"
        shutil.copy2(hook_src, hook_dst)
        hook_digests["block-secrets.json"] = sha256_file(hook_dst)

    return kiro_skills, hook_digests


def cmd_sync(repo: Path, core_override: Path | None, enable_kiro: bool = False) -> int:
    lock = load_lock(repo)
    core_path = resolve_core_path(repo, lock, core_override)
    use_kiro = bool(enable_kiro or lock.get("kiro"))
    skills_dir = repo / SKILLS_REL
    skills_dir.mkdir(parents=True, exist_ok=True)

    remove_existing_core_skills(skills_dir)

    synced_skills: dict[str, dict[str, str]] = {}
    for skill_src in sorted((core_path / "skills").iterdir()):
        if not skill_src.is_dir() or not (skill_src / "SKILL.md").exists():
            continue
        dst_name = f"{CORE_SKILL_PREFIX}{skill_src.name}"
        dst = skills_dir / dst_name
        shutil.copytree(
            skill_src,
            dst,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        synced_skills[dst_name] = dir_digest(dst)

    tools_digests = copy_core_tools(core_path, repo)

    prev_rev = str(lock.get("version") or "unset")
    lock["core_path"] = format_portable_core_path(core_path)
    lock["version"] = git_core_revision(core_path)
    lock["mode"] = "pinned-copy"
    lock["synced_at"] = datetime.now(timezone.utc).isoformat()
    lock["skills"] = synced_skills
    lock["tools"] = tools_digests
    if use_kiro:
        kiro_skills, kiro_hooks = copy_kiro_adapter(core_path, repo)
        lock["kiro"] = True
        lock["kiro_skills"] = kiro_skills
        lock["kiro_hooks"] = kiro_hooks
    save_lock(repo, lock)

    emit_sync_telemetry(
        repo,
        "core_sync",
        {"from_version": prev_rev, "to_version": lock["version"], "skills": len(synced_skills), "kiro": use_kiro},
    )
    kiro_note = " + Kiro (.kiro/)" if use_kiro else ""
    print(
        f"✓ Synced {len(synced_skills)} core-* skills & {len(tools_digests)} core tools{kiro_note} "
        f"from {lock['core_path']} ({lock['version']}) [mode=pinned-copy]"
    )
    return 0


def cmd_dev_link(repo: Path, core_override: Path | None) -> int:
    lock = load_lock(repo)
    core_path = resolve_core_path(repo, lock, core_override)
    skills_dir = repo / SKILLS_REL
    skills_dir.mkdir(parents=True, exist_ok=True)

    remove_existing_core_skills(skills_dir)

    linked = []
    for skill_src in sorted((core_path / "skills").iterdir()):
        if not skill_src.is_dir() or not (skill_src / "SKILL.md").exists():
            continue
        dst_name = f"{CORE_SKILL_PREFIX}{skill_src.name}"
        (skills_dir / dst_name).symlink_to(skill_src.resolve())
        linked.append(dst_name)

    lock["core_path"] = format_portable_core_path(core_path)
    lock["version"] = git_core_revision(core_path)
    lock["mode"] = "dev-link"
    lock["synced_at"] = datetime.now(timezone.utc).isoformat()
    save_lock(repo, lock)

    print(f"⚠ [DEV-LINK ACTIVE] Symlinked {len(linked)} core-* skills -> {lock['core_path']}/skills/")
    print("  Remember to run `just sync-core` to return to pinned copies before shipping.")
    return 0


def cmd_status(repo: Path, core_override: Path | None) -> int:
    lock = load_lock(repo)
    core_path = resolve_core_path_optional(repo, lock, core_override)
    mode = lock.get("mode", "unknown")
    pinned_rev = lock.get("version", "unknown")
    live_rev = git_core_revision(core_path) if core_path else "offline / standalone"
    display_src = format_portable_core_path(core_path) if core_path else f"{lock.get('core_path', 'unset')} (not mounted)"

    print(f"Core Source : {display_src}")
    print(f"Sync Mode   : {mode}")
    print(f"Pinned Rev  : {pinned_rev} (live Hub: {live_rev})")

    if mode == "dev-link":
        print("⚠ WARNING: dev-link mode is active. Switch back via `just sync-core` before shipping.")
        return 0

    drifted: list[str] = []
    skills_dir = repo / SKILLS_REL
    for skill_name, expected_files in (lock.get("skills") or {}).items():
        actual = dir_digest(skills_dir / skill_name)
        if actual != expected_files:
            drifted.append(f".agents/skills/{skill_name}")

    expected_tools = lock.get("tools") or {}
    actual_tools = dir_digest(repo / TOOLS_REL)
    if actual_tools != expected_tools:
        drifted.append(".agents/core-tools")

    if lock.get("kiro"):
        kiro_dir = repo / KIRO_SKILLS_REL
        for skill_name, expected_files in (lock.get("kiro_skills") or {}).items():
            if dir_digest(kiro_dir / skill_name) != expected_files:
                drifted.append(f".kiro/skills/{skill_name}")
        for hook_name, expected_sha in (lock.get("kiro_hooks") or {}).items():
            hp = repo / KIRO_HOOKS_REL / hook_name
            if not hp.is_file() or sha256_file(hp) != expected_sha:
                drifted.append(f".kiro/hooks/{hook_name}")

    if drifted:
        emit_sync_telemetry(repo, "core_status", {"passed": False, "drifted": drifted, "pinned_rev": pinned_rev})
        print(f"✗ Drift detected in: {', '.join(drifted)}")
        print("  Run `just sync-core` to restore pinned files.")
        return 1

    emit_sync_telemetry(repo, "core_status", {"passed": True, "drifted": [], "pinned_rev": pinned_rev})
    print(f"✓ Zero drift across {len(lock.get('skills') or {})} core-* skills and {len(actual_tools)} core tools.")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Sync compound-core skills & tools into a spoke repo.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target spoke repository root.")
    parser.add_argument("--core", type=Path, default=None, help="Optional override path to compound-core.")
    parser.add_argument("--kiro", action="store_true", help="Also sync .kiro/skills/core-* & .kiro/hooks/ for Kiro IDE.")
    parser.add_argument("--delegated", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("action", choices=["sync", "dev-link", "status"], help="Sync operation.")
    args = parser.parse_args(raw_argv)

    repo = args.repo.resolve()

    # Self-bootstrapping delegation: if invoked from an older spoke copy during sync/dev-link,
    # delegate once to the Hub's latest sync_core.py so new sync logic takes effect immediately.
    if not args.delegated and args.action in ("sync", "dev-link") and (args.core or (repo / LOCK_REL).is_file()):
        lock = load_lock(repo) if (repo / LOCK_REL).is_file() else {}
        core_path = resolve_core_path(repo, lock, args.core)
        hub_sync = (core_path / "scripts/sync_core.py").resolve()
        self_path = Path(__file__).resolve()
        if hub_sync.is_file() and hub_sync != self_path and sha256_file(hub_sync) != sha256_file(self_path):
            return subprocess.call([sys.executable, str(hub_sync), "--delegated", *raw_argv])

    if args.action == "sync":
        return cmd_sync(repo, args.core, enable_kiro=args.kiro)
    if args.action == "dev-link":
        return cmd_dev_link(repo, args.core)
    return cmd_status(repo, args.core)


if __name__ == "__main__":
    sys.exit(main())
