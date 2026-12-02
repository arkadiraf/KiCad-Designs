"""Schematic layout for gen_schematic.py: sheets, block cells and part positions (SparkFun style).

Coordinates in mm on the sheet (y down). Each block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])}
("below": fields under the part, "mirror": left-right flip, so a part can face its supply pin up) relative to
the cell's top-left corner, notes [(text, x, y)] relative to the cell, flags [(net, x, y[, side])] (PWR_FLAG for ERC;
side -1 puts the rail arrow left of the flag), decouple {cap: ic} (small ICs: the cap is wired to the IC's supply and
GND pins instead of getting its own symbols).
Wires, labels and power symbols are generated from tb_design.build_nets(); only positions live here.
Grid 1.27 mm; symbol origins on 2.54 mm so the pins land on the grid.
"""

A3 = (420.0, 297.0)
FRAME = (12.7, 12.7, 406.4, 284.48)          # drawing area inside the A3 border (block lines on it are not drawn)

POWER = dict(
    name="Power", file="Pico2W_TestBoard.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="Pico 2 W test board - power",
    comment="USB-C charger, 18650 holder, Pico switch, 5V1 boost, ESC switch + current sense",
    subsheet=dict(at=(304.8, 223.52, 38.1, 12.7)),
    blocks=[
        dict(title="USB-C + LiPo Charger (BQ25606)", cell=(12.7, 12.7, 215.9, 127.0),
             parts={"J1": (22.86, 60.96, 0), "R1": (50.8, 99.06, 0), "R2": (58.42, 99.06, 0),
                    "C1": (63.5, 38.1, 0), "C8": (73.66, 38.1, 0), "C2": (83.82, 38.1, 0),
                    "U1": (106.68, 58.42, 0),
                    "R4": (78.74, 86.36, 0), "R3": (88.9, 86.36, 0),
                    "C7": (127.0, 30.48, 0), "L1": (137.16, 40.64, 90),
                    "C3": (152.4, 30.48, 0), "C4": (162.56, 30.48, 0), "C5": (172.72, 30.48, 0),
                    "C6": (129.54, 55.88, 0), "R5": (139.7, 58.42, 0),
                    "R6": (152.4, 83.82, 0), "TH1": (162.56, 83.82, 0), "R8": (172.72, 83.82, 0),
                    "D1": (187.96, 76.2, 0), "R7": (195.58, 63.5, 0)},
             notes=[("ICHG = 677 / R3 = 2.82 A (R3 240R)\nILIM = 3.2 A (R4 150R)\nVSET open: 4.208 V", 100.0, 101.6),
                    ("NTC TH1 fitted, taped to the cell; R8 (10k = 25 C) DNP", 146.0, 95.0)],
             flags=[("VBUS", 7.62, 22.86), ("GND", 30.48, 22.86)]),
        dict(title="18650 Cell", cell=(215.9, 12.7, 279.4, 127.0),
             parts={"BT1": (15.24, 55.88, 0), "R15": (40.64, 50.8, 0), "R16": (40.64, 71.12, 0), "C11": (50.8, 71.12, 0)},
             notes=[("Keystone 1042 holder, pad 1 = +", 5.08, 88.9),
                    ("VBAT_SENSE = VBAT / 2 -> GP26 (ADC0)\n21 uA drain from the cell", 5.08, 96.52)],
             flags=[("BAT", 7.62, 22.86)]),
        dict(title="Pico Power Switch", cell=(279.4, 12.7, 406.4, 127.0),
             parts={"SW1": (17.78, 55.88, 0, "below", "mirror"), "R9": (38.1, 55.88, 90), "R10": (50.8, 73.66, 0),
                    "R11": (58.42, 38.1, 0), "C9": (66.04, 73.66, 0), "U2": (86.36, 55.88, 0),
                    "C10": (109.22, 73.66, 0), "D2": (111.76, 45.72, 0)},
             notes=[("SW1 ON = SYS on EN: the Pico starts and enables the rest\n"
                     "(BOOST_EN, ON1 have 100k pull-downs). Internal UVLO 2.54 / 2.41 V.\n"
                     "Option: R9 150k + R10 100k + R11 1.27M -> 3.22 / 2.65 V", 5.08, 90.0)],
             flags=[("VSYS", 119.38, 25.4, -1)]),
        dict(title="5V1 Boost for the Pi Zero 2 W (TPS61235P)", cell=(12.7, 127.0, 139.7, 284.48),
             parts={"C20": (10.16, 50.8, 0), "C21": (20.32, 50.8, 0), "L3": (40.64, 35.56, 90),
                    "U7": (63.5, 50.8, 0), "R24": (40.64, 76.2, 0),
                    "R25": (88.9, 76.2, 0), "C25": (96.52, 76.2, 0),
                    "C22": (88.9, 45.72, 0), "C23": (99.06, 45.72, 0), "C24": (109.22, 45.72, 0),
                    "J2": (114.3, 96.52, 0)},
             notes=[("Input on BAT (BQ25606 wants <= 20 uF on SYS). EN = BOOST_EN from the Pico (100k pull-down).\n"
                     "CC limit = 1.244 V / R25 x 1e5 = 2.44 A (R25 51k)", 5.08, 112.0)]),
        dict(title="ESC Switch + Current Sense", cell=(139.7, 127.0, 292.1, 284.48),
             parts={"C26": (12.7, 33.02, 0), "U8": (38.1, 50.8, 0), "R26": (22.86, 83.82, 0), "R27": (12.7, 83.82, 0),
                    "R28": (73.66, 45.72, 0), "U9": (101.6, 81.28, 0),
                    "C27": (81.28, 99.06, 0), "C28": (111.76, 58.42, 0), "R29": (124.46, 78.74, 90),
                    "C29": (134.62, 88.9, 0)},
             decouple={"C26": "U8", "C28": "U9"},
             notes=[("NEW: 5 mOhm Kelvin shunt after the switch, MCP6C04-050 (gain 50):\n"
                     "ESC_ISENSE = 0.25 V/A -> GP27 (ADC1); 10 A = 2.50 V, full scale 12.7 A.\n"
                     "Valid while VBAT > 2.8 V (VIP common mode). VIP draws 175 uA only while the switch is on.\n"
                     "TPS22998: CT strapped to GND (R26 0R) = ~2.5 ms soft start; ON pull-down R27.", 5.08, 112.0)]),
        dict(title="ESC + Motor", cell=(292.1, 127.0, 406.4, 203.2),
             parts={"J4": (25.4, 38.1, 0)},
             notes=[("DYS XSD7A on top of the arm, frame spacing; seat mirrored\n"
                     "across the arm for an ESC on top: 1 = + (ESC_V), 2 = S (DShot),\n"
                     "3 / 4 = GND, 5-7 = motor phases (motor wires solder to the ESC).\n"
                     "TPS22998: 10 A max continuous, 7 mOhm max (XSD7A: 7 A cont, 9 A burst).\n"
                     "1203 motor on the arm end, 9 mm PCD M2.", 45.72, 25.4)]),
        dict(title="MCU & Sensors", cell=(292.1, 203.2, 406.4, 248.92), parts={},
             notes=[("Sheet 2: Pico 2 W, BMI088, BMP581, BNO086,\nFlow deck v2 headers, Pi Zero USB", 55.88, 18.0)]),
    ],
)

MCU = dict(
    name="MCU & Sensors", file="MCU_Sensors.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="Pico 2 W test board - MCU and sensors",
    comment="Pico 2 W, BMI088 + BMP581 (FC: BMP390), BNO086 (PicoBalancer), Flow deck v2, Pi Zero USB",
    blocks=[
        dict(title="Pico 2 W", cell=(12.7, 12.7, 139.7, 160.02),
             parts={"U3": (63.5, 66.04, 0), "R12": (99.06, 81.28, 90), "R13": (25.4, 25.4, 0), "R14": (33.02, 25.4, 0)},
             notes=[("Pin map = FC (fc_design.py) except FLOW_CS GP9, CHG_PG GP1;\n"
                     "GP26 / GP27 = ADC (VBAT / 2, ESC current). GP16-18 spare (FC DSHOT2-4).\n"
                     "Underside TP2 / TP3 = USB D- / D+ to the Pi Zero (J3).\n"
                     "RP2350-E9 (review decision 1): drive ON1 / BOOST_EN as outputs, never inputs;\n"
                     "if an A2 part misbehaves, fit 4.7k for R24 / R27 (100k).", 5.08, 124.0)]),
        dict(title="BMI088 IMU + BMP581 Barometer", cell=(139.7, 12.7, 279.4, 160.02),
             parts={"L2": (17.78, 30.48, 90), "C14": (25.4, 40.64, 0),
                    "U4": (63.5, 60.96, 0), "C12": (27.94, 50.8, 0), "C30": (38.1, 50.8, 0),
                    "U5": (63.5, 114.3, 0), "C13": (40.64, 104.14, 0)},
             notes=[("3V3_SENS = 3V3 through L2 1 uH + C14 4.7 uF (Crazyflie Bolt / FC)\n"
                     "BMI088: SPI0, PS = GND. BMP581: I2C0 address 0x47 (SDO, CSB high)", 5.08, 138.0)],
             flags=[("3V3_SENS", 45.72, 20.32)],
             decouple={"C12": "U4", "C30": "U4", "C13": "U5"}),
        dict(title="Flow Deck v2 Headers", cell=(279.4, 12.7, 406.4, 160.02),
             parts={"P1": (35.56, 60.96, 0), "P2": (91.44, 60.96, 0)},
             notes=[("Crazyflie deck pinout (FC P1 / P2), rows 22 mm, pin 1 at the front.\n"
                     "VCC = 3V3 (VL53L1X / PMW3901 IO), VCOM = VSYS (PMW3901 LDO).", 5.08, 128.0)]),
        dict(title="BNO086 IMU", cell=(12.7, 160.02, 203.2, 284.48),
             parts={"U6": (88.9, 66.04, 0), "Y1": (45.72, 88.9, 0), "C15": (35.56, 99.06, 0), "C16": (55.88, 99.06, 0),
                    "C17": (73.66, 30.48, 0), "C18": (83.82, 30.48, 0), "C19": (60.96, 86.36, 0),
                    "R18": (43.18, 45.72, 0), "R23": (35.56, 45.72, 0),
                    "TP1": (48.26, 38.1, 0), "TP2": (55.88, 38.1, 0),
                    "R22": (137.16, 25.4, 0), "R21": (144.78, 25.4, 0),
                    "R17": (154.94, 25.4, 0), "R19": (165.1, 25.4, 0), "R20": (175.26, 25.4, 0)},
             decouple={"C17": "U6", "C18": "U6"},
             notes=[("SPI1 shared with the Flow deck; PS1 + PS0/WAKE high at reset = SPI.\n"
                     "TP1 / TP2: short BOOTN to GND during reset for the bootloader (PicoBalancer).", 5.08, 112.0)]),
        dict(title="Pi Zero 2 W USB", cell=(203.2, 160.02, 292.1, 248.92),
             parts={"J3": (45.72, 45.72, 0)},
             notes=[("The Pi is the Pico's USB host: D+ / D- from the\nPico's underside TP3 / TP2. No VBUS.", 5.08, 70.0)]),
    ],
)

SHEETS = [POWER, MCU]
