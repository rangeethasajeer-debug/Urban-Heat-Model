
import matplotlib.pyplot as plt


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
