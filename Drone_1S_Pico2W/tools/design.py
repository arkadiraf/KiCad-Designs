"""
Drone_1S_Pico2W - single source of truth for the two boards.

Stage 1 (this revision): bare boards only - outline, drilled holes, the ESC
header pads and the battery tab pads, plus placement guides on the User
layers. Nets, schematic and parts come in later stages (see ../README.md).

Boards
------
* Frame  (Drone_1S_Frame): the 140 mm quad frame, 4-layer FR4 (1.6 mm prototype, 2.0 or 2.5 mm production). Outline and holes
  come from the OpenSCAD design (OpenScad-Designs/Drones/1S_PiZero), exported as
  ../Materials/extracted/1S_PiZero_PCB_outline.dxf (part="pcb_outline").
  Later it carries USB-C + BQ25606 charger, TPS22810 Pico rail switch,
  4x TPS22998 motor switches, TPS61235P 5.1 V boost, the 18650 tab pads and
  the 4 ESCs on pin headers.
* FC     (Drone_1S_FC): the flight-controller module under the frame, in the
  place of the Crazyflie Bolt of the OpenSCAD design: Pico 2 W, BMI088, BMP388,
  Flow deck v2 adapter, JST-SH to the Pi, 2x10 header to the frame.

Coordinates
-----------
OpenSCAD: x forward (camera), y left, z up, origin at the frame centre.
KiCad:    x right, y DOWN.  Board centre is placed at ORIGIN, and
          kicad = (ORIGIN_X + x_scad, ORIGIN_Y - y_scad), viewed from the top,
          so forward points right on screen.
"""

import uuid

_NS = uuid.UUID("2d6b8f5e-9c1a-4f7e-8b3d-1a2b3c4d5e01")


def uid(name: str) -> str:
    """Deterministic UUID so regenerating yields stable files."""
    return str(uuid.uuid5(_NS, name))


ORIGIN_X, ORIGIN_Y = 150.0, 100.0   # board centre on the KiCad sheet (A4 is 297 x 210)


def to_kicad(x, y):
    return ORIGIN_X + x, ORIGIN_Y - y


REVISION = "0.1"     # stays 0.1 (V01) until the first production run; changes before that are internal updates
                     # (2026-11-28: orderable B2B pair Wurth male + Sullins socket on 7 mm printed spacers, SW1 B3U-1000PM-B)
DATE = "2026-11-28"

# ---------------------------------------------------------------------------
# Values copied from 1S_PiZero.scad (OpenScad-Designs @ 115559d). The DXF is
# the geometry source; these are only used to cross-check it and to draw the
# placement guides. If the scad changes, re-export the DXF and update these.
# ---------------------------------------------------------------------------
SCAD = dict(
    wheelbase=140.0,
    motor_hole_pcd=9.0, motor_hole_d=2.2, motor_shaft_hole=4.0,
    motor_bell_d=15.76, prop_d=63.5,
    esc_l=16.2, esc_w=11.0, esc_radius=47.0, esc_pins_in=4, esc_pins_out=3,
    pin_hole=1.0,
    center_l=80.0, center_w=44.0,
    crad_hole=(24.0, 9.45 + 6.0 + 2.05), crad_hole_d=2.2,   # rail_in + rail_w + 2.05 (cover + FC standoffs)
    gear_hole=(35.0, 18.5), gear_hole_d=2.7,                # landing-gear skids, own M2.5 holes (2026-11-28)
    ph_hole=0.8,
    bat_d=18.4, bat_len=65.2, tab_pad=3.0,
    pi_l=65.0, pi_w=30.0, pi_hole_x=58.0, pi_hole_y=23.0,
)
L = SCAD["wheelbase"] / (2 * 2 ** 0.5)
MOTORS = [(L, L), (L, -L), (-L, -L), (-L, L)]     # scad order (x forward, y left)
MOTOR_NAMES = ["FL", "FR", "RR", "RL"]            # front-left, front-right, rear-right, rear-left
# prop spin seen from the TOP (props above the cell side), Betaflight default "props in" = Crazyflie 2.x:
# FL CW, FR CCW, RR CW, RL CCW (5 Dec; drawn on the frame top silk by gen_pcb.frame_silk)
MOTOR_SPIN = ["CW", "CCW", "CW", "CCW"]

# ---------------------------------------------------------------------------
# Frame board
# ---------------------------------------------------------------------------
FRAME = dict(
    project="Drone_1S_Frame",
    title="1S Pico 2 W drone - frame / power board",
    # Prototype (user 2026-11-29): OSH Park 4-layer, 1.6 mm, 1 oz outer / 0.5 oz inner (FR408HR: 0.2 mm prepreg,
    # 0.99 mm core). Production goes thicker (2.0 or 2.5 mm, chosen by a resonance test on this prototype); the copper
    # design stays the same. L1 = BAT pour, L2 (In1) = GND plane, L3 (In2) = BAT plane, L4 = parts + GND pour.
    thickness=1.6,
    layers=4,
)

# Hole classes found in the DXF, by nominal diameter (mm). The OpenSCAD circles
# are polygons, so the fitted diameter is snapped to the nearest of these.
HOLE_CLASSES = {
    4.0: "motor_shaft",     # clearance for the shaft end and clip (NPTH)
    2.2: "m2",              # motor M2 screws and cover / FC M2 bolts (NPTH)
    2.7: "m25",             # landing-gear M2.5 screws (NPTH; scad gear_hole_d, 2026-11-28 - were M2)
    1.0: "esc_pin",         # ESC header pins (plated, electrical)
    0.75: "jst_ph",         # JST PH pins of J8, Pi 5.1 V (JST ePH drill)
}

ESC_PAD = 1.7               # annular pad for the 1.0 mm ESC header holes
TAB_PAD_W = SCAD["tab_pad"] + 1.2          # 5 Dec (user): 1.2 mm wider outward -> a third column of in-pad vias
TAB_PAD_SIZE = (TAB_PAD_W, 10.0)            # battery tab pads (scad pcb(): 3.0 x 10, inner edge 0.5 under the cell end)
TAB_PAD_X = SCAD["bat_len"] / 2 + TAB_PAD_W / 2 - 0.5   # inner edge kept; the pad grows away from the cell

# ---------------------------------------------------------------------------
# FC module board - a new design (not the Bolt). The frame will be rewired to
# suit it.
#   TOP side    (faces the frame): Pico 2 W, castellated SMD, nothing else.
#   BOTTOM side (faces the ground): sensor / support ICs and the Crazyflie deck
#               connectors, so the Flow deck v2 plugs in from below exactly as
#               it does under a Crazyflie.
# ---------------------------------------------------------------------------
# Custom parts come from the repository's shared libraries (KiCad-Designs/Libraries, KD_*): see
# Libraries/README.md. Stock KiCad libraries for everything else.
SHARED_LIBS = "../Libraries"   # relative to the project root Drone_1S_Pico2W/ (KiCad-Designs/Libraries)

# The FC hangs on the SAME four M2 holes that hold the printed battery cover (and the
# Pi Zero on it): one bolt stack per hole, top to bottom:
#   cover boss - frame - M2 standoff (6 mm) - FC - M2 screw from below.
# The landing gear has its own four holes (SCAD gear_hole) so it swaps on its own.
# Hole positions come from the scad (crad_hole = 24, rail_in + rail_w + 2.05).
CRAD = SCAD["crad_hole"]
FC = dict(
    project="Drone_1S_FC",
    title="1S Pico 2 W drone - flight controller module",
    silk_name="Pico 2W Flight Controller V01",   # follows REVISION (V01 until production)
    thickness=1.6,
    holes=[(sx * CRAD[0], sy * CRAD[1]) for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1))],
    hole_d=SCAD["crad_hole_d"],  # 2.2 mm, M2
    ear_r=3.2,                   # board radius round each hole (M2 standoff hex 4 mm AF: 2.31 to the corners)
    pico_size=(51.0, 21.0),
    pico_c=(-2.5, 0.0),          # Pico spans x -28 .. 23; micro-USB at the rear edge (x = -28)
    notch=(14.0, 9.0),           # Pico 2 W datasheet 2.2.1: 14 x 9 mm antenna cut-out
    # Minimum outline = union of
    #   the Pico band     x -28 .. 23, |y| <= 13.0 (Pico lands reach |y| 11.29, + a via row at |y| 12.0 + edge clearance)
    #   the middle block  |x| <= 12.5, |y| <= 16.5 (deck pads |y| <= 13.4, B2B header pads |y| <= 15.7, + silk)
    #   four ears         capsule from each hole to the band, radius ear_r
    # minus the antenna notch, all corners filleted 1 mm.
    band=(-28.0, 23.0, 13.6),    # 13.6 (was 12.5, 2026-11-28): a via row just outside each Pico land + one more track lane
    middle=(14.0, 16.5),         # 14.0 (was 12.5, 2026-11-28): routing room round the J and P rows
    ear_root=(20.0, 10.0),       # |x|, |y| where each ear joins the band
    fillet=1.0,
    # Crazyflie deck interface (Bitcraze deck template c8f9a2e): two 1x10 rows,
    # 2.00 mm pitch, 22.0 mm apart, pin 1 of both rows at the FRONT.
    deck_c=(0.0, 0.0),
    deck_rows=22.0,
    deck_board=(21.079, 27.94),  # Flow deck v2, x (along the rows) by y: Bitcraze mechanical drawing
    # [ref, lib, footprint, value, (x, y) scad, rotation] - all on the FC BOTTOM, between the
    # deck rows (|x| <= 9, |y| <= 8.6 clear of the deck header pads), under the Flow deck.
    # 2026-11-28 (routing): U2 rotated 180 so its signal row (SDI, SDO, CSB1, INT3) faces -y, toward the Pico's
    # SPI0 pins; C1 moved to the VDD pin side; C2 turned so its 3V3_SENS pad faces the BMP390 supply pins.
    sensors=[
        ("U2", "KD_Sensors", "Bosch_LGA-16_3x4.5mm_P0.5mm", "BMI088", (0.0, 0.0), 180),
        ("C1", "Capacitor_SMD", "C_0603_1608Metric", "100n", (0.5, 4.3), 90),      # VDD pin 3 column, 1 mm off U2 (4 Dec)
        ("U3", "KD_Sensors", "Bosch_LGA-10_2x2mm_P0.5mm_BMP581", "BMP581", (-6.0, 0.0), 0),   # BMP390 -> BMP581 (review 32, 4 Dec)
        ("C2", "Capacitor_SMD", "C_0603_1608Metric", "100n", (-6.0, 4.1), 0),    # VDD, 2 mm off U3: escape room (rule 19)
        # 4 Dec (review decision 16 + BMP581 Fig. 26): one 100 nF per supply pin; C4 below the BMI088 signal row, past
        # its escape vias (y -2.6 / -3.7), C5 below the BMP581 at its VDDIO corner (pin 1, -y side), as FC v02
        ("C4", "Capacitor_SMD", "C_0603_1608Metric", "100n", (-0.5, -5.6), 0),
        ("C5", "Capacitor_SMD", "C_0603_1608Metric", "100n", (-6.0, -4.1), 180),   # turned by the air-wire check
    ],
    # Support parts added for routing (user 2026-11-28): [ref, lib, footprint, value, (x, y) scad, rotation, side]
    passives=[
        # 4 Dec (review decisions 29 / 31): spacing for hand assembly; C2 L1 R3-R6 R8 turned by the air-wire check, 2 mm round the BMI088 / BMP581 for other parts
        ("L1", "Inductor_SMD", "L_0603_1608Metric", "1uH", (-14.1, 4.1), 0, "B"),       # row with C2 / C3 on y 4.1 (rule 11)     # 3V3 -> 3V3_SENS filter (Bolt)
        ("C3", "Capacitor_SMD", "C_0603_1608Metric", "4.7u", (-10.05, 4.1), 0, "B"),   # 3V3_SENS bulk, 1 mm from C2
        ("R1", "Resistor_SMD", "R_0603_1608Metric", "4.7k", (8.93, 6.0), 90, "B"),     # I2C SDA pull-up under GP20 (master side, rule 2)
        ("R2", "Resistor_SMD", "R_0603_1608Metric", "4.7k", (6.39, 6.0), 90, "B"),     # I2C SCL pull-up under GP21
        # header remap (user 4 Dec): each series / pull resistor on the bottom right under its Pico pin
        ("R7", "Resistor_SMD", "R_0603_1608Metric", "10k", (14.85, 10.4), 270, "B"),    # PI_INT pull-up (GP19), +y prong
        ("R8", "Resistor_SMD", "R_0603_1608Metric", "1k", (12.3, 10.4), 90, "B"),      # PI_INT 1k series GP19 -> J1.6
        ("R3", "Resistor_SMD", "R_0603_1608Metric", "100", (21.63, 10.4), 90, "B"),    # DSHOT1 (J1.3) <- GP16
        ("R4", "Resistor_SMD", "R_0603_1608Metric", "100", (21.63, -10.4), 270, "B"),    # DSHOT2 (J2.3) <- GP15
        ("R5", "Resistor_SMD", "R_0603_1608Metric", "100", (-12.5, -10.4), 270, "B"),   # DSHOT3 (J2.10) <- GP2: beside P2 as R6 at P1 (user 4 Dec: room for the title)
        ("R6", "Resistor_SMD", "R_0603_1608Metric", "100", (-12.5, 10.4), 90, "B"),    # DSHOT4 (J1.10) <- GP27 (P1 under GP27)
    ],
    # J9 SWD, NOT POPULATED: JST-SH 3 (Raspberry Pi 3-pin debug connector style: SWCLK, GND,
    # SWDIO) on the FC bottom at the rear edge, wired from the Pico's SWD pads. Its opening faces
    # the rear edge, so the cable (to the Pi's GPIO for OpenOCD, or a Debug Probe) leaves
    # backwards under the FC, clear of the frame and the landing gear. [ref, footprint, value,
    # (x, y) of the footprint origin, i.e. the mounting-pad line + 1.875]
    swd=("J9", "JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal", "SWD (DNP): SWCLK, GND, SWDIO", (-24.8, 0.0)),
    # SW1 BOOTSEL: a reachable copy of the Pico's own BOOTSEL button (which is on the Pico's top, hidden
    # against the frame once the FC is mounted). Wired from the Pico's TP6 (BOOTSEL, datasheet 2.1:
    # "shorting it low at power-up" enters USB mass-storage mode) to GND. Omron B3U-1000P, 3.0 x 2.5 x
    # 1.6 mm, top-actuated, on the FC BOTTOM next to J9 at the rear edge, so it is pressed from below:
    # the Flow deck only covers |x| <= 10.5. The stocked part is B3U-1000PM-B (with locating boss), so the
    # footprint is the -B one: same pads + a 0.8 mm NPTH for the boss (Omron/Aratas B3U datasheet).
    # [ref, lib, footprint, value, (x, y) scad, rotation]
    bootsel=("SW1", "Button_Switch_SMD", "SW_SPST_B3U-1000P-B", "BOOTSEL B3U-1000PM-B (Pico TP6 to GND)", (-24.6, -6.2), 0),
)

# Crazyflie 2.x deck connector pinout (docs/cf2_exp_pinout.png in the Bitcraze
# template). Viewed from the top of the drone, front up: LEFT row (scad +y) and
# RIGHT row (scad -y), pin 1 at the front.
DECK_LEFT = ["VCC_3V", "UART1_RX", "UART1_TX", "I2C_SDA", "I2C_SCL",
             "IO_1", "IO_2", "IO_3", "IO_4", "GND"]
DECK_RIGHT = ["UART2_TX", "UART2_RX", "SPI_SCK", "SPI_MISO", "SPI_MOSI",
              "NRF_IO_1", "NRF_WKUP", "NRF_OW", "VCOM", "VUSB"]
# Pin names as the Flow deck v2 schematic (rev A) and Crazyflie Bolt 1.1 schematic (rev H)
# expansion connectors (Materials/): left 2 RX1, 3 TX1; right 1 TX2, 2 RX2.
# Flow deck v2 use (Materials/flow_deck_v2_reva_schematic.pdf), VERIFIED:
#   L1  VCC_3V  -> PMW3901 VCCIO + VL53L1x VCC (Crazyflie supplies 2.8-3.0 V; the Pico gives 3.3 V)
#   L4/L5 I2C   -> VL53L1x (XSHUT pulled up to VCC; GPIO1 not fitted)
#   L8  IO_3    -> PMW3901 CS (IO_1 = Loco deck CS, IO_4 = micro-SD deck CS: free here)
#   R3-R5 SPI   -> PMW3901 SCK / MISO / MOSI (RESET, MOTION not fitted)
#   R8  NRF_OW  -> DS28E05 1-wire deck ID EEPROM (optional for us)
#   R9  VCOM    -> TLV70218 LDO -> 1.8 V PMW3901 core. Bolt: VCOM = VBAT (or 5 V) up to 400 mA.
#   L10 GND     (the only ground pin; R6/R7, UARTs, VUSB unused)

# ---------------------------------------------------------------------------
# Board-to-board: the FC hangs under the frame on the 4 shared M2 holes and plugs
# into it, so it can be pulled off and replaced (nothing soldered between them).
#   FC top    : 2 x Wurth WR-PHD 62001011121 male 1x10, 2.00 mm, through-hole (J1 left, J2 right):
#               plastic 2.0 mm, pin 4.0 mm above it; Wurth's 0.90 mm hole (gen_pcb sets it).
#   Frame bot : 2 x Sullins NPPN101BFLD-RC female 1x10, 2.00 mm, SMD, 4.6 mm high (J5 left,
#               J6 right; drawing 10489): SMD pads only, no holes, so nothing comes up under the
#               battery-cover rails. Nylon body: hand-soldered after the frame's reflow.
# 2026-11-28: replaces the Bitcraze socket (not sold as a part) on 5 mm standoffs. The FC now hangs
# on one M2 x 20 through-bolt per shared hole (cover boss 4 + frame 2.0 + printed spacer 7.0 + FC 1.6,
# nylon-insert nut below). Seated stack 2.0 + 4.6 = 6.6 mm (up to ~6.85 at the socket tolerance), so the
# printed spacer is 7.0 mm (never < 6.9): the pin goes ~3.6 mm in, past the 2.5 mm contact point.
# The text below describes the original Bitcraze stack:
# Height (low profile, standard standoff): the Pico 2 W's micro-USB reaches 3.73 mm above
# the FC (KiCad-RP-Pico 3D model), so the lowest standard M2 standoff that clears it is
# 5 mm (1.2 mm left). Mated: 2.0 mm male plastic + 2.1 mm socket = 4.1 mm + 0.9 mm air;
# the male pin (Bitcraze short pins, long side up) is trimmed to ~2.8 mm above its plastic
# so it enters the socket ~1.9 mm.
# 2.00 mm keeps the FC's middle block narrow (|x| <= 12.5); 2.54 mm would also fit
# between the shared holes at x = +-24 but widens the board.
# Rows at y = +-15: outside the Pico courtyard (+-11.55) and the deck pads on the
# FC bottom (|y| <= 13.4), and the FC-side pin tails stay outside the Flow deck
# board (|y| <= 13.65).  Pin 1 of both rows at the front, pin k at x = 9 - 2(k-1).
# ---------------------------------------------------------------------------
B2B = dict(
    pitch=2.0,
    pins=10,
    row_y=15.0,
    # Board-to-board gap (FC top to frame bottom) = standoff length = socket body
    # height + header plastic height. Pick a matched pair, e.g. a 4.5 mm socket +
    # 1.5 mm header on 6 mm standoffs. Pico 2 W on the FC top is ~4 mm tall at the
    # micro-USB, so 6 mm leaves ~2 mm under the frame: keep tall frame-bottom parts
    # out of the area above the Pico. To confirm with the chosen part datasheets.
    standoff=7.0,                # FC top to frame bottom = 3D-printed spacer on the M2 x 20 through-bolt
    male_plastic=2.0,            # FC header plastic: Wurth 62001011121: 2.0 mm
    male_pin=4.0,                # Wurth pin above the plastic: 4.0 mm -> ~3.6 mm into the 4.6 mm socket
    socket_h=4.6,                # Sullins NPPN101BFLD-RC: body 4.40, 4.60 +-0.25 overall (drawing 10489)
    male_hole=0.90,              # Wurth recommended PCB hole for the 0.5 mm square pins
    socket_fp=("KD_Connectors", "Sullins_NPPN101BFLD_1x10_P2.00mm_SMD"),
    pico_top=3.73,               # Pico micro-USB top above the FC top (KiCad-RP-Pico Pico.wrl)
)
B2B_PIN_X = [9.0 - B2B["pitch"] * k for k in range(B2B["pins"])]   # scad x of pins 1..10

# Board-to-board pin budget (20 pins), 2026-11-26:
#  - the Pi Zero 2 W is the Pico's USB host (programming with picotool, serial link, boot /
#    shutdown handshake over USB; no PI_STATUS line), so USB D+/D- cross to the frame (J7);
#  - SWD does NOT cross: it goes to J9 on the FC itself (to the Pi's GPIO or a debugger);
#  - so the four motor-switch ON lines stay separate (staggered turn-on, a faulted ESC can
#    be switched off alone), and three GND.
# 2026-11-28 (user): the four TPS22997 PG outputs are tied together on the frame (open drain, wired-AND) into one
# MOTOR_PG line (47k pull-up R7 on the FC): it frees the GPIOs the Pico 2 W lacks (27 needed, 26 free). Firmware finds
# a faulted ESC by switching the ON lines one at a time. Pin k of J1 (+y) / J2 (-y), k = 1 at the front (x = 9).
# 2026-11-29: the TPS22998 (replacing the out-of-stock TPS22997) has no PG, so the frame leaves J6.7 open; the FC keeps
# MOTOR_PG and its pull-up (no FC change). CHG_PG (BQ25606 /PG, open drain) needs the Pico's internal pull-up on GP27.
# The order follows the Pico pins they come from, so the FC side routes without crossings where it can.
B2B_J1_V01 = ["DSHOT1", "DSHOT2", "DSHOT3", "DSHOT4", "GND", "BOOST_EN", "CHG_PG", "GND", "VSYS", "VSYS"]
B2B_J2_V01 = ["ON1", "ON2", "ON3", "GND", "GND", "ON4", "MOTOR_PG", "GND", "USB_DP", "USB_DM"]   # FC v01 (fabricated): USB on the end pins
# from FC v02 / frame rev 4 Dec 2026 (user): MOTOR_PG removed -> GND; the Pi Zero link is UART0 instead of USB (names from the
# Pico side: UART0_TX = Pico out -> Pi RX, UART0_RX = Pico in <- Pi TX); the Pico's under-module USB pads are no longer needed
# pin 7 = PI_INT (user 4 Dec): the Pi's ready / interrupt line to the Pico, pulled up on the FC, pulled low by the Pi
# 2026-12-04 (user, "optimise the header for the frame"): each header carries what its side of the frame needs, in the
# order the destinations lie along x (pin 1 at the front, x +9 ... pin 10 at the rear, x -9), so nothing crosses the frame:
# J1 / J5 (+y): FL arm (DSHOT1, ON1), boost EN (front-left), J7 to the Pi (PI_INT, TX, RX in J7's x order), RL arm (ON4,
# DSHOT4); J2 / J6 (-y): FR arm, VSYS x 2, charger /PG (rear), RR arm. Two GND each on pins 1 / 2 (front); the fifth
# former GND is left unconnected (None = no net, spare).
B2B_J1 = ["GND", "GND", "DSHOT1", "ON1", "BOOST_EN", "PI_INT", "UART0_TX", "UART0_RX", "ON4", "DSHOT4"]
B2B_J2 = ["GND", "GND", "DSHOT2", "ON2", "VSYS", "VSYS", None, "CHG_PG", "ON3", "DSHOT3"]
B2B_SIGNALS = [n for n in B2B_J1 + B2B_J2 if n]
assert len(B2B_J1) == len(B2B_J2) == B2B["pins"]

# Frame-top connectors to the Pi Zero 2 W (design doc: 5.1 V separately, UART + status on
# a 4-pin JST-SH with 1 k series resistors). [ref, lib, footprint, value, (x, y), rotation]
FRAME_CONN = [
    # J7 Pi link (v01 text: USB; since 4 Dec UART0, see below): the Pi Zero 2 W was the USB host for the Pico (programming with picotool,
    # USB serial link, boot/shutdown handshake). No VBUS: the Pico runs from VSYS, and VBUS
    # would back-feed VSYS through the Pico's Schottky. 4 pins (GND, D-, D+, GND) so it cannot be
    # confused with the 3-pin SWD connector J9.
    # 2026-11-28 (user): VERTICAL (top-entry BM04B) so the lead goes straight up to the Pi, beside the Pi's USB edge:
    # the Pi Zero 2 W (scad: centred, SD end at the rear) has its micro-USB ports on its -y edge, USB data (OTG) at
    # x = +8.9, PWR at x = +21.5; J7 sits under the data port, just outside the Pi (edge y = -15, ports to -16),
    # clear of the cover rails (|y| <= 15.45) and of the frame side edge (y = -22).
    ("J7", "Connector_JST", "JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical",
     "Pi UART: GND, RX, TX, INT", (-4.05, 18.8), 0),
    # 2026-12-04 (user): the link is UART0 now (J6.9 / 10), so J7 moves to the Pi's 40-pin header side (+y edge, header
    # pin 1 at the SD / rear end: TXD pin 8, RXD pin 10 at about x -16.5 / -14), next to J8 (Pi 5.1 V, x -7 .. -5):
    # courtyard 1.1 mm clear of J8, clear of the cover boss H_CV1 (-24, 17.5) and of the frame edge (y = 22).
    # 2026-12-04 (user): J7 + J8 centred as a pair on the +y frame edge (x 0): J7 courtyard x -7.99 .. -0.11, 1.1 mm gap,
    # J8 courtyard 0.99 .. 7.99 (pad 1 at FRAME_J8); J8 leaves the scad's two JST-PH holes (OpenSCAD model to follow).
]


# ---------------------------------------------------------------------------
FRAME_J8 = (3.49, 19.0)     # J8 Pi 5.1 V pad 1 (centred pair with J7, user 4 Dec; was the scad holes at x -7 / -5)


# Frame (power board) bill of materials - the electrical parts still to place.
# Already on the board: BT1 tabs, J1-J4 ESC headers, J5/J6 FC sockets, J7 Pi USB,
# J8 Pi 5.1 V, mounting holes. Values from the design doc (Materials/); the ones
# marked "TO CHECK" need the TI datasheet (not downloadable from this environment).
# [refs, value, symbol, footprint, role]
# ---------------------------------------------------------------------------
_R, _C = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric"
_C08 = "Capacitor_SMD:C_0805_2012Metric"
_C12 = "Capacitor_SMD:C_1206_3216Metric"   # passives rule: see the repository README
# ---------------------------------------------------------------------------
# Frame placement, first pass for review (2026-11-28). ref -> (x, y, rotation, side "F"/"B"), scad coordinates.
# Keep-outs: TOP - cell |y| < 9.2 (|x| < 32.6), cover rails |y| 9.45..15.45 (|x| < 37.6), cover bosses and gear screws
# at (+-24, +-17.5) / (+-35, +-18.5). BOTTOM - landing-gear beams x +-33..37 full width, FC 7 mm below the centre
# (J5/J6 |x| < 10.8, |y| 13.4..17.6; standoffs at (+-24, +-17.5)); parts over the FC <= 3.1 mm (Pico ~2.7 mm tall,
# its micro-USB 3.73 mm at x -28..-22: nothing tall there). User 2026-11-28: ALL parts on the BOTTOM; the top carries
# only the cell (tab pads) and the NTC. The Pico antenna needs no keep-out on the frame (distance is enough, user).
# The four TPS22998 blocks are placed by gen_pcb.py at their arm roots (FRAME_MOTOR_BLOCKS).
# ---------------------------------------------------------------------------
# Rear USB + charger area (user 2026-11-28): USB-C at the REAR, next to the cell's ground tab (BT1 pad 2, x -33.6), and
# the charger with it. The frame gets a tab behind its rear edge (x = -40): x -50..-40, |y| <= 10, outer corners
# rounded, unioned onto the DXF outline by gen_pcb.py. The landing gear is to be redesigned around it (user): the rear
# skid beam (now x -37..-33 on the bottom) must move clear of the charger; the OpenSCAD frame needs the same tab.
FRAME_USB_TAB = dict(x0=-50.0, x1=-39.0, half_w=11.5, r=2.0, rf=4.0, edge=-40.0)   # rf: concave flares into the rear edge

FRAME_PLACE = {
    # 4 Dec (review 29 / 31, layout_check_frame.py): charger, logic-rail and boost parts spread to >= 0.5 mm courtyard
    # gaps (1.0 where it fits), and C24, D1, D2, R1, R2, R7, R9, R19, R20 turned 180 deg to shorten their air wires
    # charger, BOTTOM, rear (re-placed 2026-11-29 around the real BQ25606 pins, IC mirrored on the bottom):
    #   pins 19-24 (SW SW BTST REGN PMID VBUS) face -y, 13-18 (BAT BAT SYS SYS GND GND) face +x,
    #   1-6 (VBUS - D+ D- STAT GND) face -x (USB-C), 7-12 (PG ILIM /CE ICHG TS -) face +y.
    #   Rotation on the bottom: 0 = pad 1 at -x, 180 = +x, 90 = pad 1 at -y, 270 = +y.
    "J10": (-50, -4.9, 0, "B"),         # gen_pcb.py turns it to open toward -x and sets x from the tab edge
    # charger moved between the FC headers, left of centre (user 4 Dec): clears the cell's GND - tab for its vias.
    # Laid out after BQ25606 Fig. 12-2 (mirrored on the bottom): bottom row in pin order C23 / C2 (PMID), C6 (REGN),
    # C7 (BTST), L1 (SW); right column C5 (BAT), C3 (SYS), L1, C4 under L1 (SYS pad under L1.2; 5 Dec); top row R4 ILIM, R3 ICHG, R6 / R5
    # TS; C1 (VBUS), D1 / R7 (STAT) on the left. Courtyards 2 mm round U1, 1 mm between the parts (user).
    "U1": (-20.5, 0, 0, "B"),
    "C7": (-20, -6.1, 270, "B"),
    "C6": (-22.45, -6.1, 270, "B"),
    "C2": (-25.15, -6.32, 270, "B"),
    "C23": (-28.1, -6.32, 270, "B"),
    "C1": (-25.85, -1.25, 90, "B"),
    "D1": (-26.8, 5.5, 180, "B"),          # 5 Dec: north of the USB D+ / D- lanes (was inside their loop)
    "R7": (-26.8, 7.7, 180, "B"),
    "C5": (-14, 1.5, 0, "B"),
    "C3": (-14, -1.45, 0, "B"),
    "L1": (-14, -6.195, 0, "B"),
    "C4": (-14, -10.465, 180, "B"),
    "R4": (-22.7, 6.1, 90, "B"),
    "R3": (-20.25, 6.1, 90, "B"),
    "R6": (-17.8, 6.1, 90, "B"),
    "R5": (-15.35, 6.1, 90, "B"),
    "R1": (-38, -8.8, 270, "B"), "R2": (-38, -1.0, 90, "B"),              # USB-C CC 5.1k by J10, mirrored about its centre line y -4.9 (5 Dec)
    # NTC: the only part on TOP (user) - lying along the cell's left side near its rear end, bead glued to the cell;
    # the printed battery holder gets a pocket for it there (user)
    "TH1": (-28, 11.4, 90, "F"),
    # logic rail, all BOTTOM: SW1 on the rear tab beside J10 (actuator out of the rear edge), TPS22810 path at the left
    "SW1": (-47.7, 5, 90, "B"),        # rear tab beside J10 (user): knob (opposite the terminals, Nidec drawing) ~1 mm past the rear edge
    # Pico switch block between the FC headers (user 4 / 5 Dec): courtyards 2 mm round U2, 1 mm between the parts;
    # compact (5 Dec, to free the Pico antenna area): C8 (VIN), D2, C9 (VOUT) in one row under U2, UVLO row R8-R10 above
    "U2": (-5.45, 0, 0, "B"), "D2": (-6.05, -5.09, 0, "B"),
    "C8": (-9.97, -5.09, 270, "B"), "C9": (-2.13, -5.09, 270, "B"),
    "R8": (-7.9, 5.17, 270, "B"), "R9": (-5.45, 5.17, 270, "B"), "R10": (-3, 5.17, 270, "B"),   # UVLO row above U2: R8 0R; R9 / R10 DNP divider
    # boost, BOTTOM, in the empty centre-right (user 4 Dec), laid out after TPS61235P Fig. 39 mapped onto our pin
    # orientation (the figure's top edge VIN / SW / PGND = our left side, its CC column = our top row): L2 upright left
    # of U7, SW pad level with the SW pin; output caps stacked below U7 across the VOUT column (pin 9, right) and PGND
    # (pin 1, left); CC (C24 over the CC pin, R20) and EN (R19) in a row above; input caps C19 / C18 in that row out by
    # L2's BAT end (Fig. 39 C1). 2 mm courtyard gap round U7, 1 mm between the parts (user); block left of the Pico
    # antenna area (x 14-23 on the FC below; 5 Dec)
    "U7": (7.93, 1.8, 0, "B"), "L2": (1.89, 2.8, 270, "B"),
    "C20": (7.93, -2.99, 180, "B"), "C21": (7.93, -6.28, 180, "B"), "C22": (7.93, -9.57, 180, "B"),   # 5V1 (pad 1) right
    "C24": (7.18, 7.1, 90, "B"), "R20": (9.63, 7.1, 90, "B"), "R19": (12.1, 7.1, 90, "B"),
    "C19": (1.89, 7.1, 0, "B"), "C18": (1.89, 10.1, 0, "B"),      # input, on BAT (pad 1 left); C18 above C19 (user)
}
# per ESC header Jk: (TPS22998, VIN cap, CT strap 0R, ON pull-down)
FRAME_MOTOR_BLOCKS = {"J1": ("U3", "C10", "R15", "R11"), "J2": ("U4", "C11", "R16", "R12"),
                      "J3": ("U5", "C12", "R17", "R13"), "J4": ("U6", "C13", "R18", "R14")}

FRAME_BOM = [
    # --- charger: BQ25606 from USB-C ---
    ("J10", "USB-C receptacle (GCT USB4105-GF-A)", "Connector:USB_C_Receptacle_USB2.0_16P",
     "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "charging input, USB 2.0 D+/D- to the charger"),
    ("U1", "BQ25606", "KD_Power:BQ25606",
     "Package_DFN_QFN:Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm", "1S 3 A standalone charger, power path"),
    # Wurth WE-MAPI 74438357010 (Digi-Key stock): 1 uH +-20 %, Isat 6.2 A (10 %), RDC 13.5 mOhm max,
    # 4.1 x 4.1 x 3.1 mm max; land pattern 1 of its datasheet = KiCad L_Wuerth_MAPI-4030. No vias/traces under it.
    ("L1", "1uH, Isat 6.2 A (Wurth 74438357010)", "Device:L", "Inductor_SMD:L_Wuerth_MAPI-4030", "charger buck inductor"),
    ("R1 R2", "5.1k", "Device:R", _R, "USB-C CC1 / CC2 pull-downs (sink)"),
    ("R3", "240", "Device:R", _R, "ICHG: 677/240 = 2.82 A charge current (E24; 226 = 3.0 A)"),
    ("R4", "150", "Device:R", _R, "ILIM: 3.2 A input limit (doc)"),
    # BQ25606 datasheet SLUSCK6C 9.3.5: 0-60 C window for the 103AT-2: RT1 5.23 k REGN->TS, RT2 30.9 k TS->GND.
    # E24 values from the sample book (user 2026-11-28): 5.1 k / 30 k -> T1 2.0 C, T2 11.9 C, T3 45.4 C, T5 60.8 C (B 3435, typ thresholds 73.3 / 68 / 44.7 / 34.2 %).
    ("R5", "5.1k", "Device:R", _R, "TS divider top, REGN -> TS (2-61 C window)"),
    ("R6", "30k", "Device:R", _R, "TS divider bottom, TS -> GND"),
    # Semitec 103AT-2 (AT series datasheet p.12-13): 10.0 k +-1 % at 25 C, B25/85 3435 K +-1 %, radial resin
    # body 3.7 x 2.4 x 4.0 mm max, 0.5 mm square tin-plated leads (0.71 mm diagonal) at 2.54 mm, 17 mm long.
    # -> 2.54 mm pitch, 1.0 mm drill. Stands next to the cell, bead bent onto it and taped.
    ("TH1", "10k NTC 103AT-2", "Device:Thermistor_NTC", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
     "cell temperature for the BQ25606 TS pin (0-60 C window with R5/R6)"),
    # Datasheet pin table: 1 uF on VBUS close to the IC, 10 uF on PMID; 10.2.2.2: ~22 uF input for 3 A charging
    # -> 2 x 10 uF on PMID (the input capacitor of the buck, placed first in the layout order).
    ("C1", "1uF 25V", "Device:C", _C, "VBUS, close to pin 24 (VBUS up to 13.5 V)"),
    ("C2 C23", "10uF 25V", "Device:C", _C08, "PMID, buck input (~22 uF total for 3 A)"),
    ("C3 C4", "10uF 25V", "Device:C", _C08, "SYS"),
    ("C5", "10uF 25V", "Device:C", _C08, "BAT"),
    ("C6", "4.7uF 10V", "Device:C", _C, "REGN"),
    ("C7", "47nF 16V", "Device:C", _C, "BTST bootstrap"),
    ("D1", "LED red 0805", "Device:LED", "LED_SMD:LED_0805_2012Metric", "STAT charge indicator (optional), from SYS as TI's diagram"),
    ("R7", "2.2k", "Device:R", _R, "STAT LED series resistor (STAT sinks 6 mA max)"),
    # --- logic rail: TPS22810 + slide switch ---
    # UVLO (user 2026-11-28): the INTERNAL lockout, 2.54 V on / 2.41 V off, so the drone keeps flying long enough
    # to land; firmware warns and lands well above it (VSYS on GPIO29). R8-R10 stay a DNP option.
    ("U2", "TPS22810DBV", "KD_Power:TPS22810DBV", "Package_TO_SOT_SMD:SOT-23-6", "Pico VSYS switch, internal 2.54 / 2.41 V UVLO"),
    # Nidec Components CUS-12TB (Digi-Key 563-1102-1-ND; user 2026-11-28 - the APEM MA12R/TR is obsolete). Nidec CUS
    # catalog (2024-03) recommended pad layout = KiCad SW_SPDT_PCM12: terminals 0.7 x 1.5 mm at -2.25 / +0.75 / +2.25 mm,
    # 2 x phi 0.9 mm boss holes 3.0 mm apart, 4 shell tabs 1.0 x 0.8 mm at +-3.65 mm. Common = terminal 2 (middle,
    # SW_SPDT pin B). Body 6.7 x 2.6 x 1.4 mm, right-angle actuator 1.3 mm, 1.5 mm travel, non-shorting; 300 mA / 4 VDC
    # (EN signal only, uA), -20..+70 C. Actuator side faces the frame edge.
    ("SW1", "SPDT slide (Nidec CUS-12TB)", "Switch:SW_SPDT", "Button_Switch_SMD:SW_SPDT_PCM12", "power switch on EN/UVLO (signal only)"),
    ("C8 C9", "1uF 16V", "Device:C", _C, "TPS22810 VIN / VOUT"),
    # UVLO option wiring (2026-11-29, frame netlist): SW1 common -> R8 -> EN/UVLO, R9 EN -> GND, R10 EN -> VOUT
    # (hysteresis). Default R8 = 0R, R9 / R10 not fitted: EN follows the switch, internal 2.54 / 2.41 V lockout. The
    # datasheet (SLVSDH0C 9.3.3) forbids a floating EN, so R8 must be fitted in both options. Divider option: R8 150k,
    # R9 100k, R10 1.27M -> 1.23 V x (150k + 100k||1.27M) / (100k||1.27M) = 3.22 V on; off at 2.65 V (VOUT = VIN).
    ("R8", "0R (150k divider option)", "Device:R", _R, "SW1 common -> EN/UVLO; 0R = internal lockout, 150k = divider top"),
    ("R9 R10", "100k / 1.27M (DNP option)", "Device:R", _R,
     "UVLO divider bottom (EN -> GND) and hysteresis (EN -> VOUT) - NOT fitted: internal 2.54 / 2.41 V lockout (user 2026-11-28)"),
    # Back-feed Schottky (user 2026-11-28, as PicoBalancer D2): TPS22810 VOUT -> D2 -> VSYS (to the FC). With the Pico's
    # own micro-USB plugged in on the bench, VBUS -> the Pico's Schottky -> VSYS would otherwise back-feed the
    # TPS22810 output. Costs ~0.3 V at the Pico (its buck-boost runs down to 1.8 V); GPIO29 reads VSYS after D2.
    ("D2", "Schottky 20V 1A (MBR120VLSFT1G)", "Device:D_Schottky", "Diode_SMD:D_SOD-123F",
     "TPS22810 VOUT -> VSYS, blocks back-feed from the Pico's own USB"),
    # --- motor switches: 4 x TPS22998 (2026-11-28, user: TPS22997RYZR out of stock) ---
    # TPS22998 (SLVSG05A) in the same RYZ0010A package, but pin 4 = VIN (TPS22997: PG) and pin 6 = VOUT (TPS22997: QOD):
    # 1 VBIAS, 2-4 VIN, 5 GND, 6-8 VOUT, 9 CT, 10 ON. No power good; fixed 50 Ohm QOD; ON VIH 0.9 V typ (1.035 max),
    # VIL 0.7 V; RON 7 mOhm max at VBIAS 3.3 V (0.39 W at 7.5 A); TSD 150 C typ. Symbol KD_Power:TPS22998 (2026-11-29).
    ("U3 U4 U5 U6", "TPS22998", "KD_Power:TPS22998", "KD_Power:Texas_RYZ0010A_WQFN-HR-10_2x1.5mm_P0.5mm",
     "per-ESC high-side switch, ~7.5 A"),
    ("C10 C11 C12 C13", "10uF 25V", "Device:C", _C08, "TPS22998 VIN, at the pins"),
    # CT is a tri-state strap on the TPS22998: GND = slowest (tRISE 2.48 ms at VIN 3.3 V, 3.70 ms at 5 V), VBIAS
    # = 1.23 ms at 3.3 V, open = 0.15 ms. R15-R18 0R to GND (the old CT-capacitor pads): fitted = slow soft start.
    ("R15 R16 R17 R18", "0R", "Device:R", _R, "CT strap to GND: slowest rise ~2.5 ms (DNP = fast)"),
    ("R11 R12 R13 R14", "100k", "Device:R", _R, "ON pull-downs: Pico off = motors off"),
    # PG: the TPS22998 has none, so the frame leaves J6 pin 7 (MOTOR_PG) unconnected; the FC's 47k pull-up R7 holds it
    # high (reads "good" always) - no FC change. A faulted ESC is found by switching the ON lines one at a time.
    # --- optional 5.1 V boost for the Pi Zero ---
    ("U7", "TPS61235P", "KD_Power:TPS61235P", "KD_Power:Texas_RWL_VQFN-HR-9_2.5x2.5mm_P0.5mm", "5.1 V boost, true disconnect"),
    # TPS61235P datasheet SLVSCK4A: FB (6) to VOUT on the fixed 5.1 V part; INACT (8) to AGND (unused); EN (7)
    # must not float (100 k pull-down, <= 1 M); VIN <= VOUT - 0.6 = 4.5 V; L 0.7-1.3 uH effective; CI >= 4.7 uF and
    # CO >= 20 uF effective (after DC-bias derating).
    ("L2", "1uH, Isat 6.2 A (Wurth 74438357010)", "Device:L", "Inductor_SMD:L_Wuerth_MAPI-4030",
     "boost inductor (peak ~5.3 A at 2.5 A out, 3.0 V in)"),
    # Boost input on BAT, not SYS (user 2026-11-28, as PicoBalancer): BQ25606 SLUSCK6C wants <= 20 uF on SYS.
    ("C18 C19", "10uF 25V", "Device:C", _C08, "boost input, on BAT"),
    ("C20 C21 C22", "22uF 10V (TO CHECK)", "Device:C", _C12, "boost output"),
    ("R19", "100k", "Device:R", _R, "BOOST_EN pull-down: Pico off = Pi off"),
    # IOUT_CC = 1.244 V / RCC x 100000 -> 49.9 k = 2.49 A; E24 values from the sample book (user 2026-11-28): 51 k = 2.44 A; 10 nF in parallel (datasheet).
    # CC mode suits resistive / power-managed loads: 2.5 A is a fault limit above the Pi Zero 2 W's draw.
    ("R20", "51k", "Device:R", _R, "boost CC (output current limit) 2.44 A"),
    ("C24", "10nF 16V", "Device:C", _C, "CC pin, in parallel with R20 (datasheet: 10 nF)"),
]
