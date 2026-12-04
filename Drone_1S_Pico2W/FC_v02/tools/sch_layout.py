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
             parts={"U1": (63.5, 66.04, 0), "SW1": (20.32, 116.84, 0, "below")},
             notes=[("Castellated on the FC top. Underside pads: TP2 / TP3 USB D- / D+ (to the frame / Pi),\n"
                     "TP6 BOOTSEL (SW1). SWD: the module's own SWCLK / GND / SWDIO pads. All 26 GPIOs used.\n"
                     "SPI0: BMI088. SPI1: TMF8829 (mode 0, <= 20 MHz) + PMW3901 (mode 3, <= 2 MHz).", 5.08, 132.0)],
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
        dict(title="Board-to-Board (to the frame) + DShot", cell=(279.4, 12.7, 406.4, 160.02),
             parts={"J1": (35.56, 66.04, 0), "J2": (93.98, 66.04, 0),
                    "R6": (7.62, 40.64, 0), "R5": (15.24, 40.64, 0), "R4": (22.86, 40.64, 0), "R3": (30.48, 40.64, 0)},
             notes=[("J1 / J2: Wurth 62001011121 into the frame's Sullins J5 / J6 (v01 pinout).\n"
                     "J2.7 MOTOR_PG open (frame TPS22998: no PG). DShot: 100 R at the Pico.", 5.08, 142.0)],
             flags=[("GND", 60.96, 20.32)]),
        dict(title="TMF8829 Multi-Zone ToF (bottom, facing down)", cell=(12.7, 160.02, 165.1, 284.48),
             parts={"U4": (76.2, 58.42, 0), "C10": (20.32, 30.48, 0), "C5": (30.48, 30.48, 0), "C6": (40.64, 30.48, 0),
                    "C7": (50.8, 30.48, 0), "C9": (20.32, 60.96, 0), "C8": (40.64, 66.04, 0),
                    "R7": (50.8, 93.98, 0), "R8": (119.38, 40.64, 0), "R9": (129.54, 40.64, 0)},
             decouple={"C5": "U4", "C6": "U4", "C7": "U4", "C8": "U4", "C9": "U4"},
             notes=[("ams OSRAM TMF8829-1A (DS001140 v2-00 Fig. 23). SPI mode: SCL to VIO, SDA to GND.\n"
                     "VDDD 1.8 V from U6 (keeps the junction < 100 C). ~117 mA ranging pulses on 3V3: C10.\n"
                     "EN low (R7) until the firmware starts it; INT open drain (R8).", 5.08, 108.0)]),
        dict(title="PMW3901 / PAW3903 Optical Flow (bottom, facing down)", cell=(165.1, 160.02, 292.1, 284.48),
             parts={"U5": (71.12, 55.88, 0), "C11": (17.78, 30.48, 0), "C12": (27.94, 30.48, 0), "C13": (38.1, 30.48, 0),
                    "C14": (22.86, 76.2, 0), "C15": (33.02, 76.2, 0), "R10": (50.8, 33.02, 0), "R11": (106.68, 33.02, 0)},
             decouple={"C11": "U5", "C12": "U5", "C13": "U5", "C14": "U5", "C15": "U5"},
             notes=[("PixArt PMW3901MB-TXQT + LN03-ZSZ lens (Flow deck v2 sensor), LCSC C43496881.\n"
                     "VDD 1.8 V (U6), VDDIO 3.3 V. MOTION open: polled over SPI.\n"
                     "Also fits PAW3903E1-TXQT + L214-ZSZ lens: pin 20 (LED_N there) to GND.", 5.08, 108.0)]),
        dict(title="1.8 V LDO (TLV70218)", cell=(292.1, 160.02, 406.4, 284.48),
             parts={"U6": (55.88, 30.48, 0), "C16": (33.02, 40.64, 0), "C17": (81.28, 40.64, 0)},
             decouple={"C16": "U6", "C17": "U6"},
             notes=[("3V3 -> 1V8, 300 mA: TMF8829 VDDD (< 100 mA)\n+ PMW3901 VDD (9 mA)", 5.08, 60.96)]),
    ],
)]
