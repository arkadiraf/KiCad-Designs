#!/usr/bin/env python3
"""Frame placement check (review decisions 29 / 31, 4 Dec): port of layout_check_fc.py (AGENTS.md 5b,
PLACEMENT_GUIDELINES 2-4). KiCad 10 python, on the board written by `gen_pcb.py frame geom` (air wires ignore every
track / via / zone; GND and BAT are planes).

1. Air wires: minimum spanning tree per signal net, pad to pad (GND goes to the In1 plane; 3V3 is routed); total per net; 180-degree
   flip of every free 2-pad part kept when the board total drops > 0.5 mm (--opt prints the flips).
2. Spacing between the KiCad library courtyards, per side: 1.0 mm preferred, 0.5 mm minimum (SPACING_OK: agreed
   exceptions), 2.0 mm round special ICs (pin pitch <= 0.65 mm) for parts outside the IC's circuit (no shared non-GND net).
3. Alignment round special ICs: each side's decoupling caps share one orientation; every cluster part lines up (centre x
   or y within 0.05 mm) with another cluster part, a pin or the IC centre.
4. Vias under parts (courtyard less 0.25 mm): none, except EXEMPT (datasheet-asked) entries.
"""
import itertools
import math
import os
import sys
import pcbnew

PRJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(PRJ, "Frame", "Drone_1S_Frame.kicad_pcb"))
mm = pcbnew.ToMM
FIXED = {"BT1", "J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J10", "SW1", "TH1"}     # mechanical / connector positions
PLANE = {"GND", "BAT", ""}
EXEMPT = {("U1", "GND"),     # BQ25606 exposed pad: thermal vias (datasheet layout)
          ("U7", "GND"), ("U7", "PGND"),   # TPS61235P: datasheet layout vias
          ("J10", "GND"), ("J10", "VBUS"),  # USB-C: datasheet / GCT layout vias
          ("J10", "CHG_DP"), ("J10", "CHG_DM"),   # USB D+ / D- hand escape between the USB-C rows
          ("BT1", "GND"), ("BT1", "BAT")}  # cell tabs: current vias in the pads
ALIGN_OK = {"L1", "C6", "C7"}   # BQ25606 SW / REGN / BTST: placed on the hand copper areas and pin stubs (gen_pcb FRAME_AREAS)
TURN_OK = {"R7",   # STAT LED resistor: in line with D1 (LED row), not a decoupling cap
           "L2",   # boost inductor: SW pad toward U7 SW pin (datasheet layout)
           "L1"}   # charger inductor: SW pad beside the SW pins 19 / 20 (BQ25606 Fig. 12-2)
SPACING_OK = {("J10", "SW1")}   # both fixed on the rear tab (user): USB-C opening and the switch knob at the edge
PREF, MINGAP, SPECIAL_GAP, TOL = 1.0, 0.5, 2.0, 0.05


def P(v):
    return mm(v.x), mm(v.y)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PARKED = []
fps = {f.GetReference(): f for f in b.GetFootprints() if f.GetReference() not in PARKED}
pads = [(f.GetReference(), p) for f in fps.values() for p in f.Pads()]


# ---- 1. air wires ----------------------------------------------------------------------------------------------
def net_pts(over=None):
    pts = {}
    for r, p in pads:
        n = p.GetNetname()
        if n in PLANE:
            continue
        x, y = P(p.GetPosition())
        if over and r in over:
            cx, cy = P(fps[r].GetPosition())
            x, y = 2 * cx - x, 2 * cy - y               # 180-degree flip about the part centre
        pts.setdefault(n, []).append((x, y))
    return pts


def mst(ps):
    if len(ps) < 2:
        return 0.0
    done, rest, tot = [ps[0]], ps[1:], 0.0
    while rest:
        d, i = min((min(math.dist(q, a) for a in done), i) for i, q in enumerate(rest))
        tot += d
        done.append(rest.pop(i))
    return tot


def board_len(over=None):
    return sum(mst(v) for v in net_pts(over).values())


base = board_len()
print(f"air wires: {base:.1f} mm")
flips = set()
NO_FLIP = {"R11", "R13"}    # turned, their GND pads have no via spot clear of the parts (gen_pcb FRAME_FLIP note); gain only 0.5 mm
cands = [r for r, f in fps.items() if r not in FIXED and r not in NO_FLIP and len(list(f.Pads())) == 2]
while True:
    best = None
    for r in cands:
        trial = flips ^ {r}
        g = board_len(flips) - board_len(trial)
        if g > 0.5 and (best is None or g > best[1]):
            best = (r, g)
    if not best:
        break
    flips ^= {best[0]}
    print(f"  flip {best[0]}: -{best[1]:.1f} mm")
print("flip180:", ", ".join(sorted(flips)) or "none")
longest = sorted(((mst(v), n) for n, v in net_pts().items()), reverse=True)[:8]
print("longest nets:", ", ".join(f"{n} {l:.1f}" for l, n in longest))

# ---- 2. spacing ------------------------------------------------------------------------------------------------
cbb, cpoly, nets_of, side, special = {}, {}, {}, {}, set()
for r, f in fps.items():
    f.BuildCourtyardCaches()
    cy = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    if cy.OutlineCount():
        bb = cy.BBox()
        cbb[r] = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
        ol = cy.Outline(0)
        cpoly[r] = [(mm(ol.CPoint(i).x), mm(ol.CPoint(i).y)) for i in range(ol.PointCount())]
    side[r] = f.IsFlipped()
    nets_of[r] = {p.GetNetname() for p in f.Pads()} - {"GND", ""}
    pp = [P(p.GetPosition()) for p in f.Pads() if p.GetNumber()]
    if r[0] == "U" and len(pp) >= 6 and r not in FIXED and min(math.dist(a, c) for a, c in itertools.combinations(pp, 2)) <= 0.66:
        special.add(r)


def _segd(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _inside(p, poly):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            c = not c
    return c


def cgap(r1, r2):
    """Gap between the true courtyard outlines (rotated parts: not their bounding boxes); 0 when they overlap."""
    A, B = cpoly[r1], cpoly[r2]
    if any(_inside(p, B) for p in A) or any(_inside(p, A) for p in B):
        return 0.0
    ea, eb = list(zip(A, A[1:] + A[:1])), list(zip(B, B[1:] + B[:1]))
    return min(min(_segd(p, *e) for p in A for e in eb), min(_segd(p, *e) for p in B for e in ea))


under, near_ic, between = [], [], []
for r1, r2 in itertools.combinations(sorted(cbb), 2):
    if side[r1] != side[r2] or any(r.startswith("H") for r in (r1, r2)) or (r1, r2) in SPACING_OK or (r2, r1) in SPACING_OK:
        continue
    if "BT1" in (r1, r2):                                  # the cell covers the top: no hand-assembly gap to it
        continue
    g = cgap(r1, r2)
    own = nets_of[r1] & nets_of[r2]
    if (r1 in special or r2 in special) and not own and g < SPECIAL_GAP - 0.01:
        near_ic.append(f"{r1}-{r2} {g:.2f}")
    elif g < MINGAP - 0.01:
        under.append(f"{r1}-{r2} {g:.2f}")
    elif g < PREF - 0.01:
        between.append(f"{r1}-{r2} {g:.2f}")
print(f"spacing: special ICs {sorted(special)}; {len(under)} below {MINGAP}, {len(near_ic)} unrelated within "
      f"{SPECIAL_GAP} of a special IC, {len(between)} between {MINGAP} and {PREF}")
for s in under:
    print("  < 0.5: " + s)
for s in near_ic:
    print("  near IC: " + s)
for s in between:
    print("  < 1.0: " + s)


# ---- 3. alignment ----------------------------------------------------------------------------------------------
def cent(r):
    return P(fps[r].GetPosition())


def axis(r):
    pp = [P(p.GetPosition()) for p in fps[r].Pads()]
    return "H" if abs(pp[0][0] - pp[1][0]) > abs(pp[0][1] - pp[1][1]) else "V"


issues = []
for ic in sorted(special):
    if round(fps[ic].GetOrientationDegrees()) % 90:      # the motor-switch blocks sit along the 45 deg arms: no x / y rows
        print(f"alignment {ic}: along its arm ({fps[ic].GetOrientationDegrees():g} deg), not checked")
        continue
    cx, cy = cent(ic)
    refs = [cent(ic)] + [P(p.GetPosition()) for p in fps[ic].Pads()]
    cl = [r for r in cbb if r != ic and r[0] in "CRL" and len(list(fps[r].Pads())) == 2 and side[r] == side[ic]
          and nets_of[r] & nets_of[ic] and cgap(r, ic) <= 5.0
          and all(cgap(r, ic) <= cgap(r, o) for o in special if o != ic)]   # a part counts for its nearest special IC
    sides = {}
    for r in cl:
        x, y = cent(r)
        s = ("R" if x > cx else "L") if abs(x - cx) > abs(y - cy) else ("B" if y > cy else "T")
        sides.setdefault(s, []).append(r)
    rows = []
    for s, rs in sorted(sides.items()):
        dec = [r for r in rs if r[0] == "C" and "GND" in {p.GetNetname() for p in fps[r].Pads()}]
        want = max(("H", "V"), key=lambda a: sum(axis(r) == a for r in dec)) if dec else None
        for r in rs:
            if want and axis(r) != want and cgap(r, ic) <= 2.5 and r not in TURN_OK:
                rows.append(f"{r} turned against side {s} ({axis(r)}, caps {want})")
            if r not in ALIGN_OK and not any(abs(cent(r)[0] - q[0]) <= TOL or abs(cent(r)[1] - q[1]) <= TOL
                       for q in [cent(o) for o in cl if o != r] + refs):
                rows.append(f"{r} in no row / column with the cluster, a pin or the IC centre")
    print(f"alignment {ic}: {len(cl)} parts ({', '.join(f'{s}: {len(v)}' for s, v in sorted(sides.items()))}), {len(rows)} issues")
    for s in rows:
        print("  " + s)
    issues += rows

# ---- 4. vias under parts ---------------------------------------------------------------------------------------
bad = []
for t in b.GetTracks():
    if t.GetClass() != "PCB_VIA":
        continue
    x, y = P(t.GetPosition())
    for r, f in fps.items():
        if r not in cbb or r in ("BT1",) or r.startswith("H"):
            continue
        A = cpoly[r]                                   # courtyard less 0.25 mm, via radius 0.3: centre within 0.05 of it
        if _inside((x, y), A) or min(_segd((x, y), a, c) for a, c in zip(A, A[1:] + A[:1])) < 0.05:
            if (r, t.GetNetname()) not in EXEMPT:
                bad.append(f"{t.GetNetname()} via ({x - 150:.2f}, {100 - y:.2f}) under {r}")
print(f"vias under parts: {len(bad)}")
for s in bad:
    print("  " + s)
sys.exit(1 if under or near_ic or bad or flips else 0)
