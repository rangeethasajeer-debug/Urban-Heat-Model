"""Fake 2,000-cell feature table in the final schema, for coding modelling before real data exists.

PLACEHOLDER: Member 1 (Rangeetha) publishes the official tests/fixtures/sample_cells.parquet. This generator exists so
Member 4 is never blocked; the relationships are synthetic and must not be reported as results.
Cells are drawn from a 12 km x 12 km area (EPSG:26917) so there are about 144 one-kilometre blocks.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SCHEMA = ["cell_id", "x", "y", "lst_c", "ndvi", "ndbi", "impervious_pct", "canopy_pct", "landcover",
          "elevation_m", "surface_height_m", "building_pct"]
WORLDCOVER = [10, 20, 30, 40, 50, 60, 80]       # tree, shrub, grass, crop, built-up, bare, water


def make_sample_cells(n: int = 2000, seed: int = 42, missing_target: float = 0.05) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x0, y0, size, res, ncol = 540_000.0, 4_800_000.0, 12_000.0, 30.0, 400
    idx = rng.choice(ncol * ncol, size=n, replace=False)
    row, col = idx // ncol, idx % ncol
    x, y = x0 + (col + 0.5) * res, y0 + (row + 0.5) * res
    # smooth spatial field (urban core in the middle) so neighbouring cells resemble each other
    d = np.hypot(x - (x0 + size / 2), y - (y0 + size / 2)) / (size / 2)
    urban = np.clip(1 - d + rng.normal(0, 0.12, n), 0, 1)
    ndvi = np.clip(0.75 - 0.6 * urban + rng.normal(0, 0.08, n), -0.1, 0.95)
    ndbi = np.clip(-0.35 + 0.5 * urban + rng.normal(0, 0.06, n), -1, 1)
    imperv = np.clip(100 * urban + rng.normal(0, 8, n), 0, 100)
    canopy = np.clip(55 * (1 - urban) + rng.normal(0, 8, n), 0, 100)
    building = np.clip(0.5 * imperv + rng.normal(0, 6, n), 0, 100)
    elev = 330 + 20 * np.sin(x / 3000) + 15 * np.cos(y / 2500) + rng.normal(0, 2, n)
    height = np.clip(building / 6 + canopy / 12 + rng.normal(0, 1.5, n), 0, None)
    land = np.where(imperv > 60, 50, np.where(canopy > 35, 10, rng.choice([30, 40, 20, 60, 80], n)))
    lst = (36 - 9 * ndvi + 0.04 * imperv - 0.03 * canopy + 3 * (land == 50) - 2 * (land == 80)
           + 0.5 * np.sin(x / 800) + rng.normal(0, 0.9, n))
    lst[rng.random(n) < missing_target] = np.nan     # Landsat-masked cells
    return pd.DataFrame({"cell_id": [f"{r}_{c}" for r, c in zip(row, col)], "x": x, "y": y, "lst_c": lst,
                         "ndvi": ndvi, "ndbi": ndbi, "impervious_pct": imperv, "canopy_pct": canopy,
                         "landcover": land.astype(int), "elevation_m": elev, "surface_height_m": height,
                         "building_pct": building})[SCHEMA]


if __name__ == "__main__":
    out = "tests/fixtures/sample_cells_member4.parquet"
    make_sample_cells().to_parquet(out, index=False)
    print("wrote", out)
