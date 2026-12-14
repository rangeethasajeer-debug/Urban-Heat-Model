
import geopandas as gpd
import pytest

from shapely.geometry import box
from ml1.export import export_blocks


def test_export_blocks(tmp_path):

    # Create sample geographical data
    blocks = gpd.GeoDataFrame({
        "block_id": ["Block_1"],
        "lst_mean_c": [33.0],
        "lst_max_c": [36.0],
        "lst_p90_c": [35.4],
        "n_cells": [4]
    },
        geometry=[box(500000, 4800000, 500060, 4800060)],
        crs="EPSG:26917"
    )

    # Export the sample data
    paths = export_blocks(blocks, tmp_path)

    # Check that both files exist
    assert paths["parquet"].exists()
    assert paths["geojson"].exists()

    # Read the exported files
    parquet = gpd.read_parquet(paths["parquet"])
    geojson = gpd.read_file(paths["geojson"])

    # Check coordinate systems
    assert parquet.crs.to_epsg() == 4326
    assert geojson.crs.to_epsg() == 4326

    # Check exported values
    for result in [parquet, geojson]:
        assert len(result) == 1
        assert result.iloc[0]["block_id"] == "Block_1"
        assert result.iloc[0]["lst_mean_c"] == pytest.approx(33.0)
        assert result.iloc[0]["lst_max_c"] == pytest.approx(36.0)
        assert result.iloc[0]["lst_p90_c"] == pytest.approx(35.4)
        assert result.iloc[0]["n_cells"] == 4


def test_export_writes_run_tag(tmp_path):
    blocks = gpd.GeoDataFrame(
        {"block_id": ["Block_1"], "n_cells": [1]},
        geometry=[box(500000, 4800000, 500060, 4800060)],
        crs="EPSG:26917"
    )

    paths = export_blocks(blocks, tmp_path, run_tag="t1")

    assert gpd.read_parquet(paths["parquet"])["run_tag"].tolist() == ["t1"]
    assert gpd.read_file(paths["geojson"])["run_tag"].tolist() == ["t1"]
