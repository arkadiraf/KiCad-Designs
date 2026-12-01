#!/usr/bin/env python3
"""Placement check before routing (AGENTS.md 5b), KiCad 10 Python: `bash k10.sh python3 layout_check.py [--opt]`.

1. Air wires: per signal net, a minimum spanning tree between its pads, pad to pad. All tracks and vias on the
   board (generator stubs, hand routes, fan-out stubs, imported routes) are ignored, so a stub never shortens or
   hides a wire; the run lists the copper it ignored. GND / BAT go to the planes and are not drawn. Total
   length per net and for the board; the wires are drawn on Eco1.User in build/airwires.kicad_pcb (render_place.sh
   shows them).
2. Orientation (--opt): parts stay aligned to their neighbours, so only the 180 degree flip is tried (90 / 270 would
   break the rows). For every free part (not a connector, the module or a part whose copper is built round its pads:
   ZONE_BUILT) the flip is
   kept when it shortens the board's air wires by more than MIN_GAIN; repeated until nothing improves. The result
   goes to build/flips.json and is printed for gen_pcb.py.
3. Vias under parts: any via inside a part's pad / body envelope (courtyard less its margin), except thermal vias
   inside the part's own pad (exposed pad grid) and the cell holder's contact islands. Must be none.
"""
import pcbnew, math, sys, json, itertools
sys.path.insert(0, '/work/KiCad-Designs/Pico2W_TestBoard/tools')
ROOT = '/work/KiCad-Designs/Pico2W_TestBoard'
import gen_pcb as g
b = pcbnew.LoadBoard(f'{ROOT}/Pico2W_TestBoard.kicad_pcb')

PLANE = {"GND", "BAT", ""}
FREE = set(sys.argv[sys.argv.index("--free") + 1].split(",")) if "--free" in sys.argv else set()   # e.g. --free U3
FIXED = {"U3", "P1", "P2", "J1", "J2", "J3", "J4", "SW1", "BT1", "TH1", "TP1", "TP2", "M1"} - FREE
MIN_GAIN = 0.5
# vias under a part that its datasheet asks for (documented exceptions to "no via under a part"):
EXEMPT = {("J1", "CHG_DP"), ("J1", "CHG_DM"),       # USB-C: A6/B6, A7/B7 joined between the pad rows (USB4105 layout)
          ("U3", "GND")}                            # Pico underside GND test pads TP1 / SWD_GND: via under the pad
mm = pcbnew.ToMM


def P(v):
    return mm(v.x), mm(v.y)


# ---- connectivity: pads, tracks, vias, zone outlines -------------------------------------------------------------
pads = []                                            # [ref, number, net, x, y, bbox]
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append([fp.GetReference(), p.GetNumber(), p.GetNetname(), *P(p.GetPosition()),
                     (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))])
copper = []                                          # (net, [points]) tracks and vias: ignored for the air wires
ignored = {}
for t in b.GetTracks():
    ignored.setdefault(t.GetNetname(), [0, 0])[t.GetClass() == "PCB_VIA"] += 1
for t in []:
    if t.GetClass() == "PCB_VIA":
        copper.append((t.GetNetname(), [P(t.GetPosition())], mm(t.GetWidth(pcbnew.F_Cu)) / 2))
    else:
        copper.append((t.GetNetname(), [P(t.GetStart()), P(t.GetEnd())], mm(t.GetWidth()) / 2))
zones = []                                           # zones ignored too: pad to pad
# parts whose copper (zones, via fields, Kelvin geometry) the generator builds round fixed pad positions: not flipped
ZONE_BUILT = {"U8", "R28"}
hand = set(ZONE_BUILT)


def inbox(x, y, bb, m=0.0):
    return bb[0] - m <= x <= bb[2] + m and bb[1] - m <= y <= bb[3] + m


def groups(net, padpos):
    """Connected groups of one net: list of point lists. padpos: {(ref, num): (x, y)} for this net's pads."""
    items = [[xy] for xy in padpos.values()]
    keys = list(padpos)
    bbs = {k: next(q[5] for q in pads if (q[0], q[1]) == k) for k in keys}
    for n, pts, w in copper:
        if n == net:
            items.append(list(pts))
    par = list(range(len(items)))

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    # pad <-> copper: a copper point inside the (moved) pad; copper <-> copper: shared end point
    np_ = len(keys)
    for i, k in enumerate(keys):
        x, y = padpos[k]
        ox, oy = next((q[3], q[4]) for q in pads if (q[0], q[1]) == k)
        bb = [bbs[k][0] - ox + x, bbs[k][1] - oy + y, bbs[k][2] - ox + x, bbs[k][3] - oy + y]
        for j in range(np_, len(items)):
            if any(inbox(px, py, bb, 0.05) for px, py in items[j]):
                par[f(i)] = f(j)
    zone_of = {}
    for i, k in enumerate(keys):
        x, y = padpos[k]
        for zi, (zn, poly) in enumerate(zones):
            if zn == net and poly.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))):
                if zi in zone_of:
                    par[f(i)] = f(zone_of[zi])
                else:
                    zone_of[zi] = i
    for i in range(np_, len(items)):
        for j in range(i + 1, len(items)):
            if any(math.dist(a, c) < 0.05 for a in items[i] for c in items[j]):
                par[f(i)] = f(j)
    out = {}
    for i, it in enumerate(items):
        out.setdefault(f(i), []).extend(it)
    # copper-only groups (a stray stub) are kept: they still need joining
    return list(out.values())


def mst(gr):
    """Prim over groups; edge = closest point pair. Returns (length, [(a, b)])."""
    if len(gr) < 2:
        return 0.0, []
    done, todo, L, edges = [gr[0]], gr[1:], 0.0, []
    while todo:
        best = None
        for gi, g2 in enumerate(todo):
            for a in g2:
                for d_ in done:
                    for c in d_:
                        dd = math.dist(a, c)
                        if best is None or dd < best[0]:
                            best = (dd, gi, a, c)
        dd, gi, a, c = best
        L += dd
        edges.append((a, c))
        done.append(todo.pop(gi))
    return L, edges


nets = sorted({q[2] for q in pads} - PLANE)
pos = {(q[0], q[1]): (q[3], q[4]) for q in pads}
netpads = {n: [(q[0], q[1]) for q in pads if q[2] == n] for n in nets}



def net_len(n, over=None):
    pp = {k: (over or {}).get(k, pos[k]) for k in netpads[n]}
    return mst(groups(n, pp))


def board_len(over=None, only=None):
    return sum(net_len(n, over)[0] for n in (only or nets))


# ---- 2. orientation: 180 degree flips ----------------------------------------------------------------------------
flips = []
if "--opt" in sys.argv:
    cands = [r for r in list(g.PLACE_TOP) + list(g.ESC_BOTTOM) if r not in FIXED and r not in hand - FREE]
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    over = {}
    improved = True
    while improved:
        improved = False
        for ref in cands:
            c = P(fps[ref].GetPosition())
            mine = [(q[0], q[1]) for q in pads if q[0] == ref]
            touched = sorted({q[2] for q in pads if q[0] == ref} - PLANE)
            if not touched:
                continue
            flip = {k: (2 * c[0] - over.get(k, pos[k])[0], 2 * c[1] - over.get(k, pos[k])[1]) for k in mine}
            l0 = board_len(over, touched)
            l1 = board_len({**over, **flip}, touched)
            if l0 - l1 > MIN_GAIN:
                over.update(flip)
                flips.append((ref, round(l0, 1), round(l1, 1)))
                improved = True
    # a part flipped twice is back where it was
    cnt = {}
    for r, *_ in flips:
        cnt[r] = cnt.get(r, 0) + 1
    final = sorted(r for r, k in cnt.items() if k % 2)
    pos.update(over)
    json.dump({"flip180": final}, open(f'{ROOT}/build/flips.json', 'w'), indent=1)
    print("free parts:", len(cands), " zone-built (kept):", sorted(ZONE_BUILT))
    for r, l0, l1 in flips:
        print(f"  flip {r:5s} 180: its nets' air wires {l0:6.1f} -> {l1:6.1f} mm")
    print("flip180:", final or "none")

print("copper ignored for the air wires (tracks, vias per net):",
      {n: tuple(v) for n, v in sorted(ignored.items())})
# ---- 1. air wires ------------------------------------------------------------------------------------------------
tot, rows, lines = 0.0, [], []
for n in nets:
    L, e = net_len(n)
    tot += L
    rows.append((L, n, len(e)))
    lines += e
print(f"air wires: {len(lines)} wires, {tot:.0f} mm total (signal nets; GND / BAT go to the planes)")
for L, n, k in sorted(rows, reverse=True)[:12]:
    print(f"  {n:14s} {k:2d} wires {L:6.1f} mm")
for (x0, y0), (x1, y1) in lines:
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
    s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    s.SetLayer(pcbnew.Eco1_User)
    s.SetWidth(pcbnew.FromMM(0.12))
    b.Add(s)
b.Save(f'{ROOT}/build/airwires.kicad_pcb')

# ---- 4. hand-assembly spacing (AGENTS.md 5b item 3) ---------------------------------------------------------------
# courtyard to courtyard: preferred 1.0 mm where nothing constrains it; 0.5 mm minimum (anything tighter is agreed
# with the user and listed in SPACING_OK); 2.0 mm round special ICs (fine-pitch / leadless: QFN, LGA, WCSP, pitch
# <= 0.65 mm) for anything that is not part of that IC's own circuit (parts sharing a non-GND net with it keep the
# 0.5 mm minimum: decoupling, bootstrap, feedback parts sit at the pins per the datasheet).
PREF, MINGAP, SPECIAL_GAP = 1.5, 1.0, 2.5   # tight boxes (pads + body): same physical spacing as 1.0 / 0.5 / 2.0
                                            # between stock courtyards (+0.25 mm each)
SPACING_OK = {("J1", "SW1"): "the frame's USB-C + slide switch pair on the tab, as on the frame"}
cbb, nets_of, special = {}, {}, set()
for fp in b.GetFootprints():
    if fp.IsFlipped():
        continue
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount():
        bb = cy.BBox()
        cbb[fp.GetReference()] = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))
    nets_of[fp.GetReference()] = {p.GetNetname() for p in fp.Pads()} - {"GND", ""}
    pp = [P(p.GetPosition()) for p in fp.Pads() if p.GetNumber()]
    if fp.GetReference()[0] == "U" and len(pp) >= 6 and fp.GetReference() not in FIXED:
        if min(math.dist(a, c) for a, c in itertools.combinations(pp, 2)) <= 0.66:
            special.add(fp.GetReference())
under, between, near_ic = [], [], []
for (r1, a), (r2, c) in itertools.combinations(sorted(cbb.items()), 2):
    if (r1, r2) in SPACING_OK or (r2, r1) in SPACING_OK:
        continue
    dx = max(c[0] - a[2], a[0] - c[2], 0.0)
    dy = max(c[1] - a[3], a[1] - c[3], 0.0)
    gap = math.hypot(dx, dy)
    if any(r == "BT1" or r == "J4" or r.startswith("H") for r in (r1, r2)):
        gap += 0.25                                   # a stock courtyard (not tightened): one 0.25 mm margin less
    own = nets_of[r1] & nets_of[r2]
    if (r1 in special or r2 in special) and not own and gap < SPECIAL_GAP - 0.01:
        near_ic.append(f"{r1}-{r2} {gap:.2f}")
    elif gap < MINGAP - 0.01:
        under.append(f"{r1}-{r2} {gap:.2f}")
    elif gap < PREF - 0.01:
        between.append(f"{r1}-{r2} {gap:.2f}")
print(f"assembly spacing: special ICs {sorted(special)}; {len(under)} pairs below {MINGAP} mm (agree with the user), "
      f"{len(near_ic)} unrelated parts within {SPECIAL_GAP} mm of a special IC, {len(between)} between {MINGAP} and "
      f"{PREF} mm (only where constrained)")
for s in under:
    print(f"  < {MINGAP}: " + s)
for s in near_ic:
    print(f"  near IC: " + s)
for s in between:
    print(f"  < {PREF}: " + s)

# ---- 5. alignment round special ICs (AGENTS.md 5b item 4) -------------------------------------------------------
# The IC's own 2-pad parts (sharing a non-GND net, courtyard within 5 mm) by side of the IC. Decoupling caps (one pad on
# GND) set each side's orientation; the other parts in the ring next to the IC (within 2.5 mm) follow it. Every part
# lines up (centre x or y within 0.05 mm) with another part of the cluster, one of the IC's pins or its centre.
# Inductors are placed by the hot loop (datasheet layout), not by the caps: they are exempt from the orientation rule.
TOL = 0.05
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}


def cent(r):
    return P(fps[r].GetPosition())


def axis(r):
    pp = [P(p.GetPosition()) for p in fps[r].Pads()]
    return "H" if abs(pp[0][0] - pp[1][0]) > abs(pp[0][1] - pp[1][1]) else "V"


def cgap(r1, r2):
    a, c = cbb[r1], cbb[r2]
    return math.hypot(max(c[0] - a[2], a[0] - c[2], 0.0), max(c[1] - a[3], a[1] - c[3], 0.0))


align_issues = []
for ic in sorted(special):
    cx, cy = cent(ic)
    refs_xy = [cent(ic)] + [P(p.GetPosition()) for p in fps[ic].Pads()]
    cl = [r for r in cbb if r != ic and len(list(fps[r].Pads())) == 2 and r[0] in "CRLD" and
          nets_of[r] & nets_of[ic] and cgap(r, ic) <= 5.5]
    sides = {}
    for r in cl:
        x, y = cent(r)
        s = ("R" if x > cx else "L") if abs(x - cx) > abs(y - cy) else ("B" if y > cy else "T")   # KiCad y down
        sides.setdefault(s, []).append(r)
    rows = []
    for s, rs in sorted(sides.items()):
        dec = [r for r in rs if r[0] == "C" and "GND" in {p.GetNetname() for p in fps[r].Pads()}]
        want = max(("H", "V"), key=lambda a_: sum(axis(r) == a_ for r in dec)) if dec else None
        for r in rs:                                      # the ring next to the IC follows its side's caps;
            if want and axis(r) != want and r[0] != "L" and cgap(r, ic) <= 3.0:   # outer rows set their own line
                rows.append(f"{r} turned against side {s} ({axis(r)}, decoupling caps {want})")
            if r[0] != "L" and not any(abs(cent(r)[0] - q[0]) <= TOL or abs(cent(r)[1] - q[1]) <= TOL
                                       for q in [cent(o) for o in cl if o != r] + refs_xy):
                rows.append(f"{r} in no row / column with another part of the cluster, a pin or the IC centre")
    print(f"alignment {ic}: {len(cl)} parts ({', '.join(f'{s}: {len(v)}' for s, v in sorted(sides.items()))}), "
          f"{len(rows)} issues")
    for s in rows:
        print("  " + s)
    align_issues += rows

# ---- 3. vias under parts -----------------------------------------------------------------------------------------
bad = []
for t in b.GetTracks():
    if t.GetClass() != "PCB_VIA":
        continue
    x, y = P(t.GetPosition())
    for fp in b.GetFootprints():
        if fp.GetReference() == "BT1":
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd if fp.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd)
        if cy.OutlineCount() == 0:
            continue
        bb = cy.BBox()
        env = (mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))   # tight box = envelope
        if not inbox(x, y, env, 0.3):
            continue
        if any(q[0] == fp.GetReference() and inbox(x, y, q[5]) and q[5][2] - q[5][0] > 2.0 and q[5][3] - q[5][1] > 2.0
               for q in pads):
            continue                                 # thermal via inside the part's exposed pad
        if (fp.GetReference(), t.GetNetname()) in EXEMPT:
            continue
        bad.append(f"{t.GetNetname()} via ({x - 150:.2f}, {y - 105:.2f}) under {fp.GetReference()}")
print(f"vias under parts: {len(bad)}")
for s in bad:
    print("  " + s)
