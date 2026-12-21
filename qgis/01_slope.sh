#!/usr/bin/env bash
# Slope base layer: the same GDAL tools QGIS runs behind Raster → Projections → Warp
# and Raster → Analysis → Slope. Run from the repository root.
set -euo pipefail
cd "$(dirname "$0")/../data"
mkdir -p raw/terrain

# 15 SRTM 1″ tiles (N12–N14, E036–E040), public Mapzen/AWS "skadi" mirror of SRTM
for lat in 12 13 14; do for lon in 036 037 038 039 040; do
  t=N${lat}E${lon}
  [ -f raw/srtm/$t.hgt ] || { mkdir -p raw/srtm
    curl -sfS https://s3.amazonaws.com/elevation-tiles-prod/skadi/N${lat}/$t.hgt.gz | gunzip > raw/srtm/$t.hgt; }
done; done
gdalbuildvrt -q -overwrite raw/srtm/srtm_tigray.vrt raw/srtm/*.hgt

CO="-co COMPRESS=DEFLATE -co PREDICTOR=3 -co TILED=YES -co BIGTIFF=IF_SAFER"

# 1. DEM to UTM 37N at 30 m (slope needs metres, not degrees)
gdalwarp -q -overwrite -t_srs EPSG:32637 -tr 30 30 -tap -r bilinear -ot Float32 \
  -multi -wo NUM_THREADS=ALL_CPUS $CO raw/srtm/srtm_tigray.vrt raw/terrain/srtm_utm30.tif

# 2. Slope in percent at 30 m
gdaldem slope -q -p -compute_edges $CO raw/terrain/srtm_utm30.tif raw/terrain/slope_pct_30m.tif

# 3. Mean of the 30 m slopes in each 1 km cell, grid snapped to whole km (-tap)
gdalwarp -q -overwrite -tr 1000 1000 -tap -r average -ot Float32 -co COMPRESS=DEFLATE \
  raw/terrain/slope_pct_30m.tif raw/terrain/slope_pct_1km_unclipped.tif

# 4. Clip to Tigray (needs data/tigray_gaul2015.geojson from gee/01_preprocess.py)
if [ -f tigray_gaul2015.geojson ]; then
  mkdir -p qgis
  gdalwarp -q -overwrite -cutline tigray_gaul2015.geojson -crop_to_cutline \
    -tr 1000 1000 -tap -co COMPRESS=DEFLATE \
    raw/terrain/slope_pct_1km_unclipped.tif qgis/slope_pct.tif
  echo "wrote data/qgis/slope_pct.tif"
fi
