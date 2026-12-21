#!/usr/bin/env bash
# Tigray polygon from FAO GAUL 2015 level 1 (FAO's public WFS, no login).
set -euo pipefail
cd "$(dirname "$0")/../data"
curl -sfS -G "https://data.apps.fao.org/map/gsrv/gsrv1/gaul/wfs" \
  --data-urlencode "service=WFS" --data-urlencode "version=2.0.0" \
  --data-urlencode "request=GetFeature" --data-urlencode "typeNames=gaul:g2015_2014_1" \
  --data-urlencode "outputFormat=application/json" --data-urlencode "srsName=EPSG:4326" \
  --data-urlencode "CQL_FILTER=adm0_name='Ethiopia' AND adm1_name='Tigray'" \
  -o tigray_gaul2015.geojson
