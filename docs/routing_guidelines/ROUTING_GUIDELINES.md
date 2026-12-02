# Routing guidelines

How the boards in this repository are routed, in the order they are routed:

0. **Datasheet pattern round each IC**: the copper of the IC's recommended layout (hot loop, SW node, local power
   areas, the short links from its pins to its own caps, inductor and control parts), IC by IC (section 0).
1. **Power paths**: battery, charger, regulators, motor / ESC current. Width sized for the current.
2. **Decoupling caps**: each cap to its IC pin (and its GND via), right after the main power path (section 1.4).
3. **Fast data lines**: SPI, USB, DShot, crystals.
4. **Analog paths**: ADC inputs, current-sense, filtered sensor supplies, kept clear of noisy copper.
5. **Regular signals**: everything else.

Each section gives the rules, then how the generators and `router.py` apply them. The worked example is
[Pico2W_TestBoard](../../Pico2W_TestBoard/) (section 6). Placement comes first and decides most of this: see
[PLACEMENT_GUIDELINES.md](../placement_guidelines/PLACEMENT_GUIDELINES.md) before routing.

**Stack-up assumed** (OSH Park 4-layer, as the frame): 1.6 mm, **1 oz (35 µm) outer**, **0.5 oz (17 µm) inner**,
L1 F.Cu, L2 In1 GND plane, L3 In2 power plane (BAT), L4 B.Cu. Two-layer boards: 1 oz both sides, GND pours.

---

## 0. Datasheet pattern round each IC (routed first)

Placement put each IC's parts where its datasheet layout example shows them (PLACEMENT_GUIDELINES rule 9); routing
starts by drawing that example's copper, before any other net, so nothing routed later can take its room:

* **What:** for each IC with a layout example (regulators, chargers, switchers, load switches, current-sense amplifiers,
  crystals), the copper the figure shows: the hot loop (input cap -> switch -> GND), the SW node to the inductor, the
  local power areas (VIN / VOUT / PMID / SYS ...), each pin's short link to its own cap or control part (BTST, REGN,
  CC / COMP, FB, EN pull-down, CT, VREF), the AGND / PGND joins and the GND vias the figure places. Pins that leave
  the IC's circuit (to another block) end in a stub or via at the pattern's edge; the later steps carry them on.
* **How:** as zones, hand tracks and vias computed from the placed pads (`charger_zones()`, `boost_zones()`,
  `frame_copper()`, `esc_layout()` in `Pico2W_TestBoard/tools/gen_pcb.py`), so they follow the parts when placement
  changes; the router sees them as fixed copper. Map the figure onto the IC's orientation pin by pin, as for placement.
* **Check** each pattern against its figure before step 1 (a close-up render of the copper per IC), and the escape of
  every pin that leaves the pattern (a pin boxed in by the pattern's copper means the pattern or the placement is
  wrong: test board, TPS61235P CC pin, 2 Dec).
* ICs without a layout example (sensors, MCU modules): their decoupling caps are routed in step 2.

**After every routing step** run `layout_check.py --opt` on the board with that step's routes fixed (`TB_FIXED`) and
keep **vias under parts at 0**: the router does not know the part envelopes, so a via it drops under a module or a
connector is moved by hand (test board step 1: two VSYS vias under J2 and the Pico, moved beside them, 2 Dec). A pin
boxed in by its neighbours' fan-out vias gets the vias staggered outward, not a route under the part's body
(BMI088 pin 3 between GND pins 2 / 4).

## 1. Power paths

### 1.1 Width for the current

IPC-2221 (I = k · ΔT^0.44 · A^0.725, k = 0.048 outer / 0.024 inner, A in mil²), conservative for short runs:

| Current | Outer 1 oz, ΔT 10 °C | Outer 1 oz, ΔT 20 °C | Inner 0.5 oz, ΔT 20 °C |
|---|---|---|---|
| 0.5 A | 0.12 mm | 0.08 mm | 0.39 mm |
| 1 A | 0.30 mm | 0.20 mm | 1.0 mm |
| 2 A | 0.78 mm | 0.51 mm | 2.7 mm |
| 3 A | 1.37 mm | 0.90 mm | 4.7 mm |
| 5 A | 2.8 mm | 1.8 mm | 9.5 mm |
| 7 A | 4.4 mm | 2.9 mm | 15 mm |
| 10 A | 7.2 mm | 4.7 mm | 25 mm |

Rules:

1. **Size every power net from its real current** (continuous, and the peak with its duration). Write the current next
   to the net in the design file (`POWER_NETS` / `WIDTHS` with a comment), not just a width.
2. **Up to ~1 A: tracks** (0.4-0.5 mm minimum for power, even when IPC allows less: voltage drop and robustness).
   **1-3 A: wide tracks** per the table (20 °C column) or a zone. **Above 3 A: solid zones / pours**, never a track:
   at 7 A a track would be ~3 mm wide anyway, and a zone also takes the heat out of the parts.
3. **Inner 0.5 oz layers carry current only as full planes** (In2 BAT): a track there needs ~5x the outer width.
4. **Vias carry ~1 A each** (0.6 / 0.3 mm via, 25 µm plating: 0.9 A at ΔT 10 °C, 1.2 A at 20 °C). Use **at least one
   via per amp** where current changes layer, in a field next to the pad, and more on the high-current contacts.
   Examples: 18650 holder + contact 64 vias, - contact 30 (design review decision 23); on the test board the + island
   (110 vias, F.Cu copper merged with the ESC switch VIN zone) feeds the 9 A ESC path from the cell contact directly.
5. **Solid zone connection** (no thermal spokes) on high-current pads: cell contacts, ESC seat pins, power-switch pins.
   Thermal relief only on GND pads that must be hand-soldered into a big pour and carry little current.
6. **Voltage drop budget**: on a 1S cell every 10 mOhm costs 0.1 V at 10 A. Count switch RON, shunt, connector, copper.
   Keep the ESC path short and straight: cell -> plane -> via field -> switch -> shunt -> ESC pad.

**Width follows the current in the branch, not the net name.** A power net's branch that only reaches a control or
indicator pin (a slide switch on an EN pin, an LED resistor, a divider, a sense input) carries µA - mA and is routed at
signal width (0.25 mm); only the branches that carry the load current get the power width. The router sizes a whole net
from `WIDTHS`, so check each power net's tree after the step and narrow such branches (test board, 2 Dec: SYS -> SW1 /
R7 at 0.25 mm, SYS charger -> TPS22810 at 0.8 mm).

### 1.2 Switching regulators and chargers

7. **Hot loop first**: input capacitor -> switch pin -> GND pin, as small as possible, on one layer, with the cap at the
   pins. Place by the datasheet layout example; route this loop by hand / as zones before anything else.
8. **SW node: small, solid, short.** It is the noisiest copper on the board (fast dV/dt). Only the inductor and the
   bootstrap cap touch it. No signal on the same layer near it, nothing sensitive on the layer under it except the
   GND plane.
9. **Output / feedback**: FB taken at the output capacitor (not at the inductor), routed away from SW and the inductor.
10. **Ground**: power GND pins straight to the plane with vias at each pin; the exposed pad with a via grid.

### 1.3 Motor / ESC paths

11. **Supply and return together**: route ESC + and GND as a pair (adjacent zones or + over the GND plane) to keep the
    loop small: the motor current is switched at tens of kHz.
12. **Bulk capacitance at the ESC input** (the ESC has its own; the board adds the switch input cap at the switch).
13. **Current sense (shunt)**: the current path goes through the outer (current) pads only; the **Kelvin sense lines
    leave the sense pads as a pair**, run together to the amplifier, never share copper with the current path, and
    get the bypass cap at the amplifier input (MCP6C04 datasheet 5.1.3 - 5.1.5).

### 1.4 Decoupling caps (routed second)

14a. **Right after the main power path, route every decoupling cap to its IC pin**, before any signal takes the space:
     pin -> cap pad as short and wide as the pin allows, on the IC's layer, no via between pin and cap; the cap's GND
     pad straight to the plane with its own via (not shared with the IC's GND pin when a separate one fits).
14b. The rail then reaches the cap, not the pin: the supply track lands on the cap pad, so the cap sits between the
     supply and the pin.
14c. Placement makes this possible: caps placed first at their pins, aligned per side (AGENTS.md 5b item 4).

---

## 2. Fast data lines

| Interface | Edge / speed | Rules |
|---|---|---|
| **USB 2.0 FS** (12 Mbit/s) | ~4 ns edges | D+ / D- as a **pair**: same layer, side by side, equal length (±2.5 mm), no stubs or test points on the lines, ≤ 2 vias each and both lines at the same place, continuous GND plane under them. 90 Ω differential is the target; at FS the length is short enough that the pair rule matters more than the exact impedance (compute W / gap for the stack-up before HS) |
| **SPI** (≤ 20 MHz) | ~2-5 ns edges | short; **SCK is the critical line** (clock edges): keep it away from analog inputs and crystals, no branch stubs on a shared bus (daisy-route, CS lines separate), over the GND plane. Optional 22-33 Ω series resistor at the master on runs > 10 cm |
| **DShot600** (to the ESC) | 600 kbit/s, MCU edges | series resistor at the MCU (100 Ω, as the Crazyflie Bolt); route with a GND return near it (ESC GND pin), away from the analog lines |
| **Crystal** (32 kHz, MHz) | high impedance | **shortest possible**, XIN / XOUT to the IC pins directly (check the crystal's orientation: rotation check), load caps at the crystal, GND guard round it, no other trace under or between the crystal pads on any layer |
| **I²C** (≤ 1 MHz) | slow, open drain | regular signals; pull-ups at the master side; keep short to off-board connectors |

Rules for all fast lines:

14. **Unbroken return path**: route over the GND plane (In1 under F.Cu). Don't cross a split in the plane, a slot or a
    pour gap; when a fast line changes layer, put a GND via next to its via.
15. **Spacing 3W** (three track widths) between fast lines and from analog lines; 1W between members of a pair.
16. **Keep them away from the SW nodes and inductors** (≥ 2 mm laterally, not over them).

---

## 3. Analog paths

Analog = ADC inputs (VBAT_SENSE, ESC_ISENSE), shunt sense lines (ISNS_P / N), filtered sensor supplies (3V3_SENS),
charger set / sense pins (ICHG, ILIM, TS), regulator feedback.

17. **Route them first after power and fast lines**, before the regular signals take the space.
18. **Distance from noise sources**: ≥ 2 mm (or a GND track / pour between) from SW nodes, inductors, ESC / motor copper,
    DShot and SPI clock lines. Never run them under an inductor or a switch node on the adjacent layer.
19. **Filter at the receiving end**: the RC (e.g. 1 k + 4.7 nF) sits at the ADC pin, so the long run is low-impedance
    on the amplifier side.
20. **Sense pairs travel together** (Kelvin lines, differential inputs) and end at the IC pins without vias where possible.
21. **Quiet ground**: analog parts' GND pins to the plane with their own vias, not through a power ground track.
    Filtered rails (3V3_SENS) from the filter inductor straight to the sensors, not past the noisy area.
22. **High-impedance nodes** (dividers with 100 k, TS, FB): short, small copper area, away from fast edges.

---

## 4. Regular signals

23. Everything left: enables (ON, BOOST_EN), status (CHG_PG), chip selects, interrupts, resets, pull-ups.
24. **0.25 mm (0.2 mm at fine-pitch pins)**, 0.2 mm clearance minimum (AGENTS.md section 6: strictest fab).
25. Prefer one layer per direction where possible; minimise vias. Keep the GND plane whole: no long tracks on In1.
26. Enables of power stages (ON1, BOOST_EN) need their pull-downs at the controlled IC, not at the MCU.

---

## 5. Implementation in the generators

| Guideline | How it is applied |
|---|---|
| Order IC patterns -> power -> decoupling -> fast -> analog -> regular | the datasheet patterns round the ICs (section 0) and the power copper are drawn by `gen_pcb.py` as zones, via fields and hand stubs before the router runs (`power_copper`); then `router.py` routes the **decoupling pairs** first (`decoupling_pairs()` in `gen_pcb.py` writes them to the geometry: each 2-pad cap with a GND pad and the nearest IC pin of its net within 6 mm; `Board.route_pair()` routes cap -> pin as a two-pin connection, skipped when a zone already joins them), then `POWER_NETS`, then signals by length. **To do:** give the router a class order (fast, analog, regular) from a `NET_CLASS` map in the design file |
| Width per current | `WIDTHS` (per net) and `POWER_NETS` in the design file -> `export_geom(extra=...)`; zones for > 3 A. **To do:** derive the width from a per-net current (`NET_CURRENT`) with the table above, and fail the export if a track width is below it |
| Vias per amp | via fields in `power_copper` / `holder_islands`; `plane_fanout` adds `FANOUT_N` vias at high-current pads |
| Distance of analog from noise | **To do:** per-net extra clearance in `router.py` (the geometry already carries per-net settings) for analog nets against `NOISY` nets (SW nodes, motor, SPI SCK, DShot) |
| USB / sense pairs | hand routes where the router splits them (frame `frame_copper`: USB D+ / D- breakout); **to do:** a pair mode in the router |
| Checks | DRC (clearance, width minimums), plus a post-route script listing each power net's narrowest track against its current |

---

## 6. Worked example: Pico2W_TestBoard

| Class | Nets | Current | Copper on this board |
|---|---|---|---|
| Power, high current | cell + / - (holder contacts) | up to ~14 A (ESC 9 A burst + boost input ~4.6 A + logic) | B.Cu islands, 64 / 30 vias, BAT / GND planes |
| | BAT -> ESC switch -> shunt -> ESC + (ESC_SW, ESC_V) | 7 A cont, 9 A burst | F.Cu zones (frame layout); the VIN zone merges with the + island's F.Cu copper (110 vias) |
| | charger: VBUS, PMID, SW_CHG, SYS, BAT | 3.2 A in, 2.8 A charge | datasheet-pattern zones round the BQ25606 (`charger_zones`, SLUSCK6C 12.1); 3 BAT vias at C5 |
| | boost: SW_BST, 5V1 | ~5 A peak in the inductor, 2.44 A out | datasheet-pattern zones (`boost_zones`, SLVSCK4A Figure 39); 5V1 to the Pi connector J2 on B.Cu: 1.0 mm track, 3 vias under C23 |
| Power, low current | VSYS, VSYS_SW, 3V3, 3V3_SENS | 0.5 A, 0.3 A, mA | 0.5 / 0.25 mm tracks |
| Fast | USB_DP / USB_DM (Pico -> Pi), CHG_DP / CHG_DM (USB-C -> charger), SPI0 (BMI088), SPI1 (deck, BNO086), DShot1, IMU2_XIN / XOUT | see section 2 | pair hand routes for CHG_D± (frame), router for the rest |
| Analog | VBAT_SENSE, ESC_ISENSE, ISNS_P / ISNS_N, ISNS_OUT, TS, ICHG, ILIM, 3V3_SENS | µA - mA | Kelvin lines from the shunt sense pads, RC at the ADC |
| Noisy (keep away) | SW_CHG, SW_BST, ESC_SW / ESC_V, J4 motor pins, SPI0 / SPI1 SCK, DSHOT1 | | |
| Regular | ON1, BOOST_EN, CHG_PG, PWR_SW, UVLO, chip selects, interrupts, BNO086 straps | | 0.2-0.25 mm |

**Checked against this guideline (1 Dec 2026), to fix when routing resumes:**

* **VBUS** is routed at 0.45 mm for up to 3.2 A (IPC: 0.9 mm at 20 °C). It is short (USB-C to the BQ25606, ~8 mm, mostly
  inside the frame's VBUS zone), but raise its width to 1.0 mm where it is a track.
* **SYS** from the charger to the Pico switch carries ≤ 0.5 A (the 3 A part is inside the charger's zone): 0.8 mm is
  fine. **5V1** 1.0 mm on B.Cu (outer 1 oz) for 2.44 A: above the 20 °C column (0.6 mm); 3 vias at the boost end.
* The analog keep-away (rule 18) is not enforced by the router yet: check ESC_ISENSE / VBAT_SENSE / ISNS_* after routing
  against SW_BST, ESC_V and DSHOT1, and re-route by hand if they run alongside.
