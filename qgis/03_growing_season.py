#!/usr/bin/env python3
"""Maize growing season (main rains) for each year, from daily CHIRPS rainfall.

Onset and end of the rains follow Araya & Stroosnijder (2011); settings are in MAIZE in
config/params.py. The crop can also use water still in the soil when the rains end, so the
length of growing period (LGP) = rainy season + days until that water is used up.

Run after gee/03_rainfall.py, with the system Python:  python3 qgis/03_growing_season.py
Writes data/raw/chirps/season.npz (all years, 0.05° grid), 1 km maps in data/ee/ and
outputs/tables/lgp_summary.csv.
"""
import csv
import os
import sys
from datetime import date

import numpy as np
from osgeo import gdal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import params as P  # noqa: E402

gdal.UseExceptions()
gdal.PushErrorHandler("CPLQuietErrorHandler")  # harmless TIFF tag warnings
M, B, E = P.MAIZE, P.CHIRPS_BOX, P.ERA5_BOX
NODATA = -9999
DAY0 = date(2001, 5, 1)  # day 0 of every year's data is 1 May


def day(month, dom):
    return (date(2001, month, dom) - DAY0).days


def elevation(box):
    """Mean SRTM elevation in each cell of a latitude/longitude grid."""
    w, n, c = box["west"], box["north"], box["cell"]
    ds = gdal.Warp("", os.path.join(ROOT, "data/raw/srtm/srtm_tigray.vrt"), format="MEM",
                   outputBounds=(w, n - c * box["height"], w + c * box["width"], n),
                   width=box["width"], height=box["height"], resampleAlg="average",
                   outputType=gdal.GDT_Float32, dstNodata=np.nan)
    return ds.ReadAsArray()


def to_chirps_grid(a):
    """Bilinear interpolation from the ERA5-Land grid to the CHIRPS grid."""
    x = (B["west"] + B["cell"] * (np.arange(B["width"]) + 0.5) - E["west"]) / E["cell"] - 0.5
    y = (E["north"] - (B["north"] - B["cell"] * (np.arange(B["height"]) + 0.5))) / E["cell"] - 0.5
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - i, (y - j)[:, None]
    row = lambda k: a[..., k, :][..., i] * (1 - u) + a[..., k, :][..., i + 1] * u  # noqa: E731
    return row(j) * (1 - v) + row(j + 1) * v


def daily_eto(warm_min=0, warm_max=0):
    """Reference evapotranspiration (mm/day), Hargreaves with FAO-56 radiation, average year.
    warm_min, warm_max: change in minimum and maximum temperature (°C), May to December."""
    t = gdal.Open(os.path.join(ROOT, "data/raw/era5_t_monthly.tif")).ReadAsArray()
    t = np.where(np.isfinite(t), t, np.nan)  # no data over the sea
    fix = (elevation(B) - to_chirps_grid(elevation(E))) * P.CLIMATE["lapse_rate_c_per_m"]
    tmin, tmax = to_chirps_grid(t[:8]) + fix + warm_min, to_chirps_grid(t[8:]) + fix + warm_max
    lat = np.radians(B["north"] - B["cell"] * (np.arange(B["height"]) + 0.5))[:, None]
    mid = np.array([day(m, 15) for m in range(5, 13)])
    eto = []
    for k, d in enumerate(mid):
        doy = d + 121
        decl = 0.409 * np.sin(2 * np.pi * doy / 365 - 1.39)
        dist = 1 + 0.033 * np.cos(2 * np.pi * doy / 365)
        ws = np.arccos(-np.tan(lat) * np.tan(decl))
        ra = 24 * 60 / np.pi * 0.0820 * dist * (
            ws * np.sin(lat) * np.sin(decl) + np.cos(lat) * np.cos(decl) * np.sin(ws))
        eto.append(0.0023 * 0.408 * ra * ((tmin[k] + tmax[k]) / 2 + 17.8) * np.sqrt(tmax[k] - tmin[k]))
    eto = np.array(eto)
    k = np.clip(np.searchsorted(mid, np.arange(245), side="right") - 1, 0, 6)
    f = np.clip((np.arange(245) - mid[k]) / (mid[k + 1] - mid[k]), 0, 1)[:, None, None]
    return (eto[k] * (1 - f) + eto[k + 1] * f).astype("float32")


def dry_run_from(dry):
    """Number of consecutive dry days starting at each day."""
    run = np.zeros(dry.shape, int)
    run[-1] = dry[-1]
    for d in range(len(dry) - 2, -1, -1):
        run[d] = np.where(dry[d], run[d + 1] + 1, 0)
    return run


def season(rain, eto):
    """Onset day, end of rains and end of soil water (days after 1 May); -1 = failed season."""
    dry = rain < M["wet_day_mm"]
    run = dry_run_from(dry)
    total = lambda a, d, n: a[d:d + n].sum(axis=0)  # noqa: E731
    enough = lambda d: total(rain, d, 5) >= M["eto_fraction"] * total(eto, d, 5)  # noqa: E731

    onset = np.full(rain.shape[1:], -1)
    for d in range(day(*M["onset_after"]) + 1, day(*M["onset_until"]) + 1):
        w = M["onset_window_d"]
        longest = np.minimum(run[d:d + w], np.arange(w, 0, -1)[:, None, None]).max(axis=0)
        ok = (~dry[d] & enough(d) & enough(d + 5) & (total(rain, d, 10) > M["onset_rain_mm"])
              & (longest <= M["onset_max_dry_d"]))
        onset = np.where((onset < 0) & ok, d, onset)

    end = np.full(rain.shape[1:], -1)
    lag = M["end_lag_d"]
    for d in range(day(*M["end_after"]) + 1, 245 - lag - M["end_dry_d"]):
        ok = ~enough(d) & (run[d:d + lag + 1] >= M["end_dry_d"]).any(axis=0)
        end = np.where((end < 0) & ok, d + lag, end)

    fail = (onset < 0) | (end < 0)
    onset, end = np.where(fail, -1, onset), np.where(fail, -1, end)

    # Soil water: fills with rain above ETo up to the limit; after the rains it runs down
    store = np.zeros(rain.shape[1:])
    last = np.where(fail, -1, end)
    alive = ~fail
    for d in range(245):
        after = d >= end
        store = np.where(~fail & (d >= onset), np.clip(store + rain[d] - eto[d], 0, M["soil_store_mm"]), store)
        alive &= ~(after & (store <= 0))
        last = np.where(alive & after, d + 1, last)
    return onset, end, last


def load(year):
    a = gdal.Open(os.path.join(ROOT, f"data/raw/chirps/chirps_{year}.tif")).ReadAsArray()
    assert a.shape == (245, B["height"], B["width"]), year
    missing = a < 0  # CHIRPS has no data over water
    assert (missing.any(axis=0) == missing.all(axis=0)).all(), f"{year}: gaps on some days"
    return np.where(missing, np.nan, a)


def to_1km(arr, name, alg="bilinear"):
    """Resample to the 1 km project grid and cut to Tigray."""
    h, w = arr.shape
    src = gdal.GetDriverByName("MEM").Create("", w, h, 1, gdal.GDT_Float32)
    src.SetGeoTransform((B["west"], B["cell"], 0, B["north"], 0, -B["cell"]))
    src.SetProjection('EPSG:4326')
    src.GetRasterBand(1).SetNoDataValue(NODATA)
    src.GetRasterBand(1).WriteArray(arr.astype("float32"))
    x, y = P.GRID["origin"]
    r = P.GRID["scale"]
    box = (x, y - r * P.GRID["height"], x + r * P.GRID["width"], y)
    mid = gdal.Warp("", src, format="MEM", dstSRS=P.GRID["crs"], outputBounds=box, xRes=r, yRes=r,
                    resampleAlg=alg, dstNodata=NODATA)
    out = gdal.Warp(os.path.join(ROOT, "data/ee", name), mid, outputBounds=box, xRes=r, yRes=r,
                    cutlineDSName=os.path.join(ROOT, "data/tigray_gaul2015.geojson"),
                    dstNodata=NODATA, creationOptions=["COMPRESS=DEFLATE"])
    return out.ReadAsArray()


def main():
    eto = daily_eto()
    res = np.array([season(load(y), eto) for y in M["years"]])
    onset, end, last = res[:, 0], res[:, 1], res[:, 2]
    ok = onset >= 0
    np.savez_compressed(os.path.join(ROOT, "data/raw/chirps/season.npz"),
                        onset=onset, end=end, last=last, eto=eto)
    rains = np.where(ok, end - onset, 0)  # a failed season counts as 0 days
    lgp = np.where(ok, last - onset, 0)
    pct = M["reliable_percentile"]

    maps = {
        "rains_mean.tif": rains.mean(axis=0), "lgp_mean.tif": lgp.mean(axis=0),
        f"lgp_p{pct}.tif": np.percentile(lgp, pct, axis=0),
        "season_failed_pct.tif": 100 * (~ok).mean(axis=0),
    }
    no_data = np.isnan(load(M["years"][0])[0]) | np.isnan(eto).any(axis=0)
    maps = {n: to_1km(np.where(no_data, NODATA, a), n) for n, a in maps.items()}

    crop = gdal.Open(os.path.join(ROOT, "data/qgis/crop_pct.tif")).ReadAsArray()
    inside = maps["lgp_mean.tif"] != NODATA
    assert (inside == (crop != NODATA)).all(), "season maps and base layers cover different cells"
    farmed = inside & (crop >= 100 * P.CROPLAND["min_fraction"])
    limits = M["maturity_d"]
    names = [f"below_{limits[0]}d_km2"] + [f"from_{x}d_km2" for x in limits]
    rows = [("area", "statistic", "mean_days", *names)]
    for area, m in (("Tigray", inside), ("farmed cells", farmed)):
        for n in ("rains_mean.tif", "lgp_mean.tif", f"lgp_p{pct}.tif"):
            v = maps[n][m]
            rows.append((area, n[:-4], round(float(v.mean())),
                         *np.bincount(np.digitize(v, limits), minlength=len(names)).tolist()))
    with open(os.path.join(ROOT, "outputs/tables/lgp_summary.csv"), "w", newline="") as f:
        csv.writer(f).writerows(rows)
    for r in rows:
        print(("{:<14}{:<12}{:>10}" + "{:>16}" * len(names)).format(*r))
    print("mean share of failed seasons, farmed cells: %.1f %%" % maps["season_failed_pct.tif"][farmed].mean())


if __name__ == "__main__":
    main()
