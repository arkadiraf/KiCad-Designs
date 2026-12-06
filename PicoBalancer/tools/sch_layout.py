"""PicoBalancer schematic layout for gen_schematic.py (SparkFun style, docs/schematic_style/SCHEMATIC_STYLE.md).

Two A3 sheets: the root sheet holds the power path (charger, Pico switch, cells, boost, Power Rails), the second
(pin-less sheet symbol) the Pico, the BNO086 and the two motor drivers. The charger / Pico switch / boost / BNO086
blocks follow Pico2W_TestBoard and the drone frame, which share these circuits.
Coordinates in mm (y down). Block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])} relative to the cell,
notes [(text, x, y)], flags [(net, x, y[, side])], decouple {cap: ic}. Wires, labels and rails come from
design.build_nets(). Symbol origins on 2.54 mm.
"""
A3 = (420.0, 297.0)
FRAME = (12.7, 12.7, 406.4, 284.48)

_RAILS = [  # Power Rails table (SCHEMATIC_STYLE 3.1)
    (5.08, ["Rail", "VBUS", "SYS", "BAT", "VSYS", "5V1", "3V3", "GND"]),
    (20.32, ["Source", "USB-C J5 (5.1k Rd)", "BQ25606 buck", "2 x 18650 via Q1 / Q2", "TPS22810 + D2",
             "TPS61235P from BAT", "Pico 3V3(OUT)", "cells -, USB"]),
    (66.04, ["Usage", "charger input", "Pico switch, STAT LED", "boost, VBAT divider", "Pico VSYS (pin 39)",
             "MP6550 VIN x 2", "BNO086, encoders", "all"]),
    (116.84, ["Voltage", "5 V", "3.5-4.2 V", "3.0-4.2 V", "SYS - 0.3 V", "5.1 V", "3.3 V", "0 V"]),
    (142.24, ["Max", "3.2 A (ILIM)", "3.2 A", "~6 A (boost in)", "~0.3 A", "2.44 A (CC)", "300 mA", "-"]),
]

_CELL = lambda bt, f, qp, qn, rgs, rg, rpd: {bt: (12.7, 55.88, 0), f: (33.02, 30.48, 90), rpd: (25.4, 63.5, 0),
                                              qp: (55.88, 30.48, 90), rgs: (68.58, 45.72, 180),
                                              qn: (55.88, 66.04, 0, "right"), rg: (40.64, 66.04, 90)}
# P-FET turned 90 deg: drain (CELLx_F) left, source (BAT) right, gate down to R28 / R29 (to BAT) and the N-FET drain

POWER = dict(
    name="Power", file="PicoBalancer.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="PicoBalancer: power path",
    comment="BQ25606 charger, Pico switch, 2 x 18650 + reverse protection, 5.1 V boost",
    subsheet=dict(at=(330.2, 228.6, 50.8, 12.7)),
    blocks=[
        dict(title="USB-C + LiPo Charger (BQ25606)", cell=(12.7, 12.7, 215.9, 127.0),
             parts={"J5": (22.86, 60.96, 0), "R13": (50.8, 99.06, 0), "R14": (58.42, 99.06, 0),
                    "C20": (63.5, 38.1, 0), "C21": (73.66, 38.1, 0), "C22": (83.82, 38.1, 0),
                    "U6": (106.68, 58.42, 0),
                    "R16": (78.74, 86.36, 0), "R15": (88.9, 86.36, 0),
                    "C27": (127.0, 30.48, 0), "L1": (137.16, 40.64, 90),
                    "C23": (152.4, 30.48, 0), "C24": (162.56, 30.48, 0), "C25": (172.72, 30.48, 0),
                    "C26": (129.54, 55.88, 0), "R17": (139.7, 58.42, 0),
                    "R18": (152.4, 83.82, 0), "R19": (162.56, 83.82, 0), "TH1": (172.72, 83.82, 0),
                    "D1": (187.96, 76.2, 0), "R20": (195.58, 63.5, 0), "R36": (182.88, 93.98, 90)},
             notes=[("ICHG = 677 / R15 = 2.82 A (R15 240R)\nILIM = 3.2 A (R16 150R)\nVSET open: 4.208 V", 100.0, 101.6),
                    ("TS: R17 5.1k / R18 30k, R19 10k = 25 C\n(TH1 103AT-2 DNP option)", 146.0, 106.68)],
             flags=[("VBUS", 7.62, 22.86), ("GND", 30.48, 22.86)]),
        dict(title="Pico Power Switch (TPS22810)", cell=(215.9, 12.7, 406.4, 127.0),
             parts={"R34": (10.16, 40.64, 0), "SW1": (17.78, 60.96, 0, "below", "mirror"), "R21": (38.1, 60.96, 90),
                    "R22": (50.8, 78.74, 0), "R23": (58.42, 43.18, 0), "C28": (66.04, 78.74, 0),
                    "U7": (86.36, 60.96, 0), "C29": (109.22, 78.74, 0),
                    "D2": (116.84, 50.8, 0, "mirror"), "R24": (116.84, 38.1, 90),
                    "R25": (139.7, 63.5, 0), "D3": (139.7, 78.74, 90),
                    "R26": (165.1, 60.96, 0), "R27": (165.1, 78.74, 0), "C30": (175.26, 78.74, 0)},
             notes=[("SW1 throws: SYS (through R34) = on, GND = off -> R21 -> EN/UVLO.\n"
                     "UVLO 3.22 V on / 2.65 V off: R21 150k, R22 100k, R23 1.27M (hysteresis from VSW).\n"
                     "D2 blocks back-feed from the Pico's own USB; R24 0R bypass DNP. D3 green = VSYS on.\n"
                     "VBAT_SENSE = BAT / 2 (R26 / R27 100k, C30) -> GP28 (ADC2), ~21 uA always.", 5.08, 96.52)],
             flags=[("VSYS", 129.54, 25.4, -1), ("BAT", 177.8, 25.4, -1)]),
        dict(title="Cell 1 + Reverse Protection", cell=(12.7, 127.0, 101.6, 215.9),
             parts=_CELL("BT1", "F1", "Q1", "Q3", "R28", "R30", "R32")),
        dict(title="Cell 2 + Reverse Protection", cell=(101.6, 127.0, 190.5, 215.9),
             parts=_CELL("BT2", "F2", "Q2", "Q4", "R29", "R31", "R33")),
        dict(title="Power Rails", cell=(12.7, 215.9, 190.5, 284.48),
             notes=[("\n".join(col), x, 10.16) for x, col in _RAILS] +
                   [("Per cell: holder -> PPTC (2.6 A hold) -> P-FET (drain -> source = BAT). A reversed or empty cell\n"
                     "leaves the P-FET off (Qn gate from its own cell through 10k, 1M bleed).", 5.08, 50.8)], parts={}),
        dict(title="5V1 Boost for the Motors (TPS61235P)", cell=(190.5, 127.0, 317.5, 284.48),
             parts={"C14": (10.16, 50.8, 0), "C15": (20.32, 50.8, 0), "L2": (40.64, 35.56, 90),
                    "U5": (63.5, 50.8, 0), "R11": (40.64, 76.2, 0),
                    "R12": (88.9, 76.2, 0), "C19": (96.52, 76.2, 0),
                    "C16": (88.9, 45.72, 0), "C17": (99.06, 45.72, 0), "C18": (109.22, 45.72, 0)},
             notes=[("Input on BAT. EN = BOOST_EN from the Pico (R11 100k pull-down).\n"
                     "CC limit = 1.244 V / R12 x 1e5 = 2.44 A (R12 51k);\n"
                     "41.2k = 3.0 A (copper sized for 3 A).", 5.08, 100.0)]),
        dict(title="MCU, IMU & Motors", cell=(317.5, 127.0, 406.4, 248.92), parts={},
             notes=[("Sheet 2: Pico W / Pico 2 W,\nBNO086, 2 x MP6550 + wire pads", 5.08, 20.32)]),
    ],
)

_DRV = lambda u, cvin, cvcc, c33, riset, cvis, jw: {cvin: (20.32, 40.64, 0), u: (45.72, 50.8, 0),
                                                    c33: (68.58, 63.5, 0), cvcc: (78.74, 63.5, 0),
                                                    cvis: (88.9, 63.5, 0), riset: (99.06, 63.5, 0),
                                                    jw: (114.3, 38.1, 0)}   # J pads 5 / 6 level with OUT1 / OUT2


MCU = dict(
    name="MCU, IMU & Motors", file="PicoBalancer_MCU.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="PicoBalancer: MCU, IMU, motor drivers",
    comment="Pico W / Pico 2 W on sockets, BNO086 (SPI1), 2 x MP6550 with encoder wire pads",
    blocks=[
        dict(title="Raspberry Pi Pico W / Pico 2 W (on sockets)", cell=(12.7, 12.7, 139.7, 160.02),
             parts={"U1": (63.5, 66.04, 0)},
             notes=[("2 x 1x20 female sockets (J1 / J2, no symbol), rows 17.78 mm.\n"
                     "GP23 / 24 / 25 / 29: radio (CYW43439).\n"
                     "CHG_STAT (GP4): internal pull-up in firmware.", 5.08, 132.0)]),
        dict(title="BNO086 IMU (SPI1)", cell=(139.7, 12.7, 330.2, 160.02),
             parts={"U2": (88.9, 66.04, 0), "Y1": (45.72, 88.9, 0), "C1": (35.56, 99.06, 0), "C2": (55.88, 99.06, 0),
                    "C3": (73.66, 30.48, 0), "C4": (83.82, 30.48, 0), "C5": (60.96, 86.36, 0),
                    "R2": (43.18, 45.72, 0), "R7": (35.56, 45.72, 0),
                    "TP1": (48.26, 38.1, 0), "TP2": (55.88, 38.1, 0),
                    "R6": (137.16, 25.4, 0), "R5": (144.78, 25.4, 0),
                    "R1": (154.94, 25.4, 0), "R3": (165.1, 25.4, 0), "R4": (175.26, 25.4, 0)},
             decouple={"C3": "U2", "C4": "U2"},
             notes=[("CEVA BNO08X datasheet + SparkFun BNO086 breakout. PS1 + PS0/WAKE high at reset = SPI.\n"
                     "CLKSEL0 = GND: 32.768 kHz crystal Y1 with 22 pF (12.5 pF load).\n"
                     "TP1 / TP2: short BOOTN to GND during reset for the bootloader.", 5.08, 128.0)]),
        dict(title="User LED", cell=(330.2, 12.7, 406.4, 86.36),
             parts={"R35": (25.4, 33.02, 0), "D4": (25.4, 50.8, 90)},
             notes=[("D4 blue, GP19 high = on", 5.08, 66.04)]),
        dict(title="Motor Enable", cell=(330.2, 86.36, 406.4, 160.02),
             parts={"R10": (25.4, 33.02, 0)},
             notes=[("R10 pull-down on MOTOR_EN:\nPico off or in reset = drivers asleep", 5.08, 55.88)]),
        dict(title="Motor Driver 1 (left, MP6550)", cell=(12.7, 160.02, 152.4, 284.48),
             parts=_DRV("U3", "C6", "C8", "C10", "R8", "C12", "J7"),
             decouple={"C6": "U3"},
             notes=[("ISET 4.3k: trip at 1.16 A (VISEN 0.43 V/A to the ADC).\n"
                     "nSLEEP_LDO = GND (internal LDO off). Wire pads (Pololu 4761):\n"
                     "1 GND, 2 B, 3 A, 4 VCC 3V3, 5 M2 (OUT1), 6 M1 (OUT2).", 5.08, 104.14)]),
        dict(title="Motor Driver 2 (right, MP6550)", cell=(152.4, 160.02, 292.1, 284.48),
             parts=_DRV("U4", "C7", "C9", "C11", "R9", "C13", "J8"),
             decouple={"C7": "U4"}),
    ],
)

SHEETS = [POWER, MCU]
