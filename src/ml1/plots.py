
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

from .evaluate import LABELS
from .schema import WORLDCOVER_CLASSES

# ESA WorldCover legend colours
WORLDCOVER_COLOURS = {
    10: "#006400", 20: "#ffbb22", 30: "#ffff4c", 40: "#f096ff", 50: "#fa0000", 60: "#b4b4b4",
    70: "#f0f0f0", 80: "#0064c8", 90: "#0096a0", 95: "#00cf75", 100: "#fae6a0",
}


def raster_map(df, col, title):
    """
    Create a spatial map of a selected variable.

    Parameters:
        df: DataFrame containing x and y coordinates.
        col: Column to visualize.
        title: Title of the map.

    Returns:
        Matplotlib figure.
    """

    # Remove rows with missing values
    data = df.dropna(subset=["x", "y", col])

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 8))

    # Choose colour scheme
    if col == "residual_c":
        cmap = "coolwarm"
        limit = 0 if data.empty else data[col].abs().max()

        if limit == 0:
            limit = 1

        limits = {"vmin": -limit, "vmax": limit}
    else:
        cmap = "inferno"
        limits = {}

    # Create spatial map
    scatter = ax.scatter(
        data["x"],
        data["y"],
        c=data[col],
        cmap=cmap,
        marker="s",
        s=8,
        **limits
    )

    # Add colour bar
    fig.colorbar(scatter, ax=ax, label="Temperature (°C)")

    # Add labels
    ax.set_title(title)
    ax.set_xlabel("Easting (m)")
    ax.set_ylabel("Northing (m)")
    ax.set_aspect("equal")

    fig.tight_layout()

    return fig


def _as_image(df, col):
    """Put a column back on the cell grid; return (array, imshow extent)."""
    x, y = df["x"].to_numpy(float), df["y"].to_numpy(float)
    steps = np.diff(np.unique(x))
    cell = steps.min() if steps.size else 30.0
    cols = np.rint((x - x.min()) / cell).astype(int)
    rows = np.rint((y.max() - y) / cell).astype(int)
    image = np.full((rows.max() + 1, cols.max() + 1), np.nan)
    image[rows, cols] = df[col].to_numpy(dtype="float64", na_value=np.nan)
    half = cell / 2
    return image, (x.min() - half, x.max() + half, y.min() - half, y.max() + half)


def feature_maps(df, columns, ncols=2):
    """
    Small map of each feature, one panel per column.

    Parameters:
        df: DataFrame containing x and y cell centres and the columns.
        columns: Columns to map. Land cover is drawn as classes with a legend.
        ncols: Panels per row.

    Returns:
        Matplotlib figure. Cells with no value are left white.
    """
    nrows = max(1, -(-len(columns) // ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(6 * ncols, 4.5 * nrows), squeeze=False)

    for ax, col in zip(axes.flat, columns):
        image, extent = _as_image(df, col)
        label, unit = LABELS.get(col, (col, ""))
        ax.set_title(label)
        ax.set_axis_off()

        if col == "landcover":
            codes = list(WORLDCOVER_COLOURS)
            cmap = ListedColormap([WORLDCOVER_COLOURS[c] for c in codes])
            norm = BoundaryNorm([*(c - 0.5 for c in codes), codes[-1] + 0.5], cmap.N)
            ax.imshow(image, cmap=cmap, norm=norm, extent=extent, interpolation="nearest")
            present = [c for c in codes if (image == c).any()]
            ax.legend(
                handles=[Patch(color=WORLDCOVER_COLOURS[c], label=WORLDCOVER_CLASSES[c]) for c in present],
                loc="center left", bbox_to_anchor=(1, 0.5), fontsize=8, frameon=False,
            )
        else:
            shown = ax.imshow(image, cmap="viridis", extent=extent, interpolation="nearest")
            fig.colorbar(shown, ax=ax, shrink=0.8, label=unit.strip() or "index")

    for ax in axes.flat[len(columns):]:
        ax.remove()

    fig.tight_layout()

    return fig


def importance_chart(table):
    """
    Horizontal bar chart of permutation importance, largest at the top.

    Parameters:
        table: DataFrame with feature, importance_mean and importance_std.

    Returns:
        Matplotlib figure.
    """
    data = table.sort_values("importance_mean")
    labels = [LABELS.get(f, (f, ""))[0] for f in data["feature"]]

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(labels, data["importance_mean"], xerr=data["importance_std"])
    ax.set_title("Feature importance on a held-out fold")
    ax.set_xlabel("Rise in RMSE when the feature is shuffled (°C)")

    fig.tight_layout()

    return fig
