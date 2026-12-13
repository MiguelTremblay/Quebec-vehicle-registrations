#!/usr/bin/env python
"""The colour of the map: what it measures, its scale and its ramp.

The map must darken all the time. The number of vehicles cannot do that: it stalls in 1930-1945 and 1988-1998, and
drops in 1959. So the colour shows the vehicles ACCUMULATED per km2 since 1899 (vehicle-years): each year adds that
year's vehicles, and one vehicle kept for 10 years counts for 10. A sum of positive numbers can only grow.

It is therefore NOT the number of vehicles present in the year, nor of different vehicles: a dark hexagon has had many
vehicles for a long time, and may have fewer today than a paler one. The legend of the video says so.

Within the year Y, the sum gains Y's year-end value at an even pace, so that it equals the sum of the published years
at each year end. (It is not the integral of the counter shown, which moves between two year ends; the difference is at
most half the change of one year.)

Vehicles are divided by the LAND of the hexagon, not by its whole area. The share of land is taken as at least
MIN_LAND: a few dwellings on a sliver of shore would otherwise give absurd densities.

Run: python colour.py   prints the mean colour change per year and per period, for this scale and for the plain number.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
KM2 = 400.0 ** 2 * np.sqrt(3) / 2 / 1e6  # area of one hexagon

MIN_LAND = 0.25

# The grounds the hexagons appear on. The ramp starts darker than both, so a hexagon never gets lighter, even appearing.
LAND, ISLAND = "#eceae5", "#f8f7f4"
# Light to dark, yellow to near black. The hue moves too: a one-hue ramp hid the growth after 1985.
STOPS = ["#fbe7a6", "#fed976", "#fd9a3c", "#ef4a2b", "#c0134a", "#7a0f74", "#33105c", "#0c0724"]
POWER, UPPER = 1 / 3, 500_000.0  # with a cube root the pace varies 2.3-fold between periods (number of the year: 8-fold)
TICKS = (0, 2_000, 20_000, 100_000, 500_000)
FADE = (10.0, 50.0)  # vehicle-years per km2 between which a hexagon appears


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def oklab(c):
    c = c / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[.4122, .2119, .0883], [.5363, .6807, .2817], [.0515, .1074, .6300]]))
    return lms @ np.array([[.2105, 1.9780, .0259], [.7936, -2.4286, .7828], [-.0041, .4506, -.8087]])


def even_ramp(stops, n=1024):
    """Ramp through the stops whose successive colours are equally far apart to the eye (OKLab)."""
    x = np.linspace(0, 1, 4001)
    fine = np.array([np.interp(x, np.linspace(0, 1, len(stops)), [rgb(s)[c] for s in stops]) for c in range(3)]).T
    way = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(oklab(fine), axis=0), axis=1))])
    at = np.interp(np.linspace(0, way[-1], n), way, x)
    return np.array([np.interp(at, x, fine[:, c]) for c in range(3)]).T


RAMP = even_ramp(STOPS)


def position(v):
    """Place on the ramp, 0 to 1, of v vehicle-years per km2."""
    return np.clip(np.maximum(v, 0) / UPPER, 0, 1) ** POWER


def colour(v):
    return RAMP[(position(v) * (len(RAMP) - 1)).astype(int)]


def opacity(v):
    return np.clip((v - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)


def density():
    """Hexagons (q, r) and their vehicles per km2 of land, one column per year from 1899."""
    h = pd.read_parquet(HERE / "cache/hex_vehicles.parquet")
    return h[["q", "r"]], (h.drop(columns=["q", "r", "land"]).to_numpy(float)
                            / (KM2 * h.land.clip(lower=MIN_LAND).to_numpy()[:, None]))


def check_never_lighter():
    v = np.concatenate([np.linspace(0, 100, 2001), np.geomspace(100, UPPER, 2000)])
    for ground in (LAND, ISLAND):
        a = opacity(v)[:, None]
        light = oklab(rgb(ground) * (1 - a) + colour(v) * a)[:, 0]
        assert (np.diff(light) < 1e-6).all(), ground
    print("a hexagon never gets lighter, on either ground: checked")


def main():
    check_never_lighter()
    _, d = density()
    d = d[d[:, -1] > 200]
    total = d.cumsum(axis=1)
    number = RAMP[(np.clip(d / 7000, 0, 1) ** .75 * (len(RAMP) - 1)).astype(int)]
    print("mean colour change per year (OKLab x 100), hexagons already lived in")
    print("period       accumulated   number of the year")
    for a, b in ((1905, 1920), (1920, 1930), (1930, 1945), (1945, 1960), (1960, 1975), (1975, 1988), (1988, 1998),
                 (1998, 2011), (2011, 2025)):
        i, j = a - 1899, b - 1899
        on = total[:, j] > 1
        step = [100 * np.linalg.norm(oklab(c[on, j]) - oklab(c[on, i]), axis=1).mean() / (b - a)
                for c in (colour(total), number)]
        print(f"{a}-{b}    {step[0]:8.2f}   {step[1]:12.2f}")


if __name__ == "__main__":
    main()
