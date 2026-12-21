#!/usr/bin/env python3
"""How much do the results depend on our own choices? (current climate, farmed cells)

  one weight   each AHP weight changed by -20 % and +20 %, the others rescaled to sum to 1
  all weights  1,000 random sets, every weight changed by up to 20 % at the same time
  cropland     a cell counts as farmed from 5, 10 or 20 % cropland instead of only 10 %

Run after step 04, with the system Python:  python3 qgis/06_sensitivity.py
Writes outputs/tables/sensitivity.csv and data/ee/suitability/<crop>_ahp_stable_pct.tif
(% of the 1,000 random sets that give the same class as the main map).
"""
import csv
import importlib
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
su = importlib.import_module("04_suitability")
P, S = su.P, su.P.SENSITIVITY


def main():
    rng = np.random.default_rng(S["seed"])
    crop_pct = su.read("data/qgis/crop_pct.tif")
    rows = [("crop", "test", "S1_S2_km2", "S1_S2_change_pct", "same_class_pct")]
    for crop, values in su.current_values().items():
        s, limit, ahp = su.suitability(crop, values)
        ok = (crop_pct >= 100 * P.CROPLAND["min_fraction"]) & np.isfinite(limit)
        w, _ = su.ahp_weights(P.AHP[crop])
        f = s[:, ok]
        base = su.classify(ahp[ok])
        good0 = int((base <= 2).sum())
        rows.append((crop, "main map", good0, 0, 100))

        def result(weights):
            cls = su.classify((weights / weights.sum()) @ f)
            return cls, int((cls <= 2).sum())

        for i, name in enumerate(P.SCORES[crop]):
            for step in (-S["weight_change"], S["weight_change"]):
                x = w.copy()
                x[i] *= 1 + step
                x[np.arange(len(w)) != i] *= (1 - x[i]) / (1 - w[i])
                cls, good = result(x)
                rows.append((crop, f"{name} weight {step:+.0%}", good, round(100 * (good / good0 - 1), 1),
                             round(100 * (cls == base).mean(), 1)))
        same, goods, share = np.zeros(base.size), [], []
        for _ in range(S["runs"]):
            cls, good = result(w * rng.uniform(1 - S["weight_change"], 1 + S["weight_change"], len(w)))
            same += cls == base
            goods.append(good)
            share.append(100 * (cls == base).mean())
        for label, q in (("lowest 5 %", 5), ("median", 50), ("highest 5 %", 95)):
            g = np.percentile(goods, q)
            rows.append((crop, f"all weights random, {label}", round(g), round(100 * (g / good0 - 1), 1),
                         round(np.percentile(share, q), 1)))
        stable = np.full(ahp.shape, np.nan)
        stable[ok] = 100 * same / S["runs"]
        su.write(f"{crop}_ahp_stable_pct.tif", stable)
        print(f"{crop}: {100 * (stable[ok] >= 95).mean():.1f} % of farmed cells keep their class in 95 % of the runs")

        for method, total in (("ahp", ahp), ("limit", limit)):
            for m in S["cropland_fractions"]:
                a = (crop_pct >= 100 * m) & np.isfinite(limit)
                good = int((su.classify(total[a]) <= 2).sum())
                rows.append((crop, f"{method}, farmed from {m:.0%} cropland", good, "", f"{100 * good / a.sum():.1f} % of {a.sum()} km2"))
    with open(os.path.join(su.TABLES, "sensitivity.csv"), "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    for r in rows:
        print("{:<6} {:<36} {:>8} {:>8} {:>8}".format(*map(str, r)))


if __name__ == "__main__":
    main()
