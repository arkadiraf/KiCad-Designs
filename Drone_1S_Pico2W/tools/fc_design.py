#!/usr/bin/env python3
"""Flight controller (FC) electrical design: Pico 2 W pin map, parts with symbols, netlist.

Stage 2/3 for the FC module (2026-11-28). The placement lives in design.FC (sensors, passives, connectors),
the board-to-board pinout in design.B2B_J1 / B2B_J2 (shared with the frame). Pin numbers = symbol pin
numbers = footprint pad names.

Sources:
  * Pico 2 W: RPi_Pico_2_W_datasheet.pdf (pinout; GP23/24/25/29 belong to the CYW43439 and are not on pins).
  * BMI088: BST-BMI088-DS001 rev 1.9 table 14, SPI mode (PS = GND), SDO1 + SDO2 tied (one MISO), unused INT2 /
    INT4 left open ("DNC"); reference circuit Crazyflie Bolt 1.1 rev H (100 nF, 1 uH + 4.7 uF supply filter).
  * BMP581 (review decision 32, 4 Dec): BST-BMP581-DS004 section 5.6, I2C mode (CSB to VDDIO), SDO high = 0x47;
    same LGA-10 pinout as the BMP390 it replaces. Decoupling per its Fig. 26: 100 nF at VDD and at VDDIO.
  * Flow deck v2 rev A schematic: VCC (left 1) = 3V3, VCOM (right 9) = VSYS, I2C on left 4/5, PMW3901 SPI on
    right 3-5 with CS on IO_3 (left 8), GND left 10.
  * RP2350 function table: SPI0 RX GP4 / SCK GP6 / TX GP7, SPI1 SCK GP10 / TX GP11 / RX GP12, I2C0 SDA GP20 /
    SCL GP21; DShot on PIO (any pins, GP16-19 consecutive).
"""
from design import B2B_J1, B2B_J2, REVISION, DATE  # noqa: F401  (user 4 Dec: FC v01 takes the UART0 / PI_INT pinout)

PROJECT = "Drone_1S_FC"

# ---------------------------------------------------------------------------
# Pico 2 W pin map (user-approved buses, 2026-11-28). 24 of the 26 free GPIOs used; GP0 and GP9 spare.
# Right row (pins 1-20, -y side) carries the IMU and the Flow deck SPI and the motor-switch lines to J2;
# left row (pins 21-40, +y side) carries DShot, I2C and the J1 lines.
# ---------------------------------------------------------------------------
PINMAP = {
    # header remap (user 4 Dec): GPIOs follow the header order along the Pico rows; sensor pins unchanged
    0: "UART0_TX",          # J1.7 -> frame J7.3 -> Pi RXD
    1: "UART0_RX",          # J1.8 <- frame J7.2 <- Pi TXD
    2: "DSHOT3_MCU",        # -> R5 100R -> J2.10 (ESC RR)
    3: "IMU_INT_GYR",       # BMI088 INT3 (gyro data ready)
    4: "SPI0_MISO",         # BMI088 SDO1 + SDO2
    5: "IMU_CS_ACC",        # BMI088 CSB1
    6: "SPI0_SCK",          # BMI088 SCK
    7: "SPI0_MOSI",         # BMI088 SDI
    8: "IMU_INT_ACC",       # BMI088 INT1 (accel data ready)
    9: "ON3",               # J2.9 (RR motor switch)
    10: "SPI1_SCK",         # Flow deck right 3 (PMW3901)
    11: "SPI1_MOSI",        # Flow deck right 5
    12: "SPI1_MISO",        # Flow deck right 4
    13: "CHG_PG",           # J2.8 (BQ25606 /PG, open drain: Pico internal pull-up)
    14: "ON2",              # J2.4 (FR motor switch)
    15: "DSHOT2_MCU",       # -> R4 100R -> J2.3 (ESC FR)
    16: "DSHOT1_MCU",       # -> R3 100R -> J1.3 (ESC FL)
    17: "ON1",              # J1.4 (FL motor switch)
    18: "BOOST_EN",         # J1.5 (100k pull-down on the frame)
    19: "PI_INT_MCU",       # Pi ready / interrupt input: 10k pull-up R7, 1k series R8 -> J1.6 PI_INT (Pi pulls it low)
    20: "I2C_SDA",          # BMP581 + Flow deck left 4 (VL53L1X), 4.7k pull-up R1
    21: "I2C_SCL",          # BMP581 + Flow deck left 5, 4.7k pull-up R2
    22: "ON4",              # J1.9 (RL motor switch)
    26: "FLOW_CS",          # Flow deck left 8 = IO_3 (PMW3901 CS)
    27: "DSHOT4_MCU",       # -> R6 100R -> J1.10 (ESC RL)
    28: "IMU_CS_GYR",       # BMI088 CSB2 (its escape via is on the +y side, next to this pin row)
}
PICO_GP_PIN = {0: 1, 1: 2, 2: 4, 3: 5, 4: 6, 5: 7, 6: 9, 7: 10, 8: 11, 9: 12, 10: 14, 11: 15, 12: 16, 13: 17, 14: 19,
               15: 20, 16: 21, 17: 22, 18: 24, 19: 25, 20: 26, 21: 27, 22: 29, 26: 31, 27: 32, 28: 34}
PICO_GND = (3, 8, 13, 18, 23, 28, 33, 38)          # 33 = AGND

# Flow deck pin use (DECK_LEFT / DECK_RIGHT in design.py; pin 1 at the front)
DECK_P1 = {1: "3V3", 4: "I2C_SDA", 5: "I2C_SCL", 8: "FLOW_CS", 10: "GND"}
DECK_P2 = {3: "SPI1_SCK", 4: "SPI1_MISO", 5: "SPI1_MOSI", 9: "VSYS"}

# ---------------------------------------------------------------------------
# Parts: (refs, value, symbol, footprint, role)
# ---------------------------------------------------------------------------
_R = "Resistor_SMD:R_0603_1608Metric"
_C = "Capacitor_SMD:C_0603_1608Metric"
BOM = [
    ("U1", "Raspberry Pi Pico 2 W", "KD_Modules:RPi_Pico_2_W_EdgeOnly", "KD_Modules:RPi_Pico_2_W_SMD_Castellated_EdgeOnly",
     "MCU, castellated SMD on the FC top; hand-soldered by the castellated edge only (user 4 Dec): edge-only footprint, no copper under the module so a misaligned Pico cannot short"),
    ("U2", "BMI088", "KD_Sensors:BMI088", "KD_Sensors:Bosch_LGA-16_3x4.5mm_P0.5mm", "IMU on SPI0, bottom centre"),
    ("U3", "BMP581", "KD_Sensors:BMP581", "KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581", "barometer on I2C0, 0x47 (review 32)"),
    ("C1", "100nF", "Device:C", _C, "BMI088 VDD decoupling (pin 3)"),
    ("C2", "100nF", "Device:C", _C, "BMP581 VDD decoupling (pin 10)"),
    ("C4", "100nF", "Device:C", _C, "BMI088 VDDIO decoupling (pin 11; review decision 16)"),
    ("C5", "100nF", "Device:C", _C, "BMP581 VDDIO decoupling (pin 1; datasheet Fig. 26)"),
    ("L1", "1uH", "Device:L", "Inductor_SMD:L_0603_1608Metric", "sensor supply filter 3V3 -> 3V3_SENS (Bolt: MLZ1608)"),
    ("C3", "4.7uF", "Device:C", _C, "3V3_SENS bulk (filter)"),
    ("R1 R2", "4.7k", "Device:R", _R, "I2C0 SDA / SCL pull-ups to 3V3"),
    ("R3 R4 R5 R6", "100", "Device:R", _R, "DShot series resistors at the Pico (Bolt)"),
    ("R7", "10k", "Device:R", _R, "PI_INT pull-up to 3V3 (the Pi pulls the line low)"),
    ("R8", "1k", "Device:R", _R, "PI_INT series resistor: limits the current if the Pico and the Pi both drive the line"),
    ("J1 J2", "Wurth 62001011121", "Connector_Generic:Conn_01x10",
     "Connector_PinHeader_2.00mm:PinHeader_1x10_P2.00mm_Vertical", "board-to-board male headers to the frame J5 / J6"),
    ("P1 P2", "TMM-110-01-T-S-SM-P", "Connector_Generic:Conn_01x10",
     "Connector_PinHeader_2.00mm:PinHeader_1x10_P2.00mm_Vertical_SMD_Pin1Left", "Flow deck v2 headers (posts trimmed)"),
]
DNP = set()                                   # J9 SWD and SW1 BOOTSEL removed (user 4 Dec)
VALUES = {"U1": "Pico 2 W", "J1": "62001011121", "J2": "62001011121", "P1": "TMM-110-01-T-S-SM-P",
          "P2": "TMM-110-01-T-S-SM-P"}
NO_CONNECT = {
    "U1": [30, 35, 37, 40],                    # RUN, ADC_VREF, 3V3_EN open; VBUS unused (edge-only footprint: no under-module pads)
    "U2": [1, 13],                              # INT2, INT4 (DNC)
    "U3": [7],                                  # INT
    "J2": [7],                                  # spare (header remap 4 Dec)
    "P1": [2, 3, 6, 7, 9],
    "P2": [1, 2, 6, 7, 8, 10],
}


def build_nets():
    nets = {}

    def add(net, ref, *pins):
        for p in pins:
            nets.setdefault(net, []).append((ref, str(p)))

    # --- Pico 2 W ---
    for gp, net in PINMAP.items():
        if net != "SPARE":
            add(net, "U1", PICO_GP_PIN[gp])
    add("GND", "U1", *PICO_GND)
    add("3V3", "U1", 36)
    add("VSYS", "U1", 39)
    # --- BMI088 (SPI) ---
    add("3V3_SENS", "U2", 3, 11)
    add("GND", "U2", 2, 4, 6, 7)                 # pin 2 NC -> GND (Bosch), PS = GND selects SPI
    add("SPI0_SCK", "U2", 8), add("SPI0_MOSI", "U2", 9), add("SPI0_MISO", "U2", 10, 15)
    add("IMU_CS_ACC", "U2", 14), add("IMU_CS_GYR", "U2", 5)
    add("IMU_INT_ACC", "U2", 16), add("IMU_INT_GYR", "U2", 12)
    add("3V3_SENS", "C1", 1), add("GND", "C1", 2)
    add("3V3_SENS", "C4", 1), add("GND", "C4", 2)
    # --- BMP581 (I2C, 0x47) ---
    add("3V3_SENS", "U3", 1, 10, 5, 6)          # VDDIO, VDD, SDO (address 0x47), CSB (I2C)
    add("GND", "U3", 3, 8, 9)
    add("I2C_SCL", "U3", 2), add("I2C_SDA", "U3", 4)
    add("3V3_SENS", "C2", 1), add("GND", "C2", 2)
    add("3V3_SENS", "C5", 1), add("GND", "C5", 2)
    # --- sensor supply filter ---
    add("3V3", "L1", 1), add("3V3_SENS", "L1", 2)
    add("3V3_SENS", "C3", 1), add("GND", "C3", 2)
    # --- pull-ups ---
    add("3V3", "R1", 1), add("I2C_SDA", "R1", 2)
    add("3V3", "R2", 1), add("I2C_SCL", "R2", 2)
    add("3V3", "R7", 1), add("PI_INT_MCU", "R7", 2)
    add("PI_INT_MCU", "R8", 1), add("PI_INT", "R8", 2)
    # --- DShot series resistors ---
    for k, r in enumerate(("R3", "R4", "R5", "R6"), 1):
        add(f"DSHOT{k}_MCU", r, 1), add(f"DSHOT{k}", r, 2)
    # --- board-to-board headers ---
    for ref, sig in (("J1", B2B_J1), ("J2", B2B_J2)):
        for k, net in enumerate(sig, 1):
            if net:                                      # None = spare pin
                add(net, ref, k)
    # --- Flow deck ---
    for ref, m in (("P1", DECK_P1), ("P2", DECK_P2)):
        for k, net in m.items():
            add(net, ref, k)
    return nets


POWER_NETS = {"VSYS", "3V3", "GND"}

# schematic layout for gen_schematic.py
SCH = dict(
    root="fc-root-sheet",
    out=("FC", PROJECT),
    title="1S Pico 2 W drone - flight controller module",
    comment="Pico 2 W + BMI088 + BMP581 + Flow deck v2 headers + board-to-board headers to the frame",
    blocks=[
        ("MCU: Raspberry Pi Pico 2 W, castellated on the FC top (only the edge pads are soldered)",
         20, 30, 150, ["U1"]),
        ("IMU: BMI088 on SPI0 (PS = GND), INT1 -> IMU_INT_ACC, INT3 -> IMU_INT_GYR. Ref: Crazyflie Bolt 1.1",
         190, 30, 170, ["U2", "C1", "C4"]),
        ("Barometer: BMP581 on I2C0, address 0x47 (SDO high), CSB high", 370, 30, 120, ["U3", "C2", "C5"]),
        ("Sensor supply: 3V3 -> L1 1 uH -> 3V3_SENS + C3 4.7 uF (Bolt); I2C pull-ups; PI_INT pull-up + series",
         190, 150, 200, ["L1", "C3", "R1", "R2", "R7", "R8"]),
        ("DShot: 100 R series at the Pico (Bolt)", 400, 150, 160, ["R3", "R4", "R5", "R6"]),
        ("Board-to-board: J1 (+y) / J2 (-y), Wurth 62001011121 into the frame's Sullins J5 / J6", 20, 250, 220, ["J1", "J2"]),
        ("Flow deck v2: P1 (left) / P2 (right), Crazyflie deck pinout, pin 1 at the front", 260, 250, 220, ["P1", "P2"]),
    ],
    flags=("GND", "VSYS", "3V3_SENS"),
    notes=[
        ("Power flags: GND enters on J1 / J2, VSYS on J2 (from the frame); 3V3_SENS is fed through L1", 500.38, 312.42, 1.27),
        ("Header remap (user 4 Dec): J1 = GND GND DSHOT1 ON1 BOOST_EN PI_INT TX RX ON4 DSHOT4; J2 = GND GND DSHOT2 ON2 VSYS VSYS nc CHG_PG ON3 DSHOT3." + chr(10) +
         "Pi link: UART0 GP0 TX / GP1 RX on J1.7 / 8; PI_INT on J1.6: GP19 <- R8 1k <- J1.6, R7 10k pull-up (Pi pulls low)." + chr(10) +
         "3V3_SENS: BMI088 + BMP581 supply through L1 / C3 against motor noise (Crazyflie Bolt 1.1)." + chr(10) +
         "VBUS (Pico pin 40) is unused: the Pico runs from VSYS. BOOT / SWD: the Pico's own button and pads." + chr(10) +
         "Design doc: docs/Toothpick_Drone_Hardware_Design_1S_Pico2W.pdf", 20, 395, 1.5),
    ],
)


if __name__ == "__main__":
    n = build_nets()
    used = sorted(gp for gp, v in PINMAP.items() if v != "SPARE")
    print(f"{len(n)} nets, {sum(len(v) for v in n.values())} connections; GPIOs used {len(used)}, spare "
          f"{[gp for gp, v in PINMAP.items() if v == 'SPARE']}")
    single = {k: v for k, v in n.items() if len(v) < 2}
    print("single-pin nets:", single or "none")
