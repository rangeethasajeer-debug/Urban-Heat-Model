"""Section 6: stack every 30 m layer into one frozen feature table (the snapshot).

Jira: T-162 (UHM-209), owner Rangeetha. Closes T-30 (UHM-74) once ``snapshot.tag``
is set in ``config.yaml``.

One row per study-area cell (cell centre inside the buffered study area), keyed by
``cell_id`` = ``"<row>_<col>"`` on the template grid. Missing values stay NaN so the
modelling step decides how to handle them; nothing is filled or dropped here.

Public functions
----------------
build_table(template, layers, cfg, study_area=None, root=None) -> DataFrame
missing_report(df) -> DataFrame
freeze_snapshot(df, cfg, tag, inputs, root, omitted=(), overwrite=False) -> dict
load_snapshot(cfg, root, tag=None, verify=True) -> DataFrame

The pure helpers (``stack_arrays``, ``check_aligned``, ``cell_centres``) take numpy
arrays only, so they can be tested without rasterio.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

LST_NODATA = -9999.0

# Column order from the agreed contract; ml1.schema.SCHEMA wins when it is importable.
DEFAULT_COLUMNS = (
    "cell_id", "x", "y", "lst_c",
    "ndvi", "ndbi", "impervious_pct", "landcover",
    "canopy_pct", "building_pct", "elevation_m", "surface_height_m",
)
REQUIRED_FEATURES = ("ndvi", "ndbi", "impervious_pct", "landcover", "canopy_pct")
OPTIONAL_FEATURES = ("building_pct", "elevation_m", "surface_height_m")
FEATURES = REQUIRED_FEATURES + OPTIONAL_FEATURES
INDEX_COLUMNS = ("cell_id", "x", "y", "lst_c")

_TAG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _schema_columns() -> tuple[str, ...]:
    try:
        from ml1.schema import SCHEMA  # type: ignore
    except ImportError:
        return DEFAULT_COLUMNS
    return tuple(SCHEMA.keys())


# --------------------------------------------------------------------------- #
# Pure helpers (numpy / pandas only)
# --------------------------------------------------------------------------- #
def cell_centres(transform: Sequence[float], rows: np.ndarray, cols: np.ndarray):
    """Cell-centre coordinates for an affine ``(a, b, c, d, e, f)`` transform.

    Works with a rasterio ``Affine`` (its first six values) or a plain tuple.
    """
    a, b, c, d, e, f = tuple(transform)[:6]
    col_c = cols + 0.5
    row_c = rows + 0.5
    x = c + col_c * a + row_c * b
    y = f + col_c * d + row_c * e
    return x, y


def check_aligned(meta: Mapping[str, Any], ref: Mapping[str, Any], name: str) -> None:
    """Raise if a layer's grid differs from the template grid."""
    if tuple(meta["shape"]) != tuple(ref["shape"]):
        raise ValueError(f"{name}: shape {tuple(meta['shape'])} != template {tuple(ref['shape'])}")
    if str(meta["crs"]) != str(ref["crs"]):
        raise ValueError(f"{name}: CRS {meta['crs']} != template {ref['crs']}")
    t, r = np.asarray(tuple(meta["transform"])[:6], float), np.asarray(tuple(ref["transform"])[:6], float)
    if not np.allclose(t, r, rtol=0, atol=1e-6):
        raise ValueError(f"{name}: transform {tuple(t)} != template {tuple(r)}")


def stack_arrays(
    lst: np.ndarray,
    features: Mapping[str, np.ndarray],
    transform: Sequence[float],
    study_mask: np.ndarray,
    columns: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Stack 2-D arrays on one grid into a table of study-area cells.

    ``lst`` and every feature must have the same shape as ``study_mask``. LST values
    equal to ``LST_NODATA`` become NaN. Required features must all be present;
    optional ones may be missing (record them with ``omitted`` when freezing).
    """
    study_mask = np.asarray(study_mask, bool)
    shape = study_mask.shape
    if lst.shape != shape:
        raise ValueError(f"lst_c: shape {lst.shape} != grid {shape}")

    unknown = sorted(set(features) - set(FEATURES))
    if unknown:
        raise ValueError(f"Unknown feature names (not in the snapshot schema): {unknown}")
    missing_required = [f for f in REQUIRED_FEATURES if f not in features]
    if missing_required:
        raise ValueError(f"Required features missing: {missing_required}")
    for name, arr in features.items():
        if arr.shape != shape:
            raise ValueError(f"{name}: shape {arr.shape} != grid {shape}")
    if not study_mask.any():
        raise ValueError("The study-area mask selects no cells.")

    rows, cols = np.nonzero(study_mask)
    x, y = cell_centres(transform, rows, cols)

    lst_vals = lst[rows, cols].astype("float64")
    lst_vals[lst_vals == LST_NODATA] = np.nan

    data: dict[str, Any] = {
        "cell_id": np.char.add(np.char.add(rows.astype(str), "_"), cols.astype(str)),
        "x": x.astype("float64"),
        "y": y.astype("float64"),
        "lst_c": lst_vals,
    }
    for name, arr in features.items():
        vals = arr[rows, cols].astype("float64")
        if name == "landcover":
            data[name] = pd.array(np.where(np.isnan(vals), pd.NA, vals), dtype="Int16")
        else:
            data[name] = vals.astype("float32")

    df = pd.DataFrame(data)
    df["cell_id"] = df["cell_id"].astype("string")

    order = [c for c in (columns or _schema_columns()) if c in df.columns]
    extra = [c for c in df.columns if c not in order]
    if extra:
        raise ValueError(f"Columns not in the schema: {extra}")
    df = df[order]

    if not df["cell_id"].is_unique:
        raise ValueError("cell_id values are not unique.")
    return df.reset_index(drop=True)


def missing_report(df: pd.DataFrame) -> pd.DataFrame:
    """Missing cells per column (count and %), largest first."""
    n = len(df)
    missing = df.isna().sum()
    out = pd.DataFrame({
        "missing_cells": missing.astype(int),
        "missing_pct": (100 * missing / n).round(2) if n else 0.0,
    })
    out.index.name = "column"
    return out.sort_values("missing_cells", ascending=False)


def check_tag(tag: str) -> str:
    if not isinstance(tag, str) or not _TAG_PATTERN.match(tag):
        raise ValueError(
            f"Invalid snapshot tag {tag!r}: use letters, digits, '.', '_' or '-' "
            "(for example '20261210-v1')."
        )
    return tag


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def build_manifest(
    df: pd.DataFrame,
    cfg: Mapping[str, Any],
    tag: str,
    inputs: Mapping[str, str | Path],
    parquet_path: str | Path,
    omitted: Sequence[str] = (),
    git_commit: str | None = None,
) -> dict[str, Any]:
    """Everything needed to trace a snapshot back to its inputs."""
    missing = missing_report(df)
    return {
        "tag": tag,
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": git_commit,
        "rows": int(len(df)),
        "rows_with_lst": int(df["lst_c"].notna().sum()),
        "rows_complete": int(df.notna().all(axis=1).sum()),
        "columns": {c: str(t) for c, t in df.dtypes.items()},
        "missing": {
            c: {"cells": int(r.missing_cells), "pct": float(r.missing_pct)}
            for c, r in missing.iterrows()
        },
        "omitted_features": sorted(omitted),
        "snapshot": {"file": Path(parquet_path).name, "sha256": sha256_file(parquet_path)},
        "inputs": {
            name: {"file": Path(p).name, "sha256": sha256_file(p), "bytes": Path(p).stat().st_size}
            for name, p in inputs.items()
        },
        "config": {k: cfg.get(k) for k in ("study_area", "dates", "imagery", "grid") if k in cfg},
    }


def _git_commit(root: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def snapshot_paths(cfg: Mapping[str, Any], root: str | Path, tag: str) -> tuple[Path, Path]:
    out_dir = Path(root) / cfg["paths"]["snapshot_dir"]
    return out_dir / f"snapshot_{tag}.parquet", out_dir / f"snapshot_{tag}.json"


# --------------------------------------------------------------------------- #
# Raster I/O (rasterio)
# --------------------------------------------------------------------------- #
def read_raster(path: str | Path, band_names: Sequence[str] | None = None):
    """Read every band as float64 with nodata as NaN.

    Bands are named from the GeoTIFF band descriptions; pass ``band_names`` when a
    file has none. Returns ``(bands: dict[name, array], meta: dict)``.
    """
    import rasterio

    with rasterio.open(path) as src:
        names = list(src.descriptions)
        if not all(names):
            if band_names is None:
                raise ValueError(f"{path} has unnamed bands; pass band_names=(...).")
            names = list(band_names)
        if len(names) != src.count:
            raise ValueError(f"{path}: {src.count} bands but {len(names)} names given.")
        data = src.read(masked=True).astype("float64").filled(np.nan)
        meta = {"crs": src.crs.to_string(), "transform": tuple(src.transform)[:6],
                "shape": (src.height, src.width)}
    return {n: data[i] for i, n in enumerate(names)}, meta


def study_mask_from_gdf(study_area, meta: Mapping[str, Any]) -> np.ndarray:
    """True where a cell centre falls inside the study-area polygon(s)."""
    from affine import Affine
    from rasterio.features import geometry_mask

    gdf = study_area.to_crs(meta["crs"])
    return geometry_mask(
        gdf.geometry, out_shape=meta["shape"], transform=Affine(*meta["transform"]),
        all_touched=False, invert=True,
    )


def build_table(
    template: str | Path,
    layers: Mapping[str, Any],
    cfg: Mapping[str, Any],
    study_area=None,
    root: str | Path | None = None,
) -> pd.DataFrame:
    """Build the snapshot table from the template (LST) and the feature layers.

    ``layers`` maps a label to one of:
      * a GeoTIFF path whose band descriptions are feature names
        (e.g. Senay's ``senay_features_30m.tif``);
      * ``(path, band_names)`` for a GeoTIFF without band descriptions
        (e.g. ``(s2_path, ("ndvi", "ndbi"))``);
      * a 2-D array on the template grid, where the label is the feature name.

    ``study_area`` is the buffered study-area GeoDataFrame (``aoi_gdf``); when
    omitted it is rebuilt with ``ml1.aoi.study_area(cfg, root=root)``.
    """
    lst_bands, ref = read_raster(template, band_names=("lst_c",))
    if len(lst_bands) != 1:
        raise ValueError(f"Template should have 1 band (LST), found {len(lst_bands)}.")
    lst = next(iter(lst_bands.values()))

    features: dict[str, np.ndarray] = {}
    for label, spec in layers.items():
        if isinstance(spec, np.ndarray):
            bands = {label: spec}
            if spec.shape != ref["shape"]:
                raise ValueError(f"{label}: shape {spec.shape} != template {ref['shape']}")
        else:
            path, names = (spec if isinstance(spec, tuple) else (spec, None))
            bands, meta = read_raster(path, band_names=names)
            check_aligned(meta, ref, f"{label} ({Path(path).name})")
        clash = set(bands) & set(features)
        if clash:
            raise ValueError(f"{label}: feature(s) {sorted(clash)} supplied twice.")
        features.update({k: v for k, v in bands.items() if k in FEATURES})

    if study_area is None:
        from ml1.aoi import study_area as make_study_area
        study_area = make_study_area(cfg, root=root)
    mask = study_mask_from_gdf(study_area, ref)

    return stack_arrays(lst, features, ref["transform"], mask)


# --------------------------------------------------------------------------- #
# Freeze and load
# --------------------------------------------------------------------------- #
def freeze_snapshot(
    df: pd.DataFrame,
    cfg: Mapping[str, Any],
    tag: str,
    inputs: Mapping[str, str | Path],
    root: str | Path,
    omitted: Sequence[str] = (),
    overwrite: bool = False,
) -> dict[str, Path]:
    """Write ``snapshot_<tag>.parquet`` plus a JSON manifest with input hashes.

    Refuses to replace an existing snapshot unless ``overwrite=True``: a frozen tag
    must always mean the same data.
    """
    check_tag(tag)
    root = Path(root)
    parquet_path, manifest_path = snapshot_paths(cfg, root, tag)
    if parquet_path.exists() and not overwrite:
        raise FileExistsError(f"{parquet_path} already exists; choose a new tag.")
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_parquet(parquet_path, index=False)
    manifest = build_manifest(df, cfg, tag, inputs, parquet_path, omitted, _git_commit(root))
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return {"snapshot": parquet_path, "manifest": manifest_path}


def load_snapshot(
    cfg: Mapping[str, Any],
    root: str | Path,
    tag: str | None = None,
    verify: bool = True,
) -> pd.DataFrame:
    """Read a frozen snapshot; with ``verify`` the file must match its manifest hash."""
    tag = check_tag(tag or cfg["snapshot"]["tag"])
    parquet_path, manifest_path = snapshot_paths(cfg, root, tag)
    if verify:
        if not manifest_path.exists():
            raise FileNotFoundError(f"Manifest missing: {manifest_path}")
        expected = json.loads(manifest_path.read_text())["snapshot"]["sha256"]
        actual = sha256_file(parquet_path)
        if actual != expected:
            raise ValueError(
                f"{parquet_path.name} does not match its manifest (sha256 {actual[:12]}… "
                f"vs {expected[:12]}…). Re-download it from the shared drive."
            )
    return pd.read_parquet(parquet_path)
