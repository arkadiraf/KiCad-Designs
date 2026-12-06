#!/usr/bin/python3
"""
Generate the bare boards (run with the system interpreter, which has pcbnew):

    /usr/bin/python3 gen_pcb.py            # both boards
    /usr/bin/python3 gen_pcb.py frame|fc
    gen_pcb.py fc geom                     # FC with nets + hand routes (routes_fc.py) -> build/fc_geometry.json
    gen_pcb.py fc finish                   # ... + router output build/fc_routes.json + GND pours, then DRC
(Windows: "C:/Program Files/KiCad/10.0/bin/python.exe")

Each board gets: .kicad_pro (rules), .kicad_pcb (outline, holes, fixed pads,
placement guides on Dwgs.User = top side / Cmts.User = bottom side), and a DRC
report in ../build/<board>_drc.txt.
"""

import json
import math
import re
import os
import subprocess
import sys

import pcbnew

import dxf_import
from gen_libs import gen_lib                      # shared library generator (Libraries/tools)
PICO_TP, PICO_SWD = gen_lib.PICO_TP, gen_lib.PICO_SWD
from design import (FRAME_BOM, FRAME_PLACE, FRAME_MOTOR_BLOCKS, FRAME_USB_TAB, FC, FRAME, SHARED_LIBS, DECK_LEFT, DECK_RIGHT, B2B, B2B_PIN_X, FRAME_CONN, MOTORS, MOTOR_NAMES, MOTOR_SPIN, SCAD, ESC_PAD, TAB_PAD_SIZE, TAB_PAD_X,
                    REVISION, DATE, to_kicad, uid, ORIGIN_X, ORIGIN_Y)
import fc_design

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
BUILD = os.path.join(ROOT, "build")
KFP = next(p for p in ("C:/Program Files/KiCad/10.0/share/kicad/footprints", "/usr/share/kicad/footprints")
           if os.path.isdir(p))

KICAD_CLI = next((p for p in ("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe", "/usr/bin/kicad-cli") if os.path.isfile(p)),
                 "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe")   # Windows install, or the KiCad 10 Linux rootfs
mm = pcbnew.FromMM


def V(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def VS(x, y):
    """scad (x forward, y left) -> KiCad board coordinates."""
    return V(*to_kicad(x, y))


# ---------------------------------------------------------------------------
# project file (rules = AGENTS.md section 6, strictest fab)
# ---------------------------------------------------------------------------
def write_project(path, power_patterns=()):
    nc = lambda name, w, vd, vdr: {
        "name": name, "clearance": 0.2, "track_width": w, "via_diameter": vd, "via_drill": vdr,
        "microvia_diameter": 0.3, "microvia_drill": 0.1, "diff_pair_gap": 0.25,
        "diff_pair_width": 0.2, "diff_pair_via_gap": 0.25, "bus_width": 12, "wire_width": 6,
        "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
        "schematic_color": "rgba(0, 0, 0, 0.000)"}
    pro = {
        "board": {"design_settings": {
            "defaults": {"board_outline_line_width": 0.1, "copper_line_width": 0.2,
                         "copper_text_size_h": 1.5, "copper_text_size_v": 1.5,
                         "copper_text_thickness": 0.3, "silk_line_width": 0.15,
                         "silk_text_size_h": 1.0, "silk_text_size_v": 1.0,
                         "silk_text_thickness": 0.15},
            "rules": {"min_clearance": 0.15, "min_track_width": 0.15,
                      "min_via_annular_width": 0.1, "min_via_diameter": 0.5,
                      "min_through_hole_diameter": 0.3, "min_hole_to_hole": 0.25,
                      "min_hole_clearance": 0.26, "min_copper_edge_clearance": 0.4,
                      "min_silk_clearance": 0.0, "min_text_height": 0.6,
                      "min_text_thickness": 0.1, "solder_mask_to_copper_clearance": 0.0},
            "track_widths": [0.0, 0.25, 0.4, 0.5, 1.0, 2.0],
            "via_dimensions": [{"diameter": 0.0, "drill": 0.0},
                               {"diameter": 0.6, "drill": 0.3},
                               {"diameter": 0.8, "drill": 0.4}],
            "rule_severities": {"silk_overlap": "ignore", "silk_over_copper": "warning",
                                "lib_footprint_issues": "ignore",
                                "lib_footprint_mismatch": "ignore",
                                # FC SW1 (B3U-1000PM-B) boss hole sits under the Pico's courtyard: an unplated
                                # 0.8 mm hole under the module's bare underside, ~6 mm from TP1 - reported as a
                                # warning (listed by finish()), not an error.
                                "npth_inside_courtyard": "warning"},
        }},
        "meta": {"filename": os.path.basename(path), "version": 1},
        "net_settings": {
            "classes": [nc("Default", 0.25, 0.6, 0.3), nc("Power", 0.5, 0.8, 0.4)],
            "meta": {"version": 3}, "net_colors": None, "netclass_assignments": None,
            "netclass_patterns": [{"netclass": "Power", "pattern": p} for p in power_patterns],
        },
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "sheets": [[uid(os.path.basename(path) + "-root"), ""]],
        "text_variables": {},
    }
    with open(path, "w") as f:
        json.dump(pro, f, indent=2)


# ---------------------------------------------------------------------------
# drawing helpers
# ---------------------------------------------------------------------------
def shape(board, kind, layer, w=0.1, fill=False):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(kind)
    s.SetLayer(layer)
    s.SetWidth(mm(w))
    if fill:
        s.SetFilled(True)
    board.Add(s)
    return s


def seg(board, a, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = shape(board, pcbnew.SHAPE_T_SEGMENT, layer, w)
    s.SetStart(a)
    s.SetEnd(b)


def arc(board, a, m, b, layer=pcbnew.Edge_Cuts, w=0.1):
    s = shape(board, pcbnew.SHAPE_T_ARC, layer, w)
    s.SetArcGeometry(a, m, b)


def circle(board, c, r, layer, w=0.1):
    s = shape(board, pcbnew.SHAPE_T_CIRCLE, layer, w)
    s.SetCenter(c)
    s.SetEnd(pcbnew.VECTOR2I(c.x + mm(r), c.y))


def poly(board, pts, layer, w=0.1):
    for i in range(len(pts)):
        seg(board, pts[i - 1], pts[i], layer, w)


def rect_s(cx, cy, l, w, ang=0.0):
    """Rectangle corners in scad coordinates (centre, length along ang, width)."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [VS(cx + c * u - s * v, cy + s * u + c * v)
            for u, v in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))]


def text(board, txt, p, layer, size=1.0, thick=0.15, rot=0, bold=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetBold(bold)
    t.SetText(txt)
    t.SetPosition(p)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(thick))
    if rot:
        t.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    if layer in (pcbnew.B_SilkS, pcbnew.B_Cu, pcbnew.B_Fab):
        t.SetMirrored(True)
    board.Add(t)


def load_fp(lib, name):
    """Stock KiCad library, or a shared KD_* library (KiCad-Designs/Libraries)."""
    base = os.path.join(ROOT, SHARED_LIBS) if lib.startswith("KD_") else KFP
    fp = pcbnew.FootprintLoad(os.path.join(base, f"{lib}.pretty"), name)
    if fp is None:
        raise RuntimeError(f"footprint {lib}:{name} not found" + (" - run Libraries/tools/gen_lib.py" if lib.startswith("KD_") else ""))
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def rule_area(board, pts, layer, name):
    """Keep-out: no tracks, vias, pads or pours on `layer`."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetLayer(layer)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(True)
    z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowFootprints(False)
    z.SetZoneName(name)
    o = z.Outline()
    o.NewOutline()
    for p in pts:
        o.Append(p.x, p.y)
    board.Add(z)


def place_b2b(board, lib, name, ref, value, row_sign, bottom, row_y=None):
    """Place a 1x10 board-to-board part so that pad k sits at scad
    (B2B_PIN_X[k-1], row_sign * row_y), on the given side. Tries the four
    orientations and keeps the one that matches (asserted)."""
    y = row_sign * (B2B["row_y"] if row_y is None else row_y)
    want = {str(k + 1): VS(B2B_PIN_X[k], y) for k in range(B2B["pins"])}
    fp = load_fp(lib, name)
    fp.SetReference(ref)
    fp.SetValue(value)
    board.Add(fp)                       # KiCad 7: Flip() needs the parent board
    if bottom:
        fp.Flip(fp.GetPosition(), True)
    tgt = VS(0.5 * (B2B_PIN_X[0] + B2B_PIN_X[-1]), y)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        pads = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        mid = pcbnew.VECTOR2I((pads["1"].x + pads["10"].x) // 2, (pads["1"].y + pads["10"].y) // 2)
        fp.Move(pcbnew.VECTOR2I(tgt.x - mid.x, tgt.y - mid.y))
        got = {p.GetNumber(): p.GetPosition() for p in fp.Pads()}
        # SMD sockets alternate pads either side of the pin line: check along the row exactly
        if all(abs(got[k].x - want[k].x) < mm(0.01) for k in want) and \
           all(abs(got[k].y - want[k].y) < mm(2.0) for k in want):
            assert all(p.IsOnLayer(pcbnew.B_Cu if bottom else pcbnew.F_Cu) for p in fp.Pads())
            return fp
    raise AssertionError(f"{ref}: no orientation puts pin k at x = 9 - 2(k-1)")


def poly_set(pts_mm):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    for x, y in pts_mm:
        kx, ky = to_kicad(x, y)
        s.Append(mm(kx), mm(ky))
    return s


def capsule(p, q, r, n=24):
    """Stadium between scad points p and q, radius r, as a point list."""
    a = math.atan2(q[1] - p[1], q[0] - p[0])
    pts = [(q[0] + r * math.cos(a - math.pi / 2 + math.pi * i / n), q[1] + r * math.sin(a - math.pi / 2 + math.pi * i / n)) for i in range(n + 1)]
    pts += [(p[0] + r * math.cos(a + math.pi / 2 + math.pi * i / n), p[1] + r * math.sin(a + math.pi / 2 + math.pi * i / n)) for i in range(n + 1)]
    return pts


# KiCad 7 needs a POLYGON_MODE argument on the polygon booleans; KiCad 8+ dropped it.
_PM = (pcbnew.SHAPE_POLY_SET.PM_STRICTLY_SIMPLE,) if hasattr(pcbnew.SHAPE_POLY_SET, "PM_STRICTLY_SIMPLE") else ()


OUTLINE = None          # outline function of the board being built (fc_outline_pts / deck_outline_pts)


def board_outline_pts():
    return (OUTLINE or fc_outline_pts)()


def fc_outline_pts():
    """Minimum FC outline (scad points, closed polygon), see design.FC."""
    x0, x1, by = FC["band"]
    mx, my = FC["middle"]
    shape = poly_set([(x0, -by), (x1, -by), (x1, by), (x0, by)])
    shape.BooleanAdd(poly_set([(-mx, -my), (mx, -my), (mx, my), (-mx, my)]), *_PM)
    rx, ry = FC["ear_root"]
    for hx, hy in FC["holes"]:
        root = (math.copysign(rx, hx), math.copysign(ry, hy))
        shape.BooleanAdd(poly_set(capsule((hx, hy), root, FC["ear_r"])), *_PM)
    nw, nd = FC["notch"]
    pico_end = FC["pico_c"][0] + FC["pico_size"][0] / 2
    shape.BooleanSubtract(poly_set([(pico_end - nd, -nw / 2), (pico_end + 10, -nw / 2), (pico_end + 10, nw / 2), (pico_end - nd, nw / 2)]), *_PM)
    shape = shape.Fillet(mm(FC["fillet"]), mm(0.01))
    assert shape.OutlineCount() == 1 and shape.HoleCount(0) == 0
    o = shape.Outline(0)
    pts = []
    for i in range(o.PointCount()):
        v = o.CPoint(i)
        pts.append((pcbnew.ToMM(v.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(v.y)))
    return pts


def new_fp(board, ref, value, pos, name):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("Drone_1S_Board", name))   # drawn by this script, no library
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetPosition(pos)
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    for f in (fp.Reference(), fp.Value()):
        f.SetLayer(pcbnew.F_Fab)
    board.Add(fp)
    return fp


# KiCad 7 footprint items keep a footprint-relative copy (SetLocalCoord, FP_SHAPE); KiCad 8+ derive it.
_FP_SHAPE = getattr(pcbnew, "FP_SHAPE", pcbnew.PCB_SHAPE)


# ---------------------------------------------------------------------------
# Silkscreen for hand assembly (AGENTS.md section 5a; ported from PicoBalancer/tools/gen_pcb.py silk_pass, extended
# to parts on both sides):
# * R / C / L: the short VALUE on silk beside the part (DNP in brackets); ICs: the part name; other parts: the
#   reference or a label from `labels`. Each label goes to the first free spot around its part: no pad, other label,
#   foreign silk or (if possible) other part's courtyard, inside the outline with 0.5 mm margin; 1.0 mm text, then 0.8.
# * a 0.6 mm pin-1 dot outside pad 1 of every part with 3+ pads (stock triangles / ticks are too small to count);
#   a cathode bar outside pad 1 of every diode / LED (pad 1 = K in Device:D / Device:LED footprints).
# * bottom-side text is mirrored so it reads from below. Fixed titles / pin labels come in through `fixed`.
# All coordinates here are KiCad board mm.
# ---------------------------------------------------------------------------
def short_value(ref, val, dnp=False):
    import re
    v = val.replace(",", " ").split()[0] if val.strip() else ref
    if ref[:1] == "C":
        m = re.fullmatch(r"([\d.]+)([pnu])F?", v)
        if m:
            num, unit = float(m.group(1)), m.group(2)
            if unit == "u" and num < 1:
                num, unit = num * 1000, "n"
            v = f"{num:g}{unit}"
    elif ref[:1] == "R" and re.fullmatch(r"[\d.]+", v):
        v += "R"
    return "DNP" if dnp else v                    # rule 30: a DNP part prints DNP, no value


def _bbm(item):
    b = item.GetBoundingBox()
    return (pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))


def _hit(a, b, m=0.0):
    return not (a[2] + m <= b[0] or b[2] + m <= a[0] or a[3] + m <= b[1] or b[3] + m <= a[1])


def _in_poly(poly, x, y):
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _seg_d(px, py, a, b):
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy or 1e-12)))
    return math.hypot(px - x1 - t * dx, py - y1 - t * dy)


def _box_inside(poly, box, margin):
    pts = [(box[0], box[1]), (box[2], box[1]), (box[0], box[3]), (box[2], box[3]),
           ((box[0] + box[2]) / 2, box[1]), ((box[0] + box[2]) / 2, box[3])]
    if not all(_in_poly(poly, x, y) for x, y in pts):
        return False
    if any(box[0] < vx < box[2] and box[1] < vy < box[3] for vx, vy in poly):
        return False                              # an outline corner pokes into the label
    return all(min(_seg_d(x, y, a, b) for a, b in zip(poly, poly[1:] + poly[:1])) >= margin for x, y in pts[:4])


def _silk_text(board, txt, x, y, side, size, bold=False, ang=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(txt)
    t.SetLayer(pcbnew.B_SilkS if side == "B" else pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(0.15, size * 0.15)))
    t.SetBold(bold)
    t.SetMirrored(side == "B")
    t.SetKeepUpright(True)
    t.SetTextAngleDegrees(ang)
    t.SetPosition(V(x, y))
    return t


def silk_pass(board, outline_scad, labels=None, dnp=(), fixed=(), pad_labels=(), no_pin1=(), body_keepouts=(), late=(),
              pin_rows=(), prefer=None, horizontal=(), record=None, fixed_sizes=None, ink_box=False, anchor=None,
              force=()):
    """labels: ref -> silk text ("" = no label); fixed: (text, side, scad x, y, size, bold, angle) placed first, moved
    to the nearest free spot; pad_labels: (ref, pad, text, side, size): a short label next to that pad, outward from
    the part; no_pin1: refs without a pin-1 dot; body_keepouts: (side, ref): that part's F courtyard also blocks
    labels on `side` (parts drawn on one layer but hanging on the other, e.g. the ESCs). horizontal: refs whose label
    (IC / connector title) is only placed horizontally; when no horizontal spot is free it is reported, not rotated.
    record: a dict filled with ref -> the label text placed for that part (value / IC name), e.g. to put the reference
    designator on another layer at the same spot (two assembly PDFs). fixed_sizes: {"value", "ic", "connector", "pin"}
    -> one text size per category, never shrunk: a label that does not fit at its size is reported (for review).
    ink_box: measure a label by its printed glyphs (1.2 x height + stroke across the text line) instead of KiCad's text
    box, which includes the line spacing (~1.4 x height). anchor: {ref: (x0, y0, x1, y1) mm} box a `prefer` label is
    placed from (e.g. the part's silkscreen box), 0.1 mm out, instead of the footprint's bounding box."""
    import re
    labels = labels or {}
    prefer = prefer or {}
    no_pin1 = set(no_pin1) | {r for r, *_ in pin_rows}     # a named pinout replaces the pin-1 dot
    poly = [to_kicad(x, y) for x, y in outline_scad]
    pads = {"F": [], "B": []}
    silk = {"F": [], "B": []}
    crt = {"F": [], "B": []}
    placed = {"F": [], "B": []}
    for fp in board.GetFootprints():
        if fp.Reference().GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):       # stock reference -> Fab (assembly PDF)
            fp.Reference().SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)
        if hasattr(fp, "BuildCourtyardCaches"):
            fp.BuildCourtyardCaches()
        ref = fp.GetReference()
        for pd in fp.Pads():
            for s, cu in (("F", pcbnew.F_Cu), ("B", pcbnew.B_Cu)):
                if pd.IsOnLayer(cu):
                    pads[s].append(_bbm(pd))
        for g in fp.GraphicalItems():
            if g.GetClass() == "PCB_TEXT" or "TEXT" in g.GetClass():
                continue
            if g.GetLayer() == pcbnew.F_SilkS:
                silk["F"].append((ref, _bbm(g)))
            elif g.GetLayer() == pcbnew.B_SilkS:
                silk["B"].append((ref, _bbm(g)))
        for s, lay in (("F", pcbnew.F_CrtYd), ("B", pcbnew.B_CrtYd)):
            c = fp.GetCourtyard(lay)
            if c.OutlineCount():
                b = c.BBox()
                crt[s].append((ref, (pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))))
    for s, ref in body_keepouts:
        fp = board.FindFootprintByReference(ref)
        b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        crt[s].append((ref, (pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))))
    for d in board.Drawings():
        if d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            placed["F" if d.GetLayer() == pcbnew.F_SilkS else "B"].append(_bbm(d))

    dbg = os.environ.get("SILK_DEBUG", "").split(",")

    def free(box, owner, s, use_crt=True, pad_m=0.2, lab_m=0.25, silk_m=0.15):
        why = None
        if not _box_inside(poly, box, 0.5):
            why = "edge"
        elif any(_hit(box, p, pad_m) for p in pads[s]):
            why = "pad"
        elif any(_hit(box, l, lab_m) for l in placed[s] if l not in own_marks.get(owner, ())):
            why = "label " + str([tuple(round(v, 1) for v in l) for l in placed[s] if _hit(box, l, lab_m)][:2])
        elif any(o != owner and _hit(box, b, silk_m) for o, b in silk[s]):
            why = "silk " + ",".join(sorted({o for o, b in silk[s] if o != owner and _hit(box, b, silk_m)}))
        elif use_crt and any(o != owner and _hit(box, b) for o, b in crt[s]):
            why = "crtyd " + ",".join(sorted({o for o, b in crt[s] if o != owner and _hit(box, b)}))
        if owner in dbg or (owner is None and "None" in dbg):
            print(f"    {owner} {tuple(round(v, 1) for v in box)}: {why or 'FREE'}")
        return why is None

    def tbox(t):
        b = _bbm(t)
        if not ink_box:
            return b
        h = (pcbnew.ToMM(t.GetTextSize().y) * 1.2 + pcbnew.ToMM(t.GetTextThickness())) / 2
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if round(t.GetTextAngleDegrees()) % 180 == 90:
            return (cx - h, b[1], cx + h, b[3])
        return (b[0], cy - h, b[2], cy + h)

    def put(t, s, cands, owner, use_crt=True, pad_m=0.2, lab_m=0.25, silk_m=0.15):
        for ang, x, y in cands:
            t.SetTextAngleDegrees(ang)
            t.SetPosition(V(x, y))
            box = tbox(t)
            if free(box, owner, s, use_crt, pad_m, lab_m, silk_m):
                placed[s].append(box)
                return True
        return False

    failed, n_lab, marked = [], 0, 0
    own_marks = {}                                     # ref -> its pin-1 dot / cathode bar: its own label may touch them

    def place_fixed(items):
        nonlocal n_lab
        for txts, s, sx, sy, size, bold, ang in items:
            spots = list(zip(sx, sy)) if isinstance(sx, (list, tuple)) else [(sx, sy)]   # several spots, in order
            for txt in ([txts] if isinstance(txts, str) else txts):     # a tuple = fallbacks, longest first
                t = _silk_text(board, txt, 0, 0, s, size, bold, ang)
                cands = []
                for x0, y0 in (to_kicad(*q) for q in spots):
                    cands += [(ang, x0, y0)] + [(ang, x0 + r * math.cos(a), y0 + r * math.sin(a))
                                                for r in (0.5, 1.0, 1.5, 2.0, 3.0) for a in [k * math.pi / 4 for k in range(8)]]
                if put(t, s, cands, None):
                    board.Add(t)
                    n_lab += 1
                    break
            else:
                failed.append(f"title {txts!r}")

    # 1. fixed titles: nearest free spot on a small spiral round the requested position
    place_fixed(fixed)
    # 2. pad labels (connector pin functions), right beside the pad, outward from the part centre
    for ref, num, txt, s, size in pad_labels:
        fp = board.FindFootprintByReference(ref)
        pd = [p for p in fp.Pads() if p.GetNumber() == str(num)][0]
        pb = _bbm(pd)
        px, py = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2
        others = [_bbm(p) for p in fp.Pads() if p.GetNumber() != str(num)] or [_bbm(pd)]
        fx = sum((b[0] + b[2]) / 2 for b in others) / len(others)       # outward = away from the part's other pads
        fy = sum((b[1] + b[3]) / 2 for b in others) / len(others)
        t = _silk_text(board, txt, px, py, s, size)
        tb = _bbm(t)
        half = max(tb[2] - tb[0], tb[3] - tb[1]) / 2
        r0 = max(pb[2] - pb[0], pb[3] - pb[1]) / 2 + half + 0.3
        ux, uy = px - fx, py - fy
        n = math.hypot(ux, uy) or 1.0
        dirs = [(ux / n, uy / n), (-uy / n, ux / n), (uy / n, -ux / n), (-ux / n, -uy / n)]
        cands = [(0, px + dx * (r0 + e), py + dy * (r0 + e)) for e in (0.0, 0.3, 0.6) for dx, dy in dirs]
        if put(t, s, cands, ref, use_crt=False, pad_m=0.15):
            board.Add(t)
            n_lab += 1
        else:
            failed.append(f"{ref}.{num} {txt!r}")
    # 3. pin-1 dots and cathode bars first (they must sit at pad 1), then the part labels round them
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        s = "B" if fp.IsFlipped() else "F"
        p1 = [pd for pd in fp.Pads() if pd.GetNumber() in ("1", "A1")]
        if ref.startswith("H") or not p1 or ref in no_pin1:
            continue
        silk_layer = pcbnew.B_SilkS if s == "B" else pcbnew.F_SilkS
        pb = _bbm(p1[0])
        px, py = (pb[0] + pb[2]) / 2, (pb[1] + pb[3]) / 2
        others = [_bbm(p) for p in fp.Pads() if p.GetNumber() not in ("1", "A1", "")] or [_bbm(p1[0])]
        fx = sum((b[0] + b[2]) / 2 for b in others) / len(others)       # part centre = centroid of its other pads
        fy = sum((b[1] + b[3]) / 2 for b in others) / len(others)       # (a header's origin IS pad 1)
        dx, dy = px - fx, py - fy
        hw, hh = (pb[2] - pb[0]) / 2, (pb[3] - pb[1]) / 2
        if ref[:1] == "D" and len(fp.Pads()) == 2:     # cathode bar beyond pad 1, across the diode axis
            n = math.hypot(dx, dy) or 1.0
            ux, uy = dx / n, dy / n
            k = min(hw / abs(ux) if abs(ux) > 1e-6 else 1e9, hh / abs(uy) if abs(uy) > 1e-6 else 1e9)
            cx, cy = px + ux * (k + 0.45), py + uy * (k + 0.45)
            Lb = max(hw, hh) + 0.25
            sh = pcbnew.PCB_SHAPE(board)
            sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
            sh.SetStart(V(cx - uy * Lb, cy + ux * Lb))
            sh.SetEnd(V(cx + uy * Lb, cy - ux * Lb))
            sh.SetWidth(mm(0.3))
            sh.SetLayer(silk_layer)
            board.Add(sh)
            placed[s].append(_bbm(sh))
            own_marks.setdefault(ref, []).append(_bbm(sh))
            marked += 1
            continue
        if len(fp.Pads()) < 3:
            continue
        dirs = []                                       # outward from the part centre through pad 1, then along each axis
        for vx, vy in ((dx, dy), (dx, 0.0), (0.0, dy)):
            n = math.hypot(vx, vy)
            if n > 1e-6:
                dirs.append((vx / n, vy / n))
        if dirs:                                        # last resort: beside pad 1, across the pad row
            dirs += [(-dirs[0][1], dirs[0][0]), (dirs[0][1], -dirs[0][0])]
        done = False
        for ux, uy in dirs:
            k = min(hw / abs(ux) if abs(ux) > 1e-6 else 1e9, hh / abs(uy) if abs(uy) > 1e-6 else 1e9)
            for extra in (0.5, 0.75, 1.0, 1.4):
                cx, cy = px + ux * (k + extra), py + uy * (k + extra)
                dot = (cx - 0.3, cy - 0.3, cx + 0.3, cy + 0.3)
                if not any(_hit(dot, p, 0.15) for p in pads[s]) and not any(_hit(dot, l, 0.1) for l in placed[s])                         and _box_inside(poly, dot, 0.3):
                    c = pcbnew.PCB_SHAPE(board)
                    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
                    c.SetCenter(V(cx, cy))
                    c.SetEnd(V(cx + 0.15, cy))
                    c.SetWidth(mm(0.3))
                    c.SetFilled(True)
                    c.SetLayer(silk_layer)
                    board.Add(c)
                    placed[s].append(dot)
                    own_marks.setdefault(ref, []).append(dot)
                    marked += 1
                    done = True
                    break
            if done:
                break
        if not done:
            failed.append(ref + " pin1")
    # connector pinouts: each pin's name beside its pad, reading away from the connector, outside its body
    # (pin_rows: (ref, {pad: name or (name, short)}, side)); 1.0 / 0.8 mm text on 2 mm pitch, 0.6 mm on 1 mm pitch
    for ref, names, s in pin_rows:
        fp = board.FindFootprintByReference(ref)
        pp = {p.GetNumber(): p for p in fp.Pads()}
        row = [_bbm(pp[str(n)]) for n in names]
        cx = sum((b[0] + b[2]) / 2 for b in row) / len(row)
        cy = sum((b[1] + b[3]) / 2 for b in row) / len(row)
        (ax, ay), (bx, by) = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in (row[0], row[-1])]
        rl = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / rl, (bx - ax) / rl                 # normal to the pad row
        pitch = rl / max(len(row) - 1, 1)
        sizes = (fixed_sizes["pin"],) if fixed_sizes else ((1.0, 0.8) if pitch > 1.6 else (0.6,))
        body = fp.GetCourtyard(pcbnew.B_CrtYd if s == "B" else pcbnew.F_CrtYd).BBox()
        bcx = pcbnew.ToMM(body.Centre().x) - cx
        bcy = pcbnew.ToMM(body.Centre().y) - cy
        sides = [(-nx, -ny), (nx, ny)] if bcx * nx + bcy * ny > 0 else [(nx, ny), (-nx, -ny)]   # away from the body first
        done = False
        for ux, uy in sides:
            for size in sizes:
                for alt in (0, 1):
                    trial, ok = [], True
                    for n, nm in names.items():
                        txt = nm if isinstance(nm, str) else nm[min(alt, len(nm) - 1)]
                        b = _bbm(pp[str(n)])
                        px, py = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                        ang = (math.degrees(math.atan2(-uy, ux)) + 360) % 180   # text reads along the normal
                        t = _silk_text(board, txt, px, py, s, size, ang=ang)
                        tb = _bbm(t)
                        L = max(tb[2] - tb[0], tb[3] - tb[1])
                        r0 = abs(ux) * (b[2] - b[0]) / 2 + abs(uy) * (b[3] - b[1]) / 2 + 0.3 + L / 2
                        cands = []
                        # clear of the connector body (courtyard), then as close as the pads allow
                        bx0, by0 = pcbnew.ToMM(body.GetX()), pcbnew.ToMM(body.GetY())
                        bx1, by1 = pcbnew.ToMM(body.GetRight()), pcbnew.ToMM(body.GetBottom())
                        reach = abs(ux) * ((bx1 - px) if ux > 0 else (px - bx0)) + abs(uy) * ((by1 - py) if uy > 0 else (py - by0))
                        for r in sorted({r0, reach + 0.2 + L / 2, reach + 0.6 + L / 2}):
                            cands.append((ang, px + ux * r, py + uy * r))
                        if put(t, s, cands, None, use_crt=True, pad_m=0.15, lab_m=-0.25):   # bbox incl. line gap
                            trial.append(t)
                        else:
                            ok = False
                            break
                    if ok:
                        for t in trial:
                            board.Add(t)
                        n_lab += len(trial)
                        done = True
                        break
                    for t in trial:                           # undo a partial row
                        placed[s].remove(_bbm(t))
                if done:
                    break
            if done:
                break
        if not done and abs(bx - ax) >= abs(by - ay):
            # no room for a name per pin: one line parallel to the row, names in the pins' left-to-right order as read
            # (bottom text is mirrored: it reads toward -x in board coordinates), just outside the connector body
            seq = [nm if isinstance(nm, str) else nm[-1] for nm in names.values()]
            read_x = -1 if s == "B" else 1
            if (bx - ax) * read_x < 0:
                seq.reverse()
            txt = " ".join(seq)
            for size in ((fixed_sizes["pin"],) if fixed_sizes else (0.8, 0.6)):
                t = _silk_text(board, txt, cx, cy, s, size)
                tb = _bbm(t)
                hh = (tb[3] - tb[1]) / 2
                by0, by1 = pcbnew.ToMM(body.GetY()), pcbnew.ToMM(body.GetBottom())
                cands = [(0, cx, y) for y in (by0 - 0.2 - hh, by1 + 0.2 + hh, by0 - 0.6 - hh, by1 + 0.6 + hh)]
                cands += [(0, cx + dxo, y) for y in (by0 - 0.2 - hh, by1 + 0.2 + hh) for dxo in (-1.5, 1.5, -3, 3)]
                if put(t, s, cands, None, use_crt=True, pad_m=0.15):
                    board.Add(t)
                    n_lab += 1
                    done = True
                    break
        if not done:
            failed.append(f"{ref} pinout")
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        ref = fp.GetReference()
        s = "B" if fp.IsFlipped() else "F"
        if ref.startswith("H"):
            continue
        txt = labels.get(ref)
        if txt is None:
            if re.match(r"[RCL]\d", ref):
                txt = short_value(ref, fp.GetValue(), ref in dnp)
            elif ref[:1] == "U":
                txt = fp.GetValue().split()[0]
            else:
                txt = ref
        texts = [txt, ref] if ref[:1] == "U" and txt and txt != ref else [txt]   # IC: part name, else the reference
        for txt in texts:
            if not txt:
                break
            b = fp.GetBoundingBox(False, False)
            cx0, cy0, cx1, cy1 = (pcbnew.ToMM(b.GetX()), pcbnew.ToMM(b.GetY()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))
            mx, my = (cx0 + cx1) / 2, (cy0 + cy1) / 2
            ok = False
            # values and IC names sit right at their part; references (connectors, an IC's fallback) may sit farther
            if ref in prefer:                            # fixed layout for a block: side (board coords), angle, size
                side, ang, size = prefer[ref]
                if anchor and ref in anchor:             # place from the given box (e.g. the part's silk box)
                    cx0, cy0, cx1, cy1 = anchor[ref]
                    mx, my = (cx0 + cx1) / 2, (cy0 + cy1) / 2
                t = _silk_text(board, txt, mx, my, s, size)
                t.SetTextAngleDegrees(0)
                tb = tbox(t)
                tw, th = (tb[3] - tb[1], tb[2] - tb[0]) if ang == 90 else (tb[2] - tb[0], tb[3] - tb[1])
                cands = []
                gaps = (0.1, 0.2, 0.3, 0.45) if anchor and ref in anchor else \
                    ((0.2, 0.3, 0.45, 0.7) if ink_box else (0.25, 0.45, 0.7))   # ink from the anchor / part box
                alt = {"up": "down", "left": "right", "right": "left"}.get(side)
                for sd in [side] + ([alt] if alt else []):      # the part's top side, then its other long side
                    for g in gaps:
                        cands.append({"up": (ang, mx, cy0 - g - th / 2), "down": (ang, mx, cy1 + g + th / 2),
                                      "left": (ang, cx0 - g - tw / 2, my), "right": (ang, cx1 + g + tw / 2, my)}[sd])
                pm = 0.1 if anchor and ref in anchor else 0.2   # outside a silk box the box keeps it off the copper
                if ref in force:                         # user-placed: the rule spot as is, for a visual check
                    ang0, fx, fy = cands[0]
                    t.SetTextAngleDegrees(ang0)
                    t.SetPosition(V(fx, fy))
                    placed[s].append(tbox(t))
                    board.Add(t)
                    n_lab += 1
                    if record is not None:
                        record[ref] = t
                    break
                # a value placed from its silk box may come 0.1 mm to a neighbour's box (frame columns at 2.45 mm pitch,
                # 5 Dec); still clear of every pad and label
                if put(t, s, cands, ref, use_crt=False, lab_m=0.0, pad_m=pm, silk_m=0.1 if anchor and ref in anchor else 0.15):
                    board.Add(t)
                    n_lab += 1
                    if record is not None:
                        record[ref] = t
                    break
            near0 = (0.3, 0.6) if re.match(r"[RCLD]\d", ref) or txt != ref else (0.3, 0.8, 1.5)
            # last resort in crowded blocks: 0.6 mm text a little farther out (connector names: up to 3 mm)
            far = (0.9, 1.2) if re.match(r"[RCLD]\d", ref) or txt != ref else (2.2, 3.0)
            steps = ((1.0, True, near0), (0.8, True, near0), (0.8, False, near0), (0.6, False, near0), (0.6, False, far))
            if fixed_sizes:                              # one size per category, only the spot varies
                fs = fixed_sizes["ic" if ref[:1] == "U" else "connector" if (ref[:1] in "JP" or ref[:2] in ("TH", "TP", "SW"))
                                 else "value"]
                steps = ((fs, True, near0), (fs, False, near0), (fs, False, far))
            for size, use_crt, near in steps:
                t = _silk_text(board, txt, mx, my, s, size)
                t.SetTextAngleDegrees(0)
                tb = tbox(t)
                w, h = tb[2] - tb[0], tb[3] - tb[1]
                vertical = round(fp.GetOrientationDegrees()) % 180 == 90
                cands = []
                for g in near:
                    horiz = [(0, mx, cy0 - g - h / 2), (0, mx, cy1 + g + h / 2), (0, cx0 - g - w / 2, my),
                             (0, cx1 + g + w / 2, my), (0, cx0 - g - w / 2, cy0 - g - h / 2),
                             (0, cx1 + g + w / 2, cy0 - g - h / 2), (0, cx0 - g - w / 2, cy1 + g + h / 2),
                             (0, cx1 + g + w / 2, cy1 + g + h / 2)]
                    rot = [(90, mx, cy0 - g - w / 2), (90, mx, cy1 + g + w / 2), (90, cx0 - g - h / 2, my),
                           (90, cx1 + g + h / 2, my)]
                    cands += (rot + horiz) if vertical else (horiz + rot)
                # crowded blocks: slide along each side (label still touching the part's side)
                if size <= 0.8 or fixed_sizes:
                    hw, hh = (cx1 - cx0) / 2, (cy1 - cy0) / 2
                    for g in near:
                        for f_ in (-0.5, 0.5, -1.0, 1.0):
                            cands += [(0, mx + f_ * hw, cy0 - g - h / 2), (0, mx + f_ * hw, cy1 + g + h / 2),
                                      (0, cx0 - g - w / 2, my + f_ * hh), (0, cx1 + g + w / 2, my + f_ * hh),
                                      (90, mx + f_ * hw, cy0 - g - w / 2), (90, mx + f_ * hw, cy1 + g + w / 2),
                                      (90, cx0 - g - h / 2, my + f_ * hh), (90, cx1 + g + h / 2, my + f_ * hh)]
                if ref in horizontal:
                    cands = [c for c in cands if c[0] == 0]
                if put(t, s, cands, ref, use_crt):
                    ok = True
                    break
            if ok:
                board.Add(t)
                n_lab += 1
                if record is not None:
                    record[ref] = t
                break
        else:
            if texts[0]:
                failed.append(ref)                  # left off rather than printed over pads: reported for a manual fix
    place_fixed(late)                                 # 4. block names that must not push a value out
    print(f"  silk: {n_lab} labels, {marked} pin-1 / cathode marks; not placed cleanly: {failed or 'none'}")
    return failed


def _local(item):
    if hasattr(item, "SetLocalCoord"):
        item.SetLocalCoord()


def add_pad(fp, num, pos, kind, size, drill=0.0, layers=None, shape_=pcbnew.PAD_SHAPE_CIRCLE):
    p = pcbnew.PAD(fp)
    p.SetNumber(str(num))
    p.SetAttribute(kind)
    p.SetShape(shape_)
    p.SetSize(pcbnew.VECTOR2I(mm(size[0]), mm(size[1])))
    if drill:
        p.SetDrillSize(pcbnew.VECTOR2I(mm(drill), mm(drill)))
    if layers is None:
        layers = {pcbnew.PAD_ATTRIB_PTH: p.PTHMask(), pcbnew.PAD_ATTRIB_NPTH: p.UnplatedHoleMask(),
                  pcbnew.PAD_ATTRIB_SMD: p.SMDMask()}[kind]
    p.SetLayerSet(layers)
    fp.Add(p)
    p.SetPosition(pos)
    _local(p)                  # KiCad 7: store pos0 (footprint-relative) from the absolute position
    return p


def fp_circle(fp, c, r, layer, w=0.05):
    s = _FP_SHAPE(fp, pcbnew.SHAPE_T_CIRCLE)
    s.SetLayer(layer)
    s.SetWidth(mm(w))
    fp.Add(s)
    s.SetCenter(c)
    s.SetEnd(pcbnew.VECTOR2I(c.x + mm(r), c.y))
    _local(s)


def fp_poly(fp, pts, layer, w=0.05):
    for i in range(len(pts)):
        s = _FP_SHAPE(fp, pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(layer)
        s.SetWidth(mm(w))
        fp.Add(s)
        s.SetStart(pts[i - 1])
        s.SetEnd(pts[i])
        _local(s)


def new_board(path, title, thickness, comment, layers=2):
    if os.path.exists(path):
        os.remove(path)
    board = pcbnew.NewBoard(path)
    board.SetCopperLayerCount(layers)
    tb = board.GetTitleBlock()
    tb.SetTitle(title)
    tb.SetRevision(REVISION)
    tb.SetDate(DATE)
    tb.SetCompany("KiCad-Designs")
    tb.SetComment(0, comment)
    tb.SetComment(1, f"{thickness:.1f} mm FR4, {layers} layers")
    board.GetDesignSettings().SetBoardThickness(mm(thickness))
    return board


def isolated_gnd_vias(board):
    """GND vias whose pour islands (followed through other GND vias) reach no GND pad: stitching that landed in pockets
    cut off by tracks. Returns their positions (KiCad mm) for removal."""
    cu = (pcbnew.F_Cu, pcbnew.B_Cu)
    islands = []                                      # (layer, SHAPE_POLY_SET)
    for z in board.Zones():
        if z.GetNetname() != "GND":
            continue
        for L in cu:
            if not z.IsOnLayer(L):
                continue
            fp = z.GetFilledPolysList(L)
            for i in range(fp.OutlineCount()):
                s = pcbnew.SHAPE_POLY_SET()
                s.AddOutline(fp.Outline(i))
                for h in range(fp.HoleCount(i)):
                    s.AddHole(fp.Hole(i, h))
                islands.append((L, s))
    anchor = [False] * len(islands)
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            if pd.GetNetname() != "GND":
                continue
            r = max(pd.GetSize().x, pd.GetSize().y) // 2 + mm(0.6)
            for k, (L, s) in enumerate(islands):
                if pd.IsOnLayer(L) and s.Contains(pd.GetPosition(), -1, r):
                    anchor[k] = True
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    vis = [[k for k, (L, s) in enumerate(islands) if s.Contains(v.GetPosition(), -1, mm(0.35))] for v in vias]
    parent = list(range(len(islands)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for ks in vis:
        for a, b in zip(ks, ks[1:]):
            parent[find(a)] = find(b)
    good = {find(k) for k in range(len(islands)) if anchor[k]}
    out = []
    for v, ks in zip(vias, vis):
        if not ks or all(find(k) not in good for k in ks):
            p_ = v.GetPosition()
            out.append((pcbnew.ToMM(p_.x), pcbnew.ToMM(p_.y)))
    return out


def finish(board, path, name, refill=True, prune_vias=True):
    os.makedirs(BUILD, exist_ok=True)
    pcbnew.SaveBoard(path, board)
    board = pcbnew.LoadBoard(path)
    rpt = os.path.join(BUILD, f"{name}_drc.txt")
    if os.path.isfile(KICAD_CLI):      # KiCad 8+: WriteDRCReport() needs the GUI, so use kicad-cli
        refill = ["--refill-zones", "--save-board"] if refill and list(board.Zones()) else []   # pours filled by KiCad
        subprocess.run([KICAD_CLI, "pcb", "drc", "--format", "report", "--units", "mm", *refill, "-o", rpt, path],
                       check=True, capture_output=True)
    else:                              # KiCad 7 in the container
        pcbnew.WriteDRCReport(board, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rpt).read()
    import re
    dang = [(float(x), float(y)) for x, y in re.findall(
        r"\[via_dangling\][^\n]*\n[^\n]*\n\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): Via \[GND\]", txt)]   # stitching only:
    # a one-sided signal via can still be the joint between a hand escape and a router track on the same layer
    dang += [(float(x), float(y)) for x, y in re.findall(
        r"\[unconnected_items\][^\n]*\n[^\n]*\n(?:\s+@[^\n]*\n)?\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): Via \[GND\]", txt)]
    if list(board.Zones()):
        dang += isolated_gnd_vias(board)
    if dang and refill and prune_vias and os.path.isfile(KICAD_CLI) and list(board.Zones()):
        # vias left on one layer (an escape the router finished on the other side, or a stitching via that landed in
        # an enclosed pour pocket) are removed, then the pours are refilled and DRC runs again
        n = 0
        for t in list(board.GetTracks()):
            if t.GetClass() == "PCB_VIA":
                p_ = t.GetPosition()
                if any(abs(pcbnew.ToMM(p_.x) - x) < 0.01 and abs(pcbnew.ToMM(p_.y) - y) < 0.01 for x, y in dang):
                    board.Remove(t)
                    n += 1
        pcbnew.SaveBoard(path, board)
        subprocess.run([KICAD_CLI, "pcb", "drc", "--format", "report", "--units", "mm", "--refill-zones",
                        "--save-board", "-o", rpt, path], check=True, capture_output=True)
        board = pcbnew.LoadBoard(path)
        txt = open(rpt).read()
        print(f"  removed {n} dangling vias, DRC re-run")
    counts = {k: int(v) for v, k in re.findall(r"\*\* Found (\d+) (DRC violations|unconnected pads|Footprint errors)", txt)}
    warns = re.findall(r"^\[(\w+)\]: (.*)\n\s+[^\n]*; warning", txt, re.M)
    if warns:                          # warnings are listed, and only errors count against the gate
        counts["DRC violations"] -= len(warns)
        for rule, msg in warns:
            print(f"  DRC warning (accepted): {rule}: {msg}")
    bb = board.GetBoardEdgesBoundingBox()
    print(f"{name}: {len(board.GetFootprints())} footprints, "
          f"{sum(len(f.Pads()) for f in board.GetFootprints())} pads, "
          f"edge bbox {pcbnew.ToMM(bb.GetWidth()):.2f} x {pcbnew.ToMM(bb.GetHeight()):.2f} mm, "
          f"thickness {pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness()):.1f} mm, DRC {counts}")
    return counts


# ---------------------------------------------------------------------------
# Frame
# ---------------------------------------------------------------------------
def nearest_motor(x, y):
    return min(range(4), key=lambda i: math.hypot(MOTORS[i][0] - x, MOTORS[i][1] - y))


def frame_outline_pts():
    """DXF frame outline (OpenSCAD) united with the rear USB tab (FRAME_USB_TAB), scad coordinates."""
    outline, _holes = dxf_import.load()
    t = FRAME_USB_TAB
    r, rf, xe, hw, n = t["r"], t["rf"], t["edge"], t["half_w"], 12

    def arc(cx, cy, rad, a0, a1):
        return [(cx + rad * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
                 cy + rad * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
    # outer corners r; concave flares rf where the tab sides meet the frame's rear edge (x = edge), matching the
    # DXF's own 4 mm concave fillets at the rear corners
    tab = [(t["x1"], -hw - rf)] + arc(xe - rf, -hw - rf, rf, 0, 90) \
        + arc(t["x0"] + r, -hw + r, r, 270, 180) + arc(t["x0"] + r, hw - r, r, 180, 90) \
        + arc(xe - rf, hw + rf, rf, 270, 360) + [(t["x1"], hw + rf)]
    s = poly_set(outline)
    s.BooleanAdd(poly_set(tab), *_PM)
    assert s.OutlineCount() == 1
    o = s.Outline(0)
    return [(pcbnew.ToMM(o.CPoint(i).x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]


def place_usb_rear(board, fp_val):
    """J10 on the BOTTOM of the rear tab, opening toward -x: the front of its courtyard 1.4 mm past the tab edge (the
    receptacle lip at the edge, as on the side placement before), signal pads toward the board."""
    lib, name = fp_val[0].split(":")
    fp = load_fp(lib, name)
    fp.SetReference("J10")
    fp.SetValue("USB4105-GF-A")
    board.Add(fp)
    fp.Flip(fp.GetPosition(), True)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(0, 0))
        sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber()[:1] in ("A", "B")]
        cy = fp.GetCourtyard(pcbnew.B_Cu).BBox()
        if max(v.x for v in sig) - min(v.x for v in sig) < mm(0.01) and sig[0].x > cy.Centre().x:
            break
    else:
        raise AssertionError("J10: no orientation with the opening toward -x")
    front = pcbnew.ToMM(fp.GetCourtyard(pcbnew.B_Cu).BBox().GetLeft()) - ORIGIN_X
    fp.SetPosition(VS(FRAME_USB_TAB["x0"] - 1.4 - front, FRAME_PLACE["J10"][1]))
    fp.Reference().SetLayer(pcbnew.B_Fab)
    fp.Value().SetVisible(False)


def place_frame_parts(board):
    """FRAME_BOM parts at FRAME_PLACE, and one TPS22998 block per ESC at its arm root."""
    fpn = {}
    for refs, val, _sym, fp, _role in FRAME_BOM:
        for r in refs.split():
            fpn[r] = (fp, val)
    pos = dict(FRAME_PLACE)
    FRAME_FLIP = set()   # 4 Dec: R13 (pull-downs 2.5 mm further back) and R11's 180 deg turn (0.5 mm shorter) left its GND pad no clear via spot: kept as R12-R14
    for jref, (u, cvin, cct, ron) in FRAME_MOTOR_BLOCKS.items():
        j = board.FindFootprintByReference(jref)
        pins = [p for p in j.Pads() if p.GetNumber() in ("1", "2", "3", "4")]
        cx = sum(pcbnew.ToMM(p.GetPosition().x) for p in pins) / 4 - ORIGIN_X
        cy = ORIGIN_Y - sum(pcbnew.ToMM(p.GetPosition().y) for p in pins) / 4
        r = math.hypot(cx, cy)
        ux, uy = cx / r, cy / r                      # outward along the arm
        vx, vy = -uy, ux                             # across the arm
        px, py = cx - 5.0 * ux, cy - 5.0 * uy        # block centre, 5 mm inside the inner header row (BOTTOM)
        ang = math.degrees(math.atan2(uy, ux))
        pos[u] = (px, py, ang, "B")
        pos[cvin] = (px + 3.2 * vx, py + 3.2 * vy, ang, "B")               # VIN cap and CT cap across the arm (3.2: >= 0.5 mm
        pos[cct] = (px + 0.32 * ux - 3.95 * vx, py + 0.32 * uy - 3.95 * vy, ang + 270, "B")   # courtyard gap, 4 Dec); 5 Dec:
        #   CT 0R turned across the arm, right below CT pin 9 (pad 1 up), out of the switch -> ESC pour
        pos[ron] = (px - 6.7 * ux, py - 6.7 * uy, ang + (270 if ron in FRAME_FLIP else 90), "B")   # ON pull-down toward the
        #   centre, 2.5 mm further back from the switch (user 4 Dec: was 4.2)
        #   centre (room for BAT vias); FRAME_FLIP: turned 180 deg where it shortens the air wires (layout_check_frame.py)
    missing = sorted(set(fpn) - set(pos))
    if missing:
        raise SystemExit(f"FRAME_PLACE: no position for {missing}")
    for ref, (x, y, rot, side) in pos.items():
        if ref == "J10":
            place_usb_rear(board, fpn[ref])
            continue
        lib, name = fpn[ref][0].split(":")
        fp = load_fp(lib, name)
        fp.SetReference(ref)
        fp.SetValue(fpn[ref][1].split(" (")[0][:24])
        board.Add(fp)
        if side == "B":
            fp.Flip(fp.GetPosition(), True)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(x, y))
        fp.Reference().SetLayer(pcbnew.B_Fab if side == "B" else pcbnew.F_Fab)
        fp.Value().SetVisible(False)
    return len(pos)


PICO_ANT = (FC["pico_c"][0] + 16.5, FC["pico_c"][0] + 25.5, FC["pico_c"][1] - 7.0, FC["pico_c"][1] + 7.0)   # scad x0, x1, y0, y1


def build_frame():
    d = os.path.join(ROOT, "Frame")
    os.makedirs(d, exist_ok=True)
    name = FRAME["project"]
    pcb = os.path.join(d, f"{name}.kicad_pcb")
    write_project(os.path.join(d, f"{name}.kicad_pro"), ("BAT*", "VBAT*", "ESC*_V*", "VSYS", "SYS", "5V1"))
    # Design review decision 2 (30 Nov, approved): J10 keeps GCT's own USB4105 land pattern (drawing rev B4), whose
    # NPTH pegs sit 0.19 mm (GND) / 0.26 mm (VBUS) from the pads, under the board's 0.26 mm hole-clearance rule. Only
    # J10's own holes get 0.18 mm; every other hole keeps 0.26 mm.
    with open(os.path.join(d, f"{name}.kicad_dru"), "w") as f:
        f.write('(version 1)\n'
                '(rule "J10 USB4105 pegs: GCT land pattern (review decision 2)"\n'
                '  (constraint hole_clearance (min 0.18mm))\n'
                '  (condition "A.memberOfFootprint(\'J10\') && B.memberOfFootprint(\'J10\')"))\n')
    board = new_board(pcb, FRAME["title"], FRAME["thickness"],
                      "Outline + holes imported from OpenScad-Designs/Drones/1S_PiZero (pcb_outline DXF)", FRAME["layers"])

    outline, holes = dxf_import.load()
    poly(board, [VS(x, y) for x, y in frame_outline_pts()], pcbnew.Edge_Cuts, 0.1)     # DXF + rear USB tab

    # --- motor mounts: shaft clearance + 4 x M2, one footprint per motor ---
    for i, (mx, my) in enumerate(MOTORS):
        fp = new_fp(board, f"H{i + 1}", f"Motor 1203 {MOTOR_NAMES[i]}", VS(mx, my), "MotorMount_1203_M2_9mm")
        own = [h for h in holes if h["kind"] in ("motor_shaft", "m2")
               and math.hypot(h["x"] - mx, h["y"] - my) < 6]
        assert len(own) == 5, own
        for h in own:
            add_pad(fp, "", VS(h["x"], h["y"]), pcbnew.PAD_ATTRIB_NPTH, (h["d"], h["d"]), h["d"])
        fp_circle(fp, VS(mx, my), SCAD["motor_bell_d"] / 2, pcbnew.F_Fab, 0.1)
        fp_circle(fp, VS(mx, my), 6.5, pcbnew.F_CrtYd)

    # --- ESC header pads: inner row 1..4, outer row 5..7 (scad esc_pins order) ---
    pins = [h for h in holes if h["kind"] == "esc_pin"]
    for i, (mx, my) in enumerate(MOTORS):
        u = (mx / math.hypot(mx, my), my / math.hypot(mx, my))
        p = (-u[1], u[0])
        own = [h for h in pins if nearest_motor(h["x"], h["y"]) == i]
        assert len(own) == SCAD["esc_pins_in"] + SCAD["esc_pins_out"], len(own)
        r = lambda h: h["x"] * u[0] + h["y"] * u[1]
        t = lambda h: h["x"] * p[0] + h["y"] * p[1]
        rr = sorted({round(r(h), 2) for h in own})
        assert len(rr) == 2 and abs(rr[0] + rr[1] - 2 * SCAD["esc_radius"]) < 0.05, rr
        inner = sorted([h for h in own if round(r(h), 2) == rr[0]], key=t)
        outer = sorted([h for h in own if round(r(h), 2) == rr[1]], key=t)
        assert len(inner) == SCAD["esc_pins_in"]
        cx, cy = SCAD["esc_radius"] * u[0], SCAD["esc_radius"] * u[1]
        fp = new_fp(board, f"J{i + 1}", f"ESC {MOTOR_NAMES[i]} (DYS XSD7A)", VS(cx, cy),
                    "ESC_XSD7A_Headers_1x4_1x3")
        for n, h in enumerate(inner + outer, 1):
            add_pad(fp, n, VS(h["x"], h["y"]), pcbnew.PAD_ATTRIB_PTH, (ESC_PAD, ESC_PAD), h["d"],
                    shape_=pcbnew.PAD_SHAPE_RECT if n in (1, 5) else pcbnew.PAD_SHAPE_CIRCLE)
        ang = math.degrees(math.atan2(u[1], u[0]))
        fp_poly(fp, rect_s(cx, cy, SCAD["esc_l"], SCAD["esc_w"], ang), pcbnew.B_Fab, 0.1)
        fp_poly(fp, rect_s(cx, cy, SCAD["esc_l"] + 4.2, SCAD["esc_w"] + 1.0, ang), pcbnew.F_CrtYd)

    # --- mounting holes (library footprints), sorted by position ---
    cnt = {}
    for h in holes:
        if h["kind"] == "m2" and min(math.hypot(h["x"] - mx, h["y"] - my) for mx, my in MOTORS) < 6:
            continue          # motor screw, already in the motor footprint
        if h["kind"] not in ("m2", "m25"):
            continue
        ax, ay = abs(h["x"]), abs(h["y"])
        if h["kind"] == "m2" and math.hypot(ax - SCAD["crad_hole"][0], ay - SCAD["crad_hole"][1]) < 0.1:
            pre, val, mh = "H_CV", "Cover + FC M2x20 bolt", "MountingHole_2.2mm_M2"
        elif h["kind"] == "m25" and math.hypot(ax - SCAD["gear_hole"][0], ay - SCAD["gear_hole"][1]) < 0.1:
            pre, val, mh = "H_LG", "Landing gear M2.5", "MountingHole_2.7mm_M2.5"
        else:
            raise AssertionError(f"unexpected mounting hole {h}")
        cnt[pre] = cnt.get(pre, 0) + 1
        fp = load_fp("MountingHole", mh)
        fp.SetReference(f"{pre}{cnt[pre]}")
        fp.SetValue(val)
        fp.SetPosition(VS(h["x"], h["y"]))
        fp.Reference().SetLayer(pcbnew.F_Fab)     # close to the board edge
        board.Add(fp)
    assert cnt == {"H_CV": 4, "H_LG": 4}, cnt      # cover + FC standoffs, and the landing-gear skids
    dropped = [h for h in holes if h["kind"] == "jst_ph"]     # J8 is placed on them below

    # --- battery tab pads (scad pcb(): tab_pad x 10 mm at both cell ends, top copper) ---
    fp = new_fp(board, "BT1", "18650 tabs", VS(0, 0), "Battery_18650_TabPads")
    for n, s in ((1, 1), (2, -1)):
        add_pad(fp, n, VS(s * TAB_PAD_X, 0), pcbnew.PAD_ATTRIB_SMD, TAB_PAD_SIZE,
                shape_=pcbnew.PAD_SHAPE_RECT)
    fp_poly(fp, rect_s(0, 0, SCAD["bat_len"], SCAD["bat_d"]), pcbnew.F_Fab, 0.1)
    fp_poly(fp, rect_s(0, 0, 2 * TAB_PAD_X + TAB_PAD_SIZE[0] + 0.5, SCAD["bat_d"] + 0.5), pcbnew.F_CrtYd)

    # --- J5 / J6 female sockets on the BOTTOM: the FC module's J1 / J2 plug in ---
    # Sullins NPPN101BFLD-RC (SMD, 4.6 mm): nylon body, hand-soldered after the frame's reflow.
    for ref, sy in (("J5", 1), ("J6", -1)):
        fp = place_b2b(board, *B2B["socket_fp"], ref,
                       "Sullins NPPN101BFLD-RC 1x10 2.00mm socket (FC " + ("J1" if sy > 0 else "J2") + ")", sy, bottom=True)
        fp.Value().SetVisible(False)

    # --- connectors to the Pi Zero 2 W on the frame top ---
    for ref, lib, fpn, val, (x, y), rot in FRAME_CONN:          # J7 Pi UART (was USB), J9 SWD (DNP)
        fp = load_fp(lib, fpn)
        fp.SetReference(ref)
        fp.SetValue(val)
        if "DNP" in val:
            fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | getattr(pcbnew, "FP_DNP", 0))
        fp.SetPosition(VS(x, y))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
    # J8 Pi 5.1 V (JST-PH): centred with J7 on the +y edge (user 4 Dec), pad 1 at design.FRAME_J8; the scad's two JST-PH
    # holes (the old J8 spot) are dropped from the outline import and left without copper
    from design import FRAME_J8
    fp = load_fp("Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical")
    fp.SetReference("J8")
    fp.SetValue("Pi 5.1 V: 5V1, GND")
    fp.Reference().SetLayer(pcbnew.F_Fab)
    board.Add(fp)
    fp.SetPosition(VS(*FRAME_J8))                              # pad 1 is the footprint origin

    # --- frame circuit parts (FRAME_BOM), first-pass placement for review ---
    place_frame_parts(board)

    # --- guides: top side on Dwgs.User, bottom side on Cmts.User ---
    top, bot = pcbnew.Dwgs_User, pcbnew.Cmts_User
    for i, (mx, my) in enumerate(MOTORS):
        circle(board, VS(mx, my), SCAD["prop_d"] / 2, top, 0.1)
        text(board, f"{MOTOR_NAMES[i]} prop 2.5in", VS(mx * 0.78, my * 1.12), top, 1.2)
    poly(board, rect_s(0, 0, SCAD["pi_l"], SCAD["pi_w"]), top, 0.15)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(board, VS(sx * SCAD["pi_hole_x"] / 2, sy * SCAD["pi_hole_y"] / 2), 1.375, top)
    text(board, "Pi Zero 2 W (on the battery cover, above the cell)", VS(0, SCAD["pi_w"] / 2 - 2.5), top, 1.0)
    text(board, "18650 cell on top, tabs soldered to BT1", VS(0, -5), top, 1.0)
    poly(board, [VS(x, y) for x, y in fc_outline_pts()], bot, 0.15)
    text(board, f"FC module below ({B2B['standoff']:g} mm printed spacers + M2x20 bolts on H_CV1-4), plugs into J5/J6", VS(0, -23), bot, 1.0)
    pcx, pcy = FC["pico_c"]
    poly(board, rect_s(pcx, pcy, *FC["pico_size"]), bot, 0.1)
    text(board, "Pico 2 W below (~4 mm tall): only low parts here", VS(pcx, pcy - 3), bot, 0.8)
    # Pico 2 W antenna (its footprint's 14 x 9 mm keep-out at the end away from the USB), 7 mm below: no parts / copper
    # here if the layout allows (user 5 Dec: 10 m Wi-Fi). Footprint y 16.5..25.5 -> scad x pcx + 16.5 .. pcx + 25.5
    ax0, ax1, ay0, ay1 = PICO_ANT
    poly(board, [VS(ax0, ay0), VS(ax1, ay0), VS(ax1, ay1), VS(ax0, ay1)], bot, 0.3)
    for k in range(1, 9):                                      # hatch
        seg(board, VS(ax0 + (ax1 - ax0) * k / 9, ay0), VS(ax0 + (ax1 - ax0) * k / 9, ay1), bot, 0.1)
    text(board, "PICO ANTENNA BELOW", VS((ax0 + ax1) / 2, ay1 + 1.2), bot, 1.0)
    text(board, "ESC under arm (bottom)", VS(SCAD["esc_radius"] * 0.5, -3), bot, 0.8)
    seg(board, VS(-8, 0), VS(8, 0), top, 0.3)
    seg(board, VS(8, 0), VS(5, 2), top, 0.3)
    seg(board, VS(8, 0), VS(5, -2), top, 0.3)
    text(board, "FRONT (camera, +x)", VS(18, 0), top, 1.2)

    # --- silkscreen ---
    # (board title and FRONT arrow: frame_silk, rule-31 sizes, 5 Dec)
    for i, (mx, my) in enumerate(MOTORS):
        text(board, MOTOR_NAMES[i], VS(mx * 0.62, my * 0.62), pcbnew.F_SilkS, 1.2, 0.2, bold=True,
             rot=-math.degrees(math.atan2(my, mx)) + (180 if mx < 0 else 0))

    frame_silk(board)
    frame_electrical(board)
    add_models(board, FRAME_MODELS)
    # 4 layers: every GND / BAT via reaches its inner plane, so the FC's "dangling GND via" pruning must not run
    c = finish(board, pcb, name, prune_vias=False)
    print(f"  imported {len(holes)} holes from the DXF; the {len(dropped)} JST-PH holes dropped (J8 moved, 4 Dec)")
    return c


# ---------------------------------------------------------------------------
# Frame electrical (stage 4): nets, motor-switch power copper, plane vias, router I/O, planes / pours
#   L1 F.Cu  BAT pour (the cell + tab sits on it: no vias for the 30 A)
#   L2 In1   GND plane          L3 In2  BAT plane
#   L4 B.Cu  parts; GND pour + local zones: ESCk_V (switch VOUT -> ESC pad 1) and BAT (switch VIN + C10 + via field)
# GND and BAT are not routed: every SMD pad of theirs gets a via to its plane (more on high-current pads); the router
# takes the rest, with per-net widths (FRAME_WIDTHS) and the switch zones as keep-outs on B.Cu.
# ---------------------------------------------------------------------------
FRAME_GEOM = os.path.join(BUILD, "frame_geometry.json")
FRAME_WIDTHS = {"VBUS": 0.45, "PMID": 0.8, "SW_CHG": 0.8, "SYS": 0.8, "5V1": 0.8, "SW_BST": 0.8,
                "VSYS": 0.5, "VSYS_SW": 0.5}                 # mm; charger / boost paths carry ~3 A, VSYS 0.5 A
FRAME_PLANES = ("GND", "BAT")
# Local B.Cu copper areas (scad mm, bottom side) for the 3 A charger / boost paths at their 0.5 mm-pitch pins (BQ25606 U1
# at (-35, 0), TPS61235P U7 at (13, 11)); see the placement notes in design.FRAME_PLACE. Each becomes a solid zone and,
# for the router, copper of its net.
# charger areas relative to U1 (moved 4 Dec, re-laid out after BQ25606 Fig. 12-2; scad mm offsets, bottom side)
FRAME_CHG_AREAS_REL = [
    ("SW_CHG", [(0.6, -2.2), (2.4, -2.2), (2.4, -5.4), (5.0, -5.4), (5.0, -7.0), (2.4, -7.0), (2.4, -7.6), (0.6, -7.6),
                (0.6, -6.2), (1.2, -6.2), (1.2, -2.6), (0.6, -2.6)]),                  # pins 19/20 -> C7.2, L1.1
    ("SYS", [(2.05, 0.42), (6.6, 0.42), (6.6, -3.3), (8.2, -3.3), (8.2, -10.6), (7.0, -10.6), (7.0, -3.9), (5.1, -3.9),
             (5.1, -0.42), (2.05, -0.42)]),          # pins 15/16 -> C3, L1.2, down to C4 under L1 (5 Dec)
    ("BAT", [(2.05, 0.6), (2.05, 1.45), (2.8, 1.45), (2.8, 3.4), (6.1, 3.4), (6.1, 0.6)]),   # pins 13/14 -> C5
    ("PMID", [(-0.95, -2.2), (-0.55, -2.2), (-0.55, -3.9), (-3.7, -3.9), (-3.7, -5.0), (-8.4, -5.0), (-8.4, -3.0),
              (-0.95, -3.0)]),                                                         # pin 23 -> C2, C23
    ("VBUS", [(-6.6, -2.65), (-1.1, -2.65), (-1.1, -1.05), (-6.6, -1.05)]),             # pins 24 + 1 -> C1
]
FRAME_CHG_VIAS_REL = [("BAT", x, y) for x in (3.2, 4.1) for y in (1.2, 2.1, 3.0)]   # charger BAT zone -> In2 BAT plane:
#   6 vias (5 Dec, was 2) for up to 3 A charge current, ~0.5 A per via
_U1C = FRAME_PLACE["U1"][:2]
FRAME_AREAS = [(n, [(_U1C[0] + x, _U1C[1] + y) for x, y in pts]) for n, pts in FRAME_CHG_AREAS_REL] + [
    ("SW_BST", [(3.33, 0.70), (6.13, 0.70), (6.13, 1.38), (6.68, 1.38), (6.68, 1.90), (6.13, 1.90), (6.13, 2.60),
                (3.33, 2.60)]),            # U7.2 left exit (between VIN and PGND) -> L2.2, wide outside the pin gap
    ("5V1", [(8.33, 1.25), (9.83, 1.25), (9.83, -10.30), (8.33, -10.30)]),     # U7.9 down the VOUT column to C20-22 (Fig. 39)
    ("BAT", [(-0.2, 3.1), (3.95, 3.1), (3.95, 6.1), (1.75, 6.1), (1.75, 10.9), (-0.2, 10.9)]),   # boost input: L2.1, C19.1,
]                                                                              #   C18.1 and their plane vias (5 Dec)
FRAME_AREA_VIAS = [(n, _U1C[0] + x, _U1C[1] + y) for n, x, y in FRAME_CHG_VIAS_REL]
# extra plane vias for high-current pads: (ref, pad) -> vias
FRAME_FANOUT_N = {("U1", "13"): 2, ("U1", "14"): 2, ("C5", "1"): 2, ("L2", "1"): 4, ("U7", "3"): 1,
                  ("U7", "1"): 3, ("U7", "5"): 1, ("C18", "1"): 2, ("C19", "1"): 2}


def _arm(k):
    mx, my = MOTORS[k]
    r = math.hypot(mx, my)
    return (mx / r, my / r), (-my / r, mx / r)              # along the arm (outward), across (= ESC pad order)


def _ab_to_k(k, a, b):
    (ux, uy), (vx, vy) = _arm(k)
    return to_kicad(a * ux + b * vx, a * uy + b * vy)


def _k_to_ab(k, x, y):
    (ux, uy), (vx, vy) = _arm(k)
    sx, sy = x - ORIGIN_X, ORIGIN_Y - y
    return sx * ux + sy * uy, sx * vx + sy * vy


def _pad_ab(board, k, ref, pin):
    pd = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == str(pin)][0]
    q = pd.GetPosition()
    return _k_to_ab(k, pcbnew.ToMM(q.x), pcbnew.ToMM(q.y))


def frame_switch_layout(board):
    """Per ESC block (arm coordinates a = along the arm, b = across): the B.Cu zone polygons, hand stubs and BAT
    vias. Everything is derived from the placed pad positions."""
    zones, tracks, vias = [], [], []
    npth = [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y), pcbnew.ToMM(max(p.GetDrillSize().x, p.GetDrillSize().y)) / 2)
            for f in board.GetFootprints() for p in f.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH]
    keep_c = frame_courtyards(board)
    near_hole = lambda x, y: any(math.hypot(x - hx, y - hy) < hr + 0.15 + 0.3 + 0.05 for hx, hy, hr in npth)
    for k, (jref, (u, cvin, rct, ron)) in enumerate(FRAME_MOTOR_BLOCKS.items()):
        P = lambda ref, pin: _pad_ab(board, k, ref, pin)
        vout_a = max(P(u, n)[0] for n in (6, 7, 8))           # VOUT pins face the outer row
        vin_a = min(P(u, n)[0] for n in (1, 2, 3, 4))
        j1a, j1b = P(jref, 1)                                  # ESC pad 1 (+)
        j3b = P(jref, 3)[1]
        ron_a = P(ron, 1)[0]
        cv = P(cvin, 1)                                        # C10 BAT pad
        # ESCk_V: neck from the VOUT pins, then a block round ESC pad 1 (stops short of the GND pads 3 / 4)
        # 5 Dec: no neck - the pour fans out from the VOUT pins straight to ESC pad 1 (R15 moved below CT pin 9); the fill
        # keeps its clearance to pin 9 / the CT track and to ESC pad 2 (DShot)
        n0, n1 = P(u, 8)[1] - 0.2, P(u, 6)[1] + 0.3
        esc = [(vout_a - 0.1, n0), (vout_a - 0.1, n1), (j1a - 1.6, n1), (j1a - 1.6, j3b - 1.05), (j1a + 1.1, j3b - 1.05),
               (j1a + 1.1, j1b - 1.1), (vout_a + 0.45, j1b - 1.1), (vout_a + 0.45, n0)]
        zones.append((f"ESC{k + 1}_V", [_ab_to_k(k, a, b) for a, b in esc]))
        # BAT: VIN pins + C10 BAT pad + a via field toward the centre (stops short of R11 and the ON stub)
        bat_a0 = ron_a + 0.75
        bat = [(bat_a0, -1.05), (vin_a + 0.3, -1.05), (vin_a + 0.3, cv[1] + 0.75), (bat_a0, cv[1] + 0.75)]
        zones.append(("BAT", [_ab_to_k(k, a, b) for a, b in bat]))
        # 15 BAT vias per switch, packed up to its VIN pins (5 Dec): candidate rows 0.9 mm apart from 1.3 mm off the
        # pins; the 15 nearest that clear the VIN pins, C10, the FC mounting holes and every courtyard are kept
        cand = []
        for a in (vin_a - 1.3, vin_a - 2.2, vin_a - 3.1, vin_a - 4.0):
            for b in (-0.55, 0.35, 1.25, 2.15, 3.05):
                x, y = _ab_to_k(k, a, b)
                if (a + 0.3 + 0.2 < vin_a - 0.3 or b > 0.95) and \
                        not (abs(a - cv[0]) < 0.75 + 0.5 and abs(b - cv[1]) < 0.5 + 0.5) and not near_hole(x, y) and \
                        not any(_in_poly(kp, x, y) or min(_segd(x, y, *p1, *p2) for p1, p2 in zip(kp, kp[1:] + kp[:1])) < 0.3
                                for kp in keep_c):
                    cand.append(("BAT", x, y))
        vias += cand[:15]
        # CT: pin 9 -> R15 pad 1 (outer end), straight across; ON: pin 10 -> R11 pad 1 below the VIN side
        ct9, r15 = P(u, 9), P(rct, 1)
        tracks.append((f"ESC{k + 1}_CT", 0.25, [ct9, (ct9[0], r15[1]), r15]))     # straight down into R15 pad 1
        on10, r11 = P(u, 10), P(ron, 1)
        tracks.append((f"ON{k + 1}", 0.25, [on10, (on10[0], -1.6), (r11[0] + 0.6, -1.6), r11]))
        g5, c2 = P(u, 5), P(cvin, 2)                           # GND pin 5 -> C10 GND pad (it has the plane via)
        tracks.append(("GND", 0.25, [g5, (g5[0], g5[1] + 0.9), c2]))
        for i in (-3, -2, -1):
            tracks[i] = (tracks[i][0], tracks[i][1], [_ab_to_k(k, *q) for q in tracks[i][2]])
    # charger / boost areas, their vias; U1 GND pins 6, 9, 17, 18 tie into the exposed pad (its via grid reaches the
    # GND planes); U7 FB (pin 6, 5V1) escapes to a via the router picks up
    zones += [(n, [to_kicad(x, y) for x, y in pts]) for n, pts in FRAME_AREAS]
    vias += [(n, *to_kicad(x, y)) for n, x, y in FRAME_AREA_VIAS]
    u1 = board.FindFootprintByReference("U1")
    ep_c = [p for p in u1.Pads() if p.GetNumber() == "25"][0].GetPosition()
    ex, ey = pcbnew.ToMM(ep_c.x), pcbnew.ToMM(ep_c.y)
    for n in ("6", "9", "17", "18"):
        q = [p for p in u1.Pads() if p.GetNumber() == n][0].GetPosition()
        px, py = pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)
        if abs(ex - px) > abs(ey - py):                                # 0.55 mm inward: across the gap onto the EP
            end = (px + math.copysign(0.55, ex - px), py)
        else:
            end = (px, py + math.copysign(0.55, ey - py))
        tracks.append(("GND", 0.2, [(px, py), end]))
    # REGN: pin 22 straight down to C6 (boxed in between BTST and PMID)
    def padk(ref, n):
        q = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == n][0].GetPosition()
        return pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)
    r22, c6 = padk("U1", "22"), padk("C6", "1")
    tracks.append(("REGN", 0.2, [r22, (r22[0], c6[1] - 0.9), (c6[0], c6[1] - 0.9), c6]))   # down, left to C6 (Fig. 12-2 order)
    # USB-C supply (5 Dec): both VBUS pad pairs (A4/B9, A9/B4) -> short bottom stubs -> 2 vias each; VBUS on the top layer
    # (free there, under the cell) joins them and runs below the cell's GND tab to 3 vias into the charger's VBUS area by
    # C1; CC1 / CC2 straight on the bottom to R1 / R2 (5.1k pull-downs) - nothing to cross with VBUS on top
    def pd(ref, n):
        k = padk(ref, n)
        return k[0] - ORIGIN_X, ORIGIN_Y - k[1]
    K = lambda x, y: to_kicad(x, y)
    a9, a4, a5, b5 = pd("J10", "A9"), pd("J10", "A4"), pd("J10", "A5"), pd("J10", "B5")
    r1, r2 = pd("R1", "1"), pd("R2", "1")
    # 3 A (user 5 Dec): 1.5 mm on the top layer, 3 vias per J10 pad pair (each pair carries half), 5 into the charger area:
    # <= ~1 A per 0.3 mm via
    vt = [(a9[0] + 1.8, a9[1] + 0.5), (a9[0] + 2.5, a9[1] + 0.5), (a9[0] + 3.2, a9[1] + 0.5)]
    vb = [(a4[0] + 1.8, a4[1] - 0.3), (a4[0] + 2.5, a4[1] - 0.3), (a4[0] + 2.15, a4[1] - 0.9)]
    tracks.append(("VBUS", 0.6, [K(*a9), K(a9[0] + 0.9, a9[1]), K(*vt[0]), K(*vt[2])]))
    tracks.append(("VBUS", 0.6, [K(*a4), K(a4[0] + 0.9, a4[1]), K(*vb[0]), K(*vb[1])]))
    tracks.append(("VBUS", 0.6, [K(*vb[0]), K(*vb[2]), K(*vb[1])]))
    u1c = board.FindFootprintByReference("U1").GetPosition()
    cx1, cy1 = pcbnew.ToMM(u1c.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(u1c.y)
    vc = [(cx1 - 4.0, cy1 - 1.5), (cx1 - 4.0, cy1 - 2.25), (cx1 - 3.35, cy1 - 1.85),   # in the VBUS area, between C1 and U1
          (cx1 - 6.4, cy1 - 1.85), (cx1 - 6.4, cy1 - 1.1)]                             # ... and left of C1
    xm = vt[1][0] + 0.6                                              # east of the D+ via
    tracks.append(("VBUS", 1.5, [K(*vt[0]), K(*vt[2])], "F"))
    tracks.append(("VBUS", 1.5, [K(*vb[0]), K(xm, vb[1][1])], "F"))
    tracks.append(("VBUS", 1.0, [K(*vb[0]), K(*vb[2]), K(*vb[1])], "F"))
    tracks.append(("VBUS", 1.5, [K(xm, vt[0][1]), K(xm, vb[0][1]), K(xm + 1.35, a4[1] + 0.7), K(cx1 - 9.0, a4[1] + 0.7),
                                 K(*vc[1])], "F"))
    tracks.append(("VBUS", 0.8, [K(*vc[1]), K(*vc[0]), K(*vc[2]), K(*vc[1])], "F"))   # 0.8: clear of U1's D+ escape via
    tracks.append(("VBUS", 1.2, [K(*vc[1]), K(*vc[3]), K(*vc[4])], "F"))      # from the lower via: clear of the D+ escape via
    vias += [("VBUS", *K(*v)) for v in vt + vb + vc]
    tracks.append(("CC1", 0.2, [K(*a5), K(r1[0], a5[1]), K(*r1)]))
    tracks.append(("CC2", 0.2, [K(*b5), K(r2[0], b5[1]), K(*r2)]))
    r21, c7 = padk("U1", "21"), padk("C7", "1")
    tracks.append(("BTST", 0.2, [r21, (r21[0], c7[1]), c7]))          # BTST pin 21 straight down to C7.1 (5 Dec)
    # boost CC / EN (5 Dec, Fig. 39): pin 4 -> C24.1 -> R20.1 and pin 7 -> R19.1, round the FB / AGND escape vias above
    # the top row (scad offsets from each pin; KiCad y runs down)
    p4, p7 = padk("U7", "4"), padk("U7", "7")
    c24, r20, r19 = padk("C24", "1"), padk("R20", "1"), padk("R19", "1")
    tracks.append(("BOOST_CC", 0.2, [p4, (p4[0], p4[1] - 0.35), (p4[0] - 0.33, p4[1] - 0.35), (p4[0] - 0.33, c24[1]), c24]))
    # L2 input (BAT pad) -> VIN (pin 3) on the bottom layer (user 5 Dec, Fig. 39: L from the VIN copper), above the SW_BST
    # area and left of the CC stub; C19 (input cap) straight down into L2's BAT pad
    p3, l21, c19 = padk("U7", "3"), padk("L2", "1"), padk("C19", "1")
    tracks.append(("BAT", 0.5, [(l21[0] + 1.6, l21[1]), (p3[0] - 1.58, p3[1] - 0.78), (p3[0] - 0.58, p3[1] - 0.78)]))
    tracks.append(("BAT", 0.3, [(p3[0] - 0.58, p3[1] - 0.78), (p3[0], p3[1] - 0.13), p3]))
    tracks.append(("BAT", 0.5, [c19, (c19[0], l21[1])]))
    tracks.append(("BAT", 0.5, [padk("C18", "1"), c19]))              # C18 (second input cap) down into C19 / L2 (5 Dec)
    tracks.append(("BOOST_CC", 0.2, [c24, r20]))
    tracks.append(("BOOST_EN", 0.2, [p7, (p7[0], p7[1] - 0.35), (p7[0] + 0.65, p7[1] - 1.0), (p7[0] + 0.65, p7[1] - 2.35),
                                     (r19[0], p7[1] - 2.35), r19]))
    p23 = padk("U1", "23")                                             # PMID: the zone cannot neck in between pins 22 / 24
    tracks.append(("PMID", 0.25, [p23, (p23[0], p23[1] + 1.1)]))
    a7, b7 = padk("J10", "A7"), padk("J10", "B7")                      # CHG_DM: A7 / B7 joined round the west pad ends
    xw = a7[0] - 0.9
    tracks.append(("CHG_DM", 0.2, [a7, (xw, a7[1]), (xw, b7[1]), b7]))
    tracks.append(("CHG_DM", 0.2, [(xw, a7[1] + 0.5), (xw - 0.6, a7[1] + 0.5)]))   # DM via west of the loop
    vias.append(("CHG_DM", xw - 0.6, a7[1] + 0.5))
    b6, a6 = padk("J10", "B6"), padk("J10", "A6")                      # CHG_DP: B6 / A6 joined east of the pads, via NE
    xe = b6[0] + 0.9
    tracks.append(("CHG_DP", 0.2, [a6, (xe, a6[1]), (xe, b6[1]), b6]))
    mid = (a6[1] + b6[1]) / 2
    # USB D+ / D- to the BQ25606 by hand (the router boxes itself in at pins 3 / 4): staggered vias west of U1,
    # F.Cu runs that do not cross (DM north of DP), clear of the J10 GND fan-out vias and the NPTH peg
    u3, u4 = padk("U1", "3"), padk("U1", "4")
    v3, v4 = (u3[0] - 1.44, u3[1] + 0.4), (u4[0] - 1.34, u4[1] - 0.2)
    tracks.append(("CHG_DP", 0.2, [u3, (u3[0] - 0.84, u3[1]), v3]))
    tracks.append(("CHG_DM", 0.2, [u4, (u4[0] - 0.74, u4[1]), v4]))
    # (5 Dec: v3 / v4 are now bottom-layer corners - the D+ / D- pair arrives on the bottom - so no vias there)
    dmv = (xw - 0.6, a7[1] + 0.5)
    # USB D+ / D- to the BQ25606 (5 Dec): D- hops the pad row on the top layer to a via east of the D+ loop; then a 0.2 mm
    # pair on the bottom between CC2 and CC1, under the GND tab's via field, north up the corridor between the tab vias
    # and the charger, east above D1 and down into U1's D+ / D- escape vias (v3 / v4) from above - no crossings
    a6d = pd("J10", "A6")
    v3d = (v3[0] - ORIGIN_X, ORIGIN_Y - v3[1]); v4d = (v4[0] - ORIGIN_X, ORIGIN_Y - v4[1])
    xdp, xdm = cx1 - 10.4, cx1 - 10.9                          # corridor (east of the tab vias, west of C23 / PMID)
    ydp, ydm = cy1 + 3.6, cy1 + 4.05
    xe_d = a6d[0] + 0.905                                      # the D+ loop column
    vdm = (xe_d + 0.695, a6d[1] + 0.55)                        # D- via east of the D+ loop
    tracks.append(("CHG_DM", 0.2, [dmv, K(*vdm)], "F"))
    vias.append(("CHG_DM", *K(*vdm)))
    tracks.append(("CHG_DP", 0.2, [K(xe_d, a6d[1]), K(xe_d + 0.25, a6d[1] - 0.25), K(xdp, a6d[1] - 0.25), K(xdp, ydp),
                                   K(v3d[0] - 0.6, ydp), K(v3d[0] - 0.6, v3d[1] + 0.35), K(*v3d)]))
    tracks.append(("CHG_DM", 0.2, [K(*vdm), K(vdm[0] + 0.3, a6d[1] + 0.3), K(xdm, a6d[1] + 0.3), K(xdm, ydm),
                                   K(v4d[0], ydm), K(*v4d)]))
    # GND stitching round the USB-C (5 Dec): clear of VBUS (both layers), CC and the D+ / D- pair
    gtop = ((-41.0, -0.6), (-39.3, -0.6), (-36.6, -1.0), (-36.6, -2.2))   # mirrored about J10's centre line (y -4.9)
    gbot = tuple((x, -9.8 - y - (0.5 if x > -37 else 0)) for x, y in gtop)   # the east pair 0.5 lower: the top VBUS run is at y -6.6
    vias += [("GND", *K(x, y)) for x, y in gtop + gbot]
    # Charger signal pins (5 Dec), bottom layer unless noted:
    u1p = lambda n: pd("U1", n)
    p5, p7, p8, p10, p11 = u1p("5"), u1p("7"), u1p("8"), u1p("10"), u1p("11")
    # STAT: west off pin 5, north in the gap between pin 6 and the D- lane, over the D- lane's corner, west to D1
    d11, d12, r71, r72 = pd("D1", "1"), pd("D1", "2"), pd("R7", "1"), pd("R7", "2")
    tracks.append(("CHG_STAT", 0.2, [K(*p5), K(-23.05, p5[1]), K(-23.33, p5[1] + 0.28), K(-23.33, 4.5),
                                     K(d11[0], 4.5), K(*d11)]))
    tracks.append(("STAT_LED", 0.25, [K(*d12), K(d12[0], r72[1] - 0.3), K(r72[0], r72[1] - 0.3), K(*r72)]))
    # ILIM / ICHG straight up into R4 / R3
    r41, r31 = pd("R4", "1"), pd("R3", "1")
    tracks.append(("ILIM", 0.2, [K(*p8), K(p8[0], 3.9), K(r41[0] + 0.45, 4.9), K(*r41)]))
    tracks.append(("ICHG", 0.2, [K(*p10), K(*r31)]))
    # CHG_PG: stub + via north-west of pin 7 (joins the J6 signal routing later)
    vpg = (-22.35, 2.9)
    tracks.append(("CHG_PG", 0.2, [K(*p7), K(p7[0], 2.6), K(*vpg)])); vias.append(("CHG_PG", *K(*vpg)))
    # CHG_PG on to the FC (J6.8), 5 Dec: over the top - south past the USB D+/D- and VBUS vias, under the REGN via, east
    # along y -6.2, diagonally past the C8 GND via to a via just outside J6's courtyard, then a bottom stub into J6.8
    j68, vpg2 = pd("J6", "8"), (-5.0, -11.6)
    tracks.append(("CHG_PG", 0.2, [K(*vpg), K(vpg[0], -6.2), K(-12.0, -6.2), K(-6.6, -11.6), K(*vpg2)], "F"))
    vias.append(("CHG_PG", *K(*vpg2)))
    tracks.append(("CHG_PG", 0.2, [K(*vpg2), K(*j68)]))
    # TS: pin 11 up over the BAT area, east to R6.1 and up past R6 to R5.2; on north and west to the thermistor TH1
    r61, r52, th1 = pd("R6", "1"), pd("R5", "2"), pd("TH1", "1")
    tracks.append(("TS", 0.2, [K(*p11), K(p11[0], 3.75), K(-16.6, 3.75), K(-16.6, r52[1]), K(*r52)]))
    tracks.append(("TS", 0.2, [K(r61[0], 3.75), K(*r61)]))
    vts = (-16.6, 8.4)                                                 # TS over the top to TH1 (the SYS / PWR_SW run to SW1 passes below)
    tracks.append(("TS", 0.25, [K(-16.6, r52[1]), K(*vts)])); vias.append(("TS", *K(*vts)))
    tracks.append(("TS", 0.25, [K(*vts), K(-17.1, 8.9), K(th1[0] + 0.5, 8.9), K(th1[0], 9.4), K(*th1)], "F"))
    # REGN to R5.1 (TS divider top): via on the C6 REGN run, over the top layer past the IC, via east of R5
    r51 = pd("R5", "1")
    vra, vrb = (-21.22, -5.1), (r51[0] + 1.15, r51[1])            # vra in the gap between C6 and C7
    vias += [("REGN", *K(*vra)), ("REGN", *K(*vrb))]
    tracks.append(("REGN", 0.25, [K(vra[0], -4.425), K(*vra)]))
    tracks.append(("REGN", 0.25, [K(*vra), K(-18.6, -2.48), K(-18.6, 4.6), K(vrb[0] - 0.675, 4.6), K(*vrb)], "F"))
    tracks.append(("REGN", 0.25, [K(*vrb), K(*r51)]))
    # U2 (TPS22810 Pico supply switch, 5 Dec): SYS from the charger area into C8 / pin 1; UVLO divider R8 / R9 / R10;
    # VSYS_SW (pins 5 / 6) to C9, D2 and R10; VSYS (D2 cathode) down to J6.6 / J6.5 for the FC
    u2p = lambda n: pd("U2", n)
    c81, c91, d21, d22 = pd("C8", "1"), pd("C9", "1"), pd("D2", "1"), pd("D2", "2")
    r81, r82, r91, r101, r102 = pd("R8", "1"), pd("R8", "2"), pd("R9", "1"), pd("R10", "1"), pd("R10", "2")
    tracks.append(("SYS", 0.8, [K(-12.6, c81[1]), K(*c81)]))
    tracks.append(("SYS", 0.8, [K(*c81), K(c81[0], -2.2), K(c81[0] + 1.25, u2p("1")[1]), K(*u2p("1"))]))
    tracks.append(("VSYS_SW", 0.8, [K(*u2p("5")), K(*u2p("6")), K(u2p("6")[0], -3.0), K(d22[0], -3.34), K(*d22)]))
    tracks.append(("VSYS_SW", 0.8, [K(u2p("6")[0], -3.0), K(c91[0], -3.0), K(*c91)]))
    tracks.append(("VSYS_SW", 0.3, [K(*u2p("5")), K(-3.35, 0.0), K(r102[0], 0.35), K(*r102)]))
    tracks.append(("UVLO", 0.25, [K(*u2p("3")), K(u2p("3")[0], 2.5), K(r82[0], 3.8), K(*r82)]))
    tracks.append(("UVLO", 0.25, [K(*r82), K(-6.6, r82[1]), K(-6.6, 5.6), K(-6.205, r91[1]), K(*r91)]))
    tracks.append(("UVLO", 0.25, [K(*r91), K(*r101)]))
    j65, j66 = pd("J6", "5"), pd("J6", "6")
    tracks.append(("VSYS", 0.8, [K(*d21), K(d21[0], -7.6), K(d21[0] + 0.7, -8.3), K(j66[0], -8.3), K(*j66),
                                 K(j65[0], j66[1] - 2.0), K(*j65)]))
    # SW1 (power slide switch) enable loop: SYS out and PWR_SW back, 0.3 mm side by side north of the charger to the
    # switch by the USB-C; SYS taps R7 (STAT LED) on the way
    sw1, sw2 = pd("SW1", "1"), pd("SW1", "2")
    tracks.append(("SYS", 0.3, [K(-9.2, -1.42), K(-9.2, 9.4), K(-43.4, 9.4),
                                K(-43.4, sw1[1]), K(*sw1)]))
    tracks.append(("SYS", 0.3, [K(r71[0], 9.4), K(*r71)]))
    tracks.append(("PWR_SW", 0.3, [K(*r81), K(r81[0], 9.9), K(-44.0, 9.9), K(-44.0, sw2[1]), K(*sw2)]))
    # Boost (U7) outputs (5 Dec): 5V1 from the output-cap area up the top layer to the Pi supply connector J8.1 - three
    # vias in the area (between the caps), 0.8 mm east of U7 / R19, then diagonally past the J8 GND pin; BOOST_EN from
    # R19 round the east of the block on the bottom and west below the J5 pad row to J5.5 (FC GPIO)
    v5 = [(9.1, -0.8), (9.1, -4.635), (9.1, -7.925)]
    vias += [("5V1", *K(*v)) for v in v5[1:]]
    j81, j55 = pd("J8", "1"), pd("J5", "5")
    tracks.append(("5V1", 0.8, [K(*v5[2]), K(*v5[0]), K(11.2, 1.3), K(11.2, 11.1), K(*j81)], "F"))
    tracks.append(("BOOST_EN", 0.2, [K(12.1, 5.3), K(13.2, 5.3), K(13.2, 10.4), K(6.0, 10.4), K(6.0, 11.6),
                                     K(j55[0], 11.6), K(*j55)]))
    # DShot / ON from the FC sockets to the four ESC switch blocks (5 Dec). Each pair leaves its J5 / J6 pins in the
    # 1.2 mm channel between the two pad rows (lanes 0.25 mm off the channel centre, 0.2 mm tracks), out past the
    # socket end. ON stays on the bottom to the 100k pull-down (R11-R14) pad 1. DShot hops to the top just outside the
    # socket courtyard and runs the 45 deg line through the ESC connector's pin 2 (between the cell's BAT via field and
    # the block's GND vias) - the blocks are 90 deg rotations of each other, so the same offsets serve all four
    # NE: DSHOT1 (J5.3, inner row) / ON1 (J5.4, outer row)
    tracks.append(("DSHOT1", 0.2, [K(*pd("J5", "3")), K(5.0, 14.75), K(11.15, 14.75), K(11.6, 14.3)]))
    vias.append(("DSHOT1", *K(11.6, 14.3)))
    tracks.append(("DSHOT1", 0.2, [K(11.6, 14.3), K(16.1, 14.3), K(*pd("J1", "2"))], "F"))
    r11 = pd("R11", "1")
    tracks.append(("ON1", 0.2, [K(*pd("J5", "4")), K(3.0, 15.25), K(17.0, 15.25), K(r11[0], r11[1] - 0.58), K(*r11)]))
    # NW: DSHOT4 (J5.10, outer) / ON4 (J5.9, inner)
    tracks.append(("DSHOT4", 0.2, [K(*pd("J5", "10")), K(-9.0, 15.25), K(-11.15, 15.25), K(-11.5, 15.6)]))
    vias.append(("DSHOT4", *K(-11.5, 15.6)))
    tracks.append(("DSHOT4", 0.2, [K(-11.5, 15.6), K(-13.8, 15.6), K(*pd("J4", "2"))], "F"))
    r14 = pd("R14", "1")
    tracks.append(("ON4", 0.2, [K(*pd("J5", "9")), K(-7.0, 14.75), K(-16.5, 14.75), K(-16.5, r14[1] - 1.71), K(*r14)]))
    # SE: DSHOT2 (J6.3, outer) / ON2 (J6.4, inner)
    tracks.append(("DSHOT2", 0.2, [K(*pd("J6", "3")), K(5.0, -15.25), K(11.15, -15.25), K(11.5, -15.6)]))
    vias.append(("DSHOT2", *K(11.5, -15.6)))
    tracks.append(("DSHOT2", 0.2, [K(11.5, -15.6), K(13.8, -15.6), K(*pd("J2", "2"))], "F"))
    r12 = pd("R12", "1")
    tracks.append(("ON2", 0.2, [K(*pd("J6", "4")), K(3.0, -14.75), K(16.5, -14.75), K(16.5, r12[1] + 1.71), K(*r12)]))
    # SW: DSHOT3 (J6.10, inner) / ON3 (J6.9, outer)
    tracks.append(("DSHOT3", 0.2, [K(*pd("J6", "10")), K(-9.0, -14.75), K(-11.15, -14.75), K(-11.5, -14.4)]))
    vias.append(("DSHOT3", *K(-11.5, -14.4)))
    tracks.append(("DSHOT3", 0.2, [K(-11.5, -14.4), K(-16.2, -14.4), K(*pd("J3", "2"))], "F"))
    r13 = pd("R13", "1")
    tracks.append(("ON3", 0.2, [K(*pd("J6", "9")), K(-7.0, -15.25), K(-17.0, -15.25), K(r13[0], r13[1] + 0.58), K(*r13)]))
    # UART0 RX / TX and PI_INT (5 Dec): J7 (Pi UART JST, top side) pins run south on the top over the J5 socket to vias
    # just below its courtyard (no via under either connector), then up on the bottom into J5 - TX straight into the
    # inner row, RX / PI_INT between the inner-row pads to the outer row
    for net, jp, j5, xm, ybend in (("UART0_RX", "2", "8", -5.0, 16.0), ("UART0_TX", "3", "7", -3.0, 15.0),
                                   ("PI_INT", "4", "6", -1.0, 15.5)):
        p7, p5, vy = pd("J7", jp), pd("J5", j5), 11.7
        tracks.append((net, 0.2, [K(*p7), K(p7[0], ybend), K(xm, ybend - abs(xm - p7[0])), K(xm, vy)], "F"))
        vias.append((net, *K(xm, vy)))
        tracks.append((net, 0.2, [K(xm, vy), K(*p5)]))
    # (4 Dec: the F.Cu runs J10 vias -> U1 vias dropped with the charger move - they would cross the cell's GND tab on
    #  the top; the router joins dpv / dmv to v3 / v4)
    # J5.2 is GND since the header remap (4 Dec; the old DSHOT2 stub + via here went with it): tie it to J5.1 (GND, has
    # the plane via) across the socket's two rows - room for its own via would be under J7 / J8 on the top
    # (5 Dec: the tie now goes north to J8.2 - a GND through-hole pad, so on every layer - leaving the channel between
    #  the rows free for the DShot / ON lanes)
    j52 = pd("J5", "2")
    tracks.append(("GND", 0.4, [K(*j52), K(j52[0], 17.9), K(pd("J8", "2")[0] + 0.3, 18.9), K(*pd("J8", "2"))]))
    fb = [p for p in board.FindFootprintByReference("U7").Pads() if p.GetNumber() == "6"][0].GetPosition()
    fx, fy = pcbnew.ToMM(fb.x), pcbnew.ToMM(fb.y)
    fsx, fsy = fx - ORIGIN_X, ORIGIN_Y - fy
    tracks.append(("5V1", 0.2, [(fx, fy), to_kicad(fsx, fsy + 1.1), to_kicad(fsx + 0.15, fsy + 1.65)]))   # FB up, via
    vias.append(("5V1", *to_kicad(fsx + 0.15, fsy + 1.65)))
    # FB -> VOUT (5 Dec): top-layer link from the FB via down to a via in the 5V1 column under U7's VOUT pin, between
    # U7 and C20 (the FB node joins the output at the caps, Fig. 39)
    u7c = board.FindFootprintByReference("U7").GetPosition()
    ux7, uy7 = pcbnew.ToMM(u7c.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(u7c.y)
    vo = to_kicad(ux7 + 1.17, uy7 - 2.6)
    tracks.append(("5V1", 0.25, [to_kicad(fsx + 0.15, fsy + 1.65), vo], "F"))
    vias.append(("5V1", *vo))
    ag = [p for p in board.FindFootprintByReference("U7").Pads() if p.GetNumber() == "5"][0].GetPosition()
    ax_, ay_ = pcbnew.ToMM(ag.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(ag.y)
    tracks.append(("GND", 0.2, [to_kicad(ax_, ay_), to_kicad(ax_, ay_ + 0.6), to_kicad(ax_ - 0.2, ay_ + 1.0)]))  # AGND up, via
    vias.append(("GND", *to_kicad(ax_ - 0.2, ay_ + 1.0)))
    return zones, tracks, vias


def _add_track(board, net, w, pts, layer=pcbnew.B_Cu):
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(V(*a))
        t.SetEnd(V(*b))
        t.SetWidth(mm(w))
        t.SetLayer(layer)
        t.SetNet(board.FindNet(net))
        board.Add(t)


def _add_via(board, net, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(V(x, y))
    v.SetWidth(mm(d))
    v.SetDrill(mm(drill))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetNet(board.FindNet(net))
    board.Add(v)


def _segd(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def plane_fanout(board, nets=FRAME_PLANES, avoid=(), skip=(), keepout=()):
    """A via (or FRAME_FANOUT_N of them) beside every SMD pad of a plane net, joined by a short stub; via grids inside
    big pads (cell tabs, exposed pads). avoid: [(net, polygon)] areas only that net's vias may use (switch zones);
    skip: {(ref, pad)} already served (zone pads). keepout: [(x0, y0, x1, y1)] mm rectangles (part courtyards) no
    fan-out via may use, except the thermal grid inside a big pad (exposed pad, per the datasheet). Returns (vias,
    failed pads)."""
    outline = [to_kicad(x, y) for x, y in board_outline_pts()]
    edges = list(zip(outline, outline[1:] + outline[:1]))
    pads = []                                              # (net, bbox, layers F/B, is_hole)
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            if not (pd.IsOnLayer(pcbnew.F_Cu) or pd.IsOnLayer(pcbnew.B_Cu)):
                continue                                   # paste-only apertures (inside the U1 exposed pad)
            pads.append((pd.GetNetname(), _bbox(pd), (pd.IsOnLayer(pcbnew.F_Cu), pd.IsOnLayer(pcbnew.B_Cu)),
                         pd.GetDrillSize().x > 0))
    segs, pts = [], []                                     # existing copper: (net, layer idx, seg / point)
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            q = t.GetPosition()
            pts.append((t.GetNetname(), pcbnew.ToMM(q.x), pcbnew.ToMM(q.y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2))
        else:
            a, b = t.GetStart(), t.GetEnd()
            segs.append((t.GetNetname(), 0 if t.GetLayer() == pcbnew.F_Cu else 1,
                         (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y), pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)), pcbnew.ToMM(t.GetWidth()) / 2))
    r, CL = 0.3, 0.2

    def box_d(x, y, bb):
        return math.hypot(max(bb[0] - x, 0, x - bb[2]), max(bb[1] - y, 0, y - bb[3]))

    def in_keepout(x, y):
        for k in keepout:
            if isinstance(k[0], (int, float)):             # rectangle (x0, y0, x1, y1)
                if k[0] - r <= x <= k[2] + r and k[1] - r <= y <= k[3] + r:
                    return True
            elif _in_poly(k, x, y) or min(_segd(x, y, *a, *b) for a, b in zip(k, k[1:] + k[:1])) < r:
                return True                                # polygon (courtyard outline): the whole via stays outside
        return False

    def via_ok(x, y, net, thermal=False):
        if not thermal and in_keepout(x, y):
            return False
        if not _in_poly(outline, x, y) or min(_segd(x, y, *a, *b) for a, b in edges) < r + 0.5:
            return False
        for n, poly in avoid:
            if n != net and _in_poly(poly, x, y):
                return False
        for n, bb, _l, hole in pads:
            need = r + (0.3 if hole else CL) if (n != net or hole) else -1
            if need > 0 and box_d(x, y, bb) < need:
                return False
        for n, px, py, pr in pts:
            if math.hypot(x - px, y - py) < r + pr + (CL if n != net else 0.15):
                return False
        for n, _l, s, w in segs:
            if n != net and _segd(x, y, *s) < r + w + CL:
                return False
        return True

    def seg_box_d(x0, y0, x1, y1, bb):                    # exact distance segment <-> rectangle
        n_ = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.05))   # FC v02, 3 Dec: a stub crossing a pad's middle
        if any(bb[0] <= x0 + (x1 - x0) * k / n_ <= bb[2] and bb[1] <= y0 + (y1 - y0) * k / n_ <= bb[3]
               for k in range(n_ + 1)):
            return 0.0
        d = min(box_d(x0, y0, bb), box_d(x1, y1, bb))
        for cx_, cy_ in ((bb[0], bb[1]), (bb[2], bb[1]), (bb[0], bb[3]), (bb[2], bb[3])):
            d = min(d, _segd(cx_, cy_, x0, y0, x1, y1))
        return d

    def stub_ok(x0, y0, x1, y1, net, side, w):
        for n, bb, l, hole in pads:
            if n == net or not l[side]:
                continue
            if seg_box_d(x0, y0, x1, y1, bb) < w / 2 + CL + 0.02:
                return False
        for n, px, py, pr in pts:                          # other nets' vias (FC v02, 3 Dec: a GND stub crossed a 3V3 via)
            if n != net and _segd(px, py, x0, y0, x1, y1) < w / 2 + pr + CL:
                return False
        for k in range(6):                                 # board edge (FC v02, 3 Dec: a stub cut a fillet corner)
            sx, sy = x0 + (x1 - x0) * k / 5, y0 + (y1 - y0) * k / 5
            if min(_segd(sx, sy, *ea, *eb) for ea, eb in edges) < w / 2 + 0.42:
                return False
        for n, l, s, sw in segs:
            if n != net and l == side:
                for t_ in (0.0, 0.25, 0.5, 0.75, 1.0):
                    if _segd(x0 + t_ * (x1 - x0), y0 + t_ * (y1 - y0), *s) < w / 2 + sw + CL:
                        return False
        return True

    placed, failed = 0, []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        fx, fy = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
        for pd in fp.Pads():
            net = pd.GetNetname()
            if net not in nets or pd.GetDrillSize().x > 0 or (ref, pd.GetNumber()) in skip:
                continue
            side = 0 if pd.IsOnLayer(pcbnew.F_Cu) else 1
            x0, y0, x1, y1 = _bbox(pd)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            w_, h_ = x1 - x0, y1 - y0
            if w_ > 2.0 and h_ > 2.0:                          # big pad: via grid inside it
                n_in = 0
                for x in [x0 + 0.7 + 1.2 * i for i in range(int((w_ - 1.4) / 1.2) + 1)]:
                    for y in [y0 + 0.7 + 1.2 * j for j in range(int((h_ - 1.4) / 1.2) + 1)]:
                        if via_ok(x, y, net, thermal=True):
                            _add_via(board, net, x, y)
                            pts.append((net, x, y, r))
                            n_in += 1
                placed += n_in
                continue
            want = FRAME_FANOUT_N.get((ref, pd.GetNumber()), 1)
            dx, dy = cx - fx, cy - fy
            n = math.hypot(dx, dy)
            base = math.atan2(dy, dx) if n > 1e-6 else 0.0
            got = 0
            for dist in (0.55, 0.8, 1.1, 1.5, 2.0, 2.6):
                for k in range(16):
                    ang = base + ((k + 1) // 2) * (math.pi / 8) * (1 if k % 2 else -1)   # outward first, then fanning out
                    hx = abs(math.cos(ang)) * w_ / 2 + abs(math.sin(ang)) * h_ / 2
                    x, y = cx + math.cos(ang) * (hx + dist), cy + math.sin(ang) * (hx + dist)
                    if not via_ok(x, y, net):
                        continue
                    psz = pd.GetSize()
                    sw = max(0.25, min(0.4, pcbnew.ToMM(min(psz.x, psz.y))))
                    if not stub_ok(cx, cy, x, y, net, side, sw):      # the whole stub, from the pad centre
                        continue
                    _add_via(board, net, x, y)
                    _add_track(board, net, sw, [(cx, cy), (x, y)], pcbnew.F_Cu if side == 0 else pcbnew.B_Cu)
                    pts.append((net, x, y, r))
                    segs.append((net, side, (cx, cy, x, y), sw / 2))
                    got += 1
                    placed += 1
                    if got >= want:
                        break
                if got >= want:
                    break
            if got == 0:                                       # fine pitch: straight out along the pad, then a via
                psz = pd.GetSize()
                L, Wd = pcbnew.ToMM(max(psz.x, psz.y)), pcbnew.ToMM(min(psz.x, psz.y))
                o = pd.GetOrientation().AsRadians() if hasattr(pd.GetOrientation(), "AsRadians") else math.radians(pd.GetOrientationDegrees())
                ax_, ay_ = (math.cos(o), -math.sin(o)) if psz.x >= psz.y else (math.sin(o), math.cos(o))
                if ax_ * dx + ay_ * dy < 0:
                    ax_, ay_ = -ax_, -ay_
                sw = max(0.2, min(0.25, Wd))
                for ext in (0.3, 0.5, 0.8):
                    bx_, by_ = cx + ax_ * (L / 2 + ext), cy + ay_ * (L / 2 + ext)
                    if not stub_ok(cx, cy, bx_, by_, net, side, sw):
                        continue
                    for dist in (0.45, 0.7, 1.0, 1.4):
                        for k in range(12):
                            ang = math.atan2(ay_, ax_) + ((k + 1) // 2) * (math.pi / 6) * (1 if k % 2 else -1)
                            x, y = bx_ + math.cos(ang) * dist, by_ + math.sin(ang) * dist
                            if via_ok(x, y, net) and stub_ok(bx_, by_, x, y, net, side, sw):
                                _add_via(board, net, x, y)
                                _add_track(board, net, sw, [(cx, cy), (bx_, by_), (x, y)],
                                           pcbnew.F_Cu if side == 0 else pcbnew.B_Cu)
                                pts.append((net, x, y, r))
                                segs.append((net, side, (cx, cy, bx_, by_), sw / 2))
                                segs.append((net, side, (bx_, by_, x, y), sw / 2))
                                got = 1
                                placed += 1
                                break
                        if got:
                            break
                    if got:
                        break
            if got == 0:
                failed.append(f"{ref}.{pd.GetNumber()}")
    return placed, failed


FRAME_VIA_OK = ("BT1", "J10")   # vias allowed under: the cell (tented, top-side body) and the USB-C (GCT layout vias)


def frame_courtyards(board):
    """Courtyard outlines (KiCad mm) of every frame part except FRAME_VIA_OK and the mounting holes: via keep-outs."""
    out = []
    for f in board.GetFootprints():
        r = f.GetReference()
        if r in FRAME_VIA_OK or r.startswith("H"):
            continue
        f.BuildCourtyardCaches()
        c = f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
        if c.OutlineCount():
            ol = c.Outline(0)
            out.append([(pcbnew.ToMM(ol.CPoint(i).x), pcbnew.ToMM(ol.CPoint(i).y)) for i in range(ol.PointCount())])
    return out


def frame_electrical(board):
    """gen_pcb.py frame geom | frame finish (see FRAME_* above)."""
    global OUTLINE
    if not ({"geom", "finish"} & set(sys.argv)):
        return
    import frame_design as fd
    OUTLINE = frame_outline_pts
    nets = fd.build_nets()
    assign_nets(board, nets)
    zones, tracks, bvias = frame_switch_layout(board)
    for net, w, pts, *lay in tracks:
        _add_track(board, net, w, pts, pcbnew.F_Cu if lay == ["F"] else pcbnew.B_Cu)
    # GND / BAT plane vias stay clear of every part (user 4 Dec, review 29): courtyard outlines on both sides are
    # keep-outs; only the thermal grids inside big pads (BQ25606 exposed pad, cell tabs) and the USB-C (J10) may have vias
    keep = frame_courtyards(board)
    n_b0 = len(bvias)
    dropped = [v for v in bvias if any(_in_poly(k, v[1], v[2]) or
                                       min(_segd(v[1], v[2], *a, *b) for a, b in zip(k, k[1:] + k[:1])) < 0.3 for k in keep)]
    if dropped:
        print("  BAT vias dropped under parts:", [(n, round(x - ORIGIN_X, 2), round(ORIGIN_Y - y, 2)) for n, x, y in dropped])
    bvias = [v for v in bvias if not any(_in_poly(k, v[1], v[2]) or
                                         min(_segd(v[1], v[2], *a, *b) for a, b in zip(k, k[1:] + k[:1])) < 0.3
                                         for k in keep)]
    for net, x, y in bvias:
        _add_via(board, net, x, y)
    skip = {(u, str(n)) for u, *_ in FRAME_MOTOR_BLOCKS.values() for n in (1, 2, 3, 4, 5)} | \
           {(c, "1") for _u, c, *_ in FRAME_MOTOR_BLOCKS.values()} | \
           {("U1", n) for n in ("6", "9", "13", "14", "17", "18")} | {("C5", "1"), ("U7", "5"), ("J5", "2")}
    n_f, failed = plane_fanout(board, avoid=zones, skip=skip, keepout=keep)
    print(f"  nets {len(nets)}; switch stubs {len(tracks)}, BAT vias {len(bvias)} ({n_b0 - len(bvias)} dropped under parts); "
          f"plane vias {n_f}, "
          f"no via found for {failed or 'none'}")
    if "geom" in sys.argv and "power" in sys.argv:          # 5 Dec: power-stage copper (switch / charger / boost areas)
        for net, pts in zones:
            z = pcbnew.ZONE(board)
            z.SetLayer(pcbnew.B_Cu)
            z.SetNet(board.FindNet(net))
            z.SetAssignedPriority(2)
            z.SetLocalClearance(mm(0.25))
            z.SetMinThickness(mm(0.25))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            ol = z.Outline()
            ol.NewOutline()
            for x, y in pts:
                ol.Append(V(x, y))
            board.Add(z)
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    if "geom" in sys.argv:
        export_geom(board, nets, FRAME_GEOM, power=set(fd.POWER_NETS),
                    areas=[{"net": n, "layer": "B", "pts": pts} for n, pts in zones],
                    extra={n: {"width": w, "via_cost": 8.0} for n, w in FRAME_WIDTHS.items()},
                    planes=FRAME_PLANES, grid=0.05, widths={"signal": 0.2, "power": 0.5, "GND": 0.4}, diag=0.0,
                    margins=(6.0, 15.0, 40.0, 90.0))   # 0.05 mm: 0.5 mm-pitch pins enterable with normal margins
    if "finish" in sys.argv:
        # (5 Dec: the frame is hand-routed in frame_switch_layout; the old frozen router output is no longer imported)
        # GND stitching vias tie the bottom GND pour's pieces to the In1 plane (kept out of the power areas)
        off = [f.GetReference() for f in board.GetFootprints() if f.GetReference() not in FRAME_VIA_OK]
        print(f"  GND stitching vias: {stitch_vias(board, spacing=4.0, avoid=[pts for _n, pts in zones], off_parts=off)}")
        frame_zones(board, zones)


def frame_zones(board, zones):
    """Planes and pours (5 Dec): GND pours on F.Cu and B.Cu, GND plane on In1, BAT plane on In2; local solid B.Cu areas
    (priority 2) for BAT at the charger, boost input and motor switches, and the other power-stage nets."""
    full = [to_kicad(x, y) for x, y in frame_outline_pts()]
    # U1 GND pins 6 / 9 / 17 / 18 are tied into the exposed pad by their stubs: no thermal spokes from the pour too
    for p in board.FindFootprintByReference("U1").Pads():
        if p.GetNumber() in ("6", "9", "17", "18"):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    for p in board.FindFootprintByReference("J10").Pads():
        if p.GetNumber() == "SH":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    def zone(net, layer, pts, prio=0, solid=False, clr=0.25):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(board.FindNet(net))
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(mm(clr))
        z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(V(x, y))
        board.Add(z)
    zone("GND", pcbnew.F_Cu, full, 0)
    zone("GND", pcbnew.In1_Cu, full, 0, clr=0.3)
    zone("BAT", pcbnew.In2_Cu, full, 0, clr=0.3)
    zone("GND", pcbnew.B_Cu, full, 0)
    for net, pts in zones:
        zone(net, pcbnew.B_Cu, pts, 2, solid=True)


FRAME_SIZES = {"value": 0.7, "pin": 0.7, "ic": 1.0, "connector": 1.0}   # PLACEMENT_GUIDELINES rule 31 (never shrunk)
FRAME_BLOCKS = {"CHARGER": "U1 L1 C1 C2 C3 C4 C5 C6 C7 C23 R3 R4 R5 R6 R7 D1",
                "PICO SWITCH": "U2 D2 C8 C9 R8 R9 R10",
                "BOOST 5V1": "U7 L2 C18 C19 C20 C21 C22 C24 R19 R20"}


def block_spots(board, refs, size=1.2, title=""):
    """Rule 29: a block title follows its parts - candidate spots (scad mm) from the union of the block's courtyards:
    centred above the block first, then below, then beside it."""
    bx = []
    for r in refs.split():
        fp = board.FindFootprintByReference(r)
        c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
        bx.append((pcbnew.ToMM(c.GetX()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(c.GetBottom()),
                   pcbnew.ToMM(c.GetRight()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(c.GetY())))
    x0, y0 = min(b[0] for b in bx), min(b[1] for b in bx)
    x1, y1 = max(b[2] for b in bx), max(b[3] for b in bx)
    cx, cy, g = (x0 + x1) / 2, (y0 + y1) / 2, 0.3 + size / 2
    spots = [(cx, y1 + g), (cx, y0 - g), (x0 + (x1 - x0) * 0.25, y1 + g), (x0 + (x1 - x0) * 0.75, y1 + g),
             (x0 + (x1 - x0) * 0.25, y0 - g), (x0 + (x1 - x0) * 0.75, y0 - g)]
    hw = 0.45 * size * len(title) + 0.3                  # ~half the title's width: beside the block when it is boxed in
    spots += [(x1 + hw, cy), (x0 - hw, cy), (x1 + hw, cy + 4), (x1 + hw, cy - 4), (x0 - hw, cy + 4), (x0 - hw, cy - 4)]
    return [q[0] for q in spots], [q[1] for q in spots]


def motor_spin_marks(board, d=20.0, r=3.5, w=0.4, gap=60.0, size=1.5):
    """Prop spin direction on the frame TOP silk (seen from above), Crazyflie style but larger: a circular arrow on each
    arm, `d` mm inboard of the motor centre - between the ESC header's two pin rows, over the ESC (bottom side) - with
    CW / CCW inside (1.5 mm bold: larger than the rule-31 note size on purpose, user 5 Dec: "larger, more visible"). Drawn before the label pass, so labels keep clear of it."""
    for (mx, my), spin in zip(MOTORS, MOTOR_SPIN):
        n = math.hypot(mx, my)
        cx, cy = mx - d * mx / n, my - d * my / n                     # scad mm (x forward, y left; top view)
        a_out = math.atan2(my, mx)                                    # the gap faces the motor
        sgn = -1 if spin == "CW" else 1                               # CW = decreasing angle in the top view
        a0 = a_out - sgn * math.radians(gap / 2)                      # arc start (tail) ... end (head), 360 - gap long
        steps = 40
        pts = [(cx + r * math.cos(a0 + sgn * math.radians((360 - gap) * k / steps)),
                cy + r * math.sin(a0 + sgn * math.radians((360 - gap) * k / steps))) for k in range(steps + 1)]
        for p0, p1 in zip(pts, pts[1:]):
            seg(board, VS(*p0), VS(*p1), pcbnew.F_SilkS, w)
        ex, ey = pts[-1]                                              # arrow head along the arc tangent at the end
        ae = a0 + sgn * math.radians(360 - gap)
        tx, ty = -math.sin(ae) * sgn, math.cos(ae) * sgn
        for side in (1, -1):
            hx = ex - 1.3 * tx + side * 0.9 * math.cos(ae)
            hy = ey - 1.3 * ty + side * 0.9 * math.sin(ae)
            seg(board, VS(ex, ey), VS(hx, hy), pcbnew.F_SilkS, w)
        text(board, spin, VS(cx, cy), pcbnew.F_SilkS, size, 0.25, bold=True)


def frame_silk(board):
    """Hand-assembly silkscreen of the frame (AGENTS.md 5a, PLACEMENT_GUIDELINES section 5; reworked 5 Dec). Parts are on
    the bottom except BT1, TH1, J7, J8. Silk boxes round every passive and IC (rule 27), values 0.7 mm on the part's top
    side, DNP parts print DNP (rule 30), IC / connector names 1.0 mm horizontal, block titles 1.2 mm bold following
    their blocks, board title 3.0 mm bold (rule 31)."""
    import frame_design as fd
    motor_spin_marks(board)
    motors = [u for u, *_ in FRAME_MOTOR_BLOCKS.values()]
    anchor, prefer = silk_boxes(board, ("U1", "U2", "U7", *motors), FRAME_SIZES["value"])
    labels = {"BT1": "", "J10": "", "SW1": "", "D1": "CHG",                        # rule 34: the LED named by its meaning
              "U1": "U1 BQ25606", "U2": "U2 TPS22810", "U7": "U7 TPS61235P",
              "J5": "J5 FC", "J6": "J6 FC", "J7": "Pi UART", "J8": "Pi 5V1", "TH1": "NTC",
              **{f"J{k}": "" for k in range(1, 5)}, **{u: "" for u in motors}}
    pin = FRAME_SIZES["pin"]
    esc = {n: fd.ESC_PAD_ROLE[n].split()[0] for n in range(1, 5)}   # XSD7A pad at J1-J4 pads 1-4: "+", "S", "-", "-"
    pad_labels = [(f"J{k}", n, txt, s, pin) for k in range(1, 5) for n, txt in esc.items() for s in ("F", "B")]
    # agreed exception: the cell-tab polarity stays 2.5 mm - read at a glance when the cell goes in (user, 29 Nov)
    pad_labels += [("BT1", 1, "+", "F", 2.5), ("BT1", 2, "-", "F", 2.5),          # cell tabs: pad 1 front = +
                   ("SW1", 1, "ON", "B", pin), ("SW1", 3, "OFF", "B", pin)]       # actuator toward pin 1 (SYS) = ON (Nidec CUS)
    # FC sockets: power pins marked (header remap 4 Dec, as the FC's J1 / J2): GND 1 / 2 on both, VSYS 5-6 on J6
    pad_labels += [("J5", 1, "GND", "B", pin), ("J6", 1, "GND", "B", pin),
                   ("J6", 2, "GND", "B", pin), ("J6", 5, "VSYS", "B", pin)]
    # connector names that are not a footprint label: USB-C on the top of the rear tab (the bottom over J10 is full),
    # the power switch
    fixed = [("USB-C", "F", -46.0, -4.9, FRAME_SIZES["connector"], False, 0),
             ("PWR", "B", -46.5, 9.2, FRAME_SIZES["connector"], False, 0)]
    late = []
    for u in motors:                                    # TPS22998 blocks at the arm roots: name toward the board centre
        p = board.FindFootprintByReference(u).GetPosition()
        ux, uy = pcbnew.ToMM(p.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(p.y)
        r = math.hypot(ux, uy)
        ex, ey, vx, vy = ux / r, uy / r, -uy / r, ux / r      # along / across the arm
        spots = [(ux - 4.2 * ex, uy - 4.2 * ey), (ux + 5.5 * vx, uy + 5.5 * vy), (ux - 5.5 * vx, uy - 5.5 * vy),
                 (ux - 5.2 * ex, uy - 5.2 * ey)]
        late.append(((f"{u} TPS22998", u), "B", [q[0] for q in spots], [q[1] for q in spots], FRAME_SIZES["ic"], False, 0))
    for title, refs in FRAME_BLOCKS.items():            # block titles follow their blocks (rule 29)
        xs, ys = block_spots(board, refs, title=title)
        late.append((title, "B", xs, ys, 1.2, True, 0))
    rev = REVISION.replace(".", "")
    late += [(("FRAME V%s BOTTOM" % rev, "BOTTOM"), "B", [22.0, 22.0, 22.0, -36.0, -30.0], [-11.0, 11.0, 0.0, 11.0, -12.0],
              1.2, True, 0),
             ("< FRONT", "B", [-5.0, 22.0, 22.0, -30.0], [-9.0, -6.0, 6.0, 12.0], 1.2, True, 0),
             # top (cell side): board title clear of the cell (|y| < 9) and the J7 / J8 pinouts
             (("1S PICO2W FRAME V%s" % rev, "FRAME V%s" % rev), "F", [0.0, -3.0, 3.0], [-12.5, -12.5, -12.5], 3.0, True, 0),
             ("FRONT >", "F", [30.0, 30.0, 26.0], [-12.0, 12.0, -12.5], 1.2, True, 0)]
    record = {}
    failed = silk_pass(board, frame_outline_pts(), labels=labels, dnp=fd.DNP, fixed=fixed, pad_labels=pad_labels,
                     no_pin1={"BT1", "J10", "SW1", *[f"J{k}" for k in range(1, 5)]},
                     body_keepouts=[("B", f"J{k}") for k in range(1, 5)], late=late, record=record,
                     fixed_sizes=FRAME_SIZES, ink_box=True, anchor=anchor,
                     force={"C21"},     # user 5 Dec: C21's 22u on its rule spot (above), checked visually
                     horizontal={"U1", "U2", "U7", "J5", "J6", "J7", "J8", "TH1"},
                     prefer={**prefer, "D1": ("left", 0, FRAME_SIZES["value"])},
                     pin_rows=[("J8", {1: "5V1", 2: "GND"}, "F"),                       # frame_design: J8 = 5V1, GND
                               ("J7", {1: "GND", 2: "RX", 3: "TX", 4: "INT"}, "F")])    # J7 = GND, UART0_RX, UART0_TX, PI_INT (Pico side names)
    silk_designators(board, record)
    return failed


def silk_designators(board, record, machine=os.environ.get("FRAME_ASSEMBLY", "hand") == "machine"):
    """Rule 32 (as the test board's designators()): each part's reference designator at the spot of its value / name
    label, same size and angle, on the other layer - hand assembly: values on the silkscreen, designators on Fab;
    machine assembly (FRAME_ASSEMBLY=machine): swapped. So both assembly PDFs come from one set of positions."""
    for ref, t in record.items():
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            continue
        silk, fab = (pcbnew.B_SilkS, pcbnew.B_Fab) if fp.IsFlipped() else (pcbnew.F_SilkS, pcbnew.F_Fab)
        f = fp.Reference()
        f.SetVisible(True)
        f.SetTextSize(t.GetTextSize())
        f.SetTextThickness(t.GetTextThickness())
        f.SetTextAngleDegrees(t.GetTextAngleDegrees())
        f.SetMirrored(t.IsMirrored())
        f.SetPosition(t.GetPosition())
        f.SetLayer(silk if machine else fab)
        t.SetLayer(fab if machine else silk)
    for fp in board.GetFootprints():                   # one designator per part: drop the in-body "${REFERENCE}" copy
        for it in [it for it in fp.GraphicalItems() if it.GetClass() == "PCB_TEXT" and
                   it.GetText() in ("${REFERENCE}", "%R") and it.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab)]:
            fp.Remove(it)
    print(f"  designators: {len(record)} at their value / name spots ({'machine' if machine else 'hand'} assembly)")


# ---------------------------------------------------------------------------
# FC module
# ---------------------------------------------------------------------------
FC_MODELS = {"U1": "RPi_Pico_2_W", "U2": "BMI088_LGA-16", "U3": "BMP581_LGA-10"}
FRAME_MODELS = {**{u: "TI_RYZ0010A_WQFN-HR-10" for u in ("U3", "U4", "U5", "U6")}, "U7": "TI_RWL0009A_VQFN-HR-9",
                "J5": "Sullins_NPPN101BFLD_1x10", "J6": "Sullins_NPPN101BFLD_1x10"}   # render models (gen_3d.py), 5 Dec


def add_models(board, table):
    """Attach the KD render models (Libraries/tools/gen_3d.py) to the parts without a stock KiCad model."""
    for fp in board.GetFootprints():
        if fp.GetReference() in table:
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = "${KIPRJMOD}/../../Libraries/3dmodels/KD_3D.3dshapes/" + table[fp.GetReference()] + ".wrl"
            fp.Models().clear()
            fp.Models().push_back(m)


def build_fc():
    d = os.path.join(ROOT, "FC")
    os.makedirs(d, exist_ok=True)
    name = FC["project"]
    pcb = os.path.join(d, f"{name}.kicad_pcb")
    write_project(os.path.join(d, f"{name}.kicad_pro"), ("VSYS", "VBAT*", "3V3"))
    board = new_board(pcb, FC["title"], FC["thickness"],
                      "Pico 2 W + BMI088 + BMP581 + Flow deck v2 adapter; 30.5 mm M2.5 mount",
                      layers=4)   # user 4 Dec: In1 solid GND, In2 power + signals with GND pour, F / B signals + GND pour
    pts = fc_outline_pts()
    poly(board, [VS(x, y) for x, y in pts], pcbnew.Edge_Cuts, 0.1)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    print(f"  FC outline {len(pts)} points, bbox x {min(xs):.2f}..{max(xs):.2f}  y {min(ys):.2f}..{max(ys):.2f}")

    # the four shared M2 holes (cover / frame / landing gear / standoff / FC)
    for n, (hx, hy) in enumerate(FC["holes"], 1):
        fp = load_fp("MountingHole", "MountingHole_2.2mm_M2")
        fp.SetReference(f"H{n}")
        fp.SetValue("M2x20 bolt + 7 mm spacer to frame")
        fp.SetPosition(VS(hx, hy))
        fp.Reference().SetLayer(pcbnew.F_Fab)
        board.Add(fp)

    top, bot = pcbnew.Dwgs_User, pcbnew.Cmts_User
    pcx, pcy = FC["pico_c"]

    # --- U1 Pico 2 W on TOP, micro-USB to the rear (-x), antenna over the notch ---
    u1 = load_fp("KD_Modules", "RPi_Pico_2_W_SMD_Castellated_EdgeOnly")   # hand-soldered: edge pads only (4 Dec)
    u1.SetReference("U1")
    u1.SetValue("RPi_Pico_2_W")
    u1.SetPosition(VS(pcx, pcy))
    u1.SetOrientationDegrees(90)      # footprint USB (-Y) -> board -X (rear)
    board.Add(u1)
    usb = [p for p in u1.Pads() if p.GetNumber() in ("1", "40")]      # pins 1 / 40 sit at the USB end
    assert all(p.GetPosition().x < VS(pcx - 20, 0).x for p in usb), "USB must face the rear edge"
    pad = {p.GetNumber(): p for p in u1.Pads()}
    # pin 1 at the USB end; with USB to the rear the pin 1..20 row is on the right (-y)
    assert pad["1"].GetPosition().x < VS(pcx - 20, 0).x and pad["1"].GetPosition().y > VS(0, 0).y
    # Hand-soldered by the castellated edge only (4 Dec): no copper under the module (TP / SWD / USB-shell pads dropped).

    # --- P1 / P2 Crazyflie deck rows on the BOTTOM, pin 1 at the front (+x) ---
    # The Flow deck v2 carries the Bitcraze female deck connectors (SMD, 2.1 mm high) on its
    # top, so the FC gets MALE 1x10 2.00 mm SMD headers pointing down (SMD: no tails up into
    # the Pico's lands on the top side).
    dcx, dcy = FC["deck_c"]
    for ref, sy, names in (("P1", 1, DECK_LEFT), ("P2", -1, DECK_RIGHT)):
        fp = place_b2b(board, "Connector_PinHeader_2.00mm", "PinHeader_1x10_P2.00mm_Vertical_SMD_Pin1Left", ref,
                       "Flow deck " + ("left (P1)" if sy > 0 else "right (P2)") + ", male 1x10 2.00mm SMD", sy,
                       bottom=True, row_y=FC["deck_rows"] / 2)
        fp.Value().SetVisible(False)
        fp.Reference().SetLayer(pcbnew.B_Fab)

    # --- sensors on the BOTTOM, in the cavity between the deck rows under the Flow deck ---
    # BMI088 at the centre (CG, Flow deck axis), its long side along x so the package axes line
    # up with the drone's; BMP388 behind it, sheltered from prop wash and light by the deck
    # above (design doc: shield the baro from airflow and light). Decoupling as Bolt 1.1.
    for ref, lib, fpn, val, (x, y), rot in FC["sensors"]:
        fp = load_fp(lib, fpn)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        fp.Flip(fp.GetPosition(), True)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(x, y))
        fp.Reference().SetLayer(pcbnew.B_Fab)
        assert all(p.IsOnLayer(pcbnew.B_Cu) for p in fp.Pads())

    # --- support passives (stage 2/3): sensor supply filter, pull-ups, DShot series resistors ---
    for ref, lib, fpn, val, (x, y), rot, side in FC["passives"]:
        fp = load_fp(lib, fpn)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        if side == "B":
            fp.Flip(fp.GetPosition(), True)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(x, y))
        fp.Reference().SetLayer(pcbnew.B_Fab if side == "B" else pcbnew.F_Fab)
        fp.Value().SetVisible(False)
        assert all(p.IsOnLayer(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu) for p in fp.Pads())

    # --- J1 / J2 male headers on TOP: plug up into the frame's J5 / J6 ---
    # Wurth 62001011121: its datasheet asks for 0.90 mm holes (the stock footprint has 0.8 mm).
    for ref, sy in (("J1", 1), ("J2", -1)):
        fp = place_b2b(board, "Connector_PinHeader_2.00mm", "PinHeader_1x10_P2.00mm_Vertical", ref,
                       "Wurth 62001011121 header 1x10 2.00mm male (to frame " + ("J5" if sy > 0 else "J6") + ")", sy, bottom=False)
        for p in fp.Pads():
            p.SetDrillSize(pcbnew.VECTOR2I(mm(B2B["male_hole"]), mm(B2B["male_hole"])))
        fp.Value().SetVisible(False)
        fp.Reference().SetLayer(pcbnew.F_Fab)      # no room for it on the trimmed outline
    text(board, f"FC hangs on 4 M2x20 bolts through {B2B['standoff']:g} mm printed spacers; J1/J2 plug into the frame", VS(0, -19.5), top, 0.6)

    # J9 SWD and SW1 BOOTSEL removed (user 4 Dec: castellated-only hand assembly; the Pico's own button and pads)

    # --- guides ---
    poly(board, rect_s(dcx, dcy, *FC["deck_board"]), bot, 0.15)
    text(board, "Flow deck v2 (below, on P1/P2)", VS(dcx, dcy + 5), bot, 0.8)
    text(board, "BMI088 + BMP388 under the Flow deck", VS(dcx, dcy - 4), bot, 0.7)
    text(board, "bottom: support ICs (LDO, filters)", VS(-19.5, 0), bot, 0.8, rot=90)
    poly(board, rect_s(-19.5, 0, 15, 22), bot, 0.1)
    seg(board, VS(-6, -13), VS(6, -13), top, 0.3)
    seg(board, VS(6, -13), VS(4, -11.5), top, 0.3)
    seg(board, VS(6, -13), VS(4, -14.5), top, 0.3)
    # top board name: placed by silk_pass after the pin names (FC_SILK late), 4 Dec
    # bottom board title and "< FRONT": placed by silk_pass (FC_SILK late) at the rule-31 sizes (4 Dec)
    fc_electrical(board)
    # render models for the parts without a stock KiCad model (Libraries/tools/gen_3d.py; as FC v02's add_models)
    for fp in board.GetFootprints():
        if fp.GetReference() in FC_MODELS:
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = "${KIPRJMOD}/../../Libraries/3dmodels/KD_3D.3dshapes/" + FC_MODELS[fp.GetReference()] + ".wrl"
            fp.Models().clear()
            fp.Models().push_back(m)
    anchor, prefer = fc_silk_boxes(board)
    kw = dict(FC_SILK)
    kw["prefer"] = {**prefer, **FC_SILK.get("prefer", {})}
    silk_pass(board, fc_outline_pts(), anchor=anchor, **{k: v for k, v in kw.items() if k != "anchor"})
    fc_title_strokes(board)
    return finish(board, pcb, name)


# ---------------------------------------------------------------------------
# Qwiic deck (deck_design.py): Flow-deck-format adapter, Sullins sockets onto the FC P1/P2, Qwiic J3
# ---------------------------------------------------------------------------
def deck_outline_pts():
    import deck_design as dd
    w, h = dd.OUTLINE
    s = poly_set([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)])
    s = s.Fillet(mm(dd.FILLET), mm(0.01))
    o = s.Outline(0)
    return [(pcbnew.ToMM(o.CPoint(i).x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]


def build_deck():
    global OUTLINE
    import deck_design as dd
    OUTLINE = deck_outline_pts
    d = os.path.join(ROOT, "QwiicDeck")
    os.makedirs(d, exist_ok=True)
    name = dd.PROJECT
    pcb = os.path.join(d, f"{name}.kicad_pcb")
    write_project(os.path.join(d, f"{name}.kicad_pro"), ("3V3",))
    board = new_board(pcb, dd.TITLE, dd.THICKNESS, "Crazyflie-deck adapter: FC deck I2C -> SparkFun Qwiic")
    poly(board, [VS(x, y) for x, y in deck_outline_pts()], pcbnew.Edge_Cuts, 0.1)
    # sockets on TOP, pin k at x = 9 - 2(k-1), rows y = +-11 (the FC's P1 / P2 pins sit right above)
    for ref, sy in (("J1", 1), ("J2", -1)):
        fp = place_b2b(board, *B2B["socket_fp"], ref, "Sullins NPPN101BFLD-RC (FC " + ("P1" if sy > 0 else "P2") + ")",
                       sy, bottom=False, row_y=dd.ROW_Y)
        fp.Value().SetVisible(False)
        fp.Reference().SetLayer(pcbnew.F_Fab)
    # Qwiic J3 on the BOTTOM at the rear edge, opening (mounting pads) toward the rear (-x)
    fp = load_fp("Connector_JST", "JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal")
    fp.SetReference("J3")
    fp.SetValue("Qwiic")
    board.Add(fp)
    fp.Flip(fp.GetPosition(), True)
    x, y = dd.QWIIC_POS
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(x, y))
        sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber() != "MP"]
        mp = [p.GetPosition() for p in fp.Pads() if p.GetNumber() == "MP"]
        if sum(v.x for v in mp) / len(mp) < sum(v.x for v in sig) / len(sig) and abs(mp[0].x - mp[1].x) < mm(0.01):
            break
    else:
        raise AssertionError("J3: no orientation puts its opening at the rear edge")
    fp.Value().SetVisible(False)
    fp.Reference().SetLayer(pcbnew.B_Fab)
    assert all(p.IsOnLayer(pcbnew.B_Cu) for p in fp.Pads())
    # C1 next to the Qwiic 3V3 pin (bottom)
    for ref, lib, fpn, val, (cx, cy), rot in (("C1", "Capacitor_SMD", "C_0603_1608Metric", "1u", dd.C1_POS, 0),):
        c = load_fp(lib, fpn)
        c.SetReference(ref)
        c.SetValue(val)
        board.Add(c)
        c.Flip(c.GetPosition(), True)
        c.SetOrientationDegrees(rot)
        c.SetPosition(VS(cx, cy))
        c.Reference().SetLayer(pcbnew.B_Fab)
        c.Value().SetVisible(False)
    # silkscreen
    text(board, "QWIIC DECK V01", VS(2.0, 1.2), pcbnew.F_SilkS, 1.0, 0.15)
    text(board, "FRONT >", VS(2.0, -1.2), pcbnew.F_SilkS, 0.8, 0.15)
    text(board, "QWIIC", VS(2.5, -4.5), pcbnew.B_SilkS, 1.0, 0.15)
    text(board, "< FRONT", VS(2.5, 4.5), pcbnew.B_SilkS, 0.8, 0.15)
    if {"geom", "finish", "nets"} & set(sys.argv):
        nets = dd.build_nets()
        assign_nets(board, nets)
        import importlib
        import routes_deck
        importlib.reload(routes_deck)
        lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
        for net, layer, w, pts in routes_deck.TRACKS:
            for a_, b_ in zip(pts, pts[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(VS(*a_)); t.SetEnd(VS(*b_)); t.SetWidth(mm(w)); t.SetLayer(lay[layer])
                t.SetNet(board.FindNet(net))
                board.Add(t)
        for net, vx, vy, dv, dr in routes_deck.VIAS:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(VS(vx, vy)); v.SetWidth(mm(dv)); v.SetDrill(mm(dr))
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(board.FindNet(net))
            board.Add(v)
        if "finish" in sys.argv:
            print(f"  GND stitching vias: {stitch_vias(board, spacing=3.5, off_parts=('J1', 'J2', 'J3', 'C1'))}")   # none under parts (review 29)
            gnd_pours(board)
    silk_pass(board, deck_outline_pts(), **DECK_SILK)
    return finish(board, pcb, name)


# ---------------------------------------------------------------------------
# FC electrical: nets (fc_design.py), hand routes (routes_fc.py), router I/O, GND pours
# ---------------------------------------------------------------------------
def assign_nets(board, nets):
    names = {}
    for net in nets:
        ni = pcbnew.NETINFO_ITEM(board, net)
        board.Add(ni)
        names[net] = ni
    missing = []
    for net, conns in nets.items():
        for ref, pin in conns:
            fp = board.FindFootprintByReference(ref)
            pads = [p for p in fp.Pads() if p.GetNumber() == pin] if fp else []
            if not pads:
                missing.append(f"{ref}.{pin}")
            for p in pads:
                p.SetNet(names[net])
    if missing:
        raise SystemExit(f"pads not found for nets: {missing}")
    return names


def add_hand_routes(board):
    import importlib
    import routes_fc
    importlib.reload(routes_fc)
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I1": pcbnew.In1_Cu, "I2": pcbnew.In2_Cu}
    for net, layer, w, pts in routes_fc.TRACKS:
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VS(*a))
            t.SetEnd(VS(*b))
            t.SetWidth(mm(w))
            t.SetLayer(lay[layer])
            t.SetNet(board.FindNet(net))
            board.Add(t)
    for net, x, y, d, drill in routes_fc.VIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(VS(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(board.FindNet(net))
        board.Add(v)
    return len(routes_fc.TRACKS), len(routes_fc.VIAS)


def _bbox(item):
    b = item.GetBoundingBox()
    return [pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()), pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom())]


GEOM_IN2 = False      # export / route In2 as a third signal layer ("I"); set by boards whose router uses it


def export_geom(board, nets, path, power=None, keepouts=(), extra=None, planes=(), areas=(), grid=None, widths=None,
                diag=None, pad_margin=None, margins=None):
    """Router input (router.py): outline, pads, keep-outs, hand-routed tracks / vias, nets (KiCad mm).
    power: power nets (default fc_design.POWER_NETS); extra: net -> {"width", "via_cost"}; planes: nets the router
    leaves to the planes."""
    cu = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", **({pcbnew.In2_Cu: "I"} if GEOM_IN2 else {})}   # "I": In2 routed (opt-in)
    pads = [{"ref": fp.GetReference(), "pin": pd.GetNumber(), "net": pd.GetNetname(),
             "layers": [n for l, n in cu.items() if pd.IsOnLayer(l)], "bbox": _bbox(pd)}
            for fp in board.GetFootprints() for pd in fp.Pads()]
    tracks, vias = [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            vias.append({"net": t.GetNetname(), "x": pcbnew.ToMM(p.x), "y": pcbnew.ToMM(p.y),
                         "d": pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))})
        else:
            a, b = t.GetStart(), t.GetEnd()
            if t.GetLayer() not in cu:
                continue
            tracks.append({"net": t.GetNetname(), "layer": cu[t.GetLayer()], "x1": pcbnew.ToMM(a.x), "y1": pcbnew.ToMM(a.y),
                           "x2": pcbnew.ToMM(b.x), "y2": pcbnew.ToMM(b.y), "w": pcbnew.ToMM(t.GetWidth())})
    outline = [to_kicad(x, y) for x, y in board_outline_pts()]
    power = fc_design.POWER_NETS if power is None else power
    js = {"outline": outline, "pads": pads, "shapes": [], "keepouts": list(keepouts), "tracks": tracks, "vias": vias,
          "areas": list(areas), **({"grid": grid} if grid else {}), **({"widths": widths} if widths else {}),
          **({"diag": diag} if diag is not None else {}),
          **({"pad_margin": pad_margin} if pad_margin is not None else {}), **({"margins": margins} if margins else {}),
          "nets": {n: {"pins": c, "power": n in power, "plane": n in planes, **(extra or {}).get(n, {})}
                   for n, c in nets.items()}}
    os.makedirs(BUILD, exist_ok=True)
    json.dump(js, open(path, "w"))
    print(f"  geometry: {len(pads)} pads, {len(tracks)} tracks, {len(vias)} vias -> {os.path.relpath(path, ROOT)}")


def import_routes(board, path, drop=()):
    data = json.load(open(path))
    data["tracks"] = [t for t in data["tracks"] if t["net"] not in drop]       # incremental runs: re-route these nets
    data["vias"] = [v for v in data["vias"] if v["net"] not in drop]
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}
    for t in data["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(V(t["x1"], t["y1"]))
        tr.SetEnd(V(t["x2"], t["y2"]))
        tr.SetWidth(mm(t["w"]))
        tr.SetLayer(lay[t["layer"]])
        tr.SetNet(board.FindNet(t["net"]))
        board.Add(tr)
    for v in data["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(V(v["x"], v["y"]))
        via.SetWidth(mm(v["d"]))
        via.SetDrill(mm(v["drill"]))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetNet(board.FindNet(v["net"]))
        board.Add(via)
    # track ends inside a pad's box but off its copper (round pads): extend to the pad centre
    pads = [(pd, _bbox(pd)) for fp in board.GetFootprints() for pd in fp.Pads() if pd.GetNetname()]
    fixed = 0
    for t in data["tracks"]:
        for x, y in ((t["x1"], t["y1"]), (t["x2"], t["y2"])):
            for pd, (x0, y0, x1, y1) in pads:
                if pd.GetNetname() != t["net"] or not (x0 <= x <= x1 and y0 <= y <= y1) or not pd.IsOnLayer(lay[t["layer"]]):
                    continue
                if pd.HitTest(V(x, y)):
                    break
                tr = pcbnew.PCB_TRACK(board)
                tr.SetStart(V(x, y))
                tr.SetEnd(pd.GetPosition())
                tr.SetWidth(mm(min(t["w"], 0.25)))
                tr.SetLayer(lay[t["layer"]])
                tr.SetNet(board.FindNet(t["net"]))
                board.Add(tr)
                fixed += 1
                break
    print(f"  router: {len(data['tracks'])} segments, {len(data['vias'])} vias; failed {data['failed']}; "
          f"{fixed} ends extended to pad centres")


def gnd_pours(board):
    """GND pour on the copper layers over the FC outline (0.25 mm clearance, thermal reliefs); on a 4-layer board also
    In1 (the solid GND plane) and In2 (GND pour round the power / signal tracks there)."""
    gnd = board.FindNet("GND")
    four = board.GetCopperLayerCount() >= 4
    for layer in ((pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu) if four else (pcbnew.F_Cu, pcbnew.B_Cu)):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if layer == pcbnew.In1_Cu else pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in board_outline_pts():
            ol.Append(VS(x, y))
        board.Add(z)
    try:                                  # KiCad 7; KiCad 8+ refill through kicad-cli in finish()
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    except Exception as e:                # noqa: BLE001
        print(f"  zone fill deferred to kicad-cli ({e})")


def stitch_vias(board, pitch=1.2, d=0.6, drill=0.3, spacing=2.4, avoid=(), off_parts=()):
    """GND stitching vias on a grid wherever no foreign copper, hole or edge is near: they tie the two GND pours
    together and reach pour islands that tracks have cut off. Returns the number placed."""
    import numpy as np
    def segd(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
        return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
    obst = []                                    # (kind, data, clearance radius beyond the via edge)
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            bb = _bbox(pd)
            same = pd.GetNetname() == "GND"
            hole = pd.GetDrillSize().x > 0
            if same and not hole:
                continue
            obst.append(("box", bb, 0.25 if not same else 0.3))
    for t in board.GetTracks():
        if t.GetNetname() == "GND" and t.GetClass() != "PCB_VIA":
            continue
        if t.GetClass() == "PCB_VIA":
            p_ = t.GetPosition()
            obst.append(("pt", (pcbnew.ToMM(p_.x), pcbnew.ToMM(p_.y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2), 0.3))
        else:
            a_, b_ = t.GetStart(), t.GetEnd()
            obst.append(("seg", (pcbnew.ToMM(a_.x), pcbnew.ToMM(a_.y), pcbnew.ToMM(b_.x), pcbnew.ToMM(b_.y),
                                 pcbnew.ToMM(t.GetWidth()) / 2), 0.25))
    for fp in board.GetFootprints():             # no vias under these parts (placement rule; layout_check_fc.py)
        if fp.GetReference() in off_parts:
            c_ = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd)
            if c_.OutlineCount():
                bb_ = c_.BBox()
                obst.append(("core", (pcbnew.ToMM(bb_.GetLeft()) - 0.05, pcbnew.ToMM(bb_.GetTop()) - 0.05,
                                      pcbnew.ToMM(bb_.GetRight()) + 0.05, pcbnew.ToMM(bb_.GetBottom()) + 0.05), 0))
    outline = [to_kicad(x, y) for x, y in board_outline_pts()]
    def inside(x, y):
        c = False
        for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c
    def edge_d(x, y):
        return min(segd(x, y, x1, y1, x2, y2) for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1]))
    xs = [p[0] for p in outline]; ys = [p[1] for p in outline]
    gnd = board.FindNet("GND")
    placed = []
    r = d / 2
    for x in np.arange(min(xs) + 1, max(xs) - 1, pitch):
        for y in np.arange(min(ys) + 1, max(ys) - 1, pitch):
            if not inside(x, y) or edge_d(x, y) < r + 0.5 or any(_in_poly(a, x, y) for a in avoid):
                continue
            ok = True
            for kind, o, c in obst:
                if kind == "core":
                    ok = not (o[0] < x < o[2] and o[1] < y < o[3])
                elif kind == "box":
                    x0, y0, x1, y1 = o
                    dd = math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
                    ok = dd >= r + c
                elif kind == "pt":
                    ok = math.hypot(x - o[0], y - o[1]) >= r + o[2] + c
                else:
                    ok = segd(x, y, *o[:4]) >= r + o[4] + c
                if not ok:
                    break
            if ok and all(math.hypot(x - a_, y - b_) >= spacing for a_, b_ in placed):
                placed.append((x, y))
                v = pcbnew.PCB_VIA(board)
                v.SetPosition(V(float(x), float(y)))
                v.SetWidth(mm(d))
                v.SetDrill(mm(drill))
                v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetNet(gnd)
                board.Add(v)
    return len(placed)


FC_GEOM = os.path.join(BUILD, "fc_geometry.json")
FC_ROUTES = os.path.join(BUILD, "fc_routes.json")


def fc_electrical(board):
    if not ({"geom", "finish", "nets"} & set(sys.argv)):
        return                                   # bare board (stage 1 behaviour)
    nets = fc_design.build_nets()
    assign_nets(board, nets)
    n_t, n_v = add_hand_routes(board)
    print(f"  nets: {len(nets)}; hand routes: {n_t} tracks, {n_v} vias")
    if "geom" in sys.argv:
        export_geom(board, nets, FC_GEOM)
    if "finish" in sys.argv:
        if os.path.exists(FC_ROUTES):            # FC v01 is fully hand-routed (routes_fc.py, 4 Dec): no router pass
            import_routes(board, FC_ROUTES)
        off = [f.GetReference() for f in board.GetFootprints()
               if f.GetReference() not in ("U1", "J1", "J2") and not f.GetReference().startswith("H")]
        print(f"  GND stitching vias: {stitch_vias(board, off_parts=off)}")
        # J1.1 / J2.1 GND: the PI_INT / DSHOT2 bottom lanes pass right beside them, leaving one thermal spoke; connect
        # the header GND pins solid (as on In1)
        for f in board.GetFootprints():
            if f.GetReference() in ("J1", "J2"):
                for pd in f.Pads():
                    if pd.GetNetname() == "GND":
                        pd.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        gnd_pours(board)



# ---- FC silkscreen helpers (PLACEMENT_GUIDELINES rules 27 / 31; 4 Dec, as FC v02's gen_fc2.silk_boxes) ----------------
FC_TITLE_SIZES = {"block": (1.2, 0.2), "board": (3.0, 0.5)}


def silk_boxes(board, ics, value_size, off=0.05, w=0.1):
    """Rule 27: a silk box `off` outside the pads of every passive and of the given ICs, on the part's own side, along the
    part's own axes (45 deg parts too), replacing the stock body marks. Returns (anchor, prefer) for the 0 / 90 deg
    passives: value placed from the box, 0.1 mm out, along the part's long side - horizontal part -> above, vertical part
    -> on its left as read (bottom side, read from below: +x) - never off its ends. Parts at other angles get their
    value from the normal placer."""
    anchor, prefer = {}, {}
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        passive = re.match(r"[RCL]\d+$", ref) is not None
        if not (passive or ref in ics):
            continue
        lay = pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS
        cu = pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu
        for it in [it for it in fp.GraphicalItems() if it.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)
                   and it.GetClass() != "PCB_TEXT"]:
            fp.Remove(it)
        ang = fp.GetOrientationDegrees()
        if abs(ang / 90 - round(ang / 90)) < 1e-6:              # 0 / 90 deg: axis-aligned box (as before)
            bs = [p.GetBoundingBox() for p in fp.Pads()]
            x0 = pcbnew.ToMM(min(b.GetLeft() for b in bs)) - off - w / 2
            y0 = pcbnew.ToMM(min(b.GetTop() for b in bs)) - off - w / 2
            x1 = pcbnew.ToMM(max(b.GetRight() for b in bs)) + off + w / 2
            y1 = pcbnew.ToMM(max(b.GetBottom() for b in bs)) + off + w / 2
            sh = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_RECT)
            sh.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
            sh.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
            if passive:
                anchor[ref] = (x0 - w / 2, y0 - w / 2, x1 + w / 2, y1 + w / 2)
                vert = round(ang) % 180 == 90
                prefer[ref] = ((("right" if fp.IsFlipped() else "left"), 90, value_size) if vert
                               else ("up", 0, value_size))     # along the long side, never off the ends (5 Dec)
        else:                                                    # rotated part: box along its axes, from the pad outlines
            t = math.radians(ang)
            u, v = (math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t))
            pts = []
            for p in fp.Pads():
                o = p.GetEffectivePolygon(cu, pcbnew.ERROR_INSIDE).Outline(0)
                pts += [(pcbnew.ToMM(o.CPoint(k).x), pcbnew.ToMM(o.CPoint(k).y)) for k in range(o.PointCount())]
            a = [x * u[0] + y * u[1] for x, y in pts]
            b = [x * v[0] + y * v[1] for x, y in pts]
            e = off + w / 2
            a0, a1, b0, b1 = min(a) - e, max(a) + e, min(b) - e, max(b) + e
            sh = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_POLY)
            sh.SetPolyPoints([pcbnew.VECTOR2I(mm(aa * u[0] + bb * v[0]), mm(aa * u[1] + bb * v[1]))
                              for aa, bb in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))])
            sh.SetFilled(False)
        sh.SetLayer(lay)
        sh.SetWidth(mm(w))
        fp.Add(sh)
    return anchor, prefer


def fc_silk_boxes(board, off=0.05, w=0.1):
    """FC: silk boxes round the passives and the sensor ICs (U2, U3); see silk_boxes."""
    return silk_boxes(board, ("U2", "U3"), FC_SIZES["value"], off, w)


def fc_title_strokes(board):
    """Title / note strokes per rule 31 (silk_pass draws 0.15 x height)."""
    for t in board.Drawings():
        if t.GetClass() == "PCB_TEXT" and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            h = pcbnew.ToMM(t.GetTextSize().y)
            for k, (size, stroke) in FC_TITLE_SIZES.items():
                if abs(h - size) < 0.01 and t.IsBold():
                    t.SetTextThickness(mm(stroke))

FC_NAME_BOTTOM = (-17.4, 0.0)      # board name on the FC bottom (was -18.5: room for the J9 SWD pinout, 2026-11-29)
# FC silkscreen: the four DShot resistors (identical 100R, on the antenna-notch prongs) share one label
# 4 Dec (review decisions 18 / 19): power pins named at J1 / J2 (new header) and P1 / P2; FRONT arrow on the top too;
# TOP / BOTTOM side labels. fixed: (text, side, scad x, y, size, bold, angle), moved to the nearest free spot.
FC_SIZES = {"value": 0.7, "pin": 0.7, "ic": 1.0, "connector": 1.0}     # PLACEMENT_GUIDELINES rule 31 (never shrunk)
FC_SILK = dict(labels={"U1": "", "U2": "U2 BMI088", "U3": "U3 BMP581"}, dnp=fc_design.DNP,   # J9 / SW1 removed (4 Dec)
               fixed_sizes=FC_SIZES, ink_box=True, horizontal={"U2", "U3"},
               prefer={"U3": ("left", 0, FC_SIZES["ic"])},    # beside the BMP581 on its free (-x) side, not under U2
               pad_labels=[("J1", 1, "GND", "F", 0.7), ("J1", 2, "GND", "F", 0.7), ("J2", 1, "GND", "F", 0.7),
                           ("J2", 2, "GND", "F", 0.7), ("J2", 5, "VSYS", "F", 0.7),   # J2.5 + J2.6 = VSYS: one name
                           ("P1", 1, "3V3", "B", 0.7), ("P1", 10, "GND", "B", 0.7), ("P2", 9, "VSYS", "B", 0.7)],
               # board notes / titles: block-title size 1.2 bold, board title 3.0 bold (rule 31); placed after the labels
               late=[("FRONT >", "F", [18.5, 18.5, 22.0, 22.0], [-12.6, 12.6, -13.5, 13.5], 1.2, True, 0),
                     ("TOP", "F", [-15.0, 15.0, -15.0, 15.0, -12.0, 12.0, -21.0, 21.0, -24.0], [12.9, 12.9, -12.9, -12.9, 13.6, 13.6, 12.6, 12.6, 0.0], 1.2, True, 0),
                     ("< FRONT", "B", [17.5, 17.5, 16.0], [-10.0, 10.0, 0.0], 1.2, True, 0),
                     ("BOTTOM", "B", [17.5, 17.5, -17.0], [5.0, -5.0, 9.5], 1.2, True, 90),
                     (("PICO 2W FC V01", "FC V01"), "B", [-21.0, -20.0, -22.0], [0.0, 0.0, 0.0], 3.0, True, 90)])   # top board name dropped: no 1.2 mm spot beside the J1 / J2 names (rule 31: not shrunk); the bottom carries it

# Qwiic deck (review decisions 20 / 22, 6 Dec): J3 pins named (SparkFun Qwiic order 1 GND, 2 3V3, 3 SDA, 4 SCL) on the
# bottom beside the connector, TOP / BOTTOM side labels (block-title size 1.2 bold, rule 31).
DECK_SILK = dict(labels={"J3": ""}, fixed_sizes=FC_SIZES, ink_box=True,
                 pad_labels=[("J3", 1, "GND", "B", 0.7), ("J3", 2, "3V3", "B", 0.7), ("J3", 3, "SDA", "B", 0.7),
                             ("J3", 4, "SCL", "B", 0.7)],
                 late=[("TOP", "F", [-5.5, 6.5, -5.5, 6.5, 2.0], [0.0, 0.0, 4.0, 4.0, 4.0], 1.2, True, 0),
                       ("BOTTOM", "B", [7.0, 6.0, 2.5], [0.0, 0.0, 0.0], 1.2, True, 90)])


def silk_only(which):
    """Add the hand-assembly silkscreen to a ROUTED board without re-routing it (router.py is not reproducible run to
    run, so a re-route would change copper that was already checked): load the board as committed, drop any silk the
    pass made before, run silk_pass, refill + DRC. Copper, pads and zones are not touched."""
    global OUTLINE
    import deck_design as dd
    d, name, outline, kw = {"fc": ("FC", fc_design.PROJECT, fc_outline_pts,
                                   dict(FC_SILK)),
                            "deck": ("QwiicDeck", dd.PROJECT, deck_outline_pts, dict(DECK_SILK))}[which]
    path = os.path.join(ROOT, d, f"{name}.kicad_pcb")
    if "silkclear" not in sys.argv:                # clear in a child process: after Remove() this process's SWIG
        subprocess.run([sys.executable, __file__, which, "silk", "silkclear"], check=True)   # objects go untyped
        board = pcbnew.LoadBoard(path)
        n0 = len(list(board.Drawings()))
        silk_pass(board, outline(), **kw)
        print(f"  {which}: {len(list(board.Drawings())) - n0} silk items added")
        return finish(board, path, name, refill=False)   # keep the committed pour fills: copper stays byte-identical
    board = pcbnew.LoadBoard(path)
    keep = {FC["silk_name"], "< FRONT", "BOOT", "QWIIC DECK V01", "FRONT >", "QWIIC"}   # titles drawn by build_fc / build_deck
    for it in list(board.Drawings()):
        if it.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and not (it.GetClass() == "PCB_TEXT" and it.GetText() in keep):
            board.Remove(it)
        elif which == "fc" and it.GetLayer() == pcbnew.B_SilkS and it.GetText() == FC["silk_name"]:
            it.SetPosition(VS(*FC_NAME_BOTTOM))
    pcbnew.SaveBoard(path, board)
    sys.exit(0)


if __name__ == "__main__":
    if "silk" in sys.argv:                       # gen_pcb.py fc|deck silk  (one board per process: SWIG state, AGENTS.md 5)
        boards = [a for a in sys.argv[1:] if a in ("fc", "deck")]
        if len(boards) > 1:
            sys.exit(max(subprocess.run([sys.executable, __file__, w, "silk"]).returncode for w in boards))
        c = silk_only(boards[0])
        ok = all(v == 0 for v in c.values()) and len(c) == 3
        print("DRC OK" if ok else "DRC FAILED")
        sys.exit(0 if ok else 1)
    which = [a for a in sys.argv[1:] if a in ("frame", "fc", "deck")] or ["frame", "fc"]
    ok = True
    for w in which:
        c = {"frame": build_frame, "fc": build_fc, "deck": build_deck}[w]()
        ok &= all(v == 0 for v in c.values()) and len(c) == 3
    print("DRC OK" if ok else "DRC FAILED")
    sys.exit(0 if ok else 1)
