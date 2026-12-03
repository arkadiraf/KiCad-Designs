# Drone 1S flight controller v02 (design in progress)

Successor of the v01 FC (`../FC/`, `../tools/fc_design.py`; v01 files and fab outputs stay as they are). v02 puts an
**optical-flow sensor** and a **multi-zone time-of-flight sensor** on the FC itself, both on SPI, both on the bottom
side facing the ground, and drops the Crazyflie Flow deck headers.

## Decisions (user, 3 Dec 2026)

| Topic | Decision |
|---|---|
| Flow sensor | **PixArt PAA3905E1-Q** on the FC bottom (datasheet still needed, see open items) |
| ToF sensor | **ams OSRAM TMF8829-1A** (OLGA-18, 5.7 x 2.9 x 1.5 mm), Digi-Key `4991-TMF8829-1AOLGA18LFT&RDPCT-ND` (cut tape) |
| Flow deck headers P1 / P2 | **Removed**: the on-board sensors replace the deck |
| Sensor power | From the **Pico 2 W 3V3(OUT)** + one **1.8 V LDO** (TMF8829 VDDD, PAA3905 core if it needs 1.8 V) |
| Project | New folder `FC_v02/`, SparkFun-style schematic generator (as `Pico2W_TestBoard`) |
| Everything else | As v01: Pico 2 W castellated on top, BMI088 on SPI0, BMP390 on I2C0, board-to-board J1 / J2 to the frame, DShot series resistors, BOOTSEL, SWD |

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
| PAA3905 | TBD from its datasheet (PMW3901: 9 mA) |
| BMI088 + BMP390 + pull-ups | ~6 |
| **Total** | **~150-230 peak**, inside 300 mA; a bulk capacitor at the TMF8829 covers the ranging pulses |

The RT6154 is a buck-boost, so 3V3 holds down to a nearly empty 1S cell: better than an LDO from VSYS.

## Pin plan (draft, Pico 2 W GPIOs)

| GPIO | v01 | v02 |
|---|---|---|
| GP10 / 11 / 12 | SPI1 to the Flow deck | **SPI1 SCK / MOSI / MISO: PAA3905 + TMF8829** (different SPI modes: the driver sets the mode per chip-select) |
| GP26 | FLOW_CS (deck IO_3) | **FLOW_CS** (PAA3905 NCS) |
| GP9 | spare | **TOF_CS** (TMF8829 CSN) |
| GP0 | spare | **TOF_EN** (shutdown / hard reset; pull-down keeps it off until firmware starts it) |
| GP1 | MOTOR_PG (spare input, frame has no PG) | **TOF_INT** (open drain, 10 k pull-up; J2.7 no longer wired to the Pico) |
| GP20 / 21 | I2C0: BMP390 + deck VL53L1X | I2C0: BMP390 only |
| others | unchanged | unchanged (SPI0 BMI088, DShot, ON1-4, BOOST_EN, CHG_PG) |

No GPIO is left for PAA3905 MOTION / NRESET: NRESET gets a pull-up, MOTION is polled over SPI (to be confirmed
against the PAA3905 datasheet).

## Open items

- [ ] **PAA3905E1-Q datasheet** (pinout, supplies, SPI mode / speed, LED drive, land pattern, lens / aperture) and a
      **source** (PixArt parts are not stocked at Digi-Key).
- [ ] Bottom-side layout: both optical parts need a clear view of the ground, away from the frame's motors and the
      FC stack spacers; the TMF8829 needs the ams OSRAM optical design guide (no cover glass on the drone).
- [ ] 1.8 V LDO part choice (from 3V3, < 150 mA).
