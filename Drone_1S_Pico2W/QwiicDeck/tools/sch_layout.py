"""Qwiic deck schematic layout for gen_schematic.py (SparkFun style, docs/schematic_style/SCHEMATIC_STYLE.md).

Coordinates in mm (y down). Block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])} relative to the cell,
notes [(text, x, y)], flags [(net, x, y[, side])], decouple {cap: ic}. Wires, labels and rails come from
deck_design.build_nets(). Symbol origins on 2.54 mm.
"""
A4 = (297.0, 210.0)
FRAME = (12.7, 12.7, 284.48, 195.58)

_RAILS = [  # Power Rails table (SCHEMATIC_STYLE 3.1): columns at these x offsets
    (5.08, ["Rail", "3V3", "GND"]),
    (17.78, ["Source", "FC 3V3 (Pico 3V3 out) via P1.1", "FC via P1.10"]),
    (63.5, ["Usage", "Qwiic device (J3.2), C1", "Qwiic J3.1, shell"]),
    (104.14, ["Voltage", "3.3 V (3.0 V on a Crazyflie)", "0 V"]),
]

SHEETS = [dict(
    name="Qwiic deck", file="Drone_1S_QwiicDeck.kicad_sch", paper="A4", size=A4, frame=FRAME,
    title="1S Pico 2 W drone - Qwiic deck (Flow deck replacement)",
    comment="Crazyflie-deck adapter: FC deck I2C (left row 1 / 4 / 5 / 10) -> SparkFun Qwiic J3",
    blocks=[
        dict(title="Deck Sockets (onto the FC P1 / P2)", cell=(12.7, 12.7, 152.4, 127.0),
             parts={"J1": (38.1, 60.96, 0), "J2": (101.6, 60.96, 0)},
             notes=[("Sullins NPPN101BFLD-RC 1x10 2.00 mm SMD on the deck top, pin 1 at the front.\n"
                     "J1 (left) = FC P1: 1 VCC 3V, 4 SDA, 5 SCL, 10 GND (Crazyflie deck standard).\n"
                     "J2 (right) = FC P2: mechanical only, no nets.\n"
                     "FC P1 / P2 posts stay at 3.20 mm (untrimmed) to reach the 2.5 mm deep contacts.", 5.08, 96.52)],
             flags=[("3V3", 50.8, 20.32), ("GND", 88.9, 20.32)]),
        dict(title="Qwiic Connector", cell=(152.4, 12.7, 284.48, 127.0),
             parts={"J3": (78.74, 60.96, 0, "right"), "C1": (35.56, 63.5, 0)},
             notes=[("JST SH SM04B-SRSS-TB on the bottom, opening at the rear edge.\n"
                     "SparkFun Qwiic pinout: 1 GND, 2 3.3V, 3 SDA, 4 SCL; shell (MP) to GND.\n"
                     "No pull-ups here: the FC has 4.7 k on SDA / SCL.", 5.08, 101.6)]),
        dict(title="Power Rails", cell=(12.7, 127.0, 152.4, 165.1),
             notes=[("\n".join(col), x, 10.16) for x, col in _RAILS], parts={}),
    ],
)]
