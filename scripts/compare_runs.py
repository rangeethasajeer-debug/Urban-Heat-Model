"""T-33 (UHM-77): compare two ML-1 runs and record pass/fail evidence.  Group B.

Two equivalent runs (same code, image, inputs and configuration) must give identical agreed outputs. This module
compares two run folders and answers one question: are they identical? Any difference is reported, never hidden.

What is compared (every artifact is looked up recursively inside each run folder):
  * run reports        run_*.json       held-out metrics (rmse, mae, r2, n, n_test) and every other field
  * prediction tables  *.parquet/*.csv  matched by STABLE ID (cell_id, block_id, feature, id), not by row order
  * block exports      *.geojson        matched by block_id: properties and geometry

Rules (from the sprint plan):
  * Default tolerance is zero: values must be exactly equal. NaN equals NaN; null positions must match.
  * Volatile metadata (timestamps etc.) is skipped ONLY for the keys listed in VOLATILE_KEYS / --volatile-key and
    every skipped path is written to the evidence. A tolerance or an exclusion needs team approval; the evidence
    says so whenever one was used.
  * Artifacts that exist in only one run are a failure. At least one run report and one table are required.
  * Byte-for-byte file equality is reported for information only (parquet metadata can differ when data is equal).

Library:   from compare_runs import compare_runs ; result = compare_runs("runs/run_a", "runs/run_b")
CLI:       python scripts/compare_runs.py runs/run_a runs/run_b --config config.yaml --snapshot data/snapshot_<tag>.parquet
Exit code: 0 identical | 1 differences found (escalate) | 2 bad input
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import math
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_numeric_dtype

ROOT = Path(__file__).resolve().parents[1]

# Keys whose values change on every run by design. Anything added here needs team approval.
VOLATILE_KEYS = ("created_utc", "created_at", "timestamp", "time", "started_at", "finished_at",
                 "duration_s", "elapsed_s", "runtime_s", "hostname")
METRIC_KEYS = frozenset({"rmse", "mae", "r2", "n", "n_test"})   # held-out metrics, listed first in the evidence
ID_CANDIDATES = ("cell_id", "block_id", "feature", "id")
TABLE_SUFFIXES = (".parquet", ".csv")


# --------------------------------------------------------------------------- helpers
def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _native(v: Any) -> Any:
    """Make a value JSON-safe for the evidence file."""
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, bytes):
        return f"<{len(v)} bytes>"
    return None if v is pd.NA else str(v)


def _close(x: Any, y: Any, rtol: float, atol: float) -> bool:
    """Equality with NaN == NaN; exact when both tolerances are zero."""
    num = (int, float, np.integer, np.floating)
    if isinstance(x, num) and isinstance(y, num) and not isinstance(x, bool) and not isinstance(y, bool):
        if math.isnan(x) and math.isnan(y):
            return True
        if rtol == 0 and atol == 0:
            return x == y
        return math.isclose(x, y, rel_tol=rtol, abs_tol=atol)
    return x == y


def _flatten(obj: Any, prefix: tuple = ()) -> dict[tuple, Any]:
    """Nested dict/list -> {path tuple: leaf}. List positions become integer path parts."""
    if isinstance(obj, dict):
        out: dict[tuple, Any] = {}
        for k, v in obj.items():
            out.update(_flatten(v, prefix + (k,)))
        return out or {prefix: {}}
    if isinstance(obj, list):
        out = {}
        for i, v in enumerate(obj):
            out.update(_flatten(v, prefix + (i,)))
        return out or {prefix: []}
    return {prefix: obj}


def _p(path: tuple) -> str:
    return ".".join(str(x) for x in path) or "<root>"


# --------------------------------------------------------------------------- JSON run reports
def compare_reports(a: Any, b: Any, volatile: Iterable[str], rtol: float, atol: float) -> dict:
    """Compare two run-report objects. Returns metric mismatches, other mismatches and the excluded paths."""
    volatile = set(volatile)
    fa, fb = _flatten(a), _flatten(b)
    metric_bad, other_bad, excluded = [], [], []
    n_metrics = n_other = 0
    for path in sorted(set(fa) | set(fb), key=_p):
        if any(isinstance(part, str) and part in volatile for part in path):
            excluded.append(_p(path))
            continue
        is_metric = isinstance(path[-1] if path else None, str) and path[-1] in METRIC_KEYS
        n_metrics, n_other = n_metrics + is_metric, n_other + (not is_metric)
        if path not in fa or path not in fb:
            bad = {"path": _p(path), "run_a": _native(fa.get(path, "<missing>")), "run_b": _native(fb.get(path, "<missing>"))}
        elif not _close(fa[path], fb[path], rtol, atol):
            bad = {"path": _p(path), "run_a": _native(fa[path]), "run_b": _native(fb[path])}
        else:
            continue
        (metric_bad if is_metric else other_bad).append(bad)
    return {"metric_mismatches": metric_bad, "other_mismatches": other_bad, "excluded_paths": excluded,
            "metric_values_compared": n_metrics, "other_values_compared": n_other}


# --------------------------------------------------------------------------- tables (parquet / csv)
def _read_table(path: Path) -> pd.DataFrame:
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)


def _column_mismatch(sa: pd.Series, sb: pd.Series, rtol: float, atol: float):
    """Boolean mismatch mask (one entry per row) plus the max absolute difference for numeric columns."""
    na, nb = sa.isna().to_numpy(), sb.isna().to_numpy()
    both = ~na & ~nb
    max_diff = None
    if is_numeric_dtype(sa) and is_numeric_dtype(sb) and not is_bool_dtype(sa) and not is_bool_dtype(sb):
        xa = sa.to_numpy(dtype="float64", na_value=np.nan)
        xb = sb.to_numpy(dtype="float64", na_value=np.nan)
        same = (xa == xb) if (rtol == 0 and atol == 0) else np.isclose(xa, xb, rtol=rtol, atol=atol, equal_nan=True)
        value_bad = both & ~same
        if both.any():
            max_diff = float(np.nanmax(np.abs(xa[both] - xb[both])))
    else:
        va, vb = sa.to_numpy(dtype=object), sb.to_numpy(dtype=object)
        value_bad = np.zeros(len(sa), dtype=bool)
        for i in np.flatnonzero(both):
            value_bad[i] = not _close(va[i], vb[i], rtol, atol)
    return (na != nb) | value_bad, max_diff


def compare_tables(a: pd.DataFrame, b: pd.DataFrame, rtol: float, atol: float, max_examples: int = 5) -> dict:
    """Compare two tables by stable ID. Row order does not matter; IDs, columns, values and nulls must match."""
    issues: list[str] = []
    notes: list[str] = []
    id_col = next((c for c in ID_CANDIDATES if c in a.columns and c in b.columns), None)
    if id_col is None:
        notes.append("No stable ID column (cell_id/block_id/feature/id) in both runs: compared by row order.")
        a, b = a.reset_index(drop=True), b.reset_index(drop=True)
        ids_a = ids_b = None
    else:
        ids_a, ids_b = a[id_col].astype(str), b[id_col].astype(str)
        for label, ids in (("run A", ids_a), ("run B", ids_b)):
            if ids.duplicated().any():
                issues.append(f"{label} has {int(ids.duplicated().sum())} duplicated {id_col} values")
        only_a, only_b = sorted(set(ids_a) - set(ids_b)), sorted(set(ids_b) - set(ids_a))
        if only_a:
            issues.append(f"{len(only_a)} {id_col} values only in run A (first: {only_a[:5]})")
        if only_b:
            issues.append(f"{len(only_b)} {id_col} values only in run B (first: {only_b[:5]})")

    cols_a, cols_b = set(a.columns), set(b.columns)
    if cols_a != cols_b:
        issues.append(f"column sets differ: only A {sorted(cols_a - cols_b)}, only B {sorted(cols_b - cols_a)}")

    column_diffs: dict[str, dict] = {}
    can_align = not any("duplicated" in i or "only in run" in i for i in issues)
    if can_align and len(a) == len(b):
        if id_col is not None:
            a = a.assign(_id=ids_a).sort_values("_id", kind="mergesort").reset_index(drop=True)
            b = b.assign(_id=ids_b).sort_values("_id", kind="mergesort").reset_index(drop=True)
            labels = a["_id"].to_numpy()
        else:
            labels = np.arange(len(a))
        for col in sorted((cols_a & cols_b) - {"_id"}):
            bad, max_diff = _column_mismatch(a[col], b[col], rtol, atol)
            if str(a[col].dtype) != str(b[col].dtype):
                notes.append(f"dtype of '{col}' differs: {a[col].dtype} vs {b[col].dtype} (values compared)")
            if bad.any():
                idx = np.flatnonzero(bad)[:max_examples]
                column_diffs[col] = {
                    "mismatching_rows": int(bad.sum()), "max_abs_diff": max_diff,
                    "examples": [{"id": _native(labels[i]), "run_a": _native(a[col].iloc[i]),
                                  "run_b": _native(b[col].iloc[i])} for i in idx]}
        if column_diffs:
            issues.append(f"{len(column_diffs)} column(s) differ: {sorted(column_diffs)}")
    elif can_align:
        issues.append(f"row counts differ: {len(a)} vs {len(b)}")

    return {"id_column": id_col, "rows_a": int(len(a)), "rows_b": int(len(b)), "issues": issues, "notes": notes,
            "column_diffs": column_diffs, "columns_compared": len((cols_a & cols_b) - {"_id"})}


# --------------------------------------------------------------------------- GeoJSON block exports
def compare_geojson(a: dict, b: dict, rtol: float, atol: float, max_examples: int = 5) -> dict:
    """Compare two FeatureCollections by block_id: properties (with tolerance rules) and geometry."""
    def index(fc: dict, label: str, issues: list[str]) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for i, ft in enumerate(fc.get("features", [])):
            props = ft.get("properties") or {}
            key = str(props.get("block_id", ft.get("id", f"#{i}")))
            if key in out:
                issues.append(f"{label}: duplicate block_id {key}")
            out[key] = ft
        return out

    issues: list[str] = []
    fa, fb = index(a, "run A", issues), index(b, "run B", issues)
    only_a, only_b = sorted(set(fa) - set(fb)), sorted(set(fb) - set(fa))
    if only_a:
        issues.append(f"{len(only_a)} block_id values only in run A (first: {only_a[:5]})")
    if only_b:
        issues.append(f"{len(only_b)} block_id values only in run B (first: {only_b[:5]})")

    examples, bad_blocks = [], 0
    for key in sorted(set(fa) & set(fb)):
        pa, pb = _flatten(fa[key].get("properties") or {}), _flatten(fb[key].get("properties") or {})
        diffs = [_p(k) for k in sorted(set(pa) | set(pb), key=_p)
                 if k not in pa or k not in pb or not _close(pa[k], pb[k], rtol, atol)]
        ga, gb = fa[key].get("geometry"), fb[key].get("geometry")
        if ga != gb:
            if rtol == 0 and atol == 0:
                diffs.append("geometry")
            else:
                xa, xb = _flatten(ga or {}), _flatten(gb or {})
                if set(xa) != set(xb) or any(not _close(xa[k], xb[k], rtol, atol) for k in xa):
                    diffs.append("geometry")
        if diffs:
            bad_blocks += 1
            if len(examples) < max_examples:
                examples.append({"block_id": key, "differing_fields": diffs})
    if bad_blocks:
        issues.append(f"{bad_blocks} block(s) differ in properties or geometry")
    return {"features_a": len(fa), "features_b": len(fb), "issues": issues, "notes": [],
            "mismatching_blocks": bad_blocks, "examples": examples}


# --------------------------------------------------------------------------- run folders
def discover(run_dir: Path, exclude: Iterable[str] = ()) -> dict[str, Path]:
    """Relative POSIX path -> file for every comparable artifact under a run folder."""
    found: dict[str, Path] = {}
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file() or any(part.startswith(".") for part in path.relative_to(run_dir).parts):
            continue
        rel = path.relative_to(run_dir).as_posix()
        is_report = path.suffix == ".json" and path.name.startswith("run_")
        if (is_report or path.suffix in TABLE_SUFFIXES or path.suffix == ".geojson") \
                and not any(fnmatch.fnmatch(rel, pat) for pat in exclude):
            found[rel] = path
    return found


def _check(name: str, problems: list[str], summary_ok: str, **details: Any) -> dict:
    return {"name": name, "status": "FAIL" if problems else "PASS",
            "summary": "; ".join(problems) if problems else summary_ok, "details": details}


def compare_runs(run_a: str | Path, run_b: str | Path, rtol: float = 0.0, atol: float = 0.0,
                 volatile_keys: Iterable[str] = VOLATILE_KEYS, exclude: Iterable[str] = (),
                 max_examples: int = 5) -> dict:
    """Compare two run folders. result["passed"] is True only if every check passes."""
    run_a, run_b = Path(run_a), Path(run_b)
    for d in (run_a, run_b):
        if not d.is_dir():
            raise FileNotFoundError(f"run folder not found: {d}")
    volatile_keys = tuple(volatile_keys)
    arts_a, arts_b = discover(run_a, exclude), discover(run_b, exclude)
    checks: list[dict] = []

    # 1. both runs must hold the same artifacts, including at least one report and one table
    only_a, only_b = sorted(set(arts_a) - set(arts_b)), sorted(set(arts_b) - set(arts_a))
    issues = ([f"only in run A: {only_a}"] if only_a else []) + ([f"only in run B: {only_b}"] if only_b else [])
    common = sorted(set(arts_a) & set(arts_b))
    reports = [r for r in common if r.endswith(".json") and Path(r).name.startswith("run_")]
    tables = [r for r in common if r.endswith(TABLE_SUFFIXES)]
    geos = [r for r in common if r.endswith(".geojson")]
    if not reports:
        issues.append("no run report (run_*.json) found in both runs")
    if not tables and not geos:
        issues.append("no prediction/block table (.parquet, .csv, .geojson) found in both runs")
    checks.append(_check("artifacts_present", issues, f"{len(common)} artifact(s) present in both runs",
                         artifacts=common))

    excluded_paths: list[str] = []
    # 2. run reports: held-out metrics first, then every other field
    for rel in reports:
        a, b = (json.loads(arts_a[rel].read_text()), json.loads(arts_b[rel].read_text()))
        r = compare_reports(a, b, volatile_keys, rtol, atol)
        excluded_paths += [f"{rel}: {p}" for p in r["excluded_paths"]]
        checks.append(_check(f"held_out_metrics [{rel}]",
                             [f"{len(r['metric_mismatches'])} of {r['metric_values_compared']} metric values differ"]
                             if r["metric_mismatches"] else (["no metric values found in the report"]
                                                              if not r["metric_values_compared"] else []),
                             f"{r['metric_values_compared']} metric values identical",
                             mismatches=r["metric_mismatches"][:50]))
        checks.append(_check(f"report_fields [{rel}]",
                             [f"{len(r['other_mismatches'])} field(s) differ"] if r["other_mismatches"] else [],
                             f"{r['other_values_compared']} other fields identical "
                             f"({len(r['excluded_paths'])} volatile field(s) skipped)",
                             mismatches=r["other_mismatches"][:50]))

    # 3. prediction / block tables by stable ID
    for rel in tables:
        r = compare_tables(_read_table(arts_a[rel]), _read_table(arts_b[rel]), rtol, atol, max_examples)
        checks.append(_check(f"table [{rel}]", r["issues"],
                             f"{r['rows_a']} rows matched by {r['id_column']}; {r['columns_compared']} columns identical",
                             byte_identical=sha256_file(arts_a[rel]) == sha256_file(arts_b[rel]), **r))

    # 4. GeoJSON block exports
    for rel in geos:
        r = compare_geojson(json.loads(arts_a[rel].read_text()), json.loads(arts_b[rel].read_text()),
                            rtol, atol, max_examples)
        checks.append(_check(f"geojson [{rel}]", r["issues"], f"{r['features_a']} blocks identical",
                             byte_identical=sha256_file(arts_a[rel]) == sha256_file(arts_b[rel]), **r))

    approvals = []
    if rtol or atol:
        approvals.append(f"TOLERANCE USED (rtol={rtol}, atol={atol}): needs team approval before this counts as identical")
    if excluded_paths:
        approvals.append(f"{len(excluded_paths)} volatile field(s) excluded: needs team approval (listed in settings)")
    return {
        "passed": all(c["status"] == "PASS" for c in checks),
        "run_a": str(run_a), "run_b": str(run_b),
        "settings": {"rtol": rtol, "atol": atol, "volatile_keys": list(volatile_keys),
                     "excluded_paths": excluded_paths, "exclude_patterns": list(exclude)},
        "approvals_needed": approvals,
        "checks": checks,
    }


# --------------------------------------------------------------------------- provenance + evidence output
def collect_provenance(config: Path | None = None, snapshot: Path | None = None) -> dict:
    prov: dict[str, Any] = {"compared_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "python": platform.python_version(), "platform": platform.platform()}
    for name in ("numpy", "pandas", "pyarrow", "scikit-learn", "xgboost"):
        try:
            from importlib.metadata import version
            prov[name] = version(name)
        except Exception:
            prov[name] = None
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10)
        prov["git_commit"] = out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        prov["git_commit"] = None
    for label, path in (("config_sha256", config), ("snapshot_sha256", snapshot)):
        prov[label] = sha256_file(path) if path and Path(path).is_file() else None
        if path and not Path(path).is_file():
            prov[f"{label}_note"] = f"file not found: {path}"
    return prov


def to_markdown(result: dict) -> str:
    verdict = "PASS: runs are identical" if result["passed"] else "FAIL: differences found, escalate to the team"
    lines = ["# T-33 reproducibility comparison (UHM-77)", "", f"**Result: {verdict}**", "",
             f"- Run A: `{result['run_a']}`", f"- Run B: `{result['run_b']}`",
             f"- Tolerance: rtol={result['settings']['rtol']}, atol={result['settings']['atol']}", ""]
    if result["approvals_needed"]:
        lines += ["## Approval needed", *[f"- {a}" for a in result["approvals_needed"]], ""]
    lines += ["## Checks", "", "| Status | Check | Summary |", "|---|---|---|"]
    lines += [f"| {c['status']} | {c['name']} | {c['summary'].replace('|', '/')} |" for c in result["checks"]]
    for c in result["checks"]:
        if c["status"] == "FAIL":
            lines += ["", f"### Mismatch detail: {c['name']}",
                      "```json", json.dumps({k: v for k, v in c["details"].items() if k in
                                            ("mismatches", "column_diffs", "examples")}, indent=2, default=str), "```"]
    if result["settings"]["excluded_paths"]:
        lines += ["", "## Volatile fields skipped", *[f"- {p}" for p in result["settings"]["excluded_paths"]]]
    if "provenance" in result:
        lines += ["", "## Provenance", "```json", json.dumps(result["provenance"], indent=2), "```"]
    return "\n".join(lines) + "\n"


def write_evidence(result: dict, out_base: Path) -> tuple[Path, Path]:
    out_base.parent.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_base.with_suffix(".json"), out_base.with_suffix(".md")
    json_path.write_text(json.dumps(result, indent=2, default=str))
    md_path.write_text(to_markdown(result))
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run_a", type=Path)
    p.add_argument("run_b", type=Path)
    p.add_argument("--rtol", type=float, default=0.0, help="relative tolerance (default 0 = exact; needs approval)")
    p.add_argument("--atol", type=float, default=0.0, help="absolute tolerance (default 0 = exact; needs approval)")
    p.add_argument("--volatile-key", action="append", default=[], metavar="KEY",
                   help=f"extra report key to skip (needs approval); defaults: {', '.join(VOLATILE_KEYS)}")
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="skip artifacts matching this path glob")
    p.add_argument("--config", type=Path, default=ROOT / "config.yaml", help="hashed into the evidence")
    p.add_argument("--snapshot", type=Path, default=None, help="snapshot parquet, hashed into the evidence")
    p.add_argument("--out", type=Path, default=Path("evidence/T-33_comparison"),
                   help="evidence base path; writes <out>.json and <out>.md")
    a = p.parse_args(argv)
    try:
        result = compare_runs(a.run_a, a.run_b, a.rtol, a.atol, (*VOLATILE_KEYS, *a.volatile_key), a.exclude)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result["provenance"] = collect_provenance(a.config, a.snapshot)
    json_path, md_path = write_evidence(result, a.out)
    for c in result["checks"]:
        print(f"[{c['status']}] {c['name']}: {c['summary']}")
    for note in result["approvals_needed"]:
        print(f"NOTE: {note}")
    print(f"\n{'PASS: runs are identical' if result['passed'] else 'FAIL: differences found, escalate'}")
    print(f"evidence: {json_path} and {md_path}")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
