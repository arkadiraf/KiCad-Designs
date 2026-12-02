"""Schematic layout for gen_schematic.py: block cells and part positions (SparkFun style, SCHEMATIC_STYLE.md).

Coordinates in mm on the sheet (y down). Each block: title, cell (x0, y0, x1, y1), parts {ref: (x, y, rot[, opts])}
relative to the cell's top-left corner, notes [(text, x, y)] relative to the cell, flags [(net, x, y[, side])]
(PWR_FLAG for ERC), decouple {cap: ic}. Wires, labels and power symbols come from design.build_nets().
Grid 1.27 mm; symbol origins on 2.54 mm so the pins land on the grid.
"""

A4 = (297.0, 210.0)
FRAME = (12.7, 12.7, 284.48, 195.58)        # drawing area inside the A4 border

_RAILS = [  # Power Rails table (SCHEMATIC_STYLE 3.1): columns at these x offsets
    (5.08, ["Rail", "VBUS", "VIN", "VSYS", "+3V3"]),
    (17.78, ["Source", "Pico micro-USB", "Alvik (Nano pin 30)", "D1 / Pico VBUS diode", "Pico 3V3(OUT)"]),
    (45.72, ["Usage", "Alvik VUSB (charge), Pico", "D1 -> VSYS", "Pico buck-boost", "Alvik +3V3_EXT (JP2)"]),
    (78.74, ["Voltage", "5.0 V", "<= 5.5 V", "1.8-5.5 V", "3.3 V"]),
    (96.52, ["Max", "USB host", "2 A (D1)", "~0.3 A", "300 mA"]),
]

SHEETS = [dict(
    name="Pico Alvik Adapter", file="Pico_Alvik_Adapter.kicad_sch", paper="A4", size=A4, frame=FRAME,
    title="Pico Alvik Adapter",
    comment="Raspberry Pi Pico W in the Arduino Nano socket of the Arduino Alvik",
    blocks=[
        dict(title="Raspberry Pi Pico W", cell=(12.7, 12.7, 127.0, 127.0),
             parts={"U1": (57.15, 60.96, 0)},
             notes=[("Soldered flat on the top side by its castellated pads.\n"
                     "UART1 GP20 / GP21 = Alvik STM32 link, I2C1 GP6 / GP7 = Alvik I2C.\n"
                     "Spare Nano pins are wired to free GPIOs (README pin map).", 5.08, 98.0)]),
        dict(title="Arduino Nano Header (to the Alvik)", cell=(127.0, 12.7, 284.48, 127.0),
             parts={"J1": (60.96, 60.96, 0), "R1": (121.92, 78.74, 270), "JP3": (101.6, 73.66, 180)},
             notes=[("2x TE 6-146132-3 SMD headers on the bottom, classic Nano numbering (1 = D1/TX).\n"
                     "R1 470R on TX like the Nano ESP32's 499R: limits the current into the STM32 RX\n"
                     "while the Alvik is off and the Pico runs on USB (0R fits the same pad).\n"
                     "JP3 open: Nano RST -> Pico RUN only if bridged.", 5.08, 98.0)]),
        dict(title="Power Path", cell=(12.7, 127.0, 165.1, 195.58),
             parts={"D1": (43.18, 27.94, 180), "C1": (66.04, 30.48, 0), "JP2": (124.46, 38.1, 0)},
             notes=[("Alvik VIN (output) -> D1 PMEG6020ER (2 A / 60 V, Vf ~0.35 V) -> Pico VSYS (1.8-5.5 V).\n"
                     "Pico VBUS (USB 5 V) -> Alvik VUSB pin direct: USB powers the robot and charges its cell.\n"
                     "JP2 bridged: Pico 3V3(OUT) -> Alvik +3V3_EXT, keep < 300 mA; cut it if the Alvik drives 3V3.",
                     5.08, 45.72)],
             flags=[("VIN", 12.7, 17.78), ("VSYS", 78.74, 17.78), ("GND", 99.06, 17.78), ("VBUS", 127.0, 17.78)]),
        dict(title="Power Rails", cell=(165.1, 127.0, 284.48, 162.56),
             notes=[("\n".join(col), x, 10.16) for x, col in _RAILS] +
                   [("USB 5 V -> VBUS -> Alvik VUSB;  Alvik VIN -> D1 -> VSYS -> Pico\n"
                     "Pico 3V3(OUT) -> +3V3 -> JP2 -> 3V3_NANO -> Alvik +3V3_EXT", 5.08, 24.13)],
             parts={}),
    ],
)]
