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
T("3V3_SENS", W, (0.5, 1.263), (0.5, 3.225))                                  # VDD -> C1 pad 1 (C1 at y 4.0)
T("GND", W, (0.5, 4.775), (0.5, 5.65));                                       V("GND", 0.5, 5.65)  # C1 pad 2
T("IMU_CS_GYR", W, (-0.5, 1.263), (-0.5, 2.0), (-0.8, 2.3), (-0.8, 2.7));     V("IMU_CS_GYR", -0.8, 2.7)

# BMP581 moved to the rear +y side (user 3 Dec: barometer to one side, the rest in the centre): the v01 escapes,
# drawn round (-6, 0) with C3 at (-6, 2.6), shifted by BMP_OFF.
BMP_OFF = (-8.0, 4.0)


def Tb(net, w, *pts, layer="B"):
    T(net, w, *[(x + BMP_OFF[0], y + BMP_OFF[1]) for x, y in pts], layer=layer)


def Vb(net, x, y, d=0.6, drill=0.3):
    V(net, x + BMP_OFF[0], y + BMP_OFF[1], d, drill)


# ------------------------------------------------------------------ U3 BMP581 --------------------------------------
# 3V3_SENS: VDD (10) + VDDIO (1) at the -y / +x corner, SDO (5) + CSB (6) at the +y / -x corner, both to C3 pad 1
Tb("3V3_SENS", W, (-5.238, -0.5), (-5.238, -1.0), (-5.75, -1.0), (-5.75, -0.763))
Tb("3V3_SENS", W, (-5.238, -1.0), (-4.0, -1.0), (-4.0, 2.6), (-5.225, 2.6))   # C3 at y 2.6
Tb("3V3_SENS", W, (-6.762, 0.5), (-7.2, 0.5), (-7.2, 1.0), (-6.25, 1.0), (-6.25, 0.763))
Tb("3V3_SENS", W, (-6.25, 1.0), (-6.25, 1.3), (-5.6, 1.3), (-5.6, 2.2))
# GND: VSS 8 + 9 (+x side) and VSS 3 (-x side), each to a via
Tb("GND", W, (-5.238, 0.5), (-5.238, 0.0))
Tb("GND", W, (-5.238, 0.25), (-4.75, 0.25));                                   Vb("GND", -4.75, 0.25)
Tb("GND", W, (-6.762, -0.5), (-7.05, -0.8), (-7.05, -1.2));                    Vb("GND", -7.05, -1.2)
Tb("GND", W, (-6.775, 2.6), (-7.6, 2.6), (-7.6, 3.4));                         Vb("GND", -7.6, 3.4)   # C3 pad 2
# I2C out to free stub ends (the router continues from there)
Tb("I2C_SDA", W, (-6.762, 0.0), (-7.8, 0.0))
Tb("I2C_SCL", W, (-6.25, -0.763), (-6.25, -2.0))


# GND vias in the four standoff arms (v01): every layer's GND tied in each arm
for _sx in (1, -1):
    for _sy in (1, -1):
        V("GND", _sx * 22.35, _sy * 14.41)
