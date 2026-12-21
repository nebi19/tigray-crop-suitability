"""All thresholds, weights, dates and scenarios (FR2). Every script reads this file."""
import os

# Google Cloud project registered for Earth Engine: the EE_PROJECT environment
# variable, or a one-line .ee_project file in the repository root (not in git).
_ID_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".ee_project")


def _project():
    if os.environ.get("EE_PROJECT"):
        return os.environ["EE_PROJECT"]
    if os.path.exists(_ID_FILE):
        with open(_ID_FILE) as f:
            return f.read().strip()
    return "YOUR-PROJECT"


PROJECT = _project()

# Dataset IDs pinned exactly as in the requirements (reproducibility).
DATA = {
    "gaul": "FAO/GAUL/2015/level1",
    "srtm": "USGS/SRTMGL1_003",
    "worldcover": "ESA/WorldCover/v200",
    "era5_hourly": "ECMWF/ERA5_LAND/HOURLY",
    "era5_daily": "ECMWF/ERA5_LAND/DAILY_AGGR",
    "chirps": "UCSB-CHG/CHIRPS/DAILY",
    "cmip6": "NASA/GDDP-CMIP6",
    "worldcereal": "ESA/WorldCereal/2021/MODELS/v100",  # validation only
    "soil": {
        "ph": "projects/soilgrids-isric/phh2o_mean",
        "clay": "projects/soilgrids-isric/clay_mean",
        "sand": "projects/soilgrids-isric/sand_mean",
        "soc": "projects/soilgrids-isric/soc_mean",
    },
}

REGION = {
    "country": "Ethiopia",
    "admin1": "Tigray",
    "buffer_m": 20000,  # work area beyond the border so edge pixels have neighbours
}

GRID = {
    "crs": "EPSG:32637",  # WGS 84 / UTM zone 37N
    "crsTransform": [1000, 0, 0, 0, -1000, 0],  # 1 km pixels snapped to whole km
    "scale": 1000,
    # Output box around Tigray, identical to the layers in data/qgis
    "origin": [224000, 1647000],  # top-left corner (x, y)
    "width": 384,
    "height": 293,
}

SOIL = {
    "depths": ["0-5cm", "5-15cm", "15-30cm"],
    "weights": [5, 10, 15],  # layer thickness in cm -> 0–30 cm mean
}

CROPLAND = {
    "worldcover_class": 40,  # ESA WorldCover "Cropland"
    "min_fraction": 0.10,  # design choice, not literature: test in sensitivity
}

CLIMATE = {
    "lapse_rate_c_per_m": -0.0065,  # ICAO Standard Atmosphere, −6.5 °C/km
    "check_hour": "2020-01-15T03:00",  # 06:00 local, dry-season dawn: visual check
}

# Filled in later steps, each threshold with a citation.
APPLE = {
    # Chill Hours model: count hours with 0 <= T <= 7.2 °C (45 °F)
    "chill_t_min_c": 0.0,
    "chill_t_max_c": 7.2,
    # Winter = 1 Nov to end of February, local time, named after the year it ends
    "winters": list(range(2001, 2025)),
    "utc_offset_h": 3,
    "bad_year_percentile": 20,
    # Class limits (hours): too little / low-chill / medium-chill / high-chill cultivars.
    # Sources for all limits: docs/crop_limits.md
    "chill_classes_h": [250, 400, 800],
}
MAIZE = {
    "years": list(range(2001, 2025)),
    # Season rules: Araya & Stroosnijder (2011), Agric. Forest Meteorol. 151, 425-436
    # (doi 10.1016/j.agrformet.2010.11.014), after Ati et al. (2002)
    "onset_after": (6, 15),
    "onset_until": (7, 31),  # latest onset in their Table 4; later = failed season
    "onset_rain_mm": 25,  # in two pentads, each with rain >= 0.5 x ETo
    "onset_window_d": 30,  # no dry spell longer than onset_max_dry_d in this period
    "onset_max_dry_d": 7,
    "end_after": (8, 20),
    "end_lag_d": 7,  # a week after a pentad with rain < 0.5 x ETo ...
    "end_dry_d": 11,  # ... followed by a dry period of more than 10 days
    "eto_fraction": 0.5,
    "wet_day_mm": 1.0,  # our choice: the paper gives no limit in its method section
    # Water left in the soil when the rains end (FAO agro-ecological zones: up to 100 mm)
    "soil_store_mm": 100,
    "reliable_percentile": 20,  # length reached in 4 years out of 5
    # Days to maturity of Ethiopian varieties (docs/crop_limits.md [3], [4])
    "maturity_d": [85, 105, 130, 145],
}

# ERA5-Land cells around Tigray on its own 0.1° grid (cell edges at x.x5)
ERA5_BOX = {"west": 36.05, "north": 15.25, "cell": 0.1, "width": 43, "height": 34}

# CHIRPS cells around Tigray on CHIRPS' own 0.05° grid (top-left corner, size)
CHIRPS_BOX = {"west": 36.2, "north": 15.1, "cell": 0.05, "width": 80, "height": 62}
# Suitability classes from a score of 0-1 (docs/crop_limits.md [2], Table 5: 85, 60, 40 %)
CLASSES = {"S1": 0.85, "S2": 0.60, "S3": 0.40}  # below S3 = N

# Factor scores: (value, score) points joined by straight lines, constant beyond the ends.
# "Possible" limits score 0 and the "best" range 1; class limits score 0.85 / 0.60 / 0.40.
# Sources: docs/crop_limits.md
SCORES = {
    "maize": {
        "season": [(65, 0), (85, 0.40), (105, 0.60), (130, 0.85), (145, 1)],  # days, 4 years in 5
        "rain": [(400, 0), (600, 1), (1200, 1), (1800, 0)],  # mm, June to September
        "temp": [(10, 0), (18, 1), (33, 1), (47, 0)],  # °C, mean of June to September
        # Land steeper than 16 % is class N in [2]; kept at the S3 limit because fields are
        # terraced and a 1 km mean hides flat plots
        "slope": [(0, 1), (4, 0.85), (8, 0.60), (16, 0.40)],  # %
        "texture": {"loam": 1, "sandy clay loam": 1, "sandy clay": 1, "clay loam": 1,
                    "silt loam": 0.7, "silty clay loam": 0.7, "sandy loam": 0.7, "loamy sand": 0.7,
                    "clay": 0.5, "silty clay": 0.5, "silt": 0.5, "sand": 0.2},
        "ph": [(4.5, 0), (5.5, 1), (7.5, 1), (8.5, 0)],
    },
    "apple": {
        "chill": [(0, 0), (250, 0.40), (400, 0.60), (800, 0.85), (1000, 1)],  # hours, mean winter
        "temp": [(8, 0), (14, 1), (27, 1), (33, 0)],  # °C, mean of March to October
        "rain": [(500, 0), (700, 1), (2500, 1), (3200, 0)],  # mm per year
        "slope": [(0, 1), (12.3, 0.85), (26.8, 0.60), (57.7, 0.40), (100, 0)],  # % (7, 15, 30 degrees)
        "texture": {"loam": 1, "clay loam": 1, "loamy sand": 0.7, "silt loam": 0.7, "silty clay loam": 0.7,
                    "sandy clay": 0.5, "sandy clay loam": 0.5, "clay": 0.3, "silty clay": 0.3,
                    "sandy loam": 0.3, "silt": 0.3, "sand": 0.2},
        "ph": [(4.5, 0), (6, 1), (7, 1), (8, 0)],
    },
}
SEASON_MONTHS = {"maize_rain": (6, 9), "maize_temp": (6, 9), "apple_temp": (3, 10)}

# AHP pairwise comparisons (Saaty scale), upper triangle, in the factor order of SCORES.
# These are our own judgements: the crop's critical climate factor first, soil last.
AHP = {
    "maize": [[2, 3, 3, 4, 5], [2, 2, 3, 4], [1, 2, 3], [2, 3], [2]],
    "apple": [[3, 3, 4, 5, 5], [1, 2, 3, 3], [2, 3, 3], [2, 2], [1]],
}
FUTURE = {
    # The five models of ISIMIP3b: Frieler et al. (2026), Geosci. Model Dev. 19, 4095-4135
    # (doi 10.5194/gmd-19-4095-2026), section 3.1: independent models whose climate
    # sensitivity covers the mean and range of CMIP6
    "models": ["GFDL-ESM4", "IPSL-CM6A-LR", "MPI-ESM1-2-HR", "MRI-ESM2-0", "UKESM1-0-LL"],
    "reference": ("historical", 1995, 2014),
    "scenarios": {"ssp245": (2041, 2060), "ssp585": (2041, 2060)},
    # The dataset has impossible single days (up to 4,000 mm), mostly in May and October.
    # Daily model rain is cut at the wettest CHIRPS day of 2001-2024 on the same 0.25° cells
    "max_day_mm": 120,
    "max_rain_ratio": 3,  # our choices: dry months give unstable ratios, and months
    "min_month_mm": 1,  # with less rain than this in the reference period keep a ratio of 1
}

# NEX-GDDP-CMIP6 cells around Tigray on its own 0.25° grid (top-left corner, size)
CMIP6_BOX = {"west": 36.0, "north": 15.5, "cell": 0.25, "width": 18, "height": 15}

SENSITIVITY = {"weight_change": 0.20, "runs": 1000, "seed": 1, "cropland_fractions": [0.05, 0.10, 0.20]}
