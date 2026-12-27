#!/usr/bin/env python3
"""Zero-dependency Tier-1 wrapper for the Playwright Visual Inspector (`just inspect-ui`).

Locates `visual-inspector/inspect.mjs` in either `compound-core` or a synced spoke's
`.agents/core-tools/visual-inspector/` and automatically resolves the Hub's installed
`playwright-core` package via `.agents/core.lock` so spokes never duplicate `node_modules`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def resolve_inspector(repo: Path) -> tuple[Path, Path | None]:
    script_root = Path(__file__).resolve().parent.parent
    candidates = [
        script_root / "visual-inspector",
        repo / "visual-inspector",
        repo / ".agents/core-tools/visual-inspector",
    ]
    inspector_dir = next((c for c in candidates if (c / "inspect.mjs").is_file()), None)
    if inspector_dir is None:
        raise SystemExit("✗ Cannot locate visual-inspector/inspect.mjs. Run `just sync-core` first.")

    # Resolve where playwright-core node_modules is installed (local first, then COMPOUND_CORE_PATH / Hub via core.lock)
    pw_candidates: list[Path] = [inspector_dir]
    env_core = os.environ.get("COMPOUND_CORE_PATH", "").strip()
    if env_core:
        pw_candidates.append(Path(env_core).expanduser().resolve() / "visual-inspector")
    lock_file = repo / ".agents/core.lock"
    if lock_file.is_file():
        try:
            core_raw = json.loads(lock_file.read_text(encoding="utf-8")).get("core_path")
            if core_raw:
                exp = Path(str(core_raw)).expanduser()
                core_dir = exp.resolve() if exp.is_absolute() else (repo / exp).resolve()
                pw_candidates.append(core_dir / "visual-inspector")
        except Exception:  # noqa: BLE001
            pass

    pw_dir = next((c for c in pw_candidates if (c / "node_modules/playwright-core").is_dir()), None)
    return inspector_dir, pw_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run 2-Layer Playwright Visual Inspector.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository root.")
    parser.add_argument("--target", required=True, help="HTML file, directory, or http:// URL to inspect.")
    parser.add_argument("--out", default="", help="Output directory for JSON/HTML report & screenshots.")
    parser.add_argument("--no-crawl", action="store_true", help="Run Layer 1 layout/error audit only.")
    parser.add_argument("--offline", action="store_true", help="Ignore external HTTPS ERR_NAME_NOT_RESOLVED inside offline sandboxes.")
    parser.add_argument("--max-clicks", type=int, default=100, help="Max interactive clicks during Layer 2 crawl.")
    args = parser.parse_args(argv)

    if shutil.which("node") is None:
        print("✗ `node` is required for Playwright Visual Inspector but was not found on PATH.", file=sys.stderr)
        return 2

    repo = args.repo.resolve()
    inspector_dir, pw_dir = resolve_inspector(repo)
    if pw_dir is None:
        print(
            f"✗ `playwright-core` not installed. Run `cd {inspector_dir} && npm install` once in compound-core.",
            file=sys.stderr,
        )
        return 2

    cmd = ["node", str(inspector_dir / "inspect.mjs"), "--target", args.target, "--max-clicks", str(args.max_clicks)]
    if args.out:
        cmd.extend(["--out", args.out])
    if args.no_crawl:
        cmd.append("--no-crawl")
    if args.offline:
        cmd.append("--offline")

    import time  # noqa: PLC0415

    t0 = time.monotonic()
    env = os.environ.copy()
    env["COMPOUND_PLAYWRIGHT_DIR"] = str(pw_dir)
    proc = subprocess.run(cmd, env=env, check=False)
    elapsed_ms = int((time.monotonic() - t0) * 1000)
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import emit_event  # noqa: PLC0415

        emit_event(
            repo,
            "gate_run",
            {
                "gate": "inspect-ui",
                "passed": proc.returncode == 0,
                "duration_ms": elapsed_ms,
                "crawl": not args.no_crawl,
            },
        )
    except Exception:  # noqa: BLE001
        pass
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
