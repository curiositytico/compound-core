#!/usr/bin/env python3
"""Environment & Prerequisite Diagnostic Tool (`just doctor`).

Checks core and optional dependencies on a fresh machine checkout:
  - Required : Python >= 3.10, git, just
  - UI Gate  : node >= 18, visual-inspector/node_modules/playwright-core, Chrome/Chromium binary
  - Optional : DeepSeek Harness CLI (`dsh`) or macOS `DeepSeek Harness.app`

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CORE_ROOT = Path(__file__).resolve().parent.parent

CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)


def cmd_version(cmd: list[str]) -> str | None:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=5).strip()
        return out.splitlines()[0] if out else "installed"
    except Exception:  # noqa: BLE001
        return None


def find_browser() -> str | None:
    env_browser = os.environ.get("CHROME_PATH") or os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
    if env_browser and Path(env_browser).is_file():
        return env_browser
    for c in CHROME_CANDIDATES:
        if Path(c).is_file():
            return c
    for bin_name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(bin_name)
        if found:
            return found
    return None


def run_checks() -> list[dict]:
    checks: list[dict] = []

    # 1. Python >= 3.10 (Required)
    py_ok = sys.version_info >= (3, 10)
    checks.append({
        "name": "python3 (>= 3.10)",
        "tier": "required",
        "ok": py_ok,
        "detail": f"Python {sys.version.split()[0]}",
        "hint": "Install Python 3.10+ (e.g., `brew install python`).",
    })

    # 2. Git (Required)
    git_v = cmd_version(["git", "--version"]) if shutil.which("git") else None
    checks.append({
        "name": "git",
        "tier": "required",
        "ok": git_v is not None,
        "detail": git_v or "not found",
        "hint": "Install Git (e.g., `xcode-select --install` or `brew install git`).",
    })

    # 3. just (Required)
    just_v = cmd_version(["just", "--version"]) if shutil.which("just") else None
    checks.append({
        "name": "just",
        "tier": "required",
        "ok": just_v is not None,
        "detail": just_v or "not found",
        "hint": "Install `just` command runner (e.g., `brew install just` or `cargo install just`).",
    })

    # 4. Node.js >= 18 (Recommended for Playwright Visual Inspector)
    node_v = cmd_version(["node", "--version"]) if shutil.which("node") else None
    node_ok = False
    if node_v and node_v.lstrip("v").split(".")[0].isdigit():
        node_ok = int(node_v.lstrip("v").split(".")[0]) >= 18
    checks.append({
        "name": "node (>= 18)",
        "tier": "ui-gate",
        "ok": node_ok,
        "detail": node_v or "not found",
        "hint": "Install Node.js 18+ (`brew install node`) to enable `just inspect-ui` Chromium checks.",
    })

    # 5. playwright-core installed in visual-inspector/
    pw_dir = CORE_ROOT / "visual-inspector/node_modules/playwright-core"
    checks.append({
        "name": "playwright-core",
        "tier": "ui-gate",
        "ok": pw_dir.is_dir(),
        "detail": "installed in visual-inspector/node_modules" if pw_dir.is_dir() else "missing",
        "hint": "Run `just setup` (or `cd visual-inspector && npm ci`) once after cloning.",
    })

    # 6. Local Chrome / Chromium binary
    browser = find_browser()
    checks.append({
        "name": "chrome / chromium",
        "tier": "ui-gate",
        "ok": browser is not None,
        "detail": browser or "not found",
        "hint": "Install Google Chrome or Chromium (or set `CHROME_PATH`) for headless UI verification.",
    })

    # 7. DeepSeek Harness (Optional — Lanes B/C; Lane A works natively inside Antigravity)
    dsh_bin = shutil.which("dsh")
    dsh_app = Path("/Applications/DeepSeek Harness.app").is_dir()
    dsh_detail = (
        f"CLI ({dsh_bin})" + (" + macOS App" if dsh_app else "")
        if dsh_bin
        else ("macOS App installed (CLI not on PATH)" if dsh_app else "not installed (Lane A subagents still active)")
    )
    checks.append({
        "name": "dsh (optional)",
        "tier": "optional",
        "ok": bool(dsh_bin or dsh_app),
        "detail": dsh_detail,
        "hint": "Optional: install DeepSeek Harness to unlock Lane B (`dsh --auto`) and Lane C (`dsh web`).",
    })

    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify compound-core environment prerequisites.")
    parser.add_argument("--strict", action="store_true", help="Also require Node, playwright-core, and Chrome/Chromium.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report.")
    args = parser.parse_args(argv)

    checks = run_checks()
    req_failed = [c for c in checks if c["tier"] == "required" and not c["ok"]]
    ui_failed = [c for c in checks if c["tier"] == "ui-gate" and not c["ok"]]
    passed = not req_failed and (not args.strict or not ui_failed)

    if args.as_json:
        print(json.dumps({"passed": passed, "checks": checks}, indent=2))
        return 0 if passed else 1

    print("=== compound-core Environment Doctor ===")
    for c in checks:
        icon = "✓" if c["ok"] else ("✗" if c["tier"] == "required" or (args.strict and c["tier"] == "ui-gate") else "⚠")
        print(f"  {icon} {c['name']:<20} : {c['detail']}")
        if not c["ok"] and c["tier"] != "optional":
            print(f"      -> {c['hint']}")

    if passed:
        print("✓ Environment ready.")
        return 0
    print("✗ Missing required prerequisites above.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
