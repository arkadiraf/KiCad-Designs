# Schematic style guide (SparkFun-style)

How schematics in this repository should look and be organised. The style follows SparkFun's open hardware:
one framed **block per function**, a **power path that reads left to right**, **wires inside a block, labels between
blocks**, and rails drawn as power symbols. This guide covers what they do (with the evidence), the rules we
take from it, and how `gen_schematic.py` should produce it.

Sections: 1 Sources · 2 Block split · 3 Power path · 4 Netting · 5 Part annotation · 6 Text, grid, sheets ·
7 How this maps to our generators · 8 Review checklist

---

## 1. Sources studied

| Design | Tool | What it shows | Reference image |
|---|---|---|---|
| **SparkFun Thing Plus ESP32-S3** v10 (2023, N. Seidle) | KiCad 7/8, `.kicad_sch` analysed directly | 2 sheets, 8 blocks, 78 global labels, 0 local labels | [sheet 1](sparkfun_reference/ThingPlus_ESP32-S3_sheet1.png), [sheet 2](sparkfun_reference/ThingPlus_ESP32-S3_sheet2_peripherals.png), [USB + regulation](sparkfun_reference/ThingPlus_ESP32-S3_usb_and_regulation.png), [MCU labels](sparkfun_reference/ThingPlus_ESP32-S3_mcu_labels.png), [PDF](sparkfun_reference/SparkFun_Thing_Plus_ESP32-S3.pdf) |
| SparkFun Thing Plus ESP32-C6 v10 (2023) | EAGLE 9.6 | 1 sheet, 14 blocks; PMOS ideal-diode power path | [sheet](sparkfun_reference/ThingPlus_ESP32-C6_sheet.png), [power input](sparkfun_reference/ThingPlus_ESP32-C6_power_input.png) |
| SparkFun Thing Plus RP2350 v10 (2024) | EAGLE 9.6 | 1 sheet, 15 blocks; LM66200 power mux | [sheet](sparkfun_reference/ThingPlus_RP2350_sheet.png), [power input](sparkfun_reference/ThingPlus_RP2350_power_input.png) |
| **SparkFun IoT RedBoard RP2350** v10 (2025, A. Brudner; repo Jun 2026) | KiCad 10 | hierarchical: top sheet (connectors, USB-C / barrel / LiPo inputs, Qwiic, HSTX) + Power, Core, Peripherals sub-sheets with pins and buses | [top](sparkfun_reference/redboard_sch-1.png), [core](sparkfun_reference/redboard_sch-2.png), [power](sparkfun_reference/redboard_sch-3.png), [peripherals](sparkfun_reference/redboard_sch-4.png) |
| **SparkFun XRP Controller** v20 (2024, D. Wade; repo Jun 2026) | KiCad 10 | 5 sheets (top, connectors, core, peripherals, power); the power sheet carries a **Power Rails table** and a power-path diagram | [power](sparkfun_reference/xrp_sch-3.png), all `xrp_sch-*.png` |

Second study (2 Dec 2026, KiCad 10 renders and layouts: [sparkfun_reference/README.md](sparkfun_reference/README.md)):
`SparkFun_IoT_RedBoard-RP2350`, `SparkFun_XRP_Controller`, `SparkFun_Thing_Plus_ESP32-S3`. Sources of the first:
`github.com/sparkfun/SparkFun_Thing_Plus_ESP32-S3` (`Hardware/*.kicad_sch`,
`docs/assets/board_files/*.pdf`), `SparkFun_Thing_Plus_ESP32_C6`, `SparkFun_Thing_Plus_RP2350`.
The images are SparkFun hardware, © SparkFun Electronics, licensed **CC BY-SA 4.0**, and stored here only as
reference.

The patterns below hold for all three designs, whether drawn in EAGLE or KiCad, so they are a house style
rather than one engineer's habit. Measured from the ESP32-S3 KiCad source:

| Measured | Value |
|---|---|
| Net labels | 78 **global labels**, all `shape input`; **0 local labels**, 0 hierarchical labels |
| Rails | power symbols only: `GND` (36), `3.3V` (8), `3.3V_P` (10), `VUSB` (7), `VBATT` (6), `VIN` (4) |
| Block frames | dashed `polyline`s, default width, drawn edge to edge across the sheet (6 on sheet 1, 9 on sheet 2) |
| Block titles | `text`, **3 mm** font; notes **1.27 mm** |
| Hierarchy | root sheet (US Letter) + one `Peripherals` sheet (A4) shown as a small sheet symbol **with no sheet pins**. Everything connects through global labels and power symbols |
| Wiring | 244 wires and 28 junctions in total. Parts inside a block are wired to each other |

---

## 2. Block split: one function per framed cell

**What SparkFun does**

* The sheet is divided by dashed lines into a grid of cells. Each cell has a title at the top and holds
  **one function**: a chip together with all its support parts (decoupling, pull-ups, programming resistors,
  status LED, connector).
* Typical blocks on the ESP32-S3 board: *USB OTG*, *Voltage Regulation*, *ESP32-S3*, *Thing Plus Board Outline*
  (sheet 1); *Peripheral Power Control*, *microSD*, *Fuel Gauge*, *Qwiic* (untitled), *RGB LED*, *LiPo Charger*
  (sheet 2). The EAGLE boards break it down further: *USB-C Connector*, *Power Input and Voltage Regulator*,
  *Battery Charger*, *Battery Fuel Gauge*, *16MB Flash*, *8MB PSRAM*, *Radio Module*, *µSD Card Socket*,
  *Qwiic Connector*, *I2C Pullups*, *Peripheral Power Control*, *Debug Header*, *LEDs*, *Buttons*,
  *Thing Plus Pinout*.
* A block holds several parts when they serve one function: the USB block has the receptacle, its CC
  resistors and the ESD array. Tiny functions get their own small cell (*Buttons*, *Power LED*, *I2C Pullups*).
* The **MCU gets the largest cell**. Its boot and reset circuit, boot-pin notes and bulk decoupling sit
  inside that cell, next to the chip.
* A **board pinout block** (*Thing Plus Board Outline / Pinout*) draws the board's edge connector as one
  logical symbol, with every pin labelled. It shows the board's external interface in one place.
* Cell size follows content: the MCU cell spans two columns, small functions share a column.
* Order on the sheet: **connector and power input at top left → regulation → charger and battery** along the
  top row; the MCU in the middle; peripherals around it; the board pinout and title block at the right or bottom
  right. Signal and power flow left to right, top to bottom.

**Rules for our boards**

1. Split the design into functional blocks before placing anything. A block is **one IC or connector plus
   everything that exists only to serve it**. Name each block in plain words (`USB-C Input`,
   `Charger BQ25606`, `5V Boost`, `Motor Driver A`, `IMU`, `Pico 2 W`, `Headers`).
2. Draw the block grid with **dashed lines edge to edge** across the drawing area (not separate boxed
   rectangles). Title each cell in 3 mm text, centred at the top of the cell.
3. Every part belongs to exactly one block. Decoupling capacitors belong to the block of the pin they decouple.
   Never collect them in a separate "decoupling" block on the far side of the sheet. The exception, as on the
   RP2350 board, is a long row of identical decoupling capacitors for a large MCU: put it in a row under the MCU,
   **inside the MCU block**.
   **A small IC is drawn together with its decoupling caps** (our rule, 2 Dec 2026): each cap stands next to the
   supply pin it serves, its top is wired into the IC's supply wire under the one rail symbol, and its bottom gets
   its own GND symbol right below it (section 3.2). SparkFun's LSM6DSOX block keeps the two 0.1 µF caps loose with
   their own 3.3V and GND symbols; we wire them so the drawing shows which pin each cap belongs to.
4. A function that repeats (two motor drivers, two ESC ports) gets one block per instance, drawn identically
   and placed side by side.
5. Always include a **board interface block**: every external connector, header or module socket, drawn with
   its pins in physical order and a label on each pin.
6. Put block-specific notes **inside the block, under the circuit** (see section 5).
7. Use one sheet while the design fits on A3 or smaller. Beyond that, split by role (`Power`, `MCU + IO`,
   `Peripherals`) and connect sheets with global labels and power symbols. Do not use hierarchical sheet pins.

---

## 3. Power path representation

**What SparkFun does** (see the [ESP32-S3](sparkfun_reference/ThingPlus_ESP32-S3_usb_and_regulation.png),
[ESP32-C6](sparkfun_reference/ThingPlus_ESP32-C6_power_input.png) and
[RP2350](sparkfun_reference/ThingPlus_RP2350_power_input.png) crops)

* The power path has **its own block** (*Voltage Regulation*, *3V3 Regulator*, *Power Input and Voltage
  Regulator*), separate from the USB connector and the charger.
* **Every rail has a name and appears only as a power symbol** (arrow up), never as a wire running between
  blocks: `VUSB` / `V_USB` (USB 5 V after the connector), `VBATT` / `V_BATT` (battery), `VIN` (OR'd system
  input), `3.3V` (main rail), `3.3V_P` / `3.3V_SW` (switched peripheral rail), `VOUT`.
* Inside the power block, power **flows left to right**:
  1. **Sources** enter at the left or top as rail symbols (`VUSB`, `VBATT`).
  2. The **OR-ing element** is drawn in full: two Schottky diodes into `VIN` (ESP32-S3), a P-MOSFET ideal diode
     plus a Schottky (ESP32-C6), or an LM66200 power mux (RP2350).
  3. The OR'd node gets its own rail name (`VIN`), shown with a rail symbol so the board pinout block and
     other blocks can use it.
  4. An optional **cut-jumper or measurement jumper** in series (`MEAS`: "Cut MEAS jumper to measure total
     board current consumption").
  5. **Regulator**: input capacitor to the left of `IN`, `EN` pulled up to the input through a resistor
     (100 k / 1 M), and an `EN` global label so the board pinout block can reach it.
  6. **Output**: the `3.3V` rail symbol right above the output node at the right, then the output capacitors.
* **Ratings are printed next to every power-path part**: diodes `BAT60A / 0.28V / 10V / 3A`, MOSFETs
  `20V/4.2A/52mΩ/1.4W`, capacitors `2.2uF / 10V / 10%`, and the regulator's limits as a note:
  "Vin Max: 5.5V, Iout Max: 600mA".
* **Capacitors stand vertically, rail on top, a GND symbol below.** Each capacitor has its own GND symbol;
  there are no GND bus wires.
* **GND is a down-pointing GND symbol at every ground pin or pin group.** Ground pins of one part on the same
  side share one symbol through a short wire; there are no GND wires between parts (section 3.2).
* **Switched rails get their own block** (*Peripheral Power Control*): a second LDO or a P-MOSFET switch, its
  control label (`ESP45/Q_EN`, `PERIPH_PWR`), a default-state pull resistor and jumper, and a note on the
  default behaviour ("Default: Peripheral Power is on. If LP_CTL jumper is cut and ESP32 goes to sleep,
  Peripheral Power is turned off."). Loads on the switched rail use the `3.3V_P` symbol, so each load's
  supply is obvious at a glance.
* The **charger** is its own block: `VUSB` in, `VBATT` out, the battery connector next to it, the charge-current
  formula as a note ("I_CHG = 1000 / R_PROG, R_PROG = 2k → 500 mA"), and the charge LED with its cut jumper.
* Status and power LEDs sit with their rail or function and have a cut jumper ("Cut PWR jumper to remove power
  LED").

**Rules for our boards**

1. Give each rail a short, unique name that says what it is: `VUSB`, `VBAT`, `VSYS`, `5V`, `3V3`, `3V3_P`,
   `VMOT`. Use these names unchanged in `design.py`, on the schematic, on the PCB and on the silkscreen. A
   rail that can be switched off gets its own name. Never reuse the parent rail's name for it.
2. Draw **one power-path block** that runs left to right: sources → protection / OR-ing → system rail →
   regulators / converters → output rails. Each converter can be its own block when it has many parts
   (inductor, feedback divider, compensation). The block chain must still read left to right.
3. Rails appear **only as power symbols**: an up arrow for positive rails, a down GND symbol for ground, placed
   above the part for supplies and below it for ground, always on a short vertical wire (section 3.2). Never draw
   a rail as a long wire across the sheet or out of a block.
4. Draw protection and OR-ing in full: reverse-polarity FET, ideal diode, Schottky OR, load switch, fuse,
   measurement jumper. Put the **rating on the sheet next to each part** (V / I / Rds(on) / Vf), and the
   converter's limits and set-point formula as a note in the block ("VOUT = 0.6 V × (1 + R1/R2) = 5.1 V",
   "ILIM = 2 A").
5. Capacitors stand vertically between the rail and their own GND symbol. Input capacitors go to the left of
   the converter, output capacitors to its right.
6. Each regulator `EN` / `PG` / `nFAULT` gets a pull resistor in the power block and a global label, so the MCU
   block can drive or read it by name.
7. Keep `PWR_FLAG`s, which KiCad ERC needs, on the source rails (`VUSB`, `VBAT`, `GND`) next to their
   connectors. Do not group them in a corner.

---

### 3.1 Power Rails table and power-path diagram (from the XRP Controller, 2 Dec 2026)

**What SparkFun does:** the power sheet ends with a **Power Rails** block: a table with one row per rail (rail name,
source, usage, voltage, max total current, and whether it matches the MCU module's own rail) and beside it a small
block diagram of the power path (sources -> ideal diodes / switch -> regulators -> rails), labelled "provided as a
high-level reference for the power rails of this board".

**Rules for our boards**

5. Every board with more than two rails has a **Power Rails** block on its power sheet: table columns *Rail ·
   Source · Usage · Voltage · Max current* (from the current notes in `design.py`, AGENTS.md / ROUTING_GUIDELINES 1.1),
   plus a one-line-per-stage power-path diagram (boxes and arrows, rail names on the arrows) in the same block.
6. Converters show their limits as visible fields under the part (`Imax 3.5A`, `Vin 32V`, `VMax 5.5V`) and their
   set-point maths as a note beside it (`Output voltage: 0.8 * (180 + 33) / 33 = 5.16V`).

### 3.2 Power and ground symbols: orientation and wiring (from the RedBoard RP2350 and XRP Controller, 2 Dec 2026)

**What SparkFun does** (every power symbol in both KiCad 8 projects was checked: 315 symbols, 169 GND and 146 supply;
crops in [sparkfun_reference](sparkfun_reference/): `power_symbols_decoupling_row.png`,
`power_symbols_rp2350_supply.png`, `power_symbols_buck.png`)

* **Power symbols are never rotated.** GND always points down; every supply arrow (`3.3V`, `1.1V`, `5V`, `VIN`,
  `VBATT`, `VUSB`, `3.3V_P`) always points up. Not one of the 315 is turned sideways or upside down.
* **The wire into a symbol is always vertical**: all 169 GND symbols are fed from above and all 146 supply arrows
  from below. No symbol sits directly on a pin. The wire is short: median 2.54 mm, often 1.27 mm.
* **Capacitors** stand upright: rail arrow on top, cap, and its own GND symbol directly below on a short wire. A
  decoupling row is a line of these.
* **Same-rail pins on one side of an IC are wired together** with a vertical wire and junction dots, fed from one
  symbol: `3.3V` into IOVDD / QSPI_IOVDD / USB_OTP_VDD on the RP2350; LSM6DSOX VDD + VDDIO; the buck's GND pins
  into one GND below.
* **A horizontal pin** gets a stub out, then the wire turns up (supply) or down (GND) to the symbol.
* **Dense headers** (XRP expansion headers, 20 pins with GND on pins 3, 8, 13, 18): the GND pins on one side are
  joined by **one vertical wire running alongside the pins**, crossing the signal stubs that lead to the labels
  (crossings without dots), down to a single GND symbol under the connector. Supply pins of a header take their
  arrow above the connector, with the wire routed up from the pin.
* An input rail arrow can sit on a horizontal rail wire over several caps (DRV8411A `VIN` over C32-C34), with a
  junction where the wire meets the pin.

**Rules for our boards**

1. **Never rotate a power symbol.** GND points down, supply arrows point up, on every sheet. If a pin points the
   wrong way, route the wire around to a spot where the symbol fits upright; do not flip the symbol.
2. The **last run into a symbol is a vertical wire of 2.54 mm** (1.27 mm where space is tight): from above for GND,
   from below for supplies. A symbol never sits directly on a pin.
3. **Group same-rail pins on one side of a part**: wire them together (a short vertical bus with junction dots) and
   give the group one symbol. Do not join pins on different sides of the part, and do not join pins when the wire
   would have to detour around labels; those get their own symbols.
4. **Small ICs with their caps** (section 2, rule 3): the decoupling cap stands beside the supply pin group, its top
   wired into the group under the one supply arrow, its own GND symbol directly below it.
5. A rail wire may cross signal stubs (the header bus), but avoid crossing another rail's wire. Turn or mirror the
   part instead (the Pico power switch SW1 is mirrored so SYS is on top and GND below).
6. `PWR_FLAG`s stand upright beside an upright rail arrow, joined by a U-shaped wire under both; never an upside-down
   arrow under the flag.
7. Keep power symbols clear of field text, notes, no-connect marks and the line in front of a signal pin, where
   the signal's wire or label will go.

## 4. Netting: wires inside a block, labels between blocks

**What SparkFun does**

* **Inside a block, parts are wired.** USB receptacle → ESD array → D+/D− labels, CC pins → 5.1 k resistors →
  GND, regulator → capacitors: all drawn as real wires with junction dots.
* **Between blocks, signals use global labels only** (all `shape input`, a flag shape), never wires crossing
  a dashed line. The same label name appears in each block that uses the net, on every sheet.
* **At the MCU, every used GPIO pin gets a short stub and a label, even when the net only goes to the board
  edge.** Labels are aligned in one column off the pin ends.
* **MCU nets are named after the MCU pin and its role**: `ESP<n>/<FUNCTION>`, e.g. `ESP8/SDA`, `ESP9/SCL`,
  `ESP11/PICO`, `ESP43/TXO`, `ESP45/Q_EN`, `ESP48/SDIO_~{DET}`. A pin with no fixed role keeps just the pin name
  (`ESP1`, `ESP21`). Any label, anywhere on the sheet, therefore tells you which MCU pin it is and what it does.
  The RP2350 board uses the same idea with role names (`WL_GPIO2`, `PSRAM_CS`).
* **Active-low signals have an overbar**: `ESP~{RST}`, `ESP35/~{ALRT}`, `~{ON}`.
* **Unused MCU pins** are left open. Pins that must never be used are typed `no_connect` in the library symbol,
  so they draw an `×`, and a note gives the reason (IO26: "connects to the embedded PSRAM on -N4R2 modules").
  Plain spare pins (IO36, IO37) get no marker at all; the sheet itself contains no placed no-connect flags.
* **Rails and GND are never labels**: they are always power symbols (section 3).
* **The board pinout block repeats the MCU labels** on the edge-connector pins (`ESP8/SDA` on `SDA`). This is
  how the reader traces a header pin to the MCU.
* **Peripheral blocks use the same full label** at the peripheral pin (`ESP33/SDIO3` at the microSD DAT3 pin).
* **Short pin stubs**: pin → 1–2 grid units of wire → label. Pull-ups hang from their rail symbol and join the
  signal wire with a junction (I²C pull-ups, microSD pull-ups).

**Rules for our boards**

1. **Classify every net in `design.py`** and draw it accordingly:

   | Net class | Test | How it's drawn |
   |---|---|---|
   | Rail | net is in `RAILS` (incl. GND) | power symbol at each pin node, never a label or a long wire |
   | Local | all pins in one block | **wires**, with junction dots at T-joints; no label |
   | Inter-block | pins in two or more blocks | wires within each block, ending in a **global label** (`shape input`), one per block that uses the net |
   | MCU / module pin | net touches the MCU or module | stub + global label at the MCU pin, even if it only goes to a header |

2. **Name nets after the MCU pin and the role**: `GP<n>_<ROLE>` for Pico boards (`GP4_SDA`, `GP5_SCL`,
   `GP0_TX`, `GP16_MOT_A_IN1`). Use `/` only if every tool in the pipeline accepts it (KiCad stores it as
   `{slash}`; the PCB, BOM and firmware checkers must handle that). The `_` form is the safe default. Nets
   that don't touch the MCU use role names (`USB_DP`, `CHG_STAT`, `BOOST_EN`).
3. Use overbar syntax for active-low nets in labels (`~{RST}`, `~{CHG}`, `~{FAULT}`). The net name in
   `design.py` uses an `N` prefix or `_N` suffix (`nFAULT`); the generator converts it.
4. Mark every unconnected IC pin with a placed no-connect `×` (stricter than SparkFun, so ERC stays clean),
   and add a note where the reason isn't obvious.
5. Keep stubs short (2.54 mm) and labels in a straight column alongside the pins. Labels point away from the
   part.
6. Never route a wire across a block boundary. If a wire wants to cross, the net is inter-block and gets labels.

---

## 5. Part annotation

**What SparkFun does**

* **Visible fields per part type** (KiCad source):
  * resistors: reference + value (`R13 / 100k`);
  * capacitors: reference + value + **Voltage** + **Tolerance** (`C10 / 2.2uF / 10V / 10%`), each on its own
    line. The extra fields render in the field colour (purple), so ratings stand out;
  * diodes: part + Vf + Vr + If (`BAT60A / 0.28V / 10V / 3A`);
  * LEDs: colour (`Red`, `Green`, `Yellow`);
  * ICs: reference + part number above the body, ordering code under it where it matters
    (`ESP32-S3-MINI-1-N4R2 (4MB Flash / 2MB PSRAM)`);
  * buttons and switches: footprint description (`SMD_4.6x2.8mm_h2.5mm`).
* **Hidden fields** carry the BOM data: `Footprint`, `Datasheet` (URL), `Description`, `PROD_ID` (SparkFun stock
  ID), regulator `VMax` / `Imax` / `Iq`.
* **"Atomic" library parts**: the symbol name says value, package, voltage and tolerance
  (`SparkFun-Capacitor:2.2uF_0402_10V_10%`, `SparkFun-Resistor:10k_0402`), so a part can't be picked without
  its rating.
* **Notes at 1.27 mm, inside the block**, of these kinds:
  * jumper behaviour: "Cut SHLD jumper to disconnect USB shield", "Cut I2C jumper to remove pull-up resistors";
  * formulas and set-points: "I_CHG = 1000 / R_PROG", "R_PROG = 2k : I_CHG = 500mA";
  * addresses: "7-bit I2C Address: 0x36";
  * pin cautions: "Use boot control pins with caution: 0, 3, 45, 46", "IO45: Pull-down at boot";
  * layout data: USB differential-pair impedance calculation (stack-up, Er, trace width and spacing);
  * warnings: "Do not set SP3 pins high while the µSD card is unpowered".
* **Solder jumpers are drawn on the schematic** (`SolderJumper_2_Bridged`), with their default state and a
  note on cutting them.

**Rules for our boards**

1. The generator gives each part type its visible fields from the BOM in `design.py`:
   resistors `value`; capacitors `value / voltage / tolerance`; diodes and FETs their key ratings; LEDs their
   colour; ICs the part number. Datasheet URL, footprint, MPN and supplier PN are hidden fields.
2. A `Voltage` field is required for every capacitor and checked by `check_bom.py`. Rail voltage × 1.5 (×2
   for ceramics on a 5 V rail or higher) is the minimum rating.
3. Every jumper, DNP option and footprint alternative (diode vs 0 Ω on the same pads, AGENTS.md §1.4) is drawn
   with its default state and a one-line note in its block.
4. Every block with a formula-set value (charge current, output voltage, current limit, LED current, I²C
   address) states the formula and the result in a note.

---

## 6. Text, grid and sheet

| Item | Convention |
|---|---|
| Grid | 1.27 mm (50 mil); symbol origins and wire ends on grid |
| Block titles | 3 mm text, centred at the top of the cell |
| Notes, fields, labels | 1.27 mm |
| Block dividers | dashed `polyline`, default width, edge to edge |
| Sheet | smallest of A4 / A3 / US Letter that holds the blocks without crowding; landscape |
| Title block | title, date, revision (`v10` style, ours `V01`), designer / "Generated by …" comment |
| Junctions | dot at every T-joint; no 4-way crossings |
| Hierarchy (larger boards) | a **top sheet** with the board's connectors / inputs and one hierarchical sheet symbol per sub-sheet (Power, Core, Peripherals, Connectors); sheet pins and **buses** (`{I2C0}`, `{SPI0}`, `A[0..5]`) carry the signals between them, as on the RedBoard RP2350. One flat sheet (or root + one pin-less sheet, section 1) while a board fits on two sheets |
| Decoupling caps | the IC's bulk caps beside its supply pins; the row of 100 nF pin caps along the bottom of the IC's block, each with its rail symbol and GND (RedBoard core sheet) |
| Logos | SparkFun puts its logo, OSHW and Qwiic logos and ordering notes in the bottom-right corner. **Don't copy their branding**: we borrow the layout style only. Use our own title block. |

---

## 7. How this maps to our generators

**Reference implementation: [Pico2W_TestBoard/tools/gen_schematic.py](../../Pico2W_TestBoard/tools/gen_schematic.py)**
(first board in this style, 1 Dec 2026). The netlist stays in `tb_design.py`; only the block cells and part positions
live in `sch_layout.py`. Everything else (wires, labels, power symbols, junctions, no-connects, fields) is derived from
the netlist, and `check_netlist.py` proves KiCad's netlist equals the design. Result: 85 parts on two A3 sheets, 525
wires, 64 global labels, **0 local-label fallbacks, 0 rotated power symbols**, NETLIST OK, ERC 0 errors.

**Every board is now drawn this way** (review decision 30, done 6 Dec 2026). Each keeps its netlist where it was and adds
a `sch_design.py` adapter (rails, rail library, sheet values) and a `sch_layout.py` next to a copy of the generator:

| Board | Generator | Sheets | Result |
|---|---|---|---|
| Pico2W_TestBoard | `tools/gen_schematic.py` (reference) | 2 x A3 | NETLIST OK, ERC 0 |
| Pico_Alvik_Adapter | `tools/gen_schematic.py` | A4 | NETLIST OK, ERC 0 |
| Drone FC v02 | `FC_v02/tools/gen_schematic.py` | A3 | NETLIST OK |
| Drone FC v01 | `FC/tools/gen_schematic.py` (reads `tools/fc_design.py`) | A3 | NETLIST OK, ERC 0 errors (BMP581 SDO strap warning) |
| Drone frame | `Frame/tools/gen_schematic.py` (`tools/frame_design.py`) | 2 x A3 (power path; ESC switches + connectors) | NETLIST OK, ERC 0 / 0 |
| Qwiic deck | `QwiicDeck/tools/gen_schematic.py` (`tools/deck_design.py`) | A4 | NETLIST OK, ERC 0 / 0 |
| PicoBalancer | `tools/gen_schematic.py` (`tools/design.py`) | 2 x A3 (power path; MCU / IMU / motors) | NETLIST OK, ERC 0 errors (embedded DMG2302U warning) |

The PicoBalancer copy (6 Dec) is the newest: it has every option below, and the deck / FC v01 / frame copies are kept
identical to it. The drone's old `tools/gen_schematic.py` refuses `fc`, `deck` and `frame` and points to the new ones.
Shared blocks reuse positions: the frame and the PicoBalancer take the test board's charger, Pico switch, boost and
BNO086 cells part for part (renumbered refs), which keeps the same circuit looking the same on every board.

**How the generator applies the rules**

| Rule | Implementation |
|---|---|
| Block grid | `cell = (x0, y0, x1, y1)` per block; shared cell edges drawn once as dashed lines, edges on the frame skipped; title 3 mm centred |
| Net class | `rail` if in `RAILS`; `local` if every pin is in one block; `global` otherwise |
| Rails | `draw_rails`, run **last** (after global labels and local wires, so it bends around them). Symbols are never rotated. Pins of one part on the same side and rail form a group; `rail_join` wires each pin to the group (a Dijkstra search on the 1.27 mm grid, first step straight out of the pin), then `rail_tail` searches from the group's wires to a spot whose last 2.54 mm run is vertical (from below for supplies, from above for GND) and whose symbol and value text are clear. A lone pin pointing the right way takes its symbol 1.27 mm out (`rail_inline`). The search never touches another net's connection point, runs along a wire, enters a body, pin line, field text, note, label box or no-connect mark; it may cross a wire (cost 3 for a signal wire or stub, 20 for another rail's wire). Order: 2-pin parts in line first (a cap's GND right under it), then IC groups with their `decouple` caps joined before the symbol, then the rest. A join longer than the direct distance + 12.7 mm is refused (the pin gets its own symbol). `rotated power symbols: none` in the generator's summary is the check |
| Decoupling | `decouple={"C12": "U4", ...}` per block in `sch_layout.py`: the cap's supply pin joins the IC's supply group; its GND pin keeps its own GND symbol |
| Mirror | part option `"mirror"` in `sch_layout.py` writes `(mirror y)`; pin positions and field positions are pre-mirrored (KiCad mirrors the fields too) |
| Field options | `"below"`: fields under the part (ICs, and horizontal 2-pin parts such as a resistor on a header's last row); `"right"`: fields right of the body (a connector whose pins point left and whose MP pin points down, e.g. the Qwiic J3) |
| Local nets | Manhattan tree router: 2.54 mm stub from every pin, then L- or Z-shaped joins to the nearest tree point. A path is rejected if it touches any connection point of another net (pin end, stub end, label anchor, wire end), overlaps another net's wire, or ends on one; crossings are allowed; parts' bodies cost extra. Junction dots where three wire ends meet or a wire ends on another of the same net |
| Global nets | pins of the net inside one block that lie within 30 mm of each other are wired together and get ONE label on a free 2.54 mm horizontal branch (text box checked against parts and other nets); pins farther apart get their own labels |
| Order | every stub point is reserved first, then rails and global labels are drawn, then local nets (fewest pins first): early wires can never run through a later stub |
| Fallback | a local net that finds no clean path gets local labels and is reported; aim for zero by moving parts |
| Fields | 2-pin vertical parts: reference / value / voltage stacked right of the body; horizontal: above; ICs: above-left (or below, per part); field angle = symbol rotation so the text reads horizontally |
| Sheets | root sheet + one sub-sheet as a pin-less sheet symbol; only global labels and power symbols cross sheets; rail symbols come from a generated project library (`TB_Power.kicad_sym`) whose hidden pin name and value are the rail name |

**Lessons from the first board**

* `justify center` is not a valid KiCad token (centre is the default); KiCad then refuses to load the file.
* kicad-cli reads the project library tables only when a `.kicad_pro` exists next to the schematic.
* Field position is absolute; displayed angle = field angle + symbol rotation.
* Grouping all same-net pins of one part regardless of distance shorts nets (the Pico's GND pins on both sides got
  one wire through the label column). Group only adjacent pins.
* Power symbols were turned sideways where a pin row was crowded (24 of 137 on this board before 2 Dec 2026). The
  grid search fixed all of them; the cost was moving C6, R11 and the BMI088 / BNO086 caps a few grid steps.
* Routing the rails before the signal wires boxed in the rigid L / Z signal router (the BNO086 crystal fell back to a
  label). Rails go last: their search can bend around anything.
* A 2-pin part's body box must cover the cap plates (±2 mm across the pin axis), or a wire squeezes past the plate.
* Place the parts so local nets route without crossings: the netlist check catches shorts, but only a look at the PDF
  catches clutter. Iterate on `sch_layout.py` with `bash check_sch.sh` (netlist + ERC + PDF) and the rendered PNG.

**Lessons from porting the drone boards and the PicoBalancer (6 Dec 2026)**

* Look at every block zoomed in (300 dpi crop of the PDF), not only the whole sheet: field-on-body and label-on-text
  overlaps are invisible at sheet scale.
* A power symbol must also clear the **pin number** printed just above a pin line (`sym_free` checks it now): a GND
  loop over a connector's pin 1 otherwise prints "GND" over the "1".
* **KiCad flips a field's justification when the part is turned 180 deg** (a resistor at 180, or a horizontal-native
  part such as an LED drawn upright at 90): the generator writes `right` there so the text still starts at its anchor.
  `"mirror"` on a 2-pin part does not move its fields off the body; shift the part instead.
* **Series resistors on a header row:** lay them horizontally on the pin's row, at least 6.35 mm from the pin end. At
  1.27 mm the two 2.54 mm stubs overlap and leave doubled junction dots.
* **A pull-up on a row node** stands upright above the node; laid horizontally its rail symbol would have to turn.
* **A high-side P-FET** reads best turned 90 deg: drain in from the left, source out right to the rail, gate down to its
  pull-up and driver (PicoBalancer cell protection).
* **Fans of small parts** off one side of an IC (MP6550 V3P3 / VCC / VISEN / ISET): one upright part per pin, the lowest
  pin nearest, 10.16 mm apart (three-line capacitor fields need it; 7.62 mm overlaps). Line the connector up so its pins
  sit level with the IC pins they take (wire pads 5 / 6 = OUT1 / OUT2).
* A pin-1 GND or a single resistor that wants to reach the MCU from far away: give it a **small block of its own**
  (User LED, Motor Enable) so both ends are labels instead of a long wire through the MCU's label column.
* A value that already says `(DNP)` in the design gets it twice (the generator appends it): `sch_design.py` strips it.
* Nets drawn as plain wires take KiCad's automatic names in the schematic; the PCB keeps the design names, so KiCad's
  `--schematic-parity` lists them as name differences. Connectivity is what `check_netlist.py` proves.
* One KiCad job at a time: the `kicad10` wrapper re-copies the repo into the chroot on every call, so a schematic run
  during a release export corrupts the export.

## 8. Review checklist

* [ ] Every part sits in exactly one titled block; the blocks are separated by dashed lines.
* [ ] One block per function; the MCU block has the largest cell; there is a board interface block.
* [ ] The power path reads left to right: sources → protection / OR-ing → system rail → regulators → outputs.
* [ ] Every rail is a power symbol with a unique name; no rail is drawn as a label or a long wire.
* [ ] Every power-path part shows its rating; every converter shows its limits / set-point formula.
* [ ] Each capacitor stands vertically with its own GND symbol; input caps left of the converter, output caps right.
* [ ] No power symbol is rotated: GND points down, supply arrows point up; each sits on a vertical wire, never on a pin.
* [ ] Same-rail pins on one side of a part share one symbol; a small IC's decoupling caps are wired to its supply pins.
* [ ] Wires inside blocks; global labels between blocks; no wire crosses a divider.
* [ ] MCU nets are named `<pin>_<ROLE>`; the same name is used at the MCU, the peripheral and the header.
* [ ] Active-low nets have an overbar; unconnected IC pins have `×`.
* [ ] Capacitors show value / voltage / tolerance; resistors show their value; LEDs their colour.
* [ ] Every jumper / DNP option shows its default state and has a note.
* [ ] A Power Rails table and power-path diagram on the power sheet (more than two rails); converters show limits and set-point maths.
* [ ] `NETLIST OK`; ERC clean in KiCad 10 (or the remaining warnings listed and explained).
