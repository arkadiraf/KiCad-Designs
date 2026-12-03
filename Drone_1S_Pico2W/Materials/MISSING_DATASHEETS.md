# What is still missing (updated 1 Dec 2026)

Status of part verification: [bom_datasheets/README.md](bom_datasheets/README.md). Excluding the 19 stock
passives and LEDs, 18 parts are verified against manufacturer documents and 2 partly; 6 have no document yet
(the cable housings and contacts were added today, so their catalogs are still to come).
Parts that still need a Digi-Key number: [../fabrication/BOM_to_source.md](../fabrication/BOM_to_source.md).

## Documents still needed

| # | Part | Document | What it settles |
|---|---|---|---|
| 3 | JST **SHR-04V-S-B / SHR-03V-S-B, SSH-003T-P0.2-H** | SH housing and contact pages (the SH catalog received covers the headers) | wire gauge, crimp tool |
| 4 | JST **PHR-2, SPH-002T-P0.5S** | PH housing and contact pages | wire gauge (24–26 AWG for 2.5 A), crimp tool |
| 6 | Hardware (spacers, screws, nuts, inserts) | the chosen parts' drawings | FC stack is now a 7.0 mm printed spacer + M2 × 20 bolt + nylon-insert nut; insert sizes vs the printed bosses |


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

3 Dec (user upload): **TI TLV702** (SLVSAG6D, `TLV702_TI_datasheet_SLVSAG6D.pdf`): Flow deck VCOM LDO (TLV70218, 1.8 V),
VIN 2-5.5 V recommended, abs max 6.0 V: VCOM = VSYS (1S cell / USB through the Pico's diode, < 5.5 V) is inside.
**Maxim DS28E05** (19-6568 rev 3, `DS28E05_Maxim_datasheet_rev3.pdf`): Flow deck 1-Wire ID EEPROM on P2-8 OW,
IO max 3.63 V, pull-up 1.71-3.63 V with 300-1500 Ohm (at >= 2.75 V), **overdrive speed only**. OW is left open on the FC
and the test board; reading the deck ID would need a <= 1.5 k pull-up to 3V3 and an overdrive-speed 1-Wire driver
(PIO). Also received: Bitcraze Breakout deck datasheet (all 20 expansion pin names).

1 Dec (user upload; results in ../../DESIGN_REVIEW_2026-11-30.md section 11): GCT USB4105 drawing rev B4 (J10 = GCT
layout), Molicel INR18650-P28A (2.8 A standard / 6.0 A max charge), RP2350 and RP2040 datasheet excerpts
(`../../Libraries/sources/rp_excerpts/`: GPIO functions, pad reset values, RP2350-E9), Samtec MMS/TMM product spec (no
footprint), Samsung CL31B226KPHNNN (≈ 45 µF effective at 5.1 V for 3 parts), TDK MLZ1608, Sullins PRPC drawing 11635, Samtec TMM-1XX-XX-XX-X-SM part drawing rev CM (pads approved by the user's caliper check), JST B2B-PH-K-S drawing (2 A). DYS XSD7A ESC: no drawing; pads and seat spacing verified by the user visually and with a caliper (approved, test on the fabricated frame).


BQ25606, TPS22810, TPS22997 + RYZ0010A drawing, TPS22998, MBR120VLSFT1G, Nidec CUS-12TB, TPS61235P, BMI088, BMP390, Pico 2 W (datasheet, photo), Pico 2,
USB4105 (spec + SnapMagic footprint), Würth 74438357010, Semitec 103AT, APEM MA12R/TR, Omron/Aratas B3U, JST SH and
PH catalogs, Samtec SMM and TMM (TH, SM), Sullins 10483 and 10489 (NPPN socket), Würth 62001011121, Murata MLCC catalog, PixArt PMW3901MB-TXQT and ST VL53L1X (DS12385 rev 8) - Flow deck at 3.3 V checked, Crazyflie Bolt 1.1 schematic and
datasheet, Flow deck v2 schematic, Pi Zero 2 W brief, XSD7A images. Not used: JST SR/SZ catalog (IDC series).
