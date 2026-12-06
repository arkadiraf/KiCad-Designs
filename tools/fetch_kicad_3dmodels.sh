#!/bin/bash
# Fetch the stock KiCad 3D models the boards use into the KiCad 10 rootfs (${KICAD10_3DMODEL_DIR} = /usr/share/kicad/3dmodels).
# The rootfs has no kicad-packages3D; only these files are needed for the renders. Usage: tools/fetch_kicad_3dmodels.sh
set -e
R=${KICAD10_ROOTFS:-/opt/kicad10/rootfs}
D=$R/usr/share/kicad/3dmodels
URL=https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master
for m in Capacitor_SMD.3dshapes/C_0603_1608Metric Capacitor_SMD.3dshapes/C_0805_2012Metric \
         Resistor_SMD.3dshapes/R_0603_1608Metric Inductor_SMD.3dshapes/L_0603_1608Metric \
         Package_TO_SOT_SMD.3dshapes/SOT-23-5 Button_Switch_SMD.3dshapes/SW_SPST_B3U-1000P-B \
         Connector_PinHeader_2.00mm.3dshapes/PinHeader_1x10_P2.00mm_Vertical \
         Connector_PinSocket_2.54mm.3dshapes/PinSocket_1x20_P2.54mm_Vertical \
         Package_DFN_QFN.3dshapes/UQFN-12-1EP_2x2mm_P0.4mm_EP1.1x1.1mm Package_SON.3dshapes/Diodes_PowerDI3333-8 \
         Package_TO_SOT_SMD.3dshapes/SOT-23; do   # last four: PicoBalancer (6 Dec)
  mkdir -p "$D/$(dirname $m)"
  [ -s "$D/$m.step" ] || curl -sSf --retry 3 -o "$D/$m.step" "$URL/$m.step"
  echo "$m.step $(stat -c %s "$D/$m.step")"
done
