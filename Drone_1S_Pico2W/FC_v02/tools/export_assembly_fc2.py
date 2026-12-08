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
# per value: manufacturer, MPN, Digi-Key PN, note. Digi-Key numbers come from the other designs' BOMs
# (../../fabrication/BOM_DigiKey.csv: FC v01 / frame; ../../../Pico2W_TestBoard/fabrication/BOM_DigiKey.csv). "MISSING" =
# not in any design yet: look it up before ordering. Notes carry the source / caveats.
LCSC_PMW = "https://www.lcsc.com/product-detail/C43496881.html"
MPN = {
    "Raspberry Pi Pico 2 W": ("Raspberry Pi", "SC1633", "2648-SC1633CT-ND", "ordered from Mouser for v01"),
    "BMI088": ("Bosch Sensortec", "BMI088", "828-1082-1-ND", "as FC v01"),
    "BMP581": ("Bosch Sensortec", "BMP581", "828-BMP581CT-ND", "as FC v01 / test board"),
    "TMF8829-1A": ("ams OSRAM", "TMF8829-1A", "4991-TMF8829-1AOLGA18LFT&RDPCT-ND", "cut tape (user, 3 Dec)"),
    "PMW3901MB-TXQT": ("PixArt", "PMW3901MB-TXQT", "not at Digi-Key",
                       f"LCSC C43496881: {LCSC_PMW} . Lens LN03-ZSZ: confirm it ships with the COB, else MISSING source; "
                       "alternative PAW3903E1-TXQT + L214-ZSZ (EPS Global; 5-piece sample kit with lenses)"),
    "TLV70218DBV": ("Texas Instruments", "TLV70218DBVR", "296-37704-1-ND",
                    "cut tape (Digi-Reel 296-37704-6-ND); 26 weeks standard lead time (digikey.co.il, user 8 Dec)"),
    "Wurth 62001011121": ("Wurth Elektronik", "62001011121", "732-62001011121-ND", "as FC v01"),
    "1uH": ("TDK", "MLZ1608N1R0LT000", "445-6753-1-ND", "as FC v01"),
    "100nF 16V": ("Murata", "GRM188R71C104KA01D", "490-1532-1-ND", "100 nF 16 V X7R, as the test board (PN to confirm)"),
    "4.7uF 10V": ("Murata", "GRM188R61A475KAAJD", "490-14373-1-ND", "as FC v01 / test board (PN to confirm)"),
    "1uF 10V X7R": ("Taiyo Yuden", "UMK107AB7105KA-T", "587-3247-1-ND", "1 uF 50 V X7R 0603, as the test board (user 2 Dec)"),
    "1uF 10V": ("Taiyo Yuden", "UMK107AB7105KA-T", "587-3247-1-ND", "1 uF 50 V X7R 0603, as the test board (user 2 Dec)"),
    "2.2uF 10V X7R": ("Murata", "GRM188Z71E225KE43D", "490-GRM188Z71E225KE43DCT-ND",
                      "2.2 uF 25 V X7R 0603, cut tape (Digi-Reel 490-GRM188Z71E225KE43DDKR-ND); 17 weeks standard lead time "
                      "(digikey.co.il, user 8 Dec)"),
    "10uF 10V": ("Murata", "GRM21BR61E106KA73L", "490-5523-1-ND", "10 uF 25 V X5R 0805, as the frame (user, Nov 2026)"),
    "10k": ("Yageo", "RC0603FR-0710KL", "311-10.0KHRCT-ND", "as the test board (PN by pattern)"),
    "100": ("Yageo", "RC0603FR-07100RL", "311-100HRCT-ND", "as the test board (PN by pattern)"),
    "1k": ("Yageo", "RC0603FR-071KL", "311-1.00KHRCT-ND", "as the test board (PN by pattern)"),
    "100k": ("Yageo", "RC0603FR-07100KL", "311-100KHRCT-ND", "as the test board"),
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
    w.writerow(["Comment", "Designator", "Quantity", "Footprint", "Manufacturer", "MPN", "Digi-Key Part Number",
                "Source note", "Side", "Process", "Role"])
    for (val, pkg, side, proc), qs in sorted(groups.items(), key=lambda kv: key(min((q["ref"] for q in kv[1]), key=key))):
        refs = sorted((q["ref"] for q in qs), key=key)
        roles = " | ".join(dict.fromkeys(f"{q['ref']}: {q['role']}" if len(qs) > 1 else q["role"]
                                         for q in sorted(qs, key=lambda q: key(q["ref"]))))
        w.writerow([val, ",".join(refs), len(refs), pkg, *MPN[val], side, proc, roles])
n = 0
with open(os.path.join(OUT, f"{P}_CPL.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Rotation", "Layer"])
    for q in sorted(parts, key=lambda q: key(q["ref"])):
        if q["ref"] in HAND:
            continue
        w.writerow([q["ref"], q["val"], q["pkg"], f"{q['x']:.3f}", f"{q['y']:.3f}", f"{q['rot']:.1f}", q["side"]])
        n += 1
print("Digi-Key MISSING:", sorted({v[1] for v in MPN.values() if v[2] == "MISSING"}))
print(f"BOM {len(groups)} lines, {len(parts)} parts; CPL {n} SMD parts; board {bb.GetWidth() / 1e6:.2f} x {bb.GetHeight() / 1e6:.2f} mm")
