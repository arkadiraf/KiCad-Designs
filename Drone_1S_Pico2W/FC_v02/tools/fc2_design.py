#!/usr/bin/env python3
"""Drone 1S flight controller v02: electrical design (single source of truth: parts, pin map, netlist).

v01 (`../../tools/fc_design.py`) plus, on the FC bottom facing the ground (user 3 Dec 2026):
  * Optical flow  PixArt PMW3901MB-TXQT + LN03-ZSZ lens (Crazyflie Flow deck v2 sensor), SPI1 mode 3, <= 2 MHz
  * ToF           ams OSRAM TMF8829-1A multi-zone dToF, SPI1 mode 0, <= 20 MHz
  * 1.8 V         TI TLV70218 LDO from the Pico 3V3 (TMF8829 VDDD, PMW3901 VDD)
  * Barometer     BMP581 (Pico2W_TestBoard, review decision 32) instead of the BMP390
  * BMI088        one 100 nF per supply pin (review decision 16)
  * Flow deck headers P1 / P2 removed; MOTOR_PG (J2.7, open on the frame) no longer goes to the Pico.
  * 7 Dec 2026 (user): the frame header of the 4 Dec remap (design.B2B_J1 / B2B_J2: UART0 + PI_INT to the Pi Zero) with
    the v01 frame-side GPIO map (same firmware pins as FC v01); Pico edge-only footprint and no SW1 (as v01); to fit 26
    GPIOs, one SENS_EN line enables the ToF (EN) and the flow sensor (NRESET) together, and the ToF INT and the BMI088
    accel INT are not wired to the Pico (polled over SPI).

Sources (Drone_1S_Pico2W/Materials): TMF8829 DS001140 v2-00 (table 2, Fig. 23 application circuit: 1 uF on VDDC /
VDDV / VDD / VDDD, 2.2 uF on VIO; SPI mode: SCL to VIO, SDA to GND); PMW3901MB datasheet v1.00 Fig. 8 and the Flow
deck v2 rev A schematic (VDD 1.8 V + 100 nF, VDDIO 10 uF + 100 nF, VREG 4.7 uF + 100 nF, NRESET pull-up); TLV702
SLVSAG6D (1 uF in / out); BMP581 BST-BMP581-DS004 (0x47 with SDO high); BMI088 / Pico 2 W as v01.
Passives: 0603 minimum, 10 uF bulk caps 0805 (user, 3 Dec 2026). Pin numbers = symbol pin numbers = footprint pad names.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools")))
from design import B2B_J1, B2B_J2  # noqa: E402  (shared with the frame)

PROJECT = "Drone_1S_FC_v02"
REVISION = "0.2"
DATE = "2026-12-07"
SHARED_LIBS = "../../Libraries"      # relative to the project folder

_NS = uuid.UUID("5a1c9e3b-7d2f-4e6a-9b8c-0f1e2d3c4b5a")


def uid(name: str) -> str:
    return str(uuid.uuid5(_NS, name))


# board-to-board headers J1 / J2 to the frame: design.B2B_J1 / B2B_J2 (4 Dec remap, as FC v01), imported above:
#   J1 (+y) = GND GND DSHOT1 ON1 BOOST_EN PI_INT UART0_TX UART0_RX ON4 DSHOT4
#   J2 (-y) = GND GND DSHOT2 ON2 VSYS VSYS (nc) CHG_PG ON3 DSHOT3

# ---------------------------------------------------------------------------
# Pico 2 W pin map (user 7 Dec 2026). All 26 GPIOs used, none spare.
#  * frame signals: exactly the FC v01 map (tools/fc_design.py PINMAP), so v01 and v02 share the frame-side firmware;
#  * sensor buses as before: SPI0 (BMI088 + BMP581), SPI1 (TMF8829 + PMW3901), their CS lines;
#  * GPIO budget: 13 frame + 15 sensor lines were 28 > 26, so (user 7 Dec)
#      - SENS_EN (GP8): one enable for the TMF8829 EN and the PMW3901 NRESET (power up / shut down together),
#        100k pull-down R7 keeps both off until the firmware starts them;
#      - TMF8829 INT: not on a GPIO, polled (INT_STATUS 0xE1); pin kept pulled up by R8;
#      - BMI088 INT1 (accel data ready): open, the gyro INT3 paces the loop and the accel is read on the same tick;
#      - BMP581 INT: open as before.
#  * TOF_CS moves GP9 -> GP20 (pin 26, right above the ToF at x 8.9) so ON3 keeps its v01 GPIO (GP9).
# ---------------------------------------------------------------------------
PINMAP = {
    0: "UART0_TX",          # J1.7 -> frame J7 -> Pi RXD (v01)
    1: "UART0_RX",          # J1.8 <- frame J7 <- Pi TXD (v01)
    2: "DSHOT3_MCU",        # -> R5 100R -> J2.10 (ESC RR)
    3: "IMU_INT_GYR",       # BMI088 INT3 (gyro data ready)
    4: "SPI0_MISO",         # BMI088 SDO1 + SDO2, BMP581 SDO
    5: "IMU_CS_ACC",        # BMI088 CSB1
    6: "SPI0_SCK",
    7: "SPI0_MOSI",
    8: "SENS_EN",           # NEW 7 Dec: TMF8829 EN + PMW3901 NRESET, 100k pull-down R7 (was IMU_INT_ACC)
    9: "ON3",               # J2.9 (RR motor switch, v01)
    10: "SPI1_SCK",         # PMW3901 + TMF8829
    11: "SPI1_MOSI",
    12: "SPI1_MISO",
    13: "CHG_PG",           # J2.8 (BQ25606 /PG, open drain: Pico internal pull-up)
    14: "ON2",              # J2.4 (FR)
    15: "DSHOT2_MCU",       # -> R4 100R -> J2.3 (ESC FR)
    16: "DSHOT1_MCU",       # -> R3 100R -> J1.3 (ESC FL)
    17: "ON1",              # J1.4 (FL)
    18: "BOOST_EN",         # J1.5 (100k pull-down on the frame)
    19: "PI_INT_MCU",       # Pi ready / interrupt: 10k pull-up R12, 1k series R13 -> J1.6 PI_INT (v01 R7 / R8)
    20: "TOF_CS",           # TMF8829 CSN, 10k pull-up R9 (was GP9)
    21: "BARO_CS",          # BMP581 CSB on SPI0, 10k pull-up R1
    22: "ON4",              # J1.9 (RL)
    26: "FLOW_CS",          # PMW3901 NCS, 10k pull-up R11
    27: "DSHOT4_MCU",       # -> R6 100R -> J1.10 (ESC RL)
    28: "IMU_CS_GYR",       # BMI088 CSB2
}
PICO_GP_PIN = {0: 1, 1: 2, 2: 4, 3: 5, 4: 6, 5: 7, 6: 9, 7: 10, 8: 11, 9: 12, 10: 14, 11: 15, 12: 16, 13: 17, 14: 19,
               15: 20, 16: 21, 17: 22, 18: 24, 19: 25, 20: 26, 21: 27, 22: 29, 26: 31, 27: 32, 28: 34}
PICO_GND = (3, 8, 13, 18, 23, 28, 33, 38)          # 33 = AGND

_R = "Resistor_SMD:R_0603_1608Metric"
_C = "Capacitor_SMD:C_0603_1608Metric"
_C8 = "Capacitor_SMD:C_0805_2012Metric"     # 10 uF bulk caps (user: 0603 is the smallest size, large caps 0805)

# (refs, value, symbol, footprint, role)
BOM = [
    # --- MCU (v01) ---
    ("U1", "Raspberry Pi Pico 2 W", "KD_Modules:RPi_Pico_2_W_EdgeOnly", "KD_Modules:RPi_Pico_2_W_SMD_Castellated_EdgeOnly",
     "MCU, castellated SMD on the FC top; hand-soldered by the castellated edge only (user 7 Dec, as v01): no copper under "
     "the module; BOOTSEL / SWD on the module's own button and pads (v02 SW1 removed)"),
    # --- IMU + barometer on 3V3_SENS (v01; BMP581 per decision 32, second 100 nF per decision 16) ---
    ("U2", "BMI088", "KD_Sensors:BMI088", "KD_Sensors:Bosch_LGA-16_3x4.5mm_P0.5mm", "IMU on SPI0"),
    ("C1", "100nF 16V", "Device:C", _C, "BMI088 VDD decoupling"),
    ("C2", "100nF 16V", "Device:C", _C, "BMI088 VDDIO decoupling (review decision 16)"),
    ("U3", "BMP581", "KD_Sensors:BMP581", "KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581",
     "barometer on SPI0 (shared with the BMI088, mode 0 / 3, <= 12 MHz), CS = GP21"),
    ("C3", "100nF 16V", "Device:C", _C, "BMP581 VDD decoupling (pin 10)"),
    ("C18", "100nF 16V", "Device:C", _C, "BMP581 VDDIO decoupling (pin 1; datasheet Fig. 26, user 3 Dec)"),
    ("L1", "1uH", "Device:L", "Inductor_SMD:L_0603_1608Metric", "sensor filter 3V3 -> 3V3_SENS (TDK MLZ1608, Bolt)"),
    ("C4", "4.7uF 10V", "Device:C", _C, "3V3_SENS bulk; Murata GRM188R61A475KAAJD 0603 X5R (stock, as FC v01 / test board)"),
    ("R1", "10k", "Device:R", _R, "BARO_CS pull-up (BMP581 deselected while the Pico boots)"),
    # --- DShot + board-to-board (v01) ---
    ("R3 R4 R5 R6", "100", "Device:R", _R, "DShot series resistors at the Pico (Bolt)"),
    ("R12", "10k", "Device:R", _R, "PI_INT pull-up to 3V3 (the Pi pulls the line low; v01 R7)"),
    ("R13", "1k", "Device:R", _R, "PI_INT series resistor: limits the current if the Pico and the Pi both drive (v01 R8)"),
    ("J1 J2", "Wurth 62001011121", "Connector_Generic:Conn_01x10",
     "Connector_PinHeader_2.00mm:PinHeader_1x10_P2.00mm_Vertical", "board-to-board headers to the frame J5 / J6"),
    # --- NEW: TMF8829 ToF (SPI1) ---
    ("U4", "TMF8829-1A", "KD_Sensors:TMF8829", "KD_Sensors:ams_OLGA-18_5.7x2.9mm_P0.7mm_TMF8829",
     "multi-zone dToF, bottom side, SPI1 mode 0"),
    ("C5 C6 C7", "1uF 10V X7R", "Device:C", _C, "TMF8829 VDDC / VDDV / VDD (datasheet: 0402 GRM155R70J105KA12; 0603 here, user)"),
    ("C8", "1uF 10V X7R", "Device:C", _C, "TMF8829 VDDD (0603, user)"),
    ("C9", "2.2uF 10V X7R", "Device:C", _C, "TMF8829 VIO (datasheet: 0201 GRM033R60J225ME47; 0603 here, user)"),
    ("C10", "10uF 10V", "Device:C", _C8, "3V3 bulk at the TMF8829 (~117 mA ranging pulses)"),
    ("R7", "100k", "Device:R", _R, "SENS_EN pull-down: ToF (EN) and flow sensor (NRESET) off until the firmware enables them"),
    ("R8", "10k", "Device:R", _R, "TOF_INT pull-up (open drain; not on a GPIO, the firmware polls INT_STATUS)"),
    ("R9", "10k", "Device:R", _R, "TOF_CS pull-up (deselected while the Pico boots)"),
    # --- NEW: PMW3901 optical flow (SPI1) ---
    ("U5", "PMW3901MB-TXQT", "KD_Sensors:PMW3901MB", "KD_Sensors:PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB",
     "optical flow + LN03-ZSZ lens, bottom side, SPI1 mode 3 (LCSC C43496881); footprint / wiring also fit PAW3903E1-TXQT + L214-ZSZ (pin 20 to GND)"),
    ("C11", "100nF 16V", "Device:C", _C, "PMW3901 VDD (1.8 V)"),
    ("C12", "10uF 10V", "Device:C", _C8, "PMW3901 VDDIO bulk"),
    ("C13", "100nF 16V", "Device:C", _C, "PMW3901 VDDIO"),
    ("C14", "4.7uF 10V", "Device:C", _C, "PMW3901 VREG; Murata GRM188R61A475KAAJD 0603 X5R (stock)"),
    ("C15", "100nF 16V", "Device:C", _C, "PMW3901 VREG"),
    ("R11", "10k", "Device:R", _R, "FLOW_CS pull-up"),
    # --- NEW: 1.8 V LDO ---
    ("U6", "TLV70218DBV", "Regulator_Linear:TLV70218_SOT23-5", "Package_TO_SOT_SMD:SOT-23-5",
     "1.8 V 300 mA LDO from 3V3 (TMF8829 VDDD + PMW3901 VDD)"),
    ("C16 C17", "1uF 10V", "Device:C", _C, "TLV70218 input / output"),
]
DNP = set()          # v01 J9 (SWD, DNP) removed: the Pico 2 W has its own SWD pads (user 3 Dec)
VALUES = {"U1": "Pico 2 W", "J1": "62001011121", "J2": "62001011121",
          "U4": "TMF8829", "U5": "PMW3901MB", "U6": "TLV70218"}
NO_CONNECT = {
    "J2": [7],                              # spare (header remap 4 Dec)
    "U1": [30, 35, 37, 40],                 # RUN, ADC_VREF, 3V3_EN, VBUS open (edge-only footprint: no under-module pads)
    "U2": [1, 13, 16],                      # BMI088 INT2 / INT4 (DNC); INT1 accel data ready: no GPIO left (user 7 Dec)
    "U3": [7],                              # BMP581 INT (firmware: INT_CONFIG push-pull)
    "U5": [15],                             # PMW3901 MOTION: polled over SPI (no GPIO left)
    "U6": [4],                              # TLV70218 NC
}

RAILS = ["GND", "VSYS", "3V3", "3V3_SENS", "1V8"]
POWER_NETS = {"VSYS", "3V3", "3V3_SENS", "1V8", "GND"}
FLAGS = ("GND", "VSYS", "3V3_SENS")


def build_nets():
    nets = {}

    def add(net, ref, *pins):
        for p in pins:
            nets.setdefault(net, []).append((ref, str(p)))

    # --- Pico 2 W ---
    for gp, net in PINMAP.items():
        add(net, "U1", PICO_GP_PIN[gp])
    add("GND", "U1", *PICO_GND)
    add("3V3", "U1", 36)
    add("VSYS", "U1", 39)
    # --- Pi link: PI_INT pull-up + series resistor (v01 R7 / R8) ---
    add("3V3", "R12", 1), add("PI_INT_MCU", "R12", 2)
    add("PI_INT_MCU", "R13", 1), add("PI_INT", "R13", 2)
    # --- BMI088 (SPI0) ---
    add("3V3_SENS", "U2", 3, 11)
    add("GND", "U2", 2, 4, 6, 7)                 # pin 2 NC -> GND (Bosch), PS = GND selects SPI
    add("SPI0_SCK", "U2", 8), add("SPI0_MOSI", "U2", 9), add("SPI0_MISO", "U2", 10, 15)
    add("IMU_CS_ACC", "U2", 14), add("IMU_CS_GYR", "U2", 5)
    add("IMU_INT_GYR", "U2", 12)                 # INT1 (pin 16) open, user 7 Dec
    add("3V3_SENS", "C1", 1), add("GND", "C1", 2)
    add("3V3_SENS", "C2", 1), add("GND", "C2", 2)
    # --- BMP581 (SPI0 with the BMI088, user 4 Dec) ---
    add("3V3_SENS", "U3", 1, 10)                # VDDIO, VDD
    add("GND", "U3", 3, 8, 9)
    add("SPI0_SCK", "U3", 2), add("SPI0_MOSI", "U3", 4), add("SPI0_MISO", "U3", 5), add("BARO_CS", "U3", 6)
    add("3V3_SENS", "C3", 1), add("GND", "C3", 2)
    add("3V3_SENS", "C18", 1), add("GND", "C18", 2)
    add("3V3", "L1", 1), add("3V3_SENS", "L1", 2)
    add("3V3_SENS", "C4", 1), add("GND", "C4", 2)
    add("3V3", "R1", 1), add("BARO_CS", "R1", 2)
    # --- DShot + board-to-board ---
    for k, r in enumerate(("R3", "R4", "R5", "R6"), 1):
        add(f"DSHOT{k}_MCU", r, 1), add(f"DSHOT{k}", r, 2)
    for ref, sig in (("J1", B2B_J1), ("J2", B2B_J2)):
        for k, net in enumerate(sig, 1):
            if net:                                      # None = spare pin
                add(net, ref, k)
    # --- TMF8829 (SPI1, mode 0) ---
    add("3V3", "U4", 8, 1, 16)                   # VDD, VDDC, VDDV
    add("1V8", "U4", 14)                         # VDDD
    add("3V3", "U4", 9)                          # VIO = 3.3 V
    add("GND", "U4", 7, 2, 15, 17, 18)
    add("SENS_EN", "U4", 3), add("TOF_INT", "U4", 4), add("TOF_CS", "U4", 6)
    add("SPI1_SCK", "U4", 12), add("SPI1_MOSI", "U4", 5), add("SPI1_MISO", "U4", 13)
    add("3V3", "U4", 10)                         # SCL to VIO (SPI mode)
    add("GND", "U4", 11)                         # SDA to GND (SPI mode)
    for c in ("C5", "C6", "C7", "C10"):
        add("3V3", c, 1), add("GND", c, 2)
    add("1V8", "C8", 1), add("GND", "C8", 2)
    add("3V3", "C9", 1), add("GND", "C9", 2)
    add("SENS_EN", "R7", 1), add("GND", "R7", 2)
    add("3V3", "R8", 1), add("TOF_INT", "R8", 2)
    add("3V3", "R9", 1), add("TOF_CS", "R9", 2)
    # --- PMW3901 (SPI1, mode 3) ---
    add("1V8", "U5", 2)                          # VDD 1.8-2.1 V
    add("3V3", "U5", 3)                          # VDDIO (>= VDD)
    add("FLOW_VREG", "U5", 4)
    add("GND", "U5", 1, 20, 21, 29)             # 20: NC on the PMW3901, LED_N (active-low input) on the PAW3903 -> GND fits both (user 4 Dec)
    add("SENS_EN", "U5", 7)                      # NRESET (active low) on the shared enable, user 7 Dec
    add("FLOW_CS", "U5", 19), add("SPI1_SCK", "U5", 17), add("SPI1_MOSI", "U5", 16), add("SPI1_MISO", "U5", 18)
    add("1V8", "C11", 1), add("GND", "C11", 2)
    add("3V3", "C12", 1), add("GND", "C12", 2)
    add("3V3", "C13", 1), add("GND", "C13", 2)
    add("FLOW_VREG", "C14", 1), add("GND", "C14", 2)
    add("FLOW_VREG", "C15", 1), add("GND", "C15", 2)
    add("3V3", "R11", 1), add("FLOW_CS", "R11", 2)
    # --- TLV70218 1.8 V ---
    add("3V3", "U6", 1, 3)                       # IN, EN: always on, so 1V8 is up before SENS_EN raises the TMF8829 EN
                                                 # (DS001140 7.2.1: with host-driven EN, EN = 1 after all supplies)
    add("GND", "U6", 2)
    add("1V8", "U6", 5)
    add("3V3", "C16", 1), add("GND", "C16", 2)
    add("1V8", "C17", 1), add("GND", "C17", 2)
    return nets


def parts():
    """ref -> (symbol, short value, footprint)"""
    out = {}
    for refs, val, sym, fp, _role in BOM:
        for r in refs.split():
            out[r] = (sym, VALUES.get(r, val.split(" (")[0].split(",")[0]), fp)
    return out


if __name__ == "__main__":
    n = build_nets()
    print(f"{len(parts())} parts, {len(n)} nets, {sum(len(v) for v in n.values())} connections; "
          f"GPIOs used {len(PINMAP)}")
    single = {k: v for k, v in n.items() if len(v) < 2}
    print("single-pin nets:", single or "none")
    seen = {}
    for net, conns in n.items():
        for c in conns:
            assert c not in seen, f"{c} in {seen[c]} and {net}"
            seen[c] = net
    print("no pin in two nets")
    # frame-side GPIOs must equal FC v01 (user 7 Dec: one frame firmware for both FCs)
    import fc_design as V01                           # Drone_1S_Pico2W/tools (on sys.path)
    frame = {"UART0_TX", "UART0_RX", "PI_INT_MCU", "CHG_PG", "BOOST_EN"} | {f"ON{k}" for k in range(1, 5)} | \
        {f"DSHOT{k}_MCU" for k in range(1, 5)}
    assert {g: n for g, n in PINMAP.items() if n in frame} == {g: n for g, n in V01.PINMAP.items() if n in frame}
    print("frame GPIOs = FC v01")
