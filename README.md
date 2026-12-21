# Why don't the apples fruit?

**Climate and land suitability for apple and maize in Tigray, Ethiopia, today and in 2041–2060**

In the farming villages of Tigray, apple trees often grow but give no fruit, and improved maize
varieties often give a poor harvest. This project asks whether climate and land explain these
failures, and maps where each crop can succeed today and around 2050, at 1 km resolution.

**Interactive map:** <https://nebi19.github.io/tigray-crop-suitability/> (choose crop, period and method, click any place for its values)

![Web map: apple suitability today](docs/preview.png)

## Main findings

| Question | Answer, on farmland (28,481 km²) |
|---|---|
| **RQ1** Where is there enough winter chill for apple? | Almost nowhere. Mean chill is 38 hours per winter; 96 % of farmland gets less than the 250 hours even low-chill cultivars need. Only 571 km² suit low-chill, 375 km² medium-chill and 66 km² high-chill cultivars. |
| **RQ2** Where is the season long enough for maize? | In 4 years out of 5 the season is shorter than 85 days (too short even for the earliest variety) on 51 % of farmland; 13 % fits the earliest types (85–105 days), 30 % early types (105–130), 6 % medium types (130–145). |
| **RQ3** What changes by 2050? | Apple loses most of the chill left: 10 hours (medium emissions) or 7 hours (high). Maize changes little, because the models give more rain but hardly a longer season. |

Suitability classes (FAO: S1 highly, S2 moderately, S3 poorly suitable, N not suitable), km² of farmland,
"weakest link" method:

| Crop, period | S1 | S2 | S3 | N |
|---|---:|---:|---:|---:|
| Apple, today | 0 | 38 | 722 | 27,720 |
| Apple, 2050 medium (SSP2-4.5) | 0 | 0 | 145 | 28,335 |
| Apple, 2050 high (SSP5-8.5) | 0 | 0 | 89 | 28,391 |
| Maize, today | 23 | 2,364 | 11,063 | 15,030 |
| Maize, 2050 medium | 0 | 2,435 | 11,269 | 14,776 |
| Maize, 2050 high | 0 | 2,425 | 11,178 | 14,877 |

Low chill is the weakest factor for apple on 95 % of farmland. For maize it is the short season
(60 %) and then steep land (30 %). The weighted (AHP) results are in
[`outputs/tables/`](outputs/tables/).

**The maize map is not validated yet** (see [Validation](#validation-and-sensitivity)).

## Method

1. **Grid.** All layers on one 1 km grid in UTM zone 37N (EPSG:32637), cut to Tigray. Cropland =
   cells with at least 10 % cropland in ESA WorldCover 2021.
2. **Temperature.** ERA5-Land (about 9 km) brought to 1 km with SRTM elevation and a lapse rate of
   −6.5 °C per km. This matters in the mountains, where chill is decided.
3. **Apple chill** (Chill Hours model). Hours between 0 and 7.2 °C from 1 November to the end of
   February, local time, for each winter 2001–2024.
4. **Maize growing season.** Onset and end of the rains from daily CHIRPS rain and reference
   evapotranspiration (Hargreaves), with the rules of Araya & Stroosnijder (2011) for Tigray, plus
   up to 100 mm of water stored in the soil. Reported as the length reached in 4 years out of 5;
   a failed season counts as 0 days.
5. **Suitability.** Each factor (climate, slope, soil texture, soil pH) gets a score from 0 to 1 from
   limits in the literature ([`docs/crop_limits.md`](docs/crop_limits.md)). *Weakest link*: the
   lowest score decides (FAO limiting-factor approach, the main result). *AHP*: a weighted mean,
   weights from pairwise comparison (consistency ratio 0.01).
6. **2041–2060** (delta method). The monthly change between 1995–2014 and 2041–2060 in five
   NEX-GDDP-CMIP6 models is added to the observed climate, then steps 3–5 are repeated for each
   model. Maps show the median of the five
   ([`docs/future_climate.md`](docs/future_climate.md)).

Every limit, weight, date and scenario is in one file: [`config/params.py`](config/params.py).

## Validation and sensitivity

- **Comparison with satellite maize (ESA WorldCereal 2021): no agreement.** Maize share of cropland
  is about the same in every class (rank correlation −0.04).
- **But the satellite map is doubtful here:** of 222 planted plots visited near Mekelle in 2022,
  2 had maize, while WorldCereal shows 38 % maize in the same cells. The test is therefore
  inconclusive. Official maize area by zone is the next check.
- **AHP weights ±20 %:** maize S1 + S2 area changes by −8 % to +11 %. The apple AHP map is not robust:
  20 % less weight on chill makes the suitable area almost seven times larger. The weakest-link
  map has no weights.

Details: [`docs/validation.md`](docs/validation.md).

## Limitations

- Climate data are coarse (ERA5-Land about 9 km, CHIRPS about 5 km, climate models 25 km); 1 km
  cells cannot show valleys, single fields or terraces.
- No station or field data were used to check the temperature downscaling.
- Crop limits come from the literature, partly from outside Ethiopia; some days to maturity
  were not found for the hybrids most used in Tigray.
- The Chill Hours model is the simplest chill model; other models (such as the Dynamic model)
  can give different values.
- The delta method keeps today's dry spells and year-to-year pattern. The climate models differ
  a lot in rain, and the change is counted from 1995–2014 although the observations cover 2001–2024.
- Pests, irrigation, markets and farming practice are not included. This is not farm advice.
- The border is FAO GAUL 2015 (now replaced in Earth Engine by GAUL 2025). It is not a statement on any disputed border.

## Run it yourself

The split follows the data: Earth Engine for the large climate datasets, GDAL and QGIS for the
rest. (The first plan was to run everything in Earth Engine.)

```bash
# Python environment for Earth Engine; your Cloud project ID goes in .ee_project
uv venv && uv pip install -r requirements.txt
earthengine authenticate

bash qgis/00_boundary.sh                  # Tigray border (FAO GAUL 2015)
bash qgis/01_slope.sh                     # SRTM slope
bash qgis/01_cropland.sh                  # WorldCover cropland share
bash qgis/01_soil.sh                      # SoilGrids pH, clay, sand, organic carbon
.venv/bin/python gee/01_preprocess.py     # elevation and temperature downscaling
.venv/bin/python gee/02_chill_hours.py    # chill hours per winter
python3 qgis/02_chill_summary.py
.venv/bin/python gee/03_rainfall.py       # daily CHIRPS rain, ERA5-Land temperature
python3 qgis/03_growing_season.py
.venv/bin/python gee/04_climate_means.py
python3 qgis/04_suitability.py            # current suitability
.venv/bin/python gee/05_future_data.py    # NEX-GDDP-CMIP6 and hourly temperature
python3 qgis/05_future.py                 # 2041-2060
python3 qgis/06_sensitivity.py
.venv/bin/python gee/06_worldcereal.py && python3 qgis/07_validation.py
python3 qgis/08_web_data.py               # data for the web map
```

Tested with QGIS 3.34, GDAL 3.8, Python 3.12 and earthengine-api 1.7.57. Downloads go to
`data/raw/` (not in git); results to `data/ee/`, `data/qgis/` and `outputs/tables/`.
The QGIS project is `qgis/tigray.qgz`.

## Data

| Data | Source |
|---|---|
| Hourly temperature | ERA5-Land, `ECMWF/ERA5_LAND/HOURLY` (Muñoz-Sabater et al., 2021, *Earth Syst. Sci. Data* 13, 4349) |
| Daily rain | CHIRPS 2.0, `UCSB-CHG/CHIRPS/DAILY` (Funk et al., 2015, *Sci. Data* 2, 150066) |
| Elevation | SRTM 1″, `USGS/SRTMGL1_003` (Farr et al., 2007, *Rev. Geophys.* 45, RG2004) |
| Soil | SoilGrids 2.0, ISRIC (Poggio et al., 2021, *SOIL* 7, 217) |
| Cropland | ESA WorldCover 2021 v200 (Zanaga et al., 2022, doi:10.5281/zenodo.7254221) |
| Future climate | NEX-GDDP-CMIP6, `NASA/GDDP-CMIP6` (Thrasher et al., 2022, *Sci. Data* 9, 262) |
| Validation | ESA WorldCereal 2021 (Van Tricht et al., 2023, doi:10.5194/essd-15-5491-2023); farm plots (Ghebreyohannes et al., 2022, doi:10.1594/PANGAEA.951344) |
| Border | FAO GAUL 2015, level 1 |

ERA5-Land and WorldCover contain modified Copernicus information. Map background ©
OpenStreetMap contributors. Season rules: Araya, A. & Stroosnijder, L. (2011), *Agric. For.
Meteorol.* 151, 425–436. Choice of climate models: Frieler et al. (2026), *Geosci. Model Dev.* 19,
4095–4135. Crop limit sources: [`docs/crop_limits.md`](docs/crop_limits.md).

## Licence

- **Code** (`config/`, `gee/`, `qgis/`, `docs/*.js`, `docs/*.html`, `docs/*.css`): [MIT](LICENSE).
- **Maps, tables and texts** (`data/ee/`, `data/qgis/`, `outputs/`, `docs/*.md`, `docs/data.js`):
  [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
  Please credit this repository. The input datasets keep their own licences and citation rules (see [Data](#data)).
- Leaflet in `docs/lib/` keeps its own BSD-2-Clause licence.
