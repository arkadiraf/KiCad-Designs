#!/bin/bash
# Pico2W_TestBoard fabrication outputs (KiCad 10 via tools/k10.sh's rootfs; template: Drone_1S_Pico2W/tools/export_fab_fc.sh).
# usage: bash export_fab.sh        (from Pico2W_TestBoard/tools, after: TB_ROUTES=... bash k10.sh python3 gen_pcb.py finish)
#
# OSH Park 4-layer (1.6 mm, 1 oz outer / 0.5 oz inner, ENIG): RS-274X Gerbers with Protel names
#   .GTL top copper, .G2L inner 1 (In1, GND plane), .G3L inner 2 (In2: BAT copper, signals, GND fill), .GBL bottom
#   .GTS / .GBS solder mask, .GTO / .GBO silkscreen, .GKO outline, .XLN Excellon drill (inch, PTH + NPTH merged).
#   Upload the zip (the .kicad_pcb is KiCad 10 format; OSH Park reads KiCad 9). Pours are filled by gen_pcb.py finish.
# Stencils: top (all SMD parts) and bottom (the 18650 holder's two SMD contacts), each with the outline.
set -e
P=Pico2W_TestBoard
HERE=$(cd "$(dirname "$0")/.." && pwd)
F=$HERE/fabrication
cat > /opt/kicad10/rootfs/tmp/tb_fab.sh <<IN
set -e
cd /work/KiCad-Designs/$P
T=/work/out/$P/fab; rm -rf \$T; mkdir -p \$T/g \$T/s \$T/docs
kicad-cli pcb drc --severity-error --schematic-parity -o \$T/drc.rpt $P.kicad_pcb >/dev/null 2>&1 || true
grep -m1 "Found" \$T/drc.rpt || true
kicad-cli pcb export gerbers --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts" \
    --no-x2 --no-netlist --subtract-soldermask --precision 6 -o \$T/g/ $P.kicad_pcb >/dev/null
kicad-cli pcb export drill --format excellon --excellon-units in --excellon-zeros-format decimal \
    --drill-origin absolute --excellon-oval-format alternate -o \$T/g/ $P.kicad_pcb >/dev/null
kicad-cli pcb export gerbers --layers "F.Paste,B.Paste,Edge.Cuts" --no-x2 --no-netlist --precision 6 -o \$T/s/ $P.kicad_pcb >/dev/null
kicad-cli pcb export pos --side both --format csv --units mm --exclude-dnp -o \$T/${P}_positions.csv $P.kicad_pcb >/dev/null
kicad-cli pcb export pdf --mode-single -l "F.Cu,F.Silkscreen,F.Mask,Edge.Cuts" -o \$T/docs/${P}_pcb_top.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single --mirror -l "B.Cu,B.Silkscreen,B.Mask,Edge.Cuts" -o \$T/docs/${P}_pcb_bottom.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "In1.Cu,Edge.Cuts" -o \$T/docs/${P}_pcb_in1.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "In2.Cu,Edge.Cuts" -o \$T/docs/${P}_pcb_in2.pdf $P.kicad_pcb >/dev/null 2>&1
ls \$T/g
IN
kicad10 bash /tmp/tb_fab.sh 2>&1 | grep -v "^Debug:"
T=/opt/kicad10/rootfs/work/out/$P/fab
O=$F/production_oshpark; ST=$F/stencil_top; SB=$F/stencil_bottom; D=$F/docs
rm -rf "$O" "$ST" "$SB" "$F/${P}_OSHPark.zip" "$F/${P}_stencil_top.zip" "$F/${P}_stencil_bottom.zip"
mkdir -p "$O" "$ST" "$SB" "$D"
mv "$T/g/$P-F_Cu.gtl" "$O/$P.GTL"; mv "$T/g/$P-In1_Cu.g1" "$O/$P.G2L"; mv "$T/g/$P-In2_Cu.g2" "$O/$P.G3L"
mv "$T/g/$P-B_Cu.gbl" "$O/$P.GBL"; mv "$T/g/$P-F_Mask.gts" "$O/$P.GTS"; mv "$T/g/$P-B_Mask.gbs" "$O/$P.GBS"
mv "$T/g/$P-F_Silkscreen.gto" "$O/$P.GTO"; mv "$T/g/$P-B_Silkscreen.gbo" "$O/$P.GBO"
mv "$T/g/$P-Edge_Cuts.gm1" "$O/$P.GKO"; mv "$T/g/$P.drl" "$O/$P.XLN"
cp "$T/s/$P-Edge_Cuts.gm1" "$ST/${P}_outline.GKO"; mv "$T/s/$P-Edge_Cuts.gm1" "$SB/${P}_outline.GKO"
mv "$T/s/$P-F_Paste.gtp" "$ST/${P}_stencil_top.GTP"; mv "$T/s/$P-B_Paste.gbp" "$SB/${P}_stencil_bottom.GBP"
mv "$T/${P}_positions.csv" "$F/"; cp "$T"/docs/*.pdf "$D/"; cp "$T/drc.rpt" "$F/${P}_drc.rpt"
for z in "$O:${P}_OSHPark" "$ST:${P}_stencil_top" "$SB:${P}_stencil_bottom"; do
  (cd "${z%%:*}" && zip -q -j "$F/${z##*:}.zip" *)
done
ls -la "$F"/*.zip
