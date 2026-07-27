import numpy as np
import pandas as pd
from pyproj import Transformer


def generate_prediction_grid(bbox: tuple[float, float, float, float],
                             resolution_m: float,
                             utm_crs: str = "EPSG:32617") -> pd.DataFrame:
    """
    Generate a regular grid of points within a bounding box, spaced evenly
    in UTM meters, then reprojected back to WGS84 lat/lon.

    Parameters
    ----------
        bbox: Bounding box defined as (xmin, ymin, xmax, ymax) in WGS84.
        resolution_m: Grid spacing in meters.
        utm_crs: UTM CRS to use for even spacing (default UTM Zone 17N, GTA).

    Returns
    -------
        DataFrame with 'sensor_id' (grid cell id), 
        'x' (lon), 'y' (lat) columns matching the schema 
        get_distance_to_highways / get_distance_to_water expect.
    """

    to_utm = Transformer.from_crs("EPSG:4326", utm_crs, always_xy=True)
    to_wgs84 = Transformer.from_crs(utm_crs, "EPSG:4326", always_xy=True)

    xmin, ymin, xmax, ymax = bbox
    sw_x, sw_y = to_utm.transform(xmin, ymin)
    ne_x, ne_y = to_utm.transform(xmax, ymax)

    x_coords = np.arange(sw_x, ne_x, resolution_m)
    y_coords = np.arange(sw_y, ne_y, resolution_m)

    xx, yy = np.meshgrid(x_coords, y_coords)
    xx, yy = xx.ravel(), yy.ravel()

    lon, lat = to_wgs84.transform(xx, yy)

    return pd.DataFrame({
        "sensor_id": np.arange(1, len(lon) + 1),
        "x": lon,
        "y": lat,
        "source": "grid"
    })