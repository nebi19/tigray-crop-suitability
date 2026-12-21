#!/usr/bin/env python3
"""Suitability in 2041-2060 for two emission scenarios, compared with today.

Delta method: the change between 1995-2014 and 2041-2060 in each climate model is added to the
observed climate, and chill hours, growing season and suitability are calculated again.
Every model is calculated separately; the maps show the middle (median) of the five.

  chill   change in monthly minimum temperature added to every hour (chill falls at night)
  season  daily CHIRPS rain x monthly ratio; evapotranspiration from the warmer temperatures
  other   monthly mean temperature + change, monthly rain x ratio

Run after gee/05_future_data.py and step 04, with the system Python:  python3 qgis/05_future.py
Writes data/ee/future/<scenario>/ and outputs/tables/suitability_2050.csv, climate_change.csv.
"""
import csv
import importlib
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta

import numpy as np
from osgeo import gdal, osr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
gs = importlib.import_module("03_growing_season")
su = importlib.import_module("04_suitability")
P, ROOT, F, A = su.P, su.ROOT, su.P.FUTURE, su.P.APPLE
RAW = os.path.join(ROOT, "data", "raw")
RUNS = [("today", None)] + [(s, m) for s in F["scenarios"] for m in F["models"]]
WORKERS = 4


def bilinear(box, lon, lat):
    """A function that interpolates (..., row, column) arrays of a lat/lon box to points."""
    x = (lon - box["west"]) / box["cell"] - 0.5
    y = (box["north"] - lat) / box["cell"] - 0.5
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = (x - i).astype("float32"), (y - j).astype("float32")
    return lambda a: ((a[..., j, i] * (1 - u) + a[..., j, i + 1] * u) * (1 - v)
                      + (a[..., j + 1, i] * (1 - u) + a[..., j + 1, i + 1] * u) * v)


def cell_lonlat():
    """Longitude and latitude of every 1 km cell centre."""
    g = P.GRID
    x = g["origin"][0] + g["scale"] * (np.arange(g["width"]) + 0.5)
    y = g["origin"][1] - g["scale"] * (np.arange(g["height"]) + 0.5)
    utm, wgs = osr.SpatialReference(), osr.SpatialReference()
    utm.ImportFromEPSG(int(g["crs"].split(":")[1]))
    wgs.ImportFromEPSG(4326)
    wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    pts = np.stack(np.meshgrid(x, y), axis=-1).reshape(-1, 2)
    ll = np.array(osr.CoordinateTransformation(utm, wgs).TransformPoints(pts.tolist()))
    return ll[:, 0].reshape(g["height"], g["width"]), ll[:, 1].reshape(g["height"], g["width"])


def monthly_rain(model, scenario, first, last):
    """Mean monthly rain (mm) on the model grid, impossible days cut."""
    days = np.concatenate([gdal.Open(os.path.join(RAW, "cmip6", f"rain_{model}_{scenario}_{y}.tif")).ReadAsArray()
                           for y in range(first, last + 1, 2)])
    n = (date(last + 1, 1, 1) - date(first, 1, 1)).days
    assert len(days) == n and days.min() >= 0, f"{model} {scenario}: days missing"
    month = np.array([(date(first, 1, 1) + timedelta(d)).month for d in range(n)])
    days = np.minimum(days, F["max_day_mm"])
    return np.stack([days[month == m].sum(axis=0) for m in range(1, 13)]) / (last - first + 1)


def change(run):
    """Monthly change on the model grid: rain ratio and mean, minimum, maximum temperature (°C)."""
    scenario, model = run
    shape = (12, P.CMIP6_BOX["height"], P.CMIP6_BOX["width"])
    if model is None:
        return np.ones(shape), np.zeros((3, *shape))
    name, *years = F["reference"]
    temp = lambda s: gdal.Open(os.path.join(RAW, "cmip6", f"temp_{model}_{s}.tif")).ReadAsArray()  # noqa: E731
    warm = (temp(scenario).astype(float) - temp(name)).reshape(3, *shape)
    assert (np.abs(warm) < 10).all(), f"{run}: unlikely temperature change"
    before, after = monthly_rain(model, name, *years), monthly_rain(model, scenario, *F["scenarios"][scenario])
    ratio = np.where(before < F["min_month_mm"], 1, after / np.maximum(before, F["min_month_mm"]))
    return np.minimum(ratio, F["max_rain_ratio"]), warm


def chill_month(job):
    """Hours with chill in one winter month, for every run (rows) and 1 km cell (columns)."""
    path, lon, lat, lapse, warm = job
    t = gdal.Open(path).ReadAsArray().astype("float32")
    t = np.where(t < 0, np.nan, t / 100 - 273.15)  # no data over the sea
    t = bilinear(P.ERA5_BOX, lon, lat)(t) + lapse
    lo, hi = A["chill_t_min_c"], A["chill_t_max_c"]
    return np.stack([((t >= lo - w) & (t <= hi - w)).sum(axis=0) for w in warm]).astype("int32")


def chill_hours(changes, inside, lonlat):
    """Mean winter chill hours per run; also checks the unchanged run against step 02."""
    lon, lat = lonlat[0][inside], lonlat[1][inside]
    lapse = su.read("data/ee/climate_base.tif", 3)[inside].astype("float32")
    at = bilinear(P.CMIP6_BOX, lon, lat)
    warm = np.stack([at(w[1]) for _, w in changes]).astype("float32")  # run, month, cell
    cache = os.path.join(RAW, "future", "chill.npz")  # reused while the inputs are the same
    key = [A["chill_t_min_c"], A["chill_t_max_c"], *A["winters"]]
    if os.path.exists(cache):
        old = np.load(cache)
        if np.array_equal(old["warm"], warm) and np.array_equal(old["key"], key):
            return old["chill"]
    order = [(w, m) for w in A["winters"] for m in (11, 12, 1, 2)]
    jobs = [(os.path.join(RAW, "era5_hourly", f"{w - (m > 10)}_{m:02d}.tif"), lon, lat, lapse, warm[:, m - 1])
            for w, m in order]
    with ProcessPoolExecutor(WORKERS) as pool:
        n = np.stack(list(pool.map(chill_month, jobs)))
    n = n.reshape(len(A["winters"]), 4, *n.shape[1:]).sum(axis=1)  # winter, run, cell
    ee = np.stack([su.read(f"data/ee/chill/chill_{w}.tif")[inside] for w in A["winters"]])
    off = np.abs(n[:, 0] - ee)
    print(f"chill check, today against Earth Engine: {100 * (off == 0).mean():.2f} % equal, "
          f"largest difference {off.max():.0f} h, mean difference {(n[:, 0] - ee).mean():+.3f} h")
    assert off.mean() < 0.5
    out = np.full((len(changes), *inside.shape), np.nan)
    out[:, inside] = n.mean(axis=0)
    np.savez_compressed(cache, warm=warm, key=key, chill=out)
    return out


def season_p20(job):
    """Growing period reached in 4 years out of 5 (days, 1 km), and % failed seasons."""
    (ratio, warm), path = job
    b = P.CHIRPS_BOX
    lon = b["west"] + b["cell"] * (np.arange(b["width"]) + 0.5)
    lat = b["north"] - b["cell"] * (np.arange(b["height"]) + 0.5)
    at = bilinear(P.CMIP6_BOX, *np.meshgrid(lon, lat))
    month = np.array([(gs.DAY0 + timedelta(d)).month for d in range(245)])
    eto = gs.daily_eto(at(warm[1])[4:], at(warm[2])[4:])
    factor = at(ratio)[month - 1].astype("float32")
    lgp = []
    for y in P.MAIZE["years"]:
        rain = gs.load(y)
        onset, _, last = gs.season(rain * factor, eto)
        lgp.append(np.where(onset >= 0, last - onset, 0))
    gap = np.isnan(rain[0]) | np.isnan(eto).any(axis=0)
    maps = [np.percentile(lgp, P.MAIZE["reliable_percentile"], axis=0), 100 * (np.array(lgp) == 0).mean(axis=0)]
    out = [gs.to_1km(np.where(gap, su.NODATA, m), f"{path}_{k}.tif") for k, m in enumerate(maps)]
    return [np.where(o == su.NODATA, np.nan, o) for o in out]


def main():
    gdal.PushErrorHandler("CPLQuietErrorHandler")
    os.makedirs(os.path.join(RAW, "future"), exist_ok=True)
    farmed = su.read("data/qgis/crop_pct.tif") >= 100 * P.CROPLAND["min_fraction"]
    inside = np.isfinite(su.read("data/ee/chill_mean.tif"))
    lonlat = cell_lonlat()
    at = bilinear(P.CMIP6_BOX, *lonlat)
    changes = [change(r) for r in RUNS]

    chill = chill_hours(changes, inside, lonlat)
    paths = [os.path.join(RAW, "future", "_".join(filter(None, r))) for r in RUNS]
    with ProcessPoolExecutor(WORKERS) as pool:
        seasons = list(pool.map(season_p20, zip(changes, paths)))
    rain = su.to_1km("data/raw/chirps_monthly.tif")
    temp = su.to_1km("data/raw/era5_tmean_monthly.tif") + su.read("data/ee/climate_base.tif", 3)
    today = su.current_values()

    score, factors = {}, []  # (scenario, crop, method) -> one map per model
    for k, (scenario, _) in enumerate(RUNS):
        ratio, warm = changes[k]
        r, t = rain * at(ratio), temp + at(warm[0])
        values = {"maize": {**today["maize"], "season": seasons[k][0], "rain": su.months(r, "maize_rain").sum(axis=0),
                            "temp": su.months(t, "maize_temp").mean(axis=0)},
                  "apple": {**today["apple"], "chill": chill[k], "rain": r.sum(axis=0),
                            "temp": su.months(t, "apple_temp").mean(axis=0)}}
        factors.append({"chill hours, mean winter": chill[k], "growing period, 4 years in 5 (days)": seasons[k][0],
                        "failed seasons (%)": seasons[k][1], "rain June-September (mm)": values["maize"]["rain"],
                        "rain per year (mm)": values["apple"]["rain"],
                        "temperature June-September (°C)": values["maize"]["temp"],
                        "temperature March-October (°C)": values["apple"]["temp"]})
        for crop, v in values.items():
            _, limit, ahp = su.suitability(crop, v)
            score.setdefault((scenario, crop, "limit"), []).append(limit)
            score.setdefault((scenario, crop, "ahp"), []).append(ahp)

    names = [c + "_km2" for c in su.CLASS_NAMES]
    rows = [("crop", "method", "period", *names, "better_km2", "worse_km2", "4_of_5_models_agree_pct",
             "S1_S2_lowest_model_km2", "S1_S2_highest_model_km2")]
    for scenario in F["scenarios"]:
        su.OUT = os.path.join(ROOT, "data", "ee", "future", scenario)
        os.makedirs(su.OUT, exist_ok=True)
        for crop in P.SCORES:
            for method in ("limit", "ahp"):
                now = score["today", crop, method][0]
                ok = farmed & np.isfinite(now)
                cls0 = su.classify(now)
                saved = su.read(f"data/ee/suitability/{crop}_{method}_class.tif")
                assert (cls0[ok] != saved[ok]).sum() <= 5, f"{crop} {method}: today's map not reproduced"
                count = lambda c: [int((c[ok] == n).sum()) for n in (1, 2, 3, 4)]  # noqa: E731
                if scenario == list(F["scenarios"])[0]:
                    print(f"{crop} {method}: {(cls0[ok] != saved[ok]).sum()} cells differ from step 04 today")
                    rows.append((crop, method, "today", *count(cls0), "", "", "", "", ""))
                models = np.stack(score[scenario, crop, method])
                assert np.isfinite(models[:, ok]).all(), f"{scenario} {crop} {method}: missing values"
                mid = np.median(models, axis=0)
                cls = su.classify(mid)
                step = np.sign(cls0 - cls)  # 1 = better class, 0 = same, -1 = worse
                each = np.stack([su.classify(m) for m in models])
                agree = (np.sign(cls0 - each) == step).sum(axis=0)
                good = [(e[ok] <= 2).sum() for e in each]
                for name, a in (("score", mid), ("class", cls), ("change", step), ("agree", agree)):
                    su.write(f"{crop}_{method}_{name}.tif", a if name == "score" else np.where(ok, a, np.nan))
                rows.append((crop, method, scenario, *count(cls), int((step[ok] > 0).sum()), int((step[ok] < 0).sum()),
                             round(100 * (agree[ok] >= 4).mean(), 1), int(min(good)), int(max(good))))
        for name, key in (("chill_mean", "chill hours, mean winter"), ("lgp_p20", "growing period, 4 years in 5 (days)")):
            su.write(f"{name}.tif", np.median([f[key] for f, r in zip(factors, RUNS) if r[0] == scenario], axis=0))

    climate = [("farmed_land_mean", "today", *[f"{s}_{x}" for s in F["scenarios"] for x in ("median", "lowest", "highest")])]
    for key in factors[0]:
        v = [np.nanmean(f[key][farmed & inside]) for f in factors]
        line = [round(v[0], 1)]
        for s in F["scenarios"]:
            m = [x for x, r in zip(v, RUNS) if r[0] == s]
            line += [round(x, 1) for x in (np.median(m), min(m), max(m))]
        climate.append((key, *line))
    for name, table in (("suitability_2050.csv", rows), ("climate_change.csv", climate)):
        with open(os.path.join(su.TABLES, name), "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(table)
        print()
        for r in table:
            print(" | ".join(str(x) for x in r))


if __name__ == "__main__":
    main()
