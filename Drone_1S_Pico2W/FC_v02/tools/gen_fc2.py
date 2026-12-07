#!/usr/bin/env python3
"""FC v02 PCB (KiCad 10 python): `kicad10 python3 gen_fc2.py [geom|finish]` from this folder.

Same outline, M2 holes, Pico 2 W position and J1 / J2 board-to-board rows as v01 (user 3 Dec 2026), so it plugs into
the same frame. Uses the v01 generator's helpers (Drone_1S_Pico2W/tools/gen_pcb.py). New on the bottom (facing the
ground): PMW3901 optical flow, TMF8829 ToF, TLV70218 1.8 V LDO and their passives, in the space the Flow deck headers
P1 / P2 left. Netlist: fc2_design.py. Coordinates: scad (x forward, y left, mm, top view), as v01.

  (none)   placement only
  geom     + nets, hand escapes (routes_fc2.py) -> ../build/fc2_geometry.json (router.py fc2)
  finish   + router tracks (../build/fc2_routes.json), stitching vias, GND pours, DRC
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V01 = os.path.normpath(os.path.join(HERE, "..", "..", "tools"))
sys.path.insert(0, HERE)
sys.path.insert(1, V01)

import pcbnew                                   # noqa: E402
import gen_pcb as G                             # noqa: E402  (v01 helpers)
import fc2_design as D                          # noqa: E402

PRJ = os.path.dirname(HERE)
PCB = os.path.join(PRJ, f"{D.PROJECT}.kicad_pcb")
BUILD = os.path.join(PRJ, "build")
GEOM = os.path.join(BUILD, "fc2_geometry.json")
ROUTES = os.path.join(BUILD, "fc2_routes.json")
FC = G.FC
ROT_PMW = int(os.environ.get('ROT_PMW', '270'))
G.KICAD_CLI = "/usr/bin/kicad-cli" if os.path.isfile("/usr/bin/kicad-cli") else G.KICAD_CLI   # KiCad 10 rootfs
VS, mm = G.VS, G.mm

# Bottom-side parts, scad (x, y) of the footprint origin, rotation (deg). v01 positions kept for its parts.
# Placement by docs/placement_guidelines (rule numbers in brackets) and the user (3 Dec: barometer to one side, the rest
# as central as possible):
#   [2]  sensors at their buses: TMF8829 at the SPI1 pins (GP10-12, front -y), BMP581 (I2C at the time; SPI0 since 4 Dec) at GP20 / 21 (front
#        +y, the "one side"), PMW3901 (SPI1 + FLOW_CS GP26) right behind the BMI088, which stays at the CG (v01).
#   [9-12] TMF8829 per DS001140 Fig. 25: each supply cap at its own pin at the package ends (VDDC / VDD at the ends of
#        the EN-CS row, VDDV / VIO at the ends of the SCK-MISO row, VDDD at pin 14), signal pins straight out between
#        them; caps in one column per end, the EN / INT / CS resistors in a row below.
#   [18] 2.0 mm courtyard gap round the special ICs (BMI088, BMP581, PMW3901) for parts outside their circuit.
#   [19] BMI088 escapes keep 2-3 mm free on its signal side (C2 moved off it).
TMF_C, PMW_C, BMP_C = (8.85, 0.0), (0.0, 0.0), (-21.0, 0.0)
from routes_fc2 import IMU_C, IMU_ROT                 # noqa: E402  (escapes follow the IMU)
_tx, _ty = TMF_C
_px, _py = PMW_C
_ix, _iy = IMU_C
_s = 1 if IMU_ROT == 90 else -1                      # IMU cluster drawn for rot 90, turned 180 for rot 270
# Row along x at y 0 (user 3 Dec): ToF (front) - flow camera (board middle) - IMU - barometer (rear); 2 mm courtyard
# gaps round the special ICs (rule 18). Caps in rows above (+y) and below (-y) each part; resistors parked.
# Rows (user 3 Dec): 0.7 mm courtyard gaps in every row; ToF at x 8.85 so the 0805 C10 keeps 0.5 mm from the
# board notch at x 14; bottom row C9 C7 C10 1 mm toward the camera (user 3 Dec, 'right' in the bottom view); the y 7.3 line C11 C12 C13 C15 C14 | C8 C6 C5 spread from the right.
# Resistors (user 3 Dec): each on its net at the Pico pin it serves, 1 mm from the caps, 2 mm from the sensors:
# a row on y 11.6 under the Pico's +y pads past the top cap row, the ToF ones under the -y pads (y -11.6).
_RY, _RY2 = 11.6, -11.6


def PAD_X(k):
    """scad x of Pico pad k (Pico centred at FC pico_c, pads 1 / 40 at the rear, 2.54 mm pitch)."""
    x0 = FC["pico_c"][0]
    return round(x0 - 24.13 + 2.54 * (k - 1), 2) if k <= 20 else round(x0 + 24.13 - 2.54 * (k - 21), 2)


def ROW_X(k, mid):
    """PAD_X(k) for a run of resistors on neighbouring pads, spread to a 2.56 mm pitch round pad `mid`: the 0603
    courtyard is 1.55 mm wide, so the Pico's 2.54 mm pitch would leave 0.99 mm (user: 1.0 mm between parts)."""
    return round(PAD_X(k) + 0.01 * (k - mid) * (1 if k <= 20 else -1) * 2, 3)


_RT, _RB = 7.3, -6.9         # bottom row 0.15 lower: the 0805 C10 keeps 2 mm too, row stays aligned       # caps 2 mm from the sensors (user 3 Dec): ToF courtyard 3.1 + 2.0 + 1.55      # (user: more space) rows 0.5 mm further out, ToF 3.4 mm and camera 4 mm from the IMU      # top row on y 7.3 with the flow camera row (user 3 Dec)
LDO = os.environ.get("LDO", "mid")              # user 7 Dec: option B (mid); LDO=rear rebuilds option A
# C17 courtyard (0.775 half-width) 1.0 mm behind C11's (x -7.05): centre x = -7.05 - 1.0 - 0.775 - 3.6
_LDO = (BMP_C[0], 9.5) if LDO == "rear" else (round(_px - 6.275 - 0.775 - 1.0 - 0.775 - 3.6, 3), _RT)
BOTTOM = [
    # --- IMU behind the flow camera, turned so its signal row (escape vias) faces the camera's NC side ---
    ("U2", "KD_Sensors", "Bosch_LGA-16_3x4.5mm_P0.5mm", IMU_C, IMU_ROT),
    ("C1", "Capacitor_SMD", "C_0603_1608Metric", (_ix + _s * 5.415, _iy - _s * 0.5), 180),   # VDD (pin 3): horizontal, in line with pin 3 on the supply side, 2 mm from the IMU (user 3 Dec)
    ("C2", "Capacitor_SMD", "C_0603_1608Metric", (_ix - _s * 1.1, _iy + _s * 6.25), 90 if _s > 0 else 270),  # VDDIO (pin 11)
    ("L1", "Inductor_SMD", "L_0603_1608Metric", (_ix + _s * 1.1, _iy + _s * 6.25), 270 if _s > 0 else 90),   # 3V3 -> 3V3_SENS (turned 180, user 3 Dec)
    ("C4", "Capacitor_SMD", "C_0603_1608Metric", (_ix + _s * 3.3, _iy + _s * 6.25), 90 if _s > 0 else 270),   # 3V3_SENS bulk, in the C2 / L1 row past L1 (user 3 Dec)
    # --- ToF in front, turned 180 (EN / INT / MOSI / CS column -> front); rows from its pin columns forward ---
    ("U4", "KD_Sensors", "ams_OLGA-18_5.7x2.9mm_P0.7mm_TMF8829", TMF_C, 180),
    # rows in pin order (user 3 Dec): C8 (pin 14) outside C6 (pin 16, same column, nearer the end), C5 over pin 1
    ("C8", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 3.375, _RT), 90),           # VDDD 1V8 (pin 14)
    ("C6", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 1.125, _RT), 90),           # VDDV (pin 16)
    ("C5", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 1.125, _RT), 90),           # VDDC (pin 1)
    ("C9", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 2.125, _RB), 270),          # VIO (pin 9)
    ("C7", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 0.125, _RB), 270),          # VDD (pin 8)
    ("C10", "Capacitor_SMD", "C_0805_2012Metric", (_tx + 2.6, _RB), 270),          # 3V3 bulk
    # --- flow camera in the middle: supply pins +y (caps in the top row), SPI pins -y ---
    ("U5", "KD_Sensors", "PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB", PMW_C, ROT_PMW),
    # top row in pin order (VDD x -1.3, VDDIO -0.65, VREG 0): C11, C12, C13, C15, C14, all on y 7.3 (the 0805 C12 sets
    # the row: 2 mm from the camera); user 3 Dec: C12 / C13 swapped, the 100 nF C13 in line with VDDIO pin 3
    ("C11", "Capacitor_SMD", "C_0603_1608Metric", (_px - 6.275, _py + 7.3), 90),    # VDD 1V8 (pin 2)
    ("C12", "Capacitor_SMD", "C_0805_2012Metric", (_px - 3.775, _py + 7.3), 90),    # VDDIO bulk 10u
    ("C13", "Capacitor_SMD", "C_0603_1608Metric", (_px - 1.275, _py + 7.3), 90),    # VDDIO 100n (pin 3)
    ("C15", "Capacitor_SMD", "C_0603_1608Metric", (_px + 0.975, _py + 7.3), 90),    # VREG 100n (pin 4)
    ("C14", "Capacitor_SMD", "C_0603_1608Metric", (_px + 3.225, _py + 7.3), 90),     # VREG 4.7u
    # 1.8 V LDO at the rear above the barometer (user 3 Dec: swapped with SW1), caps in its row
    # LDO=mid (option, 7 Dec): the same row moved forward onto the top cap row (y 7.3), output cap C17 1 mm behind C11
    # (PMW3901 VDD), between the barometer and the flow camera: 1V8 runs from there to C11 and the ToF VDDD (C8)
    ("U6", "Package_TO_SOT_SMD", "SOT-23-5", (_LDO[0], _LDO[1]), 0),
    ("C16", "Capacitor_SMD", "C_0603_1608Metric", (_LDO[0] - 3.6, _LDO[1]), 90),
    ("C17", "Capacitor_SMD", "C_0603_1608Metric", (_LDO[0] + 3.6, _LDO[1]), 90),
    # --- BMP581 behind the IMU (user 3 Dec), C3 above (VDD), C18 below (VDDIO); BARO_CS pull-up at the Pico pin ---
    ("U3", "KD_Sensors", "Bosch_LGA-10_2x2mm_P0.5mm_BMP581", BMP_C, 0),
    ("C3", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0], BMP_C[1] + 4.1), 180),          # VDD (pin 10), +y side
    ("C18", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0], BMP_C[1] - 4.1), 180), # VDDIO (pin 1), -y side; turned by the air-wire check (C4 moved)
    # --- resistors (7 Dec schematic): each at the Pico pad of its GPIO, in the two rows under the pad rows
    # (y +-11.6, 2.54 mm pitch = 1.08 mm courtyard gaps), turned along the row; x = the pad's x ---
    # +y row (pads 21-40): pad 21 at x 21.63, pad k at 21.63 - 2.54 (k - 21)
    ("R3", "Resistor_SMD", "R_0603_1608Metric", (PAD_X(21), _RY), 90),            # DSHOT1 series, GP16 (pad 21)
    # PI_INT: pull-up R12 at GP19 (pad 25), 1k series R13 at pad 30 (RUN, no resistor), right under J1.6 (x -1):
    # PI_INT_MCU runs along the row, PI_INT is a short drop to J1.6 (pad 24 would put R12 0.5 mm from the J1 bump edge)
    ("R12", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(25, 26), _RY), 270),      # PI_INT pull-up, GP19 (pad 25)
    ("R9", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(26, 26), _RY), 270),       # TOF_CS pull-up, GP20 (pad 26)
    ("R1", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(27, 26), _RY), 270),       # BARO_CS pull-up, GP21 (pad 27)
    ("R13", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(30, 31), _RY), 90),       # PI_INT 1k series -> J1.6
    ("R11", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(31, 31), _RY), 270),      # FLOW_CS pull-up, GP26 (pad 31)
    ("R6", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(32, 31), _RY), 90),        # DSHOT4 series, GP27 (pad 32)
    # -y row (pads 1-20): pad 1 at x -26.63, pad k at -26.63 + 2.54 (k - 1)
    ("R5", "Resistor_SMD", "R_0603_1608Metric", (PAD_X(4), -9.7), 270),          # DSHOT3 series, GP2 (pad 4); 1.9 mm
                                                                                  # in from the row: 0.6 mm from the rear ear's edge at y -11.6
    # R7 + R8 a pair in the bottom row like the top row's groups (user 7 Dec); R8 at pad 12 (no Pico line: polled INT)
    # leaves the band under the ToF's bottom cap row to the U4 name
    ("R7", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(11, 11.5), _RY2), 270),    # SENS_EN pull-down, GP8 (pad 11)
    ("R8", "Resistor_SMD", "R_0603_1608Metric", (ROW_X(12, 11.5), _RY2), 90),     # TOF_INT pull-up
    ("R4", "Resistor_SMD", "R_0603_1608Metric", (PAD_X(20), _RY2), 270),          # DSHOT2 series, GP15 (pad 20)
]


# Resistors parked outside the outline (user 3 Dec): sensors and capacitors are placed first, the resistors (less
# critical) come back afterwards. A row 4 mm below the board's -y edge, 3.6 mm pitch; empty PARKED = all placed.
PARKED = []                                         # all resistors placed (user 3 Dec)


def park_xy(ref):
    return (-18.0 + 3.6 * PARKED.index(ref), -25.0)


def place_bottom(board, ref, lib, fpn, xy, rot):
    if ref in PARKED:
        xy, rot = park_xy(ref), 0
    fp = G.load_fp(lib, fpn)
    fp.SetReference(ref)
    fp.SetValue(D.parts()[ref][1])
    board.Add(fp)
    fp.Flip(fp.GetPosition(), True)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(VS(*xy))
    fp.Reference().SetLayer(pcbnew.B_Fab)
    fp.Value().SetVisible(False)
    assert all(p.IsOnLayer(pcbnew.B_Cu) for p in fp.Pads()), ref
    return fp


def build():
    os.makedirs(BUILD, exist_ok=True)
    G.write_project(os.path.join(PRJ, f"{D.PROJECT}.kicad_pro"), tuple(sorted(D.POWER_NETS - {"GND"})))
    _pro = os.path.join(PRJ, f"{D.PROJECT}.kicad_pro")      # this board (user 7 Dec): silk text minimum 0.5 mm, for
    import json                                           # the agreed 0.5 mm capacitor values (SILK["cap"])
    _js = json.load(open(_pro))
    _js["board"]["design_settings"]["rules"]["min_text_height"] = SILK["cap"][0]
    json.dump(_js, open(_pro, "w"), indent=2)
    board = G.new_board(PCB, "1S Pico 2 W drone - flight controller v02", FC["thickness"],
                        "Pico 2 W + BMI088 + BMP581 + TMF8829 ToF + PMW3901 flow; v01 outline and J1 / J2", layers=4)
    tb = board.GetTitleBlock()
    tb.SetRevision(D.REVISION)
    tb.SetDate(D.DATE)
    G.poly(board, [VS(x, y) for x, y in G.fc_outline_pts()], pcbnew.Edge_Cuts, 0.1)
    for n, (hx, hy) in enumerate(FC["holes"], 1):
        fp = G.load_fp("MountingHole", "MountingHole_2.2mm_M2")
        fp.SetReference(f"H{n}")
        fp.SetValue("M2x20 bolt + 7 mm spacer to frame")
        fp.SetPosition(VS(hx, hy))
        fp.Reference().SetLayer(pcbnew.F_Fab)
        board.Add(fp)
    # U1 Pico 2 W on top, micro-USB to the rear, antenna over the notch (v01)
    pcx, pcy = FC["pico_c"]
    u1 = G.load_fp("KD_Modules", "RPi_Pico_2_W_SMD_Castellated_EdgeOnly")   # edge-only, as v01 (user 7 Dec)
    u1.SetReference("U1")
    u1.SetValue("Pico 2 W")
    u1.SetPosition(VS(pcx, pcy))
    u1.SetOrientationDegrees(90)
    board.Add(u1)
    # J1 / J2 board-to-board on top (v01 rows and holes)
    for ref, sy in (("J1", 1), ("J2", -1)):
        fp = G.place_b2b(board, "Connector_PinHeader_2.00mm", "PinHeader_1x10_P2.00mm_Vertical", ref,
                         "62001011121", sy, bottom=False)
        for p in fp.Pads():
            p.SetDrillSize(pcbnew.VECTOR2I(mm(G.B2B["male_hole"]), mm(G.B2B["male_hole"])))
        fp.Value().SetVisible(False)
        fp.Reference().SetLayer(pcbnew.F_Fab)
        for p in fp.Pads():          # frame GND pins: solid to the pours (7 Dec: spokes cut by the bump edge, starved)
            if p.GetNetname() == "GND" or p.GetNumber() in ("1", "2"):
                p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for ref, lib, fpn, xy, rot in BOTTOM:
        place_bottom(board, ref, lib, fpn, xy, rot)
    # SW1 BOOTSEL removed (user 7 Dec, as v01): BOOTSEL / SWD on the Pico's own button and pads; its rear -y corner is free
    add_models(board)
    silk(board)
    electrical(board)
    return G.finish(board, PCB, D.PROJECT, prune_vias=os.environ.get("PRUNE", "0") == "1")   # 7 Dec: off (it judged islands on F / B only and
    # removed the vias feeding the In2 pour)


# ---- silkscreen (PLACEMENT_GUIDELINES section 5, as FC v01: user 7 Dec; replaces the 4 Dec "Compact" table) ----------
# One size per category (height, stroke mm, rule 31), never shrunk; a label that does not fit is reported for review.
SILK = {"value": (0.7, 0.15), "pin": (0.7, 0.15), "ic": (1.0, 0.15), "connector": (1.0, 0.15),
        "block": (1.2, 0.2), "board": (3.0, 0.5),
        # agreed for this board (user 7 Dec): capacitor (and L1, in the C2 / C4 row) values smaller, so they keep the
        # rule-27 spot like the resistors (vertical part: vertical value on its left) in the 0.7 mm-gap cap rows:
        # 1.0 mm between silk boxes - 0.1 + 0.1 clearance = 0.8 mm >= 1.2 x 0.5 + 0.15 stroke (fab minimum stroke kept)
        "cap": (0.5, 0.15)}
SILK_BOX = (0.05, 0.1)          # silk box round the pads: offset from the pad edges, line (rule 27)
BOARD_TITLE = f"DRONE 1S FC V{D.REVISION.replace('.', '') if hasattr(D, 'REVISION') else '02'}"
IC_NAMES = {"U2": "U2 BMI088", "U3": "U3 BMP581", "U4": "U4 TMF8829", "U5": "U5 PMW3901", "U6": "U6 TLV70218"}   # U5: "/PAW3903" dropped, 1.0 mm (rule 31) leaves no spot for the long name (user 7 Dec: guideline sizes)


def _boxed(fp):
    """Parts that get a silk box round their pads (rule 27): the passives and the sensor / LDO ICs (not the Pico)."""
    r = fp.GetReference()
    return bool(re.match(r"[RCL]\d+$", r)) or r in IC_NAMES


def silk_boxes(board):
    """Silk box SILK_BOX[0] outside each boxed part's pads on its own side (bottom parts: B.SilkS), replacing the
    stock body marks. Returns {ref: outer box (KiCad mm)} for the passives: their values are placed from it."""
    off, w = SILK_BOX
    out = {}
    for fp in board.GetFootprints():
        if not _boxed(fp):
            continue
        lay = pcbnew.B_SilkS if fp.IsFlipped() else pcbnew.F_SilkS
        for it in [it for it in fp.GraphicalItems() if it.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)
                   and it.GetClass() != "PCB_TEXT"]:
            fp.Remove(it)                             # stock body marks / outline
        bs = [p.GetBoundingBox() for p in fp.Pads()]
        x0 = pcbnew.ToMM(min(b.GetLeft() for b in bs)) - off - w / 2
        y0 = pcbnew.ToMM(min(b.GetTop() for b in bs)) - off - w / 2
        x1 = pcbnew.ToMM(max(b.GetRight() for b in bs)) + off + w / 2
        y1 = pcbnew.ToMM(max(b.GetBottom() for b in bs)) + off + w / 2
        sh = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_RECT)
        sh.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
        sh.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        sh.SetLayer(lay)
        sh.SetWidth(mm(w))
        fp.Add(sh)
        if fp.GetReference()[0] in "RCL":
            out[fp.GetReference()] = (x0 - w / 2, y0 - w / 2, x1 + w / 2, y1 + w / 2)
    return out


def silk(board):
    """Hand-assembly silkscreen: values beside their silk boxes, IC names, BOOT, connector names, board title and the
    front arrow; reference designators on Fab at the same spots (assembly PDFs)."""
    labels = {"U1": "", "H1": "", "H2": "", "H3": "", "H4": "", "J1": "J1 FRAME J5", "J2": "J2 FRAME J6"}
    labels.update(IC_NAMES)
    anchor = silk_boxes(board)
    prefer = {}
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if r in anchor:
            vert = round(fp.GetOrientationDegrees()) % 180 == 90
            # value on the part's top side in its own frame; a vertical part's value on its left as READ: on the bottom
            # (mirrored, seen from below) that is +x in board coordinates
            prefer[r] = (("right" if fp.IsFlipped() else "left"), 90, SILK["value"][0]) if vert else ("up", 0, SILK["value"][0])
    # bottom: the free band along the -y edge (y -9 .. -13.1) is ~22 mm long either side of R9; the full bold title
    # needs ~28 mm at the board size, so it falls back to the short form at the same size (sizes are never shrunk)
    # capacitors and L1: the same rule-27 spot at the smaller "cap" size (user 7 Dec; replaces the 4 Dec horizontal
    # row exception)
    for r, (side, ang, _sz) in list(prefer.items()):
        if r[0] == "C" or r == "L1":
            prefer[r] = (side, ang, SILK["cap"][0])
    # U4: its name below its bottom cap row (nearest free spot was beside the flow camera, ambiguous)
    bb = [board.FindFootprintByReference(r).GetBoundingBox(False, False) for r in ("U4", "C9", "C7", "C10")]
    anchor["U4"] = (pcbnew.ToMM(min(b.GetLeft() for b in bb)), pcbnew.ToMM(min(b.GetTop() for b in bb)),
                    pcbnew.ToMM(max(b.GetRight() for b in bb)), pcbnew.ToMM(max(b.GetBottom() for b in bb)) + 1.25)   # under the row's values
    prefer["U4"] = ("down", 0, SILK["ic"][0])
    # U3: below C18 (the rear strip beside it carries the board title); U5: below the camera
    bb = [board.FindFootprintByReference(r).GetBoundingBox(False, False) for r in ("U3", "C18", "C3")]
    anchor["U3"] = (pcbnew.ToMM(min(b.GetLeft() for b in bb)), pcbnew.ToMM(min(b.GetTop() for b in bb)),
                    pcbnew.ToMM(max(b.GetRight() for b in bb)), pcbnew.ToMM(max(b.GetBottom() for b in bb)))
    prefer["U3"] = ("down", 0, SILK["ic"][0])
    prefer["U5"] = ("down", 0, SILK["ic"][0])
    # as FC v01 (gen_pcb.FC_SILK, review decisions 18 / 19): power pins named at J1 / J2 on the top, FRONT arrow and
    # TOP / BOTTOM on both sides, the board title on the bottom only (the top has no 3.0 mm spot beside J1 / J2 names);
    # (text, side, scad x candidates, y candidates, size, bold, angle): nearest free spot, placed after the values
    pin = SILK["pin"][0]
    pad_labels = [("J1", 1, "GND", "F", pin), ("J1", 2, "GND", "F", pin), ("J2", 1, "GND", "F", pin),
                  ("J2", 2, "GND", "F", pin), ("J2", 5, "VSYS", "F", pin)]      # J2.5 + J2.6 = VSYS: one name
    blk, brd = SILK["block"][0], SILK["board"][0]
    late = [("FRONT >", "F", [18.5, 18.5, 22.0, 22.0], [-12.6, 12.6, -13.5, 13.5], blk, True, 0),
            ("TOP", "F", [-15.0, 15.0, -15.0, 15.0, -12.0, 12.0, -21.0, 21.0, -24.0],
             [12.9, 12.9, -12.9, -12.9, 13.6, 13.6, 12.6, 12.6, 0.0], blk, True, 0),
            # rear strip behind the barometer (the old LDO / SW1 corners are free): title vertical, as v01
            ((BOARD_TITLE.replace("DRONE ", ""), "FC V02"), "B", [-25.6, -25.6, -25.6, -25.4], [3.0, 2.0, 4.0, 3.0], brd, True, 90),
            ("< FRONT", "B", [17.5, 17.5, 16.0, 13.0, 13.0], [-10.0, 10.0, 0.0, -9.5, 9.5], blk, True, 0),
            # BOTTOM horizontal in the freed rear -y corner (old SW1), beside R5 (v01 had it vertical: no spot here)
            ("BOTTOM", "B", [-24.0, -23.5, -24.0], [-8.5, -8.5, -9.0], blk, True, 0)]
    record = {}
    failed = G.silk_pass(board, G.fc_outline_pts(), labels=labels, dnp=getattr(D, "DNP", ()), pad_labels=pad_labels,
                         late=late, prefer=prefer, anchor=anchor, record=record, ink_box=True,
                         horizontal=set(IC_NAMES) | {"J1", "J2"},
                         fixed_sizes={k: SILK[k][0] for k in ("value", "ic", "connector", "pin")},
                         no_pin1={"SW1", "U1"} | {fp.GetReference() for fp in board.GetFootprints()
                                                  if len(list(fp.Pads())) == 2})
    # strokes per category (silk_pass draws max(0.15, 0.15 x h)); bold titles keep their category stroke too
    def cat(t, txt):
        if txt in (BOARD_TITLE, BOARD_TITLE.replace("DRONE ", ""), "FC V02"):
            return "board"
        if txt in ("< FRONT", "FRONT >", "TOP", "BOTTOM"):   # board notes (block-title size)
            return "block"
        if txt in ("GND", "VSYS"):
            return "pin"
        if t.GetTextSize().y < mm(0.6):
            return "cap"
        if txt in IC_NAMES.values():
            return "ic"
        if txt in ("J1 FRAME J5", "J2 FRAME J6"):
            return "connector"
        return "value"
    sizes = {}
    for t in board.Drawings():
        if t.GetClass() == "PCB_TEXT" and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            k = cat(t, t.GetText())
            t.SetTextThickness(mm(SILK[k][1]))
            sizes.setdefault(k, set()).add((round(pcbnew.ToMM(t.GetTextSize().y), 2), SILK[k][1]))
    off = []
    for ref, (side, ang, _s) in prefer.items():
        t = record.get(ref)
        if t is None or round(t.GetTextAngleDegrees()) % 180 != ang % 180:
            off.append(ref)
    # designators on Fab at the label spots (hand assembly: values on the silkscreen)
    for ref, t in record.items():
        fp = board.FindFootprintByReference(ref)
        f = fp.Reference()
        f.SetVisible(True)
        f.SetTextSize(t.GetTextSize())
        f.SetTextThickness(t.GetTextThickness())
        f.SetTextAngleDegrees(t.GetTextAngleDegrees())
        f.SetMirrored(t.IsMirrored())
        f.SetPosition(t.GetPosition())
        f.SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)
    print(f"  silk: sizes {dict(sorted((k, sorted(v)) for k, v in sizes.items()))}")
    print(f"  silk: not placed cleanly: {failed or 'none'}; values off their rule spot: {sorted(off) or 'none'}")
    return failed


# 3D models for the parts without a stock KiCad model (Libraries/tools/gen_3d.py, render only); the stock ones
# (passives, SOT-23-5, B3U, 2.00 mm headers) come from the footprints (tools/fetch_kicad_3dmodels.sh installs them).
MODELS = {"U1": "RPi_Pico_2_W", "U2": "BMI088_LGA-16", "U3": "BMP581_LGA-10", "U4": "TMF8829_OLGA-18",
          "U5": "PMW3901MB_COB-28_LN03"}


def add_models(board):
    for fp in board.GetFootprints():
        if fp.GetReference() in MODELS:
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = "${KIPRJMOD}/../../Libraries/3dmodels/KD_3D.3dshapes/" + MODELS[fp.GetReference()] + ".wrl"
            fp.Models().clear()
            fp.Models().push_back(m)


# routing steps already done by router.py and checked (tools/<file>, copied from build/fc2_routes.json): fixed copper
FROZEN = [f for f in ("routes_fc2_spi.json", "routes_fc2_dshot.json", "routes_fc2_ctrl.json") if os.path.exists(os.path.join(HERE, f))]


PLANES = ("GND",)               # stack-up (user 3 Dec): F / In2 / B = 3 routing layers, In1 = the one GND plane; 3V3 routed
G.GEOM_IN2 = True                # router.py (from Pico2W_TestBoard) routes F / In2 / B


def zones(board):
    """Solid GND plane on In1 (the only plane); GND pour round the tracks on the three routing layers F / In2 / B."""
    full = [VS(x, y) for x, y in G.fc_outline_pts()]
    for net, layer, clr in (("GND", pcbnew.F_Cu, 0.25), ("GND", pcbnew.In1_Cu, 0.3), ("GND", pcbnew.In2_Cu, 0.25),
                            ("GND", pcbnew.B_Cu, 0.25)):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(board.FindNet(net))
        z.SetLocalClearance(mm(clr))
        z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.3))
        z.SetThermalReliefSpokeWidth(mm(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for p in full:
            ol.Append(p)
        board.Add(z)


# 3V3 on In2 (user 3 Dec), split into a star at the Pico 3V3 via (-17.6, 7.3) (user 7 Dec: the ToF's ~117 mA ranging
# pulses must not share copper with the IMU feed). Two strip polygons over the In2 GND pour (priority 1), touching only
# at that via:
#   V3_STRIP  trunk: from the via along +y (y 5.2-7.6) to the ToF and down the notch side to its bottom row; also the
#             LDO input via (-16.025, 5.3) and the camera VDDIO via (-2.5, 5.4). Notch-side branch x 12.2 .. 13.6 (1.4 mm,
#             was 2.0): room for the ToF signal vias at x 11.6 (7 Dec). Starts at the via (no stub to the rear,
#             which also ended 0.4 mm from the edge).
#   V3_IMU    IMU feed to the L1 input via (-14.8, -6.6) only (L1 + C4 / C2 then make 3V3_SENS): a 1.0 mm column at
#             x -17.6 .. -16.6 below the trunk, clear of the LDO input via, then across to the L1 via. Joined to the star
#             via by a 0.5 mm In2 track round the trunk's rear end (routes_fc2.py; zones may not overlap). Kept off the B
#             3V3_SENS copper (In2 is the layer next to B: unfiltered 3V3 under the filtered rail would bypass L1); it
#             crosses the y -5.47 3V3_SENS track only, at right angles.
# Fill keeps the edge clearance itself; foreign vias get their own clearance holes.
V3_STRIP = [(-18.0, 7.6), (13.45, 7.6), (13.45, -5.8), (8.0, -5.8), (8.0, -3.8), (12.2, -3.8), (12.2, 5.2), (-17.0, 5.2), (-17.0, 6.6), (-18.0, 6.6)]
V3_IMU = [(-17.6, 4.6), (-16.6, 4.6), (-16.6, -5.8), (-14.0, -5.8), (-14.0, -7.4), (-17.6, -7.4)]


def v3_strip(board):
    for poly in (V3_STRIP, V3_IMU):
        z = pcbnew.ZONE(board)
        z.SetLayer(pcbnew.In2_Cu)
        z.SetNet(board.FindNet("3V3"))
        z.SetAssignedPriority(1)
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for p in poly:
            ol.Append(VS(*p))
        board.Add(z)


def _grown(pts_kicad, d):
    sp = pcbnew.SHAPE_POLY_SET()
    sp.NewOutline()
    for x, y in pts_kicad:
        sp.Append(mm(x), mm(y))
    sp.Inflate(mm(d), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, mm(0.01))
    o = sp.Outline(0)
    return [(pcbnew.ToMM(o.CPoint(i).x), pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]


def stitch_avoid(board):
    """Polygons (KiCad mm) no stitching-via centre may enter: the In2 3V3 strips grown by via radius + 0.3, the Pico
    test pads grown by via radius + 0.15."""
    out = [_grown([G.to_kicad(x, y) for x, y in poly], 0.6) for poly in (V3_STRIP, V3_IMU)]
    out += [_grown(k["pts"], 0.45) for k in pico_test_pads(board, 0.0)]
    return out


def router_areas():
    """The In2 3V3 strips as router copper areas (router.py "areas"): obstacles for every other net (7 Dec: the first
    SPI run cut the IMU feed in two)."""
    return [{"net": "3V3", "layer": "I", "pts": [list(G.to_kicad(x, y)) for x, y in poly]} for poly in (V3_STRIP, V3_IMU)]


def pico_test_pads(board, grow=0.25):
    """F keep-outs for the router: the Pico 2 W's bare underside test pads (TP1-TP6, SWD; drawn on U1's F.Fab) sit on
    the board's F mask, so no F track under them (7 Dec: the first SPI run crossed TP1, TP4-6 and SWD)."""
    out = []
    u1 = board.FindFootprintByReference("U1")
    for g in u1.GraphicalItems():
        if g.GetLayer() != pcbnew.F_Fab or g.GetClass() == "PCB_TEXT":
            continue
        bb = g.GetBoundingBox()
        x0, y0, x1, y1 = (pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        if x1 - x0 < 3 and y1 - y0 < 3:
            x0, y0, x1, y1 = x0 - grow, y0 - grow, x1 + grow, y1 + grow
            out.append({"pts": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "layers": ["F"]})
    return out


def add_via_keepouts(board, path):
    """No router via inside a part courtyard (layout_check 'vias under parts'; 7 Dec: one SPI0_MISO via under the
    BMI088): router.py reads "via_keepouts" [x0, y0, x1, y1] KiCad mm and grows them by the via radius, so shrink by it
    to match the check (via centre outside the courtyard)."""
    import json
    js = json.load(open(path))
    js["via_keepouts"] = [[x0 + 0.3, y0 + 0.3, x1 - 0.3, y1 - 0.3] for x0, y0, x1, y1 in courtyards(board)]
    json.dump(js, open(path, "w"))


def courtyards(board):
    out = []
    for fp in board.GetFootprints():
        if fp.GetReference() in ("U1", "J1", "J2") or fp.GetReference().startswith("H"):
            continue
        fp.BuildCourtyardCaches()
        r = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
        out.append((pcbnew.ToMM(r.GetLeft()), pcbnew.ToMM(r.GetTop()), pcbnew.ToMM(r.GetRight()), pcbnew.ToMM(r.GetBottom())))
    return out


def electrical(board):
    if not ({"geom", "finish", "inc"} & set(sys.argv)):
        return
    nets = D.build_nets()
    G.assign_nets(board, nets)
    import routes_fc2 as R
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}
    for net, layer, w, pts in R.TRACKS:
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(VS(*a)); t.SetEnd(VS(*b)); t.SetWidth(mm(w)); t.SetLayer(lay[layer])
            t.SetNet(board.FindNet(net))
            board.Add(t)
    for net, x, y, d, drill in R.VIAS:
        G._add_via(board, net, *G.to_kicad(x, y), d, drill)
    print(f"  hand escapes: {len(R.TRACKS)} tracks, {len(R.VIAS)} vias")
    v3_strip(board)                           # 3V3 trunk on In2 (drawn with the hand copper)
    # plane nets: a via beside every SMD pad (Bosch pads already escaped by hand are skipped)
    skip = {(r, p) for r in ("U2", "U3") for n_, conns in nets.items() for (rr, p) in conns if rr == r}
    skip |= getattr(R, "SERVED", set())               # GND pads already given a hand via
    tps = [(k["pts"][0][0], k["pts"][0][1], k["pts"][2][0], k["pts"][2][1]) for k in pico_test_pads(board, 0.15)]
    nv, failed = G.plane_fanout(board, nets=PLANES, skip=skip, keepout=courtyards(board) + tps)
    print(f"  plane fan-out: {nv} vias, failed {failed}")
    # frozen router steps (committed, so a later step does not re-route them: router.py is not reproducible), in order;
    # after the fan-out, so its GND vias land where the router saw them
    for f in FROZEN:
        G.import_routes(board, os.path.join(HERE, f))
        print(f"  frozen routes: {f}")
    bad = [f"{t.GetNetname()} ({pcbnew.ToMM(t.GetPosition().x) - 150:.2f}, {100 - pcbnew.ToMM(t.GetPosition().y):.2f})"
           for t in board.GetTracks() if t.GetClass() == "PCB_VIA"
           for x0, y0, x1, y1 in tps
           if x0 - 0.3 < pcbnew.ToMM(t.GetPosition().x) < x1 + 0.3 and y0 - 0.3 < pcbnew.ToMM(t.GetPosition().y) < y1 + 0.3]
    print(f"  vias on Pico test pads (0.15 mm margin): {bad or 'none'}")
    if "inc" in sys.argv:                     # incremental: the stored routes become fixed copper, route the misses
        G.import_routes(board, ROUTES)
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM.replace("fc2_", "fc2inc_"), power=D.POWER_NETS, planes=PLANES, grid=0.1,
                      diag=0.0, widths={"signal": 0.2}, extra={"1V8": {"width": 0.25}, "3V3": {"width": 0.3}})
        return
    if "geom" in sys.argv:
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM, power=D.POWER_NETS, planes=PLANES, grid=0.1, diag=0.0, areas=router_areas(), keepouts=pico_test_pads(board),
                      widths={"signal": 0.2},        # 0.65 / 0.7 mm-pitch ToF + flow pads (as the frame QFNs)
                      extra={"1V8": {"width": 0.25},   # < 110 mA; 0.4 cannot enter the TMF8829 VDDD pad
                             "3V3": {"width": 0.3},    # routed now (no 3V3 plane): ToF ~117 mA peaks; 0.35 mm pads
                             "VSYS": {"width": 0.5}})  # frame -> Pico VSYS: Pico 2 W + WiFi peaks ~0.3 A (ROUTING 1.1)
        add_via_keepouts(board, GEOM)
    if "finish" in sys.argv:
        if not FROZEN:                        # routed in frozen steps since 7 Dec (loaded above); else the last router run
            G.import_routes(board, ROUTES)
        # stitching (7 Dec): not in the B parts' courtyards (vias under parts), not on the Pico test pads, not in the In2
        # 3V3 strips (a via's clearance hole would cut the 1.0 mm IMU feed)
        bottom = {r for r, *_ in BOTTOM}
        print(f"  GND stitching vias: {G.stitch_vias(board, avoid=stitch_avoid(board), off_parts=bottom)}")
        zones(board)


if __name__ == "__main__":
    c = build()
    print("DRC", c)
