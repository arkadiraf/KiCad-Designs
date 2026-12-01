# Placement guidelines

How parts are placed on the boards in this repository, in the order the work is done. Routing follows in
[ROUTING_GUIDELINES.md](../routing_guidelines/ROUTING_GUIDELINES.md); the schematic style is in
[SCHEMATIC_STYLE.md](../schematic_style/SCHEMATIC_STYLE.md). AGENTS.md sections 5a / 5b hold the short form and point
here. Worked example: [Pico2W_TestBoard](../../Pico2W_TestBoard/) (`tools/gen_pcb.py`, `tools/layout_check.py`).

The user **hand-assembles** every board: spacing, alignment and silkscreen serve that first.

---

## 1. Blocks first: where each block goes

1. **A block sits where its connections are.** Look at where its nets come from and go to (the air wires, section 4)
   before choosing a spot: a block whose inputs come from the left and whose output goes to a pin at the bottom sits
   between them, on one line from input to output (test board: the Pico switch moved from the right of the Pico to the
   bottom edge between the charger and Pico pin 39, air wires -82 mm).
2. **Sensors at their buses:** an SPI device next to its SPI pins or on the bus's way to the other devices on it (the
   BMI088 centred on its SPI0 pin span; the BNO086 beside its SPI1 pins, on the way to the deck header); an I2C device
   at the I2C pins, with the **pull-ups at the master side**.
3. **Filters at the receiving end:** an ADC input's RC filter sits at the ADC pin, so the long run is driven by the
   low-impedance side (ROUTING_GUIDELINES rule 19).
4. **Connectors at their source:** a connector that carries one part's signals sits next to that part (the Pi's USB /
   5V1 connectors at the Pico's USB end). A power feed that has to cross the board may run on the bottom layer
   (5V1 on B.Cu, 1.0 mm, one via per amp).
5. **Mechanical parts and add-on boards at the edge:** deck headers, switches, connectors that a cable plugs into.
6. **Keep-outs grow toward the open side:** an antenna keep-out covers the module's antenna end and extends past it
   toward the board edge (test board: +2.5 mm toward the top).
7. **High-current copper first and kept clear:** battery contact via islands, ESC path, switching hot loops. No part
   sits over a via island (the island is trimmed to the parts, not the parts to the island; its via grid runs
   uniformly up to the switch it feeds, no second via field next to it). Keep a direct top-layer GND path from the USB
   connector's GND pins to the battery GND (a solid zone the router may not cross on that layer).
8. **Spread for routing:** when an area is crowded, spread it vertically / horizontally before routing; moving the
   board outline, the motor / ESC, the USB connector or the power switch needs the user's permission.

## 2. Inside a block: placement order and alignment

9. **Decoupling caps first**, each at its pin (shortest pin -> cap -> GND via loop), per the datasheet layout.
10. **Their orientation sets each side of the IC:** the caps on one side share one orientation and line up in one row
    (top / bottom side) or column (left / right side), aligned horizontally and vertically with each other and with the
    IC's pins.
11. **Then the resistors and other parts** of the IC's circuit (pull-ups, dividers, set resistors: less critical for
    short paths), turned like the caps on their side and aligned to the same rows / columns.
12. **Inductors and hot loops follow the datasheet layout**, not the caps (ROUTING_GUIDELINES 1.2).
13. **Parts align to each other:** the 90° / 270° choice comes from the alignment and the block's arrangement, not from
    a search; **180° is decided by the air wires** (section 4).
14. A part that cannot join its side's row because copper around the IC forbids it (e.g. a cap whose pin sits between
    two zones) stays on its own pin's line; say so in the generator comment.

## 3. Spacing (between bounding boxes)

The **bounding box** of a part is the rectangle round its **pads and body outline (Fab), no margin** (user 1 Dec:
tighter than the stock courtyard, which adds 0.25 mm); the generator writes it as the part's courtyard
(`tight_courtyards()`). Parts whose box is a real body keep their own (battery holder, ESC seat: the ESC module
overhangs it, mounting / motor holes); against those, a rule is 0.25 mm less. The numbers keep the physical spacing of
the earlier courtyard rules (1.0 / 0.5 / 2.0 mm). Because each box encloses both the **pads** and the **physical body**, a gap between
boxes holds for **pad to pad, body to body and pad to body** at once: pads must not come close and bodies must not
touch (test board after placement: smallest pad-pad 1.10 mm, body-body 1.25 mm, pad-body 1.17 mm).

15. **1.5 mm preferred** wherever nothing constrains the placement.
16. **1.0 mm minimum** where it is tight (caps at their IC's pins, rows in a crowded block, copied frame blocks).
    **Anything below 1.0 mm is agreed with the user first**; record each agreed exception (`SPACING_OK`).
17. **2.5 mm round special ICs** (fine-pitch / leadless: QFN, LGA, WCSP, pin pitch ≤ 0.65 mm) for every part that is
    not in that IC's own circuit (soldering and rework room). The IC's own parts keep the 1.0 mm minimum.
18. **Room at fine-pitch parts:** 2-3 mm free beside 0.5 mm-pitch parts for escapes and vias; watch for same-net pins
    split by another pin (they need a via and room to reach it).
19. When a part moves off copper built for it (a copied block's zone), add a same-net bridge zone and check every pad
    the zone served still touches it (`zone_bridges()`, `zone_pad_check()`).

## 4. Air wires, orientation, vias

20. **Draw the air wires** (minimum spanning tree per signal net, pad to pad: every existing track, via, stub and zone
    ignored) and read the whole picture: a fan of long wires across a block means a block is in the wrong place.
21. **180° flips:** for every free part (not a connector, module or zone-built part) keep the flip when the air wires
    get > 0.5 mm shorter; repeat until none is left (`flip180: none`). Typical: a crystal whose XIN / XOUT face the
    wrong pins, an LGA sensor turned toward its MCU, a 2-pin part whose signal pad faced away.
22. **No vias under parts:** fan-out and plane vias sit beside the pad, outside the part's pad / body envelope, on both
    sides. Exceptions only where the datasheet asks: thermal vias in an exposed pad, USB-C A/B joins between the pad
    rows, a module's own underside pads, battery contact islands (list them with the reason: `EXEMPT`).
23. **Vias go through every layer:** a part on one side can sit under a module on the other, but its vias land in the
    module's pads; NPTH pegs and THT pins pass through too.
24. **Reusing a tuned bottom-side block on the top:** mirror across a horizontal line, (x, y) -> (x + dx, dy - y), find
    each part's top rotation by matching pads; its copper areas mirror the same way.

## 5. Silkscreen and assembly drawings

25. **Labelling order:** values of the small parts first, then the IC names, then connector names, then block titles.
26. **Value position: rotated with the part, on its top side, 0.1 mm above its silk box.** Every passive (R / C / L)
    **and every IC** (not modules) gets a **silkscreen box round its pads**, **0.05 mm off the pad edges**, 0.1 mm line (clear of the solder-mask
    openings, so the fab does not clip it; it replaces the stock body marks / IC outlines; an IC's pin-1 dot sits
    outside its box corner, 0.1 mm clear of it). The value reads along the part and sits
    **0.1 mm outside that box** on the part's "top" side in its own frame: a horizontal part has its value horizontal,
    centred **above** it; a vertical part has its value vertical (reading bottom to top), centred on its **left**. It
    stays 0.15 mm clear of a neighbour's box. Parts without a silk box (diodes, connectors, test pads) keep the value
    0.2 mm from their bounding box. The courtyard is the KiCad library default (not printed). When a value cannot take
    its spot, move the part a little (0.1-0.5 mm) rather than the label; the generator lists labels off their spot.
    Sample: `gen_pcb.py sample` -> two 0603 stacked / side by side at the minimum pitch (2.54 mm with these numbers),
    [silk_rule_sample.png](../../Pico2W_TestBoard/docs/silk_rule_sample.png).
27. **Connectors are labelled like parts** (rotated with the connector, on its top side, on its border); pin functions
    at the pins.
28. **IC names:** horizontal, at the **nearest free spot** beside the IC (its decoupling caps usually take the sides).
    **Block titles and the board title are horizontal**; a block title goes preferably above its block and follows its
    parts (computed from the block's courtyards, never fixed coordinates). When a title finds no horizontal spot,
    consult the user (shorter or shared title, moving parts) instead of rotating it.
    Agreed exceptions are written in the generator next to the label, with the reason (test board: `MOTOR` vertical
    beside the motor mount: the arm leaves 4.75 mm between the ESC seat and the motor; `IMU BMI088` shortened from
    `IMU BMI088 (SPI0)` to fit at 1.2 mm).
29. **DNP parts print `DNP`**, no value; the user decides from the design what to fit if needed.
30. **Text sizes, one per category, never shrunk** (height / stroke, mm). Every label on the board takes its
    category's size; a label that does not fit at its size is discussed with the user (move parts, shorter or shared
    text), never made smaller or rotated to fit. Text is never printed over pads.

    | Category | What it covers | Size / stroke |
    |---|---|---|
    | Part values | R / C / L values, `DNP`, diode / LED / crystal labels (e.g. `RED`, `Y1`): the largest size that fits between two 0603 at 2.55 mm pitch with the silk boxes (rule 26) | 0.7 / 0.15 |
    | Reference designators | R1, C1, U1 ... (Fab in hand assembly, silkscreen in machine assembly): same spot and size as the part's label | as their label |
    | Pin names | connector pin functions at the pins (`GND D- D+`, `5V1`, `ON / OFF`, ESC `- - S +`, deck `3V3 / GND / VSYS`), any pin pitch | 0.8 / 0.15 |
    | IC names | `U1 BQ25606` ...: part number with the reference | 1.0 / 0.15 |
    | Connector / test-pad names | `Pi USB`, `DECK P1`, `NTC`, `BOOT` ... (not bold, labelled like parts) | 1.0 / 0.15 |
    | Block titles and board notes | `CHARGER`, `BOOST 5V1`, `FLOW DECK V2 (front ^)`, the bottom-side note | 1.2 / 0.2, bold |
    | Board title | `PICO 2W TEST BOARD V01 TOP / BOTTOM` | 1.5 / 0.25, bold |

    The generator holds them in one table (`SILK` in `Pico2W_TestBoard/tools/gen_pcb.py`, passed to `silk_pass` as
    `fixed_sizes`); after a run, list every silkscreen text by size and check each falls in its category.
31. **Two assembly PDFs**, from one set of label positions: one with the **values / names**, one with the **reference
    designators** (R1, R2 ...), on different layers at the same spots (`designators()`; `tools/export_assembly.sh`).
    The silkscreen follows the production method: **hand assembly (default): values on the silkscreen**, designators on
    Fab; **machine assembly: designators on the silkscreen** (`TB_ASSEMBLY=machine`), values on Fab.

## 6. Checks before routing

Run after every placement change (`layout_check.py --opt`, KiCad 10 Python) and keep them at zero:

| Check | Target |
|---|---|
| 180° flips | `flip180: none` |
| alignment round special ICs | 0 issues |
| spacing (bounding boxes) | 0 pairs below 1.0 mm (or agreed), 0 unrelated parts within 2.5 mm of a special IC |
| vias under parts | 0 (exceptions listed) |
| silkscreen | every label placed (`not placed cleanly: none`) |
| DRC before routing, pour preview without routes | 0 violations |
