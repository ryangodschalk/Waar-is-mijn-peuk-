#!/bin/bash
# Haalt verse gegevens op en vervangt site/data/shops.json alleen als de uitkomst klopt.
set -euo pipefail
A="$(cd "$(dirname "$0")/.." && pwd)"; T=$(mktemp -d); Q="$A/pipeline/query.overpassql"
python3 -c 'import pyarrow,shapely,opening_hours' 2>/dev/null || pip install -q pyarrow shapely numpy opening_hours_py
timeout 300 python3 "$A/pipeline/plekken.py" "$T/places.parquet" & P=$!
ok=0
for h in overpass.kumi.systems overpass-api.de; do
  curl -sS -f -m 270 -A 'tabak-kaart/1.0' --data-urlencode "data@$Q" "https://$h/api/interpreter" -o "$T/osm.json" && { ok=1; break; } || echo "$h mislukt"
done
if [ $ok = 0 ]; then # reserve: dagelijkse uitsnede van Geofabrik (ruim 1 GB)
  command -v osmium >/dev/null || { apt-get update -qq; apt-get install -y -qq osmium-tool >/dev/null; }
  curl -sS -f -L -m 900 https://download.geofabrik.de/europe/netherlands-latest.osm.pbf -o "$T/nl.pbf"
  osmium tags-filter "$T/nl.pbf" nwr/shop nwr/amenity=fuel nwr/railway=station -o "$T/f.pbf"
  osmium export "$T/f.pbf" -f geojsonseq -x print_record_separator=false -u type_id -o "$T/f.jsonl"
  python3 "$A/pipeline/geofabrik.py" "$T/f.jsonl" "$T/osm.json"; ok=1
fi
python3 "$A/pipeline/ketens.py" "$T/ketens.json"
wait $P; [ $ok = 1 ]
S="$A/pipeline/sites.json"; [ -f "$S" ] || echo '{}' > "$S"
python3 "$A/pipeline/shops.py" "$T/places.parquet" "$T/shops.json" "$T/osm.json" "$T/ketens.json" "$S" "$T/wensen.json"
timeout 1200 python3 "$A/pipeline/winkelsites.py" "$T/wensen.json" "$S" || echo "winkelsites niet bijgewerkt"
python3 "$A/pipeline/shops.py" "$T/places.parquet" "$T/shops.json" "$T/osm.json" "$T/ketens.json" "$S"
python3 - "$T/shops.json" "$A/site/data/shops.json" <<'P'
import json,sys
n,o=(json.load(open(f)) for f in sys.argv[1:]); m=lambda d:(len(d['shops']),sum(s[8]!='' for s in d['shops']))
print('oud',o['made'],m(o),'nieuw',n['made'],m(n))
if any(a<.85*b for a,b in zip(m(n),m(o))): sys.exit('STOP: meer dan 15% minder plekken of tijden, niet vervangen')
P
cp "$T/shops.json" "$A/site/data/shops.json"; rm -r "$T"; echo KLAAR
