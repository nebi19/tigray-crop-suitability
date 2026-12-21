#!/usr/bin/env bash
# Cropland share (%) per 1 km cell from ESA WorldCover 2021 v200 (10 m, class 40 = cropland).
# Same steps as QGIS: GDAL Raster calculator, then Clip/Warp with -r average.
set -euo pipefail
cd "$(dirname "$0")/../data"
mkdir -p raw/worldcover
EXTENT="173000 1327000 718000 1661000"   # same box as the slope layer (whole km)
WC=raw/worldcover

# 1. The two 3°×3° tiles covering Tigray, from ESA's public AWS bucket
for t in N12E036 N12E039; do
  f=$WC/ESA_WorldCover_10m_2021_v200_${t}_Map.tif
  [ -f "$f" ] || curl -sfS -C - --retry 5 -o "$f" \
    https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_${t}_Map.tif
done
gdalbuildvrt -q -overwrite $WC/worldcover.vrt $WC/ESA_WorldCover_10m_2021_v200_*_Map.tif

# 2. Cut to the work area (36–41°E, 12–15°N) and mark cropland: 100 = cropland, 0 = other
gdal_translate -q -of VRT -projwin 36 15 41 12 $WC/worldcover.vrt $WC/worldcover_box.vrt
gdal_calc.py --quiet --overwrite -A $WC/worldcover_box.vrt --calc="(A==40)*100" \
  --type=Byte --NoDataValue=255 --co=COMPRESS=DEFLATE --co=TILED=YES --co=BIGTIFF=IF_SAFER \
  --outfile=$WC/crop100_10m.tif

# 3. Mean of the 10 m cells in each 1 km cell = % of the cell that is cropland
gdalwarp -q -overwrite -t_srs EPSG:32637 -tr 1000 1000 -tap -te $EXTENT -r average \
  -ot Float32 -dstnodata -9999 -multi -wo NUM_THREADS=ALL_CPUS -co COMPRESS=DEFLATE \
  $WC/crop100_10m.tif $WC/crop_pct_1km_unclipped.tif

# 4. Clip to Tigray (needs data/tigray_gaul2015.geojson from gee/01_preprocess.py)
if [ -f tigray_gaul2015.geojson ]; then
  mkdir -p qgis
  gdalwarp -q -overwrite -cutline tigray_gaul2015.geojson -crop_to_cutline \
    -tr 1000 1000 -tap -co COMPRESS=DEFLATE $WC/crop_pct_1km_unclipped.tif qgis/crop_pct.tif
  echo "wrote data/qgis/crop_pct.tif"
fi
