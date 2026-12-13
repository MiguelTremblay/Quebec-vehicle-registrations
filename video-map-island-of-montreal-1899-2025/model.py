#!/usr/bin/env python
"""Step 2: vehicles per hexagon and per year, 1899-2025.

The totals (island, Laval, ring) are those of region_values_by_year_1899-2025.csv, unchanged. Only their
spread on the map is modelled here:
  - a dwelling counts from its year of construction on;
  - vehicles per dwelling depend on the building type (rates fitted on the 82 municipalities' 2024 counts). The roll
    gives no building type: « single », « plex » and « apartment » are stand-ins, deduced from the number of dwellings
    of the unit (rl0311a) and its physical link (rl0309a; 5 = integrated, read as a condominium);
  - every year, the part's total is shared between its municipalities in proportion to their dwellings standing that
    year x their 2024 ratio. The yearly municipal counts of 2011-2023 are not followed: company fleets registered at
    a head office make them jump (Mont-Royal: 33,991 in 2022, 14,892 in 2023) and the map would flash for no reason.

What this does not know: buildings demolished since (the old centre is therefore too pale in the early years),
conversions (a 1910 factory turned into 80 condos counts as 80 dwellings from 1910), and any difference between two
districts of the municipality of Montreal other than their building types. The position is an illustration, as in the
videos of one dot per vehicle.

Reads cache/dwellings.parquet. Writes cache/hex_vehicles.parquet (hexagon q, r, the share of it that is
land, and one column per year).
Run: python model.py
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.optimize import nnls

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
SRC = HERE.parent / "video-cars-in-greater-montreal-1899-2025"
HEX = 400.0  # flat-to-flat width, metres
YEARS = np.arange(1899, 2026)
TYPES = ["single", "plex", "apartment"]


def hex_id(x, y):
    """Pointy-top axial coordinates of the hexagon holding each point."""
    s = HEX / np.sqrt(3)
    q = (np.sqrt(3) / 3 * x - y / 3) / s
    r = (2 / 3 * y) / s
    cx, cz = q, r
    cy = -cx - cz
    rx, ry, rz = np.round(cx), np.round(cy), np.round(cz)
    dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
    a = (dx > dy) & (dx > dz)
    b = ~a & (dy <= dz)
    rx = np.where(a, -ry - rz, rx)
    rz = np.where(b, -rx - ry, rz)
    return rx.astype(int), rz.astype(int)


def land_share(q, r):
    """Share of each hexagon outside the water bodies, by sampling it every 33 m or so."""
    s = HEX / np.sqrt(3)
    x, y = np.sqrt(3) * s * (q + r / 2), 1.5 * s * r
    step = (np.arange(14) + .5) / 14 * 2 - 1
    gx, gy = (g.ravel() * s for g in np.meshgrid(step, step))
    px, py, owner = (x[:, None] + gx).ravel(), (y[:, None] + gy).ravel(), np.repeat(np.arange(len(q)), len(gx))
    hq, hr = hex_id(px, py)
    inside = (hq == q[owner]) & (hr == r[owner])
    px, py, owner = px[inside], py[inside], owner[inside]
    wet = np.zeros(len(px), bool)
    for p in gpd.read_parquet(CACHE / "water.parquet").geometry.values:
        x0, y0, x1, y1 = p.bounds
        near = np.flatnonzero((px > x0) & (px < x1) & (py > y0) & (py < y1) & ~wet)
        if len(near):
            shapely.prepare(p)
            wet[near] = shapely.contains_xy(p, px[near], py[near])
    return 1 - np.bincount(owner, wet, len(q)) / np.bincount(owner, minlength=len(q))


def main():
    u = pd.read_parquet(CACHE / "dwellings.parquet")
    u["type"] = np.select([u.link.astype(str).str.startswith("5") & (u.dwellings == 1), u.dwellings == 1,
                           u.dwellings <= 5], ["apartment", "single", "plex"], "apartment")
    u["yr"] = pd.to_numeric(u.year_built, errors="coerce")
    u.loc[~u.yr.between(1600, 2026), "yr"] = np.nan
    rng = np.random.default_rng(20261212)
    print(f"dwellings without a year of construction: {u.dwellings[u.yr.isna()].sum() / u.dwellings.sum():.1%}")
    for _, g in u.groupby(["code_mun", "type"]):
        miss = g.index[g.yr.isna()]
        pool = g.yr.dropna().to_numpy()
        if len(miss):
            u.loc[miss, "yr"] = rng.choice(pool, len(miss)) if len(pool) else 1960

    fuel = pd.read_csv(SRC / "tables/fuel/fuel_class_by_municipality_2011_2025.csv", dtype={"muni_code": str})
    part = fuel.drop_duplicates("muni_code").set_index("muni_code").part
    count = fuel.pivot_table(index="muni_code", columns="year", values="vehicles", aggfunc="sum")
    munis = list(count.index)

    # vehicles per dwelling by building type, weighted so that every municipality's relative error counts by its size
    A = u.pivot_table(index="code_mun", columns="type", values="dwellings", aggfunc="sum", fill_value=0)
    A = A.reindex(munis)[TYPES].to_numpy(float)
    b = count[2024].to_numpy()
    w = 1 / np.sqrt(np.maximum(b, 50))
    rate, _ = nnls(A * w[:, None], b * w)
    fit = A @ rate
    print("vehicles per dwelling:", dict(zip(TYPES, rate.round(2))))
    e = fit[b > 0] / b[b > 0] - 1
    print(f"fit before rescaling to each 2024 count: median absolute error {np.median(abs(e)):.1%}, from {e.min():+.1%} to {e.max():+.1%}")
    u["w"] = u.dwellings * u.type.map(dict(zip(TYPES, rate)))

    u["q"], u["r"] = hex_id(u.x.to_numpy(), u.y.to_numpy())
    u["t"] = np.clip(u.yr, YEARS[0], YEARS[-1]).astype(int) - YEARS[0]
    u["m"] = u.code_mun.map({c: i for i, c in enumerate(munis)})
    key = u.groupby(["m", "q", "r"]).ngroup().to_numpy()
    idx = u.assign(k=key).drop_duplicates("k").sort_values("k")[["m", "q", "r"]].reset_index(drop=True)
    add = np.zeros((len(idx), len(YEARS)))
    np.add.at(add, (key, u.t.to_numpy()), u.w.to_numpy())
    stand = add.cumsum(axis=1)
    plain = np.bincount(key, u.dwellings, len(idx))  # for the sensitivity test below

    m = idx.m.to_numpy()
    W = np.zeros((len(munis), len(YEARS)))
    np.add.at(W, m, stand)
    N = W * (b / W[:, 2024 - YEARS[0]])[:, None]
    reg = pd.read_csv(SRC / "region_values_by_year_1899-2025.csv")
    parts = part.reindex(munis).to_numpy()
    for p in ("island", "laval", "ring"):
        s = parts == p
        assert s.any(), (p, set(parts))
        N[s] *= reg[p].to_numpy() / np.maximum(N[s].sum(axis=0), 1e-9)
    veh = stand * (N / np.maximum(W, 1e-9))[m]
    err = abs(veh.sum(axis=0) - reg.total.to_numpy()).max()
    print(f"largest gap with the published yearly totals: {err:.6f} vehicle")
    assert err < 0.01

    # how much depends on the rates: the same totals, if every dwelling of a municipality counted the same
    isl = (parts == "island")[m]
    other = plain / np.bincount(m, plain, len(munis))[m] * N[m, -1]
    gap = pd.Series((other - veh[:, -1])[isl]).groupby([idx.q.to_numpy()[isl], idx.r.to_numpy()[isl]]).sum()
    moved = gap.abs().sum() / 2 / veh[isl, -1].sum()
    print(f"with one rate for every dwelling, {moved:.1%} of the island's vehicles of 2025 would be in another hexagon")

    out = pd.DataFrame(veh.astype(np.float32), columns=[str(y) for y in YEARS])
    out = pd.concat([idx[["q", "r"]], out], axis=1).groupby(["q", "r"]).sum().reset_index()
    out.insert(2, "land", land_share(out.q.to_numpy(), out.r.to_numpy()))
    print(f"hexagons with water: {(out.land < .95).sum()} of {len(out)}; more water than land: {(out.land < .5).sum()}")
    out.to_parquet(CACHE / "hex_vehicles.parquet")
    area = HEX ** 2 * np.sqrt(3) / 2 / 1e6
    for y in ("1926", "1960", "1990", "2025"):
        d = out[y] / area
        print(y, "vehicles/km2, quantiles 10/50/90/99/max:", d[d > 1].quantile([.1, .5, .9, .99, 1]).round().tolist())


if __name__ == "__main__":
    main()
