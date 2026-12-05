# Pico Alvik Adapter

Adapter board that lets a **Raspberry Pi Pico W** replace the **Arduino Nano ESP32**
as the main controller of the **Arduino Alvik** robot (AKX00066).

* The Pico W is soldered **flat on the top side by its castellated edge pads**,
  with no pin headers between the boards.
* The bottom side carries two **1x15 2.54 mm SMD male headers in the Arduino Nano
  footprint**. They plug into the Alvik's Nano socket in place of the Nano ESP32.
* Every Nano pin the Alvik uses (UART, BOOT0, NRST, NANO_CHK, ROBOT_CHK, I2C,
  VIN, 3V3, GND) goes to a matching Pico pin: UART1 for the STM32 link and I2C1
  for the I2C bus. Seven spare Nano pins are wired as well.
* The micro-USB connector of the Pico sits at the same end as the Nano's USB-C,
  so it stays reachable through the Alvik's rear opening.

Designed in KiCad 10 (v1.8, 2 Dec 2026). The schematic is drawn SparkFun style (one dashed block per function,
rails as power symbols; `docs/schematic_style/SCHEMATIC_STYLE.md`).

**Review (30 Nov 2026):** pin map, footprints and fab outputs verified. v1.8 adds the review's to-dos: **R1 470 Ω in
D1/TX** (the Nano ESP32 has 499 Ω), the hand-assembly silkscreen (header pin names, pin-1 dots, values), a second via
on each power net, courtyard gaps ≥ 1.9 mm and the redrawn schematic. Details:
[../DESIGN_REVIEW_2026-11-30.md](../DESIGN_REVIEW_2026-11-30.md), sections 4 and 5.

![Board render](docs/render/Pico_Alvik_Adapter_render_top.png)

![Angled render](docs/render/Pico_Alvik_Adapter_render_iso_top.png) ![Angled render, bottom](docs/render/Pico_Alvik_Adapter_render_iso_bottom.png)

Copper layers: [docs/Pico_Alvik_Adapter_layers.png](docs/Pico_Alvik_Adapter_layers.png). Assembly: [hand (values)](fabrication/docs/Pico_Alvik_Adapter_assembly_hand.pdf), [machine (designators)](fabrication/docs/Pico_Alvik_Adapter_assembly_machine.pdf).

Individual renders are in `fabrication/docs/render_*.png`.

| | |
|---|---|
| Board size | 24.0 x 51.0 mm, 2 layers, 1.6 mm FR4 |
| Pico W | 21 x 51 mm module, top side, castellated SMD |
| Nano headers | 2x TE Connectivity 6-146132-3 (1x15 2.54 mm SMD male), bottom side, rows 15.24 mm apart |
| Antenna | 14 x 9 mm board notch under the Pico W antenna (datasheet keep-out) |

## Project layout

```
Pico_Alvik_Adapter.kicad_pro / .kicad_sch / .kicad_pcb   KiCad project
PicoAlvik.kicad_sym, PicoAlvik.pretty/                   project-local symbols & footprints
sym-lib-table, fp-lib-table                              library tables (use ${KIPRJMOD})
tools/                                                   generator scripts (design.py is the single source of truth)
firmware/                                                Alvik MicroPython library port kit for the Pico W
fabrication/                                             OSH Park gerbers (RS-274X) + drill, top/bottom stencils, BOM, positions, PDFs, renders
Materials/                                               datasheets / pinouts / schematics used for the design
```

## Pin mapping

Nano header pin numbers use the classic Nano numbering (1 = D1/TX ... 30 = VIN).

**Pins used by the Alvik** (from Arduino's `arduino-alvik-mpy` library, `pinout_definitions.py` and `uart.py`, plus the
Alvik datasheet block diagram; copies in `Materials/extracted/`):

| Nano pin | J1 | Pico GPIO | U1 pin | Alvik function | Pico peripheral |
|---|---|---|---|---|---|
| D1/TX1 | 1 | GP20 | 26 | UART TX -> STM32 RX (460800 baud), through R1 470 Ω | UART1 TX |
| D0/RX0 | 2 | GP21 | 27 | UART RX <- STM32 TX | UART1 RX |
| D2 | 5 | GP22 | 29 | STM32 BOOT0 | |
| D3 | 6 | GP26 | 31 | STM32 NRST | |
| D4 | 7 | GP27 | 32 | NANO_CHK (EXT_CHK) | |
| A4/SDA | 23 | GP6 | 9 | I2C SDA (Qwiic / Grove, BMS, IMU...) | I2C1 SDA |
| A5/SCL | 24 | GP7 | 10 | I2C SCL | I2C1 SCL |
| A6 | 25 | GP8 | 11 | ROBOT_CHK (input) | |
| 3V3 | 17 | 3V3(OUT) | 36 | +3V3_EXT supply of the Alvik | via JP2 (bridged) |
| VBUS/VUSB | 27 | VBUS | 40 | Alvik power / charge input (USB 5V) | direct |
| VIN | 30 | VSYS | 39 | Alvik power output to the controller | D1 Schottky (opt. 0 Ω) |
| GND | 4, 29 | GND | 3,8,13,18,23,28,33,38 | | |
| RST | 3 | RUN | 30 | (not used by the Alvik) | via JP3 (open) |

**Spare Nano pins** (the Alvik leaves these unconnected). The ones that route cleanly are wired anyway:

| Nano pin | J1 | Pico GPIO | U1 pin | Note |
|---|---|---|---|---|
| D5 | 8 | GP28 | 34 | ADC2 |
| D13 | 16 | GP1 | 2 | |
| A0 | 19 | GP2 | 4 | |
| A1 | 20 | GP3 | 5 | |
| A2 | 21 | GP4 | 6 | |
| A3 | 22 | GP5 | 7 | |
| A7 | 26 | GP9 | 12 | |

Not connected: Nano D6–D12, B0, B1. Pico GP0, GP10–GP19,
ADC_VREF and 3V3_EN.

Each group is assigned in the same order on both sides, so its tracks never cross. The Nano-side
order is kept on the Pico's right edge (TX/RX/D2–D4) and left edge (A4–A6).

## Power design

How the Alvik uses the controller's power pins:

* **VBUS/VUSB (Nano pin 27):** the Alvik's power / battery-charge **input**. On a Nano this pin is raw
  USB 5V; the Nano schematic shows the USB-C VBUS pins tied straight to the `VUSB` header pin.
* **VIN (Nano pin 30):** the Alvik's power **output** to the controller. On a Nano, VIN is the input of
  its MP2322 regulator.

The adapter:

| Situation | Path |
|---|---|
| USB plugged into the Pico | Pico VBUS -> **Nano VUSB pin, direct** -> Alvik (powers the robot / charges the 18650) |
| | Pico VBUS -> Pico on-board Schottky -> VSYS (powers the Pico) |
| USB unplugged | Alvik VIN output -> **D1** -> VSYS (Alvik powers the Pico) |
| Both present | VSYS is diode-OR'ed (D1 / Pico diode); the higher source supplies the Pico |

* **D1: Nexperia PMEG6020ER,115** (2 A / 60 V Schottky, SOD-123W, anode = VIN; Digi-Key 1727-5217-1-ND;
  datasheet in `Materials/`, KiCad pads match its reflow land pattern 1.2 x 1.2 mm at 2.8 mm pitch). It stops the USB-derived
  VSYS (about 4.7 V) from back-feeding the Alvik's VIN output, in case the Alvik has no diode of its own
  there. Blocking that direction costs nothing, because the Alvik takes its power from VUSB, not VIN.
* **Option: 1206 0 Ω on the D1 pads.** This removes the ~0.35 V drop and matches a Nano exactly, where
  VIN is the regulator input with no diode and USB reaches VIN through the Nano's own PMEG6020. Only fit
  it if you know the Alvik's VIN output tolerates that.
* Charge current flows from the Pico's micro-USB straight to the VUSB pin. It does not pass through the
  Pico's 1 A on-board diode, or through D1.
* **VSYS range is 1.8–5.5 V.** The Alvik VIN output minus the D1 drop is inside that range.
* **JP2 (bridged):** Pico 3V3(OUT) -> Nano 3V3 pin. On the Nano, 3V3 is the output of its regulator,
  and on the Alvik it feeds `+3V3_EXT` (the I2C switch supply). Keep the 3V3 load under 300 mA. If you
  ever measure about 3.3 V on the Alvik's 3V3 socket pin with no controller fitted, cut JP2.
* **JP3 (open):** optional, Nano RST -> Pico RUN.
* C1: 10 µF on VSYS.
* **R1 470 Ω (0603) in D1/TX** (GP20 -> R1 -> Nano pin 1), like the Nano ESP32's 499 Ω: with the Pico on USB and the
  Alvik switched off, TX idles high into an unpowered STM32; R1 limits that current to < 7 mA. 460800 baud is
  unaffected (470 Ω with ~20 pF is a ~10 ns edge). A 0 Ω in the same pads restores the direct link.

**Bring-up check:** with the adapter removed and the Alvik switched on, measure the Alvik's Nano socket.
VIN (pin 30) should be ≤ 5.5 V. VUSB (pin 27) and 3V3 (pin 17) should be about 0 V.
Measured 3 Dec 2026 (Nano ESP32 removed, Alvik on): **VIN = 4.73 V**, so VIN is an Alvik output as assumed; after
D1 (~0.3 V at the Pico's load) VSYS is about 4.4 V, well inside 1.8–5.5 V. With USB on the Pico as well, VSYS is
diode-OR'ed between 4.73 V − D1 and 5 V − the Pico's own diode, both ≈ 4.4–4.7 V. Keep D1 fitted (not the 0 Ω
option): without it the Pico's USB-derived VSYS would back-feed the Alvik's VIN output while the robot is off.
VUSB measured 5 V with the Nano ESP32 powered from its own USB port: the controller's USB feeds VUSB, the same
direction as the adapter (Pico VBUS -> VUSB). With the Nano out, VUSB = 0 V: the Alvik never drives it, so it cannot back-feed
the Pico or the USB host. 3V3 (pin 17) = 0 V with the Nano out: the Alvik doesn't drive it, so JP2 stays
bridged (Pico 3V3(OUT) -> Alvik +3V3_EXT). All three bring-up readings match the design.

## Manufacturing

`fabrication/README.md` covers ordering and assembly. In short:

* **PCB:** `fabrication/Pico_Alvik_Adapter_OSHPark.zip`, RS-274X Gerbers with Protel names
  (`.GTL/.GBL/.GTS/.GBS/.GTO/.GBO/.GKO`) plus Excellon `.XLN`. Designed to OSH Park's rules: copper
  ≥ 0.4 mm from the board edge, drills ≥ 0.3 mm, silkscreen strokes ≥ 0.15 mm.
* **Stencils:** `fabrication/Pico_Alvik_Adapter_stencil_top.zip` (Pico W pads, over-pasted to
  3.8 × 2.2 mm per the Pico W datasheet) and `..._stencil_bottom.zip` (headers, C1, D1, R1). Each comes
  with the board outline for alignment.

## Mechanical notes

* The SMD headers keep the top copper flat under the Pico W, because Nano rows (15.24 mm) and
  Pico rows (17.78 mm) overlap and through-hole joints would short against the Pico's pins.
* Copper is kept out from under the Pico W test points TP1–TP6 and the SWD pads (datasheet §2.2).
  Vias are tented.
* The board is 24 mm wide (Nano: 18 mm). Check the clearance inside the Alvik's
  top cover before ordering.
* Bottom-side parts (C1, D1, jumpers) sit between the header rows and are at most about 1.2 mm high.
* **Headers: TE Connectivity 6-146132-3** (Digi-Key A124546-ND), 1x15, 2.54 mm, 0.63 mm square post,
  5.84 mm mating length, matte tin. The J1 pads follow TE's recommended layout (drawing C-146132 rev N2,
  `Materials/TE_6-146132_drawing_C-146132_N2.pdf`): 1.27 x 3.56 mm, staggered +-1.335 mm. The legs
  alternate sides, so each header fits the staggered pads only one way round.
* Stack height: the TE body stands about 4 mm off the PCB, versus 2.5 mm for a through-hole Nano header,
  so the adapter sits roughly 1.5 mm higher in the Alvik than a Nano does. Check the top-cover clearance
  (Pico W plus this extra height) before ordering in quantity.

## Firmware

`firmware/` holds a port kit for Arduino's Alvik MicroPython library: updated
`pinout_definitions.py` and `uart.py`, plus `port_alvik_to_pico.py`, which patches a stock
library copy. The patches cover UART1 on GP20/GP21, I2C1 on GP6/GP7, the STM32 firmware updater's
pins, and the LED. See `firmware/README.md` for usage and limitations (one extra thread on the
RP2040). `tools/check_firmware.py` verifies the firmware pin map against `design.py`.

## Regenerating the design

The schematic, libraries and PCB are produced by the scripts in `tools/`
from `tools/design.py`:

```sh
cd tools
python3 gen_libs.py                 # PicoAlvik.kicad_sym + PicoAlvik.pretty
python3 gen_schematic.py            # Pico_Alvik_Adapter.kicad_sch
kicad-cli sch export netlist -o ../build/net.net ../Pico_Alvik_Adapter.kicad_sch
python3 check_netlist.py ../build/net.net     # schematic == design.py ?
/usr/bin/python3 gen_pcb.py place   # placement, outline, keep-outs (+ .dsn for Freerouting)
/usr/bin/python3 gen_pcb.py geom    # geometry for the router
python3 router.py                   # 2-layer A* grid router -> build/routes.json
/usr/bin/python3 gen_pcb.py finish  # import routes, GND pours, zone fill, DRC report
bash export_fab.sh                  # gerbers, drill, BOM, PDFs
python3 ../../tools/export_release.py alvik   # 3D renders, layer sheet, hand / machine assembly PDFs (5 Dec)
```

Status of the checked-in board (v1.8): all nets routed, **KiCad DRC: 0 violations, 0 unconnected pads**;
`layout_check.py`: courtyard gaps ≥ 1.96 mm, 0 vias under parts, no 180° flips; schematic **NETLIST OK**, **ERC 0**.
`--schematic-parity` lists 32 cosmetic items (the generator names nets without the `/` prefix and writes short
values; the pads' nets are the schematic's, checked by `check_netlist.py`). `build/` is regenerated and not committed.

v1.8 was generated with **KiCad 10** (10.0.8): run the PCB scripts with KiCad 10's python
(`kicad10 python3 gen_pcb.py ...` here, `"C:\Program Files\KiCad\10.0\bin\python.exe" gen_pcb.py ...` on Windows);
`router.py` needs numpy / scipy, any python 3. `gen_pcb.py finish` skips `WriteDRCReport`
(it needs the GUI) — run `kicad-cli pcb drc --severity-all -o build/drc_report.txt Pico_Alvik_Adapter.kicad_pcb`.
The schematic generator (`gen_schematic.py` + `sch_layout.py`, from `Pico2W_TestBoard`) reads `design.py`
through `sch_design.py`; `kicad-cli sch erc` checks it.

* **Power vias:** `router.py` adds a second via 1.2 mm from each power-net via (VBUS, VSYS, +3V3), joined on both
  layers (review finding 4: charge current > 1.5 A).
* **AGND (U1 pin 33)** has a fixed fan-out via (`FIXED_VIAS` in `gen_pcb.py`); `finish` also stitches any GND pour
  island it finds.
* **Placement check:** `kicad10 python3 tools/layout_check.py` (courtyard gaps, vias under parts, 180° flips).

`gen_pcb.py place` also writes `build/Pico_Alvik_Adapter.dsn`. If you prefer Freerouting,
route that file, save the `.ses` as `build/Pico_Alvik_Adapter.ses`, delete
`build/routes.json`, and run `gen_pcb.py finish`.
