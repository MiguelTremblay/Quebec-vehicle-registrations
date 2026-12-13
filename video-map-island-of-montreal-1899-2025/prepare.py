#!/usr/bin/env python
"""Step 1: extract the water bodies (OpenStreetMap) and the dwellings (Quebec's assessment roll, MAMH, CC BY 4.0).

Reads data/quebec.osm.pbf and data/Role_2026_2.gpkg (see DATA.md). Writes, in cache/ (never committed):
  water.parquet       natural=water polygons of 20,000 m2 or more, EPSG:32188
  dwellings.parquet   one row per assessment unit with a dwelling in the 82 municipalities: position, number of
                      dwellings, year of construction, physical link (detached, row, integrated ...)
Run: python prepare.py   (5 to 10 minutes, under 2 GB of memory)
"""
import sqlite3
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely

HERE = Path(__file__).resolve().parent
PBF = HERE / "data/quebec.osm.pbf"
GPKG = HERE / "data/Role_2026_2.gpkg"
CACHE = HERE / "cache"
SRC = HERE.parent / "video-cars-in-greater-montreal-1899-2025"
BBOX = (-74.35, 45.25, -73.10, 45.90)
CRS = 32188  # NAD83 / MTM zone 8


def base_map():
    water = pyogrio.read_dataframe(PBF, layer="multipolygons", bbox=BBOX, where="\"natural\"='water'",
                                   columns=["natural"]).to_crs(CRS)
    water["geometry"] = shapely.make_valid(water.geometry.values)
    water = water[water.area >= 20_000]
    water[["geometry"]].to_parquet(CACHE / "water.parquet")
    print("water bodies", len(water))


def point_xy(blob):
    """Read the first coordinate of a GeoPackage point or multipoint."""
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(blob[3] >> 1) & 7]
    g = shapely.from_wkb(blob[8 + env:])
    c = shapely.get_coordinates(g)[0]
    return c[0], c[1]


def dwellings():
    fuel = pd.read_csv(SRC / "tables/fuel/fuel_class_by_municipality_2011_2025.csv", dtype={"muni_code": str})
    codes = sorted(fuel.muni_code.unique())
    assert len(codes) == 82
    marks = ",".join("?" * len(codes))
    con = sqlite3.connect(f"file:{GPKG}?mode=ro", uri=True)
    units = pd.read_sql(
        "select id_provinc, code_mun, rl0307a as year_built, rl0309a as link, "
        f"rl0311a as dwellings from b05v_unite_evaln_2026 where rl0311a >= 1 and code_mun in ({marks})",
        con, params=codes).drop_duplicates("id_provinc")
    pts = {}
    for key, blob in con.execute(f"select id_provinc, geom from rol_unite_p_2026 where code_mun in ({marks})", codes):
        if blob is not None and key not in pts:
            pts[key] = point_xy(blob)
    con.close()
    xy = units.id_provinc.map(pts)
    print("units", len(units), "dwellings", int(units.dwellings.sum()),
          "| dwellings without a point", int(units.dwellings[xy.isna()].sum()))
    units, xy = units[xy.notna()], xy[xy.notna()]
    lon, lat = np.array(xy.tolist()).T
    p = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4269).to_crs(CRS)
    units = units.drop(columns="id_provinc").assign(x=p.x.values, y=p.y.values)
    units.to_parquet(CACHE / "dwellings.parquet")
    print(units.groupby("link", dropna=False).dwellings.agg(["size", "sum"]))


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True)
    base_map()
    dwellings()
