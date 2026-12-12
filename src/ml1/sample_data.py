"""Fake feature table in the final schema, for coding before real data exists. Owner: Member 1.

The values are synthetic but follow plausible relationships (more pavement and
buildings -> hotter; more vegetation and water -> cooler), so modelling,
evaluation and plotting code produce sensible-looking output. Never use it for
results.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from ml1.schema import COLUMNS, SCHEMA

# Lower-left corner of the fake area, near central Kitchener (EPSG:26917, metres).
# The fake area is about 9 km x 9 km, so 1 km spatial CV blocks give ~80 blocks.
ORIGIN_X = 535_000.0
ORIGIN_Y = 4_805_000.0
GRID_ROWS = 300
GRID_COLS = 300


def make_sample_cells(cfg: dict[str, Any], n_cells: int = 2000, masked_frac: float = 0.05) -> pd.DataFrame:
    """Build a reproducible fake feature table.

    Cells are scattered over a 300 x 300 lattice of ``grid.size_m`` cells
    (about 9 km square at 30 m) so spatial block cross-validation has many
    blocks to split. ``cell_id`` is ``"<row>_<col>"`` like the real template.

    Args:
        cfg: Settings from ``load_config`` (uses grid.size_m and model.random_seed).
        n_cells: Number of rows.
        masked_frac: Share of cells with a missing LST target, as after cloud masking.

    Returns:
        DataFrame with exactly the columns and dtypes in ``ml1.schema.SCHEMA``.
    """
    size = float(cfg["grid"]["size_m"])
    rng = np.random.default_rng(cfg["model"]["random_seed"])

    # Unique cells on the lattice
    flat = rng.choice(GRID_ROWS * GRID_COLS, size=n_cells, replace=False)
    row, col = np.divmod(flat, GRID_COLS)
    x = ORIGIN_X + (col + 0.5) * size
    y = ORIGIN_Y + (GRID_ROWS - row - 0.5) * size  # row 0 at the top, like a raster

    # Smooth "urbanness" surface: highest near the centre, plus noise
    cx, cy = ORIGIN_X + GRID_COLS * size / 2, ORIGIN_Y + GRID_ROWS * size / 2
    dist_km = np.hypot(x - cx, y - cy) / 1000
    urban = np.clip(1.1 - dist_km / 5 + rng.normal(0, 0.2, n_cells), 0, 1)

    impervious = np.clip(urban * 95 + rng.normal(0, 8, n_cells), 0, 100)
    building = np.clip(impervious * rng.uniform(0.2, 0.6, n_cells), 0, 100)
    canopy = np.clip((1 - urban) * 70 + rng.normal(0, 12, n_cells), 0, 100 - building)
    ndvi = np.clip(0.75 - 0.6 * impervious / 100 + 0.15 * canopy / 100 + rng.normal(0, 0.05, n_cells), -0.2, 0.95)
    ndbi = np.clip(-0.35 + 0.5 * impervious / 100 - 0.2 * ndvi + rng.normal(0, 0.04, n_cells), -0.8, 0.6)
    elevation = 310 + 0.004 * (y - ORIGIN_Y) - 0.002 * (x - ORIGIN_X) + rng.normal(0, 4, n_cells)
    surface_height = np.clip(building / 100 * 12 + canopy / 100 * 15 + rng.normal(0, 1.5, n_cells), 0, None)

    water = rng.random(n_cells) < 0.02
    landcover = np.select(
        [water, impervious >= 50, canopy >= 40, urban < 0.2],
        [80, 50, 10, 40],
        default=30,
    )
    ndvi[water] = rng.uniform(-0.15, 0.05, water.sum())
    impervious[water] = 0
    building[water] = 0
    canopy[water] = 0
    surface_height[water] = 0

    lst = (
        33
        + 0.12 * impervious
        + 0.04 * building
        - 9 * ndvi
        - 0.03 * canopy
        - 0.02 * (elevation - 310)
        - 12 * water
        + rng.normal(0, 1.2, n_cells)
    )
    lst[rng.random(n_cells) < masked_frac] = np.nan

    df = pd.DataFrame(
        {
            "cell_id": [f"{r}_{c}" for r, c in zip(row, col)],
            "x": x,
            "y": y,
            "lst_c": lst.round(2),
            "ndvi": ndvi.round(4),
            "ndbi": ndbi.round(4),
            "impervious_pct": impervious.round(1),
            "canopy_pct": canopy.round(1),
            "building_pct": building.round(1),
            "landcover": landcover,
            "elevation_m": elevation.round(1),
            "surface_height_m": surface_height.round(2),
        }
    )
    df = df.sort_values(["y", "x"], ascending=[False, True]).reset_index(drop=True)
    return df.astype({c: SCHEMA[c][0] for c in COLUMNS})[COLUMNS]
