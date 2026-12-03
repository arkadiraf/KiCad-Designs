#!/usr/bin/env python3
"""FC v02 placement check (AGENTS.md 5b, review items 29 / 31), KiCad 10 python, after `gen_fc2.py geom`:
courtyard gaps per side (>= 1.0 mm preferred, 0.5 mm minimum; U1 the Pico on top is the frame), vias under parts,
and the 180-degree flip of each 2-pad part (listed when it shortens its pads' distance to their nets by > 0.5 mm)."""
import itertools
import math
import os
import sys
import pcbnew
PRJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(PRJ, "Drone_1S_FC_v02.kicad_pcb"))
mm = pcbnew.ToMM
SKIP = {"U1", "H1", "H2", "H3", "H4"}


def crt(fp):
    fp.BuildCourtyardCaches()
    r = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
    return mm(r.GetLeft()), mm(r.GetTop()), mm(r.GetRight()), mm(r.GetBottom())


def gap(a, c):
    dx = max(c[0] - a[2], a[0] - c[2], 0)
    dy = max(c[1] - a[3], a[1] - c[3], 0)
    return math.hypot(dx, dy) if dx and dy else max(dx, dy)


fps = [f for f in b.GetFootprints() if f.GetReference() not in SKIP]
bad = 0
print("courtyard gaps < 1.0 mm (same side):")
for f1, f2 in itertools.combinations(fps, 2):
    if f1.IsFlipped() != f2.IsFlipped():
        continue
    g = gap(crt(f1), crt(f2))
    if g < 1.0:
        print(f"  {f1.GetReference():4s} {f2.GetReference():4s} {g:5.2f} mm  {'min' if g >= 0.5 else 'TOO CLOSE'}")
        bad += g < 0.5
nv = 0
for v in b.GetTracks():
    if v.GetClass() == "PCB_VIA":
        x, y = mm(v.GetPosition().x), mm(v.GetPosition().y)
        for fp in fps:
            x0, y0, x1, y1 = crt(fp)
            if x0 < x < x1 and y0 < y < y1 and fp.GetReference() not in ("U2", "U3"):   # Bosch escapes: tented, own net
                print(f"  via {v.GetNetname()} under {fp.GetReference()}")
                nv += 1
print(f"vias under parts: {nv}")
pads = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads()]
fl = []
for fp in fps:
    ps = list(fp.Pads())
    if len(ps) != 2:
        continue

    def cost(swap):
        t = 0
        for i, p in enumerate(ps):
            pos = (ps[1 - i] if swap else p).GetPosition()
            o = [q for r, q in pads if r != fp.GetReference() and q.GetNetname() == p.GetNetname() and p.GetNetname() not in ("", "GND")]
            if o:
                t += min(math.hypot(mm(pos.x - q.GetPosition().x), mm(pos.y - q.GetPosition().y)) for q in o)
        return t
    g = cost(False) - cost(True)
    if g > 0.5:
        fl.append(f"{fp.GetReference()} (-{g:.1f} mm)")
print("flip180:", ", ".join(fl) or "none")
sys.exit(1 if bad or nv else 0)
