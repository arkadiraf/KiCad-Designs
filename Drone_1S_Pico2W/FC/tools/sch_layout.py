"""FC v01 schematic layout for gen_schematic.py (SparkFun style, docs/schematic_style/SCHEMATIC_STYLE.md).

Coordinates in mm (y down). Block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])} relative to the cell,
notes [(text, x, y)], flags [(net, x, y[, side])], decouple {cap: ic}. Wires, labels and rails come from
fc_design.build_nets(). Symbol origins on 2.54 mm.
"""
A3 = (420.0, 297.0)
FRAME = (12.7, 12.7, 406.4, 284.48)

_RAILS = [  # Power Rails table (SCHEMATIC_STYLE 3.1): columns at these x offsets
    (5.08, ["Rail", "VSYS", "3V3", "3V3_SENS", "GND"]),
    (25.4, ["Source", "frame Pico switch (TPS22810 + D2) via J2.5 / J2.6", "Pico 3V3(OUT), pin 36",
            "3V3 -> L1 1 uH + C3 4.7 uF", "frame via J1 / J2 pins 1-2"]),
    (104.14, ["Usage", "Pico VSYS (pin 39), Flow deck VCOM (P2.9)", "I2C / PI_INT pull-ups, Flow deck VCC (P1.1), L1",
              "BMI088 + BMP581", "all"]),
    (182.88, ["Voltage", "3.0-4.2 V (1S)", "3.3 V", "3.3 V", "0 V"]),
    (213.36, ["Max", "~0.3 A", "300 mA (Pico)", "~10 mA", "-"]),
]

SHEETS = [dict(
    name="FC v01", file="Drone_1S_FC.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="1S Pico 2 W drone - flight controller module (v01)",
    comment="Pico 2 W + BMI088 + BMP581 + Flow deck v2 headers + board-to-board headers to the frame",
    blocks=[
        dict(title="Raspberry Pi Pico 2 W", cell=(12.7, 12.7, 152.4, 160.02),
             parts={"U1": (63.5, 66.04, 0)},
             notes=[("Castellated on the FC top, soldered by the edge pads only (edge-only footprint).\n"
                     "VBUS, RUN, ADC_VREF, 3V3_EN open: the Pico runs from VSYS. BOOT / SWD: the module's own.\n"
                     "SPI0: BMI088. I2C0: BMP581 + Flow deck. SPI1: Flow deck PMW3901. UART0: Pi Zero link.",
                     5.08, 132.0)],
             flags=[("VSYS", 101.6, 20.32)]),
        dict(title="BMI088 IMU + BMP581 Barometer", cell=(152.4, 12.7, 279.4, 160.02),
             parts={"L1": (17.78, 30.48, 90), "C3": (30.48, 40.64, 0),
                    "U2": (78.74, 60.96, 0), "C1": (27.94, 58.42, 0), "C4": (38.1, 58.42, 0),
                    "U3": (78.74, 114.3, 0), "C2": (40.64, 104.14, 0), "C5": (30.48, 104.14, 0),
                    "R1": (109.22, 93.98, 0), "R2": (119.38, 93.98, 0)},
             notes=[("3V3_SENS = 3V3 through L1 1 uH + C3 4.7 uF (Crazyflie Bolt)\n"
                     "BMI088 on SPI0 (PS = GND); BMP581 on I2C0, 0x47 (SDO high, CSB high)\n"
                     "R1 / R2 4.7 k: I2C0 pull-ups (the Flow deck adds none)", 5.08, 138.0)],
             flags=[("3V3_SENS", 50.8, 20.32)],
             decouple={"C1": "U2", "C4": "U2", "C2": "U3", "C5": "U3"}),
        dict(title="Board-to-Board (to the frame) + DShot", cell=(279.4, 12.7, 406.4, 160.02),
             parts={"J1": (66.04, 71.12, 0), "J2": (119.38, 71.12, 0),
                    "R3": (50.8, 66.04, 90), "R6": (50.8, 83.82, 90, "below"),      # DShot 1 / 4 on J1.3 / J1.10
                    "R4": (104.14, 66.04, 90), "R5": (104.14, 83.82, 90, "below"),  # DShot 2 / 3 on J2.3 / J2.10
                    "R8": (30.48, 73.66, 90), "R7": (20.32, 68.58, 0)},    # PI_INT: R7 up to 3V3 over the R8 node
             notes=[("J1 / J2: Wurth 62001011121 into the frame's Sullins J5 / J6 (header remap 4 Dec).\n"
                     "DShot: 100 R at the Pico (Bolt). PI_INT: R7 10 k pull-up, R8 1 k series (the Pi pulls low).\n"
                     "J2.7 spare.", 5.08, 138.0)],
             flags=[("GND", 60.96, 20.32)]),
        dict(title="Flow Deck v2 Headers", cell=(12.7, 160.02, 165.1, 284.48),
             parts={"P1": (45.72, 55.88, 0), "P2": (106.68, 55.88, 0)},
             notes=[("Samtec TMM-110-01-T-S-SM-P, Crazyflie deck pinout, pin 1 at the front.\n"
                     "P1 (left): 1 VCC 3V3, 4 SDA, 5 SCL, 8 IO_3 = FLOW_CS, 10 GND.\n"
                     "P2 (right): 3 SCK, 4 MISO, 5 MOSI (SPI1), 9 VCOM = VSYS.\n"
                     "Posts trimmed to ~1.9 mm for the Flow deck; full 3.2 mm for the Qwiic deck.", 5.08, 100.0)]),
        dict(title="Power Rails", cell=(165.1, 160.02, 406.4, 205.74),
             notes=[("\n".join(col), x, 10.16) for x, col in _RAILS], parts={}),
    ],
)]
