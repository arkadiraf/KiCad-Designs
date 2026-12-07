# Drone 1S flight controller v02 (routed, fabrication outputs ready 7 Dec 2026)

Successor of the v01 FC (`../FC/`, `../tools/fc_design.py`; v01 files and fab outputs stay as they are). v02 puts an
**optical-flow sensor** and a **multi-zone time-of-flight sensor** on the FC itself, both on SPI, both on the bottom
side facing the ground, and drops the Crazyflie Flow deck headers.

## Decisions (user, 3 Dec 2026)

| Topic | Decision |
|---|---|
| Flow sensor | **PixArt PMW3901MB-TXQT + LN03-ZSZ lens assembly** (board also fits the **PAW3903E1-TXQT + L214-ZSZ**: U5 pad 20 to GND, 4 Dec), the Crazyflie Flow deck v2 sensor, on the FC bottom (datasheet in `../Materials/PMW3901MB-TXQT_PixArt_datasheet.pdf`). **PAA3905E1-Q: future upgrade** (unavailable, user 3 Dec) |
| ToF sensor | **ams OSRAM TMF8829-1A** (OLGA-18, 5.7 x 2.9 x 1.5 mm), Digi-Key `4991-TMF8829-1AOLGA18LFT&RDPCT-ND` (cut tape) |
| Flow deck headers P1 / P2 | **Removed**: the on-board sensors replace the deck |
| Barometer | **BMP581** (Digi-Key `828-BMP581CT-ND`) instead of v01's BMP390, as on `Pico2W_TestBoard` (decision 32): same LGA-10 pinout, footprint `KD_Sensors:Bosch_LGA-10_2x2mm_P0.5mm_BMP581`, **on SPI0 with the BMI088** (user 4 Dec: frees a GPIO; both run mode 0 / 3 at 9.375 MHz, no re-configuration between them), CS = **GP21** with 10 k pull-up R1; chip ID 0x50, INT unused (firmware: INT_CONFIG push-pull) |
| Sensor power | From the **Pico 2 W 3V3(OUT)** + one **1.8 V LDO** (TMF8829 VDDD and PMW3901 VDD) |
| Stack-up | **4 layers: F / In2 / B = 3 routing layers, In1 = the one solid GND plane** (GND pour round the tracks on the routing layers); no 3V3 plane: the **3V3 trunk is a 2.0-2.4 mm 3V3 copper strip on In2** (over the In2 GND pour; a crossing via cuts ~1.1 mm, >= 0.9 mm stays for 0.3 A), one via per load and 0.3 mm drops on B (`docs/3v3_trunk.png`) |
| Project | New folder `FC_v02/`, SparkFun-style schematic generator (as `Pico2W_TestBoard`) |
| Frame header (7 Dec) | The 4 Dec remap (`../tools/design.py` `B2B_J1` / `B2B_J2`, imported by `fc2_design.py`): J1 = GND GND DSHOT1 ON1 BOOST_EN PI_INT UART0_TX UART0_RX ON4 DSHOT4, J2 = GND GND DSHOT2 ON2 VSYS VSYS (spare) CHG_PG ON3 DSHOT3. **Frame-side GPIOs identical to FC v01** (one frame firmware for both; `fc2_design.py` asserts it). PI_INT as v01: 1k series R13, 10k pull-up R12 |
| Pico mounting (7 Dec) | **Edge-only footprint as v01** (`RPi_Pico_2_W_SMD_Castellated_EdgeOnly`): hand-soldered by the castellated edge, no pads under the module; **SW1 BOOTSEL removed** (BOOTSEL / SWD on the module's own button and pads) |
| GPIO budget (7 Dec) | 13 frame + 15 sensor lines = 28 > 26: **one SENS_EN (GP8)** enables the TMF8829 (EN) and the PMW3901 (NRESET) together (100k pull-down R7: off until firmware starts them); **TMF8829 INT** and **BMI088 INT1 (accel)** are not wired to the Pico (polled over SPI; R8 keeps the ToF INT pulled up); BMP581 INT open as before |
| Everything else | As v01: Pico 2 W castellated on top, BMI088 (+ BMP581 since 4 Dec) on SPI0, board-to-board J1 / J2 to the frame, DShot series resistors |

## TMF8829 facts used (DS001140 v2-00, `../Materials/TMF8829_amsOSRAM_datasheet_DS001140_v2-00.pdf`)

* dToF, 8x8 to 48x32 zones, 80 deg diagonal FOV, 1 cm to 11 m (8x8: 5.9 m on 18 % at 30 Hz indoor), on-chip processing.
* Supplies: **VDD / VDDC / VDDV 3.3 V** (3.1-3.5 V full performance, abs max 3.6 V, rise <= 1 V/us), **VDDD 1.8 V**
  (1.65-3.5 V; 1.8 V recommended to keep the junction < 100 C, "a DCDC" recommended, 3.3 V allowed at higher power),
  **VIO 1.2 / 1.8 / 3.3 V** (3.3 V here). Ranging current ~117 mA (pulsed), 340 mW at 30 Hz / 8 m / 8x8.
* Decoupling: 1 uF 0402 X7R 6.3 V (GRM155R70J105KA12) on each of VDDC, VDDV, VDD, VDDD; 2.2 uF 0201 (GRM033R60J225ME47)
  on VIO; ground plane under the part (Fig. 25 layout).
* **SPI mode 0**, up to **20 MHz**; first command picks the interface (BL_CMD_I2C_OFF). In SPI mode: **SCL tied to
  VIO**, **SDA to GND**; EN active high (low = shutdown, memory lost); INT open drain (pull-up).
* Package: 16 perimeter pads 0.53 x 0.35 mm at 0.7 mm pitch in two columns 2.08 mm apart, plus two centre GND pads
  (17, 18); footprint = package pads (section 9.3). Optics face away from the board: on our FC the bottom side.
* Drivers: ams OSRAM C / Arduino / Python / Linux drivers (github.com/ams-OSRAM/tmf8829_driver_*).

## Power budget on the Pico 2 W 3V3 (RT6154 buck-boost, external load < 300 mA per the Pico 2 W datasheet)

| Load | mA (typ / peak) |
|---|---|
| TMF8829 3.3 V rails, ranging | ~117 peak (pulsed; average lower at lower rate) |
| TMF8829 VDDD via the 1.8 V LDO | < 100 max (datasheet limit), typically far less |
| PMW3901 (run mode) | 9 |
| BMI088 + BMP581 + pull-ups | ~6 |
| **Total** | **~150-230 peak**, inside 300 mA; a bulk capacitor at the TMF8829 covers the ranging pulses |

The RT6154 is a buck-boost, so 3V3 holds down to a nearly empty 1S cell: better than an LDO from VSYS.

## Pin map (7 Dec 2026, all 26 GPIOs used)

| GPIO | Net | To | GPIO | Net | To |
|---|---|---|---|---|---|
| GP0 | UART0_TX | J1.7 -> Pi RXD | GP14 | ON2 | J2.4 |
| GP1 | UART0_RX | J1.8 <- Pi TXD | GP15 | DSHOT2 | R4 100R -> J2.3 |
| GP2 | DSHOT3 | R5 100R -> J2.10 | GP16 | DSHOT1 | R3 100R -> J1.3 |
| GP3 | IMU_INT_GYR | BMI088 INT3 | GP17 | ON1 | J1.4 |
| GP4 | SPI0_MISO | BMI088, BMP581 | GP18 | BOOST_EN | J1.5 |
| GP5 | IMU_CS_ACC | BMI088 CSB1 | GP19 | PI_INT | R13 1k -> J1.6, R12 10k pull-up |
| GP6 / 7 | SPI0_SCK / MOSI | BMI088, BMP581 | GP20 | TOF_CS | TMF8829 CSN, R9 pull-up (was GP9: right above the ToF) |
| GP8 | **SENS_EN** | TMF8829 EN + PMW3901 NRESET, R7 100k pull-down | GP21 | BARO_CS | BMP581 CSB, R1 pull-up |
| GP9 | ON3 | J2.9 | GP22 | ON4 | J1.9 |
| GP10-12 | SPI1 SCK / MOSI / MISO | TMF8829, PMW3901 | GP26 | FLOW_CS | PMW3901 NCS, R11 pull-up |
| GP13 | CHG_PG | J2.8 (Pico internal pull-up) | GP27 | DSHOT4 | R6 100R -> J1.10 |
| | | | GP28 | IMU_CS_GYR | BMI088 CSB2 |

Frame lines (UART0, PI_INT, DSHOT1-4, ON1-4, BOOST_EN, CHG_PG) are on exactly the FC v01 GPIOs.

Not on a GPIO (polled over SPI): TMF8829 INT (INT_STATUS 0xE1; reset with the RESET register 0xF7, standby with
pon = 0), BMI088 INT1 (the gyro INT3 paces the loop, the accelerometer is read on the same tick), BMP581 INT,
PMW3901 MOTION (motion burst).

**SENS_EN and power sequencing.** The TLV70218 EN stays on 3V3 (1V8 always on): DS001140 7.2.1 asks, when the host
drives EN, for EN = 1 only after all supplies are up, so 1V8 must not start with SENS_EN. The PMW3901 NRESET is
active low, so SENS_EN low holds it in reset; its 10k pull-up (old R10) is gone (it would fight R7).

## Bus clocks (checked 4 Dec 2026 against the datasheets in `../Materials`)

RP2350 SPI clock = clk_peri / (CPSDVSR x (1 + SCR)), CPSDVSR even; clk_peri = 150 MHz (Pico 2 W default), so the
clock steps are 75 / n MHz. `spi_set_baudrate()` takes the fastest step at or below the request.

| Sensor | Bus | Datasheet max | SPI mode | Set in firmware | Notes |
|---|---|---|---|---|---|
| BMI088 (U2) | SPI0, alone | **10 MHz** (25 pF on SDO; BST-BMI088-DS001 table 12) | 0 or 3 (auto) | 9.375 MHz (150 / 16) | accel reads need the dummy byte |
| TMF8829 (U4) | SPI1, shared | **20 MHz** (DS001140 fSPI, tSPI_H / L >= 20 ns) | **0** | 18.75 MHz (150 / 8) | first command selects SPI; MISO Hi-Z when CSN high |
| PMW3901 (U5) | SPI1, shared | **2 MHz** (fSCLK, 50 % duty) | **3** (data out on SCLK falling, in on rising) | 1.97 MHz (150 / 76) | throughput set by the waits (tSRAD 35 us, tSWW / tSWR 45 us, tSRW / tSRR 20 us), not the clock; MISO Hi-Z 500 ns after NCS high |
| BMP581 (U3) | SPI0, shared with the BMI088 (since 4 Dec; was I2C0) | **12 MHz** SPI (I2C 1 MHz Fm+, I3C 12.5 MHz; BST-BMP581-DS004 table 4) | 0 or 3 | 9.375 MHz (the BMI088's setting) | powers up in I2C / I3C mode, the first CSB falling edge switches it to SPI; 1 us CSB high between a write and a read of DRIVE_CONFIG / INT_CONFIG / NVM_DATA; R1 holds CSB high while the Pico boots |

SPI1 is shared: the driver sets format **and** speed before each chip-select (TMF8829 mode 0 @ 18.75 MHz, PMW3901
mode 3 @ 1.97 MHz), with both CS high while it switches (SCLK idle level changes with CPOL). Traces of a few cm need
no series termination at these speeds.

## Open items

- [x] **PMW3901MB-TXQT source** (user, 3 Dec): **LCSC C43496881** (PixArt, COB-28). The uploaded datasheet is
      identical to `../Materials/PMW3901MB-TXQT_PixArt_datasheet.pdf` (v1.00, 20 Mar 2017).
- [ ] **LN03-ZSZ lens assembly**: the datasheet orders it separately from the COB. **Assumed included** with LCSC
      C43496881 (user, 3 Dec); if not, find a lens source before ordering. Footprint: 28-pin COB + lens outline from the PixArt datasheet (Fig. 7).
- [x] **ToF kept: TMF8829** (user 4 Dec) after checking ST alternatives: VL53L8CX (I/O 1.2 / 1.8 V only, abs max
      1.98 V: needs level translation from the 3.3 V Pico), VL53L7CX and VL53L5CX (3.3 V I/O, same LGA16 footprint and
      pinout, but **I2C only**, 15 Hz at 8x8, 3.5 / 4 m). The TMF8829 stays on SPI1 and can run as a simple 8x8 sensor:
      `CMD_LOAD_CFG_8X8` (5.7 m), `_LONG_RANGE` (11 m), `_HIGH_ACCURACY`; up to 60 Hz at 8x8; 50 mW low-power preset
      (30 Hz / 5 m) vs 340 mW default (DS001140 Table 6, power table).
- [x] **PAW3903E1-TXQT + L214-ZSZ lens** (PixArt, datasheet v1.00 20 Jul 2018 in `../Materials`, checked 4 Dec):
      low-light successor of the PMW3901 in the same 6 x 6 mm 28-pin package. **SPI mode 3, fSCLK <= 2 MHz** (RP2350
      1.97 MHz, SPI1 settings unchanged); waits tSWW 10.5 us, tSWR 6 us, tSRW / tSRR 1.5 us, tSRAD 2 us, tBEXIT 500 ns,
      tNCS-SCLK / tSCLK-NCS 120 ns (PMW3901: 45 / 45 / 20 / 35 us). Product ID 0x49 / inverse 0xB6 = the PMW3901's
      register map. Supplies VDD 1.8-2.1 V, VDDIO 1.8-3.6 V (VDDIO >= VDD): our 1V8 / 3V3 fit. Pinout = PMW3901 pin for
      pin (1 / 21 / 29 GND, 2 VDD, 3 VDDIO, 4 VREG, 7 NRESET, 15 MOTION, 16-19 SPI) **except pin 20 = LED_N** (input,
      active low; NC on the PMW3901; the reference schematic Fig. 7 draws it to GND, Appendix A is not in this brief).
      Land pattern Fig. 3: 0.65 mm pitch, pads 0.35 x 0.70 (mask 0.45 x 0.75), centre pad 2.40 x 1.90 = our footprint
      (pads 0.35 x 0.60). Lens 3.08 mm total height, 6 mm frame, 80 mm to infinity, 126 fps (modes 0 / 1), 50 fps
      (mode 2, 9 lux), 6 mA. **Done 4 Dec: U5 pad 20 tied to GND, the board takes either sensor** (symbol pin
      20 "NC/LED_N"; schematic block and silkscreen "U5 PMW3901/PAW3903"). Switching needs the L214-ZSZ lens (0.8 mm
      taller: 3.08 mm) and the PAW3903 start-up register sequence.
- [ ] Future upgrade: PAA3905E1-Q (unavailable on 3 Dec 2026); keep the flow-sensor area and SPI1 / FLOW_CS ready.
      SPI checked 4 Dec (PX4 driver `src/drivers/optical_flow/paa3905`, PixArt_PAA3905_Registers.hpp / paa3905_main.cpp;
      the datasheet host was not reachable from here): **mode 3, 2 MHz** (RP2350: 1.97 MHz), as the PMW3901, so the
      SPI1 settings carry over. Waits much shorter: tSWW 10.5 us, tSWR 6 us, tSRW / tSRR 1.5 us, tSRAD 2 us (PMW3901:
      45 / 45 / 20 / 35 us); product ID 0xA2; 126 fps in modes 0 / 1, 50 fps in mode 2. To confirm from the PixArt
      datasheet (v1.0, 5 Jul 2022) when it is in `../Materials`: fSCLK, supplies, footprint.
- [ ] Bottom-side layout: both optical parts need a clear view of the ground, away from the frame's motors and the
      FC stack spacers; the TMF8829 needs the ams OSRAM optical design guide (no cover glass on the drone).
- [x] **Placement follows the 7 Dec schematic** (7 Dec): edge-only Pico, SW1 / R10 gone, every resistor at the Pico pad
      of its GPIO in the rows under the pad rows (2.56 mm pitch: 1.0 mm courtyard gaps), R13 under J1.6, R5 1.9 mm in
      from the rear ear, R8 + R7 (SENS_EN pull-down, user 7 Dec) in a row behind C9 (2 mm from U4 / U5);
      **LDO option B** (user 7 Dec): U6 row on the top cap row, C17 1 mm from C11 (1V8 air wire 33.9 -> 25.1 mm;
      `LDO=rear` rebuilds the old corner position). `layout_check.py`: flip180 none, 0 gaps < 0.5 mm, nothing within
      2 mm of a sensor, 0 vias under parts; DRC 0. Picture: `docs/placement_resistors_ldo.png`.
- [x] **Silkscreen as FC v01** (user 7 Dec): rule-31 sizes (values / pin names 0.7, IC / connector names 1.0, notes 1.2
      bold, board title 3.0 bold; the 4 Dec "Compact" table is gone), GND / VSYS at the J1 / J2 power pins, TOP / FRONT >
      on the top, BOTTOM / < FRONT and the title `FC V02` (vertical, rear strip) on the bottom; U5 name shortened to
      `U5 PMW3901` (no 1.0 mm spot for `/PAW3903`). R7 + R8 now a pair in the bottom resistor row (pads 11 / 12).
      Capacitor / L1 values (agreed exception for this design, 7 Dec): 0.5 mm text, 0.15 stroke, vertical on the
      part's left like the resistors (rule 27), so they fit the 1.0 mm cap-row gaps. 47 labels placed cleanly. Pictures: `docs/silk_bottom.png`, `docs/silk_top.png`.
- [x] Re-route (user 7 Dec): 4 layers, In1 solid GND plane; F / In2 / B routed, each with a GND pour (In2 also carries
      the 3V3 strip). Order per ROUTING_GUIDELINES.
  - [x] **Step 2, decoupling caps** (`routes_fc2.py`, hand copper on B): C8 -> TMF8829 VDDD (pin 14), C11 -> PMW3901 VDD
        (pin 2, under the 3V3 bar), PMW3901 VREG pin 4 -> C15 -> C14, C18 -> BMP581 VDDIO (from the pin 1 / 10 junction,
        as C3), C4 - L1 - C2 bar (3V3_SENS), C2 -> BMI088 VDDIO pin 11 (via + In2 + via: the SPI escapes box pin 11 in on
        B; the one exception to 'no via between pin and cap'); LDO: 3V3 via -> C16 -> VIN, EN tied to VIN under the body,
        GND pin 2 + C16 pad 2 to one hand via (the fan-out had no spot), VOUT -> C17 -> C11. Already there: C1, C3, C5 /
        C6 / C7 / C9 / C10, C12 / C13. Cap GND pads: plane fan-out vias to In1. DRC 0, vias under parts 0.
        Picture: `docs/routing_decoupling.png` (bottom view, B blue, In2 orange).
  - [x] **3V3 star + wider 3V3_SENS** (user 7 Dec): the In2 3V3 strip is split at the Pico 3V3 via (-17.6, 7.3) into the
        trunk (`V3_STRIP`: ToF top / bottom, camera VDDIO, LDO input) and a separate IMU feed (`V3_IMU`, joined by a
        0.5 mm In2 track at the via only) to the L1 input, so the ToF's ~117 mA ranging pulses share no copper with the
        IMU / barometer supply. C4 - L1 - C2 3V3_SENS bar 0.3 -> 0.8 mm. DRC 0 with the zones filled (the old In2 edge
        error went with the trunk's rear stub).
  - [x] **1V8 rail** (user 7 Dec): U6 VOUT -> C17 -> C11 -> PMW3901 VDD on B, then a 0.4 mm In2 track under the 3V3
        trunk (y 4.6, via to via) to the C8 -> TMF8829 VDDD column (load < 110 mA). 1V8 fully connected, DRC 0.
  - [x] **3V3_SENS rail** (7 Dec): L1 -> C4 -> up to C1 (BMI088 VDD) and along y -5.47 to C18 (BMP581; the x -19
        column on to pins 1 / 10 and C3), 0.5 mm; each lands on its cap. The In2 IMU feed (`V3_IMU`) moved off the B
        3V3_SENS copper (In2 sits next to B: unfiltered 3V3 under the filtered rail would bypass L1): a 1 mm column at
        x -17.6 .. -16.6, crossing the rail once at right angles.
  - [x] Camera centre pad U5.29: 0.25 mm track to GND pin 20 (its fan-out via). Plane fan-out: no failures.
  - [x] **Sensor I/O via stubs** (user 7 Dec): every used sensor pin ends in a stub + via (`routes_fc2.py`): ToF
        EN / INT / MOSI / CS staggered at x 10.75 / 11.6 (3V3 trunk notch branch narrowed to x 12.2 .. 13.6), ToF
        MISO / SCK at x 6.95, camera SPI row alternating y -3.75 / -4.65, camera NRESET, barometer stub ends. ToF GND
        pin 11 (boxed in) tied to its GND pad 18. No via on the Pico 2 W underside test pads (TP1-6, SWD; checked).
  - [x] **SPI** (7 Dec): SPI0 / SPI1 SCK, MOSI, MISO and the five CS lines by `router.py` (SCK first), all on the
        first pass; frozen in `tools/routes_fc2_spi.json` (loaded as fixed copper after the plane fan-out, so later
        steps keep it). Router input now carries the In2 3V3 strips (areas), the part courtyards (via keep-outs) and the
        Pico test pads (F keep-outs). DRC 0, vias under parts 0, both 3V3 strips one piece each, fan-out complete.
  - [x] **VSYS** (7 Dec, by hand): J2.5 / J2.6 -> In2 0.6 mm along the -y edge (y -13.6 inside the J2 bump, -12.4
        past it) and up the rear edge (x -25.5) -> via under Pico pad 39. The router's shortest path ran beside the BMI088
        and under the L1 / 3V3_SENS row; this one keeps >= 4 mm from every sensor.
  - [x] **DShot + control** (7 Dec): DShot 1-4 through R3-R6 (`routes_fc2_dshot.json`), then the pull-up 3V3 ends,
        SENS_EN, PI_INT, TOF_INT, IMU_INT_GYR, ON1-4, CHG_PG, BOOST_EN, UART0 (`routes_fc2_ctrl.json`), all first
        pass, frozen. Router edge margin 0.4 -> 0.5 mm (the board rule). All nets but GND connected (GND: pours);
        DRC 0 with the zones filled, vias under parts 0, no via on the Pico test pads.
        Pictures: `docs/routing_signals_top.png` (F), `docs/routing_signals_bottom.png` (B + In2, bottom view).
  - [x] **GND pours** (`gen_fc2.py finish`, 7 Dec): GND pour on F / In2 / B round the copper, solid In1 plane, 80
        stitching vias (kept out of the B courtyards, the Pico test pads and the In2 3V3 strips), J1 / J2 GND pins solid
        to the pours. Via pruning off for this board (it judged pour islands on F / B only and removed the vias that fed
        In2, leaving the rear half of In2 unpoured). **DRC with the project rules: 0 errors, 0 unconnected, 0 footprint
        errors, 0 warnings** (silk text minimum 0.5 mm for this board, user 7 Dec: the agreed cap values). The committed
        `.kicad_pro` is now the generated one (it was a stub: KiCad would have checked against default rules).
        Pictures: `docs/Drone_1S_FC_v02_layers.png` (all four layers, current), `docs/routing_bottom_silk.png`.
  - [x] Silk against the copper: approved as is by the user (7 Dec), no re-run.
  - [x] **Routing review** (`tools/routing_review.py`, against `docs/routing_guidelines/ROUTING_GUIDELINES.md`):
    - SPI stubs (rule 2): branched, not daisy-chained. Longest stub 20 mm (SPI0_MOSI to U3). At 2 ns edges a stub
      matters from about 50 mm, so this is acceptable.
    - Return path (rule 14): length not over GND on the reference layer: SPI0_MOSI 7.9 mm, SPI0_MISO 12.3,
      SPI1_MOSI 11.4 (In2 over B gaps), SPI1_MISO 6.0, IMU_CS_ACC 8.2. DSHOT1 runs 5.5 mm on B straight over the
      In2 BOOST_EN track.
    - GND vias (rule 14): 11 of 21 fast-line vias have no GND via within 1.5 mm (worst 2.8 mm, SPI0_SCK at -9.3,-3.0).
    - 3W (rule 15): only pin escapes come closer than 0.6 mm. The worst is SPI0_MISO / SPI0_MOSI, 3.0 mm in total
      with a 0.30 mm gap, at the BMP581 and BMI088 0.5 mm-pitch pins. The first version of the check reported a
      4.9 mm SPI0_MISO / SPI0_SCK run on F; that was a measuring error (it printed the segment length, not the
      parallel run).
    - Rule 18 (3V3_SENS >= 2 mm from clocks / DShot): BMP SCK stub 0.92 mm (pins 0.25, unavoidable), DSHOT3_MCU 1.78.
      Everything else >= 4.7 mm.
    - In2 / B tracks crossing 3V3_SENS on the adjacent layer: IMU_CS_ACC 0.8, IMU_CS_GYR 0.2, SPI0_MISO 1.8,
      SPI0_MOSI 0.9 mm.
    - Power widths OK. In1 has no tracks.
  - [x] **Review fixes** (user 7 Dec; DRC 0 errors, 0 unconnected; silk unchanged):
    - GND vias: 7 added next to signal vias (`routes_fc2.py`). Signal vias without a GND via within 1.5 mm went from
      11 to 7. The remaining 7 are at 1.5-2.6 mm, with no free spot nearer; the solid In1 plane is under all of them.
    - DSHOT1: the In2 BOOST_EN track moved from y 13.2 to y 13.8 (`routes_fc2_ctrl.json`). It no longer runs under
      DSHOT1 (5.5 mm stacked before, now one 0.6 mm crossing), so DSHOT1 has GND pour under it on In2.
    - DSHOT3_MCU: the via moved 0.4 mm into the U1.4 pad (`routes_fc2_dshot.json`). It is now 2.18 mm from
      3V3_SENS (was 1.78; the rule asks for 2 mm).
    - SPI0_MOSI at the BMI088: the escape turns 45 deg right after the pad, parallel to MISO (gap 0.29 -> 0.5 mm).
    - Left as is: SPI lines on In2 over gaps in the B pour (SPI0_MISO 12.3 mm, SPI1_MOSI 11.4, SPI0_MOSI 8.2,
      IMU_CS_ACC 8.2 mm). Fixing those means rerouting the SPI step.
    - Left as is: the BMP SCK stub 0.92 mm from 3V3_SENS (pins 0.25 mm apart).
  - [x] **OSH Park 4-layer check** (`tools/fab_check.py`; limits 5 / 5 mil trace / space, 10 mil drill, 4 mil ring,
        15 mil copper to edge, 1 oz outer / 0.5 oz inner, 1.6 mm). 0 failures:
    - Tracks are at least 0.20 mm, and the clearance rule is 0.15 mm with 0 DRC violations.
    - All vias are 0.6 / 0.3 mm (ring 0.15): 185 at the check, 192 after the review fixes. PTH holes are 0.9 mm (ring 0.225). NPTH: 4 x 2.2 mm M2 holes.
    - Nearest copper to the outline is 0.400 mm (GND pour). The Pico pads are 0.57 mm in.
    - Mask web at least 0.20 mm (U5). Pad mask expansion 0 (0.05 on 28 pads).
    - Inner 0.5 oz copper: the In2 VSYS track (0.6 mm) carries 0.5 A at a 10 C rise, against 0.3 A needed;
      3V3 0.30 A against 0.25 A.
    - 8 GND vias sit in U1 GND castellation pads. They are open (not tented), so a little solder wicks in when the
      Pico is hand-soldered.
    - Warning: the rule-27 silk boxes are 0.10 mm wide and the J1 / J2 outlines 0.12 mm, under OSH Park's ~5 mil
      (0.127 mm) line. They may print thin or broken; the text (0.15 mm stroke) is fine. Widening the boxes to 0.13 mm
      eats into the 1.0 mm cap-row gaps.
    - The .kicad_pcb has no stack-up defined. OSH Park's stack-up is fixed (prepreg 0.17 mm, core 1.2 mm), so the
      file doesn't need one.
- [x] **Fabrication outputs** (7 Dec): `../fabrication/fc_v02/` (see its README).
  - OSH Park 4-layer Gerber zip, bottom stencil, and a top stencil (Pico pads, only for a reflowed Pico).
  - DRC report: 0 / 0 / 0.
  - Assembly layouts: `docs/*_assembly_hand.pdf` (values) and `*_assembly_machine.pdf` (designators).
  - Machine-assembly BOM + CPL: `tools/export_assembly_fc2.py`, 35 SMD parts, all on the bottom.
  - Layer and schematic PDFs.
  - Here: layer sheet `docs/Drone_1S_FC_v02_layers.png` and 3D renders `docs/render/Drone_1S_FC_v02_render_*.png`.
  - Clean-up: removed the superseded renders (`docs/render/r3d_*`, `docs/render_3d_*`), the pre-routing air-wire
    pictures (`placement_bottom`, `L1_connections`, `power_connections`) with `tools/show_l1.py`, the old schematic
    export (the current one is in the fab docs) and `routing_layers.png` (replaced by the layer sheet).
- [x] 1.8 V LDO part choice (from 3V3, < 150 mA): TLV70218DBV (U6).
