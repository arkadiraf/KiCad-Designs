# Frame routing – work in progress (temporary notes, 29 Nov 2026)

Handoff for continuing the frame (power board) routing. Delete this file when the frame is routed and its README
section is written.

## Where it stands

* **Not routed yet.** The frame is placed and its netlist is in (NETLIST OK, ERC 0). The pre-route board is clean:
  `gen_pcb.py frame geom` gives DRC **0 violations** (only unconnected items and not-yet-poured plane vias).
* Last router run (0.1 mm grid): power and most signals routed. **12 nets failed**, all at 0.5 mm-pitch pins: VBUS,
  REGN, TS, CHG_DM, CHG_DP, BOOST_CC, CC1, CC2, CHG_STAT, ILIM, BTST, ICHG.
* A run on a **0.05 mm grid** was started to fix that and **stopped before it finished**. Its result is unknown.
* Nothing is committed since `236be6d`. The working tree has the routing changes in `tools/gen_pcb.py`,
  `tools/router.py` and `tools/design.py`, and the regenerated `Frame/` board.

## Decisions (user, 29 Nov)

| Topic | Decision |
|---|---|
| Prototype | OSH Park 4-layer, **1.6 mm**, 1 oz outer / 0.5 oz inner. Production later at 2.0 or 2.5 mm, chosen by a resonance test; same copper |
| Stackup use | L1 (F.Cu) **BAT pour**, L2 (In1) **GND plane**, L3 (In2) **BAT plane**, L4 (B.Cu) parts + GND pour |
| ESC seats | Kept as designed: pin centres 17.44 mm, copper edges 15.74 mm (the smaller-pad option was not taken) |
| ESC pad order | pad 1 (square) = + (ESCk_V), 2 = S (DSHOTk), 3 / 4 = GND |
| Landing gear | Placement frozen; the rear beam is redesigned around the charger later |
| Bring-up extras | No test pads, no shunt footprint |
| OSH Park rules | Checked: 5/5 mil, 10 mil drill, 4 mil ring, 15 mil edge; **0.254 mm plated hole to inner copper** (rule set to 0.26), 0.1 mm mask web |

## How the routing is built (tools/gen_pcb.py, "Frame electrical")

Run: `<kicad python> gen_pcb.py frame geom` → `python router.py frame` → `<kicad python> gen_pcb.py frame finish`.

1. **Nets** from `frame_design.build_nets()`.
2. **Motor-switch blocks** (`frame_switch_layout`, arm coordinates a / b from the placed pads, same for all four arms):
   * B.Cu zone **ESCk_V**: VOUT pins → ESC pad 1 (7.5 A).
   * B.Cu zone **BAT**: VIN pins + C10, with 8 vias to the BAT layers.
   * Hand stubs: CT pin 9 → R15 pad 1; ON pin 10 → R11; GND pin 5 → C10 GND pad.
   * Placement changes for this: R11 moved 1.6 mm toward the centre (room for the BAT vias), R15 turned 180°.
3. **Charger and boost** (`FRAME_AREAS`, scad polygons, bottom side): solid zones **SW_CHG, SYS, BAT, PMID, VBUS** at the
   BQ25606 and **SW_BST, 5V1** at the TPS61235P. The parts were re-placed around the real pins (notes in
   `design.FRAME_PLACE`):
   * BQ25606 pins 19-24 (SW SW BTST REGN PMID VBUS) face −y, 13-18 (BAT BAT SYS SYS GND GND) face +x, 1-6 face the
     USB-C, 7-12 face +y.
   * L1 is below-right, C7 (BTST) under pins 20/21, C6 (REGN) under pin 22, PMID caps below-left, SYS / BAT caps right,
     R3-R6 above.
   * L2 turned 180° (SW pad next to U7's SW pin); C20-C22 under U7's VOUT pin; C18 / C19 moved up.
   * U1 GND pins 6 / 9 / 17 / 18 tie into the exposed pad (via grid inside it); U7 FB and AGND escape to hand vias.
   * The charger sits under the cell's GND tab (BT1 pad 2, top): **no other-net via may land at x −35.1…−32.1, |y| ≤ 5**.
4. **Plane vias** (`plane_fanout`): one via beside every GND / BAT SMD pad (more on high-current pads,
   `FRAME_FANOUT_N`), a two-segment escape for fine-pitch pins, via grids inside big pads (cell tabs, exposed pad).
   The stub check is an exact segment-to-box distance from the pad centre: rotated pads have big bounding boxes.
5. **Router input**: zones go to the router as **areas** (copper of their net), not keep-outs, so it can join them.
   GND and BAT are `plane: true` (not routed). Per-net widths in `FRAME_WIDTHS`: 0.8 mm for the charger / boost paths,
   VBUS 0.45 mm (to fit the USB-C pin), VSYS 0.5 mm; signals 0.2 mm.
6. **Finish** (`frame_zones`): BAT pour on F.Cu, GND plane In1, BAT plane In2, GND pour B.Cu (priority 0); the
   switch / charger / boost zones on B.Cu (priority 2, solid pad connection).

## Router changes (tools/router.py)

`router.py [fc|frame]`; per-net `width`, `via_cost`, `plane`; `areas`; grid, widths and diagonal margin read from the
geometry. The FC still runs as before (2-layer defaults).

## Insights

* **Fine-pitch pins need a fine grid.** The router inflates pads by half a grid cell. At 0.1 mm the 0.375 mm gap beside a
  0.5 mm-pitch QFN or USB-C pin looks 0.025 mm too narrow for a 0.2 mm track, though the real copper gap is 0.275 mm.
  A 0.05 mm grid fixes it (0.35 available vs 0.325 needed), at about 4× the run time. The alternatives are 0.15 mm
  signal tracks or hand escape stubs.
* **Place power parts from the pinout, not the symbol.** The first charger placement was made before the pins were known
  (and the IC is mirrored on the bottom). It put the inductor on the wrong side of the SW pins.
* **Vias go through every layer.** A via in a bottom-side area can short to a top-side pad above it (BT1 pad 2 over the
  charger).
* **Courtyards of passives collide with an IC's courtyard** when placed tight to the pins: keep about 2.8 mm from a 4 mm
  QFN centre to a 0603 centre.
* **Router output is not reproducible run to run**: once the frame is routed and checked, add non-copper changes
  without re-routing (as `gen_pcb.py fc|deck silk` does for the FC and deck).

## Next steps

1. Re-run the router on the 0.05 mm grid (in the background; expect several minutes):
   `<kicad python> gen_pcb.py frame geom` then `ROUTER_PASSES=2 python router.py frame`. If nets still fail at the
   fine-pitch pins, add hand escape stubs for them (as `routes_fc.py` does for the FC's LGA sensors).
2. `gen_pcb.py frame finish`: planes and pours, refill, DRC → 0 violations, 0 unconnected. Watch: the BAT pour on F.Cu
   around top-side GND pads (BT1 pad 2, J7, J8), and ESC zone necks at the VOUT pins.
3. Check the high-current paths in the render: cell tabs, BAT to the four switches, ESCk_V to pad 1, charger SW/SYS,
   boost SW/5V1.
4. Fix the silk misses left by the re-placement: title "BOOST 5V1", J10, R1, R2, R6, R7, R9, SW1.
5. Fab outputs for OSH Park 4-layer (`.G2L` / `.G3L` inner layers), renders, README section, then commit.
