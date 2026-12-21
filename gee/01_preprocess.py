"""01_preprocess (climate part): elevation and lapse-rate temperature downscaling.
Slope, soil and cropland are prepared by the scripts in qgis/ on the same 1 km grid.

Run:  .venv/bin/python gee/01_preprocess.py      (after qgis/00_boundary.sh)
Writes to data/ee/:
  climate_base.tif       bands: elevation (m), ERA5-Land cell elevation (m), correction (°C)
  temperature_check.tif  bands: one dawn hour, raw ERA5-Land (°C) and downscaled (°C)
"""
import os

import ee

from common import ROOT, P, build_base, download, downscale_t, init, tigray


def main():
    init()
    region = tigray()
    print("Tigray features (expect 1):", region.size().getInfo())
    base = build_base()

    # Check: one dry-season dawn hour, before and after downscaling
    t0 = ee.Date(P.CLIMATE["check_hour"])
    hour = ee.Image(
        ee.ImageCollection(P.DATA["era5_hourly"]).filterDate(t0, t0.advance(1, "hour")).first()
    )
    t_raw = hour.select("temperature_2m").subtract(273.15).rename("t_raw_c")
    t_down = downscale_t(hour, "temperature_2m", base).rename("t_down_c")
    check = ee.Image.cat([t_raw, t_down])

    out = os.path.join(ROOT, "data", "ee")
    download(base, os.path.join(out, "climate_base.tif"),
             ["elev_m", "elev_era5_m", "lapse_corr_c"])
    download(check, os.path.join(out, "temperature_check.tif"), ["t_raw_c", "t_down_c"])


if __name__ == "__main__":
    main()
