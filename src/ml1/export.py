
from pathlib import Path


def export_blocks(blocks, out_dir):
    """
    Export aggregated temperature blocks as
    GeoParquet and GeoJSON using EPSG:4326.
    """

    # Check the coordinate reference system
    if blocks.crs is None:
        raise ValueError("Block CRS is missing.")

    # Convert to the required coordinate system
    blocks = blocks.to_crs("EPSG:4326")

    # Create the output folder
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Define output file paths
    parquet_path = out_dir / "lst_blocks.parquet"
    geojson_path = out_dir / "lst_blocks.geojson"

    # Export the files
    blocks.to_parquet(parquet_path, index=False)
    blocks.to_file(
        geojson_path,
        driver="GeoJSON",
        index=False
    )

    return {
        "parquet": parquet_path,
        "geojson": geojson_path
    }
