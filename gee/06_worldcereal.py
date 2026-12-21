"""06_worldcereal: maize seen by satellite in 2021 (ESA WorldCereal, 10 m), for validation.

Run:  .venv/bin/python gee/06_worldcereal.py
Writes data/ee/worldcereal.tif, bands: % of the 1 km cell that is maize (main season),
and % that is cropland in the same product.
"""
import os

import ee

from common import ROOT, P, download, init, tigray, to_grid


def main():
    init()
    maize = (ee.ImageCollection(P.DATA["worldcereal"]).filterBounds(tigray().geometry())
             .filter(ee.Filter.eq("product", "maize")).filter(ee.Filter.eq("season", "tc-maize-main"))
             .select("classification"))
    proj = maize.first().projection()
    img = maize.mosaic()
    bands = ee.Image.cat([img.unmask(0), img.mask().gt(0).multiply(100).unmask(0)])  # masked = not cropland
    download(to_grid(bands, proj, 65536), os.path.join(ROOT, "data", "ee", "worldcereal.tif"),
             ["maize_pct", "cropland_pct"], block=32)  # 10 m pixels: small blocks


if __name__ == "__main__":
    main()
