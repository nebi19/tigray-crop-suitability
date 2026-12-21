#!/usr/bin/env python3
"""Pack the result maps into docs/data.js for the web map (docs/index.html).

Every 1 km cell of Tigray gets a number. The page draws the map from a Web Mercator grid of
these cell numbers, so colours, popup and area table all use the same original cell values.

Run after steps 04 and 05, with the system Python:  python3 qgis/08_web_data.py
"""
import base64
import importlib
import json
import os
import subprocess
import sys

import numpy as np
from osgeo import gdal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
su = importlib.import_module("04_suitability")
P = su.P
PIXEL = 500  # Web Mercator metres per map pixel


def pack(a, dtype):
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode()


def main():
    inside = np.isfinite(su.read("data/ee/chill_mean.tif"))
    n = int(inside.sum())
    assert n < 65535
    g = P.GRID
    index = np.zeros(inside.shape, "int32")
    index[inside] = np.arange(1, n + 1)
    mem = gdal.GetDriverByName("MEM").Create("", g["width"], g["height"], 1, gdal.GDT_Int32)
    mem.SetGeoTransform((g["origin"][0], g["scale"], 0, g["origin"][1], 0, -g["scale"]))
    mem.SetProjection(g["crs"])
    mem.GetRasterBand(1).WriteArray(index)
    web = gdal.Warp("", mem, format="MEM", dstSRS="EPSG:3857", xRes=PIXEL, yRes=PIXEL,
                    targetAlignedPixels=True, resampleAlg="near", errorThreshold=0)
    grid, t = web.ReadAsArray(), web.GetGeoTransform()
    step = np.diff(grid.ravel(), prepend=0) % 65536  # differences compress much better

    layers = {}

    def add(name, a, factor=1, dtype="uint16", missing=65535):
        v = a[inside] * factor
        layers[name] = {"type": dtype, "factor": factor, "data": pack(np.where(np.isfinite(v), np.round(v), missing), dtype)}

    places = {"today": "data/ee/suitability", **{s: f"data/ee/future/{s}" for s in P.FUTURE["scenarios"]}}
    for period, folder in places.items():
        for crop in P.SCORES:
            for method in ("limit", "ahp"):
                add(f"{crop}_{method}_{period}", su.read(f"{folder}/{crop}_{method}_class.tif"), 1, "uint8", 0)
        now = period == "today"
        add(f"chill_{period}", su.read("data/ee/chill_mean.tif" if now else f"{folder}/chill_mean.tif"), 10)
        add(f"season_{period}", su.read("data/ee/lgp_p20.tif" if now else f"{folder}/lgp_p20.tif"))
    values = su.current_values()
    for crop in P.SCORES:
        add(f"{crop}_worst", su.read(f"data/ee/suitability/{crop}_main_limit.tif"), 1, "uint8", 0)
    add("rain_season", values["maize"]["rain"])
    add("rain_year", values["apple"]["rain"])
    add("elevation", su.read("data/ee/climate_base.tif", 1))
    add("slope", values["maize"]["slope"], 10)
    add("ph", values["maize"]["ph"], 10)
    names = sorted(set(values["maize"]["texture"][inside]))
    add("texture", np.vectorize(names.index, otypes=[float])(np.where(inside, values["maize"]["texture"], names[0])), 1, "uint8", 0)

    border = json.loads(subprocess.run(
        ["ogr2ogr", "-f", "GeoJSON", "/vsistdout/", os.path.join(su.ROOT, "data/tigray_gaul2015.geojson"),
         "-simplify", "0.002", "-lco", "COORDINATE_PRECISION=4", "-select", ""],
        check=True, capture_output=True, text=True).stdout)
    data = {"cells": n, "width": web.RasterXSize, "height": web.RasterYSize, "west": t[0], "north": t[3],
            "pixel": PIXEL, "grid": pack(step, "uint16"), "layers": layers, "textures": names,
            "factors": {c: list(P.SCORES[c]) for c in P.SCORES}, "chillLimits": P.APPLE["chill_classes_h"],
            "seasonLimits": P.MAIZE["maturity_d"], "border": border["features"][0]["geometry"]}
    path = os.path.join(su.ROOT, "docs", "data.js")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Made by qgis/08_web_data.py\nwindow.CROP_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"{n} cells, map {web.RasterXSize} x {web.RasterYSize}, {len(layers)} layers, {os.path.getsize(path) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
