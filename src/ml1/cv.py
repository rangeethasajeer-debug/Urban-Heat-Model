"""Spatial cross-validation folds (Member 4).

Contract:  assign_folds(df, block_m, n_folds, seed) -> df with a `fold` column (0 .. n_folds-1).

Cells are grouped into square spatial blocks of `block_m` metres (default 1 km, EPSG:26917 metres, columns x and y).
Whole blocks are assigned to folds, so neighbouring cells never sit in both the training and the test part of a
split. That is what keeps the validation honest for spatially autocorrelated land-surface temperature.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

DEFAULTS = {"block_m": 1000, "n_folds": 5, "seed": 42}


def settings(cfg: dict | None = None) -> dict:
    """Read block size, fold count and seed from the loaded config dict (key names tolerated), else defaults."""
    cfg = cfg or {}
    pick = lambda names, default: next((cfg[n] for n in names if n in cfg), default)
    return {"block_m": pick(["block_size_m", "block_m", "block_size"], DEFAULTS["block_m"]),
            "n_folds": pick(["folds", "n_folds"], DEFAULTS["n_folds"]),
            "seed": pick(["seed"], DEFAULTS["seed"])}


def block_ids(df: pd.DataFrame, block_m: float) -> pd.Series:
    """Block label per cell, e.g. '541_4812' (x block index _ y block index)."""
    bx = np.floor(df["x"] / block_m).astype(int)
    by = np.floor(df["y"] / block_m).astype(int)
    return bx.astype(str) + "_" + by.astype(str)


def assign_folds(df: pd.DataFrame, block_m: float = DEFAULTS["block_m"], n_folds: int = DEFAULTS["n_folds"],
                 seed: int = DEFAULTS["seed"]) -> pd.DataFrame:
    """Return a copy of df with `block_id` and `fold`. Blocks are shuffled (fixed seed) and dealt to folds in turn,
    so folds hold a near-equal number of blocks and the result is identical on every run."""
    if not {"x", "y"} <= set(df.columns):
        raise ValueError("df needs x and y columns (cell centres in metres)")
    out = df.copy()
    out["block_id"] = block_ids(out, block_m)
    blocks = np.array(sorted(out["block_id"].unique()))
    if len(blocks) < n_folds:
        raise ValueError(f"only {len(blocks)} blocks of {block_m} m for {n_folds} folds: use a smaller block size or fewer folds")
    rng = np.random.default_rng(seed)
    rng.shuffle(blocks)
    fold_of_block = {b: i % n_folds for i, b in enumerate(blocks)}
    out["fold"] = out["block_id"].map(fold_of_block).astype(int)
    return out


def fold_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Blocks and cells per fold, for a quick balance check in the notebook."""
    return (df.groupby("fold").agg(blocks=("block_id", "nunique"), cells=("fold", "size"))
              .assign(share_of_cells=lambda t: (t["cells"] / t["cells"].sum()).round(3)))
