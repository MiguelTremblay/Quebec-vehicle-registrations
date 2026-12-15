#!/usr/bin/env python
"""Step 3: draw the video, centred on the island of Montreal.

  python render.py                     the whole video, in output/
  python render.py --clip 1971 1981    a short extract, to judge a change without rendering everything
  python render.py 1930 2025           still images
Add --feed for the 4:5 version (1080 x 1350), made for the Facebook feed.

The map, the counters and the curves run continuously: values are interpolated linearly between year ends. While the
year Y is written, they go from the end of Y-1 to the end of Y, where they equal the published ones.
"""
import hashlib
import pickle
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from PIL import Image, ImageDraw, ImageFont
from scipy import sparse

import colour as scale
from model import hex_id

HERE = Path(__file__).resolve().parent
CACHE, OUT = HERE / "cache", HERE / "output"
SRC = HERE.parent / "video-cars-in-greater-montreal-1899-2025"
FONTS = "/usr/share/fonts/liberation-sans/LiberationSans-{}.ttf"

CENTRE = (287086.0, 5045900.0)  # middle of the island's bounding box, EPSG:32188
SS = 2  # samples per pixel, in each direction
FPS, PER_YEAR = 30, 24
YEARS = np.arange(1899, 2026)
NBSP = "\N{NO-BREAK SPACE}"

VEHICLES, PEOPLE = "#c92a23", "#257de0"
INK, INK2, RULE, GRID = "#191919", "#5c5c5c", "#c2c2c2", "#e7e7e7"
WATER, PAPER = "#cfdde6", "#ffffff"


class Wide:
    """1920 x 1080: figures on the left, map on the right."""
    name, size, map_box, mpp = "wide", (1920, 1080), (620, 0, 1920, 1080), 34.5  # mpp: metres per pixel
    charts = ((50, 566, 560, 676), (50, 714, 560, 790))
    legend, legend_width = (50, 846), 510
    tick_size, chart_size = 20, 22
    dot = 10, 7  # radius of the white ring, then of the point

    @staticmethod
    def fixed(d):
        d.text((50, 44), "Les véhicules sur l'île", font=font(44, True), fill=INK)
        d.text((50, 94), "de Montréal, 1899-2025", font=font(44, True), fill=INK)
        for k, line in enumerate(("Carte : répartition estimée d'après l'année de construction",
                                  "des logements, pas une position observée. Population :",
                                  "recensements, puis ISQ. Données : OpenMobilityData MTL",
                                  "(SAAQ), rôle foncier MAMH, © OpenStreetMap.")):
            d.text((50, 976 + 25 * k), line, font=font(20), fill=INK2)

    @staticmethod
    def figures(d, year, vehicles, people, rate, status):
        d.text((46, 160), year, font=font(150, True), fill=INK)
        counter(d, 50, 334, 50, 330, VEHICLES, *vehicles)
        if people:
            counter(d, 50, 392, 50, 330, PEOPLE, *people)
            d.rounded_rectangle((50, 461, 60, 484), 3, fill=INK)
            bold_then_plain(d, 76, 456, 28, *rate)
        for k, line in enumerate(status):
            d.text((50, 494 + 25 * k), line, font=font(20), fill=INK2)


class Feed:
    """1080 x 1350 (4:5), for the Facebook feed on a phone: figures above the map, curves and legend below."""
    name, size, map_box, mpp = "feed", (1080, 1350), (0, 266, 1080, 1050), 42.8
    charts = ((580, 1082, 1040, 1158), (580, 1198, 1040, 1268))
    legend, legend_width = (40, 1072), 490
    tick_size, chart_size = 19, 22
    dot = 8, 5.5  # smaller than in 16:9: the charts are low, and the points of 1901 would hide each other
    preview = 2  # seconds of the last image shown first: the map of 1899 is empty, and a feed is scrolled fast

    @staticmethod
    def fixed(d):
        d.text((40, 24), "Les véhicules sur l'île de Montréal", font=font(54, True), fill=INK)
        d.text((40, 1312), "Répartition estimée selon les logements. OpenMobilityData MTL (SAAQ), MAMH, recensements, ISQ, "
               "© OpenStreetMap", font=font(19), fill=INK2)

    @staticmethod
    def figures(d, year, vehicles, people, rate, status):
        d.text((34, 82), year, font=font(164, True), fill=INK)
        counter(d, 450, 92, 60, 800, VEHICLES, *vehicles)
        if people:
            counter(d, 450, 154, 60, 800, PEOPLE, *people)
            d.rounded_rectangle((450, 227, 460, 251), 3, fill=INK)
            bold_then_plain(d, 476, 222, 30, *rate)
        for k, line in enumerate(status):
            d.text((40, 1218 + 24 * k), line, font=font(20), fill=INK2)


def font(size, bold=False):
    return ImageFont.truetype(FONTS.format("Bold" if bold else "Regular"), size)


def nb(n):
    return f"{int(n):,}".replace(",", NBSP)


def counter(d, x, y, size, unit_x, colour, number, unit):
    d.rounded_rectangle((x, y + size * .16, x + 10, y + size * .92), 3, fill=colour)
    d.text((x + 26, y + size * .9), number, font=font(size, True), fill=INK, anchor="ls")
    d.text((unit_x, y + size * .9), unit, font=font(round(size * .58)), fill=INK, anchor="ls")


def bold_then_plain(d, x, y, size, bold, plain):
    d.text((x, y + size), bold, font=font(size, True), fill=INK, anchor="ls")
    d.text((x + font(size, True).getlength(bold), y + size), plain, font=font(size), fill=INK, anchor="ls")


def polygons(shapes):
    for g in shapes:
        for p in getattr(g, "geoms", [g]):
            if p.geom_type == "Polygon" and not p.is_empty:
                yield p


class Scene:
    def __init__(self, layout):
        self.layout = layout
        x0, y0, x1, y1 = layout.map_box
        self.w, self.h = x1 - x0, y1 - y0
        self.reg = pd.read_csv(SRC / "region_values_by_year_1899-2025.csv").set_index("year")
        # censuses to 1981, yearly estimates from 1986, linear in between; nothing before the census of 1901
        self.pop = pd.read_csv(HERE / "population_island.csv").set_index("year").population
        self.prepare_map()
        self.background = self.draw_background()

    # --- map --------------------------------------------------------------------------------------------------------
    def pixel(self, x, y):
        m = self.layout.mpp
        return ((x - CENTRE[0]) / m + self.w / 2) * SS, ((CENTRE[1] - y) / m + self.h / 2) * SS

    def mask(self, shapes):
        im = Image.new("L", (self.w * SS, self.h * SS), 0)
        d = ImageDraw.Draw(im)
        for p in polygons(shapes):
            for ring, v in [(p.exterior, 255)] + [(i, 0) for i in p.interiors]:
                c = np.array(ring.coords)
                d.polygon(list(zip(*self.pixel(c[:, 0], c[:, 1]))), fill=v)
        return np.array(im) > 127

    def prepare_map(self):
        w, h, m = self.w, self.h, self.layout.mpp
        dx, dy = w * m / 2 + 1500, h * m / 2 + 1500
        frame = shapely.box(CENTRE[0] - dx, CENTRE[1] - dy, CENTRE[0] + dx, CENTRE[1] + dy)
        water = shapely.union_all(gpd.read_parquet(CACHE / "water.parquet").geometry.values)
        land = np.array(list(polygons([frame.difference(water)])))
        # the island = the pieces of land that hold at least 20 units of its 16 municipalities (codes 66...)
        u = pd.read_parquet(CACHE / "dwellings.parquet")
        u = u[u.code_mun.str.startswith("66")]
        hit = shapely.STRtree(land).query(shapely.points(u.x, u.y), predicate="within")[1]
        island = land[np.bincount(hit, minlength=len(land)) >= 20]

        on_land = self.mask(land)
        base = np.empty((h * SS, w * SS, 3), np.float32)
        base[:] = scale.rgb(WATER)
        base[on_land], base[self.mask(island)] = scale.rgb(scale.LAND), scale.rgb(scale.ISLAND)

        hexes, density = scale.density()
        self.total = density.cumsum(axis=1)
        px, py = np.meshgrid((np.arange(w * SS) + .5) / SS, (np.arange(h * SS) + .5) / SS)
        q, r = hex_id((px - w / 2) * m + CENTRE[0], CENTRE[1] - (py - h / 2) * m)
        row = pd.Series(np.arange(len(hexes)), index=pd.MultiIndex.from_frame(hexes))
        uniq, inverse = np.unique(np.stack([q.ravel(), r.ravel()]), axis=1, return_inverse=True)
        idx = row.reindex(pd.MultiIndex.from_arrays(uniq)).fillna(-1).to_numpy().astype(int)[inverse].reshape(q.shape)
        on = (idx >= 0) & on_land
        # Each pixel averages SS x SS samples. Written as sparse products, so that a frame costs milliseconds:
        # pixel = mean(base) + sum over hexagons of share x opacity x (colour - base)
        pix = np.arange(h * SS)[:, None] // SS * w + np.arange(w * SS)[None, :] // SS
        shape, part = (h * w, len(hexes)), np.full(on.sum(), 1 / SS ** 2, np.float32)
        self.share = sparse.csr_matrix((part, (pix[on], idx[on])), shape=shape)
        self.under = [sparse.csr_matrix((part * base[..., c][on], (pix[on], idx[on])), shape=shape) for c in range(3)]
        self.base = base.reshape(h, SS, w, SS, 3).mean(axis=(1, 3)).reshape(-1, 3)

        outline = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(outline)
        # the narrow Lachine canal is closed first, or it would be drawn as a thick black line
        for p in polygons([shapely.union_all(shapely.buffer(island, 120)).buffer(-120)]):
            c = np.array(p.exterior.coords)
            d.line(list(zip(*self.pixel(c[:, 0], c[:, 1]))), fill=(50, 50, 50, 235), width=3, joint="curve")
        self.outline = outline.resize((w, h), Image.LANCZOS)

    def draw_map(self, t):
        i = min(int(t), len(YEARS) - 1)
        j = min(i + 1, len(YEARS) - 1)
        v = self.total[:, i] + (self.total[:, j] - self.total[:, i]) * (t - i)
        col, a = scale.colour(v).astype(np.float32), scale.opacity(v).astype(np.float32)
        im = np.stack([self.base[:, c] + self.share @ (col[:, c] * a) - self.under[c] @ a for c in range(3)], axis=1)
        out = Image.fromarray(np.uint8(np.clip(im, 0, 255) + .5).reshape(self.h, self.w, 3)).convert("RGBA")
        out.alpha_composite(self.outline)
        return out.convert("RGB")

    # --- figures ----------------------------------------------------------------------------------------------------
    def vehicles(self, t):
        return float(np.interp(t + YEARS[0], self.reg.index, self.reg.island))

    def people(self, t):
        return float(np.interp(t + YEARS[0], self.pop.index, self.pop))

    def rate(self, t):
        return 1000 * self.vehicles(t) / self.people(t)

    # Vehicles and residents are counts and share one axis; the rate, of another unit, gets its own chart (no second
    # axis). Each chart: (axis top, grid lines and their labels, curves).
    def charts(self):
        return ((2.2e6, ((1e6, f"1{NBSP}million"), (2e6, f"2{NBSP}millions")), ((self.vehicles, VEHICLES), (self.people, PEOPLE))),
                (600, ((250, "250"), (500, f"500 véhicules par 1{NBSP}000 habitants")), ((self.rate, INK),)))

    def chart_xy(self, t, series, box, top_value):
        x0, top, x1, bottom = box
        return x0 + (x1 - x0) * t / (len(YEARS) - 1), bottom - (bottom - top) * series(t) / top_value

    def draw_background(self):
        im = Image.new("RGB", self.layout.size, PAPER)
        d = ImageDraw.Draw(im)
        self.layout.fixed(d)
        small = font(self.layout.chart_size)
        for box, (top_value, grid, _) in zip(self.layout.charts, self.charts()):
            x0, top, x1, bottom = box
            for v, label in grid:
                y = bottom - (bottom - top) * v / top_value
                d.line((x0, y, x1, y), fill=GRID, width=2)
                d.text((x0, y - 5), label, font=small, fill=INK2, anchor="ls")
            d.line((x0, bottom, x1, bottom), fill=RULE, width=2)
        for y in (1900, 1950, 2000):  # one time axis, under the last chart
            d.text((self.chart_xy(y - YEARS[0], lambda t: 0, box, 1)[0], bottom + 8), str(y), font=small, fill=INK2,
                   anchor="la" if y == 1900 else "ma")
        x, y = self.layout.legend
        n = self.layout.legend_width
        d.text((x, y), "Véhicules au km², additionnés depuis 1899", font=font(24, True), fill=INK)
        d.text((x, y + 32), "Un véhicule gardé 10 ans compte 10 fois", font=font(22), fill=INK2)
        for k in range(n):
            d.line((x + k, y + 64, x + k, y + 88), fill=tuple(int(c) for c in scale.RAMP[k * (len(scale.RAMP) - 1) // (n - 1)]))
        for v in scale.TICKS:
            last = v == scale.TICKS[-1]
            d.text((x + (n - 1) * float(scale.position(v)), y + 94), nb(v) + ("+" if last else ""),
                   font=font(self.layout.tick_size), fill=INK2, anchor="la" if v == 0 else "ra" if last else "ma")
        return im

    def draw_curves(self, im, t):
        # drawn four times larger, then reduced, so that the tips glide instead of stepping by whole pixels
        k = 4
        born = self.pop.index[0] - YEARS[0]  # no population before the census of 1901
        for box, (top_value, _, curves) in zip(self.layout.charts, self.charts()):
            x0, y0, x1, y1 = (a + b for a, b in zip(box, (-12, -12, 12, 12)))
            ink = Image.new("RGBA", ((x1 - x0) * k, (y1 - y0) * k), (255, 255, 255, 0))
            d = ImageDraw.Draw(ink)
            for series, colour in curves:
                start = 0 if series == self.vehicles else born
                if t < start:
                    continue
                pts = [self.chart_xy(j, series, box, top_value) for j in [*range(start, int(t) + 1), t]]
                pts = [((x - x0) * k, (y - y0) * k) for x, y in pts]
                d.line(pts, fill=colour, width=4 * k, joint="curve")
                x, y = pts[-1]
                for radius, fill in zip((r * k for r in self.layout.dot), (PAPER, colour)):
                    d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)
            ink = ink.resize((x1 - x0, y1 - y0), Image.LANCZOS)
            im.paste(ink, (x0, y0), ink)

    def status(self, i):
        """What the two figures rest on. The status of the source table holds for the year END only."""
        year = YEARS[i]
        model = "model" in self.reg.island_status.iloc[i]
        lines = [f"Véhicules, fin {year} : " + ("estimation, interpolée avant" if model else "compte publié, interpolé avant")]
        if year > self.pop.index[0]:
            lines.append("Population : " + ("interpolée entre les recensements" if year <= 1981 else
                                            "interpolée, recensement 1981 à ISQ 1986" if year <= 1986 else
                                            "estimations annuelles de l'ISQ"))
        return lines

    def frame(self, t):
        """The image at the position t in time, in years after the end of 1899."""
        im = self.background.copy()
        i = int(np.ceil(t - 1e-9))
        v, n = self.vehicles(t), self.people(t)
        people = rate = None
        if t + YEARS[0] >= self.pop.index[0]:
            people = (nb(round(n)), "habitants")
            x = 1000 * v / n
            rate = (nb(round(x)) if x >= 10 else f"{x:.1f}".replace(".", ","),
                    f" véhicule{'s' if x >= 2 else ''} par 1{NBSP}000 habitants")
        self.layout.figures(ImageDraw.Draw(im), str(YEARS[i]), (nb(round(v)), "véhicules" if v >= 1.5 else "véhicule"),
                            people, rate, self.status(i))
        self.draw_curves(im, t)
        im.paste(self.draw_map(t), self.layout.map_box[:2])
        return im


def scene(layout):
    """Preparing the map takes over a minute: keep it as long as neither the programs nor the data change."""
    parts = [HERE / "render.py", HERE / "colour.py", HERE / "model.py", HERE / "population_island.csv",
             SRC / "region_values_by_year_1899-2025.csv", CACHE / "hex_vehicles.parquet", CACHE / "water.parquet",
             CACHE / "dwellings.parquet"]
    key = hashlib.sha256(b"".join(p.read_bytes() for p in parts)).hexdigest()[:16]
    saved = CACHE / f"scene_{layout.name}_{key}.pickle"
    if saved.exists():
        return pickle.loads(saved.read_bytes())
    s = Scene(layout)
    for old in CACHE.glob(f"scene_{layout.name}_*.pickle"):
        old.unlink()
    saved.write_bytes(pickle.dumps(s))
    return s


def encode(frames, size, path):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-threads", "3", "-movflags", "+faststart", str(path)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = 0
    for data, times in frames:
        for _ in range(times):
            ff.stdin.write(data)
        n += times
    ff.stdin.close()
    assert ff.wait() == 0
    print(path.name, n, "frames,", round(n / FPS, 1), "s")


def main():
    args = sys.argv[1:]
    layout = Wide
    if "--feed" in args:
        args.remove("--feed")
        layout = Feed
    s = scene(layout)
    OUT.mkdir(exist_ok=True)
    first, last, name = 0, len(YEARS) - 1, f"island_1899-2025_{layout.name}.mp4"
    if args and args[0] == "--clip":
        first, last = (int(y) - YEARS[0] for y in args[1:3])
        name = f"extract_{args[1]}-{args[2]}_{layout.name}.mp4"
    elif args:
        for y in args:
            s.frame(int(y) - YEARS[0]).save(OUT / f"{y}_{layout.name}.png")
        return

    def frames():
        steps = (last - first) * PER_YEAR
        if hasattr(layout, "preview"):
            yield s.frame(last).tobytes(), layout.preview * FPS
        for k in range(steps + 1):
            yield s.frame(first + k / PER_YEAR).tobytes(), 1 if k < steps else 5 * FPS
    encode(frames(), layout.size, OUT / name)


if __name__ == "__main__":
    main()
