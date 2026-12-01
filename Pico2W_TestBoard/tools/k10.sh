#!/bin/bash
# Run a command with KiCad 10 (tools/setup_kicad10.sh) from Pico2W_TestBoard/tools inside the rootfs copy of the repo,
# then copy the board's generated files back (the kicad10 wrapper never writes into the repo).
# usage: bash k10.sh python3 gen_pcb.py place
set -e
P=Pico2W_TestBoard
R=/opt/kicad10/rootfs/work/KiCad-Designs/$P
cat > /opt/kicad10/rootfs/tmp/tb_run.sh <<IN
cd /work/KiCad-Designs/$P/tools && env TB_FIXED="$TB_FIXED" TB_ROUTES="$TB_ROUTES" SILK_DEBUG="$SILK_DEBUG" TB_ASSEMBLY="${TB_ASSEMBLY:-hand}" TB_SILK_OFF="${TB_SILK_OFF:-0.05}" $*
IN
kicad10 bash /tmp/tb_run.sh 2>&1 | grep -v "^Debug:" || true
HERE=$(cd "$(dirname "$0")/.." && pwd)
cp -f "$R"/*.kicad_pcb "$R"/*.kicad_pro "$R"/*.kicad_dru "$HERE"/ 2>/dev/null || true
mkdir -p "$HERE/build" && cp -rf "$R"/build/. "$HERE/build/" 2>/dev/null || true
[ -d "$R/fabrication" ] && mkdir -p "$HERE/fabrication" && cp -rf "$R"/fabrication/. "$HERE/fabrication/" || true
[ -d "$R/docs" ] && cp -rf "$R"/docs/. "$HERE/docs/" || true
