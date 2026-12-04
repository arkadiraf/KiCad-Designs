# Drone 1S flight controller v02 (design in progress)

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
| Everything else | As v01: Pico 2 W castellated on top, BMI088 (+ BMP581 since 4 Dec) on SPI0, board-to-board J1 / J2 to the frame, DShot series resistors, BOOTSEL, SWD |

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

## Pin plan (draft, Pico 2 W GPIOs)

| GPIO | v01 | v02 |
|---|---|---|
| GP10 / 11 / 12 | SPI1 to the Flow deck | **SPI1 SCK / MOSI / MISO: PMW3901 (mode 3, <= 2 MHz) + TMF8829 (mode 0, <= 20 MHz)**: the driver sets mode and speed per chip-select |
| GP26 | FLOW_CS (deck IO_3) | **FLOW_CS** (PMW3901 NCS) |
| GP9 | spare | **TOF_CS** (TMF8829 CSN) |
| GP0 | spare | **TOF_EN** (shutdown / hard reset; pull-down keeps it off until firmware starts it) |
| GP1 | MOTOR_PG (spare input, frame has no PG) | **TOF_INT** (open drain, 10 k pull-up; J2.7 no longer wired to the Pico) |
| J2.7 / J2.9 / J2.10 | MOTOR_PG / USB_DP / USB_DM (USB from TP2 / TP3 under the Pico) | **GND / UART0_TX / UART0_RX** to the Pi Zero via the frame J7 (user 4 Dec: hand-solder only the castellated edge, no pad under the module). **UART0 GPIOs to assign** (GP0 / GP1, with the ToF EN / INT moves: next step) |
| GP20 | I2C0 SDA: BMP390 + deck VL53L1X | **spare** (open; the only free GPIO) |
| GP21 | I2C0 SCL | **BARO_CS** (BMP581 CSB on SPI0, 10 k pull-up R1) |
| others | unchanged | unchanged (SPI0 BMI088, DShot, ON1-4, BOOST_EN, CHG_PG) |

No GPIO is left for the PMW3901 MOTION / NRESET: NRESET gets a pull-up (as on the Flow deck, where RESET and MOTION
are not fitted), MOTION stays open and the firmware polls the motion burst over SPI.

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
- [ ] 1.8 V LDO part choice (from 3V3, < 150 mA).
