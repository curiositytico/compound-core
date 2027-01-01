"""Self-test suite for compound-core scripts, guards, and Feynman Map Engine."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

CORE = Path(__file__).resolve().parent.parent


def write_minimal_xlsx(path: Path, cells_xml: str) -> None:
    """Create a valid minimal OOXML .xlsx workbook using Python stdlib only."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    wb = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    sheet = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{cells_xml}</sheetData></worksheet>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("xl/workbook.xml", wb)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet)


class CompoundCoreTests(unittest.TestCase):
    def test_verify_math_passes_and_catches_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Good Markdown (valid table sum + valid inline assertion)
            good_md = root / "good.md"
            good_md.write_text(
                "# Report\n\n"
                "| Item | Cost |\n| :--- | ---: |\n"
                "| Alpha | $120 |\n| Beta | $80 |\n| **Total** | **$200** |\n\n"
                "Annualized run rate: $2,400 <!-- math-check: 200 * 12 == 2400 -->\n",
                encoding="utf-8",
            )
            r = subprocess.run([sys.executable, str(CORE / "scripts/verify_math.py"), str(good_md)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            # Broken Markdown (wrong table sum + wrong assertion)
            bad_md = root / "bad.md"
            bad_md.write_text(
                "| Item | Cost |\n| :--- | ---: |\n"
                "| Alpha | $120 |\n| Beta | $80 |\n| Total | $999 |\n\n"
                "<!-- math-check: 200 * 12 == 2500 -->\n",
                encoding="utf-8",
            )
            r = subprocess.run([sys.executable, str(CORE / "scripts/verify_math.py"), str(bad_md)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("table-total-mismatch", r.stderr)
            self.assertIn("math-check-failed", r.stderr)

            # Good & Broken XLSX (stdlib OOXML)
            good_xlsx = root / "good.xlsx"
            write_minimal_xlsx(good_xlsx, '<row r="1"><c r="A1"><f>10+20</f><v>30</v></c></row>')
            r = subprocess.run([sys.executable, str(CORE / "scripts/verify_math.py"), str(good_xlsx)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            bad_xlsx = root / "bad.xlsx"
            write_minimal_xlsx(bad_xlsx, '<row r="1"><c r="A1" t="e"><f>1/0</f><v>#DIV/0!</v></c></row>')
            r = subprocess.run([sys.executable, str(CORE / "scripts/verify_math.py"), str(bad_xlsx)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("xlsx-formula-error", r.stderr)

    def test_bootstrap_sync_drift_and_dev_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "spoke-test"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Spoke Test",
            ], stdout=subprocess.DEVNULL)

            self.assertTrue((spoke / "docs/harness-xray.html").exists())
            self.assertTrue((spoke / ".agents/skills/core-math-audit/SKILL.md").exists())
            self.assertIn(".agents/worktrees/", (spoke / ".gitignore").read_text(encoding="utf-8"))

            # Zero drift initially
            r = subprocess.run([sys.executable, str(spoke / ".agents/core-tools/scripts/sync_core.py"), "--repo", str(spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            # Introduce drift -> status must fail with exit 1
            (spoke / ".agents/skills/core-math-audit/SKILL.md").write_text("TAMPERED", encoding="utf-8")
            r = subprocess.run([sys.executable, str(spoke / ".agents/core-tools/scripts/sync_core.py"), "--repo", str(spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)

            # Re-sync repairs drift cleanly
            subprocess.check_call([sys.executable, str(spoke / ".agents/core-tools/scripts/sync_core.py"), "--repo", str(spoke), "sync"], stdout=subprocess.DEVNULL)
            r = subprocess.run([sys.executable, str(spoke / ".agents/core-tools/scripts/sync_core.py"), "--repo", str(spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)

            # Dev-link toggles cleanly into symlinks
            subprocess.check_call([sys.executable, str(spoke / ".agents/core-tools/scripts/sync_core.py"), "--repo", str(spoke), "dev-link"], stdout=subprocess.DEVNULL)
            self.assertTrue((spoke / ".agents/skills/core-math-audit").is_symlink())

    def test_handoff_dsh_enforces_max_3_loops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "handoff-repo"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Handoff Repo",
            ], stdout=subprocess.DEVNULL)
            spec = spoke / "docs/specs/001.md"
            spec.write_text("# Spec 001\nSINGLE-THREADED\n", encoding="utf-8")

            # Loop 3 allowed with --allow-dirty
            r3 = subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/handoff_dsh.py"),
                "--repo", str(spoke), "--spec", "docs/specs/001.md",
                "--mode", "audit-return", "--loop", "3", "--allow-dirty",
            ], capture_output=True, text=True)
            self.assertEqual(r3.returncode, 0, r3.stderr)
            self.assertIn("DeepSeek Harness.app", r3.stdout)
            self.assertIn("dsh web", r3.stdout)
            self.assertNotIn("dsh tui", r3.stdout)
            # Launcher --patch MUST precede headless app-arg --permission-mode
            patch_pos = r3.stdout.find("--profile headless --patch")
            perm_pos = r3.stdout.find("--permission-mode workspace-write")
            self.assertNotEqual(patch_pos, -1, "Missing '--profile headless --patch' ordering")
            self.assertLess(patch_pos, perm_pos, "--patch must appear before --permission-mode")
            self.assertIn("--auto", r3.stdout)

            # Loop 4 MUST hard-stop with exit 2
            r4 = subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/handoff_dsh.py"),
                "--repo", str(spoke), "--spec", "docs/specs/001.md",
                "--mode", "audit-return", "--loop", "4", "--allow-dirty",
            ], capture_output=True, text=True)
            self.assertEqual(r4.returncode, 2)
            self.assertIn("HARD STOP", r4.stderr)

    def test_block_secrets_guard_contract(self) -> None:
        guard = CORE / "guards/block-secrets.sh"
        clean_payload = json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "just check"}}})
        r_ok = subprocess.run(["bash", str(guard)], input=clean_payload, capture_output=True, text=True)
        self.assertEqual(r_ok.returncode, 0)
        self.assertEqual(json.loads(r_ok.stdout)["decision"], "allow")

        bad_payload = json.dumps({"toolCall": {"name": "write_file", "args": {"Content": "key = 'AKIA1234567890ABCDEF'"}}})
        r_deny = subprocess.run(["bash", str(guard)], input=bad_payload, capture_output=True, text=True)
        self.assertEqual(r_deny.returncode, 0)  # Must exit 0 with explicit deny JSON per Antigravity contract!
        self.assertEqual(json.loads(r_deny.stdout)["decision"], "deny")

    def test_skill_frontmatter_strict_yaml_and_engine_tailwind_url(self) -> None:
        # 1. Tier-1 guard: prevent strict-YAML parser failures in dsh (e.g., unquoted ': ')
        skill_files = sorted((CORE / "skills").glob("*/SKILL.md"))
        self.assertGreaterEqual(len(skill_files), 7)
        for sf in skill_files:
            text = sf.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), f"{sf} missing YAML frontmatter start")
            parts = text.split("---", 2)
            self.assertGreaterEqual(len(parts), 3, f"{sf} missing closing YAML frontmatter ---")
            fm = parts[1].strip().splitlines()
            kv = {}
            for line in fm:
                key, sep, val = line.partition(":")
                self.assertEqual(sep, ":", f"{sf} invalid frontmatter line: {line}")
                val = val.strip()
                if ": " in val:
                    self.assertTrue(
                        (val.startswith('"') and val.endswith('"'))
                        or (val.startswith("'") and val.endswith("'")),
                        f"{sf} key '{key}' contains unquoted ': ' which breaks strict YAML parsers (dsh)!",
                    )
                kv[key.strip()] = val.strip("\"'")
            self.assertEqual(kv.get("name"), f"core-{sf.parent.name}", f"{sf} name mismatch")
            self.assertTrue(kv.get("description"), f"{sf} missing description")

        # 2. Tier-1 guard: ensure Feynman Map Engine uses valid Tailwind URL, explicit modal z-index, DOM detach guard,
        #    stale localStorage ID pruning, dynamic return-loop pill widths, and clickable card_detail deep dives
        engine_html = (CORE / "engine/feynman-map-engine.html").read_text(encoding="utf-8")
        self.assertIn("https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js", engine_html)
        self.assertNotIn("external_hosted/tailwindcss", engine_html)
        self.assertIn("z-index: 90;", engine_html)
        self.assertNotIn("z-70", engine_html)
        self.assertIn("document.body.contains(e.target)", engine_html)
        self.assertIn("validK.has(k)", engine_html)
        self.assertIn("top.type === 'card_detail'", engine_html)
        self.assertIn("archivedRounds", engine_html)
        self.assertIn("MAP_REV_KEY", engine_html)
        self.assertNotIn('width="132"', engine_html)

        # 3. Tier-1 guard: ensure build_xray parses parameterized just recipes, emits clean K1/K2 IDs, revision hash, and builds L2 recipe deep dives
        xray_src = (CORE / "scripts/build_xray.py").read_text(encoding="utf-8")
        self.assertNotIn("x_k1", xray_src)
        self.assertIn(":(?!=)", xray_src)
        self.assertIn("z_t1_recipes", xray_src)
        self.assertIn("scan_fingerprint", xray_src)

        # 4. Tier-1 guard: ensure dsh cordis.patch.yml keeps local credentials enabled for headless turbo mode
        patch_yml = (CORE / "adapters/dsh/cordis.patch.yml").read_text(encoding="utf-8")
        self.assertIn("@deepseek-ai/dsh-credentials-local", patch_yml)
        self.assertIn("disabled: false", patch_yml)

        # 5. Tier-1 guard: ensure Feynman Engine supports Diff tab, Commodity I/O strip, Linked Map portals, H History, Bezier midpoint, and Live Git Sync
        self.assertIn("renderDiffHtml", engine_html)
        self.assertIn("tc-io", engine_html)
        self.assertIn("navigateToLinkedMap", engine_html)
        self.assertIn("btn-linked-back", engine_html)
        self.assertIn("btn-atlas-home", engine_html)
        self.assertIn("btn-tree-drawer", engine_html)
        self.assertIn("top.type === 'history'", engine_html)
        self.assertIn("exactMidY", engine_html)
        self.assertIn("/api/tree-status", engine_html)
        self.assertIn("/api/export-all", engine_html)

    def test_linked_map_href_integrity(self) -> None:
        """Tier-1 guard: every relative .html href in compound-core docs map JSONs must resolve to an existing file."""
        json_files = list((CORE / "docs").glob("*.map.json")) + list((CORE / "docs/reviews").glob("*.json"))
        self.assertGreaterEqual(len(json_files), 2)
        for jf in json_files:
            data = json.loads(jf.read_text(encoding="utf-8"))
            hrefs = [lm.get("href") for lm in (data.get("linkedMaps") or []) if lm.get("href")]
            for v in (data.get("views") or {}).values():
                for c in v.get("cards") or []:
                    if c.get("href"):
                        hrefs.append(c["href"])
            for h in (data.get("history") or {}).values():
                if h.get("diffHref"):
                    hrefs.append(h["diffHref"])
            for href in hrefs:
                clean = href.split("?")[0]
                resolved = (jf.parent / clean).resolve()
                self.assertTrue(resolved.exists(), f"Broken linked map href '{href}' in {jf} (resolved: {resolved})")

    def test_map_server_live_git_save_and_tree_rollup(self) -> None:
        """Empirically verify map_server.py HTTP routes in-memory (sandbox-safe, zero socket dependency)."""
        import importlib.util
        import io

        spec = importlib.util.spec_from_file_location("map_server", CORE / "scripts/map_server.py")
        assert spec and spec.loader
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / "docs").mkdir()
            src_html = CORE / "docs/architecture.html"
            if not src_html.exists():
                self.skipTest("architecture.html not compiled yet")
            (root / "docs/architecture.html").write_text(src_html.read_text(encoding="utf-8"), encoding="utf-8")

            handler_cls = ms.make_handler(root)

            def invoke(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
                captured: dict = {}
                h = handler_cls.__new__(handler_cls)
                h.path = path
                raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
                h.headers = {"Content-Length": str(len(raw_body))}
                h.rfile = io.BytesIO(raw_body)
                h._send_json = lambda data, status=200: captured.update({"status": status, "data": data})
                if method == "GET":
                    h.do_GET()
                else:
                    h.do_POST()
                return captured["status"], captured["data"]

            # 1. GET /api/info
            st, info = invoke("GET", "/api/info")
            self.assertEqual(st, 200)
            self.assertTrue(info["ok"])
            self.assertTrue(info["reviewer"])

            # 2. POST /api/state -> atomically writes docs/alignment/compound-core-architecture.state.json
            st, saved = invoke("POST", "/api/state", {
                "mapId": "compound-core-architecture",
                "mapPath": "/docs/architecture.html",
                "state": {
                    "version": "2.2-mlp", "round": 2,
                    "decisions": {"q1": {"mode": "accepted", "text": "Approved"}},
                    "reviewedKeystones": {"k1": {"reviewed": True, "note": ""}},
                    "likes": {"Engine": {"ts": "2026-12-21"}}, "comments": [], "sketchesByView": {},
                },
            })
            self.assertEqual(st, 200)
            self.assertTrue(saved["ok"])
            st_file = root / "docs/alignment/compound-core-architecture.state.json"
            self.assertTrue(st_file.exists())

            # 3. GET /api/tree-status reflects live saved decision
            st, tree = invoke("GET", "/api/tree-status?mapPath=/docs/architecture.html")
            self.assertEqual(st, 200)
            self.assertTrue(tree["ok"])
            self.assertEqual(tree["areas"][0]["pendingQ"], 0)
            self.assertGreaterEqual(tree["areas"][0]["historyCount"], 4)

            # 4. POST /api/export-all -> writes docs/alignment/aggregated-feedback.md
            st, ex = invoke("POST", "/api/export-all", {"mapPath": "/docs/architecture.html"})
            self.assertEqual(st, 200)
            self.assertTrue(ex["ok"])
            self.assertTrue((root / "docs/alignment/aggregated-feedback.md").exists())
            self.assertIn("Decision History", ex["markdown"])

            # 5. GET /api/workspace-tree & static build_index.py Atlas generation
            st, ws = invoke("GET", "/api/workspace-tree")
            self.assertEqual(st, 200)
            self.assertTrue(ws["ok"])
            self.assertEqual(ws["totals"]["maps"], 1)
            atlas_html = ms.render_atlas_html(ms.scan_workspace_tree(root), live_mode=False)
            self.assertIn("Workspace Mental Model Tree", atlas_html)

            idx_out = root / "docs/index.html"
            r_idx = subprocess.run([
                sys.executable, str(CORE / "scripts/build_index.py"),
                "--root", str(root), "--out", str(idx_out),
            ], capture_output=True, text=True)
            self.assertEqual(r_idx.returncode, 0, r_idx.stderr)
            self.assertTrue(idx_out.exists())

    def test_verify_alignment_bidirectional_tier1_gate(self) -> None:
        """Prove verify_alignment.py mechanically catches stale HTML, stale X-Ray, unmapped modules, and strict unaddressed feedback."""
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "align-spoke"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Align Spoke",
            ], stdout=subprocess.DEVNULL)

            va = str(spoke / ".agents/core-tools/scripts/verify_alignment.py")

            # Baseline passes freshness gate
            r0 = subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True, text=True)
            self.assertEqual(r0.returncode, 0, r0.stderr)

            # 1. Mutate AGENTS.md without re-running build_xray -> MUST fail with STALE_XRAY
            (spoke / "AGENTS.md").write_text((spoke / "AGENTS.md").read_text() + "\n# New line\n", encoding="utf-8")
            r_xray = subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True, text=True)
            self.assertEqual(r_xray.returncode, 1)
            self.assertIn("STALE_XRAY", r_xray.stderr)

            # Re-running build_xray restores green
            subprocess.check_call([
                sys.executable, str(spoke / ".agents/core-tools/scripts/build_xray.py"),
                "--repo", str(spoke), "--out", "docs/harness-xray.html",
            ], stdout=subprocess.DEVNULL)
            self.assertEqual(subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True).returncode, 0)

            # 2. Add a spec visual map with unresolved ? -> strict & handoff_dsh MUST block!
            spec_md = spoke / "docs/specs/001.md"
            spec_md.write_text("# Spec 001\n", encoding="utf-8")
            spec_json = spoke / "docs/specs/001.map.json"
            spec_map = {
                "mapId": "spec-001", "round": 1, "revision": "r1",
                "title": "Spec 001", "mapFile": "docs/specs/001.map.html",
                "questions": {"q1": {"id": "q1", "ep": 0, "shortTitle": "Q1", "question": "Pick one?", "context": "c", "extended": "e", "recommendation": "r", "why": "w"}},
                "keystones": {},
                "episodes": [{"id": "e0", "short": "S1", "title": "T", "teach": "t", "questionId": "q1"}],
                "views": {},
            }
            spec_json.write_text(json.dumps(spec_map), encoding="utf-8")

            # Missing compiled HTML -> STALE_HTML
            r_stale = subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True, text=True)
            self.assertEqual(r_stale.returncode, 1)
            self.assertIn("STALE_HTML", r_stale.stderr)

            # Compile HTML -> freshness passes, but --strict catches UNRESOLVED_ALIGNMENT!
            subprocess.check_call([
                sys.executable, str(spoke / ".agents/core-tools/engine/render_map.py"),
                "--data", str(spec_json), "--out", str(spoke / "docs/specs/001.map.html"),
            ], stdout=subprocess.DEVNULL)
            self.assertEqual(subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True).returncode, 0)
            r_strict = subprocess.run([sys.executable, va, "--repo", str(spoke), "--spec", str(spec_md)], capture_output=True, text=True)
            self.assertEqual(r_strict.returncode, 1)
            self.assertIn("UNRESOLVED_ALIGNMENT", r_strict.stderr)

            # Save resolved Q1 + active Pin -> --strict catches UNADDRESSED_FEEDBACK!
            st_dir = spoke / "docs/alignment"
            st_dir.mkdir(parents=True, exist_ok=True)
            (st_dir / "spec-001.state.json").write_text(json.dumps({
                "version": "2.2-mlp", "round": 1, "activeRevKey": "1:r1",
                "decisions": {"q1": {"mode": "accepted", "text": "r", "qText": "Pick one?"}},
                "reviewedKeystones": {}, "comments": [{"id": 1, "target": "S1", "text": "Fix this"}],
                "sketchesByView": {},
            }), encoding="utf-8")
            r_pin = subprocess.run([sys.executable, va, "--repo", str(spoke), "--spec", str(spec_md)], capture_output=True, text=True)
            self.assertEqual(r_pin.returncode, 1)
            self.assertIn("UNADDRESSED_FEEDBACK", r_pin.stderr)

            # 3. Add an unmapped src/ module alongside docs/architecture.html -> UNMAPPED_MODULE!
            (spoke / "src").mkdir()
            (spoke / "src/app.py").write_text("print('hi')\n", encoding="utf-8")
            (spoke / "docs/architecture.map.json").write_text(json.dumps({
                "mapId": "arch-test", "title": "Arch", "mapFile": "docs/architecture.html",
                "episodes": [{"id": "e0", "short": "Core", "title": "Core", "teach": "No mention of code dir"}],
                "views": {},
            }), encoding="utf-8")
            subprocess.check_call([
                sys.executable, str(spoke / ".agents/core-tools/engine/render_map.py"),
                "--data", str(spoke / "docs/architecture.map.json"), "--out", str(spoke / "docs/architecture.html"),
            ], stdout=subprocess.DEVNULL)
            r_mod = subprocess.run([sys.executable, va, "--repo", str(spoke)], capture_output=True, text=True)
            self.assertEqual(r_mod.returncode, 1)
            self.assertIn("UNMAPPED_MODULE", r_mod.stderr)

    def test_build_diff_map_and_build_arch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_diff_json = Path(tmp) / "review.json"
            out_diff_html = Path(tmp) / "review.html"
            out_arch_html = Path(tmp) / "arch.html"
            # Run build_diff_map against v1.2.2..v1.3.0 tags when present, or a synthetic 2-commit repo on shallow clones
            has_tags = subprocess.run(
                ["git", "-C", str(CORE), "rev-parse", "--verify", "v1.2.2"],
                capture_output=True,
            ).returncode == 0
            diff_repo = CORE
            diff_range = "v1.2.2..v1.3.0"
            expected_token = "--auto"
            if not has_tags:
                diff_repo = Path(tmp) / "shallow-fallback-repo"
                (diff_repo / "scripts").mkdir(parents=True)
                subprocess.check_call(["git", "init", "-b", "main", str(diff_repo)], stdout=subprocess.DEVNULL)
                subprocess.check_call(["git", "-C", str(diff_repo), "config", "user.email", "test@example.com"])
                subprocess.check_call(["git", "-C", str(diff_repo), "config", "user.name", "Test"])
                (diff_repo / "scripts/tool.py").write_text("x = 1\n", encoding="utf-8")
                subprocess.check_call(["git", "-C", str(diff_repo), "add", "-A"])
                subprocess.check_call(["git", "-C", str(diff_repo), "commit", "-m", "init"], stdout=subprocess.DEVNULL)
                (diff_repo / "scripts/tool.py").write_text("x = 1\n# --auto enabled\n", encoding="utf-8")
                subprocess.check_call(["git", "-C", str(diff_repo), "add", "-A"])
                subprocess.check_call(["git", "-C", str(diff_repo), "commit", "-m", "feat: add auto"], stdout=subprocess.DEVNULL)
                diff_range = "HEAD~1..HEAD"

            r_diff = subprocess.run([
                sys.executable, str(CORE / "scripts/build_diff_map.py"),
                "--repo", str(diff_repo), "--core", str(CORE),
                "--range", diff_range,
                "--skeleton-out", str(out_diff_json),
                "--out", str(out_diff_html),
            ], capture_output=True, text=True)
            self.assertEqual(r_diff.returncode, 0, r_diff.stderr)
            diff_data = json.loads(out_diff_json.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(diff_data["episodes"]), 1 if not has_tags else 3)
            # Confirm real + / - diff lines were extracted into detail.diff
            all_cards = [c for v in diff_data["views"].values() for c in v["cards"]]
            self.assertTrue(any(expected_token in (c.get("detail") or {}).get("diff", "") for c in all_cards))

            # Run build_arch on a non-standard layout repo (tools/ + docs/ only, no src/) -> MUST NOT fail with empty episodes
            custom_repo = Path(tmp) / "custom-layout"
            (custom_repo / "tools").mkdir(parents=True)
            (custom_repo / "tools/cli.py").write_text('"""CLI helper."""\nprint("ok")\n', encoding="utf-8")
            (custom_repo / "docs").mkdir()
            (custom_repo / "docs/guide.md").write_text("# Guide\n", encoding="utf-8")
            r_custom_arch = subprocess.run([
                sys.executable, str(CORE / "scripts/build_arch.py"),
                "--repo", str(custom_repo), "--core", str(CORE),
                "--out", str(custom_repo / "docs/architecture.html"),
            ], capture_output=True, text=True)
            self.assertEqual(r_custom_arch.returncode, 0, r_custom_arch.stderr)
            self.assertTrue((custom_repo / "docs/architecture.html").is_file())

            # Run build_arch against compound-core and verify no orphan keystones (every keystone attached to an episode/card!)
            out_arch_json = Path(tmp) / "arch.json"
            r_arch = subprocess.run([
                sys.executable, str(CORE / "scripts/build_arch.py"),
                "--repo", str(CORE), "--core", str(CORE),
                "--skeleton-out", str(out_arch_json),
                "--out", str(out_arch_html),
            ], capture_output=True, text=True)
            self.assertEqual(r_arch.returncode, 0, r_arch.stderr)
            self.assertTrue(out_arch_html.exists())
            self.assertIn("scripts/", out_arch_html.read_text(encoding="utf-8"))
            arch_data = json.loads(out_arch_json.read_text(encoding="utf-8"))
            attached_k = {ep.get("keystoneId") for ep in arch_data["episodes"] if ep.get("keystoneId")}
            for kid in (arch_data.get("keystones") or {}):
                self.assertIn(kid, attached_k, f"Orphan keystone '{kid}' not attached to any episode in build_arch.py!")

    def test_visual_inspector_passes_clean_page_and_catches_real_defects(self) -> None:
        """Tier-1 Chromium gate: verify inspect_ui.py passes clean UI and catches overlaps, dead buttons & JS errors."""
        pw_installed = (CORE / "visual-inspector/node_modules/playwright-core").is_dir()
        if not pw_installed:
            self.skipTest("playwright-core not installed in visual-inspector/node_modules")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Clean interactive page -> MUST exit 0 (PASS)
            good_html = root / "clean.html"
            good_html.write_text(
                "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Clean</title>"
                "<style>body{font-family:system-ui;padding:24px;margin:0}button{padding:10px 16px;margin-right:12px}</style>"
                "</head><body><h1>Clean Interactive Surface</h1><p id='status'>Initial state ready</p>"
                "<button id='btn1' onclick=\"document.getElementById('status').textContent='Updated state OK'\">Update Status</button>"
                "</body></html>",
                encoding="utf-8",
            )
            good_out = root / "report-good"
            r_good = subprocess.run([
                sys.executable, str(CORE / "scripts/inspect_ui.py"),
                "--repo", str(CORE), "--target", str(good_html), "--out", str(good_out), "--max-clicks", "15",
            ], capture_output=True, text=True)
            self.assertEqual(r_good.returncode, 0, r_good.stdout + r_good.stderr)
            good_rep = json.loads((good_out / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(good_rep["overallStatus"], "PASS")
            self.assertEqual(good_rep["crawlSummary"]["totalDeadControls"], 0)

            # 2. Broken page (overlapping buttons + dead no-op button + JS ReferenceError) -> MUST exit 1 (FAIL)
            bad_html = root / "broken.html"
            bad_html.write_text(
                "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Broken</title>"
                "<style>body{margin:0;padding:24px}.overlap{position:fixed;top:40px;left:40px;width:140px;height:44px}</style>"
                "</head><body><h1>Broken UI</h1>"
                "<button class='overlap' id='b1'>First</button>"
                "<button class='overlap' id='b2'>Second</button>"
                "<button id='deadBtn' style='margin-top:100px;padding:10px 16px'>Dead Button</button>"
                "<script>window.addEventListener('load',()=>{ nonExistentFn(); });</script>"
                "</body></html>",
                encoding="utf-8",
            )
            bad_out = root / "report-bad"
            r_bad = subprocess.run([
                sys.executable, str(CORE / "scripts/inspect_ui.py"),
                "--repo", str(CORE), "--target", str(bad_html), "--out", str(bad_out), "--max-clicks", "15",
            ], capture_output=True, text=True)
            self.assertEqual(r_bad.returncode, 1, "Broken UI must fail Visual Inspector!")
            bad_rep = json.loads((bad_out / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(bad_rep["overallStatus"], "FAIL")
            target = bad_rep["targets"][0]
            self.assertGreater(len(target["layoutAudits"][0]["overlappingButtons"]), 0)
            self.assertGreater(len(target["errors"]["pageErrors"]), 0)
            self.assertGreater(len(target["crawl"]["deadControls"]), 0)

    def test_sync_core_distributes_visual_inspector_and_runs_from_spoke(self) -> None:
        """Verify spokes receive core-visual-inspect + visual-inspector/ and run inspect_ui.py via Hub playwright-core."""
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "spoke-ui"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Spoke UI",
            ], stdout=subprocess.DEVNULL)

            self.assertTrue((spoke / ".agents/skills/core-visual-inspect/SKILL.md").is_file())
            self.assertTrue((spoke / ".agents/core-tools/scripts/inspect_ui.py").is_file())
            self.assertTrue((spoke / ".agents/core-tools/visual-inspector/inspect.mjs").is_file())
            # node_modules must NOT be copied into spokes (resolved cleanly via core.lock!)
            self.assertFalse((spoke / ".agents/core-tools/visual-inspector/node_modules").exists())
            self.assertIn("inspect-ui", (spoke / "justfile").read_text(encoding="utf-8"))

            if (CORE / "visual-inspector/node_modules/playwright-core").is_dir():
                sample = spoke / "sample.html"
                sample.write_text(
                    "<!doctype html><html><body><h1>Spoke Check</h1><p id='o'>ok</p>"
                    "<button onclick=\"document.getElementById('o').textContent='done'\">Click Me</button></body></html>",
                    encoding="utf-8",
                )
                r = subprocess.run([
                    sys.executable, str(spoke / ".agents/core-tools/scripts/inspect_ui.py"),
                    "--repo", str(spoke), "--target", str(sample), "--out", str(spoke / "rep"), "--max-clicks", "10",
                ], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_visual_inspector_layer1_on_compiled_feynman_map(self) -> None:
        """Empirically verify a real compiled Feynman Alignment Map passes Layer-1 Chromium layout & error checks."""
        if not (CORE / "visual-inspector/node_modules/playwright-core").is_dir():
            self.skipTest("playwright-core not installed in visual-inspector/node_modules")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "map-rep"
            r = subprocess.run([
                sys.executable, str(CORE / "scripts/inspect_ui.py"),
                "--repo", str(CORE), "--target", str(CORE / "docs/architecture.html"),
                "--out", str(out_dir), "--no-crawl", "--offline",
            ], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_telemetry_digest_scorecard_and_override_signals(self) -> None:
        """Verify telemetry_digest.py aggregates Rounds-to-Lock, overrides, archived stamps, and glossary hotspots."""
        # 1. Live compound-core telemetry scorecard
        r_live = subprocess.run([
            sys.executable, str(CORE / "scripts/telemetry_digest.py"),
            "--repo", str(CORE), "--json",
        ], capture_output=True, text=True)
        self.assertEqual(r_live.returncode, 0, r_live.stderr)
        live = json.loads(r_live.stdout)
        self.assertGreaterEqual(live["coverage"]["mapsTotal"], 3)
        self.assertEqual(live["coverage"]["mapsAligned"], live["coverage"]["mapsTotal"])
        self.assertGreaterEqual(live["decisions"]["historyCount"], 4)

        # 2. Synthetic multi-round steering fixture (50% custom override + archived Disagree stamp + glossary hotspot)
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "tel-repo"
            (repo / "docs/specs").mkdir(parents=True)
            (repo / "docs/alignment").mkdir(parents=True)
            (repo / "docs/specs/001.map.json").write_text(json.dumps({
                "mapId": "spec-001",
                "round": 2,
                "title": "Spec 001",
                "questions": {
                    "q1": {"id": "q1", "question": "Use SQLite?"},
                    "q2": {"id": "q2", "question": "Spawn worktrees?"},
                },
                "keystones": {"k1": {"id": "k1", "title": "Deterministic"}},
                "history": {"h1": {"id": "h1", "title": "Rejected UI detour"}},
                "episodes": [],
                "views": {},
            }), encoding="utf-8")
            (repo / "docs/alignment/spec-001.state.json").write_text(json.dumps({
                "version": "2.2-mlp",
                "round": 2,
                "decisions": {
                    "q1": {"mode": "accepted", "text": "Yes", "qText": "Use SQLite?"},
                    "q2": {"mode": "custom", "text": "Stay single-threaded", "qText": "Spawn worktrees?"},
                },
                "reviewedKeystones": {"k1": {"reviewed": True, "note": "Crucial invariant"}},
                "likes": {"Card A": {"ts": "2026-12-25"}},
                "comments": [],
                "sketchesByView": {},
                "archivedRounds": [{
                    "round": 1,
                    "revKey": "1:r1",
                    "comments": [{"id": 1, "text": "Too dense", "stamps": ["✕ Disagree"]}],
                    "sketches": [{"id": 1, "stamps": ["? Explain Deeper"]}],
                }],
                "telemetry": {
                    "dwellMsByView": {"L0_e0": 45000, "z_s1": 15000},
                    "visitCountsByView": {"L0_e0": 3, "z_s1": 1},
                    "events": [
                        {"type": "glossary_click", "target": "frozen-seam"},
                        {"type": "glossary_click", "target": "frozen-seam"},
                        {"type": "glossary_click", "target": "tier-1"},
                    ],
                },
            }), encoding="utf-8")

            out_md = repo / "scorecard.md"
            r_syn = subprocess.run([
                sys.executable, str(CORE / "scripts/telemetry_digest.py"),
                "--repo", str(repo), "--json", "--out", str(out_md),
            ], capture_output=True, text=True)
            self.assertEqual(r_syn.returncode, 0, r_syn.stderr)
            syn = json.loads(r_syn.stdout)
            self.assertEqual(syn["coverage"]["mapsAligned"], 1)
            self.assertEqual(syn["coverage"]["maxRound"], 2)
            self.assertEqual(syn["decisions"]["acceptedCount"], 1)
            self.assertEqual(syn["decisions"]["overrideCount"], 1)
            self.assertAlmostEqual(syn["decisions"]["overrideRate"], 0.5)
            self.assertEqual(syn["decisions"]["keystoneNotesCount"], 1)
            self.assertEqual(syn["feedback"]["likesTotal"], 1)
            self.assertEqual(syn["feedback"]["archivedPins"], 1)
            self.assertEqual(syn["feedback"]["archivedShapes"], 1)
            self.assertEqual(syn["feedback"]["stamps"]["✕ Disagree"], 1)
            self.assertEqual(syn["attention"]["totalDwellSec"], 60.0)
            self.assertEqual(syn["attention"]["revisitLoops"], 2)
            self.assertEqual(syn["attention"]["glossaryHotspots"]["frozen-seam"], 2)
            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("Custom override rate is 50%", md_text)
            self.assertIn("Disagreement stamps recorded", md_text)

    def test_bootstrap_onboard_existing_repo_and_sync_self_delegation(self) -> None:
        """Verify --onboard preserves existing repo files untouched and sync_core.py self-delegates cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            existing = Path(tmp) / "legacy-service"
            (existing / "src").mkdir(parents=True)
            (existing / "src/main.py").write_text("def run():\n    return 42\n", encoding="utf-8")
            (existing / "README.md").write_text("# Legacy Service\nKeep me!\n", encoding="utf-8")
            (existing / "AGENTS.md").write_text("# Custom Existing Orientation\nDo not overwrite!\n", encoding="utf-8")
            (existing / "justfile").write_text("test:\n    python3 -c 'print(42)'\n", encoding="utf-8")
            (existing / ".gitignore").write_text("dist/\n", encoding="utf-8")

            r_onboard = subprocess.run([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(existing), "--onboard",
            ], capture_output=True, text=True)
            self.assertEqual(r_onboard.returncode, 0, r_onboard.stdout + r_onboard.stderr)

            # Existing files MUST remain untouched
            self.assertEqual((existing / "README.md").read_text(encoding="utf-8"), "# Legacy Service\nKeep me!\n")
            self.assertEqual((existing / "AGENTS.md").read_text(encoding="utf-8"), "# Custom Existing Orientation\nDo not overwrite!\n")
            self.assertEqual((existing / "justfile").read_text(encoding="utf-8"), "test:\n    python3 -c 'print(42)'\n")

            # .gitignore MUST preserve dist/ AND append .agents/worktrees/
            gi = (existing / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("dist/", gi)
            self.assertIn(".agents/worktrees/", gi)

            # Core skills, tools, Harness X-Ray, and deterministic Architecture Map MUST exist and pass verify_alignment
            self.assertTrue((existing / ".agents/skills/core-spec-visual/SKILL.md").is_file())
            self.assertTrue((existing / ".agents/core-tools/scripts/telemetry_digest.py").is_file())
            self.assertTrue((existing / "docs/harness-xray.html").is_file())
            self.assertTrue((existing / "docs/architecture.html").is_file())

            r_va = subprocess.run([
                sys.executable, str(existing / ".agents/core-tools/scripts/verify_alignment.py"),
                "--repo", str(existing),
            ], capture_output=True, text=True)
            self.assertEqual(r_va.returncode, 0, r_va.stdout + r_va.stderr)

            # Simulate an older spoke sync_core.py (different SHA-256) and verify single-pass Hub self-delegation
            spoke_sync = existing / ".agents/core-tools/scripts/sync_core.py"
            spoke_sync.write_text(spoke_sync.read_text(encoding="utf-8") + "\n# simulated older spoke copy\n", encoding="utf-8")
            r_resync = subprocess.run([
                sys.executable, str(spoke_sync), "--repo", str(existing), "sync",
            ], capture_output=True, text=True)
            self.assertEqual(r_resync.returncode, 0, r_resync.stdout + r_resync.stderr)

            r_status = subprocess.run([
                sys.executable, str(spoke_sync), "--repo", str(existing), "status",
            ], capture_output=True, text=True)
            self.assertEqual(r_status.returncode, 0, r_status.stdout + r_status.stderr)

    def test_security_hardening_csrf_dotfiles_math_dos_and_secret_patterns(self) -> None:
        """Tier-1 security gate: localhost CSRF/DNS-rebinding/dotfile guards, math-check DoS cap, and modern secret tokens."""
        import importlib.util
        import io

        spec = importlib.util.spec_from_file_location("map_server", CORE / "scripts/map_server.py")
        assert spec and spec.loader
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            (root / ".git/config").write_text("[core]\nrepositoryformatversion = 0\n", encoding="utf-8")
            (root / ".env").write_text("SUPER_SECRET=1\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs/hello.txt").write_text("public doc\n", encoding="utf-8")

            handler_cls = ms.make_handler(root)

            # 1. Cross-origin POST -> MUST return 403 Forbidden
            captured: dict = {}
            h_csrf = handler_cls.__new__(handler_cls)
            h_csrf.path = "/api/state"
            payload = json.dumps({"mapId": "m1", "state": {}}).encode("utf-8")
            h_csrf.headers = {"Content-Length": str(len(payload)), "Origin": "https://evil.example"}
            h_csrf.rfile = io.BytesIO(payload)
            h_csrf._send_json = lambda data, status=200: captured.update({"status": status, "data": data})
            h_csrf.do_POST()
            self.assertEqual(captured["status"], 403)

            # 2. DNS-rebinding Host header -> MUST return 403 Forbidden
            captured_dns: dict = {}
            h_dns = handler_cls.__new__(handler_cls)
            h_dns.path = "/api/state"
            h_dns.headers = {"Content-Length": str(len(payload)), "Host": "attacker.rebind.network:4173"}
            h_dns.rfile = io.BytesIO(payload)
            h_dns._send_json = lambda data, status=200: captured_dns.update({"status": status, "data": data})
            h_dns.do_POST()
            self.assertEqual(captured_dns["status"], 403)

            # 3. Hidden dotfile GET (/.git/config and /.env) -> MUST NOT serve file
            errors: list[int] = []
            for hidden_path in ("/.git/config", "/.env"):
                h_dot = handler_cls.__new__(handler_cls)
                h_dot.path = hidden_path
                h_dot.headers = {"Host": "127.0.0.1:4173"}
                h_dot.send_error = lambda code, msg="": errors.append(int(code))
                h_dot.do_GET()
            self.assertEqual(errors, [404, 404])

            # 4. verify_math.py exponentiation DoS bomb -> MUST fail fast (<2s) without hanging
            dos_md = root / "dos.md"
            dos_md.write_text("<!-- math-check: 9 ** (9 ** 9) == 1 -->\n", encoding="utf-8")
            r_dos = subprocess.run(
                [sys.executable, str(CORE / "scripts/verify_math.py"), str(dos_md)],
                capture_output=True,
                text=True,
                timeout=3,
            )
            self.assertEqual(r_dos.returncode, 1)
            self.assertIn("exceeds safe limit", r_dos.stderr)

        # 5. Modern secret prefixes (sk-proj-, sk-ant-, github_pat_) blocked by block-secrets.sh
        guard = CORE / "guards/block-secrets.sh"
        for fake_tok in (
            "sk-proj-" + "A" * 28,
            "sk-ant-" + "B" * 28,
            "github_pat_" + "C" * 30,
        ):
            payload_str = json.dumps({"toolCall": {"name": "write_file", "args": {"Content": fake_tok}}})
            r_tok = subprocess.run(["bash", str(guard)], input=payload_str, capture_output=True, text=True)
            self.assertEqual(r_tok.returncode, 0)
            self.assertEqual(json.loads(r_tok.stdout)["decision"], "deny", f"Failed to block {fake_tok[:12]}")

    def test_public_privacy_offline_core_status_and_doctor(self) -> None:
        """Tier-1 public-repo gate: zero leaked /Users/ paths or external sibling links, working doctor.py & offline core-status."""
        import os

        # 1. Zero leaked /Users/ paths or external ../../smoke-test-demo links in tracked files (excluding tests/test_core.py itself)
        tracked = subprocess.check_output(["git", "-C", str(CORE), "ls-files"], text=True).splitlines()
        for rel in tracked:
            if rel == "tests/test_core.py":
                continue
            p = CORE / rel
            if not p.is_file():
                continue
            content = p.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("/Users/", content, f"Local macOS user path leaked in tracked file: {rel}")
            self.assertNotIn("../../smoke-test-demo", content, f"External sibling link leaked in tracked file: {rel}")

        # 2. doctor.py passes required environment checks
        r_doc = subprocess.run([sys.executable, str(CORE / "scripts/doctor.py"), "--json"], capture_output=True, text=True)
        self.assertEqual(r_doc.returncode, 0, r_doc.stdout + r_doc.stderr)
        self.assertTrue(json.loads(r_doc.stdout)["passed"])

        # 3. Offline CI core-status + COMPOUND_CORE_PATH relocation recovery
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "portable-spoke"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Portable Spoke",
            ], stdout=subprocess.DEVNULL)

            lock_file = spoke / ".agents/core.lock"
            lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
            self.assertNotIn("/Users/", lock_data["core_path"], "core.lock should store ~/... instead of /Users/<user>")

            # Simulate running on CI / another machine where core_path does not exist
            lock_data["core_path"] = "/nonexistent/ci-runner/compound-core"
            lock_file.write_text(json.dumps(lock_data, indent=2) + "\n", encoding="utf-8")

            spoke_sync = spoke / ".agents/core-tools/scripts/sync_core.py"
            r_off = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r_off.returncode, 0, r_off.stdout + r_off.stderr)
            self.assertIn("offline / standalone", r_off.stdout)

            # Tamper offline -> status still catches drift without needing Hub mounted!
            (spoke / ".agents/skills/core-math-audit/SKILL.md").write_text("DRIFT", encoding="utf-8")
            r_drift = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r_drift.returncode, 1)

            # Recover via COMPOUND_CORE_PATH environment variable
            env = os.environ.copy()
            env["COMPOUND_CORE_PATH"] = str(CORE)
            r_fix = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(spoke), "sync"], env=env, capture_output=True, text=True)
            self.assertEqual(r_fix.returncode, 0, r_fix.stdout + r_fix.stderr)

    def test_kiro_adapter_bootstrap_sync_and_drift(self) -> None:
        """Tier-1 Kiro gate: verify --kiro installs .kiro/skills/core-* and .kiro/hooks/block-secrets.json and detects drift."""
        with tempfile.TemporaryDirectory() as tmp:
            kiro_spoke = Path(tmp) / "kiro-spoke"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(kiro_spoke), "--name", "Kiro Spoke", "--kiro",
            ], stdout=subprocess.DEVNULL)

            self.assertTrue((kiro_spoke / ".kiro/skills/core-spec-visual/SKILL.md").is_file())
            self.assertTrue((kiro_spoke / ".kiro/skills/core-visual-inspect/SKILL.md").is_file())
            hook_file = kiro_spoke / ".kiro/hooks/block-secrets.json"
            self.assertTrue(hook_file.is_file())
            hook_json = json.loads(hook_file.read_text(encoding="utf-8"))
            self.assertEqual(hook_json["version"], "v1")
            self.assertEqual(hook_json["hooks"][0]["trigger"], "PostFileSave")
            self.assertIn(".agents/telemetry/", (kiro_spoke / ".gitignore").read_text(encoding="utf-8"))

            lock = json.loads((kiro_spoke / ".agents/core.lock").read_text(encoding="utf-8"))
            self.assertTrue(lock.get("kiro"))

            # Zero drift initially
            spoke_sync = kiro_spoke / ".agents/core-tools/scripts/sync_core.py"
            r_ok = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(kiro_spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)

            # Tamper with .kiro/skills -> status MUST catch drift
            (kiro_spoke / ".kiro/skills/core-spec-visual/SKILL.md").write_text("TAMPERED", encoding="utf-8")
            r_bad = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(kiro_spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r_bad.returncode, 1)
            self.assertIn(".kiro/skills/core-spec-visual", r_bad.stdout)

            # Re-sync repairs .kiro/ automatically because kiro=true is persisted in core.lock
            subprocess.check_call([sys.executable, str(spoke_sync), "--repo", str(kiro_spoke), "sync"], stdout=subprocess.DEVNULL)
            r_fixed = subprocess.run([sys.executable, str(spoke_sync), "--repo", str(kiro_spoke), "status"], capture_output=True, text=True)
            self.assertEqual(r_fixed.returncode, 0, r_fixed.stdout + r_fixed.stderr)

    def test_behavioral_telemetry_jsonl_zero_pii_and_unified_digest(self) -> None:
        """Verify gates, handoff, sync, and secret guard emit zero-PII events.jsonl merged into telemetry_digest.py."""
        with tempfile.TemporaryDirectory() as tmp:
            spoke = Path(tmp) / "tel-spoke"
            subprocess.check_call([
                sys.executable, str(CORE / "scripts/bootstrap_project.py"),
                "--core", str(CORE), "--target", str(spoke), "--name", "Telemetry Spoke",
            ], stdout=subprocess.DEVNULL)

            # Run verify_alignment, verify_math, handoff_dsh, and block-secrets guard inside spoke
            subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/verify_alignment.py"), "--repo", str(spoke),
            ], check=True, capture_output=True)
            subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/verify_math.py"), "docs",
            ], cwd=spoke, check=True, capture_output=True)

            spec = spoke / "docs/specs/001.md"
            spec.write_text("# Spec 001\nSINGLE-THREADED\n", encoding="utf-8")
            subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/handoff_dsh.py"),
                "--repo", str(spoke), "--spec", "docs/specs/001.md", "--allow-dirty",
            ], check=True, capture_output=True)

            # Trigger secret guard with synthetic token -> MUST log guard_trigger without leaking token
            fake_tok = "sk-proj-" + "Z" * 28
            subprocess.run(
                ["bash", str(spoke / ".agents/core-tools/guards/block-secrets.sh")],
                cwd=spoke,
                input=json.dumps({"toolCall": {"name": "write_file", "args": {"Content": fake_tok}}}),
                check=True,
                capture_output=True,
                text=True,
            )

            events_file = spoke / ".agents/telemetry/events.jsonl"
            self.assertTrue(events_file.is_file())
            raw_jsonl = events_file.read_text(encoding="utf-8")
            self.assertNotIn(fake_tok, raw_jsonl, "Blocked secret MUST NEVER appear in telemetry log!")
            self.assertNotIn("/Users/", raw_jsonl, "Local /Users/ path MUST NEVER appear in telemetry log!")

            # Unified telemetry_digest --json --save merges execution events and writes telemetry-summary.md
            r_dig = subprocess.run([
                sys.executable, str(spoke / ".agents/core-tools/scripts/telemetry_digest.py"),
                "--repo", str(spoke), "--json", "--save",
            ], capture_output=True, text=True)
            self.assertEqual(r_dig.returncode, 0, r_dig.stderr)
            rep = json.loads(r_dig.stdout)
            ex = rep["execution"]
            self.assertGreaterEqual(ex["gateRunsTotal"], 2)
            self.assertGreaterEqual(ex["handoffsTotal"], 1)
            self.assertGreaterEqual(ex["coreSyncs"], 1)
            self.assertGreaterEqual(ex["guardTriggers"], 1)
            self.assertIsNotNone(ex["oracleCatchRatio"])
            self.assertTrue((spoke / "docs/alignment/telemetry-summary.md").is_file())


if __name__ == "__main__":
    unittest.main()
