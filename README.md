# KiCad-Designs
KiCad Design Projects

| Project | Description |
|---|---|
| [Pico_Alvik_Adapter](Pico_Alvik_Adapter/) | Raspberry Pi Pico W carrier in Arduino Nano form factor, replaces the Nano ESP32 in the Arduino Alvik robot |
| [Drone_1S_Pico2W](Drone_1S_Pico2W/) | 1S toothpick drone: 2 mm PCB frame / power board (from the OpenSCAD 1S_PiZero frame) and a Pico 2 W flight-controller module. Frame (4 layers), FC v01 and Qwiic deck **routed, fabrication outputs ready** (OSH Park, 6 Dec 2026); FC v02 (sensors + flow on one board) **routed, fabrication outputs ready** (OSH Park, 7 Dec 2026) |
| [PicoBalancer](PicoBalancer/) | Two-wheel self-balancing robot: Pico W / Pico 2 W on sockets, 2 x 18650 (1S2P), BNO086, 2 x MP6550, BQ25606 USB-C charger, TPS61235P 5.1 V boost. 2 layers, 60 x 200 mm. **Routed, fabrication outputs ready** (OSH Park, stencil, assembly PDFs; 6 Dec 2026) |
| [Pico2W_TestBoard](Pico2W_TestBoard/) | Bring-up board for the current designs: Pico 2 W + BMI088 / BMP581 / BNO086 + Flow deck v2 headers, BQ25606 charger, Pico switch, 5.1 V boost and one frame ESC channel with MCP6C04 current sense and a 1203 motor arm (top), 18650 holder (bottom), 4 layers. First board in the SparkFun schematic style. **Routed, fabrication outputs ready** (OSH Park 4-layer, Digi-Key BOM; 2 Dec 2026) |
| [Libraries](Libraries/) | Shared KiCad symbols and footprints for reuse across designs (KD_Power: BQ25606, TPS22997, TPS22810DBV, TPS61235P; KD_Sensors: BMI088, BMP388; KD_Modules: Pico 2 W; KD_Connectors: Bitcraze deck socket; KD_Mechanical: NPTH mounting holes) |

## Ordering (all projects)

One Digi-Key order covers every board: `python Orders/combined_order.py <cart.xlsx> [boards=5]` reads each project's
`fabrication/BOM_DigiKey.csv` (and the Pico_Alvik_Adapter parts list), multiplies by the board count and checks the
cart export, writing `Combined_DigiKey_order.xlsx` next to it (need per project, cart quantity, OK / EXTRA / SHORT /
MISSING / not in any BOM, lines to add, parts bought elsewhere). Order of 28 Nov 2026 (5 of each board, Pico 2 W / Pico W from Mouser): [Orders/2026-11-28/](Orders/2026-11-28/).
Stock passives (0603 R / C sample book, 0805 LEDs) for all boards: `python Orders/stock_passives.py [boards=5]` ->
`Stock_passives.xlsx` (checklist with a Have column) and `Stock_passives.md`.

## Design rules (all projects)

* **Passives:** chip resistors and capacitors are **0603**. Bulk capacitors (10 µF and up, or where the
  voltage rating needs a bigger case) are **0805 or 1206**. No 0402 or smaller: the boards are
  hand-assembled. Exceptions (e.g. a current-sense or power resistor in a larger case) must be
  stated next to the part in the project's `design.py`.
* **LEDs:** 0805 (`LED_SMD:LED_0805_2012Metric`). `Drone_1S_Pico2W/tools/check_bom.py`
  enforces this rule. Copy it into new projects.
* **Shared parts:** custom symbols and footprints go in [Libraries](Libraries/), not project-local
  libraries, so later designs can reuse them.

Workflow for new projects (design-as-code generators, checks, manufacturing outputs): see [AGENTS.md](AGENTS.md).
Schematic style (block layout, power path, net labels): see [docs/schematic_style/SCHEMATIC_STYLE.md](docs/schematic_style/SCHEMATIC_STYLE.md).
Routing guidelines (power widths per current, fast lines, analog keep-away): see [docs/routing_guidelines/ROUTING_GUIDELINES.md](docs/routing_guidelines/ROUTING_GUIDELINES.md).
