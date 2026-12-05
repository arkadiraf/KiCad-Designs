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
   toward the board edge (test board: +2.5 mm toward the top). **Mark keep-outs on the silkscreen**: the area's outline (silk-box
   line, 0.1 mm) and its name (`ANTENNA`, block-title style) where it stays visible with the module fitted.
7. **High-current copper first and kept clear:** battery contact via islands, ESC path, switching hot loops. No part
   sits over a via island (the island is trimmed to the parts, not the parts to the island; its via grid runs
   uniformly up to the switch it feeds, no second via field next to it). Keep a direct top-layer GND path from the USB
   connector's GND pins to the battery GND (a solid zone the router may not cross on that layer).
8. **Spread for routing:** when an area is crowded, spread it vertically / horizontally before routing; moving the
   board outline, the motor / ESC, the USB connector or the power switch needs the user's permission.

## 2. Inside a block: placement order and alignment

9. **Datasheet layout first.** Before placing a special IC's circuit (regulators, chargers, switchers, sensors,
   crystals, RF), read the datasheet's **layout guidelines and layout example** (usually a "Layout" section near the
   end; view the figure, the text extract loses it) and place the IC's parts as the example shows: which side of the
   IC holds the input caps, the output caps, the inductor / hot loop and the small control parts (compensation, set,
   feedback, enable), and which side stays free for the analog pins to escape. Map the example onto the IC's
   orientation on the board pin by pin (the figure is often turned against the footprint's top view). Note in the
   generator comment which figure the block follows and any deviation with its reason. Test board: the TPS61235P
   boost (datasheet SLVSCK4A, Figure 39) keeps its CC / AGND / FB / EN side for the CC and EN parts only and its input
   cap at L3's VIN end in a VIN area that also reaches pin 3; an input cap placed on the CC side boxed the CC pin in and it
   could not be routed. The BQ25606 (SLUSCK6C 12.1, an ordered list) gets its parts in that order: PMID cap at pin 23,
   inductor at the SW pins, SYS caps at the inductor and the SYS pins, then REGN / BTST; the top-row pins (VBUS, PMID,
   REGN, BTST, SW) exit in the same left-to-right order as the parts above them, so no track crosses another.
10. **Decoupling caps first**, each at its pin (shortest pin -> cap -> GND via loop), per the datasheet layout.
11. **Their orientation sets each side of the IC:** the caps on one side share one orientation and line up in one row
    (top / bottom side) or column (left / right side), aligned horizontally and vertically with each other and with the
    IC's pins.
12. **Then the resistors and other parts** of the IC's circuit (pull-ups, dividers, set resistors: less critical for
    short paths), turned like the caps on their side and aligned to the same rows / columns.
13. **Inductors and hot loops follow the datasheet layout**, not the caps (ROUTING_GUIDELINES 1.2).
14. **Parts align to each other:** the 90° / 270° choice comes from the alignment and the block's arrangement, not from
    a search; **180° is decided by the air wires** (section 4).
15. A part that cannot join its side's row because copper around the IC forbids it (e.g. a cap whose pin sits between
    two zones) stays on its own pin's line; say so in the generator comment.

## 3. Spacing (between courtyards)

The spacing is measured between the parts' **courtyards as the KiCad library defines them** (the part's pads and body
plus the library margin, 0.25 mm for chip parts; user 1 Dec: the library box is the reference, the tight visual box is
the silkscreen box of rule 27). A courtyard encloses both the **pads** and the **physical body**, so a gap between
courtyards holds for **pad to pad, body to body and pad to body** at once: pads must not come close and bodies must not
touch (test board after placement: smallest pad-pad 1.10 mm, body-body 1.25 mm, pad-body 1.17 mm).

16. **1.0 mm preferred** wherever nothing constrains the placement.
17. **0.5 mm minimum** where it is tight (caps at their IC's pins, rows in a crowded block, copied frame blocks).
    **Anything below 0.5 mm is agreed with the user first**; record each agreed exception (`SPACING_OK`).
18. **2.0 mm round special ICs** (fine-pitch / leadless: QFN, LGA, WCSP, pin pitch ≤ 0.65 mm) for every part that is
    not in that IC's own circuit (soldering and rework room). The IC's own parts keep the 0.5 mm minimum.
19. **Room at fine-pitch parts:** 2-3 mm free beside 0.5 mm-pitch parts for escapes and vias; watch for same-net pins
    split by another pin (they need a via and room to reach it).
20. When a part moves off copper built for it (a copied block's zone), add a same-net bridge zone and check every pad
    the zone served still touches it (`zone_bridges()`, `zone_pad_check()`).
20a. **Part to board edge** (5 Dec 2026), measured from the courtyard:
    * **Copper to edge ≥ 0.4 mm** (OSH Park 15 mil, section 6 of AGENTS.md). This is the hard fab limit.
    * **Parts ≥ 2.5 mm** from the edge. That is JLCPCB's assembly minimum (body to edge); closer parts need 5 mm edge
      rails on the panel. Panel tabs and mouse bites also leave nubs and stress the edge.
    * **MLCCs ≥ 3 mm** (cap makers give 3-5 mm for flex cracking), the long axis **parallel to the nearest edge**, and
      not in a corner or beside a mounting bolt. Push a block outward by moving its other parts, not its MLCCs.
    * **Exempt:** parts at the edge by design: connectors and cable pads, switches, battery holders, castellated
      modules. List them per board (`EDGE_OK` in `design.py`; `layout_check.py` reports the rest).

## 4. Air wires, orientation, vias

21. **Draw the air wires** (minimum spanning tree per signal net, pad to pad: every existing track, via, stub and zone
    ignored) and read the whole picture: a fan of long wires across a block means a block is in the wrong place.
22. **180° flips:** for every free part (not a connector, module or zone-built part) keep the flip when the air wires
    get > 0.5 mm shorter; repeat until none is left (`flip180: none`). Typical: a crystal whose XIN / XOUT face the
    wrong pins, an LGA sensor turned toward its MCU, a 2-pin part whose signal pad faced away.
23. **No vias under parts:** fan-out and plane vias sit beside the pad, outside the part's pad / body envelope, on both
    sides. Exceptions only where the datasheet asks: thermal vias in an exposed pad, USB-C A/B joins between the pad
    rows, a module's own underside pads, battery contact islands (list them with the reason: `EXEMPT`).
24. **Vias go through every layer:** a part on one side can sit under a module on the other, but its vias land in the
    module's pads; NPTH pegs and THT pins pass through too.
25. **Reusing a tuned bottom-side block on the top:** mirror across a horizontal line, (x, y) -> (x + dx, dy - y), find
    each part's top rotation by matching pads; its copper areas mirror the same way.

## 5. Silkscreen and assembly drawings

26. **Labelling order:** values of the small parts first, then the IC names, then connector names, then block titles.
27. **Value position: rotated with the part, on its top side, 0.1 mm above its silk box.** Every passive (R / C / L)
    **and every IC** (not modules) gets a **silkscreen box round its pads**, **0.05 mm off the pad edges**, 0.1 mm line (clear of the solder-mask
    openings, so the fab does not clip it; it replaces the stock body marks / IC outlines; an IC's pin-1 dot sits
    outside its box corner, 0.1 mm clear of it). The value reads along the part and sits
    **0.1 mm outside that box** on the part's "top" side in its own frame: a horizontal part has its value horizontal,
    centred **above** it; a vertical part has its value vertical (reading bottom to top), centred on its **left**, i.e.
    always along the part's long side - **on top of the part in its own frame, never off its ends** (user, 5 Dec; the
    test board's silkscreen is the reference). It
    stays 0.15 mm clear of a neighbour's box (0.1 mm where the parts are already placed and routed at a slightly
    tighter pitch, e.g. the frame's 2.45 mm resistor columns, 5 Dec 2026). Parts without a silk box (diodes, connectors, test pads) keep the value
    0.2 mm from their bounding box. The courtyard is the KiCad library default (not printed). When a value cannot take
    its spot, move the part a little (0.1-0.5 mm) rather than the label; the generator lists labels off their spot.
    A value that sits **between two parts** needs about **1.0 mm between their courtyards** (0.1 mm gap + the 1.0 mm
    ink box + 0.15 mm clearance; labels may not enter another part's courtyard): the 0.5 mm minimum of rule 16 only
    holds on the sides where no label sits (test board, 2 Dec: C2 / C8, C21 / C20, R25 / C25 opened to ~1 mm).
    Sample: `gen_pcb.py sample` -> two 0603 stacked / side by side at the minimum pitch (2.54 mm with these numbers),
    [silk_rule_sample.png](../../Pico2W_TestBoard/docs/silk_rule_sample.png).
28. **Connectors are labelled like parts** (rotated with the connector, on its top side, on its border); pin functions
    at the pins.
29. **IC names:** horizontal, at the **nearest free spot** beside the IC (its decoupling caps usually take the sides).
    **Block titles and the board title are horizontal**; a block title goes preferably above its block and follows its
    parts (computed from the block's courtyards, never fixed coordinates). A title never goes over a via field
    (the holder's contact islands: vias are no pads to the label placer); when the block's tallest part leaves no room
    above it, the title may step down into the block's top band beside that part before going below the block (test
    board: `CHARGER` beside L1 / C4, under the GND island). When a title finds no horizontal spot,
    consult the user (shorter or shared title, moving parts) instead of rotating it.
    Agreed exceptions are written in the generator next to the label, with the reason (test board: `MOTOR` vertical
    beside the motor mount: the arm leaves 4.75 mm between the ESC seat and the motor; `IMU BMI088` shortened from
    `IMU BMI088 (SPI0)` to fit at 1.2 mm).
30. **DNP parts print `DNP`**, no value; the user decides from the design what to fit if needed.
31. **Text sizes, one per category, never shrunk** (height / stroke, mm). Every label on the board takes its
    category's size; a label that does not fit at its size is discussed with the user (move parts, shorter or shared
    text), never made smaller or rotated to fit. Text is never printed over pads.

    | Category | What it covers | Size / stroke |
    |---|---|---|
    | Part values | R / C / L values, `DNP`, diode / LED / crystal labels (e.g. `RED`, `Y1`): the largest size that fits between two 0603 at 2.55 mm pitch with the silk boxes (rule 27) | 0.7 / 0.15 |
    | Reference designators | R1, C1, U1 ... (Fab in hand assembly, silkscreen in machine assembly): same spot and size as the part's label | as their label |
    | Pin names | connector pin functions at the pins (`GND D- D+`, `5V1`, `ON / OFF`, ESC `- - S +`, deck `3V3 / GND / VSYS`), any pin pitch | 0.7 / 0.15 |
    | IC names | `U1 BQ25606` ...: part number with the reference | 1.0 / 0.15 |
    | Connector / test-pad names | `Pi USB`, `DECK P1`, `NTC`, `BOOT` ... (not bold, labelled like parts) | 1.0 / 0.15 |
    | Block titles and board notes | `CHARGER`, `BOOST 5V1`, `FLOW DECK V2 (front ^)`, the bottom-side note | 1.2 / 0.2, bold |
    | Board title | board name and revision, e.g. `PICO 2W TEST BOARD V01` | 3.0 / 0.5, bold |

    The generator holds them in one table (`SILK` in `Pico2W_TestBoard/tools/gen_pcb.py`, passed to `silk_pass` as
    `fixed_sizes`); after a run, list every silkscreen text by size and check each falls in its category.
32. **Two assembly PDFs**, from one set of label positions: one with the **values / names**, one with the **reference
    designators** (R1, R2 ...), on different layers at the same spots (`designators()`; `tools/export_release.py`: `<P>_assembly_hand.pdf`, `<P>_assembly_machine.pdf`).
    The silkscreen follows the production method: **hand assembly (default): values on the silkscreen**, designators on
    Fab; **machine assembly: designators on the silkscreen** (`TB_ASSEMBLY=machine`), values on Fab.

### 5.1 Learned from SparkFun's KiCad boards (2 Dec 2026)

Reference renders: [docs/sparkfun_reference](../sparkfun_reference/README.md) (IoT RedBoard RP2350, XRP Controller,
Thing Plus ESP32-S3). SparkFun assembles by machine, so their silkscreen carries only what the **user** of the board
needs; we keep our hand-assembly values (rule 27) and add their user-facing labels:

33. **Header and connector pin names in filled tags**: each pin name in a solid silkscreen box with the text knocked out
    (inverted), beside its pin (`GND`, `3V3`, `IO44`, `5V`), the tag 0.2 mm larger than the text; plain text where
    there is no room. The connector's name (block-title size) on its outer side (`MotorL`, `Servo1`, `Qwiic`, `DBG`).
34. **Controls and indicators are named by function**: buttons (`RESET`, `BOOT`, `USER`), LEDs by meaning (`STAT`,
    `CHG`, `PWR`, `LOW VOLT`), switch positions (`ON` / `OFF`), test points by signal (`MEAS`, `GND`).
35. **Limits and polarity at the input**: the input voltage range or limit (`6-15V`, `11V MAX!`), the barrel or
    battery polarity symbol (+ -o- -), `+` / `-` at battery and motor pads; assembly-direction notes where a part
    can go in the wrong way (`INSERT CONTACTS THIS SIDE`).
36. **Outlines**: connectors, buttons and modules get a bracket outline (corners or the open side toward the board
    edge); passives no stock body outline (rule 27's silk box instead).
37. **Board identity in free space**: the board name (board-title size) and, where room allows, a logo of our own; never
    over parts or pads. A Fab-layer note outside the outline may carry ordering data (copper weights, finish,
    silkscreen colour), as SparkFun's "Ordering Instructions" box.
38. **Machine-assembly boards** (`TB_ASSEMBLY=machine`, rule 32): no values on the silkscreen, designators only where
    they help (or on Fab only, SparkFun style); the user-facing labels of rules 33-37 stay.
39. **Motor spin direction on drone frames** (Crazyflie 2.x style, larger; 5 Dec 2026): a circular arrow on each arm on
    the prop side (seen from above), with `CW` / `CCW` inside, in free silk between the motor and the ESC / arm parts,
    clear of pads; spins from the design (`MOTOR_SPIN` in `design.py`; default Betaflight "props in": FL CW, FR CCW,
    RR CW, RL CCW). Larger than the note size on purpose (3.5 mm radius, 0.4 mm line, 1.5 mm bold text): it is read
    while fitting props.

## 6. Checks before routing

Run after every placement change (`layout_check.py --opt`, KiCad 10 Python) and keep them at zero:

| Check | Target |
|---|---|
| 180° flips | `flip180: none` |
| alignment round special ICs | 0 issues |
| spacing (courtyards) | 0 pairs below 0.5 mm (or agreed), 0 unrelated parts within 2 mm of a special IC |
| vias under parts | 0 (exceptions listed) |
| silkscreen | every label placed (`not placed cleanly: none`) |
| DRC before routing, pour preview without routes | 0 violations |
