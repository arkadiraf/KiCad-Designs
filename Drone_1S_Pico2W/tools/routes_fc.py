"""FC hand routing (stage 3): escapes of the two 0.5 mm-pitch Bosch LGAs, imported by gen_pcb.py.

Design coordinates (scad: x forward, y left, mm), as seen from the TOP; the sensors sit on the bottom (B.Cu).

T(net, width, points..., layer="B")   track through the points
V(net, x, y, d=0.6, drill=0.3)        via

The router (router.py) works on a 0.2 mm grid with 0.2 mm clearance, so it cannot leave a 0.5 mm-pitch pad.
These stubs carry every sensor pin to a point the router can reach (a via, or a free stub end); the router
then joins them (it treats this copper as part of each net). Clearances here were laid out by hand for
>= 0.25 mm between foreign copper (DRC minimum 0.15, OSH Park 6 mil); KiCad DRC re-checks everything.

U2 BMI088 (rotated 180): signal row at y = -1.263 (x -1.5 .. 1.5 = pins 9..15), supply / GND row at y = +1.263
(pins 1..7 at x 1.5 .. -1.5), SCK pin 8 at x -2.012, INT1 pin 16 at x +2.012. Inside the package (between the
rows, under the body) two short bars tie the GND pins and the two SDO pins, with a tented GND via between them.
U3 BMP581: 2 x 2 mm, pads at +-0.5 / +-0.763 around (-6, 0).
"""
TRACKS, VIAS = [], []
W = 0.2          # escape width


def T(net, w, *pts, layer="B"):
    TRACKS.append((net, layer, w, pts))


def V(net, x, y, d=0.6, drill=0.3):
    VIAS.append((net, x, y, d, drill))


# ------------------------------------------------------------------ U2 BMI088 --------------------------------------
# signal row (y -1.263) -> staggered vias: row A y -2.6 (x -2.3, -0.5, 1.3), row B y -3.7 (x -1.4, 0.4)
T("SPI0_MOSI", W, (-1.5, -1.263), (-1.5, -1.8), (-2.3, -2.6));              V("SPI0_MOSI", -2.3, -2.6)
T("SPI0_MISO", W, (-1.0, -1.263), (-1.0, -2.0), (-1.4, -2.4), (-1.4, -3.7)); V("SPI0_MISO", -1.4, -3.7)
T("SPI0_MISO", W, (1.5, -1.263), (1.5, -0.55), (-1.0, -0.55), (-1.0, -1.263))   # SDO1 (15) + SDO2 (10), under the body
T("3V3_SENS", W, (-0.5, -1.263), (-0.5, -2.6));                              V("3V3_SENS", -0.5, -2.6)
T("IMU_INT_GYR", W, (0.0, -1.263), (0.0, -2.0), (0.4, -2.4), (0.4, -3.7));    V("IMU_INT_GYR", 0.4, -3.7)
T("IMU_CS_ACC", W, (1.0, -1.263), (1.0, -1.8), (1.3, -2.1), (1.3, -2.6));     V("IMU_CS_ACC", 1.3, -2.6)
# end pins
T("SPI0_SCK", W, (-2.012, 0.0), (-3.0, 0.0));                                 V("SPI0_SCK", -3.0, 0.0)
T("IMU_INT_ACC", W, (2.012, 0.0), (2.5, 0.0), (2.9, -0.4), (2.9, -0.95));     V("IMU_INT_ACC", 2.9, -0.95)
# supply / GND row (y +1.263): GND pins 2, 4, 6, 7 -> bar under the body -> tented via
for x in (1.0, 0.0, -1.0, -1.5):
    T("GND", W, (x, 1.263), (x, 0.55))
T("GND", W, (-1.5, 0.55), (1.0, 0.55))
V("GND", -0.25, 0.25)
T("3V3_SENS", W, (0.5, 1.263), (0.5, 3.1))                                    # VDD -> C1 pad 1 (C1 at y 4.3, 4 Dec)
T("GND", 0.3, (0.5, 5.075), (0.5, 6.2));                                      V("GND", 0.5, 6.2)   # C1 pad 2
T("IMU_CS_GYR", W, (-0.5, 1.263), (-0.5, 2.0), (-0.8, 2.3), (-0.8, 2.7));     V("IMU_CS_GYR", -0.8, 2.7)

# ------------------------------------------------------------------ U3 BMP581 --------------------------------------
# 3V3_SENS: VDD (10) + VDDIO (1) at the -y / +x corner, SDO (5) + CSB (6) at the +y / -x corner, both to C2 pad 1
T("3V3_SENS", W, (-5.238, -0.5), (-5.238, -1.0), (-5.75, -1.0), (-5.75, -0.763))
T("3V3_SENS", W, (-5.238, -1.0), (-4.0, -1.0), (-4.0, 2.6), (-4.4, 3.0))      # VDD + VDDIO pair -> the y 3.0 rail
T("3V3_SENS", W, (-6.762, 0.5), (-7.2, 0.5), (-7.2, 1.0), (-6.25, 1.0), (-6.25, 0.763))
T("3V3_SENS", W, (-6.25, 1.0), (-6.25, 1.3), (-6.775, 1.8), (-6.775, 3.0))    # SDO + CSB -> C2 node
# GND: VSS 8 + 9 (+x side) and VSS 3 (-x side), each to a via
T("GND", W, (-5.238, 0.5), (-5.238, 0.0))
T("GND", W, (-5.238, 0.25), (-4.75, 0.25));                                   V("GND", -4.75, 0.25)
T("GND", W, (-6.762, -0.5), (-7.05, -0.8), (-7.05, -1.2));                    V("GND", -7.05, -1.2)
# I2C: short stubs to vias (user 4 Dec: every used sensor pin ends at a via, so the router can take it on any layer)
T("I2C_SDA", W, (-6.762, 0.0), (-7.9, 0.0));                                  V("I2C_SDA", -7.9, 0.0)
T("I2C_SCL", W, (-6.25, -0.763), (-6.25, -2.0));                              V("I2C_SCL", -6.25, -2.0)

# DShot / ON1-3 / P1 3V3 hand routes removed 4 Dec: the header remap moved their GPIOs and the DShot resistors; the
# router lays them again (the deck SPI1 / FLOW_CS routes below still match their pins).
# SPI1_SCK (GP10 top -> P2.3 bottom): via under the Pico just inside the pad row (4 Dec: the old via under P2 at
# (5, -13.75) blocked DSHOT2's way into J2.3), bottom track between P2.2 and P2.4 to P2.3
T("SPI1_SCK", 0.25, (6.39, -8.5), (6.39, -7.6), layer="F");                    V("SPI1_SCK", 6.39, -7.6)
T("SPI1_SCK", 0.25, (6.39, -7.6), (5.0, -8.99), (5.0, -11.0))

# FLOW_CS: GP26 (top, +y row) -> via under the Pico -> P1.8 (bottom)
T("FLOW_CS", 0.25, (-3.77, 8.5), (-3.77, 6.55), layer="F")
V("FLOW_CS", -3.77, 6.55)                         # under the Pico, below the In2 3V3 trunk (was under P1, 4 Dec)
T("FLOW_CS", 0.25, (-3.77, 6.55), (-3.77, 7.5), (-5.0, 8.73), (-5.0, 11.0))   # bottom, between P1.7 and P1.9 to P1.8
# SPI0_SCK: BMI088 SCK via -> GP6 on top, under the Pico, left of the MOSI path
T("SPI0_SCK", 0.25, (-3.0, 0.0), (-3.0, -2.0), (-6.31, -5.31), (-6.31, -9.0), layer="F")

# SPI1 MOSI / MISO (GP11 / GP12, top) to P2.5 / P2.4 (bottom). On top, under the Pico, MOSI runs at y -6.9 and then
# out between the lands of GP8 / GP9 to a via below P2.5; MISO runs deeper (y -6.25) to a via whose bottom track
# crosses under MOSI to P2.4. GP9 is left spare (boxed in by this route).
T("SPI1_MOSI", 0.25, (8.93, -8.5), (8.93, -6.9), (1.3, -6.9), (0.9, -7.3), (0.9, -7.5), layer="F")
V("SPI1_MOSI", 0.9, -7.5)                                                    # under the Pico (was under P2, 4 Dec)
T("SPI1_MOSI", 0.25, (0.9, -7.5), (1.0, -7.6), (1.0, -11.0))                               # bottom, between P2.6 and P2.4 to P2.5
T("SPI1_MISO", 0.25, (11.47, -8.5), (11.47, -6.25), (2.4, -6.25), layer="F")
V("SPI1_MISO", 2.4, -6.25)
T("SPI1_MISO", 0.25, (2.4, -6.25), (3.0, -6.85), (3.0, -9.0))

# GND vias in the four standoff arms (user 2026-11-28): one per arm on its centre line, 3.5 mm from the M2 hole toward
# the board, so the top and bottom pours in each arm are tied together (hole keep-out: 1.1 + 0.25 + 0.3 = 1.65 mm).
for _sx in (1, -1):
    for _sy in (1, -1):
        V("GND", _sx * 22.35, _sy * 14.41)

# GND bridge J2.4 -> via (4, -5.6) removed 4 Dec: J2.4 is ON2 since the header remap, and the solid In1 GND plane ties the -y strip to the rest)
# GND link on top between the BMP390's two GND vias (VSS 3 at the rear side, VSS 8/9 at the front side): drawn before
# the router runs, so I2C cannot climb between them and split the pours into a rear and a front half.
T("GND", 0.3, (-7.05, -1.2), (-4.75, 0.25), layer="F")
# ... and on to the BMI088's GND via under its body, passing above the SCK via at (-3, 0)
T("GND", 0.3, (-4.75, 0.25), (-4.0, 1.4), (-1.0, 1.4), (-0.25, 0.25), layer="F")


# ------------------------------------------------------------------ power (user 4 Dec, 4-layer FC) -------------------
# VSYS and 3V3 by hand on In2 (layer "I2"): In1 is the solid GND plane, In2 carries the power + signals with a GND pour.
# Each top pad (Pico castellation) drops to a via just inside the pad row (|y| <= 7.6: clear of the pads at |y| >=
# 8.09); each bottom load gets one via beside its pad and a short B stub.
WV, W3, WS = 1.0, 0.5, 0.3
# VSYS: Pico pin 39 (-24.09, 9.69) -> J2.6 / J2.5 (-1 / 1, -15, THT) + P2.9 (Flow deck VCOM, -7, -12.17, bottom)
T("VSYS", 0.8, (-24.09, 8.6), (-24.09, 7.3), layer="F");                       V("VSYS", -24.09, 7.3)
# trunk down the rear (x -24.1), then inside the -y tab edge (the outline steps in at y -13.6 for |x| > 14) to J2.6;
# J2.5 joins J2.6 between their pads; P2.9 by a via beside its pad
T("VSYS", WV, (-24.09, 7.3), (-24.09, -4.0), (-16.5, -11.6), (-1.0, -11.6), (-1.0, -15.0), (1.0, -15.0), layer="I2")
T("VSYS", WS + 0.2, (-7.0, -12.6), (-11.0, -12.6));                            V("VSYS", -11.0, -12.6)   # via past P2's outline
T("VSYS", WV, (-11.0, -12.6), (-11.0, -11.6), layer="I2")
# 3V3: Pico pin 36 (-16.47, 9.69) -> L1 pin 1, R1 / R2 pin 1 (pull-ups), P1.1 (deck 3V3), R7 pin 1 (PI_INT pull-up)
T("3V3", 0.6, (-16.47, 8.6), (-16.47, 7.3), layer="F");                        V("3V3", -16.47, 7.3)
T("3V3", WS, (-14.89, 4.1), (-14.89, 5.5));                                     V("3V3", -14.89, 5.5)
T("3V3", W3, (-16.47, 7.3), (-14.89, 5.5), layer="I2")
T("3V3", W3, (-16.47, 7.3), (7.66, 7.3), (11.4, 7.3), (15.3, 7.75), layer="I2")
T("3V3", WS, (9.0, 8.65), (9.0, 8.5), (10.2, 7.3));                             V("3V3", 10.2, 7.3)   # P1.1 -> via on the
#   In2 trunk, right of R1 (4 Dec: the old via between R1 / R2 at (7.66, 7.6) blocked the I2C lanes)
T("3V3", WS, (6.39, 5.18), (6.39, 4.0), (8.93, 4.0), (8.93, 5.18))
T("3V3", WS, (7.66, 4.0), (7.66, 3.6));                                         V("3V3", 7.66, 3.6)
T("3V3", W3, (7.66, 7.3), (7.66, 3.6), layer="I2")
# R7 pad 1: via under the Pico between GP18 / GND pads, clear of the front notch; bottom up the outer side of R7
# (4 Dec: the via above R7 at (14.85, 12.25) sat in the ON1 / BOOST_EN lanes under DSHOT1)
V("3V3", 15.3, 7.75)
T("3V3", WS, (15.3, 7.75), (15.8, 8.25), (15.8, 11.23), (14.85, 11.23))


# ------------------------------------------------------------------ decoupling (user 4 Dec) ---------------------------
# 3V3_SENS: L1 -> C3 (bulk) -> rail at y 3.0 -> C2 (BMP581 VDD) and C1 (BMI088 VDD); the BMP581 VDD + VDDIO pair also
# down to C5 (VDDIO), the BMI088 VDDIO via (-0.5, -2.6) down between the escape vias to C4. Each cap's GND pad -> a via
# beside it (In1 GND plane).
WD = 0.3
T("3V3_SENS", WD, (-13.312, 4.1), (-10.825, 4.1))                                # L1 out -> C3
T("3V3_SENS", WD, (-10.825, 4.1), (-10.825, 3.0), (-6.775, 3.0), (-3.0, 3.0), (-2.4, 3.45), (0.025, 3.45))   # -> C1
T("3V3_SENS", WD, (-6.775, 3.0), (-6.775, 3.625))                                 # -> C2 pad 1
T("3V3_SENS", W, (-5.238, -1.0), (-5.225, -3.625))                                # VDD / VDDIO pair -> C5 pad 1
T("3V3_SENS", W, (-0.5, -2.6), (-0.5, -4.5), (-1.275, -5.125))                    # BMI088 VDDIO via -> C4 pad 1
# VDDIO side -> the rest of 3V3_SENS on In2: from the VDDIO via to a via on the BMP581 pair's corner (-4.0, -1.0)
T("3V3_SENS", WD, (-0.5, -2.6), (-0.5, -2.0), (-1.0, -1.6), (-3.6, -1.6), (-4.0, -1.2), (-4.0, -1.0), layer="I2")
V("3V3_SENS", -4.0, -1.0)
T("GND", WD, (-9.275, 4.1), (-9.275, 5.4));                                       V("GND", -9.275, 5.4)   # C3
T("GND", WD, (-5.225, 4.1), (-4.0, 4.1));                                         V("GND", -4.0, 4.1)     # C2
T("GND", WD, (-6.775, -4.1), (-8.0, -4.1));                                       V("GND", -8.0, -4.1)    # C5
T("GND", WD, (0.275, -5.6), (1.45, -5.6));                                        V("GND", 1.45, -5.6)    # C4


# ------------------------------------------------------------------ DShot (user 4 Dec) --------------------------------
# Pico GPIO (top) -> 100R (bottom, MCU side pad 1) -> header (THT). 0.25 mm. Vias stay off the resistors and P1 / P2
# (under the Pico is allowed). DSHOT1 / 2: the Pico pad sits right above its resistor, so the MCU leg goes out past
# the pad end to a via on the outer side (x 22.7) and back on the bottom to pad 1; the header leg climbs to a via
# above pad 2 and runs on top along y 13.0 (outermost, so ON1 / BOOST_EN / PI_INT can run below it) to J1.3.
# DSHOT2's header leg stays on the bottom and enters J2.3 through the gap between P2's pads and J2 (y -13.84).
WDS = 0.25
for sy in (1, -1):
    n = "DSHOT1" if sy > 0 else "DSHOT2"
    T(n + "_MCU", WDS, (21.63, sy * 11.0), (21.63, sy * 11.6), (22.3, sy * 11.6), (22.7, sy * 12.0), layer="F")
    V(n + "_MCU", 22.7, sy * 12.0)
    T(n + "_MCU", WDS, (22.7, sy * 12.0), (22.7, sy * 10.3), (22.0, sy * 9.6), (21.63, sy * 9.57))
T("DSHOT1", WDS, (21.63, 11.23), (21.63, 12.5));                                  V("DSHOT1", 21.63, 12.5)
T("DSHOT1", WDS, (21.63, 12.5), (21.13, 13.0), (6.2, 13.0), (5.0, 14.2), (5.0, 15.0), layer="F")
T("DSHOT2", WDS, (21.63, -11.23), (21.63, -12.0), (21.03, -12.6), (13.0, -12.6), (11.76, -13.84), (5.6, -13.84),
  (5.0, -14.44), (5.0, -15.0))
# DSHOT3: GP2 (-19.01) -> via under the Pico -> bottom to R5 pad 1; R5 pad 2 down and round to J2.10
T("DSHOT3_MCU", WDS, (-19.01, -9.0), (-19.01, -6.5), layer="F");                  V("DSHOT3_MCU", -19.01, -6.5)
T("DSHOT3_MCU", WDS, (-19.01, -6.5), (-13.0, -6.5), (-12.5, -7.0), (-12.5, -9.57))
T("DSHOT3", WDS, (-12.5, -11.23), (-12.5, -13.5), (-11.0, -15.0), (-9.0, -15.0))
# DSHOT4: GP27 (-6.31) -> top past the pad ends (y 11.75) to a via left of P1 -> bottom to R6 pad 1; R6 pad 2 to J1.10
T("DSHOT4_MCU", WDS, (-6.31, 11.0), (-6.31, 11.75), (-10.75, 11.75), (-11.0, 12.0), layer="F")
V("DSHOT4_MCU", -11.0, 12.0)
T("DSHOT4_MCU", WDS, (-11.0, 12.0), (-11.0, 10.2), (-11.63, 9.57), (-12.5, 9.57))
T("DSHOT4", WDS, (-12.5, 11.23), (-12.5, 13.2), (-10.7, 15.0), (-9.0, 15.0))


# ------------------------------------------------------------------ SPI0 / IMU lines (user 4 Dec) ---------------------
# BMI088 escape vias -> Pico -y row (GP3 INT_GYR -16.47, GP4 MISO -13.93, GP5 CS_ACC -11.39, GP6 SCK -6.31, GP7 MOSI
# -3.77, GP8 INT_ACC -1.23). SCK (above) and MOSI on top under the Pico; the others on In2 in three lanes (CS_ACC
# lowest, MISO, INT_GYR highest, so nothing crosses), each ending at a via just inside its Pico pad (y -7.5) with a
# short top stub to the pad. INT_ACC drops on In2 along x 3.2 and runs under the others at y -6.85.
WI = 0.2
T("SPI0_MOSI", 0.25, (-2.3, -2.6), (-3.77, -4.07), (-3.77, -8.5), layer="F")
for x, n in ((-16.47, "IMU_INT_GYR"), (-13.93, "SPI0_MISO"), (-11.39, "IMU_CS_ACC"), (-1.23, "IMU_INT_ACC")):
    T(n, 0.25, (x, -8.5), (x, -7.5), layer="F");                              V(n, x, -7.5)
T("IMU_INT_GYR", WI, (0.4, -3.7), (-0.95, -3.15), (-1.4, -2.95), (-1.85, -3.15), (-2.6, -3.9), (-3.6, -4.9),
  (-16.0, -4.9), (-16.47, -5.37), (-16.47, -7.5), layer="I2")
T("SPI0_MISO", WI, (-1.4, -3.7), (-1.4, -5.2), (-1.85, -5.65), (-13.45, -5.65), (-13.93, -6.13), (-13.93, -7.5), layer="I2")
T("IMU_CS_ACC", WI, (1.3, -2.6), (1.3, -4.4), (0.6, -5.1), (0.6, -6.0), (0.2, -6.4), (-10.49, -6.4), (-11.39, -7.3),
  (-11.39, -7.5), layer="I2")
T("IMU_INT_ACC", WI, (2.9, -0.95), (3.2, -1.25), (3.2, -6.85), (-0.73, -6.85), (-1.23, -7.35), (-1.23, -7.5), layer="I2")
# IMU_CS_GYR (via +y side of U2) -> GP28 (-11.39, +y row) on top under the Pico, passing below the FLOW_CS via
T("IMU_CS_GYR", 0.25, (-0.8, 2.7), (-1.6, 3.5), (-1.6, 5.9), (-7.6, 5.9), (-8.3, 6.6), (-10.6, 6.6), (-11.39, 7.39),
  (-11.39, 8.5), layer="F")


# ------------------------------------------------------------------ UART0 (user 4 Dec) --------------------------------
# GP0 TX (-26.63) / GP1 RX (-24.09), far end of the -y row -> J1.7 TX (-3, 15) / J1.8 RX (-5, 15). On In2: up the
# rear edge outside the VSYS trunk (x -24.09), east just inside the +y pad row above the VSYS / 3V3 vias (y 8.6 / 9.3)
# and straight up into the THT header pins. RX is the outer track (it turns up first at J1), so it ducks under the TX
# via at the start (y -8.3) to swap sides.
WU = 0.25
for x, n in ((-26.63, "UART0_TX"), (-24.09, "UART0_RX")):
    T(n, WU, (x, -8.5), (x, -7.5), layer="F");                                V(n, x, -7.5)
T("UART0_RX", WU, (-24.09, -7.5), (-24.89, -8.3), (-26.83, -8.3), (-27.4, -7.73), (-27.4, 8.7), (-26.8, 9.3),
  (-5.6, 9.3), (-5.0, 9.9), (-5.0, 15.0), layer="I2")
T("UART0_TX", WU, (-26.63, -7.5), (-26.7, -7.43), (-26.7, 8.0), (-26.1, 8.6), (-3.6, 8.6), (-3.0, 9.2), (-3.0, 15.0),
  layer="I2")


# ------------------------------------------------------------------ I2C (user 4 Dec) ----------------------------------
# GP20 SDA (8.93) / GP21 SCL (6.39), +y row. Each Pico pad drops on top to a via beside its pull-up (SDA right of R1,
# SCL left of R2, both below the In2 3V3 trunk at y 7.3); on the bottom a short link to the pull-up and a lane up into
# the Flow deck pins between P1's pads (SDA y 8.13 -> P1.4, SCL y 7.5 -> P1.5). To the BMP581 escape vias: SCL on top
# under the Pico (y 1.975, between the BMI088 GND link and the CS_GYR via, round the west side of U3), SDA on In2
# (y 1.9, under the In2 3V3 drop to R1 / R2).
WC = 0.2
T("I2C_SDA", WC, (8.93, 8.5), (8.93, 7.0), (9.63, 6.3), (9.9, 6.3), layer="F");  V("I2C_SDA", 9.9, 6.3)
T("I2C_SDA", WC, (9.9, 6.3), (9.375, 6.825), (8.93, 6.825))                       # R1 pad 2
T("I2C_SDA", WC, (8.93, 6.825), (8.93, 7.4), (8.2, 8.13), (3.67, 8.13), (3.0, 8.8), (3.0, 11.0))   # -> P1.4
T("I2C_SDA", WC, (9.9, 6.3), (9.9, 3.2), (8.9, 2.2), (8.6, 1.9), (-7.3, 1.9), (-7.9, 1.3), (-7.9, 0.0), layer="I2")
T("I2C_SCL", WC, (6.39, 8.5), (6.39, 7.3), (5.59, 6.5), (5.2, 6.5), layer="F");  V("I2C_SCL", 5.2, 6.5)
T("I2C_SCL", WC, (5.2, 6.5), (5.525, 6.825), (6.39, 6.825))                       # R2 pad 2
T("I2C_SCL", WC, (5.2, 6.5), (4.2, 7.5), (1.6, 7.5), (1.0, 8.1), (1.0, 8.7))      # -> P1.5
T("I2C_SCL", WC, (5.2, 6.5), (4.8, 6.1), (4.8, 2.6), (4.2, 1.975), (-8.0, 1.975), (-8.6, 1.375), (-8.6, -1.4),
  (-8.0, -2.0), (-6.25, -2.0), layer="F")


# ------------------------------------------------------------------ PI_INT (user 4 Dec) -------------------------------
# GP19 (11.47, +y row) -> via under the Pico (below the In2 3V3 trunk) -> bottom up to R8 pad 1 and on to R7 pad 2
# (10k pull-up). R8 pad 2 (1k series) -> bottom lane through the gap between P1's pads and J1 (y 13.84, as DSHOT2 on
# the -y side) -> J1.6. This keeps the top free above the pad row for ON1 / BOOST_EN under DSHOT1.
T("PI_INT_MCU", 0.25, (11.47, 8.5), (11.47, 6.5), layer="F");                     V("PI_INT_MCU", 11.47, 6.5)
T("PI_INT_MCU", 0.25, (11.47, 6.5), (11.47, 9.0), (12.04, 9.57), (14.85, 9.57))
T("PI_INT", 0.25, (12.3, 11.23), (12.3, 11.8), (10.26, 13.84), (-0.4, 13.84), (-1.0, 14.44), (-1.0, 15.0))


# ------------------------------------------------------------------ ON1 (user 4 Dec) ----------------------------------
# GP17 (19.09, +y row) -> J1.4 (3, 15): on top, just past the pad ends, in the lane under DSHOT1 (y 12.35); BOOST_EN
# gets the lane below (y 11.75).
T("ON1", 0.25, (19.09, 11.0), (19.09, 11.9), (18.64, 12.35), (3.6, 12.35), (3.0, 12.95), (3.0, 15.0), layer="F")


# ------------------------------------------------------------------ ON2 / ON3 / ON4 (user 4 Dec) ----------------------
# All on top, in lanes just past the Pico pad ends. +y: ON4 (GP22, 1.31) -> J1.9 at y 12.4, above DSHOT4's lane (BOOST_EN
# later climbs to J1.5 between ON4 and ON1 at x 2.0). -y: nested lanes, inner -> outer = ON3 (y -11.75), CHG_PG (-12.35,
# routed later), ON2 (-12.95), so no lane crosses another's drop into J2.
T("ON4", 0.25, (1.31, 11.0), (1.31, 11.8), (0.71, 12.4), (-6.4, 12.4), (-7.0, 13.0), (-7.0, 15.0), layer="F")
T("ON2", 0.25, (19.09, -11.0), (19.09, -12.5), (18.64, -12.95), (3.6, -12.95), (3.0, -13.55), (3.0, -15.0), layer="F")
T("ON3", 0.25, (1.31, -11.0), (1.31, -11.3), (0.86, -11.75), (-6.4, -11.75), (-7.0, -12.35), (-7.0, -15.0), layer="F")


# ------------------------------------------------------------------ BOOST_EN / CHG_PG (user 4 Dec) --------------------
# BOOST_EN: GP18 (14.01, +y) -> J1.5 on top, lane y 11.75 under ON1, up at x 2.0 between ON4 and ON1.
# CHG_PG: GP13 (14.01, -y) -> J2.8 on top, the middle -y lane (y -12.35) between ON3 and ON2.
T("BOOST_EN", 0.25, (14.01, 11.0), (14.01, 11.3), (13.56, 11.75), (2.0, 11.75), (2.0, 13.4), (1.0, 14.4), (1.0, 15.0),
  layer="F")
T("CHG_PG", 0.25, (14.01, -11.0), (14.01, -11.9), (13.56, -12.35), (-4.4, -12.35), (-5.0, -12.95), (-5.0, -15.0),
  layer="F")
