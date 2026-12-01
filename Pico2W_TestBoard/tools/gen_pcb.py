#!/usr/bin/python3
"""Pico 2 W test board PCB (KiCad 10 Python: `bash k10.sh python3 gen_pcb.py <stage>`).

    gen_pcb.py place     outline, holes, every footprint placed + nets, rule areas, DRC (placement check)
    gen_pcb.py geom      place + power copper (zones, hand stubs, plane vias) -> ../build/geometry.json for router.py
    gen_pcb.py finish    place + power copper + ../tools/routes.json (router output) + planes / pours, DRC

Board coordinates in this file: x right, y UP, origin = centre of the 100 x 50 mm body (KiCad = (150 + x, 100 - y)),
the same convention as Drone_1S_Pico2W, whose gen_pcb.py helpers (footprint loading, plane fan-out, router I/O,
pours, silkscreen pass, DRC) are imported, not copied.

Stackup (4 layers, 1.6 mm, as the frame: OSH Park 4-layer, 1 oz outer / 0.5 oz inner):
  L1 F.Cu   TOP: Pico 2 W, sensors, Flow deck headers, Pi Zero connectors; signals + GND pour
  L2 In1    GND plane
  L3 In2    BAT plane
  L4 B.Cu   BOTTOM: 18650 holder, charger, Pico switch, boost, ESC switch + shunt; GND pour + local power zones
The frame has a BAT pour on F.Cu because its cell sits on top; here the top carries the Pico and the sensors, so F.Cu
is GND. The ESC power path is the frame's: BAT plane -> vias -> B.Cu BAT zone at the TPS22998 VIN pins -> B.Cu ESC
zones -> ESC seat pad 1; return through the GND pour / plane.
"""
import importlib.util
import json
import math
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
BUILD = os.path.join(PRJ, "build")
DRONE = os.path.normpath(os.path.join(PRJ, "..", "Drone_1S_Pico2W", "tools"))
sys.path.insert(1, DRONE)                       # the frame generator's own imports (design, dxf_import, gen_libs...)
_spec = importlib.util.spec_from_file_location("drone_gen_pcb", os.path.join(DRONE, "gen_pcb.py"))
dp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dp)
dp.KICAD_CLI = next((p for p in ("/usr/bin/kicad-cli", dp.KICAD_CLI) if os.path.isfile(p)), dp.KICAD_CLI)
dp.BUILD = BUILD

import tb_design as D                           # noqa: E402

mm = pcbnew.FromMM
ORIGIN_X, ORIGIN_Y = 150.0, 100.0               # = Drone design.ORIGIN (dp.to_kicad uses it)


def K(x, y):
    return ORIGIN_X + x, ORIGIN_Y - y


def V(x, y):
    return pcbnew.VECTOR2I(mm(ORIGIN_X + x), mm(ORIGIN_Y - y))


# ---------------------------------------------------------------------------
# Board geometry
# ---------------------------------------------------------------------------
BODY = dict(x0=-50.0, x1=50.0, y0=-32.0, y1=25.0, r=3.0)
THICKNESS, LAYERS = 1.6, 4
# ESC arm: the frame's arm geometry along +x (frame radial distances from its hub: ESC pins 38.28 / 55.72, ESC centre
# 47.0, motor 70.0; switch block 5 mm inside the inner row). Here the 5 mOhm shunt sits between the switch and the seat,
# so the switch moves 8 mm further in. ARM_OFF maps frame radius r -> board x = r + ARM_OFF.
ARM_Y, ARM_HALF_W, ARM_OFF = 12.0, 10.0, 5.72
ESC_IN_X, ESC_OUT_X = 38.28 + ARM_OFF, 55.72 + ARM_OFF          # 44.00 / 61.44
ESC_C_X, MOTOR_X = 47.0 + ARM_OFF, 70.0 + ARM_OFF               # 52.72 / 75.72
ESC_IN_T, ESC_OUT_T = (-3.81, -1.27, 1.27, 3.81), (-2.54, 0.0, 2.54)   # across the arm (frame DXF), pad order 1-4, 5-7
ESC_PAD, ESC_DRILL = 1.7, 1.0
SCAD = dict(esc_l=16.2, esc_w=11.0, motor_bell_d=15.76, prop_d=63.5, motor_m2=3.182)
HOLDER_Y = -21.3                                 # 18650 holder centre (bottom), its outer wall 0.4 mm inside the edge
M3 = [(-46.5, -28.5), (46.5, -28.5), (46.5, 21.5)]   # bench mounting holes (M3); no room for a 4th beside the Pico
PICO_C, PICO_ROT = (-24.0, 12.5), 90             # castellated, USB toward -x (lip 1 mm past the left edge)
ANT_KEEPOUT = (-7.0, 5.5, 2.5, 19.5)             # Pico 2 W antenna end: no copper on any layer (x0, y0, x1, y1)
DECK_C = (31.0, -13.0)                           # Flow deck centre; rows 22 mm apart, pin 1 at +y (front)


def outline_pts():
    """Body (rounded rectangle) + ESC arm with a round end at the motor, board coordinates (y up), CCW."""
    b, r, n = BODY, BODY["r"], 8
    ya0, ya1 = ARM_Y - ARM_HALF_W, ARM_Y + ARM_HALF_W

    def arc(cx, cy, rad, a0, a1, m=n):
        return [(cx + rad * math.cos(math.radians(a0 + (a1 - a0) * k / m)),
                 cy + rad * math.sin(math.radians(a0 + (a1 - a0) * k / m))) for k in range(m + 1)]
    pts = []
    pts += arc(b["x0"] + r, b["y0"] + r, r, 180, 270)              # bottom-left
    pts += arc(b["x1"] - r, b["y0"] + r, r, 270, 360)              # bottom-right
    pts += [(b["x1"], ya0), (MOTOR_X, ya0)]
    pts += arc(MOTOR_X, ARM_Y, ARM_HALF_W, -90, 90, 16)[1:-1]      # arm end round the motor
    pts += [(MOTOR_X, ya1), (b["x1"], ya1)]
    pts += arc(b["x1"] - r, b["y1"] - r, r, 0, 90)[(1 if abs(ya1 - (b["y1"] - r)) < 1e-6 else 0):]
    pts += arc(b["x0"] + r, b["y1"] - r, r, 90, 180)
    return pts


# ---------------------------------------------------------------------------
# Placement: ref -> (x, y, rot, side). Charger, Pico switch and boost blocks are the FRAME's tuned blocks
# (Drone_1S_Pico2W/tools/design.py FRAME_PLACE, re-placed there around the real pinouts), translated; the frame's
# copper areas for them are translated with the same offsets (FRAME_BLOCKS below).
# ---------------------------------------------------------------------------
CHG_D = (0.0, 0.1)          # charger block offset from the frame (both at the x = -50 edge, USB-C opening -x)
SW_D = (0.0, 3.0)           # TPS22810 block (frame y 8..14.4 -> 11..17.4: between the Pico pin rows, where vias may go)
BST_D = (0.0, 4.0)           # boost block (frame y 6.3..17.6 -> 10.3..21.6)
FRAME_REFS = {              # frame ref -> (our ref, block offset)
    **{k: (v, CHG_D) for k, v in dict(J10="J1", U1="U1", L1="L1", C7="C7", C6="C6", C2="C2", C23="C8", C3="C3", C4="C4",
                                     C5="C5", C1="C1", R4="R4", R3="R3", R6="R6", R5="R5", R1="R1", R2="R2", D1="D1",
                                     R7="R7").items()},
    **{k: (v, SW_D) for k, v in dict(U2="U2", D2="D2", C8="C9", C9="C10", R8="R9", R9="R10", R10="R11").items()},
    **{k: (v, BST_D) for k, v in dict(U7="U7", L2="L3", C24="C25", R20="R25", R19="R24", C18="C20", C19="C21", C20="C22",
                                     C21="C23", C22="C24").items()},
}


def frame_place():
    sys.path.insert(1, DRONE)
    import design as fdesign                    # the frame's design.py (FRAME_PLACE)
    out = {}
    for fref, (x, y, rot, side) in fdesign.FRAME_PLACE.items():
        if fref not in FRAME_REFS:
            continue
        ref, (dx, dy) = FRAME_REFS[fref]
        out[ref] = (x + dx, y + dy, rot, side)
    return out


# switch block across the arm (frame place_frame_parts: VIN cap +2.9 across, CT strap -2.9 across, ON pull-down
# 4.2 mm toward the hub); the TPS22998 VOUT pins face the seat
U8_X = ESC_IN_X - 5.0 - 8.0                      # 31.0: frame position minus the shunt
SHUNT_X = ESC_IN_X - 6.0                         # 38.0
# WSK2512 Kelvin pads are diagonal (current 1 low-left / 4 high-right, sense 2 high-left / 3 low-right) and the ESC's
# + pad (J4.1) is the lowest seat pin: the shunt sits 4.45 mm below the arm axis so pad 4 is level with J4.1 (straight
# 10 A run), and the MCP6C04 sits below it with Kelvin traces from pads 2 / 3.
SHUNT_Y = ARM_Y - 3.81 - 0.64                    # 7.55
PLACE_OWN = {
    # --- top ---
    "U3": (PICO_C[0], PICO_C[1], PICO_ROT, "F"),
    "R12": (6.0, 15.0, 90, "F"),                 # DShot 100R, past the antenna end (Pico pins 21-40 face the top edge)
    "R13": (-16.0, -3.5, 0, "F"), "R14": (-13.0, -3.5, 0, "F"),   # I2C pull-ups, between the Pico and the sensors
    "U4": (-34.0, -14.0, 0, "F"), "C12": (-34.0, -10.4, 0, "F"),   # BMI088 + decoupling
    "L2": (-39.0, -6.8, 0, "F"), "C14": (-39.0, -9.2, 0, "F"),   # 3V3_SENS filter
    "U5": (-20.0, -14.0, 0, "F"), "C13": (-20.0, -11.2, 0, "F"),   # BMP390
    "U6": (-4.0, -15.0, 0, "F"), "Y1": (-4.0, -20.5, 0, "F"),      # BNO086 + crystal
    "C15": (-7.5, -20.5, 90, "F"), "C16": (-0.5, -20.5, 90, "F"),
    "C17": (-8.2, -12.0, 90, "F"), "C18": (0.2, -12.0, 90, "F"), "C19": (-8.2, -17.5, 90, "F"),
    "R17": (3.5, -11.0, 90, "F"), "R18": (5.2, -11.0, 90, "F"), "R19": (6.9, -11.0, 90, "F"), "R20": (8.6, -11.0, 90, "F"),
    "R21": (3.5, -15.5, 90, "F"), "R22": (5.2, -15.5, 90, "F"), "R23": (6.9, -15.5, 90, "F"),
    "TP1": (10.5, -21.0, 0, "F"), "TP2": (10.5, -24.0, 0, "F"),
    "P1": (DECK_C[0] - 11.0, DECK_C[1], 0, "F"), "P2": (DECK_C[0] + 11.0, DECK_C[1], 0, "F"),
    "J3": (10.5, 22.0, 180, "F"), "J2": (19.0, 21.5, 0, "F"),       # Pi Zero USB (SH-4) and 5V1 (PH-2)
    # --- bottom ---
    "BT1": (0.0, HOLDER_Y, 270, "B"),
    "SW1": (28.0, 22.06, 180, "B"),              # top edge, knob ~1 mm past it (EN signal only, so far from SYS is fine)
    "TH1": (-25.0, -8.0, 90, "B"),               # NTC (DNP) at the holder's top wall; R8 stands in for it
    "R1": (-39.6, -8.6, 90, "B"), "R2": (-38.0, -8.6, 90, "B"),   # frame CC pair, 1.1 mm up (clear of the holder)
    "R8": (-28.4, 5.0, 90, "B"),                 # TS 10k stand-in beside the frame's R5 / R6
    "R15": (30.0, -8.6, 0, "B"), "R16": (33.0, -8.6, 0, "B"), "C11": (36.0, -8.6, 0, "B"),   # VBAT / 2 near BT1 +
    "U8": (U8_X, ARM_Y, 0, "B"), "C26": (U8_X, ARM_Y + 2.9, 0, "B"),
    "R26": (U8_X, ARM_Y - 2.9, 180, "B"), "R27": (U8_X - 4.2, ARM_Y, 90, "B"),
    "R28": (SHUNT_X, SHUNT_Y, 0, "B"),
    "U9": (37.0, 2.6, 0, "B"), "C27": (34.2, 2.6, 90, "B"), "C28": (40.6, 2.0, 90, "B"),
    "R29": (35.0, -0.6, 0, "B"), "C29": (38.2, -0.6, 0, "B"),
}


def placement():
    p = frame_place()
    p.update(PLACE_OWN)
    return p


def place_part(board, ref, fp_name, val, x, y, rot, side):
    lib, name = fp_name.split(":")
    fp = dp.load_fp(lib, name)
    fp.SetReference(ref)
    fp.SetValue(val[:24])
    board.Add(fp)
    if side == "B":
        fp.Flip(fp.GetPosition(), True)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(V(x, y))
    fp.Reference().SetLayer(pcbnew.B_Fab if side == "B" else pcbnew.F_Fab)
    fp.Value().SetVisible(False)
    if ref in D.DNP:
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | getattr(pcbnew, "FP_DNP", 0))
    return fp


def pad_xy(board, ref, num):
    q = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == str(num)][0].GetPosition()
    return pcbnew.ToMM(q.x) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(q.y)


def place_usb(board, x_edge, y):
    """J1 on the bottom at the left edge, opening toward -x: signal pads toward the board (frame place_usb_rear)."""
    fp = dp.load_fp("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal")
    fp.SetReference("J1")
    fp.SetValue("USB4105-GF-A")
    board.Add(fp)
    fp.Flip(fp.GetPosition(), True)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(V(0, 0))
        sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber()[:1] in ("A", "B")]
        cy = fp.GetCourtyard(pcbnew.B_Cu).BBox()
        if max(v.x for v in sig) - min(v.x for v in sig) < mm(0.01) and sig[0].x > cy.Centre().x:
            break
    else:
        raise AssertionError("J1: no orientation with the opening toward -x")
    front = pcbnew.ToMM(fp.GetCourtyard(pcbnew.B_Cu).BBox().GetLeft()) - ORIGIN_X
    fp.SetPosition(V(x_edge - 1.4 - front, y))
    fp.Reference().SetLayer(pcbnew.B_Fab)
    fp.Value().SetVisible(False)


def build_board(path):
    board = dp.new_board(path, "Pico 2 W test board", THICKNESS,
                         "Bring-up board for Drone_1S_Pico2W / PicoBalancer circuits", LAYERS)
    tb = board.GetTitleBlock()
    tb.SetRevision(f"V{D.REVISION.replace('.', '')}")
    tb.SetDate(D.DATE)
    dp.poly(board, [V(x, y) for x, y in outline_pts()], pcbnew.Edge_Cuts, 0.1)
    parts = D.parts()
    pos = placement()
    fpn = {r: fp for r, (_s, _v, fp) in parts.items()}
    missing = sorted(set(parts) - set(pos) - {"J1", "J4"})
    if missing:
        raise SystemExit(f"no position for {missing}")
    fx, fy = frame_place()["J1"][:2]
    place_usb(board, BODY["x0"], fy)
    for ref, (x, y, rot, side) in pos.items():
        if ref in ("J1",):
            continue
        place_part(board, ref, fpn[ref], parts[ref][1], x, y, rot, side)
    # --- ESC seat J4 (plated, frame geometry) + motor mount + M3 holes ---
    fp = dp.new_fp(board, "J4", "ESC DYS XSD7A", V(ESC_C_X, ARM_Y), "ESC_XSD7A_Headers_1x4_1x3")
    for n, (x, t) in enumerate([(ESC_IN_X, t) for t in ESC_IN_T] + [(ESC_OUT_X, t) for t in ESC_OUT_T], 1):
        dp.add_pad(fp, n, V(x, ARM_Y + t), pcbnew.PAD_ATTRIB_PTH, (ESC_PAD, ESC_PAD), ESC_DRILL,
                   shape_=pcbnew.PAD_SHAPE_RECT if n in (1, 5) else pcbnew.PAD_SHAPE_CIRCLE)
    dp.fp_poly(fp, [V(*q) for q in rect(ESC_C_X, ARM_Y, SCAD["esc_l"], SCAD["esc_w"])], pcbnew.B_Fab, 0.1)
    dp.fp_poly(fp, [V(*q) for q in rect(ESC_C_X, ARM_Y, SCAD["esc_l"] + 4.2, SCAD["esc_w"] + 1.0)], pcbnew.B_CrtYd)
    fp = dp.new_fp(board, "H1", "Motor 1203 (9 mm PCD M2)", V(MOTOR_X, ARM_Y), "MotorMount_1203_M2_9mm")
    dp.add_pad(fp, "", V(MOTOR_X, ARM_Y), pcbnew.PAD_ATTRIB_NPTH, (4.0, 4.0), 4.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = V(MOTOR_X + sx * SCAD["motor_m2"], ARM_Y + sy * SCAD["motor_m2"])
            dp.add_pad(fp, "", q, pcbnew.PAD_ATTRIB_NPTH, (2.2, 2.2), 2.2)
    dp.fp_circle(fp, V(MOTOR_X, ARM_Y), SCAD["motor_bell_d"] / 2, pcbnew.F_Fab, 0.1)
    dp.fp_circle(fp, V(MOTOR_X, ARM_Y), 6.5, pcbnew.F_CrtYd)
    for k, (x, y) in enumerate(M3, 2):
        h = dp.load_fp("MountingHole", "MountingHole_3.2mm_M3")
        h.SetReference(f"H{k}")
        h.SetValue("M3 bench mount")
        h.SetPosition(V(x, y))
        h.Reference().SetLayer(pcbnew.F_Fab)
        board.Add(h)
    # --- antenna keep-out (all copper layers) ---
    x0, y0, x1, y1 = ANT_KEEPOUT
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    if hasattr(z, "SetDoNotAllowZoneFills"):
        z.SetDoNotAllowZoneFills(True)
    else:
        z.SetDoNotAllowCopperPour(True)
    z.SetLayerSet(pcbnew.LSET.AllCuMask(LAYERS) if hasattr(pcbnew.LSET, "AllCuMask") else z.GetLayerSet())
    z.SetZoneName("Pico 2 W antenna keep-out")
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(V(x, y))
    board.Add(z)
    check_orientation(board)
    return board


def rect(cx, cy, l, w):
    return [(cx - l / 2, cy - w / 2), (cx + l / 2, cy - w / 2), (cx + l / 2, cy + w / 2), (cx - l / 2, cy + w / 2)]


def check_orientation(board):
    """Asserts on the parts whose orientation matters electrically or mechanically."""
    p1, p2 = pad_xy(board, "BT1", 1), pad_xy(board, "BT1", 2)
    assert p1[0] > 30 and p2[0] < -30, f"BT1 + pad must be at +x (ESC end): {p1} {p2}"
    u1, u20, u40 = pad_xy(board, "U3", 1), pad_xy(board, "U3", 20), pad_xy(board, "U3", 40)
    assert u1[0] < u20[0] and u1[1] < PICO_C[1] < u40[1], f"Pico: pins 1-20 must run +x along the -y side {u1} {u20} {u40}"
    for ref in ("P1", "P2"):
        a, b = pad_xy(board, ref, 1), pad_xy(board, ref, 10)
        assert a[1] > b[1] and abs(a[1] - (DECK_C[1] + 9.0)) < 0.01, f"{ref}: pin 1 at the front (+y) {a} {b}"
    j = [pad_xy(board, "J4", n) for n in range(1, 8)]
    assert all(abs(q[0] - ESC_IN_X) < 1e-3 for q in j[:4]) and j[0][1] < j[3][1], "J4 pad order"


# ---------------------------------------------------------------------------
# Power copper (stage geom / finish)
# ---------------------------------------------------------------------------
TB_GEOM_NAME = "tb"
WIDTHS = {"VBUS": 0.45, "PMID": 0.8, "SW_CHG": 0.8, "SYS": 0.8, "5V1": 0.8, "SW_BST": 0.8,
          "VSYS": 0.5, "VSYS_SW": 0.5, "3V3": 0.4, "3V3_SENS": 0.3}     # frame widths + the Pico rails
PLANES = ("GND", "BAT")
FANOUT_N = {("U1", "13"): 2, ("U1", "14"): 2, ("C5", "1"): 2, ("L3", "1"): 4, ("U7", "3"): 1,
            ("U7", "1"): 3, ("U7", "5"): 1, ("C20", "1"): 2, ("C21", "1"): 2}   # frame FRAME_FANOUT_N, our refs


def kpts(pts):
    return [K(x, y) for x, y in pts]


def esc_layout(board):
    """ESC channel copper (board coordinates, from the placed pads): B.Cu zones BAT (VIN + C26 + via field), ESC_SW
    (VOUT pins -> shunt pad 1), ESC_V (shunt pad 4 -> seat pad 1) with F.Cu copies for current sharing; stubs for CT,
    ON and GND as on the frame."""
    P = lambda ref, n: pad_xy(board, ref, n)
    for n in (6, 7, 8):
        assert P("U8", n)[0] > P("U8", 2)[0], "U8 VOUT pins must face the seat"
    assert P("R28", 1)[0] < P("R28", 4)[0] and abs(P("R28", 4)[1] - P("J4", 1)[1]) < 0.01, "shunt pad 4 level with J4.1"
    vin_x1 = max(P("U8", n)[0] for n in (1, 2, 3, 4)) + 0.42          # right edge of the VIN pads
    vo_x0 = min(P("U8", n)[0] for n in (6, 7, 8)) - 0.42
    p1, p2, p4, j1 = P("R28", 1), P("R28", 2), P("R28", 4), P("J4", 1)
    c26 = P("C26", 1)
    zones = [
        ("BAT", "B", [(27.6, 10.9), (vin_x1 + 0.07, 10.9), (vin_x1 + 0.07, 12.45), (vin_x1 - 0.18, 12.45),
                      (vin_x1 - 0.18, c26[1] + 1.0), (27.6, c26[1] + 1.0)]),
        ("ESC_SW", "B", [(vo_x0 + 0.1, 11.55), (vo_x0 + 0.1, 13.1), (39.3, 13.1), (39.3, 10.2), (37.4, 10.2),
                         (37.4, p1[1] - 1.65), (p1[0] - 1.4, p1[1] - 1.65), (p1[0] - 1.4, p2[1] - 0.7),
                         (p2[0] + 1.05, p2[1] - 0.7), (p2[0] + 1.05, 11.55)]),
        ("ESC_V", "B", [(p4[0] - 1.4, p4[1] - 1.2), (j1[0] + 1.0, j1[1] - 1.2), (j1[0] + 1.0, j1[1] + 1.25),
                        (p4[0] - 1.4, j1[1] + 1.25)]),
    ]
    zones += [(n, "F", pts) for n, l, pts in zones if n in ("ESC_SW", "ESC_V")]
    vias = [("BAT", x, y) for x in (28.2, 29.1) for y in (11.4, 12.3, 13.2, 14.1, 15.0)]
    vias += [("ESC_SW", x, y) for x in (37.9, 38.8) for y in (10.7, 11.6, 12.5)]
    vias += [("ESC_SW", 33.2, 12.6), ("ESC_SW", 34.1, 12.6), ("ESC_SW", 35.0, 12.6)]
    vias += [("ESC_V", 42.6, j1[1] - 0.55), ("ESC_V", 42.6, j1[1] + 0.45)]
    on10, r27, ct9, r26, g5, c26g = P("U8", 10), P("R27", 1), P("U8", 9), P("R26", 1), P("U8", 5), P("C26", 2)
    tracks = [("ON1", 0.25, [on10, (on10[0], 10.2), (r27[0], 10.2), r27]),
              ("ESC_CT", 0.25, [ct9, (ct9[0], r26[1] + 0.3), r26]),
              ("GND", 0.25, [g5, (g5[0], g5[1] + 1.0), c26g])]
    return zones, tracks, vias


def frame_copper(board):
    """The frame's charger / boost copper areas and hand routes, translated with their blocks (frame_switch_layout)."""
    zones, tracks, vias = [], [], []
    for n, pts in dp.FRAME_AREAS:
        d = BST_D if n in ("SW_BST", "5V1") else CHG_D
        zones.append((n, "B", [(x + d[0], y + d[1]) for x, y in pts]))
    # (the frame's two charger BAT vias would sit under the Pico's pin row here: plane_fanout places BAT vias at
    #  U1 pins 13 / 14 and C5 instead, clear of pads on both sides)

    def padk(ref, n):
        x, y = pad_xy(board, ref, n)
        return x, y
    u1 = {n: padk("U1", n) for n in ("3", "4", "6", "9", "17", "18", "22", "23", "25")}
    ex, ey = u1["25"]
    for n in ("6", "9", "17", "18"):                   # GND pins tie into the exposed pad
        px, py = u1[n]
        end = (px + math.copysign(0.55, ex - px), py) if abs(ex - px) > abs(ey - py) else \
              (px, py + math.copysign(0.55, ey - py))
        tracks.append(("GND", 0.2, [(px, py), end], "B"))
    c6 = padk("C6", "1")
    tracks.append(("REGN", 0.2, [u1["22"], (u1["22"][0], c6[1] + 0.35)], "B"))
    tracks.append(("PMID", 0.25, [u1["23"], (u1["23"][0], u1["23"][1] - 1.1)], "B"))
    a7, b7 = padk("J1", "A7"), padk("J1", "B7")        # CHG_DM: A7 / B7 joined round the west pad ends
    xw = a7[0] - 0.9
    tracks.append(("CHG_DM", 0.2, [a7, (xw, a7[1]), (xw, b7[1]), b7], "B"))
    tracks.append(("CHG_DM", 0.2, [(xw, a7[1] - 0.5), (xw - 0.6, a7[1] - 0.5)], "B"))
    vias.append(("CHG_DM", xw - 0.6, a7[1] - 0.5))
    b6, a6 = padk("J1", "B6"), padk("J1", "A6")
    xe = b6[0] + 0.9
    tracks.append(("CHG_DP", 0.2, [a6, (xe, a6[1]), (xe, b6[1]), b6], "B"))
    tracks.append(("CHG_DP", 0.2, [(xe, b6[1]), (xe + 0.2, b6[1] + 0.75)], "B"))
    vias.append(("CHG_DP", xe + 0.2, b6[1] + 0.75))
    u3, u4 = u1["3"], u1["4"]
    v3, v4 = (u3[0] - 1.44, u3[1] - 0.4), (u4[0] - 1.34, u4[1] + 0.2)
    tracks.append(("CHG_DP", 0.2, [u3, (u3[0] - 0.84, u3[1]), v3], "B"))
    tracks.append(("CHG_DM", 0.2, [u4, (u4[0] - 0.74, u4[1]), v4], "B"))
    vias += [("CHG_DP", *v3), ("CHG_DM", *v4)]
    dpv, dmv = (xe + 0.2, b6[1] + 0.75), (xw - 0.6, a7[1] - 0.5)
    tracks.append(("CHG_DP", 0.2, [dpv, v3], "F"))
    tracks.append(("CHG_DM", 0.2, [dmv, (dmv[0], dmv[1] + 1.65), (dmv[0] + 1.3, dmv[1] + 2.95),
                                   (dmv[0] + 3.5, dmv[1] + 2.95), v4], "F"))
    fx, fy = padk("U7", "6")                           # boost FB up to a via, AGND up to a via
    tracks.append(("5V1", 0.2, [(fx, fy), (fx, fy + 1.1), (fx + 0.15, fy + 1.65)], "B"))
    vias.append(("5V1", fx + 0.15, fy + 1.65))
    ax_, ay_ = padk("U7", "5")
    tracks.append(("GND", 0.2, [(ax_, ay_), (ax_, ay_ + 0.6), (ax_ - 0.2, ay_ + 1.0)], "B"))
    vias.append(("GND", ax_ - 0.2, ay_ + 1.0))
    g2 = padk("U2", "2")                               # TPS22810 GND: outward (-x) to a via (fan-out ran it into pin 1)
    tracks.append(("GND", 0.4, [g2, (g2[0] - 1.25, g2[1])], "B"))
    vias.append(("GND", g2[0] - 1.25, g2[1]))
    return zones, tracks, vias


def power_copper(board):
    z1, t1, v1 = frame_copper(board)
    z2, t2, v2 = esc_layout(board)
    zones, tracks, vias = z1 + z2, t1 + t2, v1 + v2
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
    for net, w, pts, *l in tracks:
        dp._add_track(board, net, w, kpts(pts), lay[(l or ["B"])[0]])
    for net, x, y in vias:
        dp._add_via(board, net, *K(x, y))
    skip = {("U8", str(n)) for n in (1, 2, 3, 4, 5)} | {("C26", "1")} | \
           {("U1", n) for n in ("6", "9", "17", "18")} | {("U7", "5"), ("U2", "2"), ("C5", "1")}
    dp.FRAME_FANOUT_N = FANOUT_N
    avoid = [(n, kpts(p)) for n, l, p in zones if l == "B"]
    n_f, failed = dp.plane_fanout(board, nets=PLANES, avoid=avoid, skip=skip)
    print(f"  power copper: {len(zones)} zones, {len(tracks)} stubs, {len(vias)} vias; plane vias {n_f}, "
          f"no via found for {failed or 'none'}")
    return zones


def keepouts():
    x0, y0, x1, y1 = ANT_KEEPOUT
    return [{"pts": kpts([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), "layers": ["F", "B"]}]


def pours(board, zones):
    """Planes and pours: F.Cu GND, In1 GND, In2 BAT, B.Cu GND (priority 0); local power zones priority 2, solid."""
    full = kpts(outline_pts())
    for p in board.FindFootprintByReference("U1").Pads():
        if p.GetNumber() in ("6", "9", "17", "18"):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    for p in board.FindFootprintByReference("J1").Pads():
        if p.GetNumber() == "SH":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for p in board.FindFootprintByReference("BT1").Pads():           # cell contacts: solid, the full cell current
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for n in ("3", "4"):                                              # ESC return pads: solid into the GND copper
        [p for p in board.FindFootprintByReference("J4").Pads() if p.GetNumber() == n][0].SetLocalZoneConnection(
            pcbnew.ZONE_CONNECTION_FULL)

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
            ol.Append(pcbnew.VECTOR2I(mm(x), mm(y)))
        board.Add(z)
    zone("GND", pcbnew.F_Cu, full, 0)
    zone("GND", pcbnew.In1_Cu, full, 0, clr=0.3)
    zone("BAT", pcbnew.In2_Cu, full, 0, clr=0.3)
    zone("GND", pcbnew.B_Cu, full, 0)
    for net, l, pts in zones:
        zone(net, pcbnew.F_Cu if l == "F" else pcbnew.B_Cu, kpts(pts), 2, solid=True)


def silk(board):
    """Hand-assembly silkscreen (AGENTS.md 5a) through the frame's silk_pass: values, pin-1 dots, cathode bars,
    connector pin functions, block titles, board name / revision. Board coordinates for `fixed`."""
    rev = f"V{D.REVISION.replace('.', '')}"
    labels = {"BT1": "", "J1": "", "J4": "", "U3": "", "H1": "", "D1": "RED", "J2": "Pi 5V1", "J3": "Pi USB",
              "SW1": "", "TH1": "NTC", "P1": "DECK P1", "P2": "DECK P2", "R28": "5mR", "TP1": "BOOT", "TP2": "GND",
              "U8": "U8 TPS22998", "U9": "U9 MCP6C04", "U1": "U1 BQ25606", "U7": "U7 TPS61235P", "U2": "U2 TPS22810",
              "U4": "U4 BMI088", "U5": "U5 BMP390", "U6": "U6 BNO086"}
    pad_labels = [("J4", n, D.ESC_PAD_ROLE[n], side, 1.0) for n in (1, 2, 3, 4) for side in ("F", "B")]
    pad_labels += [("SW1", 1, "ON", "B", 0.8), ("SW1", 3, "OFF", "B", 0.8)]
    fixed = [(f"PICO 2W TEST BOARD {rev}", "F", 30.0, 20.0, 1.2, True, 0),
             (f"PICO 2W TEST BOARD {rev} BOTTOM", "B", 0.0, -3.0, 1.2, True, 0),
             ("CHARGER", "B", -35.0, -9.4, 1.0, True, 0), ("PICO SWITCH", "B", -19.0, 9.6, 1.0, True, 0),
             ("BOOST 5V1", "B", 13.0, 8.4, 1.0, True, 0), ("ESC SWITCH + SENSE", "B", 34.0, 16.4, 1.0, True, 0),
             ("ESC XSD7A", "B", ESC_C_X, ARM_Y + 7.2, 1.0, True, 0), ("MOTOR 1203", "F", MOTOR_X, ARM_Y - 8.0, 1.0, True, 0),
             ("USB-C", "B", -45.0, 2.4, 0.8, True, 0), ("SENSORS", "F", -20.0, -26.0, 1.0, True, 0),
             ("FLOW DECK V2 (front ^)", "F", DECK_C[0], DECK_C[1] + 11.5, 1.0, True, 0)]
    return dp.silk_pass(board, outline_pts(), labels=labels, dnp=D.DNP, fixed=fixed, pad_labels=pad_labels,
                        no_pin1={"BT1", "J1", "SW1", "J4", "H1"}, body_keepouts=[("B", "J4")],
                        pin_rows=[("J2", {1: "5V1", 2: "GND"}, "F"), ("J3", {1: "GND", 2: "D-", 3: "D+", 4: "GND"}, "F")])


def build(stage):
    os.makedirs(BUILD, exist_ok=True)
    pcb = os.path.join(PRJ, f"{D.PROJECT}.kicad_pcb")
    dp.write_project(os.path.join(PRJ, f"{D.PROJECT}.kicad_pro"),
                     ("BAT", "VBUS", "PMID", "SW_CHG", "SYS", "VSYS*", "5V1", "SW_BST", "ESC_*"))
    # OSH Park: 0.254 mm plated hole to inner copper -> 0.26 mm hole clearance everywhere (custom rule), except the
    # stock GCT USB4105 land pattern (J1), approved as a rule exception for the frame's J10 (2026-11-30). A custom rule
    # cannot go below the board minimum, so the board minimum is 0.15 and the 0.26 lives in the rule file.
    pro_p = os.path.join(PRJ, f"{D.PROJECT}.kicad_pro")
    pro = json.load(open(pro_p))
    pro["board"]["design_settings"]["rules"]["min_hole_clearance"] = 0.15
    json.dump(pro, open(pro_p, "w"), indent=2)
    with open(os.path.join(PRJ, f"{D.PROJECT}.kicad_dru"), "w") as f:
        f.write('(version 1)\n'
                '(rule "hole clearance (OSH Park 0.254 mm)" (constraint hole_clearance (min 0.26)))\n'
                '# GCT USB4105 stock land pattern: NPTH pegs 0.19-0.26 mm from its own pads (frame J10, approved 2026-11-30)\n'
                '(rule "J1 USB-C pegs" (condition "A.Parent.Reference == \'J1\' && B.Parent.Reference == \'J1\'")\n'
                '  (constraint hole_clearance (min 0.15)))\n')
    board = build_board(pcb)
    nets = D.build_nets()
    dp.assign_nets(board, nets)
    dp.OUTLINE = outline_pts
    silk(board)
    if stage == "place":
        c = dp.finish(board, pcb, D.PROJECT, refill=False, prune_vias=False)
        return c
    zones = power_copper(board)
    geom = os.path.join(BUILD, f"{TB_GEOM_NAME}_geometry.json")
    if stage == "geom":
        dp.export_geom(board, nets, geom, power=set(D.POWER_NETS), keepouts=keepouts(),
                       areas=[{"net": n, "layer": l, "pts": kpts(p)} for n, l, p in zones],
                       extra={n: {"width": w, "via_cost": 8.0} for n, w in WIDTHS.items()},
                       planes=PLANES, grid=0.05, widths={"signal": 0.2, "power": 0.5, "GND": 0.4}, diag=0.0,
                       margins=(6.0, 15.0, 40.0, 90.0))
        return dp.finish(board, pcb, D.PROJECT, refill=False, prune_vias=False)
    if stage == "finish":
        dp.import_routes(board, os.path.join(HERE, "routes.json"))
        print(f"  GND stitching vias: {dp.stitch_vias(board, spacing=4.0, avoid=[kpts(p) for _n, _l, p in zones])}")
        pours(board, zones)
        return dp.finish(board, pcb, D.PROJECT, prune_vias=False)


if __name__ == "__main__":
    st = (sys.argv[1:] or ["place"])[0]
    c = build(st)
    print(c)
