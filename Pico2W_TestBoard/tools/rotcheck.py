#!/usr/bin/env python3
"""Rotation check (KiCad 10 Python, `bash k10.sh python3 rotcheck.py`): for each part placed by gen_pcb.py itself, try
the four rotations and report the ones that shorten its airwires (to the nearest same-net pad; GND / BAT skipped,
they go to the planes) or remove crossings between them."""
import pcbnew, math, sys, itertools
sys.path.insert(0, '/work/KiCad-Designs/Pico2W_TestBoard/tools')
b = pcbnew.LoadBoard('/work/KiCad-Designs/Pico2W_TestBoard/Pico2W_TestBoard.kicad_pcb')
import gen_pcb as g
cands = [r for r in g.PLACE_TOP if r not in ("U3", "P1", "P2", "J2", "J3", "TH1", "TP1", "TP2")] + list(g.ESC_BOTTOM)
SKIP = {"GND", "BAT", ""}
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        q = p.GetPosition()
        pads.append((fp.GetReference(), p.GetNumber(), p.GetNetname(), pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)))
def inter(a, b2, c, d):
    def cr(o, p, q): return (p[0]-o[0])*(q[1]-o[1]) - (p[1]-o[1])*(q[0]-o[0])
    return cr(a,b2,c)*cr(a,b2,d) < 0 and cr(c,d,a)*cr(c,d,b2) < 0
res = []
for ref in cands:
    fp = b.FindFootprintByReference(ref)
    c = fp.GetPosition(); cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
    rot0 = fp.GetOrientationDegrees()
    mine = [(p.GetNumber(), p.GetNetname(), pcbnew.ToMM(p.GetPosition().x) - cx, pcbnew.ToMM(p.GetPosition().y) - cy)
            for p in fp.Pads() if p.GetNetname() not in SKIP]
    if not mine:
        continue
    def score(dr):
        a = math.radians(-dr)                         # KiCad: + rotation is CCW on screen (y down)
        lines, L = [], 0.0
        for n, net, dx, dy in mine:
            x = cx + dx * math.cos(a) - dy * math.sin(a); y = cy + dx * math.sin(a) + dy * math.cos(a)
            others = [(px, py) for r, pn, nn, px, py in pads if nn == net and r != ref]
            if not others:
                continue
            tx, ty = min(others, key=lambda o: math.hypot(o[0]-x, o[1]-y))
            L += math.hypot(tx - x, ty - y); lines.append(((x, y), (tx, ty)))
        X = sum(inter(*l1, *l2) for l1, l2 in itertools.combinations(lines, 2))
        return L, X
    base = score(0)
    best = min(((score(dr), dr) for dr in (0, 90, 180, 270)), key=lambda t: (t[0][1], t[0][0]))
    if best[1] != 0 and (best[0][1] < base[1] or best[0][0] < base[0] - 1.0):
        res.append((ref, rot0, best[1], base, best[0]))
for ref, r0, dr, (L0, X0), (L1, X1) in sorted(res, key=lambda t: -(t[3][0] - t[4][0])):
    print(f"{ref:5s} now {r0:6.0f}  turn {dr:3d}:  airwires {L0:6.1f} -> {L1:6.1f} mm, crossings {X0} -> {X1}")
print("checked", len(cands), "parts")
