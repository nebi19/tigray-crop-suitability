#!/usr/bin/env python3
"""Suitability of Tigray for maize and apple, current climate, 1 km.

Every factor gets a score from 0 to 1 (SCORES in config/params.py; sources in
docs/crop_limits.md). Two ways of combining them:
  limit  the lowest score decides (FAO limiting-factor approach)
  ahp    weighted mean, weights from pairwise comparison (AHP)

Run after steps 01-03 and gee/04_climate_means.py, with the system Python:
  python3 qgis/04_suitability.py
Writes data/ee/suitability/ (scores, classes 1=S1 2=S2 3=S3 4=N on farmed cells, main limit)
and outputs/tables/suitability_current.csv and ahp_weights.csv.
"""
import csv
import os
import sys

import numpy as np
from osgeo import gdal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import params as P  # noqa: E402

gdal.UseExceptions()
gdal.PushErrorHandler("CPLQuietErrorHandler")  # harmless TIFF tag warnings
NODATA = -9999
OUT = os.path.join(ROOT, "data", "ee", "suitability")
TABLES = os.path.join(ROOT, "outputs", "tables")
CLASS_NAMES = ["S1", "S2", "S3", "N"]


def read(rel, band=1):
    ds = gdal.Open(os.path.join(ROOT, rel))
    a = ds.GetRasterBand(band).ReadAsArray().astype(float)
    return np.where(a == NODATA, np.nan, a)


def to_1km(rel):
    """All bands of a latitude/longitude climate file, bilinear on the 1 km grid."""
    src = gdal.Open(os.path.join(ROOT, rel))
    a = src.ReadAsArray()
    a = np.where(np.isfinite(a) & (a > -9000), a, NODATA)
    mem = gdal.GetDriverByName("MEM").Create("", src.RasterXSize, src.RasterYSize, len(a), gdal.GDT_Float32)
    mem.SetGeoTransform(src.GetGeoTransform())
    mem.SetProjection("EPSG:4326")
    for i, layer in enumerate(a, 1):
        mem.GetRasterBand(i).SetNoDataValue(NODATA)
        mem.GetRasterBand(i).WriteArray(layer)
    x, y = P.GRID["origin"]
    r = P.GRID["scale"]
    out = gdal.Warp("", mem, format="MEM", dstSRS=P.GRID["crs"], xRes=r, yRes=r, resampleAlg="bilinear",
                    outputBounds=(x, y - r * P.GRID["height"], x + r * P.GRID["width"], y)).ReadAsArray()
    return np.where(out == NODATA, np.nan, out)


def months(a, key):
    first, last = P.SEASON_MONTHS[key]
    return a[first - 1:last]


def texture(clay, sand):
    """USDA texture class names from clay and sand (%)."""
    silt = 100 - clay - sand
    rules = [  # the first rule that fits decides
        ("sand", silt + 1.5 * clay < 15),
        ("loamy sand", (silt + 1.5 * clay >= 15) & (silt + 2 * clay < 30)),
        ("sandy loam", ((clay >= 7) & (clay < 20) & (sand > 52) & (silt + 2 * clay >= 30))
         | ((clay < 7) & (silt < 50) & (silt + 2 * clay >= 30))),
        ("loam", (clay >= 7) & (clay < 27) & (silt >= 28) & (silt < 50) & (sand <= 52)),
        ("silt loam", ((silt >= 50) & (clay >= 12) & (clay < 27)) | ((silt >= 50) & (silt < 80) & (clay < 12))),
        ("silt", (silt >= 80) & (clay < 12)),
        ("sandy clay loam", (clay >= 20) & (clay < 35) & (silt < 28) & (sand > 45)),
        ("clay loam", (clay >= 27) & (clay < 40) & (sand > 20) & (sand <= 45)),
        ("silty clay loam", (clay >= 27) & (clay < 40) & (sand <= 20)),
        ("sandy clay", (clay >= 35) & (sand > 45)),
        ("silty clay", (clay >= 40) & (silt >= 40)),
        ("clay", clay >= 40),
    ]
    return np.select([c for _, c in rules], [n for n, _ in rules], default="")


def score(rule, value):
    if isinstance(rule, dict):
        out = np.full(value.shape, np.nan)
        for name, s in rule.items():
            out[value == name] = s
        return out
    x, y = zip(*rule)
    return np.interp(value, x, y)  # keeps missing values missing


def ahp_weights(upper):
    """Weights and consistency ratio (Saaty) from the upper triangle of comparisons."""
    n = len(upper) + 1
    m = np.eye(n)
    for i, row in enumerate(upper):
        for j, v in enumerate(row, i + 1):
            m[i, j], m[j, i] = v, 1 / v
    val, vec = np.linalg.eig(m)
    k = val.real.argmax()
    w = np.abs(vec[:, k].real)
    random_index = {3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24, 7: 1.32}[n]
    return w / w.sum(), (val[k].real - n) / (n - 1) / random_index


def classify(s):
    """1 = S1, 2 = S2, 3 = S3, 4 = N."""
    c = P.CLASSES
    return np.select([s >= c["S1"], s >= c["S2"], s >= c["S3"]], [1, 2, 3], 4)


def current_values():
    """Factor values per crop on the 1 km grid."""
    rain = to_1km("data/raw/chirps_monthly.tif")
    temp = to_1km("data/raw/era5_tmean_monthly.tif") + read("data/ee/climate_base.tif", 3)
    soil = {
        "slope": read("data/qgis/slope_pct.tif"),
        "texture": texture(read("data/qgis/clay_pct.tif"), read("data/qgis/sand_pct.tif")),
        "ph": read("data/qgis/ph.tif"),
    }
    return {
        "maize": {"season": read(f"data/ee/lgp_p{P.MAIZE['reliable_percentile']}.tif"),
                  "rain": months(rain, "maize_rain").sum(axis=0),
                  "temp": months(temp, "maize_temp").mean(axis=0), **soil},
        "apple": {"chill": read("data/ee/chill_mean.tif"), "rain": rain.sum(axis=0),
                  "temp": months(temp, "apple_temp").mean(axis=0), **soil},
    }


def suitability(crop, values):
    """Factor scores, limiting-factor score and AHP score."""
    s = np.stack([score(rule, values[f]) for f, rule in P.SCORES[crop].items()])
    w, _ = ahp_weights(P.AHP[crop])
    return s, s.min(axis=0), np.tensordot(w, s, axes=1)


def write(name, arr):
    ds = gdal.GetDriverByName("GTiff").Create(
        os.path.join(OUT, name), P.GRID["width"], P.GRID["height"], 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
    x, y = P.GRID["origin"]
    ds.SetGeoTransform((x, P.GRID["scale"], 0, y, 0, -P.GRID["scale"]))
    ds.SetProjection(P.GRID["crs"])
    ds.GetRasterBand(1).SetNoDataValue(NODATA)
    ds.GetRasterBand(1).WriteArray(np.where(np.isnan(arr), NODATA, arr))


def main():
    os.makedirs(OUT, exist_ok=True)
    farmed = read("data/qgis/crop_pct.tif") >= 100 * P.CROPLAND["min_fraction"]
    rows = [("crop", "method", *[c + "_km2" for c in CLASS_NAMES], "no_data_km2")]
    weights = [("crop", "factor", "weight", "consistency_ratio")]
    for crop, values in current_values().items():
        factors = list(P.SCORES[crop])
        w, cr = ahp_weights(P.AHP[crop])
        assert cr < 0.1, f"{crop}: AHP comparisons are not consistent ({cr:.2f})"
        weights += [(crop, f, round(x, 3), round(cr, 3)) for f, x in zip(factors, w)]
        s, limit, ahp = suitability(crop, values)
        ok = farmed & np.isfinite(limit)
        for method, total in (("limit", limit), ("ahp", ahp)):
            write(f"{crop}_{method}_score.tif", total)
            cls = np.where(ok, classify(total), np.nan)
            write(f"{crop}_{method}_class.tif", cls)
            rows.append((crop, method, *[int((cls == k).sum()) for k in (1, 2, 3, 4)], int((farmed & ~ok).sum())))
        worst = np.where(ok, np.where(np.isnan(s), 9, s).argmin(axis=0) + 1, np.nan)
        write(f"{crop}_main_limit.tif", worst)  # 1 = first factor in SCORES, and so on
        print(f"\n{crop}: AHP consistency ratio {cr:.3f}")
        for i, f in enumerate(factors):
            print(f"  {f:<8} weight {w[i]:.2f}  mean score {s[i][ok].mean():.2f}  "
                  f"class N {100 * (s[i][ok] < P.CLASSES['S3']).mean():5.1f} %  "
                  f"lowest score {100 * (worst[ok] == i + 1).mean():5.1f} %"
                  + ("" if f == "texture" else f"  mean value {values[f][ok].mean():8.1f}"))
    for name, table in (("suitability_current.csv", rows), ("ahp_weights.csv", weights)):
        with open(os.path.join(TABLES, name), "w", newline="") as f:
            csv.writer(f).writerows(table)
    print()
    for r in rows:
        print(("{:<8}{:<8}" + "{:>10}" * 4 + "{:>13}").format(*r))


if __name__ == "__main__":
    main()
