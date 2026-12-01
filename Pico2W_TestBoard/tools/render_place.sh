#!/bin/bash
# Placement / copper review images: top and bottom (mirrored) PDF plots -> ../build/*.png; air.png = top with the
# air wires (Eco1.User) from layout_check.py (run it first)
P=Pico2W_TestBoard
cat > /opt/kicad10/rootfs/tmp/tb_r.sh <<IN
cd /work/KiCad-Designs/$P; mkdir -p /work/out/$P
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,F.Cu,F.Fab,F.CrtYd,F.SilkS,User.Drawings" -o /work/out/$P/top.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single --mirror -l "Edge.Cuts,B.Cu,B.Fab,B.CrtYd,B.SilkS,User.Comments" -o /work/out/$P/bot.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,In1.Cu" -o /work/out/$P/in1.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,In2.Cu" -o /work/out/$P/in2.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,F.Cu,F.Fab,F.CrtYd,User.Drawings,User.Eco1" -o /work/out/$P/air.pdf build/airwires.kicad_pcb >/dev/null 2>&1
IN
kicad10 bash /tmp/tb_r.sh >/dev/null 2>&1
for s in top bot in1 in2 air; do pdftoppm -r ${1:-150} -png -singlefile /opt/kicad10/rootfs/work/out/$P/$s.pdf ../build/$s; done
python3 - <<'PY'
from PIL import Image, ImageOps
for s in ("top", "bot", "in1", "in2", "air"):
    im = Image.open(f"../build/{s}.png").convert("RGB")
    bb = ImageOps.invert(im).getbbox()
    im.crop((bb[0] - 20, bb[1] - 20, bb[2] + 20, bb[3] + 20)).save(f"../build/{s}.png")
PY
