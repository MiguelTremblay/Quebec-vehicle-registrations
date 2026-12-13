# Data sources

Nothing heavy is committed. The two downloads go in `data/`, which git ignores.

| What | Source | Used for | Licence | In this folder |
|---|---|---|---|---|
| Vehicles per year: island, Laval, ring | This repository, [`region_values_by_year_1899-2025.csv`](../video-cars-in-greater-montreal-1899-2025/region_values_by_year_1899-2025.csv) | The counter, the red curve, and the totals shared out on the map. **Read as is, never modified** | see that folder | read from there |
| Vehicles per municipality, 2024 | This repository, [`fuel_class_by_municipality_2011_2025.csv`](../video-cars-in-greater-montreal-1899-2025/tables/fuel/fuel_class_by_municipality_2011_2025.csv) (the three classes summed) | The vehicles per dwelling, and each municipality's weight | see that folder | read from there |
| Dwellings: position, year of construction, number, physical link | MAMH, « Rôles d'évaluation foncière du Québec géoréférencés », 2026, [Données Québec](https://www.donneesquebec.ca/recherche/dataset/roles-d-evaluation-fonciere-du-quebec) | Where the vehicles are drawn, and from which year | CC BY 4.0 | `data/Role_2026_2.gpkg` |
| Water | OpenStreetMap, [Geofabrik extract of Québec](https://download.geofabrik.de/north-america/canada/quebec.html) | The base map and the island's outline | [ODbL](https://www.openstreetmap.org/copyright), « © OpenStreetMap contributors » | `data/quebec.osm.pbf` |
| Population, 1986-2025 | Institut de la statistique du Québec, through this repository's `derived/tables/history_island_per_1000.csv` | The blue curve and the rate per 1,000 residents | see `history/README.md` | [`population_island.csv`](population_island.csv) |
| Population, 1901-1981 | Censuses, **second hand**: column « Island » of the table in Wikipedia, [Demographics of Montreal](https://en.wikipedia.org/wiki/Demographics_of_Montreal) | Same | CC BY-SA 4.0 | [`population_island.csv`](population_island.csv) |

## Getting the two downloads

```
mkdir -p data
curl -L -o data/role.zip https://donneesouvertes.affmunqc.net/role/ROLE2026_GEOPACKAGE.zip
unzip -j data/role.zip '*/Role_2026_2.gpkg' -d data
curl -L -o data/quebec.osm.pbf https://download.geofabrik.de/north-america/canada/quebec-latest.osm.pbf
```

Both were downloaded on December 12, 2026. SHA-256 of the files used:

```
0bff373c2a6a61375a629895e6383cea70dcea3e7b530bcdead5558db6fdf17b  Role_2026_2.gpkg
0fade592de0bc144de1d82ca4c0e9a05fcbf4e9c0521fcd8923caa009237d103  quebec.osm.pbf
```

`quebec-latest` changes every day and the file used is not archived, so its checksum will differ. The shorelines and the
share of land in the hexagons depend on it, not the number of vehicles.

## What to check first

- **The population of 1901-1981 was not read in the census volumes.** The five values of 1921-1961 are confirmed by
  table 2.1 of a thesis, [Pineault, INRS, 2000](https://espace.inrs.ca/id/eprint/9/1/Pineault_Stephane_PhD_2000.pdf)
  (« Île de Montréal (total) »). For 1981 the [City](https://ville.montreal.qc.ca/pls/portal/docs/PAGE/PES_PUBLICATIONS_FR/PUBLICATIONS/TABLEAUX_MONTREAL_BREF.PDF)
  gives 1,760,122, two more than here. 1901, 1911, 1956 and 1966-1976 rest on Wikipedia alone.
- **The population changes measure between 1981 and 1986.** The censuses are not corrected for undercoverage, the
  Institut's estimates are. For 1986, the Institut gives 1,819,591 and the Wikipedia column 1,752,361: the rise shown
  between 1981 and 1986 comes from the change of measure.
- **The vehicle series changes basis too.** The island's rows of 1945-1956 are licences counted by issuing office, others
  are by the owner's residence: see the [original README](../video-cars-in-greater-montreal-1899-2025/README.md).
  The jump from 1956 (272,624) to 1957 (331,499) coincides with that change. The drop of 1959 (360,939 to 320,210) is in
  the printed counts; it is not explained here.
- It was not checked that the territory called « island » is the same in every census and every vehicle count. The rate
  per 1,000 residents of the early decades is an order of magnitude.
- The dots file and the household model of the original video are not public, so they are not used here.
