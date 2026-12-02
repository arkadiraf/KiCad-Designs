#!/usr/bin/env python3
"""Pico 2 W test board: electrical design (single source of truth: parts, pin map, netlist).

A compact bring-up board that puts every circuit of the current designs on one PCB, so they can be tested with real
hardware before the drone frame / FC (Drone_1S_Pico2W) and PicoBalancer are built:

  * MCU     Raspberry Pi Pico 2 W, castellated SMD (the FC footprint, incl. the underside USB pads)      top
  * Sensors BMI088 (SPI0) + BMP581 (I2C0; FC: BMP390, same pinout), BNO086 (SPI1) from PicoBalancer                    top
  * Deck    Crazyflie Flow deck v2 headers P1 / P2 (FC pinout, rows 22 mm)                                 top
  * Power   one 18650 in a Keystone 1042 holder; BQ25606 USB-C charger + power path; TPS22810 Pico switch
            with the slide switch SW1 (it powers the Pico, and the Pico enables everything else);
            TPS61235P 5.1 V boost for a Pi Zero 2 W                    top (holder: bottom)
  * ESC     one frame motor channel: TPS22998 high-side switch -> 5 mOhm Kelvin shunt (MCP6C04-050 current
            sense, new; measures the ESC + motor only, user 2026-12-01) -> DYS XSD7A seat, and the 1203 motor mount
            on an arm, spacings copied from the frame                                                    top / arm

Every circuit is copied from its source design (cited per block below); what is new is marked NEW.
Pin numbers = symbol pin numbers = footprint pad names.
"""
import uuid

PROJECT = "Pico2W_TestBoard"
REVISION = "0.1"
DATE = "2026-12-01"
SHARED_LIBS = "../Libraries"        # relative to the project folder (KiCad-Designs/Libraries)

_NS = uuid.UUID("7c0b1d2e-3f4a-4b5c-8d6e-9f0a1b2c3d4e")


def uid(name: str) -> str:
    """Deterministic UUID so regenerating yields stable files."""
    return str(uuid.uuid5(_NS, name))


# ---------------------------------------------------------------------------
# Pico 2 W pin map. Kept identical to the FC (Drone_1S_Pico2W/tools/fc_design.py) wherever the FC uses a pin, so FC
# firmware runs here unchanged; differences (all because the ADC pins are needed for measurements):
#   * FLOW_CS  GP26 -> GP9   (GP26 = ADC0 now reads the cell voltage)
#   * CHG_PG   GP27 -> GP1   (GP27 = ADC1 now reads the ESC current)
#   * one ESC: DSHOT1 GP19 and ON1 GP13 as on the FC; GP16-18 (FC DSHOT2-4) and GP2 / GP14 / GP15 (FC ON2-4) are free,
#     GP0 / GP2 / GP14 / GP15 now serve the BNO086
# GP23/24/25/29 belong to the CYW43439 (GP29 = VSYS/3 inside the module).
# ---------------------------------------------------------------------------
PINMAP = {
    0: "IMU2_RST",          # BNO086 NRST (10 k pull-up)
    1: "CHG_PG",            # BQ25606 /PG, open drain (Pico internal pull-up, as on the FC)
    2: "IMU2_WAKE",         # BNO086 PS0/WAKE (10 k pull-up: SPI at reset)
    3: "IMU_INT_GYR",       # BMI088 INT3                                   (FC)
    4: "SPI0_MISO",         # BMI088 SDO1 + SDO2                            (FC)
    5: "IMU_CS_ACC",        # BMI088 CSB1                                   (FC)
    6: "SPI0_SCK",          # BMI088 SCK                                    (FC)
    7: "SPI0_MOSI",         # BMI088 SDI                                    (FC)
    8: "IMU_INT_ACC",       # BMI088 INT1                                   (FC)
    9: "FLOW_CS",           # Flow deck left 8 = IO_3 (PMW3901 CS)          (FC: GP26)
    10: "SPI1_SCK",         # Flow deck right 3 + BNO086 H_SCL/SCLK         (FC)
    11: "SPI1_MOSI",        # Flow deck right 5 + BNO086 H_SA0/MOSI         (FC)
    12: "SPI1_MISO",        # Flow deck right 4 + BNO086 H_SDA/MISO         (FC)
    13: "ON1",              # TPS22998 ON (100 k pull-down)                 (FC)
    14: "IMU2_INT",         # BNO086 H_INTN
    15: "IMU2_CS",          # BNO086 H_CSN (10 k pull-up)
    16: "SPARE",            # FC DSHOT4
    17: "SPARE",            # FC DSHOT3
    18: "SPARE",            # FC DSHOT2
    19: "DSHOT1_MCU",       # -> R12 100R -> ESC S                          (FC)
    20: "I2C_SDA",          # BMP581 + Flow deck left 4 (VL53L1X)           (FC)
    21: "I2C_SCL",          # BMP581 + Flow deck left 5                     (FC)
    22: "BOOST_EN",         # TPS61235P EN (100 k pull-down)                (FC)
    26: "VBAT_SENSE",       # ADC0: cell voltage / 2 (NEW)
    27: "ESC_ISENSE",       # ADC1: MCP6C04 output, 0.25 V/A (NEW)
    28: "IMU_CS_GYR",       # BMI088 CSB2                                   (FC)
}
PICO_GP_PIN = {0: 1, 1: 2, 2: 4, 3: 5, 4: 6, 5: 7, 6: 9, 7: 10, 8: 11, 9: 12, 10: 14, 11: 15, 12: 16, 13: 17, 14: 19,
               15: 20, 16: 21, 17: 22, 18: 24, 19: 25, 20: 26, 21: 27, 22: 29, 26: 31, 27: 32, 28: 34}
PICO_GND = (3, 8, 13, 18, 23, 28, 33, 38)          # 33 = AGND

# Flow deck pin use (FC: DECK_P1 / DECK_P2; pin 1 at the deck front)
DECK_P1 = {1: "3V3", 4: "I2C_SDA", 5: "I2C_SCL", 8: "FLOW_CS", 10: "GND"}
DECK_P2 = {3: "SPI1_SCK", 4: "SPI1_MISO", 5: "SPI1_MOSI", 9: "VSYS"}

# ESC seat (frame_design.ESC_PADS, checked by the user on the bottom view 2026-11-29): pad 1 (square) = + big,
# 2 = S, 3 = - small, 4 = - big; 5-7 motor phases (no net: the motor leads solder to the ESC). Here the ESC sits ON TOP
# of the arm (user 2026-12-01: all components on top), so gen_pcb.py mirrors the pad positions across the arm: the
# ESC's own + / S / - / - pads still meet pads 1-4. Re-check the order on the real ESC before soldering it.
ESC_PADS = {1: "ESC_V", 2: "DSHOT1", 3: "GND", 4: "GND"}
ESC_PAD_ROLE = {1: "+", 2: "S", 3: "-", 4: "-"}

# ---------------------------------------------------------------------------
# Current sense (NEW, user 2026-12-01: "use the one used in this family [TALs-Education HomeExperiments
# BuckConverter_Pico v8: MCP6C04T-050E + shunt], adapted to a 10 A current").
# MCP6C04 DS20006179A: VIP 3.0 V (rising) / 2.8 V (falling) max to 52 V common mode, typ 2.4 / 2.15 V; VDD 2-5.5 V;
# VOH = VDD - 0.13 V; VIP draws 175 uA bias (IBP) whenever it sees a voltage. Gain 50 (-050).
#   RSH = 5 mOhm (Vishay WSL25125L000FEA18, 2 W): 10 A -> 50 mV -> 2.50 V at the ADC (0.25 V/A); full scale 3.17 V =
#   12.7 A; 0.5 W at 10 A.
#   Shunt AFTER the TPS22998 (switch -> shunt -> ESC +), so VIP is at 0 V and draws nothing while the ESC is off;
#   before the switch it would take 175 uA from the cell all the time. Readings are valid while the cell is above
#   ~2.8 V (worst case), which covers the useful range of a 1S cell.
#   VREF = VSS = GND (datasheet 5.1.5, figure 5-2); VIP bypass 10 nF, VDD bypass 100 nF (5.1.3);
#   output 1 k + 4.7 nF (34 kHz) to the ADC, as the TALs board; RISO >= ~100 R for 4.7 nF at gain 50 (fig. 5-6).
# ---------------------------------------------------------------------------
SHUNT_MOHM = 5.0
ISENSE_GAIN = 50

_R, _C = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
_C08 = "Capacitor_SMD:C_0805_2012Metric"
_C12 = "Capacitor_SMD:C_1206_3216Metric"
_L4030 = "Inductor_SMD:L_Wuerth_MAPI-4030"

# (refs, value, symbol, footprint, role). Values in the second field are the BOM text; VALUES below = short values.
BOM = [
    # --- USB-C input + BQ25606 charger (frame: Drone_1S_Pico2W/tools/design.py FRAME_BOM, frame_design.py) ---
    ("J1", "USB-C receptacle (GCT USB4105-GF-A)", "Connector:USB_C_Receptacle_USB2.0_16P",
     "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "charging input (sink)"),
    ("R1 R2", "5.1k", "Device:R", _R, "USB-C CC1 / CC2 pull-downs (sink)"),
    ("U1", "BQ25606", "KD_Power:BQ25606", "Package_DFN_QFN:Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm",
     "1S 3 A charger, power path"),
    ("L1", "1uH, Isat 6.2 A (Wurth 74438357010)", "Device:L", _L4030, "charger buck inductor"),
    ("C1", "1uF 25V", "Device:C", _C, "VBUS, at pin 24"),
    ("C2 C8", "10uF 25V", "Device:C", _C08, "PMID, buck input"),
    ("C3 C4", "10uF 25V", "Device:C", _C08, "SYS (<= 20 uF + the TPS22810's 1 uF, SLUSCK6C)"),
    ("C5", "10uF 25V", "Device:C", _C08, "BAT"),
    ("C6", "4.7uF 10V", "Device:C", _C, "REGN"),
    ("C7", "47nF 50V", "Device:C", _C, "BTST bootstrap"),
    ("R3", "240", "Device:R", _R, "ICHG: 677/240 = 2.82 A (frame value; Molicel cell)"),
    ("R4", "150", "Device:R", _R, "ILIM: 3.2 A input limit"),
    ("R5", "5.1k", "Device:R", _R, "TS divider top, REGN -> TS"),
    ("R6", "30k", "Device:R", _R, "TS divider bottom, TS -> GND"),
    ("TH1", "10k NTC 103AT-2", "Device:Thermistor_NTC", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     "cell NTC (frame circuit), fitted (user 2026-12-01): bead on leads, soldered at the holder's edge and taped to the cell"),
    # R8 10k in TH1's place makes TS read 25 C (PicoBalancer R19). Fit EITHER TH1 (this design) OR R8, never both.
    ("R8", "10k", "Device:R", _R, "TS = 25 C stand-in for TH1 (DNP: TH1 fitted)"),
    ("D1", "LED red 0805", "Device:LED", "LED_SMD:LED_0805_2012Metric", "STAT charge LED"),
    ("R7", "2.2k", "Device:R", _R, "STAT LED series resistor"),
    # --- Pico power switch (frame logic rail: SW1 -> R9 -> TPS22810 EN/UVLO; VOUT -> D2 -> VSYS) ---
    ("SW1", "SPDT slide (Nidec CUS-12TB)", "Switch:SW_SPDT", "Button_Switch_SMD:SW_SPDT_PCM12",
     "board power switch on EN/UVLO (signal only)"),
    ("R9", "0R", "Device:R", _R, "SW1 common -> EN/UVLO (150k = UVLO divider option)"),
    ("R10 R11", "100k / 1.27M (DNP)", "Device:R", _R, "UVLO divider option (EN -> GND, EN -> VOUT)"),
    ("U2", "TPS22810DBV", "KD_Power:TPS22810DBV", "Package_TO_SOT_SMD:SOT-23-6", "Pico VSYS switch, internal UVLO"),
    ("C9 C10", "1uF 50V", "Device:C", _C, "TPS22810 VIN / VOUT"),
    ("D2", "Schottky 20V 1A (MBR120VLSFT1G)", "Device:D_Schottky", "Diode_SMD:D_SOD-123F",
     "VSYS back-feed block (the Pico's own USB)"),
    # --- Pico 2 W (FC) ---
    ("U3", "Raspberry Pi Pico 2 W", "KD_Modules:RPi_Pico_2_W", "KD_Modules:RPi_Pico_2_W_SMD_Castellated",
     "MCU, castellated SMD; underside TP2 / TP3 (USB) to the Pi Zero"),
    ("R12", "100", "Device:R", _R, "DShot series resistor at the Pico (Bolt / FC)"),
    ("R13 R14", "4.7k", "Device:R", _R, "I2C0 SDA / SCL pull-ups (FC)"),
    # --- cell + voltage sense (NEW) ---
    ("BT1", "Keystone 1042 18650 holder", "Device:Battery_Cell", "KD_Power:Keystone_1042_1x18650_SMD",
     "one 18650 cell (PicoBalancer holder footprint); pad 1 = +"),
    ("R15 R16", "100k", "Device:R", _R, "VBAT / 2 divider -> GP26 (ADC0); 21 uA from the cell"),
    ("C11", "100nF 16V", "Device:C", _C, "VBAT_SENSE filter"),
    # --- BMI088 + BMP581 + sensor supply filter (FC; BMP390 there) ---
    ("U4", "BMI088", "KD_Sensors:BMI088", "KD_Sensors:Bosch_LGA-16_3x4.5mm_P0.5mm", "IMU on SPI0 (FC)"),
    ("C12", "100nF 16V", "Device:C", _C, "BMI088 VDD decoupling"),
    # design review 2026-11-30, decision 16: one 100 nF per BMI088 supply pin (the Crazyflie Bolt does; the FC had one)
    ("C30", "100nF 16V", "Device:C", _C, "BMI088 VDDIO decoupling (review decision 16)"),
    ("U5", "BMP581", "KD_Sensors:BMP581", "KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581",
     "barometer on I2C0, 0x47 (SDO, CSB high); BMP390 drop-in, < 0.1 Pa RMS (user 2 Dec)"),
    ("C13", "100nF 16V", "Device:C", _C, "BMP581 decoupling"),
    ("L2", "1uH", "Device:L", "Inductor_SMD:L_0603_1608Metric", "sensor filter 3V3 -> 3V3_SENS (Bolt / FC)"),
    ("C14", "4.7uF 10V", "Device:C", _C, "3V3_SENS bulk"),
    # --- BNO086 (PicoBalancer, SparkFun BNO086 breakout v10 reference) ---
    ("U6", "BNO086", "KD_Sensors:BNO086", "KD_Sensors:CEVA_LGA-28_3.8x5.2mm_P0.5mm", "9-axis IMU with fusion, SPI1"),
    ("Y1", "32.768kHz 12.5pF", "Device:Crystal", "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "BNO086 XIN32 / XOUT32"),
    ("C15 C16", "22pF 50V", "Device:C", _C, "crystal load"),
    ("C17 C18 C19", "100nF 16V", "Device:C", _C, "BNO086 VDD, VDDIO, CAP"),
    ("R17 R18 R19 R20", "10k", "Device:R", _R, "BNO086 NRST, BOOTN, PS0/WAKE, H_CSN pull-ups"),
    ("R21 R22", "4.7k", "Device:R", _R, "BNO086 S_SDA / S_SCL pull-ups (sensor bus, unused)"),
    ("R23", "10k", "Device:R", _R, "BNO086 PS1 pull-up (SPI mode)"),
    ("TP1", "test pad", "Connector:TestPoint", "TestPoint:TestPoint_Pad_D1.5mm", "BNO086 BOOTN (bootloader)"),
    ("TP2", "test pad", "Connector:TestPoint", "TestPoint:TestPoint_Pad_D1.5mm", "GND beside TP1 (tweezers)"),
    # --- Flow deck v2 headers (FC P1 / P2) ---
    ("P1 P2", "TMM-110-01-T-S-SM-P", "Connector_Generic:Conn_01x10",
     "Connector_PinHeader_2.00mm:PinHeader_1x10_P2.00mm_Vertical_SMD_Pin1Left", "Crazyflie Flow deck v2 headers"),
    # --- Pi Zero 2 W (frame J7 / J8) ---
    ("J2", "B2B-PH-K", "Connector_Generic:Conn_01x02", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
     "Pi Zero 5.1 V: 5V1, GND"),
    ("J3", "BM04B-SRSS-TB", "Connector_Generic_MountingPin:Conn_01x04_MountingPin",
     "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical", "Pi Zero USB to the Pico: GND, D-, D+, GND"),
    # --- 5.1 V boost (frame U7 block) ---
    ("U7", "TPS61235P", "KD_Power:TPS61235P", "KD_Power:Texas_RWL_VQFN-HR-9_2.5x2.5mm_P0.5mm", "5.1 V boost, true disconnect"),
    ("L3", "1uH, Isat 6.2 A (Wurth 74438357010)", "Device:L", _L4030, "boost inductor"),
    ("C20 C21", "10uF 25V", "Device:C", _C08, "boost input, on BAT"),
    ("C22 C23 C24", "22uF 10V", "Device:C", _C12, "boost output (>= 20 uF effective)"),
    ("R24", "100k", "Device:R", _R, "BOOST_EN pull-down: Pico off = Pi off"),
    ("R25", "51k", "Device:R", _R, "boost CC limit 2.44 A"),
    ("C25", "10nF 100V", "Device:C", _C, "CC pin, parallel to R25"),
    # --- ESC channel (frame motor switch block) + current sense (NEW) ---
    ("U8", "TPS22998", "KD_Power:TPS22998", "KD_Power:Texas_RYZ0010A_WQFN-HR-10_2x1.5mm_P0.5mm", "ESC high-side switch ~7.5 A"),
    ("C26", "10uF 25V", "Device:C", _C08, "TPS22998 VIN, at the pins"),
    ("R26", "0R", "Device:R", _R, "CT strap to GND: slowest rise ~2.5 ms"),
    ("R27", "100k", "Device:R", _R, "ON pull-down: Pico off = motor off"),
    # Vishay WSL25125L000FEA18: 5 mOhm 1 % 2 W 2512 (Digi-Key WSLH-.005TR-ND, in stock; user 2026-12-01; datasheet
    # Materials/WSL25125L000FEA18_Vishay_WSL-18_datasheet.pdf). Two-terminal: Kelvin by layout through the footprint's
    # sense pads (net tie), so the 4-pin symbol keeps ISNS_P / ISNS_N as their own nets. 0.5 W at 10 A = 25 % of rating.
    ("R28", "5mR 2W 2512 (Vishay WSL25125L000FEA18)", "Device:R_Shunt",
     "KD_Power:R_Shunt_Vishay_WSL2512_6332Metric_T1.19mm_Kelvin", "ESC current shunt, Kelvin by layout (NEW)"),
    # Microchip MCP6C04T-050E/CHY, Digi-Key MCP6C04T-050E/CHYTR-ND (user 2026-12-01); datasheet DS20006179A in Materials/
    ("U9", "MCP6C04T-050E/CHY", "KD_Power:MCP6C04", "Package_TO_SOT_SMD:SOT-23-6", "current sense amp, gain 50 (NEW)"),
    ("C27", "10nF 100V", "Device:C", _C, "VIP bypass (datasheet 5.1.4)"),
    ("C28", "100nF 16V", "Device:C", _C, "MCP6C04 VDD bypass"),
    ("R29", "1k", "Device:R", _R, "output RC to the ADC (TALs board)"),
    ("C29", "4.7nF 100V", "Device:C", _C, "output RC, 34 kHz (Murata GRM188R72A472KA01D)"),
    # ESC seat: plated holes built by gen_pcb.py from the frame DXF geometry (no library footprint)
    ("J4", "ESC DYS XSD7A", "Connector_Generic:Conn_01x07", "", "ESC seat: 1 +, 2 S, 3 / 4 -, 5-7 motor phases (no net)"),
]
DNP = {"R8", "R10", "R11"}
VALUES = {"J1": "USB4105-GF-A", "L1": "1uH", "L3": "1uH", "TH1": "103AT-2", "D1": "RED", "D2": "MBR120VLSFT1G",
          "SW1": "CUS-12TB", "U3": "Pico 2 W", "R10": "100k", "R11": "1.27M", "U9": "MCP6C04-050",
          "R28": "5mR", "BT1": "18650", "P1": "Flow deck P1", "P2": "Flow deck P2", "J2": "PH-2 5V1", "J3": "SH-4 USB",
          "J4": "XSD7A"}
NO_CONNECT = {
    "J1": ["A8", "B8"],                                   # SBU1 / SBU2
    "U1": [2, 12],                                        # NC; VSET open = 4.208 V
    "U2": [4],                                            # CT open
    "U3": [21, 22, 24, 30, 35, 37, 40, "TP6", "SWCLK", "SWDIO"],   # GP16-18 spare, RUN, ADC_VREF, 3V3_EN, VBUS
    "U4": [1, 13],                                        # BMI088 INT2 / INT4 (DNC)
    "U5": [7],                                            # BMP581 INT (unused: firmware sets INT_CONFIG push-pull, enabled)
    "U6": [1, 7, 8, 12, 13, 21, 22, 23, 24],              # BNO086 NC pins (PicoBalancer)
    "P1": [2, 3, 6, 7, 9],
    "P2": [1, 2, 6, 7, 8, 10],
    "J4": [5, 6, 7],                                      # motor phases: wires solder to the ESC
}

# Rails: drawn as power symbols only (docs/schematic_style/SCHEMATIC_STYLE.md section 3)
RAILS = ["GND", "VBUS", "SYS", "BAT", "VSYS", "3V3", "3V3_SENS", "5V1"]
POWER_NETS = {"VBUS", "PMID", "SW_CHG", "SYS", "BAT", "VSYS_SW", "VSYS", "3V3", "3V3_SENS", "5V1", "SW_BST",
              "ESC_SW", "ESC_V", "GND"}
FLAGS = ("GND", "BAT", "VBUS", "VSYS", "3V3_SENS")      # PWR_FLAGs for ERC (nets driven only by passive pins)


def build_nets():
    nets = {}

    def add(net, ref, *pins):
        for p in pins:
            nets.setdefault(net, []).append((ref, str(p)))

    # --- USB-C ---
    add("VBUS", "J1", "A4", "A9", "B4", "B9")
    add("GND", "J1", "A1", "A12", "B1", "B12", "SH")
    add("CC1", "J1", "A5"), add("CC2", "J1", "B5")
    add("CHG_DP", "J1", "A6", "B6"), add("CHG_DM", "J1", "A7", "B7")
    add("CC1", "R1", 1), add("GND", "R1", 2)
    add("CC2", "R2", 1), add("GND", "R2", 2)
    # --- BQ25606 (frame_design.build_nets) ---
    add("VBUS", "U1", 24, 1)
    add("PMID", "U1", 23)
    add("CHG_DP", "U1", 3), add("CHG_DM", "U1", 4)
    add("ILIM", "U1", 8), add("ICHG", "U1", 10)
    add("GND", "U1", 9, 6, 17, 18, 25)
    add("SW_CHG", "U1", 19, 20)
    add("BTST", "U1", 21)
    add("REGN", "U1", 22)
    add("SYS", "U1", 15, 16)
    add("BAT", "U1", 13, 14)
    add("TS", "U1", 11)
    add("CHG_STAT", "U1", 5)
    add("CHG_PG", "U1", 7)
    add("SW_CHG", "L1", 1), add("SYS", "L1", 2)
    add("VBUS", "C1", 1), add("GND", "C1", 2)
    for c in ("C2", "C8"):
        add("PMID", c, 1), add("GND", c, 2)
    for c in ("C3", "C4"):
        add("SYS", c, 1), add("GND", c, 2)
    add("BAT", "C5", 1), add("GND", "C5", 2)
    add("REGN", "C6", 1), add("GND", "C6", 2)
    add("BTST", "C7", 1), add("SW_CHG", "C7", 2)
    add("ICHG", "R3", 1), add("GND", "R3", 2)
    add("ILIM", "R4", 1), add("GND", "R4", 2)
    add("REGN", "R5", 1), add("TS", "R5", 2)
    add("TS", "R6", 1), add("GND", "R6", 2)
    add("TS", "TH1", 1), add("GND", "TH1", 2)
    add("TS", "R8", 1), add("GND", "R8", 2)
    add("SYS", "R7", 1), add("STAT_LED", "R7", 2)
    add("STAT_LED", "D1", 2), add("CHG_STAT", "D1", 1)        # LED anode 2, cathode 1 -> STAT (sinks)
    # --- Pico power switch ---
    add("SYS", "SW1", 1), add("PWR_SW", "SW1", 2), add("GND", "SW1", 3)   # 1 = ON, 2 = common, 3 = OFF
    add("PWR_SW", "R9", 1), add("UVLO", "R9", 2)
    add("UVLO", "R10", 1), add("GND", "R10", 2)
    add("UVLO", "R11", 1), add("VSYS_SW", "R11", 2)
    add("SYS", "U2", 1), add("GND", "U2", 2), add("UVLO", "U2", 3)
    add("VSYS_SW", "U2", 6, 5)
    add("SYS", "C9", 1), add("GND", "C9", 2)
    add("VSYS_SW", "C10", 1), add("GND", "C10", 2)
    add("VSYS", "D2", 1), add("VSYS_SW", "D2", 2)             # cathode 1 -> VSYS
    # --- Pico 2 W ---
    for gp, net in PINMAP.items():
        if net != "SPARE":
            add(net, "U3", PICO_GP_PIN[gp])
    add("GND", "U3", *PICO_GND, "TP1", "SWD_GND")
    add("3V3", "U3", 36)
    add("VSYS", "U3", 39)
    add("USB_DM", "U3", "TP2"), add("USB_DP", "U3", "TP3")
    add("DSHOT1_MCU", "R12", 1), add("DSHOT1", "R12", 2)
    add("3V3", "R13", 1), add("I2C_SDA", "R13", 2)
    add("3V3", "R14", 1), add("I2C_SCL", "R14", 2)
    # --- cell + voltage sense ---
    add("BAT", "BT1", 1), add("GND", "BT1", 2)
    add("BAT", "R15", 1), add("VBAT_SENSE", "R15", 2)
    add("VBAT_SENSE", "R16", 1), add("GND", "R16", 2)
    add("VBAT_SENSE", "C11", 1), add("GND", "C11", 2)
    # --- BMI088 (SPI) + BMP581 (I2C 0x47) on 3V3_SENS (fc_design.build_nets; FC: BMP390 0x77) ---
    add("3V3_SENS", "U4", 3, 11)
    add("GND", "U4", 2, 4, 6, 7)
    add("SPI0_SCK", "U4", 8), add("SPI0_MOSI", "U4", 9), add("SPI0_MISO", "U4", 10, 15)
    add("IMU_CS_ACC", "U4", 14), add("IMU_CS_GYR", "U4", 5)
    add("IMU_INT_ACC", "U4", 16), add("IMU_INT_GYR", "U4", 12)
    add("3V3_SENS", "C12", 1), add("GND", "C12", 2)
    add("3V3_SENS", "C30", 1), add("GND", "C30", 2)
    add("3V3_SENS", "U5", 1, 10, 5, 6)
    add("GND", "U5", 3, 8, 9)
    add("I2C_SCL", "U5", 2), add("I2C_SDA", "U5", 4)
    add("3V3_SENS", "C13", 1), add("GND", "C13", 2)
    add("3V3", "L2", 1), add("3V3_SENS", "L2", 2)
    add("3V3_SENS", "C14", 1), add("GND", "C14", 2)
    # --- BNO086 (SPI), PicoBalancer nets renamed IMU2_* ---
    add("3V3", "U6", 3, 28)
    add("GND", "U6", 2, 25, 10)                              # CLKSEL0 low = 32 kHz crystal
    add("SPI1_MOSI", "U6", 17), add("SPI1_MISO", "U6", 20), add("SPI1_SCK", "U6", 19)
    add("IMU2_CS", "U6", 18), add("IMU2_INT", "U6", 14), add("IMU2_RST", "U6", 11), add("IMU2_WAKE", "U6", 6)
    add("IMU2_PS1", "U6", 5), add("IMU2_BOOTN", "U6", 4)
    add("IMU2_ENV_SDA", "U6", 16), add("IMU2_ENV_SCL", "U6", 15)
    add("IMU2_CAP", "U6", 9), add("IMU2_XIN", "U6", 27), add("IMU2_XOUT", "U6", 26)
    add("IMU2_XIN", "Y1", 1), add("IMU2_XOUT", "Y1", 2)
    add("IMU2_XIN", "C15", 1), add("GND", "C15", 2)
    add("IMU2_XOUT", "C16", 1), add("GND", "C16", 2)
    for c in ("C17", "C18"):
        add("3V3", c, 1), add("GND", c, 2)
    add("IMU2_CAP", "C19", 1), add("GND", "C19", 2)
    for r, net in (("R17", "IMU2_RST"), ("R18", "IMU2_BOOTN"), ("R19", "IMU2_WAKE"), ("R20", "IMU2_CS"),
                   ("R21", "IMU2_ENV_SDA"), ("R22", "IMU2_ENV_SCL"), ("R23", "IMU2_PS1")):
        add("3V3", r, 1), add(net, r, 2)
    add("IMU2_BOOTN", "TP1", 1)
    add("GND", "TP2", 1)
    # --- Flow deck ---
    for ref, m in (("P1", DECK_P1), ("P2", DECK_P2)):
        for k, net in m.items():
            add(net, ref, k)
    # --- Pi Zero 2 W ---
    add("5V1", "J2", 1), add("GND", "J2", 2)
    add("GND", "J3", 1, 4, "MP"), add("USB_DM", "J3", 2), add("USB_DP", "J3", 3)
    # --- 5.1 V boost (input on BAT) ---
    add("BAT", "U7", 3), add("SW_BST", "U7", 2)
    add("BOOST_EN", "U7", 7), add("GND", "U7", 8, 1, 5)
    add("5V1", "U7", 9, 6)
    add("BOOST_CC", "U7", 4)
    add("BAT", "L3", 1), add("SW_BST", "L3", 2)
    for c in ("C20", "C21"):
        add("BAT", c, 1), add("GND", c, 2)
    for c in ("C22", "C23", "C24"):
        add("5V1", c, 1), add("GND", c, 2)
    add("BOOST_EN", "R24", 1), add("GND", "R24", 2)
    add("BOOST_CC", "R25", 1), add("GND", "R25", 2)
    add("BOOST_CC", "C25", 1), add("GND", "C25", 2)
    # --- ESC channel: BAT -> TPS22998 -> ESC_SW -> R28 (Kelvin) -> ESC_V -> seat pad 1 ---
    add("BAT", "U8", 1, 2, 3, 4)                              # VBIAS + VIN
    add("GND", "U8", 5)
    add("ESC_SW", "U8", 6, 7, 8)
    add("ESC_CT", "U8", 9), add("ON1", "U8", 10)
    add("BAT", "C26", 1), add("GND", "C26", 2)
    add("ESC_CT", "R26", 1), add("GND", "R26", 2)
    add("ON1", "R27", 1), add("GND", "R27", 2)
    add("ESC_SW", "R28", 1), add("ISNS_P", "R28", 2), add("ISNS_N", "R28", 3), add("ESC_V", "R28", 4)
    add("ISNS_P", "U9", 3), add("ISNS_N", "U9", 4), add("GND", "U9", 5, 2), add("3V3", "U9", 6)
    add("ISNS_OUT", "U9", 1)
    add("ISNS_P", "C27", 1), add("GND", "C27", 2)
    add("3V3", "C28", 1), add("GND", "C28", 2)
    add("ISNS_OUT", "R29", 1), add("ESC_ISENSE", "R29", 2)
    add("ESC_ISENSE", "C29", 1), add("GND", "C29", 2)
    for p, net in ESC_PADS.items():
        add(net, "J4", p)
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
    used = sorted(gp for gp, v in PINMAP.items() if v != "SPARE")
    print(f"{len(parts())} parts, {len(n)} nets, {sum(len(v) for v in n.values())} connections; "
          f"GPIOs used {len(used)}, spare {[gp for gp, v in PINMAP.items() if v == 'SPARE']}")
    single = {k: v for k, v in n.items() if len(v) < 2}
    print("single-pin nets:", single or "none")
    seen = {}
    for net, conns in n.items():
        for c in conns:
            assert c not in seen, f"{c} in {seen[c]} and {net}"
            seen[c] = net
    print("no pin in two nets")


# Digi-Key numbers of the parts that are new on this board (user 2026-12-01); every other part reuses a line of the
# frame / FC / PicoBalancer BOMs (Drone_1S_Pico2W/tools/parts.py, PicoBalancer/tools/parts.py)
DIGIKEY_NEW = {
    "R28": ("Vishay Dale", "WSL25125L000FEA18", "WSLH-.005TR-ND", "5 mOhm 1 % 2 W 2512, in stock"),
    "U9": ("Microchip", "MCP6C04T-050E/CHY", "MCP6C04T-050E/CHYTR-ND", "current sense amp, gain 50, SOT-23-6"),
    "C29": ("Murata", "GRM188R72A472KA01D", "490-10739-1-ND", "4.7 nF 100 V X7R 0603 (user 2 Dec, cut tape)"),
    "U5": ("Bosch Sensortec", "BMP581", "828-BMP581CT-ND", "barometer LGA-10 2x2 (cut tape); order 5 (user 2 Dec)"),
}
