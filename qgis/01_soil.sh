#!/usr/bin/env bash
# SoilGrids 2.0 topsoil (0–30 cm) on the 1 km UTM 37N grid. Reads ISRIC's public VRTs
# over HTTP (/vsicurl/), so only the Tigray area is transferred. Run from anywhere.
set -euo pipefail
cd "$(dirname "$0")/../data"
mkdir -p raw/soil
EXTENT="173000 1327000 718000 1661000"   # same box as the slope layer (whole km)

# 1. Mean of the 250 m cells in each 1 km cell, per property and depth
for p in phh2o clay sand soc; do for d in 0-5cm 5-15cm 15-30cm; do
  gdalwarp -q -overwrite -t_srs EPSG:32637 -tr 1000 1000 -tap -te $EXTENT -r average \
    -ot Float32 -dstnodata -9999 -co COMPRESS=DEFLATE \
    /vsicurl/https://files.isric.org/soilgrids/latest/data/$p/${p}_${d}_mean.vrt \
    raw/soil/${p}_${d}_1km.tif
done; done

# 2. 0–30 cm mean weighted by layer thickness (5, 10, 15 cm), then /10:
#    pH×10 -> pH, clay/sand g/kg -> %, SOC dg/kg -> g/kg
for x in "phh2o ph" "clay clay_pct" "sand sand_pct" "soc soc_gkg"; do set -- $x
  gdal_calc.py --quiet --overwrite \
    -A raw/soil/${1}_0-5cm_1km.tif -B raw/soil/${1}_5-15cm_1km.tif -C raw/soil/${1}_15-30cm_1km.tif \
    --calc="(5*A + 10*B + 15*C) / 30 / 10" --type=Float32 --NoDataValue=-9999 \
    --co=COMPRESS=DEFLATE --outfile=raw/soil/${2}_1km_unclipped.tif
done

# 3. Clip to Tigray (needs data/tigray_gaul2015.geojson from gee/01_preprocess.py)
if [ -f tigray_gaul2015.geojson ]; then
  mkdir -p qgis
  for n in ph clay_pct sand_pct soc_gkg; do
    gdalwarp -q -overwrite -cutline tigray_gaul2015.geojson -crop_to_cutline \
      -tr 1000 1000 -tap -co COMPRESS=DEFLATE raw/soil/${n}_1km_unclipped.tif qgis/$n.tif
  done
  echo "wrote data/qgis/{ph,clay_pct,sand_pct,soc_gkg}.tif"
fi
