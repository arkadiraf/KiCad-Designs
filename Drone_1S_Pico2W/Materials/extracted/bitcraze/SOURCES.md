# Bitcraze and sensor sources (stage 3, sensors)

Copied from public GitHub repositories. Bitcraze designs are open (schematics are CC-BY-NC-SA 4.0
per their title blocks); the files here are reference excerpts, not part of this design.

| File | From | What it gives |
|---|---|---|
| flow-deck-v2-mechanics.png, flow_deck_v2_585px.jpg | bitcraze/hardware @ 8207400, src/products/flow-deck-2/datasheet | Flow deck v2: 27.940 x 21.079 mm, 4 mm overall, 1.6 g; FRONT along the connector rows, pin 1 at the front; sensors on the underside |
| (link) flow-deck-v2-reva.pdf | same, electronics/ | Pin use: PMW3901 SPI on right 3-5, CS = IO_3 (left 8); VL53L1x I2C left 4-5; VCC left 1; VCOM right 9 -> TLV70218 1.8 V; GND left 10; DS28E05 on OW (right 8); RESET/MOTION/GPIO1 not fitted |
| female-connector-mechanics.png | bitcraze/hardware, female-deck-connector | Female deck connector: SMD, 20.5 x 2.0 x 2.1 mm, 2.00 mm pitch, pads 0.89 x 2, 5.4 mm overall |
| short-and-medium-pins-mechanics.png | bitcraze/hardware, short-and-medium-pins | Pins 0.5 mm sq, 2.00 mm pitch: short 9-2-2 mm, medium 15-2-2 mm (long: 15-4-6, 19-2-4) |
| flow-breakout-mechanics.png | bitcraze/hardware, flow-breakout | PMW3901 (U4) as a 28-pad 6 x 6 mm COB with exposed pad |
| (link) crazyflie_bolt_1_1_revh.pdf | bitcraze/hardware, crazyflie-bolt-1_1/electronics | IMU sheet: BMI088 on SPI (PS=GND), INT1->INT_ACC, INT2+INT3->INT_GYR, 100n; BMP388 on I2C (CSB, SDO to VDD), 100n; IMU supply VCCA = LP2985-30 + 1 uH + 4.7 uF |
| (link) template.kicad_pcb | bitcraze/crazyflie2-exp-template-electronics @ c8f9a2e | Deck rows 22.0 mm apart, 1x10 2.00 mm |
| long-pins-15-4-6-mechanics.png, long-pins-19-2-4-mechanics.png | bitcraze/hardware, long-pins_15-4-6mm / long-pins_19-2-4mm (3 Dec) | Long pins 0.5 mm sq, 2.00 mm: 15-4-6 mm (SKU 114992164), 19-2-4 mm (SKU 100061450), 2 A |
| expansion_port_pinout_bitcraze_io.png | bitcraze.io "Expansion decks" page, screenshot by the user (3 Dec) | Pinout plus limits: Crazyflie 2.x is a **3.0 V system** (3.3 V compatible), **VCC max 100 mA**, **VCOM max 1.0 A**, IO pins 5 V tolerant except PA5 and the NRF51 pins |
| ../../bitcraze_breakout_deck_datasheet_rev1.pdf | Bitcraze Breakout deck datasheet rev 1 (SKU 114990111), uploaded by the user (3 Dec) | All 20 expansion pins named on one drawing: P1 1 VCC, 2 RX1, 3 TX1, 4 SDA, 5 SCL, 6-9 IO1-IO4, 10 GND; P2 1 TX2, 2 RX2, 3 SCK, 4 MISO, 5 MOSI, **6 N_IO1, 7 WKUP**, 8 OW, 9 VCOM, 10 VUSB (= Flow deck schematic and `design.py` DECK_RIGHT; the older web pinout image labels 6 / 7 N_IO_2 / N_IO_1); SOT-23 1-wire ID footprint; 27 x 28 x 4 mm |
| datasheets/*.md | bitcraze/hardware `src/products/*/datasheet/index.md` (3 Dec) | Bitcraze sells the deck connectors only under its own SKUs, no manufacturer part number: female deck connector SKU 110990442 (10 pos, 1.5 A, 20 x 2 x 3 mm), short / medium pins SKU 110991926 (9-2-2 / 15-2-2 mm, 0.5 mm, 2 A), long pins (above); Bolt 1.1 datasheet (kit ships 2 short + 2 long male deck connectors loose) |

Sensor packages (Bosch site blocked from the build container; cross-checked):

| Part | Body | Source |
|---|---|---|
| BMI088 | 4.50 x 3.00 x 1.00 mm, LGA-16, 0.5 mm | Bosch STEP model BMI088.STEP (bit-bots/bitbots_imu_dxl electronics/imu_module/lib); pads: ../sensor_footprints/ardupilot_bmi088.kicad_mod (ArduPilot/Schematics HKUST NxtPX4v2) = bit-bots |
| BMP388 | 2.00 x 2.00 x 0.75 mm, LGA-10, 0.5 mm | STEP model SENSORM-SMD_BMP388.STEP (atopile/packages, LCSC); pads: ../sensor_footprints/openaxes_bmp388.kicad_mod (OpenAXES-IMU/OpenAXES), numbering = atopile (LCSC) |
| VL53L1x | 4.90 x 2.50 mm | KiCad library Sensor_Distance:ST_VL53L1x (F.Fab) |
| PMW3901 | 6 x 6 mm COB | Flow breakout layout (above); cbraissant/KiCad_Library COB-28_EP_6x6 |

Still to check against the manufacturer datasheets: BMI088 pin 1 / numbering, PMW3901 and VL53L1x
heights, supply ranges at 3.3 V, and the fields of view (42 / 27 deg used in the model).
