"""03_rainfall: daily CHIRPS rainfall and mean temperature, for the maize growing season.

Run:  .venv/bin/python gee/03_rainfall.py
Writes data/raw/chirps/chirps_<year>.tif: one band per day, 1 May to 31 December (245 bands),
on CHIRPS' own 0.05° grid. Finished years are skipped. Also data/raw/era5_t_monthly.tif: mean
daily minimum (bands 1-8) and maximum (bands 9-16) temperature in °C, May to December, for ETo.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import ee

from common import ROOT, P, init, pixels

OUT = os.path.join(ROOT, "data", "raw", "chirps")
B = P.CHIRPS_BOX


def fetch_temperature():
    path = os.path.join(ROOT, "data", "raw", "era5_t_monthly.tif")
    if os.path.exists(path):
        return
    years = P.MAIZE["years"]
    daily = ee.ImageCollection(P.DATA["era5_daily"]).filterDate(f"{years[0]}-01-01", f"{years[-1] + 1}-01-01")
    bands = [daily.select(b).filter(ee.Filter.calendarRange(m, m, "month")).mean().subtract(273.15)
             for b in ("temperature_2m_min", "temperature_2m_max") for m in range(5, 13)]
    data = pixels(ee.ImageCollection(bands).toBands().toFloat(), P.ERA5_BOX)
    with open(path, "wb") as f:
        f.write(data)
    print("  temperature saved", flush=True)


def fetch(year):
    path = os.path.join(OUT, f"chirps_{year}.tif")
    if os.path.exists(path):
        return
    days = (ee.ImageCollection(P.DATA["chirps"]).select("precipitation")
            .filterDate(f"{year}-05-01", f"{year + 1}-01-01").sort("system:time_start"))
    n = days.size().getInfo()
    if n != 245:
        raise RuntimeError(f"{year}: {n} days found, expected 245")
    data = pixels(days.toBands().toFloat().unmask(-9999), B)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    print(f"  {year}: {len(data) / 1e6:.1f} MB", flush=True)


def main():
    init()
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        temperature = pool.submit(fetch_temperature)
        list(pool.map(fetch, P.MAIZE["years"]))
        temperature.result()


if __name__ == "__main__":
    main()
