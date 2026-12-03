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
#   [2]  sensors at their buses: TMF8829 at the SPI1 pins (GP10-12, front -y), BMP581 at the I2C pins (GP20 / 21, front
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
_RT, _RB = 7.3, -6.9         # bottom row 0.15 lower: the 0805 C10 keeps 2 mm too, row stays aligned       # caps 2 mm from the sensors (user 3 Dec): ToF courtyard 3.1 + 2.0 + 1.55      # (user: more space) rows 0.5 mm further out, ToF 3.4 mm and camera 4 mm from the IMU      # top row on y 7.3 with the flow camera row (user 3 Dec)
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
    ("R7", "Resistor_SMD", "R_0603_1608Metric", (-26.2, _RY2), 270),             # TOF_EN pull-down at Pico GP0 (pad 1)
    ("R8", "Resistor_SMD", "R_0603_1608Metric", (-23.6, _RY2), 90),             # TOF_INT pull-up at Pico GP1 (pad 2)
    ("C9", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 2.125, _RB), 270),          # VIO (pin 9)
    ("C7", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 0.125, _RB), 270),          # VDD (pin 8)
    ("C10", "Capacitor_SMD", "C_0805_2012Metric", (_tx + 2.6, _RB), 270),          # 3V3 bulk
    ("R9", "Resistor_SMD", "R_0603_1608Metric", (1.31, _RY2), 90),               # TOF_CS pull-up at Pico GP9 (pad 12)
    # --- flow camera in the middle: supply pins +y (caps in the top row), SPI pins -y ---
    ("U5", "KD_Sensors", "PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB", PMW_C, ROT_PMW),
    # top row in pin order (VDD x -1.3, VDDIO -0.65, VREG 0): C11, C12, C13, C15, C14, all on y 7.3 (the 0805 C12 sets
    # the row: 2 mm from the camera); user 3 Dec: C12 / C13 swapped, the 100 nF C13 in line with VDDIO pin 3
    ("C11", "Capacitor_SMD", "C_0603_1608Metric", (_px - 6.275, _py + 7.3), 90),    # VDD 1V8 (pin 2)
    ("C12", "Capacitor_SMD", "C_0805_2012Metric", (_px - 3.775, _py + 7.3), 90),    # VDDIO bulk 10u
    ("C13", "Capacitor_SMD", "C_0603_1608Metric", (_px - 1.275, _py + 7.3), 90),    # VDDIO 100n (pin 3)
    ("C15", "Capacitor_SMD", "C_0603_1608Metric", (_px + 0.975, _py + 7.3), 90),    # VREG 100n (pin 4)
    ("C14", "Capacitor_SMD", "C_0603_1608Metric", (_px + 3.225, _py + 7.3), 90),     # VREG 4.7u
    ("R10", "Resistor_SMD", "R_0603_1608Metric", (_px + 1.95, _RY), 270),          # NRESET pull-up: straight up from pin 7 (C15 | C14)
    ("R11", "Resistor_SMD", "R_0603_1608Metric", (-3.77, _RY), 270),              # FLOW_CS pull-up at Pico GP26 (pad 31)
    # 1.8 V LDO at the rear above the barometer (user 3 Dec: swapped with SW1), caps in its row
    ("U6", "Package_TO_SOT_SMD", "SOT-23-5", (BMP_C[0], 9.5), 0),
    ("C16", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0] - 3.6, 9.5), 90),
    ("C17", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0] + 3.6, 9.5), 90),
    # --- BMP581 behind the IMU (user 3 Dec), C3 above (VDD), C18 below (VDDIO); I2C pull-ups at the Pico pins ---
    ("U3", "KD_Sensors", "Bosch_LGA-10_2x2mm_P0.5mm_BMP581", BMP_C, 0),
    ("C3", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0], BMP_C[1] + 4.1), 180),          # VDD (pin 10), +y side
    ("C18", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0], BMP_C[1] - 4.1), 180), # VDDIO (pin 1), -y side; turned by the air-wire check (C4 moved)
    ("R1", "Resistor_SMD", "R_0603_1608Metric", (8.9, _RY), 270),                # I2C SDA pull-up at Pico GP20 (pad 26)
    ("R2", "Resistor_SMD", "R_0603_1608Metric", (6.35, _RY), 270),                # I2C SCL pull-up at Pico GP21 (pad 27)
    # --- v01 positions: DShot series resistors under GP19..GP16 ---
    ("R3", "Resistor_SMD", "R_0603_1608Metric", (11.47, _RY), 90),
    ("R4", "Resistor_SMD", "R_0603_1608Metric", (14.05, _RY), 90),
    ("R5", "Resistor_SMD", "R_0603_1608Metric", (19.07, _RY), 90),
    ("R6", "Resistor_SMD", "R_0603_1608Metric", (21.65, _RY), 90),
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
    u1 = G.load_fp("KD_Modules", "RPi_Pico_2_W_SMD_Castellated")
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
    for ref, lib, fpn, xy, rot in BOTTOM:
        place_bottom(board, ref, lib, fpn, xy, rot)
    # SW1 BOOTSEL at the rear edge, bottom (v01); J9 SWD removed (the Pico 2 W's own SWD pads, user 3 Dec)
    ref, lib, fpn, _val, xy, rot = FC["bootsel"]
    xy = (xy[0] - 0.8, -7.0)                          # rear corner (-y; swapped with the LDO, user 3 Dec), up to the Pico pad row: its
                                                  # locating-boss NPTH goes through the board (user 3 Dec)
    place_bottom(board, ref, lib, fpn, xy, rot)
    G.text(board, "BOOT", VS(xy[0], xy[1] + 2.5), pcbnew.B_SilkS, 0.8, 0.15)
    add_models(board)
    electrical(board)
    return G.finish(board, PCB, D.PROJECT)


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


# 3V3 trunk on In2 (user 3 Dec): one strip polygon over the In2 GND pour (priority 1): main run along +y (y 5.2-7.6)
# from the LDO past the Pico 3V3 pad to the ToF, branch down to the L1 via, branch down the notch side to the ToF's
# bottom row. Fill keeps the edge clearance itself; foreign vias get their own clearance holes.
V3_STRIP = [(-24.5, 7.6), (13.6, 7.6), (13.6, -5.8), (8.0, -5.8), (8.0, -3.8), (11.6, -3.8), (11.6, 5.2),
            (-13.8, 5.2), (-13.8, -7.6), (-15.8, -7.6), (-15.8, 5.2), (-24.5, 5.2)]


def v3_strip(board):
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
    for p in V3_STRIP:
        ol.Append(VS(*p))
    board.Add(z)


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
    lay = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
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
    nv, failed = G.plane_fanout(board, nets=PLANES, skip=skip, keepout=courtyards(board))
    print(f"  plane fan-out: {nv} vias, failed {failed}")
    if "inc" in sys.argv:                     # incremental: the stored routes become fixed copper, route the misses
        G.import_routes(board, ROUTES)
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM.replace("fc2_", "fc2inc_"), power=D.POWER_NETS, planes=PLANES, grid=0.1,
                      diag=0.0, widths={"signal": 0.2}, extra={"1V8": {"width": 0.25}, "3V3": {"width": 0.3}})
        return
    if "geom" in sys.argv:
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM, power=D.POWER_NETS, planes=PLANES, grid=0.1, diag=0.0,
                      widths={"signal": 0.2},        # 0.65 / 0.7 mm-pitch ToF + flow pads (as the frame QFNs)
                      extra={"1V8": {"width": 0.25},   # < 110 mA; 0.4 cannot enter the TMF8829 VDDD pad
                             "3V3": {"width": 0.3}})   # routed now (no 3V3 plane): ToF ~117 mA peaks; 0.35 mm pads
    if "finish" in sys.argv:
        G.import_routes(board, ROUTES)
        if os.path.exists(ROUTES.replace("fc2_", "fc2inc_")):
            G.import_routes(board, ROUTES.replace("fc2_", "fc2inc_"))
        print(f"  GND stitching vias: {G.stitch_vias(board)}")
        zones(board)


if __name__ == "__main__":
    c = build()
    print("DRC", c)
