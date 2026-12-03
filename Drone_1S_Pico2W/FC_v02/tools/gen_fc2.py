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
BOTTOM = [
    # --- v01 sensors (spread to >= 0.5 mm courtyard gaps, review item 31) ---
    ("U2", "KD_Sensors", "Bosch_LGA-16_3x4.5mm_P0.5mm", (0.0, 0.0), 180),          # BMI088 at the CG (v01)
    ("C1", "Capacitor_SMD", "C_0603_1608Metric", (0.5, 4.0), 90),                  # BMI088 VDD (v01 3.45)
    ("C2", "Capacitor_SMD", "C_0603_1608Metric", (-0.5, -5.0), 0),                 # BMI088 VDDIO (decision 16)
    ("U3", "KD_Sensors", "Bosch_LGA-10_2x2mm_P0.5mm_BMP581", (-6.0, 0.0), 0),      # BMP581 (v01 BMP390 spot)
    ("C3", "Capacitor_SMD", "C_0603_1608Metric", (-6.0, 2.6), 180),                # (v01 2.1)
    ("L1", "Inductor_SMD", "L_0603_1608Metric", (-12.5, 4.7), 0),
    ("C4", "Capacitor_SMD", "C_0603_1608Metric", (-8.9, 4.7), 0),
    ("R1", "Resistor_SMD", "R_0603_1608Metric", (-2.6, 5.8), 0),
    ("R2", "Resistor_SMD", "R_0603_1608Metric", (-2.6, 7.9), 0),
    ("R3", "Resistor_SMD", "R_0603_1608Metric", (11.47, 10.4), 90),               # DShot, under GP19..GP16 (v01)
    ("R4", "Resistor_SMD", "R_0603_1608Metric", (14.01, 10.4), 90),
    ("R5", "Resistor_SMD", "R_0603_1608Metric", (19.09, 10.4), 90),
    ("R6", "Resistor_SMD", "R_0603_1608Metric", (21.63, 10.4), 90),
    # --- NEW: PMW3901 optical flow, front +y; supply pins up (+y), SPI down toward the TMF8829 / Pico SPI1 ---
    ("U5", "KD_Sensors", "PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB", (9.4, 3.4), ROT_PMW),
    ("C14", "Capacitor_SMD", "C_0603_1608Metric", (6.9, 9.0), 90),               # VREG 4.7u
    ("C15", "Capacitor_SMD", "C_0603_1608Metric", (9.1, 9.0), 90),                # VREG 100n
    ("C11", "Capacitor_SMD", "C_0603_1608Metric", (4.25, 5.45), 90),                # VDD 1V8
    ("C13", "Capacitor_SMD", "C_0603_1608Metric", (4.25, 1.7), 90),                # VDDIO
    ("C12", "Capacitor_SMD", "C_0805_2012Metric", (4.25, 9.3), 90),                # VDDIO bulk
    ("R10", "Resistor_SMD", "R_0603_1608Metric", (1.2, 8.6), 90),                  # NRESET pull-up
    ("R11", "Resistor_SMD", "R_0603_1608Metric", (-3.8, 10.05), 0),                  # FLOW_CS pull-up (on the GP26 path)
    # --- NEW: TMF8829 ToF, front -y; pad rows along x ---
    ("U4", "KD_Sensors", "ams_OLGA-18_5.7x2.9mm_P0.7mm_TMF8829", (9.4, -5.2), 90),
    ("C9", "Capacitor_SMD", "C_0603_1608Metric", (6.2, -1.8), 0),                  # VIO (pin 9, +y row)
    ("C8", "Capacitor_SMD", "C_0603_1608Metric", (10.2, -1.8), 0),                 # VDDD 1V8 (pin 14)
    ("C7", "Capacitor_SMD", "C_0603_1608Metric", (5.2, -8.25), 0),                 # VDD (pin 8, -y row)
    ("C6", "Capacitor_SMD", "C_0603_1608Metric", (8.75, -8.25), 0),                # VDDV
    ("C5", "Capacitor_SMD", "C_0603_1608Metric", (12.3, -8.25), 0),               # VDDC (pin 1)
    ("C10", "Capacitor_SMD", "C_0805_2012Metric", (4.0, -5.0), 90),                # 3V3 bulk
    ("R9", "Resistor_SMD", "R_0603_1608Metric", (5.6, -10.6), 180),                  # TOF_CS pull-up
    ("R7", "Resistor_SMD", "R_0603_1608Metric", (-19.5, -8.2), 0),                 # TOF_EN pull-down (GP0, rear)
    ("R8", "Resistor_SMD", "R_0603_1608Metric", (-19.5, -10.3), 180),                # TOF_INT pull-up (GP1, rear)
    # --- NEW: 1.8 V LDO ---
    ("U6", "Package_TO_SOT_SMD", "SOT-23-5", (-1.0, -8.6), 0),
    ("C16", "Capacitor_SMD", "C_0603_1608Metric", (-4.4, -8.6), 90),
    ("C17", "Capacitor_SMD", "C_0603_1608Metric", (2.4, -8.9), 90),
]


def place_bottom(board, ref, lib, fpn, xy, rot):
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
                        "Pico 2 W + BMI088 + BMP581 + TMF8829 ToF + PMW3901 flow; v01 outline and J1 / J2")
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
    # J9 SWD (DNP) and SW1 BOOTSEL at the rear edge, bottom (v01 positions; J9 opening to the rear edge)
    ref, fpn, _val, (x, y) = FC["swd"]
    fp = G.load_fp("Connector_JST", fpn)
    fp.SetReference(ref)
    fp.SetValue("SM03B-SRSS-TB")
    fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM)
    board.Add(fp)
    fp.Flip(fp.GetPosition(), True)
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(VS(x, y))
        sig = [p.GetPosition() for p in fp.Pads() if p.GetNumber() != "MP"]
        mp = [p.GetPosition() for p in fp.Pads() if p.GetNumber() == "MP"]
        if sum(v.x for v in mp) / len(mp) < sum(v.x for v in sig) / len(sig) and abs(mp[0].x - mp[1].x) < mm(0.01):
            break
    fp.Reference().SetLayer(pcbnew.B_Fab)
    fp.Value().SetVisible(False)
    ref, lib, fpn, _val, xy, rot = FC["bootsel"]
    place_bottom(board, ref, lib, fpn, xy, rot)
    G.text(board, "BOOT", VS(xy[0], xy[1] - 2.5), pcbnew.B_SilkS, 0.8, 0.15)
    electrical(board)
    return G.finish(board, PCB, D.PROJECT)


def electrical(board):
    if not ({"geom", "finish"} & set(sys.argv)):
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
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(VS(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(drill))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(board.FindNet(net))
        board.Add(v)
    print(f"  hand escapes: {len(R.TRACKS)} tracks, {len(R.VIAS)} vias")
    if "geom" in sys.argv:
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM, power=D.POWER_NETS)
    if "finish" in sys.argv:
        G.import_routes(board, ROUTES)
        print(f"  GND stitching vias: {G.stitch_vias(board)}")
        G.gnd_pours(board)


if __name__ == "__main__":
    c = build()
    print("DRC", c)
