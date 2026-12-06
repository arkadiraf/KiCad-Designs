"""Frame schematic layout for gen_schematic.py (SparkFun style, docs/schematic_style/SCHEMATIC_STYLE.md).

Two A3 sheets as Pico2W_TestBoard (whose charger / Pico switch / boost / ESC-switch blocks this board shares): the root
sheet holds the power path, the second (pin-less sheet symbol) the four ESC switches and the board connectors.
Coordinates in mm (y down). Block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])} relative to the cell,
notes [(text, x, y)], flags [(net, x, y[, side])], decouple {cap: ic}. Wires, labels and rails come from
frame_design.build_nets(). Symbol origins on 2.54 mm.
"""
A3 = (420.0, 297.0)
FRAME = (12.7, 12.7, 406.4, 284.48)

_RAILS = [  # Power Rails table (SCHEMATIC_STYLE 3.1): columns at these x offsets
    (5.08, ["Rail", "VBUS", "SYS", "BAT", "VSYS", "5V1", "ESC1-4_V", "GND"]),
    (25.4, ["Source", "USB-C J10 (5.1k Rd sink)", "BQ25606 buck (power path)", "18650 tab pads BT1",
            "TPS22810 + D2 (MBR120)", "TPS61235P boost from BAT", "TPS22998 per ESC (U3-U6)", "cell - tab, USB shell"]),
    (88.9, ["Usage", "charger input (VBUS + VAC)", "TPS22810 (logic), STAT LED", "ESC switches, boost, charger BAT",
            "FC via J6.5 / J6.6 (Pico VSYS)", "Pi Zero 2 W via J8", "ESC + pads J1-J4", "all"]),
    (152.4, ["Voltage", "5 V", "3.5-4.2 V", "3.0-4.2 V", "SYS - 0.3 V", "5.1 V", "BAT", "0 V"]),
    (180.34, ["Max", "3.2 A (ILIM)", "3.2 A", "30 A peak (motors)", "~0.3 A", "2.44 A (CC)", "7.5 A each, 9 A burst", "-"]),
]

_ESC_PARTS = lambda u, c, rct, ron, j: {c: (12.7, 33.02, 0), u: (38.1, 50.8, 0), rct: (22.86, 83.82, 0),
                                        ron: (12.7, 83.82, 0), j: (73.66, 55.88, 0)}
_ESC_NOTE = ("TPS22998: VIN + VBIAS on BAT, 7 mOhm, 10 A cont.\n"
             "CT strapped to GND (0R) = ~2.5 ms soft start.\n"
             "ON pull-down 100k: Pico off = motor off.\n"
             "XSD7A pads: 1 +, 2 S, 3 / 4 GND, 5-7 motor (no net).")

POWER = dict(
    name="Power", file="Drone_1S_Frame.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="1S Pico 2 W drone - frame: power path",
    comment="USB-C BQ25606 charger, 18650 tabs, TPS22810 Pico switch, TPS61235P 5.1 V boost",
    subsheet=dict(at=(304.8, 236.22, 50.8, 12.7)),
    blocks=[
        dict(title="USB-C + LiPo Charger (BQ25606)", cell=(12.7, 12.7, 215.9, 127.0),
             parts={"J10": (22.86, 60.96, 0), "R1": (50.8, 99.06, 0), "R2": (58.42, 99.06, 0),
                    "C1": (63.5, 38.1, 0), "C23": (73.66, 38.1, 0), "C2": (83.82, 38.1, 0),
                    "U1": (106.68, 58.42, 0),
                    "R4": (78.74, 86.36, 0), "R3": (88.9, 86.36, 0),
                    "C7": (127.0, 30.48, 0), "L1": (137.16, 40.64, 90),
                    "C3": (152.4, 30.48, 0), "C4": (162.56, 30.48, 0), "C5": (172.72, 30.48, 0),
                    "C6": (129.54, 55.88, 0), "R5": (139.7, 58.42, 0),
                    "R6": (152.4, 83.82, 0), "TH1": (162.56, 83.82, 0),
                    "D1": (187.96, 76.2, 0), "R7": (195.58, 63.5, 0)},
             notes=[("ICHG = 677 / R3 = 2.82 A (R3 240R)\nILIM = 3.2 A (R4 150R)\nVSET open: 4.208 V", 100.0, 101.6),
                    ("TS window 2-61 C: R5 5.1k / R6 30k + TH1 103AT-2,\nbead taped to the cell", 146.0, 106.68)],
             flags=[("VBUS", 7.62, 22.86), ("GND", 30.48, 22.86)]),
        dict(title="18650 Cell", cell=(215.9, 12.7, 279.4, 127.0),
             parts={"BT1": (25.4, 55.88, 0)},
             notes=[("Tab pads on the frame top,\npad 1 = + at the front.\nMolicel P28A: 2.8 A std charge,\n"
                     "35 A max discharge.", 5.08, 88.9)],
             flags=[("BAT", 7.62, 22.86)]),
        dict(title="Pico Power Switch", cell=(279.4, 12.7, 406.4, 127.0),
             parts={"SW1": (17.78, 55.88, 0, "below", "mirror"), "R8": (38.1, 55.88, 90), "R9": (50.8, 73.66, 0),
                    "R10": (58.42, 38.1, 0), "C8": (66.04, 73.66, 0), "U2": (86.36, 55.88, 0),
                    "C9": (109.22, 73.66, 0), "D2": (111.76, 45.72, 0, "mirror")},
             notes=[("SW1 ON = SYS on EN: the Pico starts and enables the rest\n"
                     "(BOOST_EN, ON1-4 have 100k pull-downs). Internal UVLO 2.54 / 2.41 V.\n"
                     "Option: R8 150k + R9 100k + R10 1.27M -> 3.22 / 2.65 V (R9 / R10 DNP).\n"
                     "D2 blocks back-feed from the Pico's own USB.", 5.08, 90.0)],
             flags=[("VSYS", 119.38, 25.4, -1)]),
        dict(title="5V1 Boost for the Pi Zero 2 W (TPS61235P)", cell=(12.7, 127.0, 139.7, 284.48),
             parts={"C18": (10.16, 50.8, 0), "C19": (20.32, 50.8, 0), "L2": (40.64, 35.56, 90),
                    "U7": (63.5, 50.8, 0), "R19": (40.64, 76.2, 0),
                    "R20": (88.9, 76.2, 0), "C24": (96.52, 76.2, 0),
                    "C20": (88.9, 45.72, 0), "C21": (99.06, 45.72, 0), "C22": (109.22, 45.72, 0),
                    "J8": (114.3, 96.52, 0)},
             notes=[("Input on BAT. EN = BOOST_EN from the Pico (R19 100k pull-down).\n"
                     "CC limit = 1.244 V / R20 x 1e5 = 2.44 A (R20 51k).\n"
                     "J8 JST PH 2 A: prefer soldering the Pi's wires to the pads.", 5.08, 112.0)]),
        dict(title="Power Rails", cell=(139.7, 127.0, 406.4, 203.2),
             notes=[("\n".join(col), x, 10.16) for x, col in _RAILS], parts={}),
        dict(title="ESC Switches & Connectors", cell=(279.4, 203.2, 406.4, 284.48), parts={},
             notes=[("Sheet 2: four TPS22998 ESC switches (J1-J4),\nFC sockets J5 / J6, Pi Zero UART J7", 5.08, 15.24)]),
    ],
)

MOTORS = dict(
    name="ESC Switches & Connectors", file="Drone_1S_Frame_ESC.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="1S Pico 2 W drone - frame: ESC switches, connectors",
    comment="4 x TPS22998 ESC switches, DYS XSD7A seats, FC sockets, Pi Zero UART",
    blocks=[
        dict(title="ESC 1 (front left)", cell=(12.7, 12.7, 111.76, 160.02),
             parts=_ESC_PARTS("U3", "C10", "R15", "R11", "J1"), decouple={"C10": "U3"},
             notes=[(_ESC_NOTE, 5.08, 120.0)]),
        dict(title="ESC 2 (front right)", cell=(111.76, 12.7, 210.82, 160.02),
             parts=_ESC_PARTS("U4", "C11", "R16", "R12", "J2"), decouple={"C11": "U4"}),
        dict(title="ESC 3 (rear right)", cell=(210.82, 12.7, 309.88, 160.02),
             parts=_ESC_PARTS("U5", "C12", "R17", "R13", "J3"), decouple={"C12": "U5"}),
        dict(title="ESC 4 (rear left)", cell=(309.88, 12.7, 406.4, 160.02),
             parts=_ESC_PARTS("U6", "C13", "R18", "R14", "J4"), decouple={"C13": "U6"}),
        dict(title="FC Sockets (FC J1 / J2)", cell=(12.7, 160.02, 215.9, 284.48),
             parts={"J5": (60.96, 55.88, 0), "J6": (139.7, 55.88, 0)},
             notes=[("Sullins NPPN101BFLD-RC on the frame bottom; J5 = FC J1, J6 = FC J2 (header remap 4 Dec).\n"
                     "J6.7 spare. CHG_PG (open drain) uses the Pico's internal pull-up on GP13.", 5.08, 104.14)]),
        dict(title="Pi Zero 2 W UART", cell=(215.9, 160.02, 406.4, 284.48),
             parts={"J7": (50.8, 50.8, 0)},
             notes=[("JST SH 4 vertical to the Pi header:\n2 UART0_RX <- Pi GPIO14 TXD, 3 UART0_TX -> Pi GPIO15 RXD,\n"
                     "4 PI_INT (Pi pulls low; pull-up + 1k on the FC).", 5.08, 90.0)]),
    ],
)

SHEETS = [POWER, MOTORS]
