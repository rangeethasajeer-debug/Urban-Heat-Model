"""The shared ML-1 raster grid and GeoTIFF handoff."""
from dataclasses import dataclass

import numpy as np
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.transform import array_bounds


@dataclass(frozen=True)
class Grid:
    shape: tuple[int, int]
    transform: Affine
    crs: CRS

    @classmethod
    def from_template(cls, template):
        with rasterio.open(template) as src:
            grid = cls(src.shape, src.transform, src.crs)
        if grid.crs != CRS.from_epsg(26917):
            raise ValueError("Expected the ML-1 grid in EPSG:26917.")
        if not np.allclose(
            (grid.transform.a, grid.transform.b, grid.transform.d, grid.transform.e),
            (30, 0, 0, -30),
            rtol=0,
            atol=1e-8,
        ):
            raise ValueError("Expected a north-up, 30 m template.")
        return grid

    @property
    def bounds(self):
        return array_bounds(*self.shape, self.transform)

    def verify(self, raster):
        if (
            raster.shape != self.shape
            or raster.crs != self.crs
            or not raster.transform.almost_equals(self.transform, precision=1e-8)
        ):
            raise ValueError(f"{raster.name} does not match the shared template grid.")


def write_feature_layers(path, template, layers):
    """Write a named multiband GeoTIFF. Missing cells are stored as NaN."""
    grid = Grid.from_template(template)
    if not layers or any(np.shape(values) != grid.shape for values in layers.values()):
        raise ValueError("Provide at least one layer, each matching the template shape.")
    with rasterio.open(
        path, "w", driver="GTiff", height=grid.shape[0], width=grid.shape[1],
        count=len(layers), dtype="float32", crs=grid.crs, transform=grid.transform,
        nodata=np.nan, compress="deflate",
    ) as dst:
        for band, (name, values) in enumerate(layers.items(), start=1):
            dst.write(np.asarray(values, dtype="float32"), band)
            dst.set_band_description(band, name)
