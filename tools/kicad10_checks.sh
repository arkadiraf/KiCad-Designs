#!/bin/bash
# ERC + DRC (with schematic parity) + normalised pad-net parity + drone stack mating, for every board, in KiCad 10.
# Needs tools/setup_kicad10.sh. Reports: /opt/kicad10/rootfs/work/out/<board>.{erc,drc}.json, netlists, schematic PDFs.
set -e
cat > /tmp/k10checks.sh <<'IN'
cd /work/KiCad-Designs; mkdir -p /work/out
for p in Pico_Alvik_Adapter/Pico_Alvik_Adapter PicoBalancer/PicoBalancer Drone_1S_Pico2W/FC/Drone_1S_FC \
         Drone_1S_Pico2W/Frame/Drone_1S_Frame Drone_1S_Pico2W/QwiicDeck/Drone_1S_QwiicDeck; do
  n=$(basename $p)
  kicad-cli sch erc --severity-all --format json -o /work/out/$n.erc.json $p.kicad_sch >/dev/null 2>&1
  kicad-cli pcb drc --severity-all --schematic-parity --format json -o /work/out/$n.drc.json $p.kicad_pcb >/dev/null 2>&1
  kicad-cli sch export netlist -o /work/out/$n.net $p.kicad_sch >/dev/null 2>&1
  kicad-cli sch export pdf -o /work/out/$n.sch.pdf $p.kicad_sch >/dev/null 2>&1
done
python3 - <<'PY'
import json, glob, collections
for f in sorted(glob.glob('/work/out/*.erc.json')):
    c = collections.Counter((v['severity'], v['type']) for s in json.load(open(f))['sheets'] for v in s['violations'])
    print('ERC', f.split('/')[-1][:-9], dict(c) or 'clean')
for f in sorted(glob.glob('/work/out/*.drc.json')):
    d = json.load(open(f))
    c = collections.Counter((v['severity'], v['type']) for k in ('violations', 'unconnected_items') for v in d.get(k, []))
    print('DRC', f.split('/')[-1][:-9], dict(c) or 'clean', '| parity warnings (mostly cosmetic):', len(d.get('schematic_parity', [])))
PY
python3 /work/KiCad-Designs/tools/kicad10_parity.py 2>&1 | grep -v Debug
python3 /work/KiCad-Designs/tools/kicad10_mating.py 2>&1 | grep -v Debug
IN
cp /tmp/k10checks.sh /opt/kicad10/rootfs/tmp/k10checks.sh
kicad10 bash /tmp/k10checks.sh
