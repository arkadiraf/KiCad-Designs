#!/bin/bash
# Schematic checks in KiCad 10 (tools/setup_kicad10.sh): netlist -> check_netlist.py, ERC, PDF + PNG previews.
# usage: bash check_sch.sh      (from Pico2W_TestBoard/tools)
set -e
P=Pico2W_TestBoard
OUT=/opt/kicad10/rootfs/work/out/$P
mkdir -p ../build
cat > /opt/kicad10/rootfs/tmp/tb_sch.sh <<IN
set -e
cd /work/KiCad-Designs/$P; mkdir -p /work/out/$P
kicad-cli sch export netlist -o /work/out/$P/net.net $P.kicad_sch >/dev/null
kicad-cli sch erc --severity-all --format json -o /work/out/$P/erc.json $P.kicad_sch >/dev/null || true
kicad-cli sch export pdf -o /work/out/$P/schematic.pdf $P.kicad_sch >/dev/null
IN
kicad10 bash /tmp/tb_sch.sh
cp $OUT/net.net $OUT/erc.json ../build/
mkdir -p ../docs && cp $OUT/schematic.pdf ../docs/${P}_Schematic.pdf
python3 check_netlist.py ../build/net.net
python3 - <<'PY'
import json, collections
d = json.load(open('../build/erc.json'))
c = collections.Counter((v['severity'], v['type']) for s in d['sheets'] for v in s['violations'])
print('ERC:', dict(c) or 'clean')
for s in d['sheets']:
    for v in s['violations']:
        print('  ', s['path'], v['severity'], v['type'], '|', v['description'], '|', '; '.join(i['description'] for i in v['items'])[:160])
PY
pdftoppm -r 60 -png ../docs/${P}_Schematic.pdf ../build/sch
# README / review previews, always from the current PDF (they went stale when made by hand)
pdftoppm -r 110 -png ../docs/${P}_Schematic.pdf ../build/schx && cp ../build/schx-1.png ../docs/schematic-1.png && cp ../build/schx-2.png ../docs/schematic-2.png
