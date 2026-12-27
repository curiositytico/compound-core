#!/usr/bin/env python3
"""Deterministic Tier-1 Generic Math Verification Oracle.

Verifies quantitative accuracy across:
  1. Spreadsheets (.xlsx) — zero third-party deps (parses OOXML via zipfile + xml.etree):
     - Detects Excel error tokens (#REF!, #DIV/0!, #VALUE!, #NAME?, #N/A, #NUM!, #NULL!)
     - Flags formula cells missing cached values
  2. CSV tables (.csv) — detects NaN/Inf/Excel errors and cross-foots Total/Sum rows
  3. Markdown documents (.md) —
     - Cross-foots pipe tables ending in Total / Sum / Subtotal rows
     - Evaluates explicit inline math assertions: <!-- math-check: 120 * 12 == 1440 -->
       using a strict safe AST evaluator (NEVER eval())
     - Flags leaked error strings (#REF!, #DIV/0!, NaN) in prose

Exits 0 on clean pass, 1 on any mathematical failure.
"""

from __future__ import annotations

import argparse
import ast
import csv
import json
import math
import operator
import re
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

EXCEL_ERRORS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!")
TOTAL_LABELS = {"total", "totals", "sum", "subtotal", "grand total"}
MATH_CHECK_RE = re.compile(r"<!--\s*math-check\s*:\s*(.+?)\s*-->")
PROSE_ERROR_RE = re.compile(r"(?<![A-Za-z0-9_])(#REF!|#DIV/0!|#VALUE!|#NAME\?|#N/A|#NUM!|#NULL!)(?![A-Za-z0-9_])")

def safe_pow(a, b):
    if isinstance(b, (int, float)) and abs(b) > 1000:
        raise ValueError(f"Exponent {b} exceeds safe limit (1000)")
    if isinstance(a, int) and isinstance(b, int) and b > 0 and a != 0 and abs(a).bit_length() * b > 4096:
        raise ValueError("Integer power result exceeds safe bit-length limit")
    return operator.pow(a, b)


SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: safe_pow,
}
SAFE_UNARYOPS = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
SAFE_CMPOPS = {
    ast.Eq: lambda a, b: math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b,
    ast.NotEq: lambda a, b: not (math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b),
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}
SAFE_FUNCS = {"abs": abs, "round": round, "min": min, "max": max, "sum": sum}


def safe_eval_expr(expr: str):
    if len(expr) > 512:
        raise ValueError("math-check expression exceeds 512-character safety limit")
    tree = ast.parse(expr, mode="eval")

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool)):
            return node.value
        if isinstance(node, ast.List):
            return [_eval(elt) for elt in node.elts]
        if isinstance(node, ast.Tuple):
            return tuple(_eval(elt) for elt in node.elts)
        if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARYOPS:
            return SAFE_UNARYOPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BINOPS:
            return SAFE_BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.BoolOp):
            vals = [_eval(v) for v in node.values]
            return all(vals) if isinstance(node.op, ast.And) else any(vals)
        if isinstance(node, ast.Compare):
            left = _eval(node.left)
            for op, comp in zip(node.ops, node.comparators):
                if type(op) not in SAFE_CMPOPS:
                    raise ValueError(f"Unsupported comparison operator: {type(op).__name__}")
                right = _eval(comp)
                if not SAFE_CMPOPS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCS:
            args = [_eval(a) for a in node.args]
            return SAFE_FUNCS[node.func.id](*args)
        raise ValueError(f"Disallowed AST expression element: {type(node).__name__}")

    return _eval(tree)


def parse_number(raw: str) -> tuple[float, bool] | None:
    """Parse formatted numbers like '$1,250.50', '**42.0%**', '(150)' -> (value, is_percent)."""
    s = raw.strip().strip("*`_~").strip()
    if not s:
        return None
    is_pct = s.endswith("%")
    if is_pct:
        s = s[:-1].strip()
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative = True
        s = s[1:-1].strip()
    s = re.sub(r"^[\$€£¥+]", "", s).replace(",", "").replace("_", "").strip()
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", s):
        return None
    val = float(s)
    if negative:
        val = -val
    return val, is_pct


def is_total_label(cell: str) -> bool:
    cleaned = re.sub(r"[*_`:#]+", "", cell).strip().lower()
    return cleaned in TOTAL_LABELS


def check_table_totals(rows: list[list[str]], source: str, table_idx: int, findings: list[dict], checks: list[str]) -> None:
    if len(rows) < 3:
        return
    headers = rows[0]
    body = rows[1:]
    for r_idx, row in enumerate(body):
        if not row or not is_total_label(row[0]):
            continue
        prior_rows = body[:r_idx]
        if not prior_rows:
            continue
        num_cols = min(len(headers), len(row))
        for col_idx in range(1, num_cols):
            total_parsed = parse_number(row[col_idx])
            if total_parsed is None:
                continue
            total_val, total_is_pct = total_parsed
            col_vals: list[float] = []
            col_all_numeric = True
            for pr in prior_rows:
                if col_idx >= len(pr):
                    col_all_numeric = False
                    break
                p = parse_number(pr[col_idx])
                if p is None:
                    col_all_numeric = False
                    break
                if p[1] != total_is_pct:
                    col_all_numeric = False
                    break
                col_vals.append(p[0])
            if not col_all_numeric or len(col_vals) < 2:
                continue
            expected = sum(col_vals)
            tol = max(0.02, abs(expected) * 1e-4)
            col_name = headers[col_idx].strip().strip("*`") or f"col#{col_idx + 1}"
            if abs(expected - total_val) > tol:
                findings.append({
                    "file": source,
                    "kind": "table-total-mismatch",
                    "detail": f"Table #{table_idx} column '{col_name}' total is {total_val:g} but rows sum to {expected:g}",
                })
            else:
                checks.append(f"{source} table#{table_idx} '{col_name}' sum={expected:g}")


def audit_markdown(path: Path, findings: list[dict], checks: list[str]) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # 1. Explicit inline math-check assertions
    for line_no, line in enumerate(lines, start=1):
        for m in MATH_CHECK_RE.finditer(line):
            expr = m.group(1).strip()
            try:
                res = safe_eval_expr(expr)
                if res is not True:
                    findings.append({
                        "file": str(path),
                        "line": line_no,
                        "kind": "math-check-failed",
                        "detail": f"Assertion `{expr}` evaluated to {res!r}",
                    })
                else:
                    checks.append(f"{path}:{line_no} math-check `{expr}`")
            except Exception as exc:  # noqa: BLE001
                findings.append({
                    "file": str(path),
                    "line": line_no,
                    "kind": "math-check-error",
                    "detail": f"Invalid assertion `{expr}`: {exc}",
                })

        # 2. Raw leaked spreadsheet error tokens outside code fences
        if not line.strip().startswith("```") and "math-audit" not in str(path):
            em = PROSE_ERROR_RE.search(line)
            if em and "`" not in line:
                findings.append({
                    "file": str(path),
                    "line": line_no,
                    "kind": "leaked-error-token",
                    "detail": f"Found spreadsheet error token `{em.group(1)}` in Markdown prose",
                })

    # 3. Markdown pipe tables
    in_fence = False
    cur_table: list[list[str]] = []
    table_idx = 0

    def flush_table() -> None:
        nonlocal cur_table, table_idx
        if len(cur_table) >= 3:
            # Remove alignment separator row (e.g., | :--- | ---: |)
            if all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in cur_table[1] if c.strip()):
                cleaned = [cur_table[0]] + cur_table[2:]
                table_idx += 1
                check_table_totals(cleaned, str(path), table_idx, findings, checks)
        cur_table = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            flush_table()
            continue
        if in_fence:
            continue
        if "|" in stripped and stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped[1:-1].split("|")]
            cur_table.append(cells)
        else:
            flush_table()
    flush_table()


def audit_csv(path: Path, findings: list[dict], checks: list[str]) -> None:
    with path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return
    for r_no, row in enumerate(rows, start=1):
        for c_no, cell in enumerate(row, start=1):
            val = cell.strip()
            if val in EXCEL_ERRORS or val.lower() in {"nan", "inf", "-inf", "infinity"}:
                findings.append({
                    "file": str(path),
                    "line": r_no,
                    "kind": "csv-error-value",
                    "detail": f"Row {r_no} col {c_no} contains invalid numeric token `{val}`",
                })
    check_table_totals(rows, str(path), 1, findings, checks)


def audit_xlsx(path: Path, findings: list[dict], checks: list[str]) -> None:
    try:
        zf = zipfile.ZipFile(path, "r")
    except zipfile.BadZipFile as exc:
        findings.append({"file": str(path), "kind": "invalid-xlsx", "detail": f"Not a valid XLSX zip archive: {exc}"})
        return

    with zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    txt = "".join(t.text or "" for t in si.iter() if t.tag.endswith("}t") or t.tag == "t")
                    shared_strings.append(txt)

        sheet_names = sorted(n for n in zf.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheet_names:
            findings.append({"file": str(path), "kind": "empty-xlsx", "detail": "No worksheet XML found inside workbook."})
            return

        formula_count = 0
        for sname in sheet_names:
            root = ET.fromstring(zf.read(sname))
            for c in root.iter():
                if not (c.tag.endswith("}c") or c.tag == "c"):
                    continue
                ref = c.attrib.get("r", "?")
                ctype = c.attrib.get("t", "")
                f_node = None
                v_node = None
                for child in c:
                    if child.tag.endswith("}f") or child.tag == "f":
                        f_node = child
                    elif child.tag.endswith("}v") or child.tag == "v":
                        v_node = child

                val_str = ""
                if v_node is not None and v_node.text is not None:
                    val_str = v_node.text.strip()
                    if ctype == "s" and val_str.isdigit():
                        idx = int(val_str)
                        if 0 <= idx < len(shared_strings):
                            val_str = shared_strings[idx]

                if ctype == "e" or val_str in EXCEL_ERRORS:
                    findings.append({
                        "file": str(path),
                        "kind": "xlsx-formula-error",
                        "detail": f"{sname} cell {ref} has Excel error `{val_str or ctype}`",
                    })

                if f_node is not None:
                    formula_count += 1
                    if v_node is None or not (v_node.text or "").strip():
                        findings.append({
                            "file": str(path),
                            "kind": "xlsx-uncached-formula",
                            "detail": f"{sname} cell {ref} formula `={f_node.text or ''}` has no cached result value",
                        })

        checks.append(f"{path} ({len(sheet_names)} sheet(s), {formula_count} formula(s) audited)")


def collect_targets(paths: list[Path]) -> list[Path]:
    exts = {".md", ".csv", ".xlsx"}
    out: list[Path] = []
    skip_dirs = {".git", ".agents", "node_modules", "target", "__pycache__"}
    for p in paths:
        if not p.exists():
            continue
        if p.is_file() and p.suffix.lower() in exts:
            out.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if any(part in skip_dirs for part in child.parts):
                    continue
                if child.is_file() and child.suffix.lower() in exts:
                    out.append(child)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Tier-1 Math Verifier for .xlsx, .csv, and .md files.")
    parser.add_argument("paths", nargs="*", default=["docs"], type=Path, help="Files or directories to audit.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON diagnostics.")
    args = parser.parse_args(argv)

    t0 = time.monotonic()
    targets = collect_targets(args.paths)
    findings: list[dict] = []
    checks: list[str] = []

    for t in targets:
        ext = t.suffix.lower()
        if ext == ".md":
            audit_markdown(t, findings, checks)
        elif ext == ".csv":
            audit_csv(t, findings, checks)
        elif ext == ".xlsx":
            audit_xlsx(t, findings, checks)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    try:
        scripts_dir = Path(__file__).resolve().parent
        if str(scripts_dir) not in sys.path:
            sys.path.insert(0, str(scripts_dir))
        from telemetry_log import emit_event  # noqa: PLC0415

        emit_event(
            Path.cwd(),
            "gate_run",
            {
                "gate": "verify-math",
                "passed": len(findings) == 0,
                "duration_ms": elapsed_ms,
                "files_scanned": len(targets),
                "checks_count": len(checks),
                "codes": sorted({f["kind"] for f in findings}),
            },
        )
    except Exception:  # noqa: BLE001
        pass

    if args.as_json:
        print(json.dumps({
            "passed": len(findings) == 0,
            "files_scanned": len(targets),
            "checks_passed": len(checks),
            "findings": findings,
        }, indent=2))
    else:
        if findings:
            print(f"✗ Math verification FAILED ({len(findings)} issue(s) across {len(targets)} file(s)):", file=sys.stderr)
            for f in findings:
                loc = f"{f['file']}:{f['line']}" if "line" in f else f["file"]
                print(f"  - [{f['kind']}] {loc} — {f['detail']}", file=sys.stderr)
        else:
            print(f"✓ Math verification PASSED ({len(targets)} file(s) scanned, {len(checks)} check(s) verified)")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
