# Drone 1S FC v02 – production files

Generated on 7 Dec 2026 from `../../FC_v02/Drone_1S_FC_v02.kicad_pcb` (KiCad 10, Rev 0.2):

* Fab and stencils: `python3 tools/export_release.py fc2`, run from the repo root.
* Assembly BOM / CPL: `kicad10 python3 FC_v02/tools/export_assembly_fc2.py`.

Checks, all in `../../FC_v02/README.md`:

* KiCad DRC: 0 violations, 0 unconnected, 0 footprint errors.
* OSH Park 4-layer check (`fab_check.py`): 0 failures.
* Routing review (`routing_review.py`).

| File | Use |
|---|---|
| `Drone_1S_FC_v02_OSHPark.zip` | **Upload to OSH Park, 4-layer service** (1.6 mm, 1 oz outer / 0.5 oz inner, ENIG). Upload the zip, not the `.kicad_pcb`: this is a KiCad 10 file and OSH Park reads KiCad 9. |
| `production_oshpark/` | The zip's contents. RS-274X, no X2, Protel names. Layers: `.GTL` top, `.G2L` In1 (solid GND plane), `.G3L` In2 (3V3 / 1V8 / VSYS, signals, GND pour), `.GBL` bottom. Mask `.GTS` / `.GBS`, silk `.GTO` / `.GBO`, outline `.GKO`. Drill `.XLN`: inch, PTH + NPTH merged. |
| `Drone_1S_FC_v02_stencil_bottom.zip` | Bottom paste (sensors, LDO, passives) + outline |
| `Drone_1S_FC_v02_stencil_top.zip` | Top paste: only the Pico 2 W castellation pads. Only needed if the Pico is reflowed (machine assembly). |
| `Drone_1S_FC_v02_BOM.csv` | Grouped BOM: value, designators, quantity, footprint, manufacturer, MPN, **Digi-Key part number**, source note, side, process (SMT reflow or hand), role. The Digi-Key numbers are reused from the other designs (`../BOM_DigiKey.csv`, `Pico2W_TestBoard`); see **Ordering** below for what is missing. |
| `Drone_1S_FC_v02_CPL.csv` | Pick-and-place for an assembly service. The 35 SMD parts, all on the bottom. Centres are in mm from the board's lower-left corner (X right, Y up, seen from the top), with KiCad rotations. U1 / J1 / J2 are hand work. |
| `Drone_1S_FC_v02_positions.csv` | The raw KiCad position file (page coordinates, both sides) |
| `Drone_1S_FC_v02_drc.rpt` | KiCad DRC report |
| `docs/Drone_1S_FC_v02_assembly_hand.pdf` | **Hand-assembly layout**: part values and IC names from the silkscreen. Top page, then a mirrored bottom page. |
| `docs/Drone_1S_FC_v02_assembly_machine.pdf` | **Machine-assembly layout**: reference designators (Fab layer), pad outlines. Same pages. |
| `docs/Drone_1S_FC_v02_pcb_{top,in1,in2,bottom}.pdf`, `docs/Drone_1S_FC_v02_schematic.pdf` | Per-layer PDFs and the schematic |

Layer sheet and 3D renders: `../../FC_v02/docs/Drone_1S_FC_v02_layers.png`, `../../FC_v02/docs/render/`.

## Ordering

Most lines reuse a Digi-Key number from FC v01, the frame or the test board. The resistor, 100 nF and 4.7 uF numbers
were noted there as "by pattern" or "to confirm".

**Missing (the only lines without a Digi-Key number):**

| Part | Status |
|---|---|
| U5 PMW3901MB-TXQT | Not at Digi-Key. Order from **LCSC C43496881**: https://www.lcsc.com/product-detail/C43496881.html |
| U5 lens LN03-ZSZ | Confirm with LCSC that it ships with the sensor, otherwise there is no source yet. Fallback: PAW3903E1-TXQT + L214-ZSZ (EPS Global sells a 5-piece sample kit with lenses; the board takes it with pin 20 to GND). |

**Found since:** U6 TLV70218DBVR is Digi-Key **296-37704-1-ND** (cut tape; Digi-Reel 296-37704-6-ND). The standard
lead time is 26 weeks, so check stock before ordering (digikey.co.il, user 8 Dec). C9 2.2 uF is Murata **GRM188Z71E225KE43D**
(25 V X7R 0603), Digi-Key **490-GRM188Z71E225KE43DCT-ND** (cut tape; Digi-Reel 490-GRM188Z71E225KE43DDKR-ND), 17 weeks
standard lead time (user 8 Dec).

**Substitutions to match the other designs:**

* 100 nF: Murata GRM188R71C104KA01D (16 V X7R), as the test board.
* 1 uF: Taiyo Yuden UMK107AB7105KA-T (50 V X7R, your pick of 2 Dec).
* 10 uF: Murata GRM21BR61E106KA73L (25 V X5R 0805), as the frame.

All of these meet or exceed the BOM values.

## Board

| | |
|---|---|
| Size | 55.3 x 41.5 mm (bounding box), 1.6 mm, 4 layers |
| Tracks / clearance | 0.20 mm minimum (0.2 mm SPI / LGA escapes); clearance rule 0.15 mm |
| Power tracks | VSYS 0.6 mm on In2; 3V3 strips on In2; 1V8 0.25-0.4 mm; 3V3_SENS 0.5-0.8 mm |
| Holes | 192 x 0.30 mm vias (0.6 mm pads), tented. 20 x 0.90 mm PTH (J1 / J2). 4 x 2.2 mm NPTH (M2). |
| Copper to edge | >= 0.40 mm (OSH Park 15 mil) |
| Silk | 0.5 mm cap values (agreed for this board). Part boxes 0.10 mm, under OSH Park's ~5 mil, so they may print thin; approved as is. |

## Hand assembly

All SMD parts are on the **bottom**. The top has only the Pico 2 W (castellated) and the THT headers J1 / J2.

1. **Bottom first**, on the bare board.
   * Bottom stencil, then place the parts using `assembly_hand.pdf` page 2 (mirrored, as you look at the bottom).
   * U2 BMI088, U3 BMP581, U4 TMF8829, U5 PMW3901 and U6 TLV70218: line up the pin-1 dots.
   * Then the 0603 / 0805 passives by their silk values.
   * Reflow on a hot plate (the top is still empty).
   * U5: fit the LN03-ZSZ lens after reflow, per the PixArt datasheet. Keep flux and dust off the sensor window.
2. **Top: Pico 2 W (U1) by iron**, by the castellated edge.
   * Tack two opposite corners, check the alignment, then solder the 40 pads.
   * The 8 GND pads have an open via in them: give those a little more solder.
3. **J1 / J2** (Wurth 62001011121, THT) from the top, last.
4. **Before power:**
   * Check for no short between VSYS, 3V3, 1V8, 3V3_SENS and GND.
   * Then power from USB: 3V3_SENS should be about 3.3 V, and 1V8 should be 1.8 V once the LDO's EN (3V3) is up.

## Machine assembly

* Order the bottom side assembled with `Drone_1S_FC_v02_BOM.csv` + `Drone_1S_FC_v02_CPL.csv` (35 SMD parts) and the
  bottom stencil.
* Check every rotation in the service's placement preview. The LGA, OLGA and COB parts (U2-U5) and SOT-23-5 (U6)
  are the usual offenders. Use `assembly_machine.pdf` for the designators.
* U5 PMW3901: the lens goes on after reflow. Confirm the service can handle a COB optical part, or fit U5 by hand.
* U1 (Pico 2 W) and J1 / J2 stay hand work. The Pico can be reflowed on the top with the top stencil, as a second
  pass.
