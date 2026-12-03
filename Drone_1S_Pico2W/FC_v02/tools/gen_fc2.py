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
TMF_C, PMW_C, BMP_C = (6.85, -5.8), (-9.0, 0.0), (8.0, 4.0)
_tx, _ty = TMF_C
_px, _py = PMW_C
_ROW_M, _ROW_P = _ty - 1.04, _ty + 1.04          # TMF8829 pad rows (rot 90): -y row pins 1-8, +y row pins 9-16
BOTTOM = [
    # --- IMU at the CG ---
    ("U2", "KD_Sensors", "Bosch_LGA-16_3x4.5mm_P0.5mm", (0.0, 0.0), 180),          # BMI088 (v01)
    ("C1", "Capacitor_SMD", "C_0603_1608Metric", (0.5, 4.0), 90),                  # VDD, on the VDD pin's line (rule 15:
    # vertical against side T's L1 / C4: the v01 hand escape runs straight from the VDD pin into its pad)
    ("C2", "Capacitor_SMD", "C_0603_1608Metric", (-1.5, -5.9), 270),               # VDDIO (decision 16), on the pin-9 column, below the escape vias (rule 19)
    ("L1", "Inductor_SMD", "L_0603_1608Metric", (4.3, 4.0), 0),                    # 3V3 -> 3V3_SENS (IMU + baro)
    ("C4", "Capacitor_SMD", "C_0603_1608Metric", (4.3, 6.1), 0),
    # --- TMF8829 ToF at the SPI1 pins ---
    ("U4", "KD_Sensors", "ams_OLGA-18_5.7x2.9mm_P0.7mm_TMF8829", TMF_C, 90),
    ("C5", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 5.35, _ROW_M), 0),         # VDDC (pin 1)
    ("C6", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 5.35, _ROW_P), 0),         # VDDV (pin 16)
    ("C7", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 5.35, _ROW_M), 0),         # VDD (pin 8)
    ("C9", "Capacitor_SMD", "C_0603_1608Metric", (_tx - 5.35, _ROW_P), 0),         # VIO (pin 9)
    ("C8", "Capacitor_SMD", "C_0603_1608Metric", (_tx + 1.05, _ty + 3.8), 90),     # VDDD 1V8 (pin 14)
    ("C10", "Capacitor_SMD", "C_0805_2012Metric", (_tx + 4.6, _ty + 3.8), 0),      # 3V3 bulk, beside C8
    ("R7", "Resistor_SMD", "R_0603_1608Metric", (_tx, _ty - 4.0), 270),             # TOF_EN pull-down (pin 3)
    ("R8", "Resistor_SMD", "R_0603_1608Metric", (_tx + 2.3, _ty - 4.0), 90),      # TOF_INT pull-up (pin 4)
    ("R9", "Resistor_SMD", "R_0603_1608Metric", (_tx - 2.3, _ty - 4.0), 90),      # TOF_CS pull-up (pin 6)
    # --- PMW3901 flow behind the BMI088: supply pins +y (caps in a row above, each on its pin's line), SPI -y ---
    ("U5", "KD_Sensors", "PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB", PMW_C, ROT_PMW),
    ("C15", "Capacitor_SMD", "C_0603_1608Metric", (_px, _py + 5.6), 90),           # VREG 100n (pin 4)
    ("C13", "Capacitor_SMD", "C_0603_1608Metric", (_px - 2.6, _py + 5.6), 90),    # VDDIO (pin 3)
    ("C11", "Capacitor_SMD", "C_0603_1608Metric", (_px - 5.2, _py + 5.6), 90),     # VDD 1V8 (pin 2)
    ("C12", "Capacitor_SMD", "C_0805_2012Metric", (_px - 7.95, _py + 5.6), 90),     # VDDIO bulk
    ("C14", "Capacitor_SMD", "C_0603_1608Metric", (_px + 2.6, _py + 5.6), 90),    # VREG 4.7u
    ("R10", "Resistor_SMD", "R_0603_1608Metric", (_px + 5.2, _py + 5.6), 270),      # NRESET pull-up (pin 7)
    ("R11", "Resistor_SMD", "R_0603_1608Metric", (-3.77, 8.9), 180),              # FLOW_CS pull-up on GP26's line
    # 1.8 V LDO behind the PMW3901 (out of its SPI path), caps in its row
    ("U6", "Package_TO_SOT_SMD", "SOT-23-5", (-17.0, -6.5), 0),
    ("C16", "Capacitor_SMD", "C_0603_1608Metric", (-20.6, -6.5), 90),
    ("C17", "Capacitor_SMD", "C_0603_1608Metric", (-13.4, -6.5), 270),
    # --- BMP581 at the I2C pins (front +y), pull-ups beside it at the master side ---
    ("U3", "KD_Sensors", "Bosch_LGA-10_2x2mm_P0.5mm_BMP581", BMP_C, 0),
    ("C3", "Capacitor_SMD", "C_0603_1608Metric", (BMP_C[0], BMP_C[1] + 2.6), 180),
    ("R1", "Resistor_SMD", "R_0603_1608Metric", (11.0, 5.0), 90),
    ("R2", "Resistor_SMD", "R_0603_1608Metric", (13.05, 5.0), 270),
    # --- v01 positions: DShot series resistors under GP19..GP16 ---
    ("R3", "Resistor_SMD", "R_0603_1608Metric", (11.47, 10.4), 90),
    ("R4", "Resistor_SMD", "R_0603_1608Metric", (14.01, 10.4), 90),
    ("R5", "Resistor_SMD", "R_0603_1608Metric", (19.09, 10.4), 90),
    ("R6", "Resistor_SMD", "R_0603_1608Metric", (21.63, 10.4), 90),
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


PLANES = ("GND", "3V3")          # In1 GND plane; In2 = 3V3 fill + a third routing layer (as Pico2W_TestBoard); fanned out
G.GEOM_IN2 = True                # router.py (from Pico2W_TestBoard) routes F / In2 / B


def zones(board):
    """GND pour on F / B, solid GND plane on In1, 3V3 fill on In2 (round the In2 signal tracks)."""
    full = [VS(x, y) for x, y in G.fc_outline_pts()]
    for net, layer, clr in (("GND", pcbnew.F_Cu, 0.25), ("GND", pcbnew.In1_Cu, 0.3), ("3V3", pcbnew.In2_Cu, 0.3),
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
    # plane nets: a via beside every SMD pad (Bosch pads already escaped by hand are skipped)
    skip = {(r, p) for r in ("U2", "U3") for n_, conns in nets.items() for (rr, p) in conns if rr == r}
    nv, failed = G.plane_fanout(board, nets=PLANES, skip=skip, keepout=courtyards(board))
    print(f"  plane fan-out: {nv} vias, failed {failed}")
    if "inc" in sys.argv:                     # incremental: the stored routes become fixed copper, route the misses
        G.import_routes(board, ROUTES)
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM.replace("fc2_", "fc2inc_"), power=D.POWER_NETS, planes=PLANES, grid=0.1,
                      diag=0.0, widths={"signal": 0.2}, extra={"1V8": {"width": 0.25}})
        return
    if "geom" in sys.argv:
        G.BUILD = BUILD
        G.export_geom(board, nets, GEOM, power=D.POWER_NETS, planes=PLANES, grid=0.1, diag=0.0,
                      widths={"signal": 0.2},        # 0.65 / 0.7 mm-pitch ToF + flow pads (as the frame QFNs)
                      extra={"1V8": {"width": 0.25}})   # < 110 mA; 0.4 cannot enter the TMF8829 VDDD pad
    if "finish" in sys.argv:
        G.import_routes(board, ROUTES)
        if os.path.exists(ROUTES.replace("fc2_", "fc2inc_")):
            G.import_routes(board, ROUTES.replace("fc2_", "fc2inc_"))
        print(f"  GND stitching vias: {G.stitch_vias(board)}")
        zones(board)


if __name__ == "__main__":
    c = build()
    print("DRC", c)
