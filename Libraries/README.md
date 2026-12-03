# Libraries – shared KiCad symbols and footprints

Parts used by more than one design live here, so every board in this repository uses the same
checked symbol and land pattern. All files are **generated** by `tools/gen_lib.py`. Don't edit them by
hand: change the generator and re-run it.

```sh
cd Libraries/tools && python3 gen_lib.py
```

KiCad 7 format (it opens in 8 and 9). Where KiCad's stock library already has the right footprint,
the symbol points at it instead of duplicating it.

## Contents

| Library | Part | Symbol pins | Footprint | Used by |
|---|---|---|---|---|
| `KD_Power` | **BQ25606** 1S 3 A charger | 25 | stock `Package_DFN_QFN:Texas_RGE0024H_VQFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_ThermalVias` | Drone_1S frame |
| `KD_Power` | **TPS22997** 10 A load switch, power good | 10 | `KD_Power:Texas_RYZ0010A_WQFN-HR-10_2x1.5mm_P0.5mm` | - (replaced by the TPS22998) |
| `KD_Power` | **TPS22998** 10 A load switch (no PG) | 10 | `KD_Power:Texas_RYZ0010A_WQFN-HR-10_2x1.5mm_P0.5mm` | Drone_1S frame (×4) |
| `KD_Power` | **TPS22810DBV** 2 A load switch with UVLO | 6 | stock `Package_TO_SOT_SMD:SOT-23-6` | Drone_1S frame |
| `KD_Power` | **TPS61235P** 5.1 V boost | 9 | `KD_Power:Texas_RWL_VQFN-HR-9_2.5x2.5mm_P0.5mm` | Drone_1S frame (optional) |
| `KD_Sensors` | **BMI088** IMU | 16 | `KD_Sensors:Bosch_LGA-16_3x4.5mm_P0.5mm` | Drone_1S FC |
| `KD_Sensors` | **BMP390** barometer (and the obsolete BMP388, same pins) | 10 | `KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm` | Drone_1S FC |
| `KD_Sensors` | **BMP581** barometer (BMP390 pinout and package, < 0.1 Pa RMS) | 10 | `KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581` (datasheet land pattern: pads 0.30 x 0.325 mm, +25 um per side) | Pico2W_TestBoard; Drone_1S FC next revision (review item 32) |
| `KD_Sensors` | **TMF8829** multi-zone dToF (ams OSRAM) | 18 | `KD_Sensors:ams_OLGA-18_5.7x2.9mm_P0.7mm_TMF8829` (package pads: 0.53 x 0.35 mm at 0.7 mm, columns 2.08 mm apart, centre GND 0.70 mm) | Drone_1S FC v02 |
| `KD_Sensors` | **PMW3901MB-TXQT** optical flow (PixArt, Crazyflie Flow deck v2) | 29 | `KD_Sensors:PixArt_COB-28_6x6mm_P0.65mm_PMW3901MB` (PixArt layout, pads 0.35 x 0.60 mm NSMD (inner end trimmed for 0.32 mm corner gaps), centre GND 2.40 x 1.90 mm) | Drone_1S FC v02 |
| `KD_Modules` | **Raspberry Pi Pico 2 W**, castellated SMD (plus the underside TP1–3 USB, TP6 BOOTSEL and SWD pads) | 47 | `KD_Modules:RPi_Pico_2_W_SMD_Castellated` | Drone_1S FC |
| `KD_Connectors` | **Bitcraze female deck connector** 1×10 2.00 mm SMD (Crazyflie decks) | stock `Connector_Generic:Conn_01x10` | `KD_Connectors:Bitcraze_FemaleDeck_1x10_P2.00mm_SMD` | Drone_1S frame (first layout) |
| `KD_Connectors` | **Sullins NPPN101BFLD-RC** 1×10 2.00 mm SMD socket, layout D (drawing 10489: 0.90 × 2.0 mm pads, ±1.6 mm stagger, 4.6 mm high) | stock `Connector_Generic:Conn_01x10` | `KD_Connectors:Sullins_NPPN101BFLD_1x10_P2.00mm_SMD` | Drone_1S frame J5/J6 |

## Using the libraries in a project

Add the libraries to the project's `sym-lib-table` / `fp-lib-table` through `${KIPRJMOD}`. Here is the
entry for a project folder two levels below the repository root (e.g. `Drone_1S_Pico2W/Frame/`):

```
(lib (name "KD_Power")(type "KiCad")(uri "${KIPRJMOD}/../../Libraries/KD_Power.pretty")(options "")(descr ""))
```

From Python, `gen_lib.lib_table_entries("<relative path>")` returns all of the table lines.
`Drone_1S_Pico2W/tools/gen_libs.py` uses it. Generators that load footprints with `pcbnew.FootprintLoad`
take `KD_*` libraries from this folder (see `load_fp()` in `Drone_1S_Pico2W/tools/gen_pcb.py`).

## Verification

The TI and Bosch datasheets could not be downloaded from the build environment. Each part was
therefore cross-checked against **independent open-source KiCad libraries** instead. Pins were
compared by number and name, and pads by centre and size, with `kicompare`-style scripts. The
generated symbols were then compared back against a reference symbol: every pin number and
function matches, and the only differences are names (`~{PG}` vs `PG_N`, `EP` vs `PAD`). The sources
are listed in [sources/SOURCES.md](sources/SOURCES.md).

| Part | Pinout sources (agree) | Land pattern sources | Status |
|---|---|---|---|
| BQ25606 | **TI datasheet SLUSCK6C (rev C)**, plus381-robotics, Y2K-x/psxpress, oliver-nederal/OpenRide-PCB, Decktrix-Lab | KiCad stock RGE0024H = TI land pattern RGE0024H (pad pitch and positions; KiCad pads longer outward) | **confirmed** against the datasheet |
| TPS22997 | **TI datasheet SLVSGT0**, girishji/tmr-keyboard, emaneric/EN_Designs, teehee567/Aevia | **TI RYZ0010A land pattern (MPQF651A)** = footprint | **confirmed** against the datasheet and package drawing |
| TPS22998 | **TI datasheet SLVSG05A** table 5-1 (1 VBIAS, 2-4 VIN, 5 GND, 6-8 VOUT, 9 CT, 10 ON) | same RYZ0010A package and land pattern as the TPS22997 (MPQF651A) | **confirmed** against the datasheet |
| TPS22810DBV | **TI datasheet SLVSDH0C (rev C)**, official KiCad 9 `Power_Management:TPS22810DBV` | stock SOT-23-6 = TI DBV0006A land pattern (pitch, pin order) | **confirmed** against the datasheet |
| TPS61235P | **TI datasheet SLVSCK4A**, Redherring32/Xbox-Portable, k5utd/Cobalt-Cowboy, unsurv/unsurv-offline | **TI RWL0009A land pattern** = footprint after adding the SW-pad tab (0.975 × 0.3 mm) | **confirmed** against the datasheet |
| BMI088 | **Bosch BST-BMI088-DS001 rev 1.9** (4 GNDA, 6 GNDIO; pin 2 NC to GND), Crazyflie Bolt 1.1, murexrobotics, bit-bots | **Bosch landing pattern 8.2**: 0.25 × 0.675 mm pads at ±1.2625 / ±2.0125 (replaces the ArduPilot 0.35 × 0.59 pads) | **confirmed** |
| BMP388 / **BMP390** | **Bosch BST-BMP390-DS002** (same pinout as BMP388), Crazyflie Bolt 1.1, leelili444, VENDETTAFC, tvc-drone, NxtPX4v2 | Bosch BMP390 bottom-view pads = OpenAXES = KiCad generator | **confirmed**; BMP388 obsolete, BMP390 symbol added |
| **BMP581** | **Bosch BST-BMP581-DS004** (table 28 pinout, section 8.2 land pattern; user upload 2 Dec 2026) | same pins and pad positions as the BMP390; pads from Fig. 32 | **confirmed** (2 Dec 2026) |
| **TMF8829** | **ams OSRAM DS001140 v2-00** (table 2 pins, Fig. 26 package, Fig. 25 layout; user upload 3 Dec 2026) | package pads as PCB pads (section 9.3); pin 1 at the VCSEL end, top view = Fig. 25 | **from the datasheet** (3 Dec 2026) |
| **PMW3901MB** | **PixArt PMW3901MB-TXQT datasheet v1.00** (table 1 pins, Fig. 3 package, Fig. 6 PCB layout, Fig. 7 LN03-ZSZ lens) | Fig. 6 recommended layout, pads trimmed to 0.60 mm at the inner end (corner pads 0.32 mm apart, 0.2 mm board rule) | **from the datasheet** (3 Dec 2026) |
| Pico 2 W | Pico 2 W datasheet §2.1 (same pinout as Pico / Pico W) | datasheet Fig. 5; TP1–3 / TP6 and SWD names from the module's bottom silkscreen (photo); TP1–3 also = Pico 2 datasheet Fig. 5 | good (TP positions corrected after the photo) |
| Bitcraze female deck | — | Bitcraze female deck connector drawing (bitcraze/hardware) | good |

Before ordering boards, confirm each **TO CHECK** item against the manufacturer datasheet, and record
the result here.

## Adding a part

1. Find at least two independent sources for the pinout and the land pattern (open-source KiCad
   libraries, the manufacturer's land pattern, the KiCad generator). Record them in
   `sources/SOURCES.md`.
2. Add a `sym_*()` and/or `fp_*()` function to `tools/gen_lib.py` and register it in `SYMBOLS` /
   `FOOTPRINTS`. Write the source comparison in the function's docstring.
3. Run `gen_lib.py` and load the footprint with `pcbnew.FootprintLoad`. Plot the symbol with
   `kicad-cli sym export svg` and look at it.
4. Add the part to the tables above.

## 3D models

* `3dmodels/KD_3D.3dshapes/*.wrl`: simple render models (boxes, datasheet body sizes) for parts with no stock KiCad
  model: TMF8829, PMW3901 + LN03 lens, BMI088, BMP581, Raspberry Pi Pico 2 W. Generated by `tools/gen_3d.py`;
  attached by the board generators at board level (FC v02: `gen_fc2.py` `MODELS`, path
  `${KIPRJMOD}/../../Libraries/3dmodels/...`). Render only, not mechanical CAD.
* Stock KiCad models (passives, SOT-23-5, B3U, 2.00 mm headers): `tools/fetch_kicad_3dmodels.sh` downloads the ones
  the boards use into the KiCad 10 rootfs (`${KICAD10_3DMODEL_DIR}`).
