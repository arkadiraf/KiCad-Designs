# What is still missing (updated 30 Nov 2026)

Status of part verification: [bom_datasheets/README.md](bom_datasheets/README.md). Excluding the 19 stock
passives and LEDs, 18 parts are verified against manufacturer documents and 2 partly; 6 have no document yet
(the cable housings and contacts were added today, so their catalogs are still to come).
Parts that still need a Digi-Key number: [../fabrication/BOM_to_source.md](../fabrication/BOM_to_source.md).

## Documents still needed

| # | Part | Document | What it settles |
|---|---|---|---|
| 1 | Samsung **CL31B226KPHNFNE** (C20–C22, 22 µF 10 V X7R 1206) | Samsung datasheet / DC-bias curve (the file received was Murata's catalog) | 3 × 22 µF must stay ≥ 20 µF effective at 5.1 V for the TPS61235P |
| 2 | Sullins **PRPC040SAAN-RC** (J1–J4 ESC header strip) | Sullins drawing | pin length / plastic height under the ESC (seat height in the 3D model) |
| 3 | JST **SHR-04V-S-B / SHR-03V-S-B, SSH-003T-P0.2-H** | SH housing and contact pages (the SH catalog received covers the headers) | wire gauge, crimp tool |
| 4 | JST **PHR-2, SPH-002T-P0.5S** | PH housing and contact pages | wire gauge (24–26 AWG for 2.5 A), crimp tool |
| 5 | **DYS XSD7A** ESC | pad drawing (photos give the pad functions) | exact ESC pin map onto J1–J4 |
| 6 | Hardware (spacers, screws, nuts, inserts) | the chosen parts' drawings | FC stack is now a 7.0 mm printed spacer + M2 × 20 bolt + nylon-insert nut; insert sizes vs the printed bosses |
| 7 | Samtec **TMM-1XX-XX-X-S-SM** (FC P1 / P2) | Samtec recommended PCB layout (`TMM-1xx-xx-SM_Samtec_SM_drawing.pdf` is the catalog page: no land pattern) | foot span 4.83 mm vs the generic KiCad pads' 4.70 mm (30 Nov review) |
| 8 | Raspberry Pi **RP2350** | RP2350 datasheet, errata section (RP2350-E9) | whether the 100 k pull-downs on ON1-4 / BOOST_EN hold against a latched GPIO pad on the stepping bought (30 Nov review) |


## Open decisions

- [x] **FC socket (28 Nov):** Sullins NPPN101BFLD-RC on the frame + Würth 62001011121 on the FC, 7 mm standoffs
      (`connector_options/README.md`). KiCad footprints updated (28 Nov).
- [x] **BQ25606 SYS capacitance (28 Nov):** boost input moved to BAT; SYS 21 µF, accepted.
- [x] **PG pull-ups:** not needed; the TPS22998 that replaced the TPS22997 has no PG (MOTOR_PG open on the frame, R7 on the FC).
- [x] **FC additions from the Bolt (28 Nov):** 1 µH + 4.7 µF sensor-supply filter and 100 Ω series resistors on the DShot lines.
- [ ] **J10 hole clearance (30 Nov):** the stock USB4105 footprint's pegs sit 0.19 mm from pads, under the frame's 0.26 mm
      rule; confirm with OSH Park or give J10 a rule exception.
- [ ] **Charge current (30 Nov):** 2.82 A into one 18650; check the cell's rating or use R3 = 470 Ω (1.44 A).
- [x] **P1/P2:** TMM-110-04 not available; TMM-110-01-T-S-SM-P-TR, posts trimmed to ~1.9 mm.

## Received and checked

BQ25606, TPS22810, TPS22997 + RYZ0010A drawing, TPS22998, MBR120VLSFT1G, Nidec CUS-12TB, TPS61235P, BMI088, BMP390, Pico 2 W (datasheet, photo), Pico 2,
USB4105 (spec + SnapMagic footprint), Würth 74438357010, Semitec 103AT, APEM MA12R/TR, Omron/Aratas B3U, JST SH and
PH catalogs, Samtec SMM and TMM (TH, SM), Sullins 10483 and 10489 (NPPN socket), Würth 62001011121, Murata MLCC catalog, PixArt PMW3901MB-TXQT and ST VL53L1X (DS12385 rev 8) - Flow deck at 3.3 V checked, Crazyflie Bolt 1.1 schematic and
datasheet, Flow deck v2 schematic, Pi Zero 2 W brief, XSD7A images. Not used: JST SR/SZ catalog (IDC series).
