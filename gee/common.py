"""Shared Earth Engine functions used by every step script."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import ee

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import params as P  # noqa: E402

BOUNDARY = os.path.join(ROOT, "data", "tigray_gaul2015.geojson")  # qgis/00_boundary.sh
NODATA = -9999
BLOCK = 100  # cells per side of one download request


def init():
    if P.PROJECT == "YOUR-PROJECT":
        sys.exit("Put your Cloud project ID in .ee_project, or set EE_PROJECT.")
    ee.Initialize(project=P.PROJECT)


def grid():
    """The fixed 1 km analysis grid."""
    return ee.Projection(P.GRID["crs"], P.GRID["crsTransform"])


def tigray():
    """Tigray polygon from GAUL 2015 level 1."""
    return (
        ee.FeatureCollection(P.DATA["gaul"])
        .filter(ee.Filter.eq("ADM0_NAME", P.REGION["country"]))
        .filter(ee.Filter.eq("ADM1_NAME", P.REGION["admin1"]))
    )


def to_grid(img, src_proj, max_px):
    """Area-weighted mean of a fine image onto the 1 km grid."""
    return (
        img.setDefaultProjection(src_proj)
        .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=max_px)
        .reproject(grid())
    )


def build_base():
    """The 1 km climate base: elevation and the lapse-rate correction.
    Slope, soil and cropland are prepared in QGIS on the same grid."""
    srtm = ee.Image(P.DATA["srtm"]).select("elevation")
    elev = to_grid(srtm, srtm.projection(), 4096).rename("elev_m")

    # Lapse-rate correction. The ERA5-Land cell elevation is our 1 km elevation
    # averaged onto ERA5 cells, then interpolated back bilinearly (the same way
    # temperatures are interpolated).
    era5_proj = (
        ee.Image(ee.ImageCollection(P.DATA["era5_hourly"]).first())
        .select("temperature_2m")
        .projection()
    )
    elev_era5 = (
        elev.reduceResolution(reducer=ee.Reducer.mean(), maxPixels=1024)
        .reproject(era5_proj)
        .resample("bilinear")
        .reproject(grid())
        .rename("elev_era5_m")
    )
    lapse_corr = (
        elev.subtract(elev_era5)
        .multiply(P.CLIMATE["lapse_rate_c_per_m"])
        .rename("lapse_corr_c")
    )

    return ee.Image.cat([elev, elev_era5, lapse_corr]).toFloat()


def downscale_t(img, band, base):
    """One ERA5-Land band (Kelvin) -> 1 km °C with the stored lapse correction.
    Works for hourly 'temperature_2m' and daily 'temperature_2m_min' / '_max'."""
    t_c = img.select(band).subtract(273.15).resample("bilinear")
    return ee.Image(
        t_c.add(base.select("lapse_corr_c"))
        .rename(f"{band}_c")
        .copyProperties(img, ["system:time_start"])
    )


def pixels(img, box):
    """An image on a dataset's own latitude/longitude grid, as GeoTIFF bytes."""
    return ee.data.computePixels({
        "expression": img,
        "fileFormat": "GEO_TIFF",
        "grid": {
            "dimensions": {"width": box["width"], "height": box["height"]},
            "affineTransform": {"scaleX": box["cell"], "shearX": 0, "translateX": box["west"],
                                "shearY": 0, "scaleY": -box["cell"], "translateY": box["north"]},
            "crsCode": "EPSG:4326",
        },
    })


def _fetch_block(img, col, row, folder, size):
    """One size x size piece of the project grid as a GeoTIFF file."""
    x0, y0 = P.GRID["origin"]
    r = P.GRID["scale"]
    data = ee.data.computePixels({
        "expression": img,
        "fileFormat": "GEO_TIFF",
        "grid": {
            "dimensions": {"width": min(size, P.GRID["width"] - col),
                           "height": min(size, P.GRID["height"] - row)},
            "affineTransform": {"scaleX": r, "shearX": 0, "translateX": x0 + col * r,
                                "shearY": 0, "scaleY": -r, "translateY": y0 - row * r},
            "crsCode": P.GRID["crs"],
        },
    })
    path = os.path.join(folder, f"{row}_{col}.tif")
    with open(path, "wb") as f:
        f.write(data)
    return path


def download(img, path, names, block=BLOCK):
    """Save an image as a GeoTIFF on the project grid, cut to Tigray.
    Fetched in blocks (Earth Engine limits the size of one request), then joined
    and clipped with the same boundary file and gdalwarp clip as the qgis/ scripts."""
    img = img.toFloat().unmask(NODATA)
    cells = [(c, r) for r in range(0, P.GRID["height"], block)
             for c in range(0, P.GRID["width"], block)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        with ThreadPoolExecutor(6) as pool:
            parts = list(pool.map(lambda cr: _fetch_block(img, *cr, tmp, block), cells))
        x, y = P.GRID["origin"]
        r = P.GRID["scale"]
        subprocess.run(
            ["gdalwarp", "-q", "-overwrite", "-cutline", BOUNDARY,
             "-te", str(x), str(y - r * P.GRID["height"]), str(x + r * P.GRID["width"]), str(y),
             "-tr", str(r), str(r), "-srcnodata", str(NODATA), "-dstnodata", str(NODATA),
             "-co", "COMPRESS=DEFLATE", *parts, os.path.join(tmp, "out.tif")],
            check=True, stderr=subprocess.DEVNULL,
        )
        shutil.move(os.path.join(tmp, "out.tif"), path)  # only complete files appear
    print(f"Saved {os.path.relpath(path, ROOT)}")
    info = json.loads(subprocess.run(
        ["gdalinfo", "-json", "-stats", "--config", "GDAL_PAM_ENABLED", "NO", path],
        check=True, capture_output=True, text=True).stdout)
    for name, b in zip(names, info["bands"]):
        print(f"  {name:<14} min {b['minimum']:9.2f}  mean {b['mean']:9.2f}  max {b['maximum']:9.2f}")
