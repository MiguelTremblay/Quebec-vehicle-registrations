# Vehicles on the island of Montréal, 1899-2025: a hexagon map

Another way to show the series of [« Cars in Greater Montréal, 1899-2025 »](../video-cars-in-greater-montreal-1899-2025/README.md).
The yearly totals are the same, read from that folder and never modified. What changes:

| | Original video | Here |
|---|---|---|
| Mark | one dot per vehicle | hexagons 400 m wide, coloured |
| Frame | the 82 municipalities | centred on the island |
| Colour | fuel, from 2011 | vehicles accumulated per km² since 1899 |
| Motion | one step a year | continuous |
| Added | | the island's population, and vehicles per 1,000 residents |

The text in the video is in French.

## Running it

Python 3.12, ffmpeg and the Liberation Sans fonts. Get the two downloads first: [`DATA.md`](DATA.md).

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python prepare.py          # water and dwellings
.venv/bin/python model.py            # vehicles per hexagon and per year
.venv/bin/python render.py --feed    # 4:5, for Facebook; without --feed, 16:9
```

`render.py --clip 1971 1981` renders a short extract. Each program's header explains its method.

## Reading the map

- **The colour is an accumulation, not a count.** It adds up the vehicles of every year since 1899: one vehicle kept
  for 10 years counts for 10. A dark hexagon has had many vehicles for a long time. Reasons in [`colour.py`](colour.py).
- **The position is an illustration.** The counts stop at the municipality; inside it, vehicles are shared between the
  dwellings standing that year. Nothing here observes where a vehicle is.

## Limits

- Buildings demolished since are missing from the roll, so the old centre is too pale in the early decades.
- The vehicles per dwelling are those of 2024, applied to every year, and the same for a building type everywhere in
  the municipality of Montréal.
- 2.7 % of the dwellings have no year of construction; it is drawn from the same building type in the same municipality.
- The population before 1986 is second hand and should be checked: see [`DATA.md`](DATA.md).
