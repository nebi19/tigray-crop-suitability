"""05_future_data: inputs for the 2041-2060 scenarios.

Run:  .venv/bin/python gee/05_future_data.py
Writes (finished files are skipped):
  data/raw/cmip6/temp_<model>_<scenario>.tif  20-year monthly means of the mean, minimum and
      maximum temperature (K), 12 bands each, on the NEX-GDDP-CMIP6 grid
  data/raw/cmip6/rain_<model>_<scenario>_<year>.tif  daily rain (mm), two years from <year>.
      Daily, because the dataset has some impossible days that must be handled first
  data/raw/era5_hourly/<year>_<month>.tif  hourly temperature (K x 100) of every winter month,
      so that chill hours can be recounted here for any change in temperature
"""
import os
from concurrent.futures import ThreadPoolExecutor

import ee

from common import ROOT, P, init, pixels

RAW = os.path.join(ROOT, "data", "raw")
F = P.FUTURE


def save(path, img, box):
    data = pixels(img, box)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    print(f"  {os.path.relpath(path, RAW)}: {len(data) / 1e6:.1f} MB", flush=True)


def model_days(model, scenario, first, last):
    return (ee.ImageCollection(P.DATA["cmip6"]).filter(ee.Filter.eq("model", model))
            .filter(ee.Filter.eq("scenario", scenario)).filterDate(f"{first}-01-01", f"{last + 1}-01-01"))


def temperature(job):
    path = os.path.join(RAW, "cmip6", "temp_{}_{}.tif".format(*job))
    if os.path.exists(path):
        return
    days = model_days(*job)
    bands = [days.select(v).filter(ee.Filter.calendarRange(m, m, "month")).mean()
             for v in ("tas", "tasmin", "tasmax") for m in range(1, 13)]
    save(path, ee.ImageCollection(bands).toBands().toFloat().unmask(-9999), P.CMIP6_BOX)


def rain(job):
    model, scenario, first = job
    path = os.path.join(RAW, "cmip6", f"rain_{model}_{scenario}_{first}.tif")
    if os.path.exists(path):
        return
    days = model_days(model, scenario, first, first + 1).select("pr").sort("system:time_start")
    save(path, days.toBands().multiply(86400).toFloat().unmask(-9999), P.CMIP6_BOX)  # kg/m2/s -> mm


def winter_month(job):
    year, month = job
    path = os.path.join(RAW, "era5_hourly", f"{year}_{month:02d}.tif")
    if os.path.exists(path):
        return
    shift = -P.APPLE["utc_offset_h"]  # months in local time
    start = ee.Date.fromYMD(year, month, 1).advance(shift, "hour")
    end = ee.Date.fromYMD(year, month, 1).advance(1, "month").advance(shift, "hour")
    hours = (ee.ImageCollection(P.DATA["era5_hourly"]).select("temperature_2m")
             .filterDate(start, end).sort("system:time_start"))
    save(path, hours.toBands().multiply(100).round().unmask(-1).toInt32().toInt16(), P.ERA5_BOX)


def main():
    init()
    for d in ("cmip6", "era5_hourly"):
        os.makedirs(os.path.join(RAW, d), exist_ok=True)
    periods = [F["reference"]] + [(s, *y) for s, y in F["scenarios"].items()]
    models = [(m, *p) for m in F["models"] for p in periods]
    months = [(w - (m > 10), m) for w in P.APPLE["winters"] for m in (11, 12, 1, 2)]
    blocks = [(m, s, y) for m, s, first, last in models for y in range(first, last + 1, 2)]
    with ThreadPoolExecutor(5) as a, ThreadPoolExecutor(5) as b:
        jobs = ([a.submit(temperature, j) for j in models] + [a.submit(rain, j) for j in blocks]
                + [b.submit(winter_month, j) for j in months])
        for j in jobs:
            j.result()


if __name__ == "__main__":
    main()
