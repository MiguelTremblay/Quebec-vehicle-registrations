# Vehicles on the island of Montréal, 1899-2025: a hexagon map

Another way to show the series of [« Cars in Greater Montréal, 1899-2025 »](../video-cars-in-greater-montreal-1899-2025/README.md).
The yearly totals are the same, read from that folder and never modified. What changes:

| | Original video | Here |
|---|---|---|
| Mark | one dot per vehicle | hexagons 400 m wide, coloured |
| Frame | the 82 municipalities | centred on the island |
| Colour | fuel, from 2011 | vehicles accumulated per km² since 1899 |
| Motion | one step a year | continuous |
| Added | | the island's population, and vehicles per 1,000 residents, each with its curve |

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

- **The colour is an accumulation, not a count.** It adds up the vehicles of every year since 1899, per km² of land: one
  vehicle kept for 10 years counts 10 times. A dark hexagon has had many vehicles for a long time; it may have fewer
  today than a paler one, and it keeps darkening even while its count falls. Reasons in [`colour.py`](colour.py).
- **The position is an illustration.** The counts stop at the municipality; inside it, vehicles are shared between the
  dwellings standing that year. Nothing here observes where a vehicle is.

- **The rate has its own chart**, under the counts and on the same time axis, rather than a second scale. It divides
  two interpolated figures. Between the censuses of 1901-1981 the population is a straight line; another plausible
  curve moves the rate by 2 per 1,000 at most. The change of source in 1986 weighs more: 405 with the Institut's
  estimate, 421 with the census.
- **Only the year ends are data.** In between, the figures are interpolated. The line under them says whether the
  year-end count is published or an estimate (as in the source table), and what the population rests on.

## Limits

- The roll does not give the building type. « Single », « plex » and « apartment » are stand-ins deduced from the number
  of dwellings and the physical link of the unit. Fitted rates: 2.59, 1.23 and 0.32 vehicles per dwelling.
- Before each municipality is rescaled to its 2024 count, the rates miss these counts by 8.9 % (median), and by -44.9 %
  to +141.4 % at worst. The rescaling corrects the municipal totals, not the sharing inside a municipality.
- That sharing depends on the rates: with one rate for every dwelling, 21 % of the island's vehicles of 2025 would be in
  another hexagon.
- Hexagons on the shore are divided by their land only, taken as at least a quarter of the hexagon. This
  floor applies to 232 of the 14,333 hexagons, with 0.2 % of the vehicles of 2025; they are shown paler than their density.
- Company fleets are counted in a municipality but spread over its dwellings like the other vehicles.
- Buildings demolished since are missing from the roll, so the old centre is too pale in the early decades.
- The vehicles per dwelling are those of 2024, applied to every year, and the same for a building type everywhere in
  the municipality of Montréal.
- 2.7 % of the dwellings have no year of construction; it is drawn from the same building type in the same municipality.
- The population before 1986 is second hand and should be checked: see [`DATA.md`](DATA.md).
