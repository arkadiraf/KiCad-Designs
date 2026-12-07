#!/usr/bin/env python3
"""FC v02 routing review against docs/routing_guidelines (7 Dec): measures the filled board (gen_fc2.py finish).

  kicad10 python3 routing_review.py [board.kicad_pcb]

Prints, per net class: length per layer, vias, widths; SPI branch stubs (rule 2: daisy-route); the return path under
each fast-line segment (rule 14: the nearest copper layer must be GND: F -> In1, In2 -> B (0.17 mm prepreg, nearer than
In1 across the 1.2 mm core), B -> In2); a GND via near every fast-line via (rule 14); 3W spacing between fast lines
(rule 15); 3V3_SENS distance from SCK / DShot (rule 18, >= 2 mm, also across the In2 / B prepreg); narrowest track of
each power net against its current (section 1).
"""
import heapq
import math
import os
import sys
from collections import defaultdict

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "Drone_1S_FC_v02.kicad_pcb")
b = pcbnew.LoadBoard(PCB)
TOMM = pcbnew.ToMM
L = {pcbnew.F_Cu: "F", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2", pcbnew.B_Cu: "B"}
REF = {"F": "In1", "In2": "B", "B": "In2"}          # nearest copper layer (the return path)

SPI = ["SPI0_SCK", "SPI0_MOSI", "SPI0_MISO", "SPI1_SCK", "SPI1_MOSI", "SPI1_MISO"]
CS = ["IMU_CS_ACC", "IMU_CS_GYR", "BARO_CS", "TOF_CS", "FLOW_CS"]
DSHOT = [f"DSHOT{i}{s}" for i in range(1, 5) for s in ("_MCU", "")]
FAST = SPI + DSHOT
NOISY = ["SPI0_SCK", "SPI1_SCK"] + DSHOT
CURRENT = {"VSYS": 0.3, "3V3": 0.25, "1V8": 0.11, "3V3_SENS": 0.01}   # A (Pico 2 W + WiFi; ToF + camera + pull-ups)


def P(v):
    return TOMM(v.x) - 150, 100 - TOMM(v.y)          # scad (x forward, y left)


tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
pads = [p for fp in b.GetFootprints() for p in fp.Pads()]

# filled copper per layer and net
fill = defaultdict(list)                              # layer -> [(net, SHAPE_POLY_SET)]
for z in b.Zones():
    for lay in L:
        if z.IsOnLayer(lay):
            fill[L[lay]].append((z.GetNetname(), z.GetFilledPolysList(lay)))


def under(layer, x, y):
    """Net of the copper on `layer` at scad (x, y): zone fill, track or pad; '' = none."""
    q = pcbnew.VECTOR2I(pcbnew.FromMM(x + 150), pcbnew.FromMM(100 - y))
    for t in tracks:
        if L.get(t.GetLayer()) == layer and t.HitTest(q, 0):
            return t.GetNetname()
    for p in pads:
        if p.IsOnLayer({v: k for k, v in L.items()}[layer]) and p.HitTest(q, 0, {v: k for k, v in L.items()}[layer]):
            return p.GetNetname()
    for net, ps in fill[layer]:
        if ps.Contains(q):
            return net
    return ""


def seg_pts(t, step=0.2):
    (x1, y1), (x2, y2) = P(t.GetStart()), P(t.GetEnd())
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / step))
    return [(x1 + (x2 - x1) * k / n, y1 + (y2 - y1) * k / n) for k in range(n + 1)], math.hypot(x2 - x1, y2 - y1)


def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def seg_seg(a, c):
    (ax, ay), (bx, by) = a
    (cx, cy), (dx, dy) = c
    return min(segd(ax, ay, cx, cy, dx, dy), segd(bx, by, cx, cy, dx, dy), segd(cx, cy, ax, ay, bx, by),
               segd(dx, dy, ax, ay, bx, by))


by_net = defaultdict(list)
for t in tracks:
    by_net[t.GetNetname()].append(t)
vias_net = defaultdict(list)
for v in vias:
    vias_net[v.GetNetname()].append(v)

# ---- 1. per-net summary ----------------------------------------------------------------------------------------
print("== nets: length per layer (mm), vias, track widths")
for group, nets in (("SPI", SPI), ("CS", CS), ("DShot", DSHOT)):
    for n in nets:
        lens = defaultdict(float)
        for t in by_net[n]:
            lens[L[t.GetLayer()]] += TOMM(t.GetLength())
        ws = sorted({round(TOMM(t.GetWidth()), 2) for t in by_net[n]})
        print(f"  {group:5s} {n:11s} total {sum(lens.values()):5.1f}  " +
              " ".join(f"{k} {v:4.1f}" for k, v in sorted(lens.items())) + f"  vias {len(vias_net[n])}  w {ws}")

# ---- 2. SPI branch stubs (tree distances between the terminals) ------------------------------------------------
print("\n== SPI branch stubs (rule 2: daisy-route; stub = junction -> slave pin)")


def graph(net):
    nodes, adj = {}, defaultdict(list)

    def nid(x, y, lay):
        k = (round(x, 2), round(y, 2), lay)
        nodes.setdefault(k, len(nodes))
        return nodes[k]
    for t in by_net[net]:
        (x1, y1), (x2, y2) = P(t.GetStart()), P(t.GetEnd())
        a, c = nid(x1, y1, L[t.GetLayer()]), nid(x2, y2, L[t.GetLayer()])
        w = math.hypot(x2 - x1, y2 - y1)
        adj[a].append((c, w)); adj[c].append((a, w))
    for v in vias_net[net]:                                 # a via joins all layers at its point
        x, y = P(v.GetPosition())
        ids = [nid(x, y, l) for l in ("F", "In2", "B")]
        for i in ids:
            for j in ids:
                if i != j:
                    adj[i].append((j, 0.0))
    segs_ = []                                              # T-junctions: a node on another segment's middle
    for t in by_net[net]:
        (x1, y1), (x2, y2) = P(t.GetStart()), P(t.GetEnd())
        lay = L[t.GetLayer()]
        segs_.append((lay, x1, y1, x2, y2, nodes[(round(x1, 2), round(y1, 2), lay)], nodes[(round(x2, 2), round(y2, 2), lay)],
                      TOMM(t.GetWidth()) / 2))
    vpts = [P(v.GetPosition()) + (TOMM(v.GetWidth(pcbnew.F_Cu)) / 2,) for v in vias_net[net]]
    for (x, y, lay), i in list(nodes.items()):
        for sl, x1, y1, x2, y2, a, c, hw in segs_:
            if sl == lay and i not in (a, c) and segd(x, y, x1, y1, x2, y2) < hw + 0.1:   # copper overlap (0.2 mm tracks)
                adj[i].append((a, math.hypot(x - x1, y - y1))); adj[a].append((i, math.hypot(x - x1, y - y1)))
                adj[i].append((c, math.hypot(x - x2, y - y2))); adj[c].append((i, math.hypot(x - x2, y - y2)))
        for vx, vy, vr in vpts:                             # track ends inside a via ring
            if math.hypot(x - vx, y - vy) < vr:
                j = nodes.get((round(vx, 2), round(vy, 2), lay))
                if j is not None and j != i:
                    adj[i].append((j, 0.0)); adj[j].append((i, 0.0))
    term = {}
    for p in pads:
        if p.GetNetname() != net:
            continue
        ref = p.GetParentFootprint().GetReference()
        bb = p.GetBoundingBox()
        for (x, y, lay), i in list(nodes.items()):
            q = pcbnew.VECTOR2I(pcbnew.FromMM(x + 150), pcbnew.FromMM(100 - y))
            if bb.Contains(q) and p.IsOnLayer({v: k for k, v in L.items()}[lay]):
                term.setdefault(ref, set()).add(i)
    for ref, ids in term.items():                           # pads are conductors: join their nodes
        ids = list(ids)
        for i in ids:
            for j in ids:
                if i != j:
                    adj[i].append((j, 0.0))
    return adj, term


def dist(adj, src):
    d = {s: 0.0 for s in src}
    h = [(0.0, s) for s in src]
    while h:
        dd, u = heapq.heappop(h)
        if dd > d.get(u, 1e9):
            continue
        for v, w in adj[u]:
            if dd + w < d.get(v, 1e9):
                d[v] = dd + w
                heapq.heappush(h, (dd + w, v))
    return d


for n in SPI:
    adj, term = graph(n)
    slaves = [r for r in term if r.startswith("U") and r != "U1"]
    dm = {r: dist(adj, term[r]) for r in term}
    def D(a, c):
        return min(dm[a].get(i, 1e9) for i in term[c])
    if len(slaves) == 2 and "U1" in term:
        a, c = slaves
        dua, duc, dac = D("U1", a), D("U1", c), D(a, c)
        sa, sc = (dua + dac - duc) / 2, (duc + dac - dua) / 2
        trunk = (dua + duc - dac) / 2
        print(f"  {n:10s} U1 -> junction {trunk:5.1f}, stubs {a} {sa:4.1f} / {c} {sc:4.1f} mm")

# ---- 3. return path under fast lines (rule 14) ------------------------------------------------------------------
print("\n== return path: copper on the nearest layer under each fast / CS line (rule 14)")
for n in FAST + CS:
    tot, notgnd = 0.0, defaultdict(float)
    for t in by_net[n]:
        lay = L[t.GetLayer()]
        pts, ln = seg_pts(t)
        for (x, y) in pts:
            u = under(REF[lay], x, y)
            if u not in ("GND", n):
                notgnd[f"{lay}->{REF[lay]}:{u or 'gap'}"] += ln / len(pts)
        tot += ln
    bad = sum(notgnd.values())
    flag = "  <--" if bad > 0.25 * tot and bad > 1.0 else ""
    print(f"  {n:11s} {tot:5.1f} mm, not over GND {bad:4.1f} mm " +
          (", ".join(f"{k} {v:.1f}" for k, v in sorted(notgnd.items(), key=lambda kv: -kv[1])[:3])) + flag)

# ---- 4. GND via near each fast-line via (rule 14) ---------------------------------------------------------------
print("\n== fast-line vias: nearest GND via (rule 14: one next to it, <= 1.5 mm)")
gv = [P(v.GetPosition()) for v in vias_net["GND"]]
far = []
for n in FAST:
    for v in vias_net[n]:
        x, y = P(v.GetPosition())
        d = min(math.hypot(x - a, y - c) for a, c in gv)
        if d > 1.5:
            far.append(f"{n} ({x:.2f}, {y:.2f}) {d:.1f} mm")
print(f"  {sum(len(vias_net[n]) for n in FAST)} vias, {len(far)} with no GND via within 1.5 mm")
for s in far:
    print("   ", s)

# ---- 5. 3W spacing between fast lines (rule 15) ----------------------------------------------------------------
print("\n== 3W spacing between different fast lines on the same layer (rule 15: >= 3 x 0.2 = 0.6 mm edge-to-edge)")
segs = [(t.GetNetname(), L[t.GetLayer()], (P(t.GetStart()), P(t.GetEnd())), TOMM(t.GetWidth()), TOMM(t.GetLength()))
        for n in FAST for t in by_net[n]]
close = defaultdict(lambda: [0.0, 9.9, ""])          # pair -> [length closer than 3W, min gap, where]
for a in segs:                                         # sample net a's segments every 0.05 mm; each sample counted once
    (x1, y1), (x2, y2) = a[2]
    near = [c for c in segs if a[0] < c[0] and a[1] == c[1] and seg_seg(a[2], c[2]) - a[3] / 2 - c[3] / 2 < 0.6]
    if not near:
        continue
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
    for s_ in range(n):
        t0 = (s_ + 0.5) / n
        px, py = x1 + (x2 - x1) * t0, y1 + (y2 - y1) * t0
        best = {}
        for c in near:
            g = seg_seg(((px, py), (px, py)), c[2]) - a[3] / 2 - c[3] / 2
            best[c[0]] = min(best.get(c[0], 9.9), g)
        for cn, g in best.items():
            if g < 0.6:
                k = (a[0], cn)
                close[k][0] += math.hypot(x2 - x1, y2 - y1) / n
                if g < close[k][1]:
                    close[k][1:] = [g, f"{a[1]} at ({px:.1f}, {py:.1f})"]
pairs = sorted(close.items(), key=lambda kv: -kv[1][0])
print(f"  {len(pairs)} net pairs closer than 3W somewhere (length run closer than 3W, smallest gap)")
for (p_, q_), (ln, g, where) in pairs[:12]:
    print(f"    {p_} / {q_}: {ln:.1f} mm, min gap {g:.2f} {where}" + ("  <--" if ln > 2.0 else ""))

# ---- 6. 3V3_SENS against SCK / DShot (rule 18) -----------------------------------------------------------------
print("\n== 3V3_SENS distance from SPI clocks and DShot (rule 18: >= 2 mm; In2 / B count as adjacent)")
sens = [(L[t.GetLayer()], (P(t.GetStart()), P(t.GetEnd())), TOMM(t.GetWidth())) for t in by_net["3V3_SENS"]]
for p in pads:
    if p.GetNetname() == "3V3_SENS":
        x, y = P(p.GetPosition())
        lay = "B" if p.IsOnLayer(pcbnew.B_Cu) else "F"
        sens.append((lay, ((x, y), (x, y)), TOMM(min(p.GetSize(pcbnew.B_Cu).x, p.GetSize(pcbnew.B_Cu).y))))
near = {"In2": {"In2", "B"}, "B": {"B", "In2"}, "F": {"F"}}
pinpts = [P(p.GetPosition()) for p in pads if p.GetParentFootprint().GetReference() in ("U2", "U3")]
for n in NOISY:
    best, pin = (99, ""), 99
    for t in by_net[n]:
        lay = L[t.GetLayer()]
        pts, _l = seg_pts(t, 0.1)
        for sl, ss, sw in sens:
            if sl not in near.get(lay, set()):
                continue
            for (x, y) in pts:
                g = segd(x, y, *ss[0], *ss[1]) - TOMM(t.GetWidth()) / 2 - sw / 2
                at_pins = min(math.hypot(x - a, y - c) for a, c in pinpts) < 1.2
                if at_pins:
                    pin = min(pin, g)
                elif g < best[0]:
                    best = (g, f"{lay} vs {sl} at ({x:.1f}, {y:.1f})")
    flag = "  <--" if best[0] < 2.0 else ""
    print(f"  {n:11s} {best[0]:5.2f} mm ({best[1]}){flag}" + (f"; at the sensor pins {pin:.2f} mm" if pin < 99 else ""))

# ---- 7. signals under the filtered rail (In2 under B 3V3_SENS) -------------------------------------------------
print("\n== In2 / B signal tracks crossing the 3V3_SENS copper on the adjacent layer (coupling across 0.17 mm)")
for n in sorted(by_net):
    if n in ("GND", "3V3_SENS", "3V3", ""):
        continue
    ln = 0.0
    for t in by_net[n]:
        lay = L[t.GetLayer()]
        if lay not in ("In2", "B"):
            continue
        pts, l_ = seg_pts(t, 0.1)
        ln += sum(l_ / len(pts) for (x, y) in pts if under(REF[lay], x, y) == "3V3_SENS")
    if ln > 0.05:
        print(f"  {n:11s} {ln:4.1f} mm")

# ---- 8. power widths (section 1) and In1 ------------------------------------------------------------------------
print("\n== power nets: narrowest track (section 1.1; 0.25 mm signal-width branches to pull-ups / EN are allowed)")
for n, a in CURRENT.items():
    ws = defaultdict(float)
    for t in by_net[n]:
        ws[(L[t.GetLayer()], round(TOMM(t.GetWidth()), 2))] += TOMM(t.GetLength())
    print(f"  {n:9s} {a * 1000:4.0f} mA: " + ", ".join(f"{l} {w} mm x {v:.1f}" for (l, w), v in sorted(ws.items())))
print(f"\n== tracks on In1 (rule 25, plane kept whole): {sum(1 for t in tracks if t.GetLayer() == pcbnew.In1_Cu)}")
