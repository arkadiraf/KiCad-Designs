#!/usr/bin/python3
"""Pico 2 W test board PCB (KiCad 10 Python: `bash k10.sh python3 gen_pcb.py <stage>`).

    gen_pcb.py place     outline, holes, every footprint placed + nets, rule areas, silkscreen, DRC (placement check)
    gen_pcb.py geom      place + power copper (zones, hand stubs, plane vias) -> ../build/tb_geometry.json (router.py)
    gen_pcb.py finish    place + power copper + routes.json (frozen router output) + planes / pours, DRC

Layout (user 2026-12-01): a rectangular main body (96 x 64 mm, 4 x M3) with every component on TOP and only the
18650 holder on the bottom; the USB-C on a tab at the left and the ESC + motor on an arm at the right, both on the
board's centre line (y = 0).

Board coordinates: x right, y UP, origin = centre of the main body (KiCad = (150 + x, 100 - y)), the convention of
Drone_1S_Pico2W, whose gen_pcb.py helpers (footprint loading, plane fan-out, router I/O, pours, silkscreen pass, DRC)
are imported, not copied.

Reuse of the frame's tuned blocks: the frame's charger, Pico-switch and boost blocks are BOTTOM layouts. Mirroring a
bottom layout across a horizontal line gives a valid TOP layout (same pad geometry, mirrored in y), so they are copied
as (x + dx, dy - y) with each part's top rotation found by matching its pads (mirror_rot), and their copper areas are
mirrored the same way. The ESC block (switch, shunt, current sense) was drawn here first as a bottom layout under the
frame-style arm and is mirrored to the top in the same way; with the ESC module on top its seat nets mirror too.

Stackup (4 layers, 1.6 mm, as the frame: OSH Park 4-layer, 1 oz outer / 0.5 oz inner):
  L1 F.Cu   all parts; signals; GND pour + solid power zones (charger, boost, ESC)
  L2 In1    GND plane
  L3 In2    BAT plane
  L4 B.Cu   18650 holder; GND pour
"""
import importlib.util
import json
import math
import re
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
dp.GEOM_IN2 = True          # In2 is a routing layer (user 2 Dec): BAT copper only where needed, signals on the rest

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
BODY = dict(x0=-60.0, x1=60.0, y0=-35.0, y1=35.0, r=3.0)   # 120 x 70 (user 2026-12-01)
TAB = dict(x0=-68.0, half_w=11.5, r=2.0, rf=4.0) # USB-C + switch tab, left, centred (frame FRAME_USB_TAB: half_w 11.5,
                                                 # outer corners 2, concave fillets 4); J1 / SW1 at the frame's offsets
THICKNESS, LAYERS = 1.6, 4
# ESC arm on the centre line, a copy of the frame's arm (resonance test, user 2026-12-01): the frame's FL arm outline
# from its DXF for r >= 43.5 mm (where the arm leaves the centre plate: 15.2 mm wide, widening to 18 mm at the motor,
# 9 mm round end at r 79), with our body edge (x = 50) standing for the plate edge. Same 1.6 mm prototype thickness.
# Frame radius r -> board x = r + ARM_OFF; the ESC seat, motor and switch keep the frame's radial positions.
ARM_Y, ARM_ROOT_R = 0.0, 43.5
ARM_OFF = BODY["x1"] - ARM_ROOT_R                  # 16.5: body edge = the frame's plate edge
ESC_IN_X, ESC_OUT_X = 38.28 + ARM_OFF, 55.72 + ARM_OFF          # 44.78 / 62.22 (frame r 38.28 / 55.72)
ESC_C_X, MOTOR_X = 47.0 + ARM_OFF, 70.0 + ARM_OFF               # 53.50 / 76.50 (frame r 47 / 70)
# across the arm (frame DXF), frame pad order 1-4 (inner) and 5-7 (outer) for an ESC hanging UNDER the arm. The ESC
# sits on TOP here (user 2026-12-01), mirrored, so the seat's net order is mirrored across the arm: pad n at -t.
ESC_IN_T, ESC_OUT_T = (-3.81, -1.27, 1.27, 3.81), (-2.54, 0.0, 2.54)
ESC_TOP = True
ESC_PAD, ESC_DRILL = 1.7, 1.0
SCAD = dict(esc_l=16.2, esc_w=11.0, motor_bell_d=15.76, prop_d=63.5, motor_m2=3.182)
HOLDER = (-4.5, 0.0)                             # 18650 holder (bottom) on the centre line, + contact at +x; 5 mm toward
                                                 # the USB (pegs miss the shunt; the frame's D+/D- crossover on B.Cu
                                                 # stays clear of the - contact)
M3 = [(-56.0, -31.0), (56.0, -31.0), (-56.0, 31.0), (56.0, 31.0)]   # 4 x M3 in the main body corners
# Pico 2 W standing on its long axis: USB at the bottom edge (lip ~1 mm past it), pins 1-20 facing the sensors and the
# deck (+x), antenna end up. With the USB at the left edge the module would fill the top-left corner hole.
PICO_C, PICO_ROT = (-16.4, -8.0), 180
ANT_KEEPOUT = (-23.4, 8.7, -9.4, 21.0)         # Pico 2 W antenna end: no copper on any layer (x0, y0, x1, y1);
                                                # 2.5 mm past the module's end toward the board top (user 1 Dec)
DECK_C = (26.5, -23.8)                           # Flow deck centre; rows 22 mm apart along y, pin 1 at +y (front);
                                                # headers 0.7 mm from the bottom edge (user 1 Dec)


def frame_arm():
    """The frame's FL arm outline beyond ARM_ROOT_R, as (x, y) here (x = r + ARM_OFF, y = across), from the root's
    -y side round the tip to the +y side."""
    import dxf_import
    from design import MOTORS
    outline, _h = dxf_import.load()
    mx, my = MOTORS[0]
    L = math.hypot(mx, my)
    u, p = (mx / L, my / L), (-my / L, mx / L)
    pts = [(x * u[0] + y * u[1], x * p[0] + y * p[1]) for x, y in outline]
    n = len(pts)
    arm = [i for i, (r, t) in enumerate(pts) if r >= ARM_ROOT_R and abs(t) < 12.0]
    assert arm, "frame arm not found"
    # the arm points form one run along the outline (possibly wrapping); rotate so the run is contiguous
    s0 = next(i for i in arm if (i - 1) % n not in arm)
    run = [pts[(s0 + k) % n] for k in range(len(arm))]
    assert all(r >= ARM_ROOT_R for r, _t in run)

    def cross(a, b):                                  # the outline edge crossing r = ARM_ROOT_R
        (r1, t1), (r2, t2) = a, b
        return ARM_ROOT_R, t1 + (t2 - t1) * (ARM_ROOT_R - r1) / (r2 - r1)
    run = [cross(pts[(s0 - 1) % n], run[0])] + run + [cross(run[-1], pts[(s0 + len(arm)) % n])]
    if run[0][1] > run[-1][1]:
        run = run[::-1]
    return [(r + ARM_OFF, t) for r, t in run]


ARM_FILLET_R = 4.0          # concave fillets where the arm meets the body (frame DXF uses 4 mm concave fillets)


def arm_with_fillets(R=ARM_FILLET_R, n=10):
    """frame_arm() with a concave fillet of radius R on each side of its root: an arc tangent to the body edge (x = x1)
    and to the arm edge (its straight run from the root to the motor), replacing the sharp corners. Returned from the body
    edge below the arm, round the arm tip, back to the body edge above it."""
    x1 = BODY["x1"]
    arm = frame_arm()                                 # from the root's -y side round the tip to the +y side
    arcs, tangent_x = {}, []
    for side in (-1, 1):                              # -1: lower edge, +1: upper edge
        near = sorted((x, y) for x, y in arm if x1 <= x <= MOTOR_X and (y > 0) == (side > 0))   # straight run
        (xa, ya), (xb, yb) = near[0], near[-1]
        m = (yb - ya) / (xb - xa)                     # arm edge y = y0 + m (x - x1)
        y0 = ya - m * (xa - x1)
        # side-normalised: t = side * y, so the arm edge is t = t0 + ms (x - x1) and the outside is t > edge
        ms, t0, q = m * side, y0 * side, math.hypot(1.0, m)
        cx, tc = x1 + R, t0 + ms * R + R * q          # centre: R from the body edge and from the arm edge
        tx, tt = cx + R * ms / q, tc - R / q          # tangent point on the arm edge
        a0, a1 = math.pi, math.atan2(tt - tc, tx - cx) + 2 * math.pi
        arcs[side] = [(cx + R * math.cos(a0 + (a1 - a0) * k / n), side * (tc + R * math.sin(a0 + (a1 - a0) * k / n)))
                      for k in range(n + 1)]          # body edge -> arm edge
        tangent_x.append(tx)
    keep = [(x, y) for x, y in arm if x > max(tangent_x) + 1e-6]
    return arcs[-1] + keep + arcs[1][::-1]


def outline_pts():
    """Main body (rounded rectangle) + USB-C tab (left) + the frame's arm (right), y up, CCW."""
    b, r, n = BODY, BODY["r"], 8
    t = TAB

    def arc(cx, cy, rad, a0, a1, m=n):
        return [(cx + rad * math.cos(math.radians(a0 + (a1 - a0) * k / m)),
                 cy + rad * math.sin(math.radians(a0 + (a1 - a0) * k / m))) for k in range(m + 1)]
    pts = arc(b["x0"] + r, b["y0"] + r, r, 180, 270)                 # bottom-left
    pts += arc(b["x1"] - r, b["y0"] + r, r, 270, 360)                # bottom-right
    pts += arm_with_fillets()
    pts += arc(b["x1"] - r, b["y1"] - r, r, 0, 90)                   # top-right
    pts += arc(b["x0"] + r, b["y1"] - r, r, 90, 180)                 # top-left
    hw, rf = t["half_w"], t["rf"]                                    # tab with concave fillets into the body edge
    pts += arc(b["x0"] - rf, hw + rf, rf, 0, -90)
    pts += arc(t["x0"] + t["r"], hw - t["r"], t["r"], 90, 180)
    pts += arc(t["x0"] + t["r"], -hw + t["r"], t["r"], 180, 270)
    pts += arc(b["x0"] - rf, -hw - rf, rf, 90, 0)
    return pts


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------
# Frame blocks mirrored onto the top: frame (x, y) -> (x + dx, dy - y)
USB_M = (-18.0, 0.0)        # USB-C + slide switch: frame J10 / SW1 at y -4.9 / +5.0 on its centred tab -> +4.9 / -5.0
CHG_M = (-11.0, -18.0)      # charger core, moved down into the clear lower-left area (user 2026-12-01): U1 at (-46, -18);
                            # the strip from J1 to the holder's GND island stays free for a direct F.Cu GND path
# Final placement of the frame-block parts (user 2026-12-01, AGENTS.md 5b items 3-4): absolute top positions that
# replace the mirrored frame position; rot None keeps the mirrored rotation. Decoupling caps first, each IC side in
# one row / column with the caps' orientation, resistors aligned after them; courtyard gaps 1.0 mm preferred,
# >= 0.5 mm where tight. Copper areas follow through zone_bridges().
PART_SET = {
    # U1 BQ25606 (-46, -18), datasheet SLUSCK6C 12.1 (placement rule 9, 2 Dec): (1) PMID input cap C2 right above
    # PMID pin 23 (pad straight up), second PMID cap C8 above it; (2) L1 at the top-right corner with its SW pad 2.6 mm
    # from SW pins 19 / 20, joined through BTST cap C7's SW pad (a 3.7 x 1.9 mm SW area); (3) SYS caps at L1's SYS end
    # (C4 above it) and at the SYS pins (C3, its GND pad on GND pins 17 / 18), C5 on the BAT pins, one column x -40.06;
    # (6) REGN cap C6 above, its track straight up between the PMID area and C7 (pins 23 / 22 / 21 exit in the parts'
    # order). Rows y -13.75 (C2, C7) and -10.7 (C8, C6), all horizontal, in two
    # columns (C8 over C2: a straight PMID strip; C6 over C7: the REGN track jogs right into C6 above C7);
    # gaps 0.5 mm at the IC, wider where a value label sits between two parts (rule 27). Copper: charger_zones()
    "C2": (-48.5, -13.75, 180), "C7": (-44.7, -13.75, 0), "C8": (-48.5, -10.7, 180), "C6": (-44.7, -10.7, 0),
    "L1": (-40.3, -12.6, 0), "C4": (-40.06, -8.3, 180), "C3": (-40.06, -16.9, 180), "C5": (-40.06, -19.9, 0),
    "C1": (-51.0, -17.3, None), "D1": (-51.0, -21.1, 270), "R7": (-51.0, -24.85, 90),
    # 2.85 mm pitch (1.25 mm courtyard gaps): room for each vertical part's value to its left (label rule, 1 Dec)
    "R4": (-48.1, -24.85, None), "R3": (-45.25, -24.85, None), "R6": (-42.4, -24.85, None), "R5": (-39.55, -24.85, 90),
    "R2": (-55.0, 9.8, None),                                         # CC resistors at J1
    "SW1": (-65.7, -5.46, None),         # 1.0 mm courtyard gap to J1 (user 1 Dec; the frame's pair sat 0.09 mm apart):
                                         # SW1 0.46 mm down, J1 0.45 mm up (J1_DY), the pair stays centred on the tab
    # U2 TPS22810 Pico switch (moved 1 Dec, best routing position): its inputs come from the left (SYS from the charger
    # and SW1, PWR_SW from SW1 on the tab) and its output VSYS goes to Pico pin 39 (bottom-left), so the block runs
    # left -> right along the bottom edge on one line y -31.2 (D2 at -31.0), ending at pin 39: UVLO divider R9 / R10 / R11
    # (UVLO pads down, joined along the bottom), C9 (SYS in), U2, C10 (VSYS_SW out), D2 (VSYS pad on pin 39's line)
    "R9": (-50.025, -31.2, 270), "R10": (-47.175, -31.2, 90), "R11": (-44.325, -31.2, 90),   # 2.85 mm pitch
    "C9": (-41.0, -31.2, 270), "U2": (-37.605, -31.2, None), "C10": (-33.6, -31.2, 270),   # caps close to U2 (datasheet 12.1), C10 value beside it
    "D2": (-30.265, -31.0, 270),
    # U7 TPS61235P (18.5, 1), datasheet SLVSCK4A Figure 39 mapped onto U7 at 0 deg (placement rule 9, 2 Dec): the
    # figure's top edge (VIN / SW / PGND) is U7's left side, its CC / AGND / FB / EN column U7's bottom row. L3 left of
    # U7, SW pad on the SW bar's left exit (1.25 mm), BAT pad below; input caps C21 / C20 at L3's BAT end (figure C1) in
    # a VIN area that also reaches pin 3; output caps in a row above, C22 between VOUT pin 9 and PGND pin 1 (5V1 pads
    # right); the CC / EN parts in a row below the bottom row (figure C3 / R3), the bottom row's side kept for them.
    "L3": (13.85, -0.02, 90), "C21": (9.15, -0.26, 90), "C20": (6.15, -0.26, 90),
    "C22": (18.6, 4.35, 180), "C23": (23.8, 4.35, 180), "C24": (29.0, 4.35, 180),
    "R25": (14.95, -4.4, 270), "C25": (17.45, -4.4, 270), "R24": (20.0, -4.4, 270),
}
# direct F.Cu GND path from J1's lower GND pins / shield to the holder's GND island (user 2026-12-01): a solid zone the
# router can't cross on F.Cu (signals from J1 drop to B.Cu to pass under it)
J1_DY = 0.45                # J1 0.45 mm up from the frame position (1.0 mm courtyard gap to SW1, user 1 Dec)
GND_PATH = [(-62.6, -1.2), (-49.4, -1.2), (-49.4, 2.4), (-62.6, 2.4)]
SW_M = (21.5, 14.0)         # TPS22810 block: frame x -24.6..-14, y 8..14.4 -> x -4.6..6, y 6..-0.4
BST_M = (5.5, 12.0)         # boost block: frame x 5.6..20, y 6.3..17.6 -> x 9.6..24, y 5.7..-5.6
FRAME_REFS = {              # frame ref -> (our ref, mirror offset)
    **{k: (v, USB_M) for k, v in dict(J10="J1", SW1="SW1", R1="R1", R2="R2").items()},   # CC 5.1k stay at J1
    **{k: (v, CHG_M) for k, v in dict(U1="U1", L1="L1", C7="C7", C6="C6", C2="C2", C23="C8", C3="C3", C4="C4",
                                     C5="C5", C1="C1", R4="R4", R3="R3", R6="R6", R5="R5", D1="D1",
                                     R7="R7").items()},
    **{k: (v, SW_M) for k, v in dict(U2="U2", D2="D2", C8="C9", C9="C10", R8="R9", R9="R10", R10="R11").items()},
    **{k: (v, BST_M) for k, v in dict(U7="U7", L2="L3", C24="C25", R20="R25", R19="R24", C18="C20", C19="C21", C20="C22",
                                     C21="C23", C22="C24").items()},
}
# ESC block, drawn as a BOTTOM layout under a frame-style arm at y = 12 (seat inner row x 44, frame pad order) and
# mirrored to the top: (x, y) -> (x + dx, 12 - y). The shunt (Vishay WSL2512, two-terminal) sits on seat pad 1's row
# (straight 10 A run); its footprint's sense pads (net tie at the inner pad edges) face the MCP6C04, and the Kelvin
# lines run straight from them to VIP / VIM.
ESC_M = (ESC_IN_X - 44.0, 12.0)    # the block was drawn with the seat inner row at x 44
ESC_BOTTOM = {
    "U8": (31.0, 12.0, 0), "C26": (31.0, 15.55, 0), "R26": (31.0, 9.1, 180), "R27": (31.0, 5.7, 270),
    "R28": (37.95, 8.19, 0),       # WSL2512 Kelvin: current pads 1 (switch side) / 4 on J4.1's row, sense pads toward U9
    # MCP6C04: C27 / C28 on U9's centre line; the output RC (R29 / C29) sits at the Pico ADC pin (PLACE_TOP)
    "U9": (39.5, 2.6, 0), "C27": (35.0, 2.6, 270), "C28": (43.42, 2.6, 90),
}

PLACE_TOP = {
    "U3": (PICO_C[0], PICO_C[1], PICO_ROT),
    "R12": (51.0, -0.2, 0),                     # DShot 100R at the ESC header (user 2 Dec): beside J4 pin 2 (S), below
                                                # the shunt; protects GP19 from the ESC cable
    # BMI088 + BMP581 + 3V3_SENS filter + I2C pull-ups: bottom band, right of the Pico
    # SPI / I2C sensors at their buses (user 1 Dec): BMI088 centred on its SPI0 pin span (Pico right edge, y -6.7..-22)
    # with a 3.6 mm fan-out channel; C12 on pin 11, C14 / L2 stacked above (one column), C30 under pin 3
    "U4": (1.5, -15.0, 180), "C12": (1.78, -11.6, 0), "C30": (1.78, -19.2, 180), "L2": (1.78, -6.5, 180),
    "C14": (1.78, -9.05, 0),
    # BMP581 at the I2C pins (Pico left edge, SCL pin 27 y 0.9, SDA pin 26 y 3.4); pull-ups at the master side, on the
    # pin lines (R14 SCL, R13 SDA); C13 on top of U5. 3V3_SENS reaches it from the L2 / C14 filter
    "U5": (-35.9, 2.15, 270), "C13": (-35.9, 4.95, 0), "R13": (-30.55, 3.5, 0), "R14": (-30.55, 0.9, 0),
    # BNO086 cluster: top band, right of the Pico's antenna end (spread for routing, 1 Dec)
    # BNO086 (final, 1 Dec): C17 (VDD pin 3) and C18 (VDDIO pin 28) in a row above; C19 on the CAP pin's line; the
    # crystal beside its XIN / XOUT pins (right side); C19 1 mm out from U6 (user 2 Dec: room for the RST escape via) with the load caps in a column; strap resistors in two rows
    # moved 11 mm down (user 1 Dec): beside its SPI1 pins (Pico right edge, y 0.9..16.1), on the bus's way to P2
    "U6": (1.5, 8.5, 0), "Y1": (5.9, 8.88, 90), "C15": (8.9, 10.9, 90), "C16": (8.9, 6.85, 270),
    "C17": (1.75, 13.5, 90), "C18": (4.3, 13.5, 90), "C19": (-3.05, 8.47, 270),
    "R17": (11.45, 13.45, 90), "R18": (14.0, 13.45, 90), "R19": (16.55, 13.45, 90), "R20": (19.1, 13.45, 90),
    "R21": (11.45, 7.9, 270), "R22": (14.0, 7.9, 90), "R23": (16.55, 7.9, 90),
    "TP1": (22.5, 13.45, 0), "TP2": (22.5, 17.9, 0),
    "P1": (DECK_C[0] - 11.0, DECK_C[1], 0), "P2": (DECK_C[0] + 11.0, DECK_C[1], 0),
    # Pi Zero USB (SH-4) and 5V1 (PH-2) at the bottom edge next to the Pico's USB end (user 1 Dec): USB D+ / D- from
    # the Pico's TP2 / TP3 short, no crossing; 5V1 from the boost on B.Cu (b_cu_5v1)
    "J3": (0.15, -32.5, 0), "J2": (9.6, -32.0, 180),
    "TH1": (-34.5, -15.5, 0),                            # NTC leads (fitted): at the holder's edge, beside the cell
    # ESC current-sense RC filter at the receiving end (ROUTING_GUIDELINES rule 19, user 1 Dec): on the line of Pico
    # pin 32 (GP27, ESC_ISENSE): R29 in series, C29 standing at the pin, R29.2 -> C29.1 -> pin straight along y -11.81
    "R29": (-33.3, -11.81, 0), "C29": (-30.0, -12.59, 270),
    # VBAT / 2 filter cap at the ADC as well (pin 31, GP26): same column as C29, VBAT_SENSE pad on the pin's line
    "C11": (-30.0, -8.49, 90),
    "R8": (-36.7, -24.85, 270),                            # TS 10k stand-in (DNP: TH1 fitted)
    # VBAT / 2 divider at the ADC (user 2 Dec): R15 on pin 31's line (BAT pad on a via to the In2 BAT plane), R16 right
    # above it, their VBAT_SENSE pads in one column -> C11 -> pin 31; the 50k node stays a few mm long
    "R15": (-33.3, -9.27, 0), "R16": (-33.3, -6.73, 180),
}


def mirror_pt(x, y, m):
    return x + m[0], m[1] - y


_SCRATCH = pcbnew.BOARD()


def mirror_rot(lib, name, rot):
    """Top rotation whose pads equal the bottom-placed footprint's pads mirrored across a horizontal line."""
    def pads(side, r):
        fp = dp.load_fp(lib, name)
        _SCRATCH.Add(fp)                                # Flip() needs a parent board (segfaults without one)
        if side == "B":
            fp.Flip(fp.GetPosition(), True)
        fp.SetOrientationDegrees(r)
        fp.SetPosition(pcbnew.VECTOR2I(0, 0))
        return sorted((p.GetNumber(), round(pcbnew.ToMM(p.GetPosition().x), 3), round(pcbnew.ToMM(p.GetPosition().y), 3))
                      for p in fp.Pads())
    want = sorted((n, x, -y) for n, x, y in pads("B", rot))           # KiCad y-down: mirror y -> -y
    for r in (0, 90, 180, 270):
        if pads("F", r) == want:
            return r
    raise AssertionError(f"{lib}:{name} rot {rot}: no top rotation mirrors it")


def placement():
    """ref -> (x, y, rot, side). Frame and ESC blocks mirrored to the top; everything else from PLACE_TOP."""
    sys.path.insert(1, DRONE)
    import design as fdesign
    parts = D.parts()
    out = {}
    for fref, (x, y, rot, side) in fdesign.FRAME_PLACE.items():
        if fref not in FRAME_REFS or fref == "J10":
            continue
        ref, m = FRAME_REFS[fref]
        lib, name = parts[ref][2].split(":")
        assert side == "B", fref
        px, py = mirror_pt(x, y, m)
        r = mirror_rot(lib, name, rot)
        if ref in PART_SET:
            px, py, r2 = PART_SET[ref]
            r = r if r2 is None else r2
        out[ref] = (px, py, r, "F")
    for ref, (x, y, rot) in ESC_BOTTOM.items():
        lib, name = parts[ref][2].split(":")
        out[ref] = (*mirror_pt(x, y, ESC_M), mirror_rot(lib, name, rot), "F")
    for ref, (x, y, rot) in PLACE_TOP.items():
        out[ref] = (x, y, rot, "F")
    out["BT1"] = (HOLDER[0], HOLDER[1], 270, "B")
    return out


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
    """J1 on TOP at the tab edge, opening toward -x, signal pads toward the board."""
    fp = dp.load_fp("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal")
    fp.SetReference("J1")
    fp.SetValue("USB4105-GF-A")
    board.Add(fp)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(V(0, 0))
        sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber()[:1] in ("A", "B")]
        cy = fp.GetCourtyard(pcbnew.F_Cu).BBox()
        if max(v.x for v in sig) - min(v.x for v in sig) < mm(0.01) and sig[0].x > cy.Centre().x:
            break
    else:
        raise AssertionError("J1: no orientation with the opening toward -x")
    front = pcbnew.ToMM(fp.GetCourtyard(pcbnew.F_Cu).BBox().GetLeft()) - ORIGIN_X
    fp.SetPosition(V(x_edge - 1.4 - front, y))
    fp.Reference().SetLayer(pcbnew.F_Fab)
    fp.Value().SetVisible(False)


def rect(cx, cy, l, w):
    return [(cx - l / 2, cy - w / 2), (cx + l / 2, cy - w / 2), (cx + l / 2, cy + w / 2), (cx - l / 2, cy + w / 2)]


def build_board(path):
    board = dp.new_board(path, "Pico 2 W test board", THICKNESS,
                         "Bring-up board for Drone_1S_Pico2W / PicoBalancer circuits", LAYERS)
    tb = board.GetTitleBlock()
    tb.SetRevision(f"V{D.REVISION.replace('.', '')}")
    tb.SetDate(D.DATE)
    dp.poly(board, [V(x, y) for x, y in outline_pts()], pcbnew.Edge_Cuts, 0.1)
    parts = D.parts()
    pos = placement()
    missing = sorted(set(parts) - set(pos) - {"J1", "J4"})
    if missing:
        raise SystemExit(f"no position for {missing}")
    sys.path.insert(1, DRONE)
    import design as fdesign
    place_usb(board, TAB["x0"], mirror_pt(*fdesign.FRAME_PLACE["J10"][:2], USB_M)[1] + J1_DY)   # frame J10, mirrored
    for ref, (x, y, rot, side) in pos.items():
        place_part(board, ref, parts[ref][2], parts[ref][1], x, y, rot, side)
    # --- ESC seat J4 (plated holes, frame geometry; nets mirrored across the arm for an ESC on top) ---
    s = -1 if ESC_TOP else 1
    fp = dp.new_fp(board, "J4", "ESC DYS XSD7A", V(ESC_C_X, ARM_Y), "ESC_XSD7A_Headers_1x4_1x3")
    for n, (x, t) in enumerate([(ESC_IN_X, t) for t in ESC_IN_T] + [(ESC_OUT_X, t) for t in ESC_OUT_T], 1):
        dp.add_pad(fp, n, V(x, ARM_Y + s * t), pcbnew.PAD_ATTRIB_PTH, (ESC_PAD, ESC_PAD), ESC_DRILL,
                   shape_=pcbnew.PAD_SHAPE_RECT if n in (1, 5) else pcbnew.PAD_SHAPE_CIRCLE)
    fab, crt = (pcbnew.F_Fab, pcbnew.F_CrtYd) if ESC_TOP else (pcbnew.B_Fab, pcbnew.B_CrtYd)
    dp.fp_poly(fp, [V(*q) for q in rect(ESC_C_X, ARM_Y, SCAD["esc_l"], SCAD["esc_w"])], fab, 0.1)
    dp.fp_poly(fp, [V(*q) for q in rect(ESC_C_X, ARM_Y, SCAD["esc_l"] + 4.2, SCAD["esc_w"] + 1.0)], crt)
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
        h.SetValue("M3 mount")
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
    z.SetLayerSet(pcbnew.LSET.AllCuMask(LAYERS))
    z.SetZoneName("Pico 2 W antenna keep-out")
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ol.Append(V(x, y))
    board.Add(z)
    check_orientation(board)
    return board


def check_orientation(board):
    """Asserts on the parts whose orientation matters electrically or mechanically."""
    p1, p2 = pad_xy(board, "BT1", 1), pad_xy(board, "BT1", 2)
    assert p1[0] > 30 and p2[0] < -30, f"BT1 + contact must be at +x (ESC end): {p1} {p2}"
    u1, u20, u40 = pad_xy(board, "U3", 1), pad_xy(board, "U3", 20), pad_xy(board, "U3", 40)
    assert u1[1] < u20[1] and u1[0] > PICO_C[0] > u40[0], f"Pico: pins 1-20 must run up the +x side {u1} {u20} {u40}"
    for ref in ("P1", "P2"):
        a, b = pad_xy(board, ref, 1), pad_xy(board, ref, 10)
        assert a[1] > b[1] and abs(a[1] - (DECK_C[1] + 9.0)) < 0.01, f"{ref}: pin 1 at the front (+y) {a} {b}"
    j = [pad_xy(board, "J4", n) for n in range(1, 8)]
    assert all(abs(q[0] - ESC_IN_X) < 1e-3 for q in j[:4]), "J4 inner row"
    assert (j[0][1] > j[3][1]) == ESC_TOP, "J4 pad order (mirrored for an ESC on top)"
    a6, b6 = pad_xy(board, "J1", "A6"), pad_xy(board, "J1", "B6")
    assert min(a6[0], b6[0]) > TAB["x0"] and abs((a6[1] + b6[1]) / 2 - 4.9) < 3.5, "J1 on the tab (frame offset)"


# ---------------------------------------------------------------------------
# Power copper (stage geom / finish)
# ---------------------------------------------------------------------------
TB_GEOM_NAME = "tb"
WIDTHS = {"VBUS": 1.0, "PMID": 0.8, "SW_CHG": 0.8, "SYS": 0.8, "5V1": 0.8, "SW_BST": 0.8,
          "VSYS": 0.5, "VSYS_SW": 0.5, "3V3": 0.25, "3V3_SENS": 0.25}   # 3V3 reaches 0.5 mm-pitch LGA pins
PLANES = ("GND", "BAT")
FANOUT_N = {("U1", "13"): 2, ("U1", "14"): 2, ("C5", "1"): 2, ("L3", "1"): 4, ("U7", "3"): 1,
            ("U7", "1"): 3, ("U7", "5"): 1, ("C20", "1"): 2, ("C21", "1"): 2}   # frame FRAME_FANOUT_N, our refs


def kpts(pts):
    return [K(x, y) for x, y in pts]


def esc_layout(board):
    """ESC channel copper, computed in the ESC block's own (bottom-drawn) frame and mirrored to the top with ESC_M:
    F.Cu zones BAT (VIN + C26 + via field to the BAT plane), ESC_SW (VOUT pins -> shunt pad 1), ESC_V (shunt pad 4 ->
    seat pad 1); stubs for CT, ON and GND as on the frame."""
    fwd = lambda q: mirror_pt(q[0], q[1], ESC_M)                      # block frame -> board
    inv = lambda q: (q[0] - ESC_M[0], ESC_M[1] - q[1])                # board -> block frame
    P = lambda ref, n: inv(pad_xy(board, ref, n))
    for n in (6, 7, 8):
        assert P("U8", n)[0] > P("U8", 2)[0], "U8 VOUT pins must face the seat"
    assert P("R28", 1)[0] < P("R28", 4)[0] and abs(P("R28", 4)[1] - P("J4", 1)[1]) < 0.01, "shunt pad 4 level with J4.1"
    vin_x1 = max(P("U8", n)[0] for n in (1, 2, 3, 4)) + 0.42
    vo_x0 = min(P("U8", n)[0] for n in (6, 7, 8)) - 0.42
    p1, p2, p3, p4, j1 = P("R28", 1), P("R28", 2), P("R28", 3), P("R28", 4), P("J4", 1)
    vip, vim = P("U9", 3), P("U9", 4)
    assert p2[1] < p1[1] and p3[1] < p4[1] and vip[1] < p2[1], "shunt sense pads must face U9"
    c26 = P("C26", 1)
    hw = 1.84                                          # half pad width (3.68)
    zones = [
        ("BAT", [(27.6, 10.9), (vin_x1 + 0.07, 10.9), (vin_x1 + 0.07, 12.45), (vin_x1 - 0.18, 12.45),
                 (vin_x1 - 0.18, c26[1] + 1.0), (27.6, c26[1] + 1.0)]),
        # VOUT pins -> neck -> pad 1; the corner round sense pad 2 stays free for the Kelvin line
        ("ESC_SW", [(vo_x0 + 0.1, 11.55), (vo_x0 + 0.1, 13.1), (p2[0] + 0.6, 13.1), (p2[0] + 0.6, p2[1] + 0.95),
                    (p2[0] - 0.8, p2[1] + 0.95), (p2[0] - 0.8, p1[1] - hw - 0.35), (p1[0] - 1.3, p1[1] - hw - 0.35),
                    (p1[0] - 1.3, 11.55)]),
        # pad 4 -> seat pad 1, below seat pad 2, clear of sense pad 3
        ("ESC_V", [(p3[0] + 0.6, j1[1] - 1.2), (j1[0] + 1.0, j1[1] - 1.2), (j1[0] + 1.0, j1[1] + 1.36),
                   (p4[0] + 1.3, j1[1] + 1.36), (p4[0] + 1.3, p4[1] + hw + 0.3), (p3[0] + 0.6, p4[1] + hw + 0.3)]),
    ]
    # Kelvin lines: straight down from the sense pads to VIP / VIM (no crossing: pad 2 left, pad 3 right)
    kelvin = [("ISNS_P", 0.3, [p2, (p2[0], vip[1]), vip]), ("ISNS_N", 0.3, [p3, (p3[0], vim[1]), vim])]
    zones = [(n, "F", [fwd(q) for q in pts]) for n, pts in zones]
    # no separate VIN via field any more (1 Dec): the holder's + island is F.Cu BAT copper merged with this zone, and
    # its 1 mm via grid runs up to U8 (the old 0.9 mm-pitch field broke the grid next to U8)
    vias = []
    on10, r27, ct9, r26, g5, c26g = P("U8", 10), P("R27", 1), P("U8", 9), P("R26", 1), P("U8", 5), P("C26", 2)
    # ON pull-down in line with pin 10, beyond R26 (the ON track passes between R26's pads): the strip between the
    # cell + contact and the VIN pins stays free for the F.Cu BAT copper (holder_islands)
    tracks = [("ON1", 0.25, [on10, (on10[0], r27[1]), r27]),
              ("ESC_CT", 0.25, [ct9, (ct9[0], r26[1] + 0.3), r26]),
              ("GND", 0.25, [g5, (g5[0], g5[1] + 1.0), c26g])]
    tracks = [(n, w, [fwd(q) for q in pts], "F") for n, w, pts in tracks + kelvin]
    return zones, tracks, vias


def _kz(board):
    """Helpers for zones drawn in KiCad coordinates (y down): pad position, and back to board coordinates."""
    P = lambda ref, n: (lambda q: (q[0] + ORIGIN_X, ORIGIN_Y - q[1]))(pad_xy(board, ref, n))
    G = lambda pts: [(x - ORIGIN_X, ORIGIN_Y - y) for x, y in pts]
    return P, G


def charger_zones(board):
    """BQ25606 copper areas (datasheet 12.1, placement rule 9), from the placed pads (KiCad coordinates, y down):
    SW: pins 19 / 20 -> C7's SW pad -> L1 pad 1, kept small; PMID: pin 23 straight up into C2, a strip on to C8;
    SYS (from 0.5 mm inside C4's SYS pad): L1 pad 2 -> C4 above / C3 below -> along under C3 into pins 15 / 16; BAT: pins 13 / 14 -> C5."""
    P, G = _kz(board)
    sw, l1, c7 = P("U1", "19"), P("L1", "1"), P("C7", "2")
    pm, c2, c8 = P("U1", "23"), P("C2", "1"), P("C8", "1")
    l2, c4, c3, sy = P("L1", "2"), P("C4", "1"), P("C3", "1"), P("U1", "15")
    bt, c5 = P("U1", "14"), P("C5", "1")
    xl = c7[0] - 0.88                                  # 0.28 mm right of C7's BTST pad
    z = [("SW_CHG", [(sw[0] - 0.63, sw[1] + 0.06), (sw[0] + 0.13, sw[1] + 0.06), (sw[0] + 0.13, sw[1] - 0.69),
                     (l1[0] + 0.49, sw[1] - 0.69), (l1[0] + 0.49, c7[1] - 0.5), (xl, c7[1] - 0.5),
                     (xl, c7[1] + 0.7), (sw[0] - 0.63, c7[1] + 0.7)]),
         ("PMID", [(pm[0] - 0.17, pm[1] + 0.06), (pm[0] + 0.15, pm[1] + 0.06), (pm[0] + 0.15, c2[1] - 0.8),
                   (c8[0] + 0.5, c2[1] - 0.8), (c8[0] + 0.5, c8[1] - 0.7), (c8[0] + 0.03, c8[1] - 0.7),
                   (c8[0] + 0.03, c2[1] + 1.0), (pm[0] - 0.17, c2[1] + 1.0)]),
         ("SYS", [(l2[0] - 0.49, c4[1] + 0.2), (l2[0] + 0.49, c4[1] + 0.2), (l2[0] + 0.49, sy[1] + 0.35),
                  (sy[0] + 0.64, sy[1] + 0.35), (sy[0] + 0.64, sy[1] + 0.15), (sy[0] - 0.26, sy[1] + 0.15),
                  (sy[0] - 0.26, sy[1] - 0.52), (l2[0] - 0.49, sy[1] - 0.52)]),
         ("BAT", [(bt[0] - 0.26, bt[1] - 0.13), (bt[0] + 0.44, bt[1] - 0.13), (bt[0] + 0.44, bt[1] + 0.1),
                  (c5[0] + 0.46, bt[1] + 0.1), (c5[0] + 0.46, c5[1] + 0.7), (bt[0] + 0.64, c5[1] + 0.7),
                  (bt[0] + 0.64, bt[1] + 0.7), (bt[0] - 0.26, bt[1] + 0.7)])]
    return [(n, "F", G(p)) for n, p in z]


def boost_zones(board):
    """TPS61235P copper areas (datasheet Figure 39, placement rule 9), KiCad coordinates: SW bar left exit -> L3's SW
    pad; VIN (BAT) area: L3's BAT pad -> C21 / C20 (figure C1) and up to pin 3, clear of the bottom row's CC exit;
    5V1: pin 9 -> C22 above it, a strip below the output caps' GND pads to C23 / C24."""
    P, G = _kz(board)
    sb, l3s, l3b, vin = P("U7", "2"), P("L3", "2"), P("L3", "1"), P("U7", "3")
    c20 = P("C20", "1")
    vo, c22, c23, c24 = P("U7", "9"), P("C22", "1"), P("C23", "1"), P("C24", "1")
    x0 = sb[0] - 1.45                                  # SW bar's left end
    z = [("SW_BST", [(l3s[0], sb[1] - 0.23), (x0 + 0.35, sb[1] - 0.23), (x0 + 0.35, sb[1] + 0.25),
                     (l3s[0], sb[1] + 0.25)]),
         ("BAT", [(c20[0] - 0.79, l3b[1] - 0.51), (l3b[0] + 2.1, l3b[1] - 0.51), (l3b[0] + 2.1, vin[1] - 0.17),
                  (vin[0] + 0.05, vin[1] - 0.17), (vin[0] + 0.05, vin[1] + 0.28), (vin[0] - 0.55, vin[1] + 0.88),
                  (vin[0] - 0.55, l3b[1] + 0.54), (c20[0] - 0.79, l3b[1] + 0.54)]),
         ("5V1", [(vo[0] - 0.62, vo[1] - 0.03), (vo[0] - 0.62, c22[1] + 1.25), (c22[0] - 0.57, c22[1] + 1.25),
                  (c22[0] - 0.57, c22[1] - 0.85), (c22[0] + 0.58, c22[1] - 0.85), (c22[0] + 0.58, c22[1] + 1.25),
                  (c23[0] - 0.57, c22[1] + 1.25), (c23[0] - 0.57, c22[1] - 0.85), (c23[0] + 0.58, c22[1] - 0.85),
                  (c23[0] + 0.58, c22[1] + 1.25), (c24[0] - 0.57, c22[1] + 1.25), (c24[0] - 0.57, c22[1] - 0.85),
                  (c24[0] + 0.58, c22[1] - 0.85), (c24[0] + 0.58, c22[1] + 2.0), (vo[0] + 0.78, c22[1] + 2.0),
                  (vo[0] + 0.78, vo[1] - 0.03)])]
    return [(n, "F", G(p)) for n, p in z]


def frame_copper(board):
    """The frame's charger / boost copper areas and hand routes (frame_switch_layout), mirrored to the top with their
    blocks: zone points (x, y) -> (x + dx, dy - y), layers swapped; hand-route y offsets have the opposite sign of
    the frame's bottom-side version."""
    zones, tracks, vias = [], [], []
    for n, pts in dp.FRAME_AREAS:                      # the frame's VBUS area; the charger / boost areas follow
        if n == "VBUS":                                # the datasheet layouts (charger_zones / boost_zones)
            zones.append((n, "F", [mirror_pt(x, y, CHG_M) for x, y in pts]))
    zones += charger_zones(board) + boost_zones(board)
    padk = lambda ref, n: pad_xy(board, ref, n)
    u1 = {n: padk("U1", n) for n in ("3", "4", "6", "9", "17", "18", "22", "23", "25")}
    ex, ey = u1["25"]
    for n in ("6", "9", "17", "18"):                   # GND pins tie into the exposed pad
        px, py = u1[n]
        end = (px + math.copysign(0.55, ex - px), py) if abs(ex - px) > abs(ey - py) else \
              (px, py + math.copysign(0.55, ey - py))
        tracks.append(("GND", 0.2, [(px, py), end], "F"))
    c6, c7 = padk("C6", "1"), padk("C7", "1")         # REGN up between the PMID area and C7, into C6; BTST straight up
    tracks.append(("REGN", 0.2, [u1["22"], (u1["22"][0], c6[1] - 1.6), (c6[0], c6[1] - 1.6 + (c6[0] - u1["22"][0])),
                                  c6], "F"))
    tracks.append(("BTST", 0.25, [padk("U1", "21"), (padk("U1", "21")[0], c7[1])], "F"))
    tracks.append(("PMID", 0.25, [u1["23"], (u1["23"][0], u1["23"][1] + 1.1)], "F"))
    a7, b7 = padk("J1", "A7"), padk("J1", "B7")        # CHG_DM: A7 / B7 joined round the west pad ends
    xw = a7[0] - 0.9
    tracks.append(("CHG_DM", 0.2, [a7, (xw, a7[1]), (xw, b7[1]), b7], "F"))
    tracks.append(("CHG_DM", 0.2, [(xw, a7[1] + 0.5), (xw - 0.6, a7[1] + 0.5)], "F"))
    vias.append(("CHG_DM", xw - 0.6, a7[1] + 0.5))
    b6, a6 = padk("J1", "B6"), padk("J1", "A6")
    xe = b6[0] + 0.9
    tracks.append(("CHG_DP", 0.2, [a6, (xe, a6[1]), (xe, b6[1]), b6], "F"))
    # breakout via on the loop between A6 and B6 (user 2 Dec: it sat in front of CC2's pin B5); CC2 takes that spot
    ym = (a6[1] + b6[1]) / 2
    tracks.append(("CHG_DP", 0.2, [(xe, ym), (xe + 0.6, ym)], "F"))
    vias.append(("CHG_DP", xe + 0.6, ym))
    b5 = padk("J1", "B5")                              # CC2 escape via, between the CHG_DP join and the VBUS neck
    tracks.append(("CC2", 0.2, [b5, (b5[0] + 0.95, b5[1]), (b5[0] + 1.2, b5[1] + 0.25)], "F"))
    vias.append(("CC2", b5[0] + 1.2, b5[1] + 0.25))
    u3, u4 = u1["3"], u1["4"]
    v3, v4 = (u3[0] - 1.44, u3[1] + 0.4), (u4[0] - 1.34, u4[1] - 0.2)
    tracks.append(("CHG_DP", 0.2, [u3, (u3[0] - 0.84, u3[1]), v3], "F"))
    tracks.append(("CHG_DM", 0.2, [u4, (u4[0] - 0.74, u4[1]), v4], "F"))
    vias += [("CHG_DP", *v3), ("CHG_DM", *v4)]
    # the frame's B.Cu links from the J1 breakout vias to the U1 vias are left to the router: the charger moved away
    # U7 bottom row (Figure 39: CC / AGND / FB / EN column): CC down and into C25 / R25, AGND and FB (fixed version:
    # FB to VOUT) to vias staggered below their pins, EN out to the right and down into R24
    q = lambda ref, n: padk(ref, n)
    cc, ag, fb, en = q("U7", "4"), q("U7", "5"), q("U7", "6"), q("U7", "7")
    c25, r25, r24 = q("C25", "1"), q("R25", "1"), q("R24", "1")
    tracks.append(("BOOST_CC", 0.2, [cc, (cc[0], cc[1] - 0.75), (cc[0] - 0.3, cc[1] - 1.05), (c25[0], c25[1])], "F"))
    tracks.append(("BOOST_CC", 0.2, [c25, r25], "F"))
    tracks.append(("GND", 0.2, [ag, (ag[0], ag[1] - 1.95)], "F"))
    vias.append(("GND", ag[0], ag[1] - 1.95))
    tracks.append(("5V1", 0.2, [fb, (fb[0], fb[1] - 0.6), (fb[0] + 0.1, fb[1] - 1.2)], "F"))
    vias.append(("5V1", fb[0] + 0.1, fb[1] - 1.2))
    tracks.append(("BOOST_EN", 0.2, [en, (en[0], en[1] - 0.45), (r24[0], en[1] - 0.45), r24], "F"))
    g1, c22g = q("U7", "1"), q("C22", "2")             # PGND pin 1 -> C22's GND pad (output loop, Figure 39)
    tracks.append(("GND", 0.5, [(g1[0] - 0.3, g1[1]), (c22g[0], c22g[1] - 0.9)], "F"))
    # two more GND vias for the boost's heat (user 2 Dec; the package sheds ~95 % of its heat through its pins):
    # free spots from the router's clearance maps, each tied to its pad by a 0.4 mm track
    for (vx, vy), (px, py) in (((166.1, 97.0), (g1[0] - 0.3, g1[1])), ((165.35, 96.35), c22g)):
        v = (vx - ORIGIN_X, ORIGIN_Y - vy)
        tracks.append(("GND", 0.4, [v, (px, py)], "F"))
        vias.append(("GND", *v))
    c5x, c5y = padk("C5", "1")                         # charger BAT -> BAT plane: 3 vias below C5 (placed before the
    for dx in (-0.9, 0.0, 0.9, 1.8):                   # holder's GND island, which then fills round them); 4 vias
                                                       # for the 2.8 A charge current (In2 BAT strip; U1 13 / 14 none)
        tracks.append(("BAT", 0.4, [(c5x, c5y), (c5x + dx, c5y - 2.2)], "F"))
        vias.append(("BAT", c5x + dx, c5y - 2.2))
    g2 = padk("U2", "2")                               # TPS22810 GND: outward (-x) to a via
    tracks.append(("GND", 0.4, [g2, (g2[0] - 1.06, g2[1])], "F"))
    vias.append(("GND", g2[0] - 1.06, g2[1]))
    # TPS22810 Figure 34 (routing step 0): VIN pin 1 -> C9, VOUT pins 6 / 5 (QOD tied to VOUT) -> C10, short and wide
    v1, c9, v6, v5, c10 = padk("U2", "1"), padk("C9", "1"), padk("U2", "6"), padk("U2", "5"), padk("C10", "1")
    tracks.append(("SYS", 0.6, [v1, (c9[0], v1[1])], "F"))
    tracks.append(("VSYS_SW", 0.6, [v5, v6, (c10[0], v6[1])], "F"))
    # MCP6C04 (step 0): VDD pin 6 -> C28 beside it; C27 (VIP filter) onto the ISNS_P Kelvin line at pin 3's level
    d6, c28, c27, k3 = padk("U9", "6"), padk("C28", "1"), padk("C27", "1"), padk("U9", "3")
    tracks.append(("3V3", 0.3, [d6, (c28[0], d6[1])], "F"))
    tracks.append(("ISNS_P", 0.3, [(c27[0], k3[1]), (pad_xy(board, "R28", 2)[0], k3[1])], "F"))
    # BMI088 pin 3 (3V3_SENS) sits between GND pins 2 and 4: their fan-out vias staggered outward (0.15 mm) so pin 3
    # runs straight down to C30 between them (the router otherwise went under the sensor body); pin 5 passes left of
    # pin 4's via
    b2, b3, b4, c30 = padk("U4", "2"), padk("U4", "3"), padk("U4", "4"), padk("C30", "1")
    for bp, dx, dy in ((b2, 0.15, -1.14), (b4, -0.15, -0.99)):
        tracks.append(("GND", 0.25, [bp, (bp[0], bp[1] - 0.5), (bp[0] + dx, bp[1] + dy)], "F"))
        vias.append(("GND", bp[0] + dx, bp[1] + dy))
    tracks.append(("3V3_SENS", 0.2, [b3, (b3[0], c30[1] + 0.6), c30], "F"))
    # BMP581 (U5) top row (user 2 Dec, after the larger datasheet pads): GND pin 3's via to the right of the row, so
    # I2C_SDA (pin 4, between GND and 3V3_SENS) gets its own escape via straight above its pin
    g3, sd = padk("U5", "3"), padk("U5", "4")
    tracks.append(("GND", 0.25, [g3, (g3[0], g3[1] + 0.16), (g3[0] + 0.5, g3[1] + 0.66), (g3[0] + 0.5, g3[1] + 0.94)], "F"))
    vias.append(("GND", g3[0] + 0.5, g3[1] + 0.94))
    tracks.append(("I2C_SDA", 0.2, [sd, (sd[0] + 0.05, sd[1] + 0.79)], "F"))
    vias.append(("I2C_SDA", sd[0] + 0.05, sd[1] + 0.79))
    s2, s5 = padk("U9", "2"), padk("U9", "5")         # MCP6C04 VREF = VSS: pins 5 and 2 joined under the body, one
    tracks.append(("GND", 0.3, [s2, s5], "F"))        # via to GND (datasheet 5.1.5)
    tracks.append(("GND", 0.3, [s2, (s2[0] - 1.19, s2[1])], "F"))
    vias.append(("GND", s2[0] - 1.19, s2[1]))
    return zones, tracks, vias


def holder_islands(board, zones):
    """Solid B.Cu islands round the holder contacts with a dense via field to the planes (frame decision 23: a GND
    island with 25-35 vias at the cell's - tab; the same for +). Vias on a 1.0 mm grid inside each island wherever
    no foreign pad (either side), track, via, hole, board edge or other-net power zone is near."""
    hx, hy = HOLDER
    tops = []                                         # top-side courtyards (board coords, y up)
    for fp in board.GetFootprints():
        if fp.IsFlipped():
            continue
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount():
            bb = c.BBox()
            tops.append((fp.GetReference(), pcbnew.ToMM(bb.GetLeft()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(bb.GetBottom()),
                         pcbnew.ToMM(bb.GetRight()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(bb.GetTop())))
    isl = []
    for n, net in ((1, "BAT"), (2, "GND")):
        px, py = pad_xy(board, "BT1", n)
        x0, x1, y0, y1 = px - 5.5, px + 5.5, py - 5.5, py + 5.5
        x0, x1 = max(x0, BODY["x0"] + 0.6), min(x1, ESC_IN_X - 0.85 - 0.55)
        # trim in x (user 2026-12-01): pull each end in until no top part sits over the island (not inside the pad)
        for _ in range(40):
            hit = [t for t in tops if t[1] < x1 and x0 < t[3] and t[2] < y1 and y0 < t[4]]
            if not hit:
                break
            if any(t[1] < px for t in hit) and x0 < px - 1.06:
                x0 += 0.25
            if any(t[3] > px for t in hit) and x1 > px + 1.06:
                x1 -= 0.25
            if x0 >= px - 1.06 and x1 <= px + 1.06:
                break
        isl.append((net, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
    pads, holes = [], []
    for fp in board.GetFootprints():
        for pd in fp.Pads():
            bb = dp._bbox(pd)
            if pd.GetDrillSize().x > 0 and not pd.GetNetname():
                holes.append(bb)
            elif pd.IsOnLayer(pcbnew.F_Cu) or pd.IsOnLayer(pcbnew.B_Cu):
                pads.append((pd.GetNetname(), bb))
    segs, vias0 = [], []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            q = t.GetPosition()
            vias0.append((t.GetNetname(), pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)))
        else:
            a, b = t.GetStart(), t.GetEnd()
            segs.append((t.GetNetname(), (pcbnew.ToMM(a.x), pcbnew.ToMM(a.y), pcbnew.ToMM(b.x), pcbnew.ToMM(b.y)),
                         pcbnew.ToMM(t.GetWidth()) / 2))
    outline = kpts(outline_pts())
    edges = list(zip(outline, outline[1:] + outline[:1]))
    other = [(n, kpts(p)) for n, _l, p in zones]
    # no island vias under the shunt: a Power Metal Strip element is bare metal underneath, and a via there (tented
    # only by mask) would short BAT to the switched side of the ESC switch
    cy = board.FindFootprintByReference("R28").GetCourtyard(pcbnew.F_Cu).BBox()
    under = (pcbnew.ToMM(cy.GetLeft()) - 0.3, pcbnew.ToMM(cy.GetTop()) - 0.3,
             pcbnew.ToMM(cy.GetRight()) + 0.3, pcbnew.ToMM(cy.GetBottom()) + 0.3)
    bd = lambda x, y, bb: math.hypot(max(bb[0] - x, 0, x - bb[2]), max(bb[1] - y, 0, y - bb[3]))
    vias = []
    for net, poly in isl:
        (ax0, ay0), (ax1, _), (_, ay1) = poly[0], poly[1], poly[2]
        n0 = len(vias)
        x = ax0 + 0.5
        while x <= ax1 - 0.5:
            y = ay0 + 0.5
            while y <= ay1 - 0.5:
                kx, ky = K(x, y)
                ok = not (under[0] <= kx <= under[2] and under[1] <= ky <= under[3])
                ok = ok and not any(t[1] - 0.2 <= x <= t[3] + 0.2 and t[2] - 0.2 <= y <= t[4] + 0.2 for t in tops)
                ok = ok and min(dp._segd(kx, ky, *a, *b) for a, b in edges) >= 0.8
                ok = ok and all(bd(kx, ky, bb) >= 0.6 for bb in holes)
                ok = ok and all(n == net or bd(kx, ky, bb) >= 0.5 for n, bb in pads)
                ok = ok and all(n == net or dp._segd(kx, ky, *sg) >= 0.5 + w for n, sg, w in segs)
                ok = ok and all(math.hypot(kx - vx, ky - vy) >= (0.9 if n == net else 1.1) for n, vx, vy in vias0)
                ok = ok and not any(n != net and dp._in_poly(p, kx, ky) for n, p in other)
                if ok:
                    vias.append((net, x, y))
                    vias0.append((net, kx, ky))
                y += 1.0
            x += 1.0
        print(f"  holder island {net}: {len(vias) - n0} vias")
        # review aid: island outline + name on Dwgs.User, and the top parts whose courtyard overlaps it
        dp.poly(board, [V(*q) for q in poly], pcbnew.Dwgs_User, 0.3)
        dp.text(board, f"{net} ISLAND (vias)", V((ax0 + ax1) / 2, ay1 + 1.2), pcbnew.Dwgs_User, 1.0, 0.15)
        hits = []
        for fp in board.GetFootprints():
            if fp.IsFlipped() or fp.GetReference() in ("BT1",):
                continue
            c = fp.GetCourtyard(pcbnew.F_CrtYd)
            if not c.OutlineCount():
                continue
            bb = c.BBox()
            x0_, x1_ = pcbnew.ToMM(bb.GetLeft()) - ORIGIN_X, pcbnew.ToMM(bb.GetRight()) - ORIGIN_X
            y1_, y0_ = ORIGIN_Y - pcbnew.ToMM(bb.GetTop()), ORIGIN_Y - pcbnew.ToMM(bb.GetBottom())
            if x0_ < ax1 and ax0 < x1_ and y0_ < ay1 and ay0 < y1_:
                hits.append(fp.GetReference())
        print(f"    top parts over the {net} island: {sorted(hits) or 'none'}")
    dp.poly(board, [V(*q) for q in GND_PATH], pcbnew.Dwgs_User, 0.3)          # the USB GND path (F.Cu zone)
    dp.text(board, "GND PATH", V(-56.0, 0.4), pcbnew.Dwgs_User, 0.9, 0.15)
    # both islands also on F.Cu (user 2026-12-01): the + island feeds the TPS22998 VIN zone from the cell contact on the
    # top layer; the - island takes the direct GND path from the USB-C connector (GND_PATH)
    return [(n, "B", p) for n, p in isl] + [(n, "F", p) for n, p in isl] + [("GND", "F", GND_PATH)], vias


def via_keepout(board, shrink=0.25, skip=()):
    """Layout rule (AGENTS.md 5b): no plane / fan-out via under a part. Each part's courtyard less its margin (= the
    pad and body envelope), on both sides. Left out: the cell holder (its contact via islands are the point); the
    Pico module only for its own underside GND test pads TP1 / SWD_GND (skip=("U3",), second fan-out pass).
    Thermal via grids inside exposed pads are allowed by plane_fanout (datasheet thermal vias)."""
    out = []
    for fp in board.GetFootprints():
        if fp.GetReference() == "BT1" or fp.GetReference() in skip:
            continue
        cy = fp.GetCourtyard(pcbnew.F_CrtYd if fp.GetLayer() == pcbnew.F_Cu else pcbnew.B_CrtYd)
        if cy.OutlineCount() == 0:
            continue
        bb = cy.BBox()
        out.append((pcbnew.ToMM(bb.GetLeft()) + shrink, pcbnew.ToMM(bb.GetTop()) + shrink,
                    pcbnew.ToMM(bb.GetRight()) - shrink, pcbnew.ToMM(bb.GetBottom()) - shrink))
    return out


CHG_ZONE_PADS = {"SW_BST": ["U7.2", "L3.2"], "5V1": ["U7.9", "C22.1", "C23.1", "C24.1"],
                 "SW_CHG": ["U1.19", "U1.20", "L1.1", "C7.2"], "SYS": ["U1.15", "U1.16", "C3.1", "C4.1", "L1.2"],
                 "BAT": ["U1.13", "U1.14", "C5.1", "U7.3", "L3.1", "C20.1", "C21.1"], "PMID": ["U1.23", "C2.1", "C8.1"],
                 "VBUS": ["U1.24", "U1.1", "C1.1"]}


def zone_bridges(board, zones):
    """A charger pad moved off its frame copper area (spread for assembly) gets a same-net bridge zone: the pad's
    width (clipped to the area's x range), from the pad centre to the nearest edge of the area."""
    out = []
    for net, lst in CHG_ZONE_PADS.items():
        areas = [p for n, l, p in zones if n == net and l == "F"]
        for rp in lst:
            ref, num = rp.split(".")
            pd = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
            kx0, ky0, kx1, ky1 = dp._bbox(pd)
            x0, x1, y0, y1 = kx0 - ORIGIN_X, kx1 - ORIGIN_X, ORIGIN_Y - ky1, ORIGIN_Y - ky0
            cy = (y0 + y1) / 2
            best = None
            cx = (x0 + x1) / 2
            for p in areas:
                ax0, ax1 = min(q[0] for q in p), max(q[0] for q in p)
                ay0, ay1 = min(q[1] for q in p), max(q[1] for q in p)
                bx0, bx1 = max(x0, ax0) + 0.05, min(x1, ax1) - 0.05
                by0, by1 = max(y0, ay0) + 0.05, min(y1, ay1) - 0.05
                if bx1 - bx0 >= 0.5 and not ay0 <= cy <= ay1:            # vertical bridge
                    d = cy - ay1 if cy > ay1 else ay0 - cy
                    e = ay1 - 0.3 if cy > ay1 else ay0 + 0.3
                    if best is None or d < best[0]:
                        best = (d, [(bx0, e), (bx1, e), (bx1, cy), (bx0, cy)])
                elif by1 - by0 >= 0.5 and not ax0 <= cx <= ax1:          # horizontal bridge
                    d = cx - ax1 if cx > ax1 else ax0 - cx
                    e = ax1 - 0.3 if cx > ax1 else ax0 + 0.3
                    if best is None or d < best[0]:
                        best = (d, [(e, by0), (cx, by0), (cx, by1), (e, by1)])
            if best and best[0] < 3.0:
                out.append((net, "F", best[1]))
    return out


def zone_pad_check(board, zones):
    """Every charger pad that the frame's copper areas served must still touch its zone (caps spread for assembly)."""
    miss = []
    for net, lst in CHG_ZONE_PADS.items():
        polys = [kpts(p) for n, l, p in zones if n == net and l == "F"]
        for rp in lst:
            ref, num = rp.split(".")
            pd = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
            x0, y0, x1, y1 = dp._bbox(pd)
            pts = [((x0 + x1) / 2, (y0 + y1) / 2), (x0, y0), (x1, y0), (x0, y1), (x1, y1)]
            if not any(dp._in_poly(poly, x, y) for poly in polys for x, y in pts):
                miss.append(rp)
    print(f"  charger zone pads off their zone: {miss or 'none'}")
    return miss


def vbus_route(board):
    """VBUS (3.2 A) hand route (routing step 1): J1's two VBUS pin locations (A9 / B4 and A4 / B9) each get a 0.5 mm
    F.Cu neck east to 2 vias (above the F.Cu GND path), a 1.0 mm B.Cu track joins them and runs down under the GND path
    to the charger's VBUS zone (C1, U1 pins 24 / 1), where 3 vias come up: 4 / 3 vias at the ends (~1 A each)."""
    lo, hi = pad_xy(board, "J1", "A9"), pad_xy(board, "J1", "A4")
    c1 = pad_xy(board, "C1", "1")
    xa, xb = lo[0] + 1.7, lo[0] + 2.6                  # via columns east of the pin row
    bx = lo[0] + 3.3                                   # B.Cu run 1 mm inside the tab / body edge fillet
    tracks = [("VBUS", 0.5, [lo, (xb, lo[1])], "F"), ("VBUS", 0.5, [hi, (xb, hi[1])], "F")]
    vias = [("VBUS", x, y) for x in (xa, xb) for y in (lo[1], hi[1])]
    zx, zy = c1[0] - 1.1, c1[1]                        # charger end: vias in the VBUS zone, west of C1's VBUS pad
    cv = [(zx, zy + 0.4), (zx, zy - 0.4), (zx + 0.85, zy + 1.05)]   # third via clear of C1's envelope
    vias += [("VBUS", x, y) for x, y in cv]
    tracks += [("VBUS", 1.0, [(xa, hi[1]), (bx, hi[1])], "B"), ("VBUS", 1.0, [(xa, lo[1]), (bx, lo[1])], "B"),
               ("VBUS", 1.0, [(bx, hi[1]), (bx, zy + 2.0), (zx + 0.4, zy + 2.0), (zx, zy + 1.6), (zx, zy - 0.4)], "B"),
               ("VBUS", 1.0, [(zx, zy + 0.4), (zx + 0.85, zy + 1.05)], "B")]
    return [], tracks, vias


def fast_hand_routes(board):
    """Routing step 3 hand routes (user 1 Dec), drawn before the plane fan-out so the GND stubs keep clear of them:
    * USB D+ / D- (Pico underside TP3 / TP2 -> J3): both on F.Cu, side by side, no vias: below the Pico's pin 1, up
      beside J3, across above J3's body (VSYS moved up out of this corridor) and straight down into J3's pins (J3 can
      only be entered from above, between its mounting tabs). D- 27.3 mm, D+ 26.1 mm.
    * crystal XOUT: U6 pin 26 -> Y1 pad 2 on F.Cu next to XIN, no vias."""
    dm, dp = pad_xy(board, "U3", "TP2"), pad_xy(board, "U3", "TP3")
    jm, jp = pad_xy(board, "J3", "2"), pad_xy(board, "J3", "3")
    top = jm[1] + 0.77                                 # J3 pin top edge (pads 1.55 mm tall)
    # vertical runs 0.35 mm further off the Pico edge (user 2 Dec; J3's mounting pad limits it): room for Pico pin 2's
    # escape via (CHG_PG)
    tracks = [("USB_DM", 0.2, [dm, (dm[0], -34.0), (-3.6, -34.0), (-3.6, -29.25), (jm[0], -29.25), (jm[0], top)], "F"),
              ("USB_DP", 0.2, [dp, (dp[0], -33.45), (-4.05, -33.45), (-4.05, -28.8), (jp[0], -28.8), (jp[0], top)], "F")]
    xo, y2 = pad_xy(board, "U6", "26"), pad_xy(board, "Y1", "2")
    tracks.append(("IMU2_XOUT", 0.2, [xo, (xo[0] + 1.54, xo[1]), (y2[0] - 0.6, y2[1] + 0.3)], "F"))   # Y1 at 90: pads lie across
    return [], tracks, []


def b_cu_5v1(board):
    """Boost output 5V1 (2.44 A) to the Pi connector J2 on B.Cu (user 1 Dec): 3 vias (~1 A each) in a F.Cu 5V1 area
    below the output caps' 5V1 strip under C23 (boost_zones; clear of the holder's + contact on B.Cu), a 1.0 mm B.Cu
    track down past the deck headers (SMD, top) and along the bottom edge to J2 pin 1 (through hole)."""
    cx, cy = pad_xy(board, "C23", "1")
    jx, jy = pad_xy(board, "J2", "1")
    vy = cy - 2.6                                      # 0.6 mm below the strip's lower edge (cy - 2.0)
    vx = [cx - 0.9, cx, cx + 0.9]
    zones = [("5V1", "F", [(cx - 1.45, vy - 0.55), (cx + 1.45, vy - 0.55), (cx + 1.45, cy - 1.9),
                           (cx - 1.45, cy - 1.9)])]
    lane_y = jy + 2.6                                  # B.Cu run 2.6 mm above J2's pins, then down to pin 1
    tracks = [("5V1", 1.0, [(vx[0], vy), (vx[-1], vy)], "B"),
              ("5V1", 1.0, [(vx[1], vy), (cx + 2.55, vy), (cx + 2.55, lane_y), (jx + 1.2, lane_y), (jx, lane_y - 1.2),
                            (jx, jy)], "B")]             # down at x cx + 2.55: clear of the holder's NPTH peg
    vias = [("5V1", x, vy) for x in vx]
    return zones, tracks, vias


def in2_bat(board):
    """In2 BAT copper (user 2 Dec: In2 no longer a full BAT plane, it also carries signals). KiCad coordinates:
    * east band, 5.5 mm (boost input ~4.6 A peak; 0.5 oz inner): the cell's + contact island -> the boost's BAT vias
      (L3, C20 / C21, U7 VIN);
    * a 3.2 mm strip (charge current 2.8 A, BATFET discharge) under the Pico (no vias there) to the charger's BAT vias
      (U1 pins 13 / 14, C5), passing over R15's BAT via (VBAT / 2 divider);
    * the charger end: an area round its BAT vias. Zones fill round the other nets' vias; the rest of In2 is GND."""
    G = lambda pts: [(x - ORIGIN_X, ORIGIN_Y - y) for x, y in pts]
    isl = pad_xy(board, "BT1", 1)
    ix, iy = isl[0] + ORIGIN_X, ORIGIN_Y - isl[1]
    band = [(154.4, 98.9), (ix - 5.5, 98.9), (ix - 5.5, iy - 5.6), (ix + 5.5, iy - 5.6), (ix + 5.5, iy + 5.6),
            (ix - 5.5, iy + 5.6), (ix - 5.5, 104.4), (154.4, 104.4)]
    r15 = (lambda q: (q[0] + ORIGIN_X, ORIGIN_Y - q[1]))(pad_xy(board, "R15", 1))
    path = [(156.0, 101.6), (127.0, 101.6), (r15[0] + 0.7, r15[1] + 0.3), (108.8, 120.2)]
    hw = 1.6
    quads = []
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L
        nx, ny = -uy, ux
        a0, b0 = (ax - ux * hw, ay - uy * hw), (bx + ux * hw, by + uy * hw)
        quads.append([(a0[0] + nx * hw, a0[1] + ny * hw), (b0[0] + nx * hw, b0[1] + ny * hw),
                      (b0[0] - nx * hw, b0[1] - ny * hw), (a0[0] - nx * hw, a0[1] - ny * hw)])
    chg = [(105.9, 117.9), (111.0, 117.9), (111.0, 123.0), (105.9, 123.0)]
    return [("BAT", "I", G(p)) for p in [band, chg] + quads]


def power_copper(board):
    z1, t1, v1 = frame_copper(board)
    z2, t2, v2 = esc_layout(board)
    z3, t3, v3 = b_cu_5v1(board)
    z4, t4, v4 = vbus_route(board)
    z5, t5, v5 = fast_hand_routes(board)
    zones, tracks, vias = z1 + z2 + z3 + z4 + z5, t1 + t2 + t3 + t4 + t5, v1 + v2 + v3 + v4 + v5
    zones += zone_bridges(board, zones)
    zone_pad_check(board, zones)
    zones += in2_bat(board)
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
    for net, w, pts, l in tracks:
        dp._add_track(board, net, w, kpts(pts), lay[l])
    for net, x, y in vias:
        dp._add_via(board, net, *K(x, y))
    # BQ25606 exposed pad (pin 25, GND): 3 x 3 thermal vias at 0.9 mm pitch (user 2 Dec; datasheet 12.1 item 7:
    # sufficient thermal vias under the IC to the GND planes); the board's 0.6 / 0.3 mm via (min hole 0.3 mm)
    ex, ey = pad_xy(board, "U1", "25")
    for dx in (-0.9, 0.0, 0.9):
        for dy in (-0.9, 0.0, 0.9):
            dp._add_via(board, "GND", *K(ex + dx, ey + dy))
    z3, v3 = holder_islands(board, zones)
    for net, x, y in v3:
        dp._add_via(board, net, *K(x, y))
    zones = zones + z3
    skip = {("BT1", "1"), ("BT1", "2")} | {("U8", str(n)) for n in (1, 2, 3, 4, 5)} | {("C26", "1")} | \
           {("U1", n) for n in ("6", "9", "17", "18")} | {("U7", "5"), ("U2", "2"), ("C5", "1"), ("U9", "2"), ("U9", "5"), ("U4", "2"), ("U4", "4"), ("U5", "3"), ("U1", "13"), ("U1", "14"), ("U1", "25")}
    dp.FRAME_FANOUT_N = FANOUT_N
    avoid = [(n, kpts(p)) for n, l, p in zones if l != "I"]   # In2 areas fill round the vias
    under = {("U3", "TP1"), ("U3", "SWD_GND")}        # pads that are under the Pico module themselves
    n_f, failed = dp.plane_fanout(board, nets=PLANES, avoid=avoid, skip=skip | under, keepout=via_keepout(board))
    others = {(fp.GetReference(), p.GetNumber()) for fp in board.GetFootprints() for p in fp.Pads()} - under
    n2, f2 = dp.plane_fanout(board, nets=PLANES, avoid=avoid, skip=others, keepout=via_keepout(board, skip=("U3",)))
    n_f, failed = n_f + n2, failed + f2
    print(f"  power copper: {len(zones)} zones, {len(tracks)} stubs, {len(vias)} vias; plane vias {n_f}, "
          f"no via found for {failed or 'none'}")
    return zones


def decoupling_pairs(board, reach=6.0):
    """Decoupling caps and their IC pins: a 2-pad C with one pad on GND, paired with the nearest IC (U*) pin of the
    same net within `reach` mm. The router routes these first, after the power copper (ROUTING_GUIDELINES 1.4)."""
    ics = [(fp.GetReference(), p.GetNumber(), p.GetNetname(), pad_xy(board, fp.GetReference(), p.GetNumber()))
           for fp in board.GetFootprints() if fp.GetReference().startswith("U") for p in fp.Pads() if p.GetNumber()]
    out = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        pads = list(fp.Pads())
        if not ref.startswith("C") or len(pads) != 2 or "GND" not in {p.GetNetname() for p in pads}:
            continue
        sp = [p for p in pads if p.GetNetname() != "GND"][0]
        net, xy = sp.GetNetname(), pad_xy(board, ref, sp.GetNumber())
        cand = [(math.dist(xy, q), r, n) for r, n, nn, q in ics if nn == net]
        if cand and min(cand)[0] <= reach:
            d, r, n = min(cand)
            out.append((d, [net, [r, n], [ref, sp.GetNumber()]]))
    return [p for _d, p in sorted(out)]


def add_decoupling(board, path):
    g = json.load(open(path))
    g["decouple"] = decoupling_pairs(board)
    json.dump(g, open(path, "w"))
    print(f"  decoupling pairs for the router: {len(g['decouple'])} "
          f"({', '.join(f'{c[0]}-{i[0]}.{i[1]}' for _n, i, c in g['decouple'])})")


def keepouts():
    x0, y0, x1, y1 = ANT_KEEPOUT
    return [{"pts": kpts([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), "layers": ["F", "I", "B"]}]


def pours(board, zones):
    """Planes and pours: F.Cu GND, In1 GND, In2 GND fill, B.Cu GND (priority 0); local power zones (In2 BAT copper
    included) priority 2, solid."""
    full = kpts(outline_pts())
    for p in board.FindFootprintByReference("U1").Pads():
        if p.GetNumber() in ("6", "9", "17", "18"):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    for p in board.FindFootprintByReference("J1").Pads():
        if p.GetNumber() == "SH":
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for p in board.FindFootprintByReference("BT1").Pads():           # cell contacts: solid, the full cell current
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for p in board.FindFootprintByReference("J4").Pads():            # ESC GND pins: solid into the GND copper
        if p.GetNumber() in ("3", "4"):
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    def zone(net, layer, pts, prio=0, solid=False, clr=0.25, poly=None):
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
        if poly is not None:                           # merged outline: KiCad units already
            for x, y in poly:
                ol.Append(pcbnew.VECTOR2I(int(x), int(y)))
        else:
            for x, y in pts:
                ol.Append(pcbnew.VECTOR2I(mm(x), mm(y)))
        board.Add(z)
    zone("GND", pcbnew.F_Cu, full, 0)
    zone("GND", pcbnew.In1_Cu, full, 0, clr=0.3)
    zone("GND", pcbnew.In2_Cu, full, 0, clr=0.3)        # In2: GND fill round the BAT copper and the In2 signals
    zone("GND", pcbnew.B_Cu, full, 0)
    # same-net areas on one layer that overlap (islands, the GND path, ESC / charger zones and their bridges) are
    # merged into one outline each: KiCad flags overlapping zones of one priority
    groups = {}
    for net, l, pts in zones:
        ps = pcbnew.SHAPE_POLY_SET()
        ps.NewOutline()
        for x, y in kpts(pts):
            ps.Append(mm(x), mm(y))
        groups.setdefault((net, l), []).append(ps)
    for (net, l), polys in groups.items():
        acc = polys[0]
        for ps in polys[1:]:
            acc.BooleanAdd(ps)
        for i in range(acc.OutlineCount()):
            ch = acc.Outline(i)
            pts_k = [(ch.CPoint(j).x, ch.CPoint(j).y) for j in range(ch.PointCount())]
            zone(net, {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In2_Cu}[l], None, 2, solid=True, poly=pts_k)


# block titles follow their parts (user 1 Dec): placed from the block's courtyards, not at fixed coordinates
# silkscreen text sizes (user 1 Dec, PLACEMENT_GUIDELINES 5): one size per category, never shrunk; a label that does
# not fit at its size is reported and discussed with the user. (height mm, stroke mm)
SILK = {"value": (0.7, 0.15),         # 0.7: the largest that fits between two 0603 at 2.55 mm (silk box 0.05 mm)
         "pin": (0.7, 0.15), "ic": (1.0, 0.15), "connector": (1.0, 0.15),
        "block": (1.2, 0.2), "board": (3.0, 0.5)}          # board title twice the earlier 1.5 mm (user 1 Dec)
# production method (user 1 Dec): "hand" (default) prints values / IC names on the silkscreen and the reference
# designators on Fab; "machine" swaps them. Both sit at the same spots, so both assembly PDFs always exist.
ASSEMBLY = os.environ.get("TB_ASSEMBLY", "hand")
# connector names, labelled like parts (aligned with their connector, above a horizontal one), before the block titles;
# J2 / J3 carry pin names above their pins, so their names go one step further out (block_title spots)
CONNECTOR_NAMES = [("Pi USB", ["J3"]), ("Pi 5V1", ["J2"])]
BLOCK_TITLES = [
    ("CHARGER", ["U1", "L1", "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "R3", "R4", "R5", "R6", "R7", "R8", "D1"]),
    ("PICO SWITCH", ["U2", "C9", "C10", "D2", "R9", "R10", "R11"]),
    ("BOOST 5V1", ["U7", "L3", "C20", "C21", "C22", "C23", "C24", "C25", "R24", "R25"]),
    ("ESC SWITCH + SENSE", ["U8", "C26", "R26", "R27", "R28", "U9", "C27", "C28"]),
    ("IMU BMI088", ["U4", "C12", "C14", "L2", "C30"]),     # (user 1 Dec: shorter title, fits at 1.2 mm)
    ("IMU2 BNO086 (SPI1)", ["U6", "Y1", "C15", "C16", "C17", "C18", "C19", "R17", "R18", "R19", "R20", "R21", "R22",
                            "R23", "TP1", "TP2"]),
    ("BARO (I2C)", ["U5", "C13", "R13", "R14"]),
    ("ADC", ["R29", "C29", "C11", "R15", "R16"]),  # RC filter / divider of the two ADC inputs (pins 31 / 32)
]


def block_title(board, text, refs, h=None, bold=True):
    """A block title next to its parts: candidate spots above, below, left and right of the block's courtyard box
    (centred, then flush with either end), in that order; silk_pass takes the first one that is free of pads, silk,
    labels and courtyards (and spirals round it if none is). Returns a silk_pass `fixed` entry (board coordinates)."""
    h = h or SILK["block"][0]
    boxes = []
    for fp in board.GetFootprints():
        if fp.IsFlipped() or fp.GetReference() not in refs:
            continue
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        boxes.append((pcbnew.ToMM(bb.GetLeft()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(bb.GetBottom()),
                      pcbnew.ToMM(bb.GetRight()) - ORIGIN_X, ORIGIN_Y - pcbnew.ToMM(bb.GetTop())))
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = 0.92 * h * len(text)                          # bold silk text: ~0.92 x height per character
    lo, hi = y0 - 0.5 - h / 2, y1 + 0.5 + h / 2
    spots = [(cx, hi), (x0 + w / 2, hi), (x1 - w / 2, hi), (cx, lo), (x0 + w / 2, lo), (x1 - w / 2, lo),
             (x0 - 0.5 - w / 2, cy), (x1 + 0.5 + w / 2, cy)]                      # above the block first (user 1 Dec)
    spots += [(x, y + (d if y == hi else -d)) for d in (1.0, 2.0, 3.0) for x, y in spots[:6]]   # further out
    # still above most of the block when its tallest part leaves no room: stepping down into the block's top band
    # (a free strip above a lower row, beside the tall part), before the spots below the block
    spots[3:3] = [(x, hi - d) for d in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0) for x in (x0 + w / 2, cx, x1 - w / 2)]
    # not over the holder's contact via islands (vias are no pads to silk_pass; a title there is printed on the via
    # field): the islands' full extent, BT1 pad +- 5.5 mm (holder_islands), + 0.1 mm
    isl = [(lambda q: (q[0] - 5.6, q[1] - 5.6, q[0] + 5.6, q[1] + 5.6))(pad_xy(board, "BT1", n)) for n in (1, 2)]
    spots = [(x, y) for x, y in spots if not any(x - w / 2 < b[2] and b[0] < x + w / 2 and y - h / 2 < b[3]
                                                 and b[1] < y + h / 2 for b in isl)]
    return (text, "F", [round(x, 2) for x, _ in spots], [round(y, 2) for _, y in spots], h, bold, 0)


def silk(board):
    """Hand-assembly silkscreen (AGENTS.md 5a) through the frame's silk_pass: values, pin-1 dots, cathode bars,
    connector pin functions, block titles, board name / revision. Board coordinates for `fixed`."""
    rev = f"V{D.REVISION.replace('.', '')}"
    labels = {"BT1": "", "J1": "", "J4": "", "U3": "", "H1": "", "D1": "RED", "J2": "", "J3": "",          # J2 / J3: CONNECTOR_NAMES
              "SW1": "", "TH1": "NTC", "P1": "DECK P1", "P2": "DECK P2", "R28": "5mR", "TP1": "BOOT", "TP2": "GND",
              "U8": "U8 TPS22998", "U9": "U9 MCP6C04", "U1": "U1 BQ25606", "U7": "U7 TPS61235P", "U2": "U2",   # U2 TPS22810 under the PICO SWITCH title
              "U4": "U4 BMI088", "U5": "U5 BMP581", "U6": "U6 BNO086",
              }
    labels.update({r: "DNP" for r in D.DNP})     # not-populated parts print DNP, no value (user 1 Dec, AGENTS.md 5a)
    # value position (user 1 Dec, AGENTS.md 5a): along the part's direction, a vertical part's value to its left
    # (rotated), a horizontal part's value above it; silk_pass falls back to the nearest free spot when that is taken
    prefer = {}
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if (re.match(r"[RCL]\d+$", r) or (re.match(r"D\d+$", r) and len(list(fp.Pads())) == 2)) and not fp.IsFlipped():
            v = SILK["value"][0]
            prefer[r] = ("left", 90, v) if round(fp.GetOrientationDegrees()) % 180 == 90 else ("up", 0, v)
    # ICs: name at the nearest free spot, horizontal (user 1 Dec: their caps sit on the IC's sides)
    # connectors and test pads are labelled like parts: along their direction (pad rows), left of a vertical one
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if r[:1] in "JP" or r[:2] in ("TH", "TP"):
            pp = [pcbnew.ToMM(p.GetPosition().y) for p in fp.Pads()], [pcbnew.ToMM(p.GetPosition().x) for p in fp.Pads()]
            vert = max(pp[0]) - min(pp[0]) > max(pp[1]) - min(pp[1])
            c = SILK["connector"][0]
            prefer[r] = ("left", 90, c) if vert else ("up", 0, c)
    pin = SILK["pin"][0]
    pad_labels = [("J4", n, D.ESC_PAD_ROLE[n], "F", pin) for n in (1, 2, 3, 4)]
    pad_labels += [("SW1", 1, "ON", "F", pin), ("SW1", 3, "OFF", "F", pin)]
    # review decision 19: power pins named on the deck headers (P1: 3V3 / GND, P2: VSYS)
    pad_labels += [("P1", 1, "3V3", "F", pin), ("P1", 10, "GND", "F", pin), ("P2", 9, "VSYS", "F", pin)]
    # antenna keep-out marked on the silkscreen (user 1 Dec): its outline (silk-box line) and the name in the strip
    # past the Pico's end, where it stays visible with the module fitted
    x0, y0, x1, y1 = ANT_KEEPOUT
    dp.poly(board, [V(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], pcbnew.F_SilkS, SILK_BOX[1])
    fixed = [("ANTENNA", "F", (x0 + x1) / 2, (y1 + 17.8) / 2, SILK["block"][0], True, 0)]
    # board title (name + revision), mid top; the same on the bottom (mirrored)
    fixed += [(f"PICO 2W TEST BOARD {rev}", "F", 0.0, 31.0, SILK["board"][0], True, 0),
             (f"PICO 2W TEST BOARD {rev}", "B", 0.0, 14.0, SILK["board"][0], True, 0),
             ("18650: + toward the ESC", "B", 0.0, -25.0, SILK["block"][0], True, 0),   # bottom block note
             # MOTOR vertical beside the motor mount: agreed exception to the horizontal titles (user 1 Dec), the arm
             # leaves 4.75 mm between the ESC seat and the motor
             ("MOTOR", "F", ESC_OUT_X + 3.6, ARM_Y, SILK["block"][0], True, 90),
             ("FLOW DECK V2 (front ^)", "F", DECK_C[0], DECK_C[1] + 11.5, SILK["block"][0], True, 0)]   # above the deck
    late = [block_title(board, t, r, SILK["connector"][0], bold=False) for t, r in CONNECTOR_NAMES]   # like parts
    late += [block_title(board, *bt) for bt in BLOCK_TITLES]
    # IC names horizontal only (user 1 Dec); one that finds no horizontal spot is reported for review
    horizontal = {fp.GetReference() for fp in board.GetFootprints() if fp.GetReference()[:1] == "U"}
    # stock silkscreen body marks of the passives removed (user 1 Dec): the value label identifies the part, and the
    # marks would leave no room for a value on the border between stacked parts; diode / LED polarity marks stay
    n_marks = 0
    for fp in board.GetFootprints():
        if re.match(r"[RCL]\d+$", fp.GetReference()) or boxed_ic(fp):
            for it in [it for it in fp.GraphicalItems() if it.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)
                       and it.GetClass() != "PCB_TEXT"]:
                fp.Remove(it)
                n_marks += 1
    print(f"  passive body silk marks removed: {n_marks}")
    anchor = silk_boxes(board)
    record = {}
    failed = dp.silk_pass(board, outline_pts(), labels=labels, dnp=D.DNP, fixed=fixed, pad_labels=pad_labels, late=late,
                        prefer=prefer, horizontal=horizontal, record=record,
                        fixed_sizes={k: SILK[k][0] for k in ("value", "ic", "connector", "pin")}, ink_box=True,
                        anchor=anchor,
                        no_pin1={"BT1", "J1", "SW1", "J4", "H1", "R28"},   # R28: symmetric shunt, no pin 1,
                        pin_rows=[("J2", {1: "5V1", 2: "GND"}, "F"), ("J3", {1: "GND", 2: "D-", 3: "D+", 4: "GND"}, "F")])
    titles = {t for t, *_ in BLOCK_TITLES} | {"MOTOR", "FLOW DECK V2 (front ^)", "18650: + toward the ESC", "ANTENNA"}
    for t in board.Drawings():                         # title strokes per SILK (bold text would be 0.2 x height)
        if t.GetClass() == "PCB_TEXT" and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            k = "board" if "TEST BOARD" in t.GetText() else "block" if t.GetText() in titles else None
            if k:
                t.SetTextThickness(pcbnew.FromMM(SILK[k][1]))
    off = []                                           # labels that could not take their rule spot (for review)
    for ref, (side, ang, _s) in prefer.items():
        t = record.get(ref)
        fp = board.FindFootprintByReference(ref)
        if t is None or fp is None:
            continue
        bb = fp.GetBoundingBox(False, False)
        p = t.GetPosition()
        ok = round(t.GetTextAngleDegrees()) % 180 == ang % 180 and (
            (side == "up" and p.y < bb.GetTop()) or (side == "left" and p.x < bb.GetLeft()) or
            (side == "down" and p.y > bb.GetBottom()) or (side == "right" and p.x > bb.GetRight()))
        if not ok:
            off.append(ref)
    print(f"  labels off their rule spot (placed at the nearest free spot): {sorted(off) or 'none'}")
    pin1_clear_of_boxes(board)
    designators(board, record)
    return failed


def pin1_clear_of_boxes(board, clr=0.1):
    """A pin-1 dot that touches its IC's silk box moves diagonally outward until it is `clr` clear of the box."""
    boxes = {}
    for fp in board.GetFootprints():
        if boxed_ic(fp):
            for it in fp.GraphicalItems():
                if it.GetLayer() == pcbnew.F_SilkS and it.GetClass() == "PCB_SHAPE" and it.GetShape() == pcbnew.SHAPE_T_RECT:
                    b = it.GetBoundingBox()
                    boxes[fp.GetReference()] = (pcbnew.ToMM(b.GetLeft()), pcbnew.ToMM(b.GetTop()),
                                                pcbnew.ToMM(b.GetRight()), pcbnew.ToMM(b.GetBottom()))
    moved = []
    for d in board.Drawings():
        if d.GetClass() != "PCB_SHAPE" or d.GetLayer() != pcbnew.F_SilkS or d.GetShape() != pcbnew.SHAPE_T_CIRCLE:
            continue
        c = d.GetCenter()
        cx, cy = pcbnew.ToMM(c.x), pcbnew.ToMM(c.y)
        r = pcbnew.ToMM(d.GetRadius()) + pcbnew.ToMM(d.GetWidth()) / 2
        for ref, (x0, y0, x1, y1) in boxes.items():
            if not (x0 - r - clr - 1.0 < cx < x1 + r + clr + 1.0 and y0 - r - clr - 1.0 < cy < y1 + r + clr + 1.0):
                continue
            def gap(x, y):
                return math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) - r
            if gap(cx, cy) >= clr:
                break
            ux = -1 if cx < (x0 + x1) / 2 else 1
            uy = -1 if cy < (y0 + y1) / 2 else 1
            k = 0.0
            while gap(cx + ux * k, cy + uy * k) < clr and k < 1.5:
                k += 0.02
            d.Move(pcbnew.VECTOR2I(pcbnew.FromMM(ux * k), pcbnew.FromMM(uy * k)))
            moved.append(ref)
            break
    print(f"  pin-1 dots moved clear of the IC silk boxes: {moved or 'none'}")


def boxed_ic(fp):
    """ICs that get a silk box round their pads instead of their stock outline (user 1 Dec); the Pico module keeps
    its own outline (it marks where the module sits)."""
    return re.match(r"U\d+$", fp.GetReference()) is not None and fp.GetReference() != "U3" and not fp.IsFlipped()


SILK_BOX = (float(os.environ.get("TB_SILK_OFF", "0.05")), 0.1)   # passives' silk box: offset from the pads, line (mm)


def silk_boxes(board):
    """Tight silkscreen box round each passive's pads (user 1 Dec): a rectangle SILK_BOX[0] outside the pad extents,
    line SILK_BOX[1] wide, part of the footprint (replaces the stock body marks). Returns {ref: outer box in mm,
    KiCad coordinates}, the anchor its value label is placed from (0.1 mm out)."""
    off, w = SILK_BOX
    out, n = {}, 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        passive = re.match(r"[RCL]\d+$", ref) and not fp.IsFlipped()      # any pad count (shunt R28: 4)
        if not (passive or boxed_ic(fp)):
            continue
        bs = [p.GetBoundingBox() for p in fp.Pads()]
        x0 = pcbnew.ToMM(min(b.GetLeft() for b in bs)) - off - w / 2
        y0 = pcbnew.ToMM(min(b.GetTop() for b in bs)) - off - w / 2
        x1 = pcbnew.ToMM(max(b.GetRight() for b in bs)) + off + w / 2
        y1 = pcbnew.ToMM(max(b.GetBottom() for b in bs)) + off + w / 2
        s = pcbnew.PCB_SHAPE(fp, pcbnew.SHAPE_T_RECT)
        s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
        s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(pcbnew.FromMM(w))
        fp.Add(s)
        if passive:                                   # value labels are placed from the passives' boxes
            out[ref] = (x0 - w / 2, y0 - w / 2, x1 + w / 2, y1 + w / 2)
        n += 1
    print(f"  silk boxes: {n} ({len(out)} passives, {n - len(out)} ICs)")
    return out


def designators(board, record):
    """Reference designators at the spot of each part's value / name label (silk_pass record; connector names from
    CONNECTOR_NAMES), same angle and size, on the other layer: hand assembly -> values on the silkscreen, designators on
    Fab; machine assembly -> swapped. Parts without a label keep their designator on Fab at the part."""
    texts = {t.GetText(): t for t in board.Drawings() if t.GetClass() == "PCB_TEXT"}
    for name, refs in CONNECTOR_NAMES:
        if name in texts:
            record[refs[0]] = texts[name]
    silk_on = {"hand": False, "machine": True}[ASSEMBLY]
    for ref, t in record.items():
        fp = board.FindFootprintByReference(ref)
        if fp is None:
            continue
        side_b = fp.IsFlipped()
        silk, fab = (pcbnew.B_SilkS, pcbnew.B_Fab) if side_b else (pcbnew.F_SilkS, pcbnew.F_Fab)
        f = fp.Reference()
        f.SetVisible(True)
        f.SetTextSize(t.GetTextSize())
        f.SetTextThickness(t.GetTextThickness())
        f.SetTextAngleDegrees(t.GetTextAngleDegrees())
        f.SetMirrored(t.IsMirrored())
        f.SetPosition(t.GetPosition())
        f.SetLayer(silk if silk_on else fab)
        t.SetLayer(fab if silk_on else silk)
    for fp in board.GetFootprints():                   # one designator per part: hide the in-body "${REFERENCE}" copy
        dup = [it for it in fp.GraphicalItems() if it.GetClass() == "PCB_TEXT" and
               it.GetText() in ("${REFERENCE}", "%R") and it.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab)]
        for it in dup:                                 # (SetVisible does not persist on footprint texts)
            fp.Remove(it)
    print(f"  designators: {len(record)} at their value / name spots ({ASSEMBLY} assembly: "
          f"{'designators' if silk_on else 'values'} on the silkscreen)")


def silk_sample():
    """Review sample (stage `sample`): two horizontal 0603 parts stacked and two vertical side by side at the smallest
    pitch where each value fits 0.1 mm above its part's silk box (SILK_BOX) with 0.15 mm to the next box, labelled by
    the board's own silk_pass rules. Placed on a copy of the board in an empty area beyond its edge (x 70..90, y
    20..33; nothing is removed from the board: the KiCad bindings break after Remove). -> build/silk_sample.kicad_pcb"""
    path = os.path.join(BUILD, "silk_sample.kicad_pcb")
    board = build_board(path)
    off, w = SILK_BOX
    ink = SILK["value"][0] * 1.2 + SILK["value"][1]
    pitch = round(0.95 + 2 * (off + w) + 0.1 + ink + 0.15 + 0.05, 2)       # 0603 pads 0.95 mm across the stack
    X, Y = 74.0, 27.0
    for ref, val, x, y, rot in (("R91", "4.7k", X, Y, 0), ("R92", "10k", X, Y - pitch, 0),
                                ("C91", "100n", X + 9, Y - 1, 90), ("C92", "22p", X + 9 + pitch, Y - 1, 90)):
        f = place_part(board, ref, "Resistor_SMD:R_0603_1608Metric", val, x, y, rot, "F")
        for it in [it for it in f.GraphicalItems() if it.GetLayer() == pcbnew.F_SilkS and it.GetClass() != "PCB_TEXT"]:
            f.Remove(it)
    area = [(X - 4, Y - pitch - 3), (X + 16, Y - pitch - 3), (X + 16, Y + 3.5), (X - 4, Y + 3.5)]
    dp.poly(board, [V(*q) for q in area], pcbnew.Dwgs_User, 0.05)
    anchor = {r: b for r, b in silk_boxes(board).items() if r in ("R91", "R92", "C91", "C92")}
    prefer = {"R91": ("up", 0, 0.8), "R92": ("up", 0, 0.8), "C91": ("left", 90, 0.8), "C92": ("left", 90, 0.8)}
    labels = {fp.GetReference(): "" for fp in board.GetFootprints()}
    labels.update({"R91": "4.7k", "R92": "10k", "C91": "100n", "C92": "22p"})
    dp.silk_pass(board, area, labels=labels, prefer=prefer, anchor=anchor, no_pin1={fp.GetReference() for fp in board.GetFootprints()},
                 fixed_sizes={k: SILK[k][0] for k in ("value", "ic", "connector", "pin")}, ink_box=True,
                 fixed=[(f"stacked / side by side: {pitch} mm pitch", "F", X + 6, Y + 2.6, 0.5, False, 0)])
    board.Save(path)
    print(f"  silk sample: pitch {pitch} mm, silk box offset {off} mm, line {w} mm -> {path}")


def build(stage):
    os.makedirs(BUILD, exist_ok=True)
    if stage == "sample":
        return silk_sample()
    pcb = os.path.join(PRJ, f"{D.PROJECT}.kicad_pcb")
    pro_p = os.path.join(PRJ, f"{D.PROJECT}.kicad_pro")
    dp.write_project(pro_p, ("BAT", "VBUS", "PMID", "SW_CHG", "SYS", "VSYS*", "5V1", "SW_BST", "ESC_*"))
    # OSH Park: 0.254 mm plated hole to inner copper -> 0.26 mm hole clearance everywhere (custom rule), except the
    # stock GCT USB4105 land pattern (J1), approved as a rule exception for the frame's J10 (2026-11-30). A custom rule
    # cannot go below the board minimum, so the board minimum is 0.15 and the 0.26 lives in the rule file.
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
        return dp.finish(board, pcb, D.PROJECT, refill=False, prune_vias=False)
    zones = power_copper(board)
    if stage == "geom":
        if os.environ.get("TB_FIXED"):                 # incremental: routes of earlier runs become fixed copper
            dp.import_routes(board, os.environ["TB_FIXED"])
        dp.export_geom(board, nets, os.path.join(BUILD, f"{TB_GEOM_NAME}_geometry.json"), power=set(D.POWER_NETS),
                       keepouts=keepouts(), areas=[{"net": n, "layer": l, "pts": kpts(p)} for n, l, p in zones],
                       extra={n: {"width": w, "via_cost": 8.0} for n, w in WIDTHS.items()},
                       planes=PLANES, grid=0.05, widths={"signal": 0.2, "power": 0.5, "GND": 0.4}, diag=0.0,
                       margins=(6.0, 15.0, 40.0, 90.0))
        add_decoupling(board, os.path.join(BUILD, f"{TB_GEOM_NAME}_geometry.json"))
        gp = os.path.join(BUILD, f"{TB_GEOM_NAME}_geometry.json")   # no router vias under parts (rule 22)
        g = json.load(open(gp))
        g["via_keepouts"] = [list(b) for b in via_keepout(board)]
        json.dump(g, open(gp, "w"))
        return dp.finish(board, pcb, D.PROJECT, refill=False, prune_vias=False)
    if stage == "finish":
        dp.import_routes(board, os.environ.get("TB_ROUTES") or os.path.join(HERE, "routes.json"))   # TB_ROUTES: pour preview
        print(f"  GND stitching vias: {dp.stitch_vias(board, spacing=4.0, avoid=[kpts(p) for _n, _l, p in zones] + [kpts([(ANT_KEEPOUT[0] - 0.6, ANT_KEEPOUT[1] - 0.6), (ANT_KEEPOUT[2] + 0.6, ANT_KEEPOUT[1] - 0.6),
                                  (ANT_KEEPOUT[2] + 0.6, ANT_KEEPOUT[3] + 0.6), (ANT_KEEPOUT[0] - 0.6, ANT_KEEPOUT[3] + 0.6)])])}")
        pours(board, zones)
        return dp.finish(board, pcb, D.PROJECT, prune_vias=False)


if __name__ == "__main__":
    print(build((sys.argv[1:] or ["place"])[0]))
