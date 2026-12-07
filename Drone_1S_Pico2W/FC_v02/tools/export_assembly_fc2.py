#!/usr/bin/env python3
"""FC v02 assembly files for an assembly service / pick-and-place (run with the KiCad 10 python: kicad10 python3 ...).

    python3 export_assembly_fc2.py [out_dir]       (default: ../../fabrication/fc_v02)

Writes:
  Drone_1S_FC_v02_BOM.csv  grouped BOM: value, designators, quantity, footprint, side, process, role (fc2_design.BOM)
  Drone_1S_FC_v02_CPL.csv  placement (component placement list): designator, value, package, centre X / Y in mm from
                           the board's lower-left corner (edge bounding box, X right / Y up, seen from the top),
                           rotation (KiCad convention, degrees CCW seen from the top; bottom parts as KiCad writes them),
                           layer. SMD parts only; U1 (castellated Pico, hand-soldered) and J1 / J2 (THT) are hand
                           work and are listed in the BOM as "hand".
Check the rotations in the assembler's preview: services differ in their zero orientation (e.g. JLCPCB corrects
LGA / SOT parts per package).
"""
import csv
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fc2_design import BOM, DNP          # noqa: E402

P = "Drone_1S_FC_v02"
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "fabrication", "fc_v02")
b = pcbnew.LoadBoard(os.path.join(HERE, "..", P + ".kicad_pcb"))
bb = b.GetBoardEdgesBoundingBox()
X0, Y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetBottom())
# manufacturer / MPN per value: v01 parts (../../tools/parts.py FC_PARTS) and the v02 notes; "suggested" = pick, confirm
MPN = {
    "Raspberry Pi Pico 2 W": "Raspberry Pi SC1633", "BMI088": "Bosch BMI088", "BMP581": "Bosch BMP581",
    "TMF8829-1A": "ams OSRAM TMF8829-1A (Digi-Key 4991-TMF8829-1AOLGA18LFT&RDPCT-ND)",
    "PMW3901MB-TXQT": "PixArt PMW3901MB-TXQT + lens LN03-ZSZ (LCSC C43496881)",
    "TLV70218DBV": "TI TLV70218DBVR", "Wurth 62001011121": "Wurth 62001011121",
    "1uH": "TDK MLZ1608N1R0LT000", "100nF 16V": "Murata GRM188R71H104KA93D", "4.7uF 10V": "Murata GRM188R61A475KAAJD",
    "1uF 10V X7R": "Murata GRM188R71A105KA61D (suggested)", "1uF 10V": "Murata GRM188R71A105KA61D (suggested)",
    "2.2uF 10V X7R": "Murata GRM188R71A225KE15D (suggested)", "10uF 10V": "Murata GRM21BR61A106KE19L (suggested)",
    "10k": "Yageo RC0603FR-0710KL", "100": "Yageo RC0603FR-07100RL", "1k": "Yageo RC0603FR-071KL",
    "100k": "Yageo RC0603FR-07100KL",
}
HAND = {"U1": "hand: castellated edge, iron (or reflow on top with the top stencil)", "J1": "hand: THT", "J2": "hand: THT"}

role = {}
for refs, val, sym, fp, r in BOM:
    for ref in refs.split():
        role[ref] = (val, fp.split(":")[-1], r)

parts = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    if ref not in role or ref in DNP:
        continue
    p = fp.GetPosition()
    parts.append(dict(ref=ref, val=role[ref][0], pkg=role[ref][1], role=role[ref][2],
                      side="bottom" if fp.IsFlipped() else "top",
                      x=pcbnew.ToMM(p.x) - X0, y=Y0 - pcbnew.ToMM(p.y), rot=fp.GetOrientationDegrees() % 360))
missing = set(role) - {q["ref"] for q in parts} - DNP
assert not missing, f"BOM parts not on the board: {missing}"
assert all(q["val"] in MPN for q in parts), {q["val"] for q in parts} - set(MPN)


def key(r):
    return (r.rstrip("0123456789"), int(r[len(r.rstrip("0123456789")):] or 0))


os.makedirs(OUT, exist_ok=True)
groups = {}
for q in parts:
    proc = HAND.get(q["ref"], "SMT reflow")
    groups.setdefault((q["val"], q["pkg"], q["side"], proc), []).append(q)
with open(os.path.join(OUT, f"{P}_BOM.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Quantity", "Footprint", "Manufacturer / MPN", "Side", "Process", "Role"])
    for (val, pkg, side, proc), qs in sorted(groups.items(), key=lambda kv: key(min((q["ref"] for q in kv[1]), key=key))):
        refs = sorted((q["ref"] for q in qs), key=key)
        roles = " | ".join(dict.fromkeys(f"{q['ref']}: {q['role']}" if len(qs) > 1 else q["role"]
                                         for q in sorted(qs, key=lambda q: key(q["ref"]))))
        w.writerow([val, ",".join(refs), len(refs), pkg, MPN.get(val, ""), side, proc, roles])
n = 0
with open(os.path.join(OUT, f"{P}_CPL.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Rotation", "Layer"])
    for q in sorted(parts, key=lambda q: key(q["ref"])):
        if q["ref"] in HAND:
            continue
        w.writerow([q["ref"], q["val"], q["pkg"], f"{q['x']:.3f}", f"{q['y']:.3f}", f"{q['rot']:.1f}", q["side"]])
        n += 1
print(f"BOM {len(groups)} lines, {len(parts)} parts; CPL {n} SMD parts; board {bb.GetWidth() / 1e6:.2f} x {bb.GetHeight() / 1e6:.2f} mm")
