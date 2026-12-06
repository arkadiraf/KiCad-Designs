#!/usr/bin/env python3
"""Board: outline, mounting holes, guides, and (stage 3) every footprint placed with its nets. Run with KiCad's Python:

    "C:/Program Files/KiCad/10.0/bin/python.exe" gen_pcb.py

Writes ../PicoBalancer.kicad_pcb (+ .kicad_pro if missing) and checks every hole against the DXF.
Guides (not fabricated): Dwgs.User = holders, holder channel, Pico, encoder zone; Cmts.User = hole keep-outs.
"""
import json
import math
import os
import re
import sys

import pcbnew

from design import (BOARD_H, BOARD_W, BT_POS, ENCODER_ZONE, HOLDER, HOLDER_CHANNEL, HOLE_D, HOLE_KEEPOUT,
                    HOLES, PROJECT, REVISION, DATE, SHARED_LIBS, ZONES, BOLT_KEEPOUT_R, HOLDER_HOLES, CLAMP_HOLES, COVER_PILLAR, to_kicad,
                    BOM, DNP, PLACEMENT, VALUES, build_nets, ANTENNA_KEEPOUT, XTAL_GUARD, XTAL_NETS, XTAL_CAPS)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, f"{PROJECT}.kicad_pcb")
PRO = os.path.join(ROOT, f"{PROJECT}.kicad_pro")
DXF = os.path.join(ROOT, "Materials", "extracted", "PicoBalancer_PCB.dxf")
MM = pcbnew.FromMM


def pt(x, y):
    kx, ky = to_kicad(x, y)
    return pcbnew.VECTOR2I(MM(kx), MM(ky))


def rect(board, x0, y0, x1, y1, layer, w=0.1):
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a))
        s.SetEnd(pt(*b))
        s.SetLayer(layer)
        s.SetWidth(MM(w))
        board.Add(s)


def text(board, s, x, y, layer, size=1.5):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(max(0.15, size * 0.15)))
    board.Add(t)
    return t


LIB_MECH = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), SHARED_LIBS, "KD_Mechanical.pretty"))
HOLE_FP = f"MountingHole_{HOLE_D}mm_NPTH"


def write_hole_fp():
    os.makedirs(LIB_MECH, exist_ok=True)
    with open(os.path.join(LIB_MECH, HOLE_FP + ".kicad_mod"), "w") as f:
        f.write(f"""(footprint "{HOLE_FP}"
  (version 20240108)
  (generator "PicoBalancer_gen_pcb")
  (layer "F.Cu")
  (descr "NPTH {HOLE_D} mm (M2.5 clearance), from the PicoBalancer DXF")
  (attr exclude_from_pos_files exclude_from_bom)
  (property "Reference" "REF**" (at 0 -2.5 0) (layer "F.SilkS") (hide yes)
    (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "{HOLE_FP}" (at 0 2.5 0) (layer "F.Fab") (hide yes)
    (effects (font (size 1 1) (thickness 0.15))))
  (fp_circle (center 0 0) (end {HOLE_D / 2 + 0.25:.3f} 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
  (pad "" np_thru_hole circle (at 0 0) (size {HOLE_D} {HOLE_D}) (drill {HOLE_D}) (layers "*.Cu" "*.Mask"))
)
""")


def hole(board, ref, x, y):
    fp = pcbnew.FootprintLoad(LIB_MECH, HOLE_FP)
    fp.SetFPID(pcbnew.LIB_ID("KD_Mechanical", HOLE_FP))
    fp.SetReference(ref)
    fp.SetPosition(pt(x, y))
    board.Add(fp)


def dxf_circles():
    """(x, y_board, d) of every CIRCLE in the DXF; DXF y -> board y = -(y + 121)."""
    lines = [l.strip() for l in open(DXF)]
    out = []
    for i, l in enumerate(lines):
        if l == "CIRCLE" and lines[i - 1] == "0":
            kv, j = {}, i + 1
            while j < len(lines) - 1 and lines[j] != "0":
                kv[lines[j]] = lines[j + 1]
                j += 2
            out.append((float(kv["10"]), -(float(kv["20"]) + 121.0), 2 * float(kv["40"])))
    return out


KD_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), SHARED_LIBS))
STOCK_FP = next(p for p in ("C:/Program Files/KiCad/10.0/share/kicad/footprints", "/usr/share/kicad/footprints")
                if os.path.isdir(p))


# render models for the parts without a stock KiCad model (Libraries/tools/gen_3d.py, 6 Dec): ref -> (model, keep stock?)
KD_MODELS = {"U5": ("TI_RWL0009A_VQFN-HR-9", False), "F1": ("Littelfuse_1812L", False), "F2": ("Littelfuse_1812L", False),
             "J5": ("GCT_USB4235_Vertical", False), "SW1": ("NKK_AS12AP", False),
             "U1": ("RPi_Pico_W_on_sockets", True)}          # U1: the module on top of the two stock socket models


def add_models(board):
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if r in KD_MODELS:
            name, keep = KD_MODELS[r]
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = "${KIPRJMOD}/../Libraries/3dmodels/KD_3D.3dshapes/" + name + ".wrl"
            if not keep:
                fp.Models().clear()
            fp.Models().push_back(m)


def place_parts(board):
    """Load every BOM footprint (except bought-only lines), place it per design.PLACEMENT and assign pad nets."""
    netmap = {}
    for net, conns in build_nets().items():
        for r, p in conns:
            netmap[(r, p)] = net
    nets = {}
    for net in sorted(set(netmap.values())):
        ni = pcbnew.NETINFO_ITEM(board, net)
        board.Add(ni)
        nets[net] = ni
    placed, missing_pads = 0, []
    for refs, val, sym, fpid, _role in BOM:
        if sym == "-":
            continue
        lib, name = fpid.split(":")
        path = os.path.join(KD_DIR if lib.startswith("KD_") else STOCK_FP, f"{lib}.pretty")
        for ref in refs.split():
            fp = pcbnew.FootprintLoad(path, name)
            if fp is None:
                raise SystemExit(f"{ref}: footprint {fpid} not found")
            fp.SetFPID(pcbnew.LIB_ID(lib, name))
            fp.SetReference(ref)
            fp.SetValue(VALUES.get(ref, val.split(" (")[0].split(",")[0]))
            x, y, rot = PLACEMENT[ref]
            fp.SetPosition(pt(x, y))
            fp.SetOrientationDegrees(rot)
            if ref in DNP:
                fp.SetDNP(True)
            board.Add(fp)
            pads = {pd.GetNumber() for pd in fp.Pads()}
            for pd in fp.Pads():
                n = netmap.get((ref, pd.GetNumber()))
                if n:
                    pd.SetNet(nets[n])
            missing_pads += [f"{r}.{p}" for (r, p) in netmap if r == ref and p not in pads]
            placed += 1
    if missing_pads:
        raise SystemExit(f"netlist pins without a pad: {missing_pads}")
    return placed


# Silkscreen (5 Dec 2026): the drone frame's silk_pass and rules (AGENTS.md 5a, PLACEMENT_GUIDELINES section 5; the
# test board loads it the same way): silk boxes round every passive and IC, values 0.7 mm along the part's long side,
# DNP parts print DNP, IC / connector names 1.0 mm horizontal, block titles 1.2 mm bold following their blocks (from
# the courtyards), board title 3.0 mm bold, reference designators on Fab at the value spots (two assembly PDFs).
# ---------------------------------------------------------------------------
DRONE = os.path.normpath(os.path.join(ROOT, "..", "Drone_1S_Pico2W", "tools"))
SILK_SIZES = {"value": 0.7, "pin": 0.7, "ic": 1.0, "connector": 1.0}
SILK_BLOCKS = {"CHARGER": "U6 L1 C20 C21 C22 C23 C24 C25 C26 C27 R15 R16 R17 R18 R19 D1 R20 R36 TH1",
               "BOOST 5V1": "U5 L2 C14 C15 C16 C17 C18 C19 R11 R12",
               "PICO SWITCH": "U7 D2 C28 C29 R21 R22 R23 R24",
               "MOTOR L": "U3 C6 C8 C10 R8", "MOTOR R": "U4 C7 C9 C11 R9",
               "IMU": "U2 Y1 C1 C2 C3 C4 C5 R1 R2 R3 R4 R5 R6 R7 TP1 TP2",
               "CELL PROTECTION": "F1 Q1 Q3 R28 R30 R32 F2 Q2 Q4 R29 R31 R33"}
#   (no BATTERY SENSE title: the right column has no free 1.2 mm spot; its values identify the VBAT / 2 divider)


def _drone():
    import importlib.util
    mine = {k: sys.modules.pop(k) for k in ("design", "parts", "gen_libs", "dxf_import", "router") if k in sys.modules}
    sys.path.insert(0, DRONE)                      # the frame generator's own imports (its design.py, not ours)
    try:
        spec = importlib.util.spec_from_file_location("drone_gen_pcb", os.path.join(DRONE, "gen_pcb.py"))
        dp = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dp)
    finally:
        sys.path.remove(DRONE)
        for k in ("design", "parts", "gen_libs", "dxf_import", "router"):
            sys.modules.pop(k, None)
        sys.modules.update(mine)
    return dp


def sc(x, y):
    """Board coordinates (centre origin, y down) -> the drone generator's coordinates (its to_kicad: 150 + x, 100 - y)."""
    kx, ky = to_kicad(x, y)
    return kx - 150.0, 100.0 - ky


def silk_pass(board):
    dp = _drone()
    ics = ("U2", "U3", "U4", "U5", "U6", "U7")
    anchor, prefer = dp.silk_boxes(board, ics, SILK_SIZES["value"])
    labels = {"U1": "", "BT1": "", "BT2": "", "J5": "", "SW1": "", "J7": "", "J8": "",
              "U2": "U2 BNO086", "U3": "U3 MP6550", "U4": "U4 MP6550", "U5": "U5 TPS61235P", "U6": "U6 BQ25606",
              "U7": "U7 TPS22810", "TH1": "NTC", "TP1": "BOOT", "TP2": "GND",
              "D1": "CHG", "D3": "PWR", "D4": "USER"}                     # LEDs named by meaning (rule 34)
    pin = SILK_SIZES["pin"]
    # (cell polarity: the Keystone 1042 footprints print their own + / - at the contacts)
    pad_labels = [("SW1", 1, "ON", "F", pin), ("SW1", 3, "OFF", "F", pin)]   # slide toward pin 1 (BAT) = ON
    fixed = [("USB-C", "F", *sc(0.0, -98.3), SILK_SIZES["connector"], False, 0)]
    late = [((f"{PROJECT.upper()} V{REVISION.replace('.', '')[:2].rjust(2, '0')}", PROJECT.upper()), "F",
              [sc(0.0, y)[0] for y in (15.6, 15.3, 15.9, 16.5)], [sc(0.0, y)[1] for y in (15.6, 15.3, 15.9, 16.5)], 3.0, True, 0)]
    for title, refs in SILK_BLOCKS.items():          # (after the board title: it takes the band above the Pico first)
        xs, ys = dp.block_spots(board, refs, title=title)
        late.append((title, "F", xs, ys, 1.2, True, 0))
    record = {}
    w, h = BOARD_W / 2, BOARD_H / 2
    failed = dp.silk_pass(board, [sc(-w, -h), sc(w, -h), sc(w, h), sc(-w, h)], labels=labels, dnp=DNP, fixed=fixed,
                          pad_labels=pad_labels, late=late, record=record, fixed_sizes=SILK_SIZES, ink_box=True,
                          anchor=anchor, prefer=prefer,
                          force={"C17", "C18"},   # boost output caps: every value above its cap (user 5 Dec), checked visually
                          horizontal={*ics, "TH1", "TP1", "TP2"},
                          no_pin1={"BT1", "BT2", "J5", "SW1", "U1", "TH1", "J7", "J8"})
    # (J7 / J8 wire pads: the footprint prints its own pin names, the Pololu encoder-cable order)
    dp.silk_designators(board, record)
    return failed


def antenna_keepout(board):
    """Rule area under the Pico W antenna on both copper layers: no tracks, vias, pads or pour."""
    x0, y0, x1, y1 = ANTENNA_KEEPOUT
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        (z.SetDoNotAllowZoneFills if hasattr(z, "SetDoNotAllowZoneFills") else z.SetDoNotAllowCopperPour)(True)
        z.SetDoNotAllowPads(True)
        z.SetDoNotAllowFootprints(True)               # 5 Dec: no parts under the antenna either
        z.SetLayer(layer)
        z.SetZoneName("Pico W antenna keep-out")
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(pt(x, y))
        board.Add(z)
    rect(board, x0, y0, x1, y1, pcbnew.Cmts_User, 0.1)
    text(board, "ANTENNA KEEP-OUT", (x0 + x1) / 2, (y0 + y1) / 2, pcbnew.Cmts_User, 1.0)
    rect(board, x0, y0, x1, y1, pcbnew.F_SilkS, 0.1)        # for reference on the board (as the test board, 5 Dec)
    text(board, "ANTENNA", (x0 + x1) / 2, (y0 + y1) / 2, pcbnew.F_SilkS, 1.2).SetBold(True)


def xtal_guard(board):
    """BNO086 crystal guard (design.XTAL_GUARD, the area away from the BNO086): top GND pour (priority over the board pour), bottom rule area with no
    tracks (pour and vias allowed), GND via fence on its left, top and bottom edges (the right side stays open for XIN / XOUT to the BNO086), clear of other pads and parts, DRC rule file keeping
    other nets' tracks out on top."""
    x0, y0, x1, y1 = XTAL_GUARD
    gnd = board.FindNet("GND")
    corners = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))

    def zone(layer, rule):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetZoneName("XTAL guard")
        if rule:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(False)
            (z.SetDoNotAllowZoneFills if hasattr(z, "SetDoNotAllowZoneFills") else z.SetDoNotAllowCopperPour)(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
        else:
            z.SetNet(gnd)
            z.SetAssignedPriority(1)
            z.SetLocalClearance(MM(0.25))
            z.SetMinThickness(MM(0.25))
            z.SetThermalReliefGap(MM(0.3))
            z.SetThermalReliefSpokeWidth(MM(0.4))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)       # solid GND to the crystal caps
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in corners:
            ol.Append(pt(x, y))
        board.Add(z)
    zone(pcbnew.F_Cu, False)
    zone(pcbnew.B_Cu, True)
    rect(board, x0, y0, x1, y1, pcbnew.Cmts_User, 0.1)
    text(board, "XTAL GUARD", (x0 + x1) / 2, y0 - 0.8, pcbnew.Cmts_User, 0.8)
    # fence: 0.6 / 0.3 GND vias every ~1 mm, 0.45 mm inside the edge; skip spots near other copper or inside parts
    pads, crt = [], []
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            bb = pd.GetBoundingBox()
            pads.append((pd.GetNetname(), pcbnew.ToMM(bb.GetX()) - 150, pcbnew.ToMM(bb.GetY()) - 105,
                         pcbnew.ToMM(bb.GetRight()) - 150, pcbnew.ToMM(bb.GetBottom()) - 105))
        if fp.GetReference().startswith("H"):
            continue
        fp.BuildCourtyardCaches()
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            b = c.BBox()
            crt.append((fp.GetReference(), pcbnew.ToMM(b.GetX()) - 150, pcbnew.ToMM(b.GetY()) - 105, pcbnew.ToMM(b.GetRight()) - 150,
                        pcbnew.ToMM(b.GetBottom()) - 105))
    i = 0.45
    ex0, ey0, ex1, ey1 = x0 + i, y0 + i, x1 - i, y1 - i
    # left column (user 5 Dec: a vertical row of GND vias on the left of the 22 pF caps): 0.1 mm inside the edge, past
    # the caps' GND pads (same net, so only kept off the pads), clear of U3's OUT2 drop outside the guard
    lx = x0 + 0.1
    spots = []
    for (ax, ay), (bx, by) in (((lx, ey1), (lx, ey0)), ((ex0, ey0), (ex1, ey0)), ((ex0, ey1), (ex1, ey1))):
        # left, top and bottom only: the right side faces the BNO086, where XIN / XOUT leave for U2 pins 27 / 26
        n = max(1, round(((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5 / 1.0))
        spots += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n + 1)]
    placed = []
    for x, y in spots:
        if any(px0 - m < x < px1 + m and py0 - m < y < py1 + m
               for net, px0, py0, px1, py1 in pads for m in [0.32 if net == "GND" else 0.6]):
            continue                                   # 0.3 radius + 0.25 clearance (+ a little); GND pads: no overlap
        if any(cx0 - 0.1 < x < cx1 + 0.1 and cy0 - 0.1 < y < cy1 + 0.1
               for ref, cx0, cy0, cx1, cy1 in crt if not (x == lx and ref in XTAL_CAPS)):
            continue                                   # the left column may touch the crystal caps' courtyard margin
        if any((x - u) ** 2 + (y - v) ** 2 < 0.95 ** 2 for u, v in placed):
            continue
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(MM(0.6))
        v.SetDrill(MM(0.3))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(gnd)
        board.Add(v)
        placed.append((x, y))
    nets = " && ".join(f"A.NetName != '{n}'" for n in XTAL_NETS)
    with open(os.path.join(os.path.dirname(PCB), f"{PROJECT}.kicad_dru"), "w") as f:
        f.write("(version 1)\n"
                "# BNO086 crystal guard (tools/gen_pcb.py xtal_guard): only the crystal nets and GND inside on top;\n"
                "# the bottom has a no-tracks rule area\n"
                f"(rule \"xtal guard\"\n  (condition \"A.Type == 'Track' && A.intersectsArea('XTAL guard') && {nets}\")\n"
                "  (constraint disallow track))\n")
    print(f"crystal guard: {len(placed)} fence vias")
    return placed


def add_routes(board):
    """Tracks and vias from routes.py (hand routing, board coordinates)."""
    import importlib
    import routes
    importlib.reload(routes)
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
    missing = set()
    for net, layer, w, pts in routes.TRACKS:
        ni = board.FindNet(net)
        if ni is None:
            missing.add(net)
            continue
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(pt(*a))
            t.SetEnd(pt(*b))
            t.SetWidth(MM(w))
            t.SetLayer(lay[layer])
            t.SetNet(ni)
            board.Add(t)
    for net, x, y, d, drill in routes.VIAS:
        ni = board.FindNet(net)
        if ni is None:
            missing.add(net)
            continue
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(MM(d))
        v.SetDrill(MM(drill))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(ni)
        board.Add(v)
    for net, layer, pts in getattr(routes, "ZONES", []):     # local copper areas: solid, over the GND pour
        ni = board.FindNet(net)
        if ni is None:
            missing.add(net)
            continue
        z = pcbnew.ZONE(board)
        z.SetLayer(lay[layer])
        z.SetNet(ni)
        z.SetAssignedPriority(2)
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(pt(x, y))
        board.Add(z)
    for ref, n in getattr(routes, "PAD_SOLID", []):
        for pd in board.FindFootprintByReference(ref).Pads():
            if pd.GetNumber() == n:
                pd.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    if missing:
        raise SystemExit(f"routes.py: unknown nets {sorted(missing)}")
    return len(routes.TRACKS), len(routes.VIAS)


POWER_NETS = {"BAT", "VBUS", "SYS", "PMID", "5V1", "VSW", "VSYS", "CELL1", "CELL2", "CELL1_F", "CELL2_F", "CHG_SW",
              "BOOST_SW", "M1_OUT1", "M1_OUT2", "M2_OUT1", "M2_OUT2", "GND"}
BUILD = os.path.join(ROOT, "build")


def _bbox(item):
    b = item.GetBoundingBox()
    return [pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom())]


def export_geom(board):
    """build/geometry.json for router.py: outline, pads, keep-outs, existing (hand-routed) tracks and vias, nets."""
    cu = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B"}
    pads = []
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            pads.append({"ref": fp.GetReference(), "pin": pd.GetNumber(), "net": pd.GetNetname(),
                         "layers": [n for l, n in cu.items() if pd.IsOnLayer(l)], "bbox": _bbox(pd)})
    keepouts = []
    for z in board.Zones():
        if z.GetIsRuleArea():
            ol = z.Outline().Outline(0)
            keepouts.append({"layers": [n for l, n in cu.items() if z.IsOnLayer(l)],
                             "pts": [(pcbnew.ToMM(ol.CPoint(i).x), pcbnew.ToMM(ol.CPoint(i).y))
                                     for i in range(ol.PointCount())]})
    tracks, vias = [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            vias.append({"net": t.GetNetname(), "x": pcbnew.ToMM(p.x), "y": pcbnew.ToMM(p.y), "d": pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))})
        else:
            a, b = t.GetStart(), t.GetEnd()
            tracks.append({"net": t.GetNetname(), "layer": cu[t.GetLayer()], "x1": pcbnew.ToMM(a.x), "y1": pcbnew.ToMM(a.y),
                           "x2": pcbnew.ToMM(b.x), "y2": pcbnew.ToMM(b.y), "w": pcbnew.ToMM(t.GetWidth())})
    x0, y0 = to_kicad(-BOARD_W / 2, -BOARD_H / 2)
    x1, y1 = to_kicad(BOARD_W / 2, BOARD_H / 2)
    nets = {n: {"pins": c, "power": n in POWER_NETS} for n, c in build_nets().items()}
    os.makedirs(BUILD, exist_ok=True)
    json.dump({"outline": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "pads": pads, "shapes": [], "keepouts": keepouts,
               "tracks": tracks, "vias": vias, "nets": nets}, open(os.path.join(BUILD, "geometry.json"), "w"))
    print(f"geometry: {len(pads)} pads, {len(tracks)} tracks, {len(vias)} vias, {len(keepouts)} keep-outs")


def import_routes(board):
    data = json.load(open(os.path.join(BUILD, "routes.json")))
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
    for t in data["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(MM(t["x1"]), MM(t["y1"])))
        tr.SetEnd(pcbnew.VECTOR2I(MM(t["x2"]), MM(t["y2"])))
        tr.SetWidth(MM(t["w"]))
        tr.SetLayer(lay[t["layer"]])
        tr.SetNet(board.FindNet(t["net"]))
        board.Add(tr)
    for v in data["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(MM(v["x"]), MM(v["y"])))
        via.SetWidth(MM(v["d"]))
        via.SetDrill(MM(v["drill"]))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(board.FindNet(v["net"]))
        board.Add(via)
    # the router works on pad bounding boxes: a track end inside a round pad's box but outside its copper is
    # extended to the pad centre (same layer, same net)
    lay_of = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B"}
    pads = [(pd, _bbox(pd)) for fp in board.GetFootprints() for pd in fp.Pads() if pd.GetNetname()]
    fixed = 0
    for t in data["tracks"]:
        for x, y in ((t["x1"], t["y1"]), (t["x2"], t["y2"])):
            for pd, (x0, y0, x1, y1) in pads:
                if pd.GetNetname() != t["net"] or not (x0 <= x <= x1 and y0 <= y <= y1):
                    continue
                if not pd.IsOnLayer(lay[t["layer"]]):
                    continue
                if pd.HitTest(pcbnew.VECTOR2I(MM(x), MM(y))):
                    break
                c = pd.GetPosition()
                tr = pcbnew.PCB_TRACK(board)
                tr.SetStart(pcbnew.VECTOR2I(MM(x), MM(y)))
                tr.SetEnd(c)
                tr.SetWidth(MM(min(t["w"], 0.25)))
                tr.SetLayer(lay[t["layer"]])
                tr.SetNet(board.FindNet(t["net"]))
                board.Add(tr)
                fixed += 1
                break
    print(f"router: {len(data['tracks'])} segments, {len(data['vias'])} vias; failed {data['failed']}; "
          f"{fixed} ends extended to pad centres")


def gnd_pours(board):
    """GND pour on both copper layers over the whole board (0.25 mm clearance, thermal reliefs on pads)."""
    x0, y0 = to_kicad(-BOARD_W / 2, -BOARD_H / 2)
    x1, y1 = to_kicad(BOARD_W / 2, BOARD_H / 2)
    gnd = board.FindNet("GND")
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(MM(0.25))
        z.SetMinThickness(MM(0.25))
        z.SetThermalReliefGap(MM(0.3))
        z.SetThermalReliefSpokeWidth(MM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(pcbnew.VECTOR2I(MM(x), MM(y)))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def from_kicad(x, y):
    ox, oy = to_kicad(0, 0)
    return x - ox, y - oy


STITCH_PITCH = 3.0          # mm grid for GND stitching vias
STITCH_EXEMPT = {"U1", "BT1", "BT2"}   # parts that sit over the board on sockets / plastic bodies: vias allowed under them


def stitch_vias(board):
    """GND stitching vias (0.6 / 0.3 mm) on a STITCH_PITCH grid wherever both GND pours fully cover the via with
    0.3 mm to spare (so the via is >= 0.55 mm from other-net copper), away from the board edge, hole keep-outs,
    part bodies (except STITCH_EXEMPT) and other drills. Ties the top and bottom pours together for low ground
    impedance and return current paths; the pours are refilled after."""
    gnd = board.FindNet("GND")
    by_layer = {}
    for z in board.Zones():
        if z.GetNetCode() == gnd.GetNetCode() and not z.GetIsRuleArea():
            by_layer.setdefault(z.GetLayer(), []).append(z.GetFilledPolysList(z.GetLayer()))
    keep = []                                            # rectangles (x0, y0, x1, y1) in board mm
    for fp in board.GetFootprints():
        if fp.GetReference() in STITCH_EXEMPT:
            continue
        bb = fp.GetBoundingBox(False)
        a = from_kicad(bb.GetLeft() / 1e6, bb.GetTop() / 1e6)
        b = from_kicad(bb.GetRight() / 1e6, bb.GetBottom() / 1e6)
        keep.append((min(a[0], b[0]) - 0.3, min(a[1], b[1]) - 0.3, max(a[0], b[0]) + 0.3, max(a[1], b[1]) + 0.3))
    k = HOLE_KEEPOUT / 2
    for x, y in HOLES:
        keep.append((x - k, y - k, x + k, y + k))
    for x, y, d in CLAMP_HOLES:
        keep.append((x - 2.5, y - 2.5, x + 2.5, y + 2.5))
    drills = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            drills.append(from_kicad(p.x / 1e6, p.y / 1e6))
    for pd in board.GetPads():
        if pd.GetDrillSize().x > 0:
            p = pd.GetPosition()
            drills.append(from_kicad(p.x / 1e6, p.y / 1e6) + (pd.GetDrillSize().x / 2e6,))

    def covered(x, y, r=0.6):
        ring = [(x, y)] + [(x + r * math.cos(a), y + r * math.sin(a)) for a in [i * math.pi / 6 for i in range(12)]]
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            for px, py in ring:
                v = pt(px, py)
                if not any(f.Contains(v) for f in by_layer.get(layer, [])):
                    return False
        return True

    n = 0
    w, h = BOARD_W / 2 - 1.0, BOARD_H / 2 - 1.0
    y = -h
    while y <= h:
        x = -w
        while x <= w:
            if (not any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in keep)
                    and all(math.hypot(x - d[0], y - d[1]) >= 1.0 + (d[2] if len(d) > 2 else 0) for d in drills)
                    and covered(x, y)):
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(pt(x, y))
                v.SetWidth(MM(0.6))
                v.SetDrill(MM(0.3))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(gnd)
                board.Add(v)
                drills.append((x, y))
                n += 1
            x += STITCH_PITCH
        y += STITCH_PITCH
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    print(f"stitch: {n} GND vias ({STITCH_PITCH} mm grid)")
    return n


def main():
    write_hole_fp()
    board = pcbnew.BOARD()
    board.GetDesignSettings().SetBoardThickness(MM(1.6))
    tb = board.GetTitleBlock()
    tb.SetTitle(PROJECT)
    tb.SetRevision(REVISION)
    tb.SetDate(DATE)
    tb.SetComment(0, "Stage 3: placement (KiCad-Designs/PicoBalancer)")
    w, h = BOARD_W / 2, BOARD_H / 2
    rect(board, -w, -h, w, h, pcbnew.Edge_Cuts, 0.1)
    for i, (x, y) in enumerate(HOLES):
        hole(board, f"H{i + 1}", x, y)
        k = HOLE_KEEPOUT / 2
        rect(board, x - k, y - k, x + k, y + k, pcbnew.Cmts_User)
        c = pcbnew.PCB_SHAPE(board)                   # M2.5 head keep-out: housing >= 7.5 mm from the hole centre
        c.SetShape(pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(pt(x, y))
        c.SetEnd(pt(x + BOLT_KEEPOUT_R, y))
        c.SetLayer(pcbnew.Dwgs_User)
        c.SetWidth(MM(0.1))
        board.Add(c)
    cx, cy = HOLDER_CHANNEL["x"], HOLDER_CHANNEL["y"]
    rect(board, cx[0], cy[0], cx[1], cy[1], pcbnew.Dwgs_User, 0.05)
    for i, (x, y, d) in enumerate(CLAMP_HOLES):           # battery-clamp bolts (Fusion PCB body, user)
        hole(board, f"H{len(HOLES) + i + 1}", x, y)
    px0, py0, px1, py1 = COVER_PILLAR
    rect(board, px0, py0, px1, py1, pcbnew.Dwgs_User, 0.1)
    text(board, "cover pillar", 0, -71, pcbnew.Dwgs_User, 0.9)
    (ex0, ex1), (ey0, ey1) = ENCODER_ZONE
    for sx in (-1, 1):
        rect(board, sx * ex0, ey0, sx * ex1, ey1, pcbnew.Dwgs_User, 0.05)
    text(board, "encoder connectors (on motors)", 0, 108, pcbnew.Dwgs_User, 1.2)
    # (board title: silk_pass, rule-31 size, 5 Dec)
    n_parts = place_parts(board)
    add_models(board)
    antenna_keepout(board)
    xtal_guard(board)
    if "place" in sys.argv:                          # placement review: no copper (routes follow the new placement)
        n_tr = n_via = 0
    else:
        n_tr, n_via = add_routes(board)
    print(f"routes: {n_tr} tracks, {n_via} vias")
    silk_pass(board)
    if "geom" in sys.argv:
        export_geom(board)
    if "finish" in sys.argv:
        import_routes(board)
        gnd_pours(board)
    elif "place" not in sys.argv:                    # hand-routed blocks: GND pours top / bottom, all zones filled
        gnd_pours(board)
        stitch_vias(board)
    board.Save(PCB)
    def table(name, libs, ext):
        rows = [f'  (lib (name "{n}")(type "KiCad")(uri "${{KIPRJMOD}}/../Libraries/{n}{ext}")(options "")(descr ""))'
                for n in libs]
        with open(os.path.join(ROOT, name), "w") as f:
            f.write("\n".join([f"({name.replace('-', '_')}", "  (version 7)"] + rows + [")"]) + "\n")
    table("fp-lib-table", ("KD_Mechanical", "KD_Power", "KD_Sensors", "KD_Modules", "KD_Connectors", "KD_Switches"), ".pretty")
    table("sym-lib-table", ("KD_Power", "KD_Sensors", "KD_Modules"), ".kicad_sym")
    with open(os.path.join(ROOT, "sym-lib-table")) as f:            # + the schematic's generated rail symbols
        t = f.read().rstrip().rstrip(")")
    with open(os.path.join(ROOT, "sym-lib-table"), "w") as f:
        f.write(t + '  (lib (name "PB_Power")(type "KiCad")(uri "${KIPRJMOD}/PB_Power.kicad_sym")(options "")(descr "rail symbols (tools/gen_schematic.py)"))\n)\n')
    if not os.path.exists(PRO):
        json.dump({"meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1}, "board": {}, "sheets": [],
                   "boards": [], "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []}},
                  open(PRO, "w"), indent=2)
    # check: every board hole matches a DXF circle (0.01 mm, same diameter), and the counts agree
    dx = dxf_circles()
    bad = [h_ for h_ in HOLES if not any(abs(h_[0] - x) < 0.01 and abs(h_[1] - y) < 0.01 and abs(d - HOLE_D) < 0.01
                                          for x, y, d in dx)]
    print(f"{n_parts} parts placed; {len(HOLES)} holes, {len(dx)} DXF circles, outline {BOARD_W} x {BOARD_H}: "
          + ("IMPORT OK" if not bad and len(dx) == len(HOLES) else f"IMPORT FAIL {bad}"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
