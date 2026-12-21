"""04_climate_means: average monthly rainfall and temperature 2001-2024, for the suitability step.

Run:  .venv/bin/python gee/04_climate_means.py
Writes data/raw/chirps_monthly.tif (mm per month) and data/raw/era5_tmean_monthly.tif (°C),
one band per month from January to December, on each dataset's own grid.
"""
import os

import ee

from common import ROOT, P, init, pixels


def main():
    init()
    years = P.MAIZE["years"]
    start, end = f"{years[0]}-01-01", f"{years[-1] + 1}-01-01"
    month = lambda c, m: c.filterDate(start, end).filter(ee.Filter.calendarRange(m, m, "month"))  # noqa: E731
    rain = ee.ImageCollection(P.DATA["chirps"])
    temp = ee.ImageCollection(P.DATA["era5_daily"]).select("temperature_2m")
    out = {
        "chirps_monthly.tif": ([month(rain, m).sum().divide(len(years)) for m in range(1, 13)], P.CHIRPS_BOX),
        "era5_tmean_monthly.tif": ([month(temp, m).mean().subtract(273.15) for m in range(1, 13)], P.ERA5_BOX),
    }
    for name, (bands, box) in out.items():
        data = pixels(ee.ImageCollection(bands).toBands().toFloat().unmask(-9999), box)
        with open(os.path.join(ROOT, "data", "raw", name), "wb") as f:
            f.write(data)
        print("saved data/raw/" + name, flush=True)


if __name__ == "__main__":
    main()
