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
Ti("SPI0_MOSI", W, (-1.5, -1.263), (-1.5, -1.8), (-2.3, -2.6));              Vi("SPI0_MOSI", -2.3, -2.6)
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
# 3V3 trunk = a 3V3 copper strip on In2 (gen_fc2.V3_STRIP, 2.0-2.4 mm, over the In2 GND pour): a via of another net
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
else:
    T("3V3", W3, (-16.47, 8.6), (-16.47, 7.3), layer="F");                   V("3V3", -16.47, 7.3)
# 1.8 V LDO U6: VIN pin 1 + EN pin 3 (round the GND pin 2) + C16; via into the In2 strip (mid: its -x branch at y 5.0)
TL("3V3", W3, (-22.14, 10.45), (-23.45, 10.45), (-23.45, 7.2))
TL("3V3", W3, (-22.14, 8.55), (-23.45, 8.55))
TL("3V3", W3, (-24.6, 8.72), (-24.6, 7.2), (-23.45, 7.2));                    V("3V3", -23.45 + _lx, 7.2 + _ly)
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
