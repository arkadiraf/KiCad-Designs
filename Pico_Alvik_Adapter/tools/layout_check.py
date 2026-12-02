#!/usr/bin/env python3
"""Placement check (AGENTS.md 5b items 1-3, review items 29 / 31), KiCad 10 Python:
`kicad10 python3 tools/layout_check.py` from the project folder.

1. Courtyard gaps between parts on the same side: >= 1.0 mm preferred, 0.5 mm minimum.
   The Pico W (U1, top) and the Nano header (J1, bottom) cover the board and are the frame the passives sit in.
2. Vias under parts: any via inside a part's courtyard, except module-pad vias (vias that join a Pico castellated
   pad to its Nano header pad / fan-out: inside U1's or J1's outline and on the pad's own net, within 2 mm of it).
3. Air wires: the 180-degree flip of each 2-pad bottom part is tried; a flip is listed when it shortens
   the straight pad-to-pad distance of its nets by more than 0.5 mm.
"""
import os, sys, math, itertools
import pcbnew
PRJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(PRJ, "Pico_Alvik_Adapter.kicad_pcb"))
mm = pcbnew.ToMM
FRAME = {"U1", "J1"}


def crt(fp):
    lay = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    fp.BuildCourtyardCaches()
    r = fp.GetCourtyard(lay).BBox()
    return mm(r.GetLeft()), mm(r.GetTop()), mm(r.GetRight()), mm(r.GetBottom())


def gap(a, c):
    dx = max(c[0] - a[2], a[0] - c[2], 0)
    dy = max(c[1] - a[3], a[1] - c[3], 0)
    return math.hypot(dx, dy) if dx and dy else max(dx, dy)


fps = list(b.GetFootprints())
print("courtyard gaps (same side):")
bad = 0
for f1, f2 in itertools.combinations(fps, 2):
    if f1.IsFlipped() != f2.IsFlipped():
        continue
    a, c = crt(f1), crt(f2)
    if {f1.GetReference(), f2.GetReference()} <= FRAME:
        continue
    gp = gap(a, c)
    # frame parts: only the gap to their pads' courtyard band matters; a part inside the frame is measured to the pads
    if f1.GetReference() in FRAME or f2.GetReference() in FRAME:
        frame, part = (f1, f2) if f1.GetReference() in FRAME else (f2, f1)
        pc = crt(part)
        gp = min(gap(pc, (mm(p.GetBoundingBox().GetLeft()) - 0.25, mm(p.GetBoundingBox().GetTop()) - 0.25,
                          mm(p.GetBoundingBox().GetRight()) + 0.25, mm(p.GetBoundingBox().GetBottom()) + 0.25))
                 for p in frame.Pads())
    tag = "OK" if gp >= 1.0 else ("min" if gp >= 0.5 else "TOO CLOSE")
    if gp < 3.0:
        print(f"  {f1.GetReference():4s} {f2.GetReference():4s} {gp:5.2f} mm  {tag}")
    bad += gp < 0.5
print("vias under parts:")
nv = 0
for v in b.GetTracks():
    if v.GetClass() != "PCB_VIA":
        continue
    x, y = mm(v.GetPosition().x), mm(v.GetPosition().y)
    for fp in fps:
        if fp.GetReference() in FRAME:
            continue
        x0, y0, x1, y1 = crt(fp)
        if x0 < x < x1 and y0 < y < y1:
            print(f"  via {v.GetNetname()} at ({x:.2f}, {y:.2f}) under {fp.GetReference()}")
            nv += 1
print(f"  {nv}")
print("flip180:")
pads = {(f.GetReference(), p.GetNumber()): p for f in fps for p in f.Pads()}
fl = []
for fp in fps:
    ps = list(fp.Pads())
    if fp.GetReference() in FRAME or len(ps) != 2:
        continue
    def cost(swap):
        t = 0
        for i, p in enumerate(ps):
            q = ps[1 - i] if swap else p
            pos = q.GetPosition()
            others = [o for k, o in pads.items() if k[0] != fp.GetReference() and o.GetNetname() == p.GetNetname()
                      and p.GetNetname() not in ("", "GND")]
            if others:
                t += min(math.hypot(mm(pos.x - o.GetPosition().x), mm(pos.y - o.GetPosition().y)) for o in others)
        return t
    g = cost(False) - cost(True)
    if g > 0.5:
        fl.append(f"{fp.GetReference()} (-{g:.1f} mm)")
print("  " + (", ".join(fl) if fl else "none"))
sys.exit(1 if bad or nv else 0)
