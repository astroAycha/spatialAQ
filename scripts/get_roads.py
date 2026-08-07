"""Extract roads data"""

import duckdb
import pandas as pd
from pathlib import Path


def duckdb_connect() -> duckdb.DuckDBPyConnection:
    """
    Create a DuckDB connection.

    Returns
    -------
        DuckDB connection object.
    """

    conn = duckdb.connect()
    conn.execute("LOAD spatial;")
    conn.execute("SET s3_region='us-west-2';")

    return conn


def get_highways(conn: duckdb.DuckDBPyConnection,
                 bbox: tuple[float, float, float, float],
                 cache_path: str | Path) -> pd.DataFrame:
    """
    Get highways data from Overture Maps within a bounding box,
    caching the result to a local GeoParquet file in native WGS84.

    Parameters
    ----------
        conn: DuckDB connection object.
        bbox: Bounding box defined as (xmin, ymin, xmax, ymax).
        cache_path: Path to a local .parquet file to read/write.

    Returns
    -------
        DataFrame containing highways data within the bounding box.
    """

    cache_path = Path(cache_path)

    if cache_path.exists():
        return conn.execute(
            f"SELECT * FROM read_parquet('{cache_path.as_posix()}')"
        ).df()

    cache_path.parent.mkdir(parents=True, exist_ok=True)

    query = """
            COPY (
                SELECT
                    id AS road_id,
                    class,
                    geometry AS geom  -- kept in native EPSG:4326, matches GeoParquet's CRS84 tag
                FROM read_parquet(
                    's3://overturemaps-us-west-2/release/2026-06-17.0/theme=transportation/type=segment/*',
                    hive_partitioning=1)
                WHERE class IN ('motorway', 'trunk')
                AND bbox.xmin < ? + 0.3
                AND bbox.xmax > ? - 0.3
                AND bbox.ymin < ? + 0.3
                AND bbox.ymax > ? - 0.3
            ) TO '{path}' (FORMAT PARQUET);
            """.format(path=cache_path.as_posix())

    conn.execute(query, parameters=(bbox[2], bbox[0], bbox[3], bbox[1]))

    return conn.execute(
        f"SELECT * FROM read_parquet('{cache_path.as_posix()}')"
    ).df()


def get_distance_to_highways(conn: duckdb.DuckDBPyConnection,
                             points: pd.DataFrame,
                             highways_path: str | Path) -> pd.DataFrame:
    """
    Calculate the distance from each point to the nearest highway.

    Parameters
    ----------
        conn: DuckDB connection object.
        points: DataFrame containing points with 'sensor_id', 'x', and 'y' columns.
        highways_path: Path to the cached highways GeoParquet file (native WGS84).

    Returns
    -------
        DataFrame with each point's nearest highway and distance to it.
    """

    points = points.rename(columns={'coordinates.latitude': 'y',
                                    'coordinates.longitude': 'x',
                                    'id': 'sensor_id'})
    points["source"] = "station"

    conn.register("points_view", points)
    conn.execute("CREATE OR REPLACE TABLE points AS SELECT * FROM points_view;")

    # Read the cached WGS84 geometry and transform to UTM here, once, at use-time
    conn.execute(f"""
        CREATE OR REPLACE TABLE highways AS
        SELECT
            road_id,
            class,
            ST_Transform(geom::GEOMETRY, 'EPSG:4326', 'EPSG:32617') AS geom_utm
        FROM read_parquet('{Path(highways_path).as_posix()}');
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS highways_geom_idx
        ON highways USING RTREE (geom_utm);
    """)

    query = """
            WITH points_utm AS (
                SELECT
                    sensor_id,
                    x,
                    y,
                    ST_Transform(ST_Point(x, y), 'EPSG:4326', 'EPSG:32617') AS geom_utm
                FROM points
            )
            SELECT
                p.sensor_id,
                p.x,
                p.y,
                h.road_id AS nearest_road_id,
                h.class AS nearest_road_class,
                ST_Distance(p.geom_utm, h.geom_utm) AS distance_m
            FROM points_utm p
            CROSS JOIN LATERAL (
                SELECT road_id, class, geom_utm
                FROM highways
                ORDER BY ST_Distance(p.geom_utm, geom_utm)
                LIMIT 1
            ) h
            ORDER BY p.sensor_id;
            """

    return conn.execute(query).df()