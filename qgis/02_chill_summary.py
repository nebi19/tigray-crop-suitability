#!/usr/bin/env python3
"""Summarise the yearly chill-hour maps from gee/02_chill_hours.py.

Run with the system Python (it has GDAL and numpy):  python3 qgis/02_chill_summary.py
Writes to data/ee/: chill_mean.tif, chill_p20.tif (a "bad year"), chill_class.tif
(1 = too little, 2 = low-chill, 3 = medium-chill, 4 = high-chill cultivars; from the mean), and
outputs/tables/chill_summary.csv.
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
A = P.APPLE
NODATA = -9999


def read(rel):
    ds = gdal.Open(os.path.join(ROOT, rel))
    return ds, ds.GetRasterBand(1).ReadAsArray().astype("float32")


def write(name, arr, like):
    out = gdal.GetDriverByName("GTiff").Create(
        os.path.join(ROOT, "data", "ee", name), like.RasterXSize, like.RasterYSize, 1,
        gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
    out.SetGeoTransform(like.GetGeoTransform())
    out.SetProjection(like.GetProjection())
    out.GetRasterBand(1).SetNoDataValue(NODATA)
    out.GetRasterBand(1).WriteArray(arr)


maps = [read(f"data/ee/chill/chill_{y}.tif") for y in A["winters"]]  # fails if one is missing
ds = maps[0][0]
stack = np.stack([m[1] for m in maps])
inside = (stack != NODATA).all(axis=0)
assert ((stack != NODATA).any(axis=0) == inside).all(), "winters have different gaps"

LIMITS = A["chill_classes_h"]
lo = LIMITS[0]
pct = A["bad_year_percentile"]
mean = np.where(inside, stack.mean(axis=0), NODATA)
bad = np.where(inside, np.percentile(stack, pct, axis=0), NODATA)
cls = np.where(inside, 1 + np.digitize(mean, LIMITS), NODATA)
write("chill_mean.tif", mean, ds)
write(f"chill_p{pct}.tif", bad, ds)
write("chill_class.tif", cls, ds)

crop = read("data/qgis/crop_pct.tif")[1]
farmed = inside & (crop >= 100 * P.CROPLAND["min_fraction"])
names = [f"below_{lo}h_km2"] + [f"from_{x}h_km2" for x in LIMITS]
rows = [("area", "statistic", *names)]
for area, mask in (("Tigray", inside), ("farmed cells", farmed)):
    for stat, arr in (("mean", mean), (f"p{pct}", bad)):
        v = arr[mask]
        rows.append((area, stat, *np.bincount(np.digitize(v, LIMITS), minlength=len(names)).tolist()))
path = os.path.join(ROOT, "outputs", "tables", "chill_summary.csv")
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", newline="") as f:
    csv.writer(f).writerows(rows)

for r in rows:
    print(("{:<14}{:<11}" + "{:>17}" * len(names)).format(*r))
print("\nFarmed cells per winter: mean chill hours, cells with at least", lo, "h")
for y, layer in zip(A["winters"], stack):
    print(f"  {y}  {layer[farmed].mean():6.1f}  {(layer[farmed] >= lo).sum():6d}")
