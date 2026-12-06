# Design review – 30 Nov 2026 (KiCad 10.0.8)

Scope: all five boards (Pico_Alvik_Adapter, PicoBalancer, Drone_1S FC / Frame / QwiicDeck), with footprints checked
against the datasheets in each project's `Materials/`, schematic connectivity, and how the boards connect to each
other. Tooling: `tools/setup_kicad10.sh` and `tools/kicad10_checks.sh` (re-run them to reproduce every number below).

## 1. Automated checks (KiCad 10.0.8)

| Board | ERC | DRC (violations / unconnected) | Pad→net parity, names normalised |
|---|---|---|---|
| Pico_Alvik_Adapter | 2 warnings: embedded jumper symbols differ from the KiCad 10 library (benign) | **clean** | 78/78 pads match |
| PicoBalancer | 2 warnings: embedded DMG2302U symbol differs from the library (pins G1 S2 D3 are correct) | **clean** | 338/338 match |
| Drone_1S_FC | 1 warning: BMP390 SDO strapped to 3V3_SENS, which carries a PWR_FLAG (intended: I²C address 0x77) | 4 dangling vias, 1 dangling track stub, 1 NPTH in courtyard (warnings) | 141/141 match |
| Drone_1S_Frame | clean | **8 hole-clearance errors** (J10 USB-C), 1 dangling via, 2 silk clipped at edge | 247/247 match |
| Drone_1S_QwiicDeck | clean | **clean** | 27/27 match |

* No board has unconnected pads. The only parts that exist on the PCB but not in the schematic are mounting holes.
* KiCad's own `--schematic-parity` reports 27–211 warnings per board. **These are cosmetic**: the generators name nets
  without the sheet prefix (`VSYS` vs `/VSYS`) and write the reference into each footprint's Value field. After the
  names are normalised, every pad has the same net as the schematic (table above).
* **Drone stack mating** (`tools/kicad10_mating.py`): FC J1/J2 ↔ Frame J5/J6 line up pin for pin, and all 20 nets
  agree except J2.7 (MOTOR_PG on the FC, unconnected on the Frame). That's intentional: the TPS22998 has no PG, and
  R7 47 k on the FC holds the pin high. FC P1/P2 ↔ Deck J1/J2: the pin lines coincide (y = 89.0 / 111.0); 3V3, SDA,
  SCL and GND agree, and the deck leaves the other pins open.

## 2. Footprints vs datasheets

| Part (board) | Footprint | Checked against | Result |
|---|---|---|---|
| TPS61235P (Frame U7, Balancer U5) | KD_Power RWL VQFN-HR-9 | TI SLVSCK4A RWL0009A example board layout | **match**: all 9 pads incl. the SW tab (0.975 × 0.3, +0.15 mm) and pin order. INACT tied to AGND is allowed by the datasheet |
| TPS22998 (Frame U3–U6) | KD_Power RYZ0010A | TI MPQF651A land pattern + SLVSG05A Fig. 5-1 | **match**: pads 0.575/0.825 × 0.25 at ±0.6625/±0.5375, pins 5/10 at ±0.9125; pin order matches |
| MP6550 (Balancer U3/U4) | KD_Power QFN-12 2×2 | MPS MP6550 rev 1.0 recommended land pattern | **match**: 0.7 × 0.25 pads at ±1.0 mm, 0.5 mm pitch, pins 11/12 and 5/6 in the right order |
| BMI088 (FC U2) | KD_Sensors LGA-16 | Bosch DS001 rev 1.9 Fig. 6 + Fig. 11 | **match**: 0.675 × 0.25 pads at ±1.2625 / ±2.0125; Bosch numbers pins *clockwise* in top view, and the footprint follows that |
| BMP390 (FC U3) | KD_Sensors LGA-10 | Bosch BMP390 DS002 Fig. 23 + Fig. 26 | **match**: 0.275 × 0.25 pads at ±0.7625, pin 1 top-right counter-clockwise |
| BNO086 (Balancer U2) | KD_Sensors LGA-28 | CEVA BNO08X v1.17 Fig. 7-1 / 7-2 | **match**: 0.675 × 0.25 / 0.25 × 0.575 pads, pin 1 corner and direction |
| Pico 2 W (FC U1) | KD_Modules castellated | Pico 2 W datasheet Fig. 5 + bottom photo | **match**: 3.2 × 1.6 pads at ±9.69; SWD E/F/G; TP1–3 / TP6. TP2 (D−) on the pin 21–40 side, confirmed on the photo (side relative to the pin rows doesn't depend on mirroring) |
| Pico W (Alvik U1) | PicoAlvik castellated | Pico W datasheet Fig. 5 | **match** (pads and USB relief pads A–D) |
| Nano headers (Alvik J1, bottom) | PicoAlvik pre-mirrored | Nano ESP32 pinout | **match**: in top view D13 top-left, D12 top-right, TX = pin 1 bottom-right, rows 15.24 mm |
| Sullins NPPN101BFLD (Frame J5/J6, Deck J1/J2) | KD_Connectors | Sullins dwg 10489 rev H, layout D | **match**: 0.90 × 2.00 pads, 5.20 overall, ±1.6 stagger. With an even pin count, C/D are 180° symmetric, so either fits |
| GCT USB4235 (Balancer J5) | KD_Connectors | GCT drawing rev A sheet 2 | **match**: A1 upper-left / B12 lower-left, rows 1.745 mm apart (measured), pegs 7.50, shell 10.00 |
| Keystone 1042 (Balancer BT1/2) | KD_Power | Keystone 1042 rev H mounting pad layout | **match**: pads ≥ 6.47 × 7.46, 86.80 overall, pegs 55.20 / 16.00, 2.39 hole; small peg at the + end |
| Littelfuse 1812L260TH (Balancer F1/2) | KD_Power | 1812L datasheet p. 6 | **match**: 1.78 × 3.15 pads with a 3.45 mm **gap** |
| Nidec CUS-12TB (Frame SW1) | stock SW_SPDT_PCM12 | CUS series catalog, CUS-12B outline | **compatible**: terminals −2.25 / +0.75 / +2.25, bosses 3.0 mm, side tabs; common = pin 2 |
| NKK AS12AP (Balancer SW1) | KD_Switches 3-pin 2.54 | NKK AS series | **compatible** (2.54 pitch, 0.6 mm pins, 0.9 mm holes) |
| DMP2008UFG (Balancer Q1/2) | stock PowerDI3333-8 | Diodes datasheet | match: S1–3, G4, drain pad 5 (= pins 5–8 + EP) |
| **Samtec TMM-110-01-T-S-SM-P (FC P1/P2)** | stock PinHeader 2.00 SMD Pin1Left | Samtec TMM catalog page | **check**: foot span is 4.83 mm, but the pads stop at ±2.35 (4.70 mm), so each toe overhangs its pad by ~0.07 mm. The Samtec land-pattern drawing isn't in Materials. Get `TMM-1XX-XX-X-S-SM` footprint PDF and lengthen the pads if needed |

**Not checked in this pass:** the stock JST SH/PH, USB4105, B3U and BQ25606 RGE0024H footprints (KiCad stock, plus the
earlier confirmation in `Libraries/README.md`); the TE 6-146132 pad size (only the arrangement was checked); the Wurth
62001011121 hole size (stock 0.9 mm drill); the custom mechanical footprints (ESC pads, battery tabs, wire pads, Pico
socket); 3D/mechanical fit; and thermal behavior.

## 3. Schematic / system findings

### Check before ordering
1. **RP2350-E9 GPIO erratum (Pico 2 W) vs 100 k pull-downs.** The ESC enables ON1–4 (Frame R11–R14) and BOOST_EN
   (Frame R19, Balancer R11), and the Balancer's MOTOR_EN (R10), rely on 100 kΩ pull-downs to stay off while the Pico
   is in reset or not yet configured. On RP2350 A2-stepping parts, a Bank-0 pad with its input buffer enabled can hold
   at about 2 V against weak pull-downs; the erratum's workaround is ≤ 8.2 kΩ. That could leave motors or the boost
   enabled after a watchdog reset. *The RP2350 chip datasheet isn't in Materials, so this is from memory: please confirm
   against RP2350-E9 for the stepping you'll buy.* If it applies, fit 4.7–8.2 k instead of 100 k (same 0603 pads), or
   accept it and rely on firmware.
2. **Frame J10 (USB4105) hole clearance:** the stock footprint puts the NPTH pegs 0.194 mm (GND) / 0.259 mm (VBUS) from
   pads, below the board's 0.26 mm rule (8 DRC errors). The land pattern comes from the part, so confirm with the fab
   (JLC / OSH Park NPTH-to-copper) or set a rule exception for J10.
3. **Samtec TMM SMD pads** (table above).

### Design observations (decide / document)
4. **PicoBalancer: every load is on BAT, not on the BQ25606 SYS output.** The boost (U5 VIN) and the Pico switch (U7
   VIN) take BAT directly; SYS only feeds the STAT LED. The charger therefore sees the system load as charge current.
   With USB in and the cells full, the load is still drawn from the cells and recharge cycles follow. Termination and
   the safety timer are affected when the load exceeds ITERM, and the Pico can't run from USB with the cells removed
   or flat. If you want power-path behavior for the logic, move U7 VIN to SYS and keep the boost / motors on BAT.
   The Frame already does this: its logic rail TPS22810 runs from SYS.
5. **Charge current 2.82 A** (R3/R15 = 240 Ω, KICHG 677) on both boards. That's fine for two parallel cells (≈1.4 A
   each), but on the Frame it all goes into **one** 18650. Check the cell's max charge rate, or use 470 Ω (1.44 A).
6. **Balancer CHG_STAT (GP4):** read from the LED cathode through R36 10 k. The high level is SYS − V<sub>F,LED</sub>,
   about 2.0 V at SYS = 3.5 V, which is marginal against V<sub>IH</sub> 2.0 V. Enable GP4's internal pull-up in
   firmware (the LED stays off, because its anode is at SYS ≥ 3.3 V).

### Verified OK (highlights)
* BQ25606 (Frame U1, Balancer U6) against SLUSCK6C: VAC = VBUS, D+/D− to the USB-C for BC1.2, OTG and /CE = GND, VSET
  floating = 4.208 V, ILIM 150 Ω = 3.19 A, TS 5.1 k / 30 k for the 103AT (Balancer: 10 k in place of the DNP
  thermistor), BTST 47 nF, REGN 4.7 µF, PMID 2 × 10 µF, 1 µH.
* TPS22810 UVLO (Balancer): rising 3.23 V / falling 2.66 V from R21/R22/R23 + R34, which matches the documented
  values (VENR 1.23 V, VENF 1.13 V).
* Per-cell reverse-polarity circuit (Balancer Q1–Q4): a reversed cell leaves Qp off with its body diode
  reverse-biased (2 × Vcell, inside 20 V BVDSS); an empty holder stays off through the 1 M; charge current flows
  back through the enhanced channel.
* BNO086 SPI strapping per CEVA §1.2.4: PS0/PS1 pulled up, BOOTN pulled up with TP1, ENV I²C pulled up, CLKSEL0 = GND
  with the 32 kHz crystal and 22 pF caps (12.5 pF load).
* MP6550 nSLEEP_LDO = GND (internal LDO unused, documented); nSLEEP_HB = MOTOR_EN with a pull-down.
* USB-C sinks: 5.1 k Rd on CC1 and CC2 (Frame J10, Balancer J5).
* Alvik adapter: the Alvik's VIN feeds Pico VSYS through D1 (PMEG6020ER, K = VSYS), VBUS is shared, and the 3V3 and
  RST-RUN links are solder jumpers.

### Cleanup (no electrical effect)
7. FC: 4 dangling vias (IMU_INT_GYR, SPI0_MISO, IMU_CS_ACC, IMU_INT_ACC) and a 1.24 mm I2C_SCL stub. Frame: 1 dangling
   DSHOT2 via.
8. ~~The FC schematic note still described the TPS22997 PG wired-AND.~~ Fixed 30 Nov (FC schematic regenerated,
   NETLIST OK; only the note changed).
9. Before running **Update PCB from Schematic** in KiCad 10: it will rename every net to `/NET` and copy the schematic
   values into the footprint Value fields. That's harmless, but it touches every footprint and zone, so commit first.
10. The generators use the KiCad 7 `pcbnew` API, and KiCad 7 can't load the KiCad 10 boards. Any "load the committed
    board and add to it" step (`gen_pcb.py ... silk`) now needs `kicad10 python3`; it hasn't been tested under
    KiCad 10.

## 4. Pico_Alvik_Adapter – detailed review (30 Nov)

* **Pin map**, checked three ways that agree: Arduino's `arduino-alvik-mpy` (`pinout_definitions.py`, `uart.py`), the Nano
  ESP32 full pinout (D2-D4 = GPIO5-7, A4-A6 = GPIO11-13, TX/RX = GPIO43/44) and the Alvik block diagram (labels are the
  STM32's: Nano pin 1 TX → STM32 RX). UART1 GP20/21 and I2C1 GP6/7 are valid RP2040 functions; `check_firmware.py`: FIRMWARE OK.
* **Footprints:** Nano headers = TE C-146132 rev N2 recommended layout (1.27 × 3.56 pads, 6.22 overall, 2.67 stagger,
  rows 15.24); pre-mirrored correctly for the bottom side (top view: D13 top-left, TX pin 1 bottom-right). Pico W pads =
  datasheet Fig. 5.
* **Pico W underside:** TP1-6 and the SWD pads each sit in an F.Cu keep-out (no GND pour under them).
* **Fab outputs:** re-exporting the committed board with `export_fab.sh`'s options gives byte-identical copper, mask,
  silkscreen and outline Gerbers (rev 1.7, KiCad 10.0.8).
* **Power traces:** VBUS / VIN / VSYS / 3V3 0.50 mm, GND 0.40 mm + pours, one via per power net (fine at about 1 A).

Findings:
1. **No series resistor on TX.** The Nano ESP32 has 499 Ω on D1/TX; the adapter is direct. With the Pico on USB and the
   Alvik switched off, UART TX idles high into an unpowered STM32 (whether that back-feeds depends on the STM32 pin being
   5 V tolerant, not documented). Options: a 0603 pad (470 Ω / 0 Ω) in D1_TX in a v1.8, or firmware that keeps TX and
   the other outputs as inputs until ROBOT_CHK shows the Alvik is on.
2. **Silkscreen vs AGENTS.md §5a:** the top silkscreen is empty (no Pico W pin-1 dot, board name or `TOP`; the USB relief
   pads do make the orientation unambiguous); the bottom has no header pin-1 mark or pin names (TX, RX, VIN, GND, 3V3,
   VBUS). Only ~0.6 mm separates Pico pad 1 from the board edge, so a pin-1 dot would go inside the pad row.
3. **Power-pin direction** (VIN = Alvik output, VUSB = Alvik input) is not in the Alvik datasheet (**VIN measured 3 Dec: 4.73 V on socket pin 30 with the Nano ESP32 removed, so VIN is an Alvik output, ≤ 5.5 V; VUSB = 5 V when the Nano ESP32 is powered from its USB port, i.e. the controller's USB drives VUSB into the Alvik, the same direction as the adapter's Pico VBUS -> VUSB; VUSB = 0 V with the Nano out, so the Alvik never drives it and cannot back-feed the Pico / USB host; 3V3 = 0 V with the Nano out, so JP2 stays bridged. **Resolved**, all three measured by the user**); it rests on the user's
   knowledge and the Nano schematic. The README bring-up measurement (VUSB, 3V3 ≈ 0 V with no controller) is the safeguard;
   if the Alvik ever drove VUSB it would back-feed the Pico's VBUS and the USB host.
4. Minor: a second via on the power nets if the Alvik's charge current exceeds ~1.5 A (**done in v1.8**: VBUS, VSYS, +3V3 each have two 0.8 mm vias); board width (24 mm) and the extra
   ~1.5 mm stack height need a physical check under the top cover.

## 5. Decisions (user, 30 Nov 2026)

| # | Item | Decision | To do |
|---|---|---|---|
| 1 | RP2350-E9 vs the 100 k pull-downs (frame ON1-4 R11-R14, BOOST_EN R19; Balancer MOTOR_EN R10, BOOST_EN R11) | **Errata, check on the real system.** Checked 1 Dec against the RP2350 datasheet (RP-008373-DS-4, App. D.5.1): E9 affects **RP2350 A2 only** (fixed by A3; A4 is current), and **not** the pull-downs right after a power-on or RUN reset (pads come up with ISO = 1, IE = 0). It needs the pad as an input with IE set and the voltage in the undefined region, where ~120 µA holds it near 2.2 V; a pull-down of **≤ 8.2 k** overcomes it and the pad then stays low | [ ] Firmware: drive ON1-4 / BOOST_EN / MOTOR_EN as outputs (low = off), never as inputs with IE set; read CHIP_ID.REVISION (A2 = affected) at boot. [ ] Bring-up: measure the lines through a watchdog reset with motors enabled. Fallback if an A2 part misbehaves: hand-solder **4.7 k** over the 100 k (≈ 4.5 k ≤ 8.2 k, per the erratum workaround; replaces the 2.2 k estimate, which used the leakage figure from memory) |
| 2 | Frame J10 (USB4105) hole clearance 0.19 mm < 0.26 mm rule | **Approved**: the GCT land pattern stays | [x] **Done 6 Dec:** `Frame/Drone_1S_Frame.kicad_dru` (written by `gen_pcb.py`): hole clearance 0.18 mm between J10's own holes and pads only; frame DRC 0 errors, 0 unconnected; fab outputs re-exported |
| 3 | Frame charge current 2.82 A into one 18650 | **Keep 2.82 A**: Molicel INR18650-P28A datasheet (1 Dec): standard charge **2.8 A**, maximum **6.0 A**, 4.2 V, charge 0-60 °C, max discharge 35 A (the earlier "4 A standard" was a memory error) | — |
| 4 | FC P1 / P2 Samtec TMM SMD pads (4.70 mm vs 4.83 mm foot span) | **Approved as is (user, 1 Dec):** part drawing TMM-1XX-XX-XX-X-SM rev CM (`Drone_1S_Pico2W/Materials/bom_datasheets/TMM-1XX-XX-XX-X-SM_Samtec_drawing_revCM.pdf`): -S foot span 4.83 REF, foot 1.27 (+0 / −0.254), posts 0.50 sq at 2.00; the generic pads cover ~1.2 of each 1.27 mm foot (0.065 mm toe overhang). Verified by the user visually and with a caliper on the real part | [ ] Inspect the P1 / P2 joints on the fabricated / assembled FC |
| 5 | PicoBalancer: U7 (Pico switch) input on BAT | **To do: move U7 VIN to the BQ25606 SYS** (boost and motors stay on BAT) | [x] **Done 6 Dec:** U7 VIN, C28 and R34 (SW1 leg) on SYS in `design.py`; U7's input re-routed from the charger's SYS area (2 vias, 0.8 mm bottom run); NETLIST OK, ERC 0 errors, DRC 0 / 0 |
| 6 | PicoBalancer CHG_STAT (GP4) marginal high level | **Firmware**: enable GP4's internal pull-up | [ ] Firmware |
| 7 | Pico_Alvik_Adapter v1.7 ordered? | **Not ordered** | 8 and 9 go into a v1.8 |
| 8 | Alvik: series resistor on TX (Nano has 499 Ω) | **To do (v1.8)** | [x] **Done 2 Dec (v1.8):** R1 470 Ω 0603 (Yageo RC0603FR-07470RL) GP20 -> R1 -> Nano pin 1, bottom under D1; NETLIST OK, `check_firmware.py` OK; 0 Ω fits the same pads |
| 9 | Alvik: hand-assembly silkscreen | **To do (v1.8)** | [x] **Done 2 Dec (v1.8):** top: Pico W pin-1 dot inside the pad row, `PICO-ALVIK` (2.5 mm, under the module: no other space) + `V1.8 TOP`; bottom: header pin-1 dot, knocked-out pin tags TX, RX, GND, 3V3, VBUS, VIN (0.7 mm), values `10u` / `470R`, `3V3` / `RST` jumpers, D1 symbol, `PICO-ALVIK V1.8` (1.2 mm). Board title below the 3.0 mm rule (no room), accepted by the user |
| 10 | Alvik: JP2 (3V3) and power-pin direction | **Keep as designed** | [x] In the README (Bring-up check); [x] VIN measured by the user 3 Dec: **4.73 V** (Nano removed, Alvik on): an output, inside the Pico's VSYS range (≈ 4.4 V after D1); [x] VUSB (pin 27): 5 V with the Nano ESP32 on USB (driven by the controller, as designed); [x] VUSB = 0 V with no controller (3 Dec); [x] 3V3 (pin 17) = 0 V with no controller (3 Dec): JP2 stays bridged. **Closed** |
| 11 | Generators under KiCad 10 | **To do** | [x] KiCad 10 Python used for every board since (6 Dec: PicoBalancer `gen_pcb.py`, frame / FC / deck `gen_pcb.py ... silk`, `export_release.py` for all four); [x] Pico_Alvik_Adapter (2 Dec: place / geom / finish + `export_fab.sh` run under KiCad 10.0.8) |
| 12 | PicoBalancer: stale E24 silkscreen values (R12, R15, R17, R18, R21) | **To do (a): fix the silk, re-export the Gerbers** before ordering; no copper change | [x] Done with the 5-6 Dec rework: the regenerated silk prints the design values (51k, 240R, 5.1k, 30k, 150k); `fabrication/` re-exported 6 Dec |
| 13 | PicoBalancer: R24 (D2 bypass, DNP) printed `0R` | **Fix (a): print `DNP` / `(0R)`**, together with 12 | [x] printed `DNP` (5-6 Dec rework) |
| 14 | PicoBalancer: PPTC margin in a hot, stalled, near-empty case | **Accept (a).** Stall is detected and cut in software; the motors run from the 5.1 V boost (CC limit 2.44 A) | [ ] Firmware: stall detection on M1/M2_ISENSE (VISEN 0.43 V/A) |
| 15 | PicoBalancer: IC silk shows references, not part names; root README lists PicoBalancer as "Stage 0" | **To do: fix**, together with 12 | [x] IC silk with part names (U2 BNO086, U3 / U4 MP6550, U6 BQ25606, U7 TPS22810); [x] root README table updated 6 Dec |
| 16 | FC: one 100 nF for both BMI088 supply pins (VDD 1.4 mm, VDDIO 4.1 mm) | **To do (b): add a 100 nF at VDDIO** in the next FC revision | [x] FC v01 revision (4 Dec): C4 100 nF at BMI088 VDDIO (pin 11), plus C5 at the BMP581 VDDIO |
| 17 | FC: no reset button (RUN unconnected) | **Accept (a)**: reset by power, `picotool reboot` from the Pi, or SWD | — |
| 18 | FC: no FRONT arrow on the top side, no TOP / BOTTOM labels | **To do** | [x] FC v01 revision (4 Dec): `FRONT >` and `TOP` on the top silkscreen, `BOTTOM` on the bottom |
| 19 | FC connectors: power pins not marked | **To do: mark GND and 3V3 (and VSYS) on the connectors' silkscreen**: J1 (GND pins 5 / 8, VSYS 9 / 10), J2 (GND 4 / 5 / 8), P1 (3V3 pin 1, GND pin 10), P2 (VSYS pin 9), both sides where the pins are visible | [x] FC v01 revision (4 Dec, new header pinout): J1 GND 1 / 2, J2 GND 1 / 2 + VSYS 5-6, P1 3V3 / GND, P2 VSYS |
| 20 | Qwiic deck: J3 pins not named | **To do (a): add GND / 3V3 / SDA / SCL** on the silkscreen in the next deck revision | [x] Done 6 Dec (`gen_pcb.py deck silk`, copper unchanged): GND / 3V3 / SDA / SCL beside the J3 pins on the bottom; deck fab outputs re-exported |
| 21 | FC P1 / P2 post length (trimmed ~1.9 mm for the Flow deck vs full 3.20 mm for the Qwiic deck) | **(b): keep every FC's posts full length** until a Flow deck is actually used (trimming can't be undone) | [x] In `Drone_1S_Pico2W/fabrication/README.md` (assembly notes) |
| 22 | Qwiic deck: no TOP / BOTTOM labels | **To do: fix** with 20 | [x] Done 6 Dec with 20: `TOP` on the top, `BOTTOM` on the bottom |
| 23 | Frame: cell − tab (BT1 pad 2) reaches the GND layers through only 4 vias (charger underneath), for up to 30 A | **To do (a), without moving parts:** a F.Cu GND island joined to the tab, ~12-15 mm under the cell (\|y\| ≤ 9 mm), with 25-35 GND vias (0.6 / 0.3 mm) where the bottom has no other-net copper. Feasibility check: 222 free via spots on a 1.5 mm grid within 40 mm of the tab (8 beside the pad, 27 at 3-10 mm, 68 at 10-20 mm); none inside the pad (charger tracks under it). The F.Cu BAT pour gives up that patch; BAT still reaches the rear switches around it and through the In2 plane | [x] 4 Dec: the charger moved off it (between the FC headers), so BT1 pad 2 now gets its own **16 in-pad GND vias** (as the + tab); [x] 5 Dec: done instead by widening both tab pads 1.2 mm outward to 4.2 x 10 mm, three columns of in-pad vias, **24 GND vias** on the - tab (no separate island); frame fab outputs exported 5-6 Dec |
| 24 | Frame J8 (Pi 5.1 V): JST PH 2 A vs the boost's 2.44 A limit | **Accept (a).** JST B2B-PH-K-S drawing (`.../B2B-PH-K-S_JST_drawing.pdf`, 1 Dec): **2 A AC/DC (AWG #24)**, PCB 0.8-1.6 mm (frame 1.6 mm). Pi typical draw 0.5-1 A. **Prefer soldering the Pi's power wires directly to the J8 pads** instead of fitting the PH connector | [x] In `Drone_1S_Pico2W/fabrication/README.md` (assembly notes) |
| 25 | Design doc parts list showed the 16 V capacitor | **Fixed** in the design doc (GRM21BR61E106KA73L, 25 V, 490-5523-1-ND) | — |
| 26 | Frame: dangling DSHOT2 via | **To do**, with 23 | [x] Gone after the 5 Dec frame re-route: frame DRC lists no dangling via (6 Dec) |
| 27 | Pico_Alvik_Adapter: power-pin direction and 3V3 load on the real robot | **To do before ordering** the adapter: on the Alvik with the original Nano ESP32 fitted, measure VIN (pin 30), VUSB (pin 27) and 3V3 (pin 17) with the robot on / off and with / without USB on the Nano, and note which side drives each (confirms D1's direction, the VBUS link and JP2) | [x] Covered by the 3 Dec measurements recorded under decision 10 (VIN 4.73 V output, VUSB driven by the controller, 3V3 = 0 V without one) |
| 28 | Frame ESC seats J1-J4 (DYS XSD7A): no vendor pad drawing | **Approved (user, 1 Dec):** pad functions (`+ S - -`) and seat spacing verified visually and with a caliper on the real ESC | [ ] Test the ESC fit and pad order on the fabricated frame |
| 29 | Part orientation not optimised for routing, vias under parts (found on Pico2W_TestBoard, 1 Dec: a crystal with XIN / XOUT facing the wrong IC pins cost the router 26 min; six parts turned there; GND fan-out vias landing under the Pico module) | **To do on every board** before its next re-route (AGENTS.md section 5b items 1-2, `Pico2W_TestBoard/tools/layout_check.py`): draw the air wires; keep parts aligned (no 90° / 270° search), flip 180° where it shortens the air wires by > 0.5 mm until `flip180: none`; no plane / fan-out via under a part except datasheet thermal / USB-C / module-pad vias (`vias under parts: 0`) | [x] Pico2W_TestBoard (Y1, U4, U5, L2, R13, C19; then R21, C27 flipped; 0 vias under parts); [x] Drone FC v01 (4 Dec, `tools/layout_check_fc.py`: flip180 none; vias under P1 / P2 / C1 are old hand escapes, redone at the re-route); [x] Drone frame (4 Dec, `tools/layout_check_frame.py`: C24, D1, D2, R1, R2, R7, R9, R11, R19, R20 turned 180 deg, flip180 none; the 45 vias under parts are the old hand routes / stitching, replaced at the re-route); [x] Qwiic deck (6 Dec, `tools/layout_check_deck.py`: flip180 none, 0 gaps under 1.0 mm after C1 moved 1 mm, 0 vias under parts); [x] PicoBalancer (5 Dec placement rework: parts turned per the datasheet layouts, `layout_check.py` clean); [x] Pico_Alvik_Adapter (2 Dec, `tools/layout_check.py`: flip180 none, 0 vias under parts; the Pico-pad-to-header vias are module-pad vias) |
| 30 | Schematics are a list of parts with a net label on every pin, not drawn as circuits (the older generators) | **To do: redraw every board's schematic in the SparkFun style** of `docs/schematic_style/SCHEMATIC_STYLE.md` (one dashed block per function, power path left to right, rails as power symbols, wires inside blocks, global labels between them). Reference implementation: `Pico2W_TestBoard/tools/gen_schematic.py` + `sch_layout.py` (copy the generator, write a `sch_layout.py`; the design files stay as they are). Gate: NETLIST OK against the board's design file (same netlist as before), ERC with no new errors, PDF reviewed | [x] Pico2W_TestBoard: done; [x] Drone FC v01 (6 Dec: `FC/tools/gen_schematic.py`, one A3 sheet, 5 blocks incl. Power Rails; NETLIST OK, ERC 0 errors + the known BMP581 SDO-strap warning, PDF reviewed); [x] Drone frame (6 Dec: `Frame/tools/gen_schematic.py`, two A3 sheets: power path (charger, cell, Pico switch, boost, Power Rails) + ESC switches / connectors; NETLIST OK, ERC 0 / 0, PDF reviewed); [x] Qwiic deck (6 Dec: `QwiicDeck/tools/gen_schematic.py`, one A4 sheet, 3 blocks; NETLIST OK, ERC 0, PDF reviewed); [x] PicoBalancer (6 Dec: `tools/gen_schematic.py` + `sch_layout.py`, two A3 sheets: power path + MCU / IMU / motors; NETLIST OK, ERC 0 errors + 2 known DMG2302U library warnings, PDF reviewed); [x] Pico_Alvik_Adapter (2 Dec: one A4 sheet, 4 blocks; NETLIST OK, ERC 0, PDF reviewed) |
| 31 | Parts packed too tightly for hand assembly (found on Pico2W_TestBoard, 1 Dec: courtyards touching in the charger, boost and resistor rows) | **To do on every board** before its next re-route (AGENTS.md section 5b item 3): courtyard gap 1.0 mm preferred, 0.5 mm minimum (tighter only agreed with the user), 2.0 mm round fine-pitch / leadless ICs for unrelated parts; `Pico2W_TestBoard/tools/layout_check.py` lists the pairs | [ ] Pico2W_TestBoard: charger done, other blocks listed by the check; [x] Drone FC v01 (4 Dec: 0 below 0.5 mm, 0 unrelated within 2 mm of U2 / U3); [x] Drone frame (4 Dec: charger, logic rail, boost and motor-switch parts spread, 0 below 0.5 mm, 0 unrelated within 2 mm of a fine-pitch IC; J10-SW1 0.19 mm accepted, both fixed on the rear tab); [x] Qwiic deck (6 Dec, `tools/layout_check_deck.py`: flip180 none, 0 gaps under 1.0 mm after C1 moved 1 mm, 0 vias under parts); [x] PicoBalancer (5 Dec rework: 1.0 mm between parts, 2.0 mm round ICs, `layout_check.py` clean); [x] Pico_Alvik_Adapter (2 Dec: all gaps ≥ 1.96 mm) |
| 32 | FC barometer: BMP390 -> BMP581 (Pico2W_TestBoard uses the BMP581 since 2 Dec: same LGA-10 package and pinout, < 0.1 Pa RMS noise vs 0.9 Pa, +-30 Pa absolute vs +-50 Pa, 480 Hz) | **To do: switch the FC to the BMP581** in its next revision | [x] FC v01 revision (4 Dec): U3 BMP581, BMP581 footprint, I2C 0x47, C5 VDDIO; FC v02 has it on SPI0. [x] FC design file (orig.): U BMP581, footprint `KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581` (datasheet pads +25 um); INT unused -> firmware INT_CONFIG push-pull enabled (or tie to GND); [ ] firmware: I2C 0x47 / 0x46 (SDO), chip ID 0x50, BMP5 driver; [x] FC BOM: Digi-Key 828-BMP581CT-ND (in `fabrication/BOM_DigiKey.csv`) |

## 6. PicoBalancer – detailed review (30 Nov)

Verified:
* **Pin functions** (RP2040 and RP2350 alike): SPI1 MISO GP12 / CS GP13 / SCK GP14 / MOSI GP11 are SPI1 RX / CSn / SCK /
  TX; encoders on consecutive pins GP6/7 and GP16/17 (PIO quadrature); motor inputs GP8/9 (PWM4 A/B) and GP20/21 (PWM2
  A/B; GP4/5 share PWM2 but are inputs); ADC GP26/27 ISENSE, GP28 VBAT_SENSE (VSW / 2, ≤ 2.1 V).
* **MP6550 current limit:** ISET 100 µA/A, trip at VISEN 0.5 V → 4.3 k = 1.16 A (README value); VISEN 0.43 V/A to the ADC.
* **Encoders:** J7/J8 pads 1-6 = GND, B, A, VCC (3V3, Pololu 4761 range 2.7-18 V), M2, M1 = Pololu pinout and wire colours
  (green, white, yellow, blue, black, red); silk `GND B A VCC M2 M1` matches.
* **Pico socket footprint:** rows 17.78 mm, 1.0 mm drills, pin 1 top-left with USB up.
* **Footprints and circuits** (section 2/3): BNO086, MP6550, TPS61235P, USB4235, Keystone 1042, 1812L, AS12AP; BQ25606,
  TPS22810 UVLO, per-cell reverse-polarity FETs.
* **Fab outputs:** Gerbers re-exported with `export_fab.sh`'s options are identical to `production_oshpark/` and to the zip
  (the zip has Windows CRLF line endings, same content).
* **CHG_STAT (GP4):** the README already specifies GP4's internal pull-up (decision 6 = the design intent).

Findings:
1. **Stale silkscreen values** (the PCB was routed before the 28 Nov E24 change; schematic, BOM and footprint values are
   right, the silkscreen and its Gerber are not): R12 `49.9k` → 51k, R15 `226` → 240, R17 `5.23k` → 5.1k, R18 `30.9k` → 30k,
   R21 `156k` → 150k. Hand assembly from the silkscreen would fit the wrong values.
2. **R24 (D2 bypass, DNP) is printed `0R`**, not `(0R)` / DNP. Fitted, it lets the Pico's USB 5 V back-feed the cells
   through the TPS22810 output.
3. **PPTC margin:** worst case ~2.2 A per cell (boost at its CC limit from a 3.0 V pack, both motors stalled) vs the
   1812L260 hold of 2.6 A at 25 °C / 2.15 A at 50 °C; unequal sharing between mismatched cells moves one cell closer to
   its hold current. Expect a possible nuisance trip only in a hot, stalled, near-empty case.
4. Minor: IC silk shows references (U2-U7) rather than part names (AGENTS.md §5a item 2); the root README still lists
   PicoBalancer as "Stage 0".

## 7. Drone FC – detailed review (30 Nov)

Verified:
* **Deck headers vs the Crazyflie deck standard** (`crazyflie_deck_pinout.png`): P1 (left) 1 VCC 3V = 3V3, 4 SDA, 5 SCL,
  8 IO_3 = FLOW_CS, 10 GND; P2 (right) 3 SCK, 4 MISO, 5 MOSI (SPI1), 9 VCOM = VSYS (Flow deck: PMW3901 LDO input), 10 VUSB
  open. P1 on the drone's left (y 89), P2 on the right (y 111), rows 22.0 mm apart, pin 1 at the front.
* **Board-to-board J1/J2:** nets agree with the frame (section 1).
* **Sensors:** BMI088 SPI (PS = GND, CSB1/CSB2, SDO1/SDO2 on one MISO, INT1 → INT_ACC, INT3 → INT_GYR, INT2/INT4 DNC);
  BMP390 I2C at 0x77 (SDO, CSB to VDDIO); both on 3V3_SENS through L1 (TDK MLZ1608 1 µH, as the Bolt; mA load) + C3 4.7 µF.
* **RP2350-E9 on the FC side:** the FC's inputs use pull-ups (CHG_PG internal, MOTOR_PG 47 k) or push-pull sources (IMU
  interrupts): not affected. E9 concerns the frame's pull-downs (decision 1).
* **Antenna:** the 14 × 9 mm notch is cut from the outline under the Pico 2 W antenna (no board, no copper).
* **Fab outputs:** Gerbers re-exported with `export_fab_fc.sh`'s options = `fabrication/fc/production_oshpark/` = the zip.
* **Silkscreen:** every value present and matching the schematic (`4x 100R`, 4.7k ×2, 47k, 100n ×2, 4.7u, 1uH), pin-1
  dots on U1/U2/U3/J1/J2/P1/P2, BMI088 / BMP390 names, SWD pin names, BOOT, FRONT arrow, board name on both sides.

Findings:
1. **BMI088 decoupling:** one 100 nF (C1) serves both VDD (1.4 mm) and VDDIO (4.1 mm); the Bolt places one per pin. The
   Bosch datasheet gives no explicit value. Low risk (VDDIO current is small, both pins on the filtered 3V3_SENS).
2. **No reset button:** RUN is unconnected; reset is by power, `picotool reboot` from the Pi, or SWD (J9).
3. Minor silk: no FRONT arrow on the top side and no TOP / BOTTOM labels (AGENTS.md §5a item 5).
4. Known: FC P1/P2 Samtec pads (decision 4), dangling vias and the I2C_SCL stub (section 3, clean-up).

## 8. Drone Qwiic deck – detailed review (30 Nov)

Verified:
* **Nets:** deck J1 (left) 1 = 3V3, 4 = SDA, 5 = SCL, 10 = GND, as the Crazyflie deck standard and the FC's P1; J3 = SparkFun
  Qwiic 1 GND, 2 3.3V, 3 SDA, 4 SCL; C1 1 µF on 3V3; J2 mechanical only (all pads soldered, no nets). No pull-ups on the
  deck (the FC has 4.7 k; Qwiic modules usually add their own, in parallel: fine).
* **Mating:** J1 / J2 pin lines coincide with the FC's P1 / P2 (section 1), pin 1 at the front on both boards.
* **Stack:** the deck carries only the sockets on its top (facing the FC's sensors); J3 and C1 are on its bottom. The FC's
  P1 / P2 posts must stay at the full 3.20 mm for this deck (Sullins contact 2.5 mm deep), vs ~1.9 mm trimmed for the Flow deck.
* **Fab outputs:** re-exported Gerbers = `fabrication/qwiic_deck/production_oshpark/` = the zip. DRC clean, ERC clean.
* **Silkscreen:** board name, FRONT arrows on both sides, pin-1 dots on J1 / J2 / J3, `1u`, `QWIIC`.

Findings:
1. **J3 pins not named** on the silkscreen (GND, 3V3, SDA, SCL), the same point as decision 19 for the FC.
2. **Post length is a per-FC build choice:** an FC whose P1 / P2 posts are trimmed for the Flow deck can no longer take the
   Qwiic deck (and untrimmed posts are too long for the Flow deck's 2.1 mm Bitcraze sockets).
3. Minor: no TOP / BOTTOM side labels.

## 9. Drone frame – detailed review (30 Nov)

Verified:
* **Silkscreen values** = schematic for every R / C (DNP shown in brackets: `(100k)`, `(1.27M)`); block titles, ESC
  `+ S - -`, cell `+` / `-`, J7 / J8 pin names, SW1 ON / OFF, charge LED RED, FRONT arrows, side label on the bottom.
* **Capacitors:** the repo BOM and the 28 Nov cart use the 25 V GRM21BR61E106KA73L for the 10 µF parts (the design doc's
  parts list still shows the older 16 V GRM21BR61C106KE15L).
* **Motor-switch feed:** each TPS22998 has 8 BAT vias (0.6 / 0.3 mm) at VIN and its own B.Cu ESCk_V zone to ESC pad 1;
  CT strapped to GND by 0 Ω; ON pull-downs 100 k (decision 1).
* **Planes:** BAT pour on F.Cu (5432 mm²), GND plane In1 (6050 mm²), BAT plane In2 (5680 mm²), GND pour B.Cu (5399 mm²), all
  filled; 357 GND and 59 BAT vias.
* **Charger, Pico switch, boost:** see sections 2-3 (BQ25606, TPS22810, TPS61235P against their datasheets).

Findings:
1. **Cell − tab current path.** BT1 pad 2 (GND, 3 × 10 mm on F.Cu, inside the BAT pour) reaches the GND layers through
   only **4 vias** (0.6 / 0.3 mm) inside the pad; no F.Cu GND copper links it to the other GND vias nearby (the charger
   sits under it on the bottom, and the routing keeps other vias out of that spot). The whole motor return (30 A peak,
   ~20 A sustained) passes through them: ~5-8 A per 0.3 mm via. The + tab has 16 vias plus the F.Cu BAT pour.
2. **J8 (Pi 5.1 V) connector rating.** JST PH is rated 2 A per contact (24 AWG; JST's published rating, the catalog text did
   not extract here); the boost's CC limit is 2.44 A (R20 51 k) and a Pi Zero 2 W can draw up to 2.5 A with peripherals
   (typically about 0.5-1 A).
3. Known: J10 hole clearance (decision 2: approved), one dangling DSHOT2 via, SW1 silk clipped at the edge (knob overhang,
   accepted). Fab outputs not exported yet.

## 10. Document audit (30 Nov): are the sources for pinouts and pads in the repo?

Every ordered part (the BOM / Digi-Key lists of all projects) was matched against the files in the `Materials/` folders
(117 documents). Stock 0603 / 0805 passives and LEDs need none. **Present and used in this review:** every IC (BQ25606,
TPS22810, TPS22998 + RYZ0010A drawing, TPS61235P, MP6550, BNO086, BMI088, BMP390, DMP2008UFG, DMG2302U, MBR120,
PMEG6020ER), the modules (Pico W, Pico 2 W), connectors with land patterns (TE 6-146132, Sullins NPPN 10489, Sullins PPPC,
GCT USB4235, Würth 62001011121, JST SH catalog, Keystone 1042 / 1042P, Bitcraze deck mechanics), switches (CUS-12, AS12AP,
B3U), 1812L, FC-135, Würth inductor, 103AT, Murata GRM21BR61E106KA73L (in PicoBalancer/Materials), Pololu motor /
encoder, Alvik and Nano ESP32 documents.

**Missing or incomplete** (what each one blocks):

| Priority | Document | Used for | Status |
|---|---|---|---|
| 1 | **GCT USB4105 product drawing** (dimensions + recommended PCB layout) | Frame J10 land pattern: the spec in the repo says "refer to drawing"; the SnapMagic footprint used before is not in the repo. Decision 2 (approve the stock footprint) rests on it | **received 1 Dec** (section 11) |
| 1 | **Molicel P28A datasheet** | Decision 3 (keep 2.82 A charge): the 4 A standard-charge figure was from memory | **received 1 Dec** (section 11) |
| 1 | **RP2350 datasheet (errata section)** | Decision 1 (RP2350-E9 pull-down test and the 2.2 k fallback): the leakage figure was from memory | **received 1 Dec** (section 11) |
| 2 | **RP2040 datasheet (GPIO function table)** | Pin functions not on the Pico pinout card: UART1 on GP20/21 (Alvik), SPI1 / PWM slices (PicoBalancer, FC); checked from memory | **received 1 Dec** (section 11) |
| 2 | **Samtec TMM-1XX-XX-X-S-SM recommended PCB layout** | FC P1 / P2 pads (decision 4); the file in the repo is the catalog page | incomplete |
| 2 | **Samsung CL31B226KPHNFNE datasheet / DC-bias curve** | Boost output (Frame C20-C22, Balancer C16-C18): ≥ 20 µF effective at 5.1 V | **received 1 Dec** (section 11) |
| 3 | **JST PH catalog with a readable text layer** (or the B2B-PH-K drawing) | J8 2 A rating (decision 24) was taken from JST's published figure, the PDF's text does not extract | incomplete |
| 3 | **DYS XSD7A pad drawing** | ESC pad functions: from vendor photos only (user-checked on the bottom-view render) | photos only |
| 3 | **Sullins PRPC040SAAN-RC drawing** | ESC seat height (3D model only; no pads involved) | **received 1 Dec** (section 11) |
| 3 | **TDK MLZ1608N1R0LT000 datasheet** | FC L1 rating / DCR (a few mA load, as the Bolt) | **received 1 Dec** (section 11) |
| 3 | Pololu 4765 / 4762 cable pages | Wire colours (taken from the 4761 encoder page, which lists them) | not needed |
| 3 | Arduino Alvik: VIN / VUSB direction | Not in the Alvik datasheet; covered by the README bring-up measurement (decision 10) | not published |

## 11. Documents received 1 Dec (user upload) and what they confirm

| Document | Filed as | Result |
|---|---|---|
| GCT USB4105 drawing (rev B4) | `Drone_1S_Pico2W/Materials/bom_datasheets/USB4105_GCT_drawing_revB4.pdf` | **Frame J10 footprint = GCT recommended PCB layout**: pads 1.15 mm long, 4 × 0.60 + 8 × 0.30 wide at 6.40 / 4.80 / 3.50 mm spans, 3.68 mm from the edge; pegs 2 × Ø0.65 at 5.78 mm, 2.60 mm from the edge; shell slots 0.6 × 1.7 (pad 1.0 × 2.1) and 0.6 × 1.4 (pad 1.0 × 1.8) at 8.64 mm, 4.18 mm apart. The 0.19 mm peg-to-pad gap is GCT's own: decision 2 stands. Ratings: VBUS 5 A, GND 6.25 A |
| Molicel INR18650-P28A | `.../INR18650P28A_Molicel_datasheet.pdf` | Decision 3 confirmed with corrected figures (2.8 A standard, 6.0 A max charge; 35 A discharge; 18.6 × 65.2 mm) |
| RP2350 datasheet RP-008373-DS-4 | excerpt `Libraries/sources/rp_excerpts/RP2350_..._excerpt_GPIO-functions_pads_E9.pdf` (pp. 18-19, 706-707, 1358-1360) | E9: A2 only, not after reset, ≤ 8.2 k workaround (decision 1 updated). FC pin functions: GP4/5/6/7 SPI0 RX/CSn/SCK/TX, GP10/11/12 SPI1 SCK/TX/RX, GP20/21 I2C0 SDA/SCL: all match |
| RP2040 datasheet RP-008371-DS-2 | excerpt `Libraries/sources/rp_excerpts/RP2040_..._excerpt_GPIO-functions.pdf` (pp. 13-14) | Alvik: GP20/21 = UART1 TX/RX, GP6/7 = I2C1 SDA/SCL. PicoBalancer: GP11/12/13/14 = SPI1 TX/RX/CSn/SCK, GP8/9 = PWM4 A/B, GP20/21 = PWM2 A/B. All match |
| Samtec MMS / TMM product spec rev A | `.../MMS-TMM_Samtec_product_spec_revA.pdf` | Ratings / tests only; it points to samtec.com for footprints: the TMM SM land pattern (decision 4) is **still missing** |
| Samsung CL31B226KPHNNN | `.../CL31B226KPHNNN_Samsung_datasheet.pdf` (also in PicoBalancer) | DC bias ≈ −31 % at 5.1 V → ~15 µF each, 3 × = ~45 µF effective (≥ 20 µF for the TPS61235P; ~37 µF at the worst bias + temperature point). BOM part KPHNFNE differs only in packaging |
| TDK MLZ1608 | `.../MLZ1608_TDK_datasheet.pdf` | MLZ1608N1R0LT000: 1.0 µH ±20 %, DCR 0.11 Ω, Isat 140 mA, Itemp 700 mA: fine for the few-mA sensor rail |
| Sullins PRPC header drawing 11635 | `.../PRPC_Sullins_header_drawing_11635.pdf` | Covers PRPC040SAAN-RC (Digi-Key **S1011EC-40-ND**, "AA" termination): 0.64 mm posts, 2.50 mm insulator, 5.84 mm head, 3.05 mm tail, recommended hole Ø1.00 = the ESC seat footprint (1.0 mm drill, 1.7 mm pad). **3 A per contact**: each ESC's + runs through one pin (7.5 A, 9 A burst; GND has two); soldered at both ends, a 5 mm brass post is < 1 mΩ (~45 mW at 7.5 A), so the mated-contact rating does not apply. Seat height for the 3D model: 2.50 mm insulator |

Still missing after this upload: Samtec TMM-1XX-XX-X-S-SM footprint drawing (decision 4), a JST PH drawing with readable text (decision 24), the DYS XSD7A pad drawing (photos only).

Also received 1 Dec: the Samtec TMM-1XX-XX-XX-X-SM part drawing rev CM (no recommended layout; decision 4 approved by the user's caliper check, inspect on the fabricated FC) and the JST B2B-PH-K-S drawing (2 A per contact confirmed, decision 24). **DYS XSD7A ESC pads (1 Dec, user):** no vendor drawing exists in the repo; the pad functions and seat spacing were verified by the user visually and with a caliper on the real ESC: **approved**, [ ] test the ESC fit and pad order on the fabricated frame. With this, every part's pinout and pads are backed by a document or a measurement.
