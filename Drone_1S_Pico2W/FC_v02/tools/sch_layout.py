"""FC v02 schematic layout for gen_schematic.py (SparkFun style, docs/schematic_style/SCHEMATIC_STYLE.md).

Coordinates in mm (y down). Block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])} relative to the cell,
notes [(text, x, y)], flags [(net, x, y[, side])], decouple {cap: ic}. Wires, labels and rails come from
fc2_design.build_nets(). Symbol origins on 2.54 mm.
"""
A3 = (420.0, 297.0)
FRAME = (12.7, 12.7, 406.4, 284.48)

SHEETS = [dict(
    name="FC v02", file="Drone_1S_FC_v02.kicad_sch", paper="A3", size=A3, frame=FRAME,
    title="1S Pico 2 W drone - flight controller v02",
    comment="Pico 2 W, BMI088, BMP581, TMF8829 ToF + PMW3901 flow (SPI1), board-to-board to the frame",
    blocks=[
        dict(title="Raspberry Pi Pico 2 W", cell=(12.7, 12.7, 152.4, 160.02),
             # series parts in line with their GPIO pins (DShot 100 R, PI_INT 1k + 10k pull-up), labels outboard
             parts={"U1": (63.5, 66.04, 0),
                    "R5": (25.4, 50.8, 270), "R4": (25.4, 91.44, 270),        # GP2 / GP15 (left row)
                    "R6": (101.6, 63.5, 90), "R3": (101.6, 91.44, 90),          # GP27 / GP16 (right row)
                    "R12": (99.06, 74.93, 0), "R13": (109.22, 81.28, 90)},     # GP19 PI_INT
             notes=[("Castellated on the FC top, hand-soldered by the edge only (no pads under the module).\n"
                     "BOOTSEL / SWD: the module's own button and SWCLK / GND / SWDIO pads. All 26 GPIOs used:\n"
                     "frame lines on the FC v01 GPIOs; SENS_EN (GP8) enables the ToF + flow sensor together.\n"
                     "SPI0: BMI088 + BMP581. SPI1: TMF8829 (mode 0, <= 20 MHz) + PMW3901 (mode 3, <= 2 MHz).", 5.08, 128.0)],
             flags=[("VSYS", 101.6, 20.32)]),
        dict(title="BMI088 IMU + BMP581 Barometer", cell=(152.4, 12.7, 279.4, 160.02),
             parts={"L1": (17.78, 30.48, 90), "C4": (25.4, 40.64, 0),
                    "U2": (63.5, 60.96, 0), "C1": (27.94, 50.8, 0), "C2": (38.1, 50.8, 0),
                    "U3": (63.5, 114.3, 0), "C3": (40.64, 104.14, 0), "C18": (30.48, 104.14, 0),
                    "R1": (104.14, 96.52, 0)},
             notes=[("3V3_SENS = 3V3 through L1 1 uH + C4 4.7 uF (Crazyflie Bolt)\n"
                     "BMI088 + BMP581 on SPI0 (PS = GND; BMP581 CS = GP21)", 5.08, 138.0)],
             flags=[("3V3_SENS", 45.72, 20.32)],
             decouple={"C1": "U2", "C2": "U2", "C3": "U3", "C18": "U3"}),
        dict(title="Board-to-Board (to the frame)", cell=(279.4, 12.7, 406.4, 160.02),
             parts={"J1": (45.72, 66.04, 0), "J2": (104.14, 66.04, 0)},
             notes=[("J1 / J2: Wurth 62001011121 into the frame's Sullins J5 / J6 (4 Dec remap, as FC v01).\n"
                     "Pi Zero link: UART0 (GP0 TX / GP1 RX) on J1.7 / 8; PI_INT on J1.6:\n"
                     "GP19 <- R13 1k <- J1.6, R12 10k pull-up (the Pi pulls low). J2.7 spare.\n"
                     "DShot 100 R (R3-R6) and R12 / R13 sit at their Pico pins.", 5.08, 134.0)],
             flags=[("GND", 60.96, 20.32)]),
        dict(title="TMF8829 Multi-Zone ToF (bottom, facing down)", cell=(12.7, 160.02, 165.1, 284.48),
             parts={"U4": (76.2, 58.42, 0), "C10": (20.32, 30.48, 0), "C5": (30.48, 30.48, 0), "C6": (40.64, 30.48, 0),
                    "C7": (50.8, 30.48, 0), "C9": (20.32, 60.96, 0), "C8": (30.48, 66.04, 0),
                    "R7": (50.8, 93.98, 0), "R8": (45.72, 74.93, 90), "R9": (129.54, 40.64, 0)},
             decouple={"C5": "U4", "C6": "U4", "C7": "U4", "C8": "U4", "C9": "U4"},
             notes=[("ams OSRAM TMF8829-1A (DS001140 v2-00 Fig. 23). SPI mode: SCL to VIO, SDA to GND.\n"
                     "VDDD 1.8 V from U6 (keeps the junction < 100 C). ~117 mA ranging pulses on 3V3: C10.\n"
                     "EN = SENS_EN (with the flow NRESET), low (R7) until the firmware starts it.\n"
                     "INT open drain (R8), not on a GPIO: the firmware polls INT_STATUS (0xE1).", 5.08, 106.0)]),
        dict(title="PMW3901 / PAW3903 Optical Flow (bottom, facing down)", cell=(165.1, 160.02, 292.1, 284.48),
             parts={"U5": (71.12, 55.88, 0), "C11": (17.78, 30.48, 0), "C12": (27.94, 30.48, 0), "C13": (38.1, 30.48, 0),
                    "C14": (22.86, 76.2, 0), "C15": (33.02, 76.2, 0), "R11": (106.68, 33.02, 0)},
             decouple={"C11": "U5", "C12": "U5", "C13": "U5", "C14": "U5", "C15": "U5"},
             notes=[("PixArt PMW3901MB-TXQT + LN03-ZSZ lens (Flow deck v2 sensor), LCSC C43496881.\n"
                     "VDD 1.8 V (U6), VDDIO 3.3 V. NRESET = SENS_EN (R7 holds it in reset).\n"
                     "MOTION open: polled over SPI.\n"
                     "Also fits PAW3903E1-TXQT + L214-ZSZ lens: pin 20 (LED_N there) to GND.", 5.08, 108.0)]),
        dict(title="1.8 V LDO (TLV70218)", cell=(292.1, 160.02, 406.4, 284.48),
             parts={"U6": (55.88, 30.48, 0), "C16": (33.02, 40.64, 0), "C17": (81.28, 40.64, 0)},
             decouple={"C16": "U6", "C17": "U6"},
             notes=[("3V3 -> 1V8, 300 mA: TMF8829 VDDD (< 100 mA)\n+ PMW3901 VDD (9 mA).\n"
                     "EN on 3V3 (always on): 1V8 is up before SENS_EN\n"
                     "raises the TMF8829 EN (DS001140 7.2.1).", 5.08, 60.96)]),
    ],
)]
