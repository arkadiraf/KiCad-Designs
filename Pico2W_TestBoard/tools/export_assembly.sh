#!/bin/bash
# Two assembly PDFs (AGENTS.md 5a, docs/placement_guidelines): values / IC names, and reference designators (R1, R2 ...).
# They sit on different layers at the same spots: hand assembly (default, TB_ASSEMBLY=hand) has the values on the
# silkscreen and the designators on Fab; machine assembly (TB_ASSEMBLY=machine) the other way round. Each PDF: top page,
# bottom page (mirrored). Output: ../docs/Pico2W_TestBoard_assembly_values.pdf and ..._assembly_refs.pdf
set -e
P=Pico2W_TestBoard
A=${TB_ASSEMBLY:-hand}
if [ "$A" = machine ]; then VT=F.Fab; VB=B.Fab; RT=F.Silkscreen; RB=B.Silkscreen
else VT=F.Silkscreen; VB=B.Silkscreen; RT=F.Fab; RB=B.Fab; fi
cat > /opt/kicad10/rootfs/tmp/tb_asm.sh <<IN
cd /work/KiCad-Designs/$P; mkdir -p /work/out/$P
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,F.Mask,$VT" -o /work/out/$P/val_top.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single --mirror -l "Edge.Cuts,B.Mask,$VB" -o /work/out/$P/val_bot.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single -l "Edge.Cuts,F.Mask,$RT" -o /work/out/$P/ref_top.pdf $P.kicad_pcb >/dev/null 2>&1
kicad-cli pcb export pdf --mode-single --mirror -l "Edge.Cuts,B.Mask,$RB" -o /work/out/$P/ref_bot.pdf $P.kicad_pcb >/dev/null 2>&1
IN
kicad10 bash /tmp/tb_asm.sh >/dev/null 2>&1
O=/opt/kicad10/rootfs/work/out/$P
pdfunite $O/val_top.pdf $O/val_bot.pdf ../docs/${P}_assembly_values.pdf
pdfunite $O/ref_top.pdf $O/ref_bot.pdf ../docs/${P}_assembly_refs.pdf
echo "assembly PDFs ($A assembly): docs/${P}_assembly_values.pdf, docs/${P}_assembly_refs.pdf"
