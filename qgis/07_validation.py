#!/usr/bin/env python3
"""Compare maize suitability with where maize was seen by satellite in 2021 (ESA WorldCereal).

If the maps are useful, farmland with a better score should have a larger share of maize.
Suitability is not the same as planting: farmers also choose by food habits, price and risk.

The satellite map itself is checked with 262 farm plots visited in August 2022
(Ghebreyohannes et al. 2022, doi 10.1594/PANGAEA.951344), saved with
  curl -L 'https://doi.pangaea.de/10.1594/PANGAEA.951344?format=textfile' \
       -o data/raw/validation/plots_2022.tab

Run after gee/06_worldcereal.py, with the system Python:  python3 qgis/07_validation.py
Writes outputs/tables/validation_maize.csv and validation_maize_correlation.csv
"""
import csv
import importlib
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
su = importlib.import_module("04_suitability")
P = su.P


def ranks(x):
    """Ranks with ties averaged."""
    _, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - (n - 1) / 2)[inv]


def spearman(a, b):
    return float(np.corrcoef(ranks(a), ranks(b))[0, 1])


def blocks(a, ok, n=10):
    """Mean of the valid cells in blocks of n x n km (at least 10 valid cells)."""
    h, w = (s // n * n for s in a.shape)
    cut = lambda x: x[:h, :w].reshape(h // n, n, w // n, n).sum(axis=(1, 3))  # noqa: E731
    count = cut(ok.astype(float))
    return np.where(count >= 10, cut(np.where(ok, a, 0)) / np.maximum(count, 1), np.nan)


def plots(maize, cropland):
    """Maize among the visited plots, and in the satellite map in the same 1 km cells."""
    with open(os.path.join(su.ROOT, "data/raw/validation/plots_2022.tab"), encoding="utf-8") as f:
        lines = f.read().split("*/\n")[1].splitlines()
    table = [dict(zip(lines[0].split("\t"), x.split("\t"))) for x in lines[1:]]
    crop = [r["Crop (Crop type)"] for r in table]
    planted = [c for c in crop if not c.startswith("Fallow")]
    x0, y0 = P.GRID["origin"]
    cells = {(int((y0 - float(r["UTM north [m]"])) // 1000), int((float(r["UTM east [m]"]) - x0) // 1000)) for r in table}
    i, j = map(list, zip(*cells))
    print(f"\nplots visited: {len(crop)}, with a crop {len(planted)}, maize {planted.count('Maize')}; satellite map in "
          f"the same {len(cells)} cells: {100 * maize[i, j].sum() / cropland[i, j].sum():.0f} % of cropland is maize")


def main():
    maize, cropland = su.read("data/ee/worldcereal.tif", 1), su.read("data/ee/worldcereal.tif", 2)
    least = 100 * P.CROPLAND["min_fraction"]
    values = su.current_values()["maize"]
    s, limit, ahp = su.suitability("maize", values)
    farmed = (su.read("data/qgis/crop_pct.tif") >= least) & np.isfinite(limit)
    ok = farmed & (cropland >= least)
    share = np.where(ok, 100 * maize / np.maximum(cropland, 1e-6), np.nan)
    print(f"farmed cells {farmed.sum()}, also cropland in WorldCereal {ok.sum()}; "
          f"maize is {100 * maize[ok].sum() / cropland[ok].sum():.1f} % of that cropland")

    rows = [("method", "class", "cells_km2", "cropland_ha", "maize_ha", "maize_pct_of_cropland")]
    for method, total in (("limit", limit), ("ahp", ahp)):
        cls = su.classify(total)
        for k, name in enumerate(su.CLASS_NAMES, 1):
            m = ok & (cls == k)
            c, z = cropland[m].sum(), maize[m].sum()  # % of 100 ha = ha
            rows.append((method, name, int(m.sum()), round(c), round(z), round(100 * z / c, 1) if c else ""))
    tests = {"limit score": limit, "ahp score": ahp}
    tests |= {f"{f} score": s[i] for i, f in enumerate(P.SCORES["maize"])}
    tests |= {f: values[f] for f in ("season", "rain", "temp", "slope", "ph")}
    big = blocks(share, ok)
    corr = [("compared_with_maize_share", "spearman_1km", "spearman_10km")]
    for name, a in tests.items():
        b = blocks(a, ok)
        g = np.isfinite(b) & np.isfinite(big)
        corr.append((name, round(spearman(a[ok], share[ok]), 2), round(spearman(b[g], big[g]), 2)))
    print(f"10 km blocks used: {g.sum()}")
    for name, table in (("validation_maize.csv", rows), ("validation_maize_correlation.csv", corr)):
        with open(os.path.join(su.TABLES, name), "w", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(table)
        for r in table:
            print(" | ".join(map(str, r)))
    plots(maize, cropland)


if __name__ == "__main__":
    main()
