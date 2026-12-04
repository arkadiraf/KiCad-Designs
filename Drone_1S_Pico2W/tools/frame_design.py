#!/usr/bin/env python3
"""Frame (power board) electrical design: parts with symbols, and the netlist (stage 2/3, 2026-11-29).

The parts list is design.FRAME_BOM (charger, logic switch, motor switches, boost) plus the connectors placed by
gen_pcb.py build_frame() (BT1, J1-J4, J5/J6, J7, J8). Placement stays in design.FRAME_PLACE / gen_pcb.py. Pin
numbers = symbol pin numbers = footprint pad names.

Sources (Materials/bom_datasheets/):
  * BQ25606 SLUSCK6C: VAC shorted to VBUS; OTG and /CE to GND; VSET open (4.208 V); inductor SW -> SYS; BTST cap to
    SW; ILIM / ICHG resistors to GND; TS divider REGN -> TS -> GND with the NTC from TS to GND; STAT open drain sinks
    the LED (anode from SYS through R7, TI's typical application); /PG open drain -> CHG_PG (to the FC).
  * TPS22810 SLVSDH0C 9.3.3: EN/UVLO must not float; external UVLO = divider VIN -> EN -> GND (Figure 18). CT open
    (fastest), QOD tied to VOUT (internal discharge, CL < 200 uF).
  * TPS22998 SLVSG05A table 5-1: 1 VBIAS, 2-4 VIN, 5 GND, 6-8 VOUT, 9 CT, 10 ON. VBIAS 2.2-5.5 V -> on BAT.
  * TPS61235P SLVSCK4A: FB to VOUT (fixed 5.1 V), INACT to AGND, EN with 100 k pull-down, CC resistor + 10 nF to GND.
  * USB-C sink: 5.1 k on CC1 and CC2 (USB Type-C spec, Rd); D+/D- of both rows to the BQ25606 for adapter detection.
  * DYS XSD7A (Materials/extracted/esc/): power end, seen from the component side with the power end up, left to
    right = big - pad, small - pad, S, big + pad. See ESC_PADS below.
"""
from design import B2B_J1, B2B_J2, FRAME_BOM, REVISION, DATE  # noqa: F401  (re-exported for gen_schematic)

PROJECT = "Drone_1S_Frame"

# ---------------------------------------------------------------------------
# ESC headers J1-J4 (gen_pcb.py: inner row = pads 1-4, sorted counter-clockwise across the arm; outer row = 5-7).
# The inner row takes the XSD7A power end (4 pads), the outer row its motor-phase end (3 pads, no frame net: the motor
# leads solder to the ESC). Pad order (user, 2026-11-29, checked on the bottom-view render docs/frame_esc_pads_bottom.png,
# tools/render_esc.py bottom; this REVERSES the first reading of the same day): counter-clockwise across the arm, pads
# 1..4 = + (big), S, - (small, signal ground), - (big). Pad 1 (square) is the switched +.
# Jk <-> motor k (FL, FR, RR, RL) <-> DSHOTk / ONk; the firmware maps PIO pins to motors.
# ---------------------------------------------------------------------------
ESC_PADS = {1: "ESC{k}_V", 2: "DSHOT{k}", 3: "GND", 4: "GND"}
ESC_PAD_ROLE = {1: "+ big", 2: "S", 3: "- small", 4: "- big", 5: "motor", 6: "motor", 7: "motor"}   # XSD7A pad at each pin

# Battery tab pads: BT1 pad 1 at the front (x > 0) = cell +, pad 2 at the rear = cell - (the charger and USB-C sit at
# the cell's ground end, user 2026-11-28).
BT1_PADS = {1: "BAT", 2: "GND"}

# Parts placed by gen_pcb.py outside FRAME_BOM: (refs, value, symbol, footprint, role). The ESC header and battery tab
# footprints are built by gen_pcb.py itself (no library footprint), so their footprint field stays empty.
FIXED = [
    ("BT1", "18650 cell tabs", "Device:Battery_Cell", "", "cell tab pads, pad 1 = + at the front"),
    ("J1 J2 J3 J4", "ESC DYS XSD7A", "Connector_Generic:Conn_01x07", "",
     "ESC seats: inner row 1-4 = power end, outer row 5-7 = motor phases (no net)"),
    ("J5 J6", "Sullins NPPN101BFLD-RC", "Connector_Generic:Conn_01x10", "KD_Connectors:Sullins_NPPN101BFLD_1x10_P2.00mm_SMD",
     "FC sockets (FC J1 / J2)"),
    ("J7", "BM04B-SRSS-TB", "Connector_Generic_MountingPin:Conn_01x04_MountingPin",
     "Connector_JST:JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical", "Pi Zero UART to the Pico (UART0): GND, Pico RX, Pico TX, PI_INT"),
    ("J8", "B2B-PH-K", "Connector_Generic:Conn_01x02", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
     "Pi Zero 5.1 V: 5V1, GND"),
]
BOM = list(FRAME_BOM) + FIXED
DNP = {"R9", "R10"}
VALUES = {"J10": "USB4105-GF-A", "L1": "1uH 74438357010", "L2": "1uH 74438357010", "TH1": "103AT-2", "D1": "LED red",
          "D2": "MBR120VLSFT1G", "SW1": "CUS-12TB", "R8": "0R", "R9": "100k", "R10": "1.27M", "U2": "TPS22810DBV",
          "C20": "22uF 10V", "C21": "22uF 10V", "C22": "22uF 10V", "J5": "NPPN101BFLD-RC", "J6": "NPPN101BFLD-RC"}
NO_CONNECT = {
    "U1": [2, 12],                  # NC; VSET open = 4.208 V
    "U2": [4],                      # CT open (fastest rise; the Pico's input is small)
    "J10": ["A8", "B8"],            # SBU1 / SBU2
    "J6": [7],                      # spare (header remap 4 Dec: the fifth former GND, no net)
    **{f"J{k}": [5, 6, 7] for k in range(1, 5)},
}
PINMAP = {}                         # no MCU on the frame


def build_nets():
    nets = {}

    def add(net, ref, *pins):
        for p in pins:
            nets.setdefault(net, []).append((ref, str(p)))

    # --- cell ---
    for p, net in BT1_PADS.items():
        add(net, "BT1", p)
    # --- USB-C input (sink) ---
    add("VBUS", "J10", "A4", "A9", "B4", "B9")
    add("GND", "J10", "A1", "A12", "B1", "B12", "SH")
    add("CC1", "J10", "A5"), add("CC2", "J10", "B5")
    add("CHG_DP", "J10", "A6", "B6"), add("CHG_DM", "J10", "A7", "B7")
    add("CC1", "R1", 1), add("GND", "R1", 2)
    add("CC2", "R2", 1), add("GND", "R2", 2)
    # --- BQ25606 charger ---
    add("VBUS", "U1", 24, 1)                      # VBUS + VAC
    add("PMID", "U1", 23)
    add("CHG_DP", "U1", 3), add("CHG_DM", "U1", 4)
    add("ILIM", "U1", 8), add("ICHG", "U1", 10)
    add("GND", "U1", 9, 6, 17, 18, 25)            # /CE and OTG to GND, GND, EP
    add("SW_CHG", "U1", 19, 20)
    add("BTST", "U1", 21)
    add("REGN", "U1", 22)
    add("SYS", "U1", 15, 16)
    add("BAT", "U1", 13, 14)
    add("TS", "U1", 11)
    add("CHG_STAT", "U1", 5)
    add("CHG_PG", "U1", 7)
    add("SW_CHG", "L1", 1), add("SYS", "L1", 2)
    add("ICHG", "R3", 1), add("GND", "R3", 2)
    add("ILIM", "R4", 1), add("GND", "R4", 2)
    add("REGN", "R5", 1), add("TS", "R5", 2)
    add("TS", "R6", 1), add("GND", "R6", 2)
    add("TS", "TH1", 1), add("GND", "TH1", 2)
    add("VBUS", "C1", 1), add("GND", "C1", 2)
    for c in ("C2", "C23"):
        add("PMID", c, 1), add("GND", c, 2)
    for c in ("C3", "C4"):
        add("SYS", c, 1), add("GND", c, 2)
    add("BAT", "C5", 1), add("GND", "C5", 2)
    add("REGN", "C6", 1), add("GND", "C6", 2)
    add("BTST", "C7", 1), add("SW_CHG", "C7", 2)
    add("SYS", "R7", 1), add("STAT_LED", "R7", 2)
    add("STAT_LED", "D1", 2), add("CHG_STAT", "D1", 1)       # LED anode 2, cathode 1 -> STAT
    # --- logic rail: SW1 -> R8 -> TPS22810 EN/UVLO; VOUT -> D2 -> VSYS (FC) ---
    add("SYS", "SW1", 1), add("PWR_SW", "SW1", 2), add("GND", "SW1", 3)   # 1 = ON (SYS), 2 = common, 3 = OFF (GND)
    add("PWR_SW", "R8", 1), add("UVLO", "R8", 2)
    add("UVLO", "R9", 1), add("GND", "R9", 2)                 # DNP
    add("UVLO", "R10", 1), add("VSYS_SW", "R10", 2)           # DNP
    add("SYS", "U2", 1), add("GND", "U2", 2), add("UVLO", "U2", 3)
    add("VSYS_SW", "U2", 6, 5)                                # VOUT + QOD
    add("SYS", "C8", 1), add("GND", "C8", 2)
    add("VSYS_SW", "C9", 1), add("GND", "C9", 2)
    add("VSYS", "D2", 1), add("VSYS_SW", "D2", 2)             # cathode 1 -> VSYS, anode 2 <- VOUT
    # --- motor switches: one TPS22998 per ESC header ---
    for k, (u, cvin, rct, ron) in enumerate((("U3", "C10", "R15", "R11"), ("U4", "C11", "R16", "R12"),
                                              ("U5", "C12", "R17", "R13"), ("U6", "C13", "R18", "R14")), 1):
        add("BAT", u, 1, 2, 3, 4)                             # VBIAS + VIN
        add("GND", u, 5)
        add(f"ESC{k}_V", u, 6, 7, 8)
        add(f"ESC{k}_CT", u, 9), add(f"ON{k}", u, 10)
        add("BAT", cvin, 1), add("GND", cvin, 2)
        add(f"ESC{k}_CT", rct, 1), add("GND", rct, 2)
        add(f"ON{k}", ron, 1), add("GND", ron, 2)
        for p, net in ESC_PADS.items():
            add(net.format(k=k), f"J{k}", p)
    # --- 5.1 V boost for the Pi Zero (input on BAT) ---
    add("BAT", "U7", 3), add("SW_BST", "U7", 2)
    add("BOOST_EN", "U7", 7), add("GND", "U7", 8, 1, 5)       # INACT, PGND, AGND
    add("5V1", "U7", 9, 6)                                    # VOUT + FB
    add("BOOST_CC", "U7", 4)
    add("BAT", "L2", 1), add("SW_BST", "L2", 2)
    for c in ("C18", "C19"):
        add("BAT", c, 1), add("GND", c, 2)
    for c in ("C20", "C21", "C22"):
        add("5V1", c, 1), add("GND", c, 2)
    add("BOOST_EN", "R19", 1), add("GND", "R19", 2)
    add("BOOST_CC", "R20", 1), add("GND", "R20", 2)
    add("BOOST_CC", "C24", 1), add("GND", "C24", 2)
    add("5V1", "J8", 1), add("GND", "J8", 2)
    # --- FC sockets (pin k mates FC J1 / J2 pin k, check_mating.py) ---
    for ref, sig in (("J5", B2B_J1), ("J6", B2B_J2)):
        for k, net in enumerate(sig, 1):
            if net:                                          # None = spare pin (no net)
                add(net, ref, k)
    # --- Pi Zero UART link (user 4 Dec: UART0 instead of USB); cable to the Pi header GPIO14 (TXD) / GPIO15 (RXD) ---
    add("GND", "J7", 1, "MP"), add("UART0_RX", "J7", 2), add("UART0_TX", "J7", 3), add("PI_INT", "J7", 4)   # 4: was GND   # = the old D- / D+ pads: routing unchanged
    return nets


POWER_NETS = {"BAT", "VBUS", "PMID", "SYS", "VSYS_SW", "VSYS", "5V1", "GND"} | {f"ESC{k}_V" for k in range(1, 5)}

# schematic layout for gen_schematic.py (A2 sheet, 594 x 420 mm)
SCH = dict(
    root="frame-root-sheet",
    out=("Frame", PROJECT),
    title="1S Pico 2 W drone - frame (power board)",
    comment="BQ25606 charger, TPS22810 logic switch, 4 x TPS22998 ESC switches, TPS61235P boost",
    blocks=[
        ("Charger: USB-C (sink, 5.1k Rd) -> BQ25606, 2.82 A (ICHG 240R), ILIM 150R, TS window 2-61 C (5.1k / 30k + 103AT)",
         20, 30, 300, ["J10", "R1", "R2", "U1", "L1", "C1", "C2", "C23", "C3", "C4", "C5", "C6", "C7",
                       "R3", "R4", "R5", "R6", "TH1", "R7", "D1"]),
        ("Logic rail: SW1 -> R8 -> TPS22810 EN/UVLO (internal 2.54 / 2.41 V); VOUT -> D2 -> VSYS to the FC",
         340, 30, 240, ["SW1", "R8", "R9", "R10", "U2", "C8", "C9", "D2"]),
        ("Motor switches: one TPS22998 per ESC (VIN + VBIAS on BAT, CT strapped to GND = ~2.5 ms rise, ON pull-down)",
         20, 175, 300, ["U3", "C10", "R15", "R11", "J1", "U4", "C11", "R16", "R12", "J2",
                        "U5", "C12", "R17", "R13", "J3", "U6", "C13", "R18", "R14", "J4"]),
        ("Pi Zero 5.1 V: TPS61235P boost from BAT, enabled by the Pico (BOOST_EN, 100k pull-down), CC limit 2.44 A",
         340, 175, 240, ["U7", "L2", "C18", "C19", "C20", "C21", "C22", "R19", "R20", "C24", "J8"]),
        ("Cell, FC sockets (J5 = FC J1, J6 = FC J2) and the Pi Zero UART link (J7)", 20, 320, 300,
         ["BT1", "J5", "J6", "J7"]),
    ],
    flags=("GND", "BAT", "VBUS", "VSYS"),
    notes=[
        ("Power flags: BAT enters on BT1, VBUS on J10, VSYS leaves through D2", 500.38, 312.42, 1.27),
        ("ESC pads (J1-J4): 1 = + (switched), 2 = DShot, 3 = signal GND, 4 = power GND, 5-7 = motor phases (no net);" + chr(10) +
         "    order checked by the user on the bottom-view render (2026-11-29)." + chr(10) +
         "J5 / J6 = FC J1 / J2 (header remap 4 Dec): J5 = GND GND DSHOT1 ON1 BOOST_EN PI_INT UART0_TX UART0_RX ON4 DSHOT4;" + chr(10) +
         "    J6 = GND GND DSHOT2 ON2 VSYS VSYS (7 spare) CHG_PG ON3 DSHOT3. J7 = Pi Zero UART: pin 2 UART0_RX (Pico RX <- Pi GPIO14 TXD), pin 3 UART0_TX (Pico TX -> Pi GPIO15 RXD), pin 4 PI_INT (Pi output, pulls low; pull-up + 1k on the FC), 3.3 V." + chr(10) +
         "CHG_PG (/PG, open drain) has no pull-up here (no 3V3 on the frame): the Pico's internal pull-up on GP13." + chr(10) +
         "DNP: R9, R10 (UVLO divider option: R8 150k, R9 100k, R10 1.27M -> 3.22 V on / 2.65 V off)." + chr(10) +
         "Design doc: docs/Toothpick_Drone_Hardware_Design_1S_Pico2W.pdf", 340, 330, 1.5),
    ],
)


if __name__ == "__main__":
    n = build_nets()
    print(f"{len(n)} nets, {sum(len(v) for v in n.values())} connections")
    single = {k: v for k, v in n.items() if len(v) < 2}
    print("single-pin nets:", single or "none")
