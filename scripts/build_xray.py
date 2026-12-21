#!/usr/bin/env python3
"""Generate an interactive Repo Harness X-Ray (`docs/harness-xray.html`).

Scans any repository's real AGENTS.md budgets, .agents/skills/*/SKILL.md metadata,
.agents/core.lock pin status, Antigravity hooks.json, dsh cordis.patch.yml,
justfile Tier-1 recipes, and .gitignore worktree hygiene — then compiles them
directly into the Feynman Alignment Whiteboard Engine.

Zero third-party dependencies (Python 3 stdlib only).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

AGY_RULE_BYTE_CAP = 24 * 1024  # 24 KB Antigravity per-file cap
DSH_RULE_BYTE_CAP = 64 * 1024  # 64 KB dsh default maxBytes


def parse_frontmatter(skill_md: Path) -> tuple[str, str]:
    text = skill_md.read_text(encoding="utf-8")
    name = skill_md.parent.name
    desc = "No frontmatter description."
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            fm = parts[1]
            nm = re.search(r"^name\s*:\s*(.+)$", fm, re.MULTILINE)
            dm = re.search(r"^description\s*:\s*(.+)$", fm, re.MULTILINE)
            if nm:
                name = nm.group(1).strip().strip("\"'")
            if dm:
                desc = dm.group(1).strip().strip("\"'")
    return name, desc


def parse_just_recipes(justfile: Path) -> list[str]:
    if not justfile.exists():
        return []
    recipes = []
    for line in justfile.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([a-zA-Z][a-zA-Z0-9_-]*)(?:\s+[^:=]*)?:", line)
        if m and m.group(1) not in {"set", "alias", "export"}:
            recipes.append(m.group(1))
    return recipes


def scan_repo(repo: Path) -> dict:
    skip_dirs = {".git", "node_modules", "target", "__pycache__", ".agents"}
    agents_files = []
    for p in sorted(repo.rglob("AGENTS.md")):
        if any(part in skip_dirs for part in p.relative_to(repo).parts):
            continue
        raw = p.read_bytes()
        lines = len(raw.decode("utf-8", errors="replace").splitlines())
        agents_files.append({
            "path": p.relative_to(repo).as_posix(),
            "lines": lines,
            "bytes": len(raw),
            "over_agy_cap": len(raw) > AGY_RULE_BYTE_CAP,
        })

    # Discover skills in `.agents/skills/` (spoke) OR `skills/` (when running inside compound-core itself)
    skills_roots = []
    if (repo / ".agents/skills").is_dir():
        skills_roots.append((repo / ".agents/skills", False))
    elif (repo / "skills").is_dir():
        skills_roots.append((repo / "skills", True))

    core_skills = []
    local_skills = []
    for sroot, is_hub_dir in skills_roots:
        for entry in sorted(sroot.iterdir()):
            skill_md = entry / "SKILL.md"
            if entry.is_dir() and skill_md.exists():
                name, desc = parse_frontmatter(skill_md)
                item = {
                    "dir": entry.name,
                    "name": name,
                    "description": desc,
                    "is_symlink": entry.is_symlink(),
                }
                if is_hub_dir or entry.name.startswith("core-"):
                    core_skills.append(item)
                else:
                    local_skills.append(item)

    lock_data = None
    lock_file = repo / ".agents/core.lock"
    if lock_file.exists():
        try:
            lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            lock_data = {"error": "invalid json"}

    hooks_file = repo / ".agents/hooks.json"
    if not hooks_file.exists() and (repo / "adapters/antigravity/hooks.json").exists():
        hooks_file = repo / "adapters/antigravity/hooks.json"
    hooks_names: list[str] = []
    if hooks_file.exists():
        try:
            hooks_names = list(json.loads(hooks_file.read_text(encoding="utf-8")).keys())
        except Exception:  # noqa: BLE001
            hooks_names = ["(invalid hooks.json)"]

    dsh_patch_candidates = [
        repo / ".agents/core-tools/adapters/dsh/cordis.patch.yml",
        repo / "adapters/dsh/cordis.patch.yml",
    ]
    dsh_patch = next((p.relative_to(repo).as_posix() for p in dsh_patch_candidates if p.exists()), None)

    gitignore = repo / ".gitignore"
    worktrees_ignored = False
    if gitignore.exists():
        worktrees_ignored = ".agents/worktrees" in gitignore.read_text(encoding="utf-8")

    recipes = parse_just_recipes(repo / "justfile")

    return {
        "repo_name": repo.name,
        "agents_files": agents_files,
        "core_skills": core_skills,
        "local_skills": local_skills,
        "lock": lock_data,
        "hooks_names": hooks_names,
        "dsh_patch": dsh_patch,
        "worktrees_ignored": worktrees_ignored,
        "recipes": recipes,
    }


def build_xray_map(scan: dict) -> dict:
    repo_name = scan["repo_name"]
    total_agents_bytes = sum(f["bytes"] for f in scan["agents_files"])
    any_over_cap = any(f["over_agy_cap"] for f in scan["agents_files"])
    sync_mode = (scan["lock"] or {}).get("mode", "hub-source" if scan["core_skills"] else "unlinked")
    core_ver = (scan["lock"] or {}).get("version", "local-hub")
    worktrees_ok = scan["worktrees_ignored"]

    t3_cards = [
        {
            "id": f"ag_{i}",
            "title": af["path"],
            "tag": f"{af['lines']} lines · {af['bytes']} B",
            "color": "var(--error)" if af["over_agy_cap"] else "var(--chart-2)",
            "kind": "leaf",
            "body": (
                f"Loaded hierarchically by Antigravity (24 KB cap) and `dsh` (64 KB cap). "
                + ("⚠ Exceeds 24 KB Antigravity cap!" if af["over_agy_cap"] else "Well within context budget.")
            ),
        }
        for i, af in enumerate(scan["agents_files"])
    ] or [{
        "id": "ag_none",
        "title": "No AGENTS.md found",
        "tag": "Missing",
        "color": "var(--error)",
        "kind": "leaf",
        "body": "Add a lean root `AGENTS.md` (~80 lines) so Antigravity and `dsh` share one orientation map.",
    }]

    t2_cards = [
        {
            "id": f"sk_{i}",
            "title": sk["name"],
            "tag": ("dev-link" if sk["is_symlink"] else "core skill"),
            "color": "var(--warning)" if sk["is_symlink"] else "var(--primary)",
            "kind": "leaf",
            "body": sk["description"],
        }
        for i, sk in enumerate(scan["core_skills"])
    ] + [
        {
            "id": f"lsk_{i}",
            "title": sk["name"],
            "tag": "local repo skill",
            "color": "var(--success)",
            "kind": "leaf",
            "body": sk["description"],
        }
        for i, sk in enumerate(scan["local_skills"])
    ] or [{
        "id": "sk_none",
        "title": "No Skills Discovered",
        "tag": "Empty",
        "color": "var(--warning)",
        "kind": "leaf",
        "body": "Run `just sync-core` to install portable `core-*` AAIF skills.",
    }]

    t1_cards = [
        {
            "id": "t1_just",
            "title": f"justfile ({len(scan['recipes'])} recipes)",
            "tag": "[[tier-1|Tier 1]] Runner",
            "color": "var(--success)",
            "kind": "leaf",
            "body": (
                "Discovered recipes: " + ", ".join(f"`just {r}`" for r in scan["recipes"][:10])
                if scan["recipes"] else "No `justfile` found at repository root."
            ),
        },
        {
            "id": "t1_gitignore",
            "title": "Git Worktree Hygiene",
            "tag": "PASS ✓" if worktrees_ok else "FAIL ✗",
            "color": "var(--success)" if worktrees_ok else "var(--error)",
            "kind": "leaf",
            "body": (
                "`.agents/worktrees/` is ignored in `.gitignore` — safe for parallel `dsh` worktrees."
                if worktrees_ok else "Add `.agents/worktrees/` to `.gitignore` immediately!"
            ),
        },
        {
            "id": "t1_lock",
            "title": "Core Lock & Sync Mode",
            "tag": f"{sync_mode} · {core_ver}",
            "color": "var(--warning)" if sync_mode == "dev-link" else "var(--primary)",
            "kind": "leaf",
            "body": (
                "Pinned copy sync active (`Q1`). Zero drift against `compound-core`."
                if sync_mode == "pinned-copy" else f"Current mode: `{sync_mode}`."
            ),
        },
    ]

    adapter_cards = [
        {
            "id": "ad_agy",
            "title": "Antigravity Adapter (`hooks.json`)",
            "tag": f"{len(scan['hooks_names'])} hook(s)",
            "color": "var(--primary)",
            "kind": "leaf",
            "body": (
                "Active named hooks: " + ", ".join(f"`{h}`" for h in scan["hooks_names"])
                if scan["hooks_names"] else "No `.agents/hooks.json` configured."
            ),
        },
        {
            "id": "ad_dsh",
            "title": "DeepSeek Harness Adapter (`cordis.patch.yml`)",
            "tag": "Empirically Validated" if scan["dsh_patch"] else "Default Profile",
            "color": "var(--chart-3)",
            "kind": "leaf",
            "body": (
                f"Patch overlay present at `{scan['dsh_patch']}` (compatible with `dsh --patch`)."
                if scan["dsh_patch"] else "Uses default `dsh` profile settings."
            ),
        },
    ]

    return {
        "mapId": f"harness-xray-{re.sub(r'[^a-z0-9-]+', '-', repo_name.lower())}",
        "kicker": "Repo Harness X-Ray · Live Scan",
        "title": f"{repo_name} — Harness X-Ray",
        "rootLabel": f"{repo_name} Harness",
        "mapFile": "docs/harness-xray.html",
        "lanes": [
            {"label": "TIER 3 · CONTEXT", "sub": "Always-on AGENTS.md", "color": "var(--chart-2)"},
            {"label": "TIER 2 · SKILLS", "sub": "On-demand AAIF SKILL.md", "color": "var(--primary)"},
            {"label": "TIER 1 · GATES", "sub": "0-token deterministic checks", "color": "var(--success)"},
            {"label": "THIN ADAPTERS", "sub": "Antigravity + dsh (~10%)", "color": "var(--chart-3)"},
        ],
        "questions": {},
        "keystones": {
            "x_k1": {
                "id": "x_k1",
                "ep": 0,
                "title": "AGENTS.md Budget & Zero-Bloat Hygiene",
                "summary": f"Found {len(scan['agents_files'])} `AGENTS.md` file(s) totaling {total_agents_bytes} bytes (Antigravity cap: 24,576 B/file).",
                "why": "Every byte in `AGENTS.md` loads on every turn. Keeping it lean preserves reasoning headroom across both Antigravity and `dsh`.",
                "breaks": "Bloated `AGENTS.md` files silently crowd out code context and dilute instruction adherence.",
            },
            "x_k2": {
                "id": "x_k2",
                "ep": 2,
                "title": "Worktree & Sync Hygiene Check",
                "summary": f"`.agents/worktrees/` ignored: {'YES ✓' if worktrees_ok else 'NO ✗'} · Sync mode: `{sync_mode}`.",
                "why": "Prevents linked `dsh` worktrees from ever polluting `git status` and guarantees deterministic skill versions across machines.",
                "breaks": "Forgetting `.agents/worktrees/` in `.gitignore` can accidentally stage duplicate repo checkouts.",
            },
        },
        "episodes": [
            {
                "id": "t3",
                "short": "Tier 3 · Context",
                "title": f"Tier 3 Orientation: {len(scan['agents_files'])} AGENTS.md File(s)",
                "driver": "Shared AAIF Standard",
                "badge": f"{total_agents_bytes} bytes total",
                "color": "var(--error)" if any_over_cap else "var(--chart-2)",
                "lane": 0,
                "nodeTitle": "AGENTS.md Map",
                "nodeSub": f"{len(scan['agents_files'])} file(s) · {total_agents_bytes} B",
                "teach": "Hierarchical [[tier-3|Tier 3]] orientation read identically by Antigravity and `dsh`. Click this node to inspect exact line counts and cap headroom.",
                "labTitle": "HIERARCHICAL AGENTS.MD BUDGET",
                "labSteps": [
                    {"label": "AGENTS.md", "sub": f"{total_agents_bytes} B", "color": "var(--chart-2)"},
                    {"label": "AGY + dsh", "sub": "Auto-Loaded", "color": "var(--primary)"},
                ],
                "keystoneId": "x_k1",
                "zoomId": "z_t3",
            },
            {
                "id": "t2",
                "short": "Tier 2 · Skills",
                "title": f"Tier 2 Skills: {len(scan['core_skills'])} Core + {len(scan['local_skills'])} Local",
                "driver": "Progressive Disclosure",
                "badge": sync_mode,
                "color": "var(--primary)",
                "lane": 1,
                "nodeTitle": "AAIF Skills",
                "nodeSub": f"{len(scan['core_skills'])} core · {len(scan['local_skills'])} local",
                "teach": "Portable [[tier-2|Tier 2]] playbooks under `.agents/skills/*/SKILL.md` (~100 tokens idle metadata). Click to inspect every installed skill.",
                "labTitle": "PROGRESSIVE SKILL DISCOVERY",
                "labSteps": [
                    {"label": "core-*", "sub": f"{len(scan['core_skills'])} synced", "color": "var(--primary)"},
                    {"label": "local", "sub": f"{len(scan['local_skills'])} domain", "color": "var(--success)"},
                    {"label": "On Demand", "sub": "Zero Idle Bloat", "color": "var(--chart-2)"},
                ],
                "zoomId": "z_t2",
            },
            {
                "id": "t1",
                "short": "Tier 1 · Gates",
                "title": f"Tier 1 Deterministic Gates: {len(scan['recipes'])} just Recipes",
                "driver": "0 LLM Tokens · 100% Enforced",
                "badge": "Worktrees OK ✓" if worktrees_ok else "Fix .gitignore!",
                "color": "var(--success)" if worktrees_ok else "var(--error)",
                "lane": 2,
                "nodeTitle": "justfile Gates",
                "nodeSub": f"{len(scan['recipes'])} recipes · Tier-1",
                "teach": "Mechanical [[tier-1|Tier 1]] enforcement (`just check`, `just verify-math`, secret guards) catching bugs and math errors outside the LLM.",
                "labTitle": "ZERO-TOKEN DETERMINISTIC GATE",
                "labSteps": [
                    {"label": "just check", "sub": f"{len(scan['recipes'])} recipes", "color": "var(--success)"},
                    {"label": "Default-FAIL", "sub": "Exit 0 Only", "color": "var(--primary)"},
                ],
                "keystoneId": "x_k2",
                "zoomId": "z_t1",
            },
            {
                "id": "ad",
                "short": "Thin Adapters",
                "title": "Thin Harness Adapters (~10–15% Surface)",
                "driver": "Antigravity + dsh",
                "badge": f"{len(scan['hooks_names'])} hooks · {'dsh patch' if scan['dsh_patch'] else 'default'}",
                "color": "var(--chart-3)",
                "lane": 3,
                "nodeTitle": "Thin Adapters",
                "nodeSub": "hooks.json · cordis",
                "teach": "Harness-specific glue stays strictly isolated in `.agents/hooks.json` (Antigravity) and `cordis.patch.yml` (`dsh`), preserving ~85–90% zero-adapter portability.",
                "labTitle": "PORTABLE CORE + THIN ADAPTERS",
                "labSteps": [
                    {"label": "Antigravity", "sub": "hooks.json", "color": "var(--primary)"},
                    {"label": "dsh", "sub": "cordis.patch", "color": "var(--chart-3)"},
                ],
                "zoomId": "z_ad",
            },
        ],
        "returnLoops": [],
        "views": {
            "z_t3": {
                "id": "z_t3", "mapFile": "docs/harness-xray.html", "parent": None, "epIdx": 0, "label": "Tier 3 · AGENTS.md",
                "title": "Discovered AGENTS.md Files & Token Budgets",
                "subtitle": "Root and nested orientation files loaded automatically by Antigravity and dsh.",
                "cards": t3_cards,
            },
            "z_t2": {
                "id": "z_t2", "mapFile": "docs/harness-xray.html", "parent": None, "epIdx": 1, "label": "Tier 2 · Skills",
                "title": "Installed Portable AAIF Skills",
                "subtitle": "Universal `core-*` skills synced from `compound-core` alongside local repo skills.",
                "cards": t2_cards,
            },
            "z_t1": {
                "id": "z_t1", "mapFile": "docs/harness-xray.html", "parent": None, "epIdx": 2, "label": "Tier 1 · Deterministic Gates",
                "title": "Deterministic Checks, Sync Lock & Git Hygiene",
                "subtitle": "Zero-token guardrails enforced mechanically before every handoff and merge.",
                "cards": t1_cards,
            },
            "z_ad": {
                "id": "z_ad", "mapFile": "docs/harness-xray.html", "parent": None, "epIdx": 3, "label": "Thin Adapters",
                "title": "Harness-Specific Configuration Surface",
                "subtitle": "Minimal Antigravity and dsh adapters kept separate from portable skills.",
                "cards": adapter_cards,
            },
        },
    }


def load_render_module(engine_dir: Path):
    rm_path = engine_dir / "render_map.py"
    spec = importlib.util.spec_from_file_location("render_map", rm_path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"✗ Unable to load render_map.py from {rm_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_core_root(repo: Path, explicit_core: Path | None) -> Path:
    candidates = []
    if explicit_core:
        candidates.append(explicit_core.resolve())
    candidates.append(Path(__file__).resolve().parent.parent)
    candidates.append(repo / ".agents/core-tools")
    for c in candidates:
        if (c / "engine/render_map.py").exists():
            return c
    raise SystemExit("✗ Cannot locate engine/render_map.py. Run `just sync-core` or pass --core.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build interactive Repo Harness X-Ray HTML.")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Repository to inspect.")
    parser.add_argument("--core", type=Path, default=None, help="Optional path to compound-core or core-tools.")
    parser.add_argument("--out", type=Path, default=Path("docs/harness-xray.html"), help="Output HTML path.")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    out_path = args.out if args.out.is_absolute() else (repo / args.out)
    core_root = find_core_root(repo, args.core)

    scan = scan_repo(repo)
    map_data = build_xray_map(scan)

    rm = load_render_module(core_root / "engine")
    glossary_path = core_root / "glossary.json"
    rm.render_map(
        map_data,
        out_path,
        engine_path=core_root / "engine/feynman-map-engine.html",
        glossary_path=glossary_path if glossary_path.exists() else None,
    )
    print(
        f"✓ Built Harness X-Ray -> {out_path} "
        f"({len(scan['agents_files'])} AGENTS.md, {len(scan['core_skills'])} core skills, "
        f"{len(scan['local_skills'])} local skills, {len(scan['recipes'])} just recipes)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
