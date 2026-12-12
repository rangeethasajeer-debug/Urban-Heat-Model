"""Load and check the ML-1 settings in config.yaml (T-30, UHM-74). Owner: Member 1."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

REQUIRED_KEYS = {
    "study_area": ["name", "boundary_path", "buffer_m"],
    "dates": ["years", "months"],
    "imagery": ["cloud_cover_max", "landsat_collections", "sentinel2_collection"],
    "grid": ["size_m", "crs", "export_crs", "template_path"],
    "model": ["random_seed", "block_size_m", "n_folds"],
    "paths": ["raw_dir", "snapshot_dir", "sample_table", "outputs_dir", "reports_dir"],
}


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    """Read config.yaml, check required settings and resolve the Earth Engine project.

    Args:
        path: Path to the YAML file.

    Returns:
        Settings as a nested dict. ``cfg["earth_engine"]["project"]`` holds the
        Cloud project ID from the environment variable named in the file
        (``None`` if it is not set).

    Raises:
        FileNotFoundError: The file does not exist.
        ValueError: A required setting is missing or has an invalid value.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open(encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    missing = [
        f"{section}.{key}"
        for section, keys in REQUIRED_KEYS.items()
        for key in keys
        if key not in (cfg.get(section) or {})
    ]
    if missing:
        raise ValueError(f"Missing settings in {path}: {', '.join(missing)}")

    months = cfg["dates"]["months"]
    if not all(1 <= m <= 12 for m in months):
        raise ValueError(f"dates.months must be 1-12, got {months}")
    if not 0 <= cfg["imagery"]["cloud_cover_max"] <= 100:
        raise ValueError("imagery.cloud_cover_max must be between 0 and 100")
    if cfg["model"]["n_folds"] < 2:
        raise ValueError("model.n_folds must be at least 2")
    if cfg["grid"]["size_m"] <= 0 or cfg["model"]["block_size_m"] < cfg["grid"]["size_m"]:
        raise ValueError("grid.size_m must be positive and smaller than model.block_size_m")

    ee_cfg = cfg.setdefault("earth_engine", {})
    env_var = ee_cfg.get("project_env_var", "EE_PROJECT")
    ee_cfg["project"] = os.environ.get(env_var)

    return cfg
