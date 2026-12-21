"""02_chill_hours: apple chill hours per winter (Chill Hours model), 1 km.

Counts hours with 0 <= T <= 7.2 °C from 1 Nov to the end of February, using hourly
ERA5-Land temperature downscaled to 1 km (gee/common.py). Settings: APPLE in config/params.py.

Run:  .venv/bin/python gee/02_chill_hours.py [winter ...]
Writes data/ee/chill/chill_<year>.tif per winter. Finished winters are skipped,
so the script can be stopped and started again.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import ee

from common import ROOT, P, build_base, download, downscale_t, init

A = P.APPLE
OUT = os.path.join(ROOT, "data", "ee", "chill")


def winter_hours(year):
    """Hourly ERA5-Land images of the winter ending in `year`, in local time."""
    start = ee.Date(f"{year - 1}-11-01").advance(-A["utc_offset_h"], "hour")
    end = ee.Date(f"{year}-03-01").advance(-A["utc_offset_h"], "hour")
    return ee.ImageCollection(P.DATA["era5_hourly"]).filterDate(start, end)


def chill(year, base):
    def is_chill(img):
        t = downscale_t(img, "temperature_2m", base)
        return t.gte(A["chill_t_min_c"]).And(t.lte(A["chill_t_max_c"]))

    return winter_hours(year).map(is_chill).sum().rename("chill_h")


def run(year, base):
    path = os.path.join(OUT, f"chill_{year}.tif")
    if os.path.exists(path):
        return
    n = winter_hours(year).size().getInfo()
    expected = (121 if year % 4 == 0 else 120) * 24
    if n != expected:
        raise RuntimeError(f"winter {year}: {n} hours found, expected {expected}")
    t = time.time()
    download(chill(year, base), path, [f"chill_{year}"])
    print(f"  winter {year}: {n} hours, {time.time() - t:.0f} s", flush=True)


def main():
    init()
    years = [int(y) for y in sys.argv[1:]] or A["winters"]
    base = build_base()
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda y: run(y, base), years))


if __name__ == "__main__":
    main()
