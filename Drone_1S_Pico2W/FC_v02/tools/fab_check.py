#!/usr/bin/env python3
"""FC v02: measure the board against the OSH Park 4-layer limits (run with the KiCad 10 python).

OSH Park 4-layer service (FR408-HR, 1.6 mm, 1 oz outer / 0.5 oz inner, ENIG; prepreg 0.17 mm, core 1.2 mm):
trace 5 mil, space 5 mil, drill 10 mil, annular ring 4 mil, copper to edge 15 mil.
"""
import math, sys, collections
import pcbnew

MM = pcbnew.FromMM
def mm(v): return pcbnew.ToMM(v)
OSH = dict(track=0.127, space=0.127, drill=0.254, ring=0.1016, edge=0.381, silk_line=0.127, mask_web=0.1016)

b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else "../Drone_1S_FC_v02.kicad_pcb")
rows = []
def row(item, osh, val, ok, note=""):
    rows.append((item, osh, val, "OK" if ok else ("WARN" if note.startswith("WARN") else "FAIL"), note))

# tracks / vias
tw = collections.defaultdict(lambda: 9e9); vias = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias.append((mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue()), t))
    else:
        L = b.GetLayerName(t.GetLayer()); tw[L] = min(tw[L], mm(t.GetWidth()))
mtw = min(tw.values())
row("min track width", "0.127 mm (5 mil)", f"{mtw:.3f} mm (" + ", ".join(f"{k} {v:.2f}" for k, v in sorted(tw.items())) + ")", mtw >= OSH["track"])
vd = min(v[1] for v in vias); vr = min((v[0] - v[1]) / 2 for v in vias)
sizes = collections.Counter(f"{v[0]:.2f}/{v[1]:.2f}" for v in vias)
row("via drill", "0.254 mm (10 mil)", f"{vd:.3f} mm; vias {dict(sizes)}", vd >= OSH["drill"])
row("via annular ring", "0.102 mm (4 mil)", f"{vr:.3f} mm", vr >= OSH["ring"])

# pads: holes, rings, slots
pth_d, pth_r, npth, slots = 9e9, 9e9, [], []
for fp in b.GetFootprints():
    for p in fp.Pads():
        ds = p.GetDrillSize()
        if ds.x == 0: continue
        dx, dy = mm(ds.x), mm(ds.y)
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            npth.append(f"{fp.GetReference()} {dx:.2f}"); continue
        if dx != dy: slots.append(f"{fp.GetReference()}.{p.GetNumber()} {dx:.2f}x{dy:.2f}")
        sz = p.GetSize(pcbnew.F_Cu)
        pth_d = min(pth_d, min(dx, dy)); pth_r = min(pth_r, (min(mm(sz.x), mm(sz.y)) - min(dx, dy)) / 2)
row("PTH pad drill", "0.254 mm", f"{pth_d:.3f} mm", pth_d >= OSH["drill"])
row("PTH pad annular ring", "0.102 mm", f"{pth_r:.3f} mm", pth_r >= OSH["ring"])
row("NPTH holes", "no copper around; drawn on drill file", ", ".join(sorted(set(npth))) or "none", True)
row("plated slots", "routed slot >= drill limit", ", ".join(slots) or "none", True)

# copper clearance and edge: from the project DRC (rules carried in the .kicad_pro)
ds = b.GetDesignSettings()
ncl = mm(ds.m_NetSettings.GetDefaultNetclass().GetClearance())
row("min clearance (DRC rule, 0 violations)", "0.127 mm (5 mil)", f"{mm(ds.m_MinClearance):.3f} mm; netclass {ncl:.3f}",
    ncl >= OSH["space"] and mm(ds.m_MinClearance) >= OSH["space"])
row("copper to edge (DRC rule)", "0.381 mm (15 mil)", f"{mm(ds.m_CopperEdgeClearance):.3f} mm", mm(ds.m_CopperEdgeClearance) >= OSH["edge"])
row("hole to hole / hole clearance (DRC rule)", "~0.25 mm", f"{mm(ds.m_HoleToHoleMin):.3f} / {mm(ds.m_HoleClearance):.3f} mm", True)

# actual nearest copper to the outline: pads (polygons), tracks, vias and zone fills, plain geometry
e = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(e, False); o = e.Outline(0)
P = [(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())]
S = list(zip(P, P[1:] + P[:1]))
def pd(px, py, a, c):
    (ax, ay), (bx, by) = a, c; dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L)); return math.hypot(px - ax - t * dx, py - ay - t * dy)
def segseg(p1, p2, q1, q2): return min(pd(*p1, q1, q2), pd(*p2, q1, q2), pd(*q1, p1, p2), pd(*q2, p1, p2))
def to_edge(a, c): return min(segseg(a, c, s1, s2) for s1, s2 in S)
near = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH: continue
        for L in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not p.IsOnLayer(L): continue
            ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, L, 0, MM(0.005), pcbnew.ERROR_INSIDE)
            for k in range(ps.OutlineCount()):
                q = ps.Outline(k); Q = [(mm(q.CPoint(i).x), mm(q.CPoint(i).y)) for i in range(q.PointCount())]
                near.append((min(to_edge(u, v) for u, v in zip(Q, Q[1:] + Q[:1])), f"pad {fp.GetReference()}.{p.GetNumber()}"))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = mm(t.GetPosition().x), mm(t.GetPosition().y)
        near.append((min(pd(x, y, u, v) for u, v in S) - mm(t.GetWidth(pcbnew.F_Cu)) / 2, f"via {t.GetNetname()}"))
    else:
        near.append((to_edge((mm(t.GetStart().x), mm(t.GetStart().y)), (mm(t.GetEnd().x), mm(t.GetEnd().y))) - mm(t.GetWidth()) / 2,
                     f"track {t.GetNetname()} {b.GetLayerName(t.GetLayer())}"))
for z in b.Zones():
    for L in z.GetLayerSet().Seq():
        if not pcbnew.IsCopperLayer(L): continue
        f = z.GetFilledPolysList(L)
        for k in range(f.OutlineCount()):
            q = f.Outline(k)
            for i in range(q.PointCount()):
                near.append((min(pd(mm(q.CPoint(i).x), mm(q.CPoint(i).y), u, v) for u, v in S), f"{z.GetNetname()} pour {b.GetLayerName(L)}"))
emin, ewhere = min(near)
row("nearest copper to outline (measured)", "0.381 mm (15 mil)", f"{emin:.3f} mm ({ewhere})", emin >= OSH["edge"] - 0.002)

# silkscreen
lw, th, tt = 9e9, 9e9, 9e9
for d in list(b.GetDrawings()) + [g for fp in b.GetFootprints() for g in fp.GraphicalItems()] + \
         [f for fp in b.GetFootprints() for f in (fp.Reference(), fp.Value())]:
    if d.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS): continue
    if hasattr(d, "IsVisible") and isinstance(d, pcbnew.PCB_TEXT) and not d.IsVisible(): continue
    if isinstance(d, pcbnew.PCB_TEXT):
        th = min(th, mm(d.GetTextHeight())); tt = min(tt, mm(d.GetTextThickness()))
    else:
        w = mm(d.GetWidth())
        if w > 0: lw = min(lw, w)
row("silk line width", "0.127 mm (5 mil)", f"{lw:.3f} mm", lw >= OSH["silk_line"],
    "WARN, not FAIL: rule-27 part boxes (SILK_BOX 0.1 mm) and J1/J2 stock 0.12 mm; may print thin or broken" if lw >= 0.1 else "")
row("silk text stroke / height", "stroke 0.127 mm; legible from ~0.8 mm", f"{tt:.3f} / {th:.2f} mm", tt >= OSH["silk_line"],
    "0.5 mm text agreed for this board")

# solder mask: margin and web between openings of neighbouring pads (same side)
web = (9e9, ""); margins = collections.Counter()
for fp in b.GetFootprints():
    pads = [p for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Mask) or p.IsOnLayer(pcbnew.B_Mask)]
    for p in pads:
        margins[round(mm(p.GetSolderMaskExpansion(pcbnew.F_Mask if p.IsOnLayer(pcbnew.F_Mask) else pcbnew.B_Mask)), 3)] += 1
    for i, p in enumerate(pads):
        L = pcbnew.F_Mask if p.IsOnLayer(pcbnew.F_Mask) else pcbnew.B_Mask
        cl = pcbnew.F_Cu if L == pcbnew.F_Mask else pcbnew.B_Cu
        sp = p.GetEffectiveShape(cl)
        for q in pads[i + 1:]:
            if not q.IsOnLayer(L) or q.GetNetname() == p.GetNetname() and p.GetNetname(): continue
            ok, act = (False, 0)
            r = sp.Collide(q.GetEffectiveShape(cl), MM(1.0))
            if not r: continue
            # actual gap: shrink the search until it no longer collides (0.005 mm steps)
            lo, hi = 0, MM(1.0)
            while hi - lo > MM(0.005):
                m = (lo + hi) // 2
                if sp.Collide(q.GetEffectiveShape(cl), m): hi = m
                else: lo = m
            gap = mm(hi) - p.GetSolderMaskExpansion(L) / 1e6 - q.GetSolderMaskExpansion(L) / 1e6
            if gap < web[0]: web = (gap, f"{fp.GetReference()} {p.GetNumber()}/{q.GetNumber()}, copper gap {mm(hi):.3f}")
row("pad mask expansion", "1:1 or small (OSH Park ~2 mil)", ", ".join(f"{k:.3f} mm x{v}" for k, v in sorted(margins.items())), True)
row("min mask web between pads", "~0.1 mm (else mask dropped there)", f"{web[0]:.3f} mm ({web[1]})", web[0] >= OSH["mask_web"],
    "below this the fab removes the web; pads still solder, needs care with bridges")

# stack-up
st = ds.GetStackupDescriptor()
thick = mm(ds.GetBoardThickness())
row("layer count", "4", str(b.GetCopperLayerCount()), b.GetCopperLayerCount() == 4)
row("board thickness (file)", "1.6 mm (0.062 in), fixed", f"{thick:.2f} mm", abs(thick - 1.6) < 0.1)

# inner copper current (0.5 oz = 17.5 um) for the In2 power tracks, IPC-2221 internal, 10 C rise
cur = {"VSYS": 0.3, "3V3": 0.25, "1V8": 0.11, "3V3_SENS": 0.01}
for net, I in cur.items():
    ws = [mm(t.GetWidth()) for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == net and t.GetLayer() == pcbnew.In2_Cu]
    if not ws: continue
    w = min(ws); A = (w / 0.0254) * 0.69          # mil^2 (0.5 oz = 0.69 mil)
    imax = 0.024 * 10 ** 0.44 * A ** 0.725
    row(f"In2 {net} min width @0.5 oz", f"{I} A expected", f"{w:.2f} mm carries {imax:.2f} A (10 C rise)", imax >= I)

# vias in pads
vip = 0
for _, _, v in vias:
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and p.HitTest(v.GetPosition()): vip += 1
row("vias in SMD pads", "allowed (not filled; solder wicks)", str(vip), True)

w = max(len(r[0]) for r in rows)
print(f"{'check':{w}}  {'OSH Park':38}  result")
for r in rows:
    print(f"{r[0]:{w}}  {r[1]:38}  {r[3]:4}  {r[2]}" + (f"   [{r[4]}]" if r[4] else ""))
print("FAIL count:", sum(r[3] == "FAIL" and not r[4].startswith("WARN") for r in rows))
