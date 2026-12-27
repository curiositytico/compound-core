#!/usr/bin/env python3
"""Handoff #1 & Bounded Audit-Return Helper for DeepSeek Harness (dsh).

Empirically wired for local `dsh 0.3.0-rc.3`:
  - Default mode (safe manual baseline): validates spec exists, checks clean Git
    working tree, verifies `.agents/worktrees/` is in `.gitignore`, detects Q2
    Frozen Interface Seam status, and prints exact cold-pickup commands.
  - `--run` (opt-in turbo mode): invokes `dsh --profile headless --permission-mode workspace-write`
    with the empirically validated `cordis.patch.yml` overlay.
  - `--mode audit-return --loop <1|2|3>`: enforces the hard max-3 autonomous
    cross-harness bounce cap (K3 / S3_K1), refusing loop > 3 to force human escalation.
"""

from __future__ import annotations

import argparse
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

MAX_AUDIT_LOOPS = 3


def check_git_clean(repo: Path) -> tuple[bool, str]:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo), "status", "--porcelain"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return (out == ""), out
    except Exception:  # noqa: BLE001
        return False, "(not a git repository)"


def detect_parallel_mode(spec_text: str) -> str:
    if re.search(r"PARALLEL-WORKTREES", spec_text, re.IGNORECASE):
        return "PARALLEL-WORKTREES (Frozen Interface Seam declared in spec)"
    return "SINGLE-THREADED (default per Q2 — no frozen seam override)"


def build_prompt(spec_rel: str, mode: str, loop: int, parallel_note: str) -> str:
    if mode == "audit-return":
        return (
            f"Audit Return Loop {loop}/{MAX_AUDIT_LOOPS}: Inspect the latest failing regression test "
            f"and audit note committed on this branch against {spec_rel}. Fix the root cause cleanly "
            f"inside the sandbox, run `just check` until it exits 0, and commit your fix without "
            f"weakening existing tests."
        )
    return (
        f"Cold Git Handoff #1: Read root AGENTS.md and {spec_rel}. "
        f"Execution mode: {parallel_note}. Implement strictly within the spec boundaries using TDD, "
        f"run `just check` until exit 0, and summarize changed files and verification evidence."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Git state and prepare/run Handoff #1 into dsh.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository root.")
    parser.add_argument("--spec", required=True, type=Path, help="Path to committed spec markdown file.")
    parser.add_argument("--mode", choices=["build", "audit-return"], default="build", help="Handoff direction.")
    parser.add_argument("--loop", type=int, default=1, help="Bounce loop counter for audit-return (max 3).")
    parser.add_argument("--allow-dirty", action="store_true", help="Allow running with uncommitted git changes.")
    parser.add_argument(
        "--skip-alignment-gate",
        action="store_true",
        help="Explicitly bypass pre-handoff visual spec alignment verification (not recommended).",
    )
    parser.add_argument("--run", action="store_true", help="Invoke `dsh --profile headless` live (turbo mode).")
    parser.add_argument(
        "--auto",
        action="store_true",
        help="Non-interactive autonomous Seatbelt run (equivalent to --run --approval-policy never; ideal when Antigravity invokes dsh directly).",
    )
    parser.add_argument("--json", action="store_true", dest="dsh_json", help="Pass --json to headless dsh when using --run.")
    parser.add_argument(
        "--approval-policy",
        choices=["ask", "never"],
        default="ask",
        help="dsh headless approval policy (default: ask).",
    )
    args = parser.parse_args(argv)
    if args.auto:
        args.run = True
        args.approval_policy = "never"

    repo = args.repo.resolve()
    spec_path = args.spec if args.spec.is_absolute() else (repo / args.spec)
    if not spec_path.exists():
        print(f"✗ Spec file not found: {spec_path}", file=sys.stderr)
        return 1

    if args.mode == "audit-return" and args.loop > MAX_AUDIT_LOOPS:
        print(
            f"✗ HARD STOP: Audit bounce loop {args.loop} exceeds max {MAX_AUDIT_LOOPS} autonomous rounds!\n"
            "  Stop patching and escalate to the Human to resolve spec ambiguity before resuming.",
            file=sys.stderr,
        )
        return 2

    gitignore = repo / ".gitignore"
    if not gitignore.exists() or ".agents/worktrees" not in gitignore.read_text(encoding="utf-8"):
        print("✗ BLOCKED: `.agents/worktrees/` is missing from `.gitignore`. Add it before invoking dsh.", file=sys.stderr)
        return 1

    is_clean, dirty_out = check_git_clean(repo)
    if not is_clean and not args.allow_dirty:
        print("✗ BLOCKED: Git working tree is not clean. Commit your spec before cold handoff (or pass --allow-dirty):", file=sys.stderr)
        print(dirty_out, file=sys.stderr)
        return 1

    # Direction A Tier-1 Gate: block handoff if companion visual spec still has unresolved ?/! or open pins/shapes!
    if not args.skip_alignment_gate and args.mode == "build":
        verifier = next(
            (p for p in (repo / ".agents/core-tools/scripts/verify_alignment.py", repo / "scripts/verify_alignment.py") if p.exists()),
            None,
        )
        if verifier is not None:
            v_res = subprocess.run(
                [sys.executable, str(verifier), "--repo", str(repo), "--spec", str(spec_path)],
                capture_output=True,
                text=True,
            )
            if v_res.returncode != 0:
                print("✗ BLOCKED BY TIER-1 ALIGNMENT GATE (resolve visual spec pendings before building):", file=sys.stderr)
                if v_res.stderr:
                    print(v_res.stderr.strip(), file=sys.stderr)
                return 1

    spec_rel = spec_path.relative_to(repo).as_posix() if spec_path.is_relative_to(repo) else str(spec_path)
    spec_text = spec_path.read_text(encoding="utf-8")
    parallel_note = detect_parallel_mode(spec_text)
    prompt = build_prompt(spec_rel, args.mode, args.loop, parallel_note)

    patch_candidates = [
        repo / ".agents/core-tools/adapters/dsh/cordis.patch.yml",
        repo / "adapters/dsh/cordis.patch.yml",
    ]
    patch_file = next((p for p in patch_candidates if p.exists()), None)

    # Launcher options (--profile, --patch) MUST precede headless app-args (--permission-mode, --approval-policy, --json)
    cmd = ["dsh", "--profile", "headless"]
    if patch_file:
        cmd.extend(["--patch", str(patch_file)])
    cmd.extend(["--permission-mode", "workspace-write", "--approval-policy", args.approval_policy])
    if args.dsh_json:
        cmd.append("--json")
    cmd.append(prompt)

    print("=== dsh Cold Git Handoff Ready ===")
    print(f"Repository : {repo}")
    print(f"Spec       : {spec_rel}")
    print(f"Mode       : {args.mode}" + (f" (loop {args.loop}/{MAX_AUDIT_LOOPS})" if args.mode == "audit-return" else ""))
    print(f"Parallel   : {parallel_note}")
    print(f"Git Status : {'clean ✓' if is_clean else 'dirty (--allow-dirty)'}")
    print(f"Patch File : {patch_file if patch_file else '(default profile)'}")
    print("\n--- Option A: DeepSeek Harness Mac App (MLP Recommended) ---")
    print(f"1. Open folder in DeepSeek Harness.app: {repo}")
    print(f"2. Paste Cold-Pickup Prompt:\n  {prompt}")
    print("\n--- Option B: Browser Web UI (Terminal) ---")
    web_cmd = f"cd {shlex.quote(str(repo))} && dsh web" + (f" --patch {shlex.quote(str(patch_file))}" if patch_file else "")
    print(web_cmd)
    print("\n--- Option C: Headless CLI (Direct / Autonomous Turbo Mode) ---")
    print(" ".join(shlex.quote(part) for part in cmd))
    print("# Non-interactive Seatbelt shortcut (Antigravity -> dsh directly, no human copy-paste):")
    print(f"just handoff-dsh {shlex.quote(spec_rel)} --auto")

    lane = "dsh-auto" if args.auto else ("dsh-headless" if args.run else "dsh-manual")
    diff_files = 0
    try:
        diff_stat = subprocess.check_output(
            ["git", "-C", str(repo), "status", "--porcelain"], stderr=subprocess.DEVNULL, text=True
        ).strip()
        diff_files = len(diff_stat.splitlines()) if diff_stat else 0
    except Exception:  # noqa: BLE001
        pass
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import emit_event  # noqa: PLC0415

        emit_event(
            repo,
            "handoff_run",
            {"lane": lane, "mode": args.mode, "loop": args.loop, "dirty_files": diff_files},
        )
    except Exception:  # noqa: BLE001
        pass

    if args.run:
        if shutil.which("dsh") is None:
            print("\n✗ Cannot execute --run: `dsh` binary not found on PATH.", file=sys.stderr)
            return 1
        print("\n>>> Launching dsh headless...")
        return subprocess.call(cmd, cwd=str(repo))

    return 0


if __name__ == "__main__":
    sys.exit(main())
