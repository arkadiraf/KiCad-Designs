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
Ti("IMU_INT_ACC", W, (2.012, 0.0), (2.5, 0.0), (2.9, -0.4), (2.9, -0.95));     Vi("IMU_INT_ACC", 2.9, -0.95)
# supply / GND row (y +1.263): GND pins 2, 4, 6, 7 -> bar under the body -> tented via
for x in (1.0, 0.0, -1.0, -1.5):
    Ti("GND", W, (x, 1.263), (x, 0.55))
Ti("GND", W, (-1.5, 0.55), (1.0, 0.55))
Vi("GND", -0.25, 0.25)




# BMI088 VDD (pin 3, at (1.263, -0.5) after the turn) -> C1 at the bottom end of the IMU (caps top / bottom, user 3 Dec):
# out past the supply-row pad ends, down beside the row, into C1 pad 1; C1 pad 2 -> GND via below it.
Tc("3V3_SENS", W, (1.263, -0.5), (1.95, -0.5), (1.95, -5.2), (1.1, -5.475))
Tc("GND", W, (1.1, -7.025), (2.05, -7.4));                                     Vc("GND", 2.05, -7.4)   # beside C1, clear of the Pico pads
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
# 3V3_SENS: VDD (10) + VDDIO (1) at the -y / +x corner, SDO (5) + CSB (6) at the +y / -x corner, both to C3 pad 1
Tb("3V3_SENS", W, (-5.238, -0.5), (-5.238, -1.0), (-5.75, -1.0), (-5.75, -0.763))
Tb("3V3_SENS", W, (-5.238, -1.0), (-4.0, -1.0), (-4.0, 4.1), (-5.225, 4.1))     # C3 at y 4.1 (2 mm)
Tb("3V3_SENS", W, (-6.762, 0.5), (-7.2, 0.5), (-7.2, 1.0), (-6.25, 1.0), (-6.25, 0.763))
Tb("3V3_SENS", W, (-6.25, 1.0), (-6.25, 1.3), (-5.6, 1.3), (-5.6, 3.7))
# GND: VSS 8 + 9 (+x side) and VSS 3 (-x side), each to a via
Tb("GND", W, (-5.238, 0.5), (-5.238, 0.0))
Tb("GND", W, (-5.238, 0.25), (-4.75, 0.25));                                   Vb("GND", -4.75, 0.25)
Tb("GND", W, (-6.762, -0.5), (-7.05, -0.8), (-7.05, -1.2));                    Vb("GND", -7.05, -1.2)
Tb("GND", W, (-6.775, 4.1), (-7.6, 4.1), (-7.6, 4.9));                         Vb("GND", -7.6, 4.9)   # C3 pad 2
# I2C out to free stub ends (the router continues from there)
Tb("I2C_SDA", W, (-6.762, 0.0), (-7.8, 0.0))
Tb("I2C_SCL", W, (-6.25, -0.763), (-6.25, -2.0))


# GND vias in the four standoff arms (v01): every layer's GND tied in each arm
for _sx in (1, -1):
    for _sy in (1, -1):
        V("GND", _sx * 22.35, _sy * 14.41)
