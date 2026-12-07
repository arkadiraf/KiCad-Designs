"""FC v02 hand routing: v01 escapes (routes_fc.py) of the BMI088 / BMP581, caps moved for review item 31.

From v01:: escapes of the two 0.5 mm-pitch Bosch LGAs, imported by gen_pcb.py.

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
import os

TRACKS, VIAS = [], []
W = 0.2          # escape width


def T(net, w, *pts, layer="B"):
    TRACKS.append((net, layer, w, pts))


def V(net, x, y, d=0.6, drill=0.3):
    VIAS.append((net, x, y, d, drill))


# BMI088 turned 90 deg (user 3 Dec: row ToF - IMU - flow camera, long axes across the row; footprint rot 90): the v01
# escapes below, drawn for rot 180, are turned with it, (x, y) -> (y, -x): signal row toward the flow camera (whose
# facing side has only NC pins), supply row toward the ToF, SCK at the top end, INT1 at the bottom end.


IMU_C, IMU_ROT = (-9.3, 0.0), 270      # (user 3 Dec: flow camera in the middle, IMU behind it, then the barometer)
_S = 1 if IMU_ROT == 90 else -1       # rot 270 = the rot-90 layout turned 180 deg


def _turn(x, y):                       # v01 escape coordinates (rot 180) -> board
    u, v = (y, -x) if IMU_ROT == 90 else (-y, x)
    return u + IMU_C[0], v + IMU_C[1]


def _r90(x, y):                        # coordinates drawn for the rot-90 IMU at the origin -> board
    return _S * x + IMU_C[0], _S * y + IMU_C[1]


def Ti(net, w, *pts, layer="B"):
    T(net, w, *[_turn(x, y) for x, y in pts], layer=layer)


def Vi(net, x, y, d=0.6, drill=0.3):
    V(net, *_turn(x, y), d, drill)


def Tc(net, w, *pts, layer="B"):
    T(net, w, *[_r90(x, y) for x, y in pts], layer=layer)


def Vc(net, x, y, d=0.6, drill=0.3):
    V(net, *_r90(x, y), d, drill)


# ------------------------------------------------------------------ U2 BMI088 --------------------------------------
# signal row (y -1.263) -> staggered vias: row A y -2.6 (x -2.3, -0.5, 1.3), row B y -3.7 (x -1.4, 0.4)
# MOSI turns 45 deg right after the pad, parallel to the MISO bend (review 7 Dec: 0.29 -> 0.5 mm, rule 15)
Ti("SPI0_MOSI", W, (-1.5, -1.263), (-1.5, -1.5), (-2.3, -2.3), (-2.3, -2.6)); Vi("SPI0_MOSI", -2.3, -2.6)
Ti("SPI0_MISO", W, (-1.0, -1.263), (-1.0, -2.0), (-1.4, -2.4), (-1.4, -3.7)); Vi("SPI0_MISO", -1.4, -3.7)
Ti("SPI0_MISO", W, (1.5, -1.263), (1.5, -0.55), (-1.0, -0.55), (-1.0, -1.263))   # SDO1 (15) + SDO2 (10), under the body
Ti("3V3_SENS", W, (-0.5, -1.263), (-0.5, -2.6));                              Vi("3V3_SENS", -0.5, -2.6)
Ti("IMU_INT_GYR", W, (0.0, -1.263), (0.0, -2.0), (0.4, -2.4), (0.4, -3.7));    Vi("IMU_INT_GYR", 0.4, -3.7)
Ti("IMU_CS_ACC", W, (1.0, -1.263), (1.0, -1.8), (1.3, -2.1), (1.3, -2.6));     Vi("IMU_CS_ACC", 1.3, -2.6)
# end pins
Ti("SPI0_SCK", W, (-2.012, 0.0), (-3.0, 0.0));                                 Vi("SPI0_SCK", -3.0, 0.0)
# INT1 (pin 16, +2.012 / 0): open since 7 Dec (accel data ready polled, no GPIO left), no escape
# supply / GND row (y +1.263): GND pins 2, 4, 6, 7 -> bar under the body -> tented via
for x in (1.0, 0.0, -1.0, -1.5):
    Ti("GND", W, (x, 1.263), (x, 0.55))
Ti("GND", W, (-1.5, 0.55), (1.0, 0.55))
Vi("GND", -0.25, 0.25)




# BMI088 VDD (pin 3, at (1.263, -0.5) after the turn) -> C1 beside the supply column, horizontal, in line with pin 3,
# courtyard 2 mm from the IMU (user 3 Dec): straight out of the pad end into C1 pad 1; C1 pad 2 -> GND via past it.
Tc("3V3_SENS", W, (1.263, -0.5), (4.64, -0.5))
Tc("GND", W, (6.19, -0.5), (7.3, -0.5));                                      Vc("GND", 7.3, -0.5)
# IMU_CS_GYR (pin 5, at (1.263, 0.5) after the turn): the turned v01 via would land on the Pico's underside SWCLK pad
# (3.2, 0.58) on the top: out past the pad ends and up to a via clear of it, below the L1 / C2 row.
Tc("IMU_CS_GYR", W, (1.263, 0.5), (1.7, 0.5), (2.0, 0.8), (2.0, 2.4));       Vc("IMU_CS_GYR", 2.0, 2.4)


# BMP581 at the rear next to SW1 (user 3 Dec), the v01 escapes,
# drawn round (-6, 0) with C3 at (-6, 2.6), shifted by BMP_OFF.
BMP_OFF = (-15.0, 0.0)


def Tb(net, w, *pts, layer="B"):
    T(net, w, *[(x + BMP_OFF[0], y + BMP_OFF[1]) for x, y in pts], layer=layer)


def Vb(net, x, y, d=0.6, drill=0.3):
    V(net, x + BMP_OFF[0], y + BMP_OFF[1], d, drill)


# ------------------------------------------------------------------ U3 BMP581 --------------------------------------
# 3V3_SENS: VDD (10) + VDDIO (1) at the -y / +x corner to C3 pad 1 (SDO / CSB carry SPI since 4 Dec)
Tb("3V3_SENS", W, (-5.238, -0.5), (-5.238, -1.0), (-5.75, -1.0), (-5.75, -0.763))
Tb("3V3_SENS", W, (-5.238, -1.0), (-4.0, -1.0), (-4.0, 4.1), (-5.225, 4.1))     # C3 at y 4.1 (2 mm)
# GND: VSS 8 + 9 (+x side) and VSS 3 (-x side), each to a via
Tb("GND", W, (-5.238, 0.5), (-5.238, 0.0))
Tb("GND", W, (-5.238, 0.25), (-4.75, 0.25));                                   Vb("GND", -4.75, 0.25)
Tb("GND", W, (-6.762, -0.5), (-7.05, -0.8), (-7.05, -1.2));                    Vb("GND", -7.05, -1.2)
Tb("GND", W, (-6.775, 4.1), (-7.6, 4.1), (-7.6, 4.9));                         Vb("GND", -7.6, 4.9)   # C3 pad 2
# SPI0 (user 4 Dec: shared with the BMI088) out to free stub ends (the router continues from there): SDI (4) out -x,
# SDO (5) out -x and up, CSB (6) straight up, SCK (2) straight down
Tb("SPI0_MOSI", W, (-6.762, 0.0), (-7.8, 0.0))
Tb("SPI0_MISO", W, (-6.762, 0.5), (-7.3, 0.5), (-7.6, 0.8), (-7.6, 1.6))
Tb("BARO_CS", W, (-6.25, 0.763), (-6.25, 1.8))
Tb("SPI0_SCK", W, (-6.25, -0.763), (-6.25, -2.0))


# GND vias in the four standoff arms (v01): every layer's GND tied in each arm
for _sx in (1, -1):
    for _sy in (1, -1):
        V("GND", _sx * 22.35, _sy * 14.41)


# ------------------------------------------------------------------ 3V3 feed (user 3 Dec) ---------------------------
# 3V3 trunk = 3V3 copper strips on In2 (gen_fc2.V3_STRIP ToF / camera / LDO, V3_IMU to L1: a star at the Pico via; 2.0-2.4 mm, over the In2 GND pour): a via of another net
# only cuts a ~1.1 mm hole and >= 0.9 mm stays (0.3 A needs ~0.3 mm on 0.5 oz inner copper). Each load: one via into
# the strip, short 0.3 mm drops on B to its pins and caps.
W3 = 0.3
# 1.8 V LDO row position: rear corner (default) or LDO=mid (gen_fc2._LDO: on the top cap row, C17 1 mm behind C11)
_LDO_MID = os.environ.get("LDO", "mid") == "mid"        # user 7 Dec: option B
_lx, _ly = (8.575, -2.2) if _LDO_MID else (0.0, 0.0)          # shift from the rear row (U6 at (-21, 9.5))


def TL(net, w, *pts):
    T(net, w, *[(x + _lx, y + _ly) for x, y in pts])


# Pico 2 W 3V3(OUT) pad 36 (top) -> via just inside the castellated pad row (LDO=mid: 1.1 mm rearward, off C16's
# courtyard; F under the Pico, where the edge-only footprint has no copper)
if _LDO_MID:
    T("3V3", W3, (-16.47, 8.6), (-17.6, 8.6), (-17.6, 7.3), layer="F");       V("3V3", -17.6, 7.3)
    T("3V3", 0.5, (-17.6, 7.3), (-18.6, 7.3), (-18.6, 4.3), (-17.1, 4.3), layer="I")   # star: IMU feed (gen_fc2.V3_IMU) joins here only
else:
    T("3V3", W3, (-16.47, 8.6), (-16.47, 7.3), layer="F");                   V("3V3", -16.47, 7.3)
# 1.8 V LDO U6 (routing step 2, decoupling, 7 Dec): drawn round the U6 centre, so it follows LDO=mid / rear.
# Pins 1 VIN (-1.1375, -0.95), 2 GND (-1.1375, 0), 3 EN (-1.1375, +0.95), 5 VOUT (+1.1375, -0.95); C16 / C17 3.6 mm
# either side (pad 1 at -0.775, GND pad 2 at +0.775).
#   3V3: In2 strip -> via under C16 -> C16 pad 1 -> VIN (the rail lands on the cap, ROUTING 14b);
#   EN tied to VIN under the body (between the pad rows, 0.38 mm to each; uA: signal width, ROUTING 1.1);
#   GND: VIN-side pin 2 and C16 pad 2 to one via between C16 and U6 (no fan-out spot there: both courtyards);
#   1V8: VOUT -> C17 pad 1 -> C11 pad 1 (PMW3901 VDD cap) in one straight line.
U6C = (-21.0 + _lx, 9.5 + _ly)


def Tu(net, w, *pts, layer="B"):
    T(net, w, *[(x + U6C[0], y + U6C[1]) for x, y in pts], layer=layer)


def Vu(net, x, y):
    V(net, x + U6C[0], y + U6C[1])


Tu("3V3", W3, (-3.6, -2.0), (-3.6, -0.95), (-1.1375, -0.95));                Vu("3V3", -3.6, -2.0)
Tu("3V3", 0.2, (-1.1375, 0.95), (0.0, 0.95), (0.0, -0.95), (-1.1375, -0.95))
Tu("GND", W3, (-1.1375, 0.0), (-2.46, 0.0))
Tu("GND", W3, (-3.6, 0.775), (-2.46, 0.0));                                   Vu("GND", -2.46, 0.0)
Tu("1V8", W3, (1.1375, -0.95), (3.6, -0.95))
if _LDO_MID:
    T("1V8", W3, (U6C[0] + 3.6, U6C[1] - 0.95), (-6.275, U6C[1] - 0.95))       # C17 -> C11 (pad 1, y 6.525 +- 0.45)
SERVED = {("U6", "2"), ("C16", "2"), ("C1", "2")}    # GND pads with a hand via: no plane fan-out stub
# flow camera VDDIO pin 3 + C13 + C12 (pin 2 1V8 leaves below this bar, to C11)
T("3V3", W3, (-0.65, 2.65), (-0.65, 5.4), (-3.78, 5.4), (-3.78, 6.35))
T("3V3", W3, (-1.28, 5.4), (-1.28, 6.53));                                    V("3V3", -2.5, 5.4)
# ToF top: VDDV pin 16 + VDDC pin 1 + C6 + C5
T("3V3", W3, (7.81, 2.45), (7.81, 5.4))
T("3V3", W3, (9.89, 2.45), (9.89, 5.4))
T("3V3", W3, (7.72, 6.53), (7.72, 5.4), (9.97, 5.4), (9.97, 6.53));           V("3V3", 8.85, 5.4)
# ToF bottom: VIO pin 9 (+ pin 10) + VDD pin 8 + C9 + C7 + C10
T("3V3", W3, (7.81, -1.75), (7.81, -4.8))
T("3V3", W3, (9.89, -2.45), (9.89, -4.8))
T("3V3", W3, (6.72, -6.12), (6.72, -4.8), (11.45, -4.8), (11.45, -5.95))
T("3V3", W3, (8.97, -6.12), (8.97, -4.8));                                    V("3V3", 10.6, -4.8)
# L1 (3V3 pad on its outer end): under C4 on B to a via clear of the Pico pad row
T("3V3", W3, (-10.4, -7.04), (-10.4, -8.5), (-14.8, -8.5), (-14.8, -6.6));    V("3V3", -14.8, -6.6)


# ------------------------------------------------------------------ decoupling caps (routing step 2, 7 Dec) ---------
# ROUTING_GUIDELINES 1.4: each cap to its IC pin on the IC's layer (B), the cap's GND pad to its own via (plane fan-out,
# In1 GND). Already above: C1 (BMI088 VDD), C3 (BMP581 VDD), C5 / C6 / C7 / C9 / C10 (ToF 3V3), C12 / C13 (camera VDDIO),
# C16 / C17 (LDO).
# PMW3901 VDD pin 2 (1V8) <- C11: out of the pad row toward the caps, under the 3V3 bar (y 5.4) on y 4.6, up into C11
T("1V8", 0.25, (-1.3, 2.65), (-1.3, 4.6), (-6.275, 4.6), (-6.275, 6.525))
# PMW3901 VREG pin 4 -> C15 -> C14 (the regulator's own output: the pin feeds the caps)
T("FLOW_VREG", W3, (0.0, 2.65), (0.0, 4.0), (0.975, 4.975), (0.975, 6.525), (3.225, 6.525))
# TMF8829 VDDD pin 14 (1V8, left column) -> C8 (top row, outermost): out left past the column, diagonal, up the gap
T("1V8", 0.25, (7.81, 1.05), (6.7, 1.05), (5.475, 2.275), (5.475, 6.525))
# BMP581 VDDIO pin 1 -> C18: from the pin 1 / 10 junction at (-19.0, -1.0) down the +x side, as C3 goes up
T("3V3_SENS", 0.25, (-19.0, -1.0), (-19.0, -4.1), (-20.225, -4.1))
# 3V3_SENS bar on the C4 / L1 / C2 row (pads 1 all on y -5.47): C4 bulk - L1 out - C2; 0.8 mm (user 7 Dec: wider L1 ->
# 3V3_SENS path; pad height 0.9, 0.7 mm to the 3V3 / GND pads below)
T("3V3_SENS", 0.8, (-12.6, -5.47), (-8.2, -5.47))
# BMI088 VDDIO pin 11 -> C2: pin 11's escape via (-6.7, -0.5) is on the signal side, boxed by the SPI escapes on B, so
# In2 (GND pour there; 3V3 strip is elsewhere) down past the MOSI via to a via above C2 (an exception to "no via between
# pin and cap", ROUTING 14a: C2 sits below the IMU, the signal row is between)
T("3V3_SENS", 0.25, (-6.7, -0.5), (-7.6, -1.4), (-7.6, -3.6), (-8.2, -4.2), (-8.2, -4.3), layer="I")
V("3V3_SENS", -8.2, -4.3)
T("3V3_SENS", 0.25, (-8.2, -4.3), (-8.2, -5.47))


# ------------------------------------------------------------------ 1V8 rail (routing step 1, power, 7 Dec) ---------
# U6 VOUT -> C17 -> C11 -> PMW3901 VDD (above) and on to the TMF8829 VDDD cap C8. On B the camera's 3V3 (pin 3) and
# VREG (pin 4 -> C15 -> C14) copper lies between, so In2, under the 3V3 trunk (trunk edge y 5.2; track edge 4.8, the
# fill keeps 0.25): a via on the camera's 1V8 bar (y 4.6) to a via on the C8 -> pin 14 column (x 5.475), 1.9 mm below
# C8. Load < 110 mA (ToF VDDD + camera VDD): 0.4 mm on the 0.5 oz inner layer (ROUTING 1.1: 0.39 mm per 0.5 A).
V("1V8", -4.8, 4.6)
T("1V8", 0.4, (-4.8, 4.6), (5.475, 4.6), layer="I")
V("1V8", 5.475, 4.6)


# ------------------------------------------------------------------ 3V3_SENS rail (routing step 1, power, 7 Dec) ----
# L1 out -> C4 (bulk) -> each sensor's cap (ROUTING 14b: the rail lands on the cap, the cap then feeds the pin):
#   up to C1 pad 1 (BMI088 VDD, pin 3), clear of the IMU_CS_GYR via (-11.3, -2.4);
#   along y -5.47 to C18 pad 1 (BMP581 VDDIO; the x -19 column carries it on to pins 1 / 10 and C3).
# Load a few mA (IMU ~5 mA, barometer < 1 mA): 0.5 mm, low impedance after the L1 filter.
T("3V3_SENS", 0.5, (-12.6, -5.47), (-12.6, -1.0), (-13.94, -0.3), (-13.94, 0.5))
T("3V3_SENS", 0.5, (-12.6, -5.47), (-20.225, -5.47), (-20.225, -4.1))

# PMW3901 centre pad 29 (GND, 1.9 x 2.4: below the fan-out's via-grid size, and no stub spot past the pad ring): a
# 0.25 mm track from its -y edge between FLOW_CS (pin 19) and the GND pins down to pin 20, whose fan-out via goes to In1
T("GND", 0.25, (-0.5, -1.0), (-1.3, -1.8), (-1.3, -2.65))
SERVED |= {("U5", "29")}


# ------------------------------------------------------------------ sensor I/O via stubs (7 Dec) --------------------
# Every used sensor I/O pin ends in a short stub and a via (user 7 Dec), so the SPI / control routing can take any layer
# from there. BMI088: all pins already end in vias (above). Vias 0.6 / 0.3, stubs 0.2; staggered where the pin pitch
# (0.65 / 0.7 mm) is below the via size; every via outside the sensor courtyards.
# BMP581: the free stub ends above get their vias (MOSI / MISO / CS / SCK)
# MOSI via below the stub end: (-23.1, 0) would sit on the Pico's underside test pad TP1 (F side)
Tb("SPI0_MOSI", W, (-7.8, 0.0), (-8.0, -0.5), (-8.0, -1.6));                     Vb("SPI0_MOSI", -8.0, -1.6)
Tb("SPI0_MISO", W, (-7.6, 1.6), (-7.6, 1.9));                                   Vb("SPI0_MISO", -7.6, 1.9)
Tb("BARO_CS", W, (-6.25, 1.8), (-6.25, 2.2));                                   Vb("BARO_CS", -6.25, 2.2)
Tb("SPI0_SCK", W, (-6.25, -2.0), (-6.25, -2.3));                                Vb("SPI0_SCK", -6.25, -2.3)
# TMF8829 outer column (x 9.89, toward the notch): EN / INT / MOSI / CS. INT and MOSI to a via pair at x 10.75
# (+-0.55), EN and CS round them to x 11.6 (+-1.35); the 3V3 trunk's notch branch starts at x 12.2.
T("SENS_EN", W, (9.89, 1.05), (10.3, 1.05), (10.6, 1.35), (11.6, 1.35));       V("SENS_EN", 11.6, 1.35)
T("TOF_INT", W, (9.89, 0.35), (10.55, 0.35), (10.75, 0.55));                   V("TOF_INT", 10.75, 0.55)
T("SPI1_MOSI", W, (9.89, -0.35), (10.55, -0.35), (10.75, -0.55));              V("SPI1_MOSI", 10.75, -0.55)
T("TOF_CS", W, (9.89, -1.05), (10.3, -1.05), (10.6, -1.35), (11.6, -1.35));    V("TOF_CS", 11.6, -1.35)
# TMF8829 inner column (x 7.81, toward the camera): MISO / SCK to x 6.95, below the VDDD (1V8) stub at y 1.05
T("SPI1_MISO", W, (7.81, 0.35), (6.95, 0.35));                                  V("SPI1_MISO", 6.95, 0.35)
T("SPI1_SCK", W, (7.81, -0.35), (7.35, -0.35), (7.15, -0.55), (6.95, -0.55));  V("SPI1_SCK", 6.95, -0.55)
# PMW3901 SPI row (y -2.65, pitch 0.65): straight down, vias alternating y -3.75 / -4.65 (0.25 mm stub-to-via gaps)
for _x, _n, _y in ((1.3, "SPI1_MOSI", -3.75), (0.65, "SPI1_SCK", -4.65), (0.0, "SPI1_MISO", -3.75),
                   (-0.65, "FLOW_CS", -4.65)):
    T(_n, W, (_x, -2.65), (_x, _y));                                            V(_n, _x, _y)
# PMW3901 NRESET (pin 7, SENS_EN): up beside the VREG track, via below the In2 1V8 track (y 4.6)
# (via 0.35 mm left of the pin column: 0.48 mm from the Pico's SWD test pads above it on F; y 3.65 off the courtyard)
T("SENS_EN", W, (1.95, 2.65), (1.95, 3.3), (1.6, 3.65));                       V("SENS_EN", 1.6, 3.65)
# TMF8829 GND pin 11 (boxed in by the SCK via and pin 10): to the package's GND pad 18 (8.85, -1.6) and its fan-out via
T("GND", W, (7.81, -1.05), (8.85, -1.6))
SERVED |= {("U4", "11")}


# ------------------------------------------------------------------ VSYS (routing step 1, power, 7 Dec) -------------
# Frame J2.5 / J2.6 -> Pico VSYS (pad 39, rear +y corner): by hand, kept away from the sensors (the router's shortest path
# ran on In2 beside the BMI088, under C1 and the L1 / 3V3_SENS row: VSYS is the frame's battery / boost rail).
# In2 (next to the In1 GND plane) along the -y edge and up the rear edge (x -25.5,
# >= 4 mm from the BMP581 and its caps) to a via under pad 39, F up into the pad. Pico 2 W + WiFi peaks ~0.3 A: 0.6 mm on
# the 0.5 oz inner layer (ROUTING 1.1: 0.39 mm per 0.5 A).
# Inside the J2 bump the run sits on y -13.6 (0.4 mm above the J2 pads, below the R7 / R8 row: R7's GND pad keeps its
# fan-out via), then steps up to y -12.4 past the bump corner.
T("VSYS", 0.6, (1.0, -15.0), (1.0, -13.6), (-12.6, -13.6), (-13.8, -12.4), (-25.5, -12.4), (-25.5, 6.6), (-24.09, 7.2),
  layer="I")
T("VSYS", 0.6, (-1.0, -15.0), (-1.0, -13.6), layer="I")
V("VSYS", -24.09, 7.2)
T("VSYS", 0.6, (-24.09, 7.2), (-24.09, 8.6), layer="F")


# ------------------------------------------------------------------ routing review fixes (7 Dec) ---------------------
# Rule 14: a GND via next to the fast-line vias that had none within ~1.5 mm (positions searched for the nearest free
# spot: 0.2 mm from every other copper item on F / In2 / B, off courtyards, the Pico test pads and the In2 3V3 strips).
# Not improvable without moving copper (In1 plane is solid under them): SPI0_MISO (-18.2,-4.6) / (-11.5,-6.5) 2.1 / 2.6,
# SPI1_MOSI (7.8,-7.7) 2.4, (1.3,-3.75) 1.8 mm.
for _n, _x, _y in (("SPI0_SCK", -9.0, -3.8),       # via (-9.3,-3.0): 2.76 -> 0.85 mm
                   ("SPI0_MOSI", -8.3, -3.0),      # via (-6.7,-2.3): 2.53 -> 1.75 mm
                   ("SPI0_MOSI", -18.3, 0.4),      # via (-18.3,-0.5): 1.63 -> 0.90 mm
                   ("SPI0_MISO", -21.8, -3.0),     # via (-20.2,-2.4): 2.21 -> 1.71 mm
                   ("SPI1_MISO", 0.0, -5.25),      # via (0.0,-3.75): 1.95 -> 1.50 mm
                   ("SPI1_MISO", 6.05, -0.45),     # via (6.95,0.35): 1.68 -> 1.20 mm
                   ("DSHOT4_MCU", -8.2, 12.0)):    # via (-7.4,11.7): 1.65 -> 0.85 mm
    V("GND", _x, _y)
