# Pico2W_TestBoard: bring-up board for the current designs

A compact board that puts the circuits of [Drone_1S_Pico2W](../Drone_1S_Pico2W/) (FC + frame) and
[PicoBalancer](../PicoBalancer/) on one PCB, to test them with real hardware before those boards are committed. It is
also the first board drawn in the SparkFun schematic style
([docs/schematic_style/SCHEMATIC_STYLE.md](../docs/schematic_style/SCHEMATIC_STYLE.md)).

**Schematic:** [docs/Pico2W_TestBoard_Schematic.pdf](docs/Pico2W_TestBoard_Schematic.pdf) (2 A3 sheets: Power,
MCU & Sensors). **Status:** see the bottom of this page.

**Layout (user, 1 Dec 2026):** a rectangular main body (100 x 70 mm) with four M3 holes in its corners; **every
component on top, only the 18650 holder on the bottom, on the centre line**; the USB-C with the power switch beside it
on a tab at the left, centred and shaped as the frame's USB tab (+-11.5 mm, 2 mm outer corners, 4 mm fillets into the
body; USB-C and switch at the frame's offsets), and the ESC + motor on an arm at the right, both on the centre line.
143.6 x 70.1 mm overall, 1.6 mm, 4 layers.

**The arm is a copy of the frame's arm**, for a first look at motor-induced resonance: the frame's FL arm outline from
its DXF beyond r = 43.5 mm (where it leaves the centre plate: 15.2 mm wide, 18 mm at the motor, 9 mm round end),
with the body edge standing for the plate edge. The ESC seat (r 38.28 / 55.72, centre 47) and the motor (r 70) keep
the frame's radial positions, so the cantilever (35.5 mm) and the masses on it match the frame at the same 1.6 mm
thickness. The arm meets the body through 4 mm concave fillets on both sides (the radius of the frame's own concave
fillets). Differences: the ESC sits on top (frame: underneath), and the root is the edge of a board clamped by four M3
holes, not the frame's centre plate.

| Side | Carries |
|---|---|
| **Top** | Raspberry Pi Pico 2 W (castellated, the FC footprint) standing with its USB at the bottom edge; BMI088 + BMP581 (FC circuit with the BMP390's drop-in successor, 3V3_SENS filter); BNO086 (PicoBalancer circuit); Crazyflie Flow deck v2 headers P1 / P2 (FC pinout); USB-C + BQ25606 charger; slide switch + TPS22810 Pico switch; TPS61235P 5.1 V boost; Pi Zero 2 W connectors (USB SH-4, 5V1 PH-2); ESC channel: TPS22998 switch -> 5 mOhm Kelvin shunt + MCP6C04-050 -> DYS XSD7A on the arm, 1203 motor on the arm end |
| **Bottom** | 18650 in a Keystone 1042 holder, + contact toward the ESC |

![top](docs/pcb_top.png) ![bottom](docs/pcb_bottom.png)

## Where each circuit comes from

| Block | Source | Copied as | New here |
|---|---|---|---|
| USB-C + BQ25606 charger | frame (`frame_design.py`, `FRAME_PLACE`) | netlist, values, placement and copper areas (translated) | R8 10k in place of the NTC (TH1 DNP: the cell sits in a holder) |
| Pico switch | frame logic rail: SW1 -> R9 -> TPS22810 EN, VOUT -> D2 -> VSYS | netlist, placement (translated) | SW1 at the top edge near the arm (it carries only EN) |
| 5.1 V boost | frame U7 block | netlist, placement, copper areas | - |
| ESC channel | frame motor switch block (TPS22998, CT 0R, ON 100k) and the frame's arm geometry from its DXF (ESC pins at 38.28 / 55.72 mm, motor at 70 mm from the hub, pad order + S - -) | netlist, pad geometry, zone layout | **current sense** (below); the shunt sits between switch and seat, so the switch is 8 mm further in than on the frame. **The ESC sits on top** (frame: under the arm), so the seat's pad positions are mirrored across the arm: the ESC's + / S / - / - pads still meet nets ESC_V / DSHOT1 / GND / GND. Re-check on the real ESC before soldering |
| Pico 2 W + BMI088 + BMP581 (FC: BMP390) + deck headers | FC (`fc_design.py`) | netlist, pin map | GP26 / GP27 used as ADC (see pin map) |
| BNO086 | PicoBalancer (SparkFun BNO086 breakout v10 reference) | netlist (nets renamed IMU2_*) | on SPI1, shared with the Flow deck |
| Pi Zero 2 W links | frame J7 (USB from the Pico's underside TP2 / TP3) and J8 (5V1) | | |
| Cell | PicoBalancer Keystone 1042 footprint | | VBAT / 2 divider to GP26 |

## Power design

```
USB-C J1 -> BQ25606 U1 -> SYS -> SW1 (EN) -> TPS22810 U2 -> D2 -> VSYS -> Pico 2 W (3V3 -> sensors, 3V3_SENS via L2)
                 |
                BAT  <-> 18650 (Keystone 1042, BT1)
                 |-> TPS61235P U7 (EN = BOOST_EN GP22) -> 5V1 -> J2 Pi Zero 2 W
                 |-> TPS22998 U8 (ON = ON1 GP13) -> ESC_SW -> R28 5 mOhm -> ESC_V -> J4 XSD7A + -> motor
```

* **The slide switch enables the Pico and the Pico enables everything else**, as on the frame: SW1 drives the
  TPS22810 EN/UVLO (internal 2.54 / 2.41 V lockout); the boost EN and the ESC switch ON have 100 k pull-downs, so
  with the Pico off the Pi and the motor are off.
* **Charger:** BQ25606, 2.82 A charge (R3 240 R), 3.2 A input limit, VSET open (4.208 V), boost input on BAT
  (<= 20 uF on SYS), all as the frame. The TS pin sees R8 10 k (25 C) instead of the NTC; fit either R8 or TH1.
* **ESC switch limits (TPS22998, SLVSG05A):** 10 A maximum continuous (absolute maximum), RON 7 mOhm max (4 mOhm
  typ), thermal shutdown 150 C typ, RthJA 84 C/W (JEDEC board). **No current limit**: only the thermal shutdown
  protects it. The DYS XSD7A takes 7 A continuous / 9 A burst (10 s): 0.34 W in the switch at 7 A, 0.57 W at 9 A, within
  its rating, so the switch powers the ESC directly, as on the frame. The Molicel P28A cell allows 35 A.
* **ESC current sense (new, user 2026-12-01; measures the ESC + motor only, after the TPS22998):**
  * Parts: shunt **Vishay WSL25125L000FEA18** (5 mOhm 1 % **2 W** 2512, Digi-Key **WSLH-.005TR-ND**; 0.5 W at 10 A =
    25 % of its rating), amplifier **MCP6C04T-050E/CHY** (Digi-Key **MCP6C04T-050E/CHYTR-ND**). Datasheets in `Materials/`.
* **Barometer: BMP581** (user 2 Dec) instead of the FC's BMP390: same LGA-10 package and pinout (drop-in), < 0.1 Pa RMS
  noise vs 0.9 Pa, footprint `KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581` (datasheet land pattern, pads +25 um). Firmware:
  I2C address 0x47 (SDO high), chip ID 0x50, BMP5 register map; INT unused (set INT_CONFIG push-pull, enabled). Digi-Key
  **828-BMP581CT-ND**, order 5. C29 = Murata GRM188R72A472KA01D (4.7 nF 100 V, Digi-Key **490-10739-1-ND**).
  * The WSL is two-terminal: **Kelvin by layout**. Its footprint (`KD_Power:R_Shunt_Vishay_WSL2512_6332Metric_T1.19mm_Kelvin`,
    land pattern from the datasheet: pads 2.11 x 3.68 mm, 3.18 mm gap) adds sense pads at the inner pad edges as a net
    tie, so the sense lines are their own nets (ISNS_P / ISNS_N) and run as a pair straight to VIP / VIM. No vias under
    the shunt (its metal element is bare underneath). the MCP6C04 used in
  [TALs-Education BuckConverter_Pico v8](https://github.com/TALs-Education/HomeExperiments/tree/main/BuckConverter/PicoController),
  adapted to 10 A. Datasheet: Microchip DS20006179A (supplied by the user; pinout 1 VOUT, 2 VSS, 3 VIP, 4 VIM, 5 VREF,
  6 VDD, the same as the TALs schematic).
  * Gain 50 (-050), shunt 5 mOhm (Vishay WSL2512...18, 2 W): 0.25 V/A at GP27; 10 A = 2.50 V, full scale
    (VOH = VDD - 0.13 V) 12.7 A; 0.5 W in the shunt at 10 A.
  * **Shunt after the switch**, not on BAT: VIP draws 175 uA bias whenever it sees voltage, so on BAT it would drain
    the cell even with the board off. After the switch, VIP sits at 0 V while the ESC is off.
  * VIP common-mode range: 3.0 V rising / 2.8 V falling worst case (typ 2.4 / 2.15 V): the reading is valid while the
    cell is above ~2.8 V, which covers the useful 1S range.
  * VREF = VSS = GND, VIP bypass 10 nF, VDD bypass 100 nF (datasheet 5.1.3 - 5.1.5), output 1 k + 4.7 nF (TALs).
  * Layout: the shunt sits on the ESC seat pad 1's row (straight 10 A run from the switch through the shunt to the
    seat); the MCP6C04 sits beside it with the Kelvin pair running straight to VIP / VIM.
* **Cell voltage:** VBAT / 2 (100 k / 100 k + 100 nF) on GP26; it draws 21 uA from the cell all the time.

## Pin map (Pico 2 W)

Identical to the FC (`Drone_1S_Pico2W/tools/fc_design.py`) wherever the FC uses a pin, so FC firmware runs unchanged.

| GP | Net | | GP | Net |
|---|---|---|---|---|
| 0 | IMU2_RST (BNO086) | | 14 | IMU2_INT (BNO086) |
| 1 | CHG_PG (FC: GP27) | | 15 | IMU2_CS (BNO086) |
| 2 | IMU2_WAKE (BNO086) | | 16-18 | spare (FC DSHOT4-2) |
| 3 | IMU_INT_GYR | | 19 | DSHOT1 (100 R) |
| 4-7 | SPI0 MISO, CS_ACC, SCK, MOSI (BMI088) | | 20 / 21 | I2C0 SDA / SCL (BMP581 0x47, deck VL53L1X) |
| 8 | IMU_INT_ACC | | 22 | BOOST_EN |
| 9 | FLOW_CS (FC: GP26) | | 26 | VBAT_SENSE (ADC0, new) |
| 10-12 | SPI1 SCK, MOSI, MISO (deck PMW3901 + BNO086) | | 27 | ESC_ISENSE (ADC1, new) |
| 13 | ON1 (TPS22998) | | 28 | IMU_CS_GYR |

## PCB (4 layers, as the frame)

| Layer | Use |
|---|---|
| L1 F.Cu | all parts, signals, GND pour, solid power zones: charger (SW_CHG, SYS, BAT, PMID, VBUS - the frame's areas), boost (SW_BST, 5V1), ESC (BAT at the TPS22998 VIN with a via field to the BAT plane, ESC_SW, ESC_V) |
| L2 In1 | GND plane |
| L3 In2 | BAT plane |
| L4 B.Cu | the 18650 holder, GND pour |

* **The frame's blocks, mirrored to the top.** The frame's charger, Pico-switch and boost blocks are bottom-side
  layouts. Mirroring a bottom layout across a horizontal line gives a valid top-side layout with the same pad geometry,
  so `gen_pcb.py` copies them as (x + dx, dy - y), finds each part's top rotation by matching its pads, and mirrors
  their copper areas the same way. The ESC block is mirrored in the same way.
* The ESC path is the frame's: cell + contact -> BAT plane -> via field -> BAT zone at the TPS22998 -> ESC zones -> seat
  pad 1; return through the seat's GND pins into the GND plane and pours. Holder contacts and seat GND pins connect
  solid (no thermal spokes).
* The holder's locating pegs pass through the board: the holder sits on the centre line, 2 mm toward the USB end, so
  the three peg holes land between parts (one between the Pico's pin rows) and the frame's D+/D- crossover (B.Cu)
  stays clear of its - contact. The charger's BAT zone reaches the BAT plane through two vias at C5 (beside the -
  contact): enough for the 2.82 A charge current, but no margin; add vias there if the copper is reworked.
* The Pico 2 W antenna end has a copper keep-out on every layer.
* The stock GCT USB4105 land pattern breaks the 0.26 mm hole-clearance rule at its own pegs; it is the frame's J10 part,
  approved there as a rule exception (`Pico2W_TestBoard.kicad_dru`, scoped to J1).

## Design review of 30 Nov 2026: what applies here

From [../DESIGN_REVIEW_2026-11-30.md](../DESIGN_REVIEW_2026-11-30.md) (decision numbers from its section 5):

| Review item | This board |
|---|---|
| 1 RP2350-E9 vs 100 k pull-downs | R24 (BOOST_EN) and R27 (ON1) stay 100 k, as on the frame. **Firmware:** drive ON1 / BOOST_EN as outputs (low = off), never as inputs with IE set; read CHIP_ID.REVISION at boot (A2 = affected). **Bring-up:** measure both lines through a watchdog reset with the motor enabled; if an A2 part holds them high, fit 4.7 k on the same pads |
| 2 USB4105 hole clearance | approved land pattern; rule exception scoped to J1 (`Pico2W_TestBoard.kicad_dru`) |
| 3 2.82 A charge into one cell | kept (Molicel P28A: 2.8 A standard, 6 A max) |
| 4 / 21 Samtec TMM SMD pads on P1 / P2 | same footprint (approved). **Assembly:** keep the posts full length (3.20 mm) until a Flow deck is actually used |
| 5 Pico switch on SYS, not BAT | done: TPS22810 VIN = SYS (as the frame); boost and ESC on BAT |
| 16 BMI088: 100 nF per supply pin | done: C30 at VDDIO added to the FC circuit (C12 at VDD) |
| 18 / 22 TOP / BOTTOM labels | done: board name with TOP / BOTTOM on both sides; Flow deck front arrow |
| 19 power pins on connectors | done: P1 3V3 (1) / GND (10), P2 VSYS (9); J2 5V1 / GND, J3 GND D- D+ GND |
| 23 cell - tab via count | done, both contacts: B.Cu islands with 30 GND vias (-) and 64 BAT vias (+) |
| 24 PH-2 rated 2 A vs boost limit 2.44 A | J2 as on the frame; **prefer soldering the Pi's power wires straight to J2's pads** |
| 28 ESC pad order (verified on the frame, ESC below) | the ESC sits on top here, seat mirrored: **re-check + S - - on the real ESC before soldering** |
| PRPC header drawing (section 11) | ESC seat holes 1.0 mm / pads 1.7 mm = the recommended layout; the + post carries the ESC current soldered at both ends (< 1 mOhm) |
| Clean-up (dangling vias) | checked after routing (DRC) |

## Status (1 Dec 2026): placement reworked (120 x 70 mm body), re-route needed

* Schematic: NETLIST OK, ERC 0 errors (1 accepted warning). Pre-route DRC 0 errors.
* Main body extended to 120 x 70 mm (163.6 x 70.1 mm with the USB tab and the motor arm), parts pushed outwards, the
  holder's BAT / GND via islands trimmed until no part sits over them (BAT 110 vias, GND 77). The + island is also
  solid F.Cu BAT copper joined to the TPS22998 VIN zone, so the ESC is fed from the cell contact on the top layer (the
  BAT plane in parallel; the island's 1 mm via grid runs up to U8, no separate VIN via field); R27 (ON pull-down) moved in line with U8 pin 10, beyond R26.
* USB / charger area (1 Dec): J1 and SW1 stay on the tab (CC resistors R1 / R2 beside J1); the charger core (BQ25606,
  L1, its capacitors and the frame's copper areas) moved down into the clear lower-left area with its resistors and
  LED spread out; a solid F.Cu **GND path** runs from J1's GND pins / shield straight to the GND island (also F.Cu),
  so signals from J1 cross it on B.Cu. GND island 121 vias. The cell NTC **TH1 is fitted** (R8 DNP), at the holder's
  edge beside the cell. VBUS is routed 1.0 mm (3.2 A).
* **Placement finished (1 Dec) against the layout rules** (AGENTS.md 5b, `tools/layout_check.py --opt`): every
  fine-pitch IC (U1, U4, U5, U6, U7, U8) has its decoupling caps at the pins, each side in one row / column with the
  caps' orientation and the resistors aligned after them (0 alignment issues); courtyard gaps >= 0.5 mm everywhere,
  1.0 mm where nothing constrains them, no unrelated part within 2 mm of a fine-pitch IC; `flip180: none`; no via under
  a part. BNO086 crystal moved beside its XIN / XOUT pins with the load caps in line. The ESC current-sense RC (R29 / C29) sits at
  the Pico ADC pin (GP27, pin 32), on the pin's line (routing guideline rule 19), and the VBAT / 2 filter cap C11
  at GP26 (pin 31) in the same column (R15 / R16 stay at the battery end); the Pico
  switch (TPS22810 block) moved to the bottom edge between the charger and the Pico, one line ending at Pico pin 39
  (VSYS): air wires 1903 -> 1821 mm; sensors at their buses: BMI088 centred on its SPI0 pins, BNO086 beside its SPI1
  pins on the bus's way to the deck header, BMP581 and the I2C pull-ups at the I2C pins (Pico left edge): 1785 mm; Pi connectors J3 (USB) / J2 (5V1) at the bottom
  edge next to the Pico's USB end, 5V1 from the boost on B.Cu (1.0 mm, 3 vias); flow-deck headers at the bottom edge;
  antenna keep-out 2.5 mm longer toward the top; board title mid-top: 1692 mm; assembly drawings:
  [values / names](docs/Pico2W_TestBoard_assembly_values.pdf) and [reference designators](docs/Pico2W_TestBoard_assembly_refs.pdf)
  at the same spots (`tools/export_assembly.sh`; hand assembly by default, `TB_ASSEMBLY=machine` puts the designators on
  the silkscreen); rules in [docs/placement_guidelines](../docs/placement_guidelines/PLACEMENT_GUIDELINES.md); C6 stays on U1's REGN pin line. Frame-block parts have absolute
  positions (`PART_SET`); their copper areas follow through same-net bridge zones (`zone_bridges()`). Pour preview
  without routes: DRC 0 ([docs/layout_zones_preview.png](docs/layout_zones_preview.png), power zones only).
* Routing: the old routes (`tools/routes.json`, 40 of 63 nets) no longer match the placement: full re-route.
  ```sh
  cd tools
  bash k10.sh python3 gen_pcb.py geom && bash k10.sh python3 layout_check.py --opt && bash render_place.sh 200
  ROUTER_PASSES=2 nohup python3 -u router.py tb > ../build/router.log &            # detached
  cp ../build/tb_routes.json routes.json && bash k10.sh python3 gen_pcb.py finish   # pours, DRC
  ```
  Raise VBUS to 1.0 mm where it is a track (routing guideline).

## Regenerate

```sh
cd tools
python3 tb_design.py                         # parts / nets sanity check
python3 gen_libs.py                          # shared KD_* libraries + lib tables
python3 gen_schematic.py && bash check_sch.sh     # schematic -> KiCad 10 netlist == tb_design (NETLIST OK), ERC, PDF
bash k10.sh python3 gen_pcb.py place         # placement + silkscreen, DRC
bash k10.sh python3 gen_pcb.py geom          # + power copper -> build/tb_geometry.json
bash k10.sh python3 layout_check.py --opt    # air wires, 180° flips, vias under parts (AGENTS.md 5b)
bash export_assembly.sh                      # assembly PDFs: values / names and reference designators
python3 router.py tb && cp ../build/tb_routes.json routes.json   # router (minutes; output frozen in routes.json)
bash k10.sh python3 gen_pcb.py finish        # routes + planes / pours, DRC
```

KiCad 10 in the cloud container: `sudo bash ../tools/setup_kicad10.sh` (see ../AGENTS.md section 4).
