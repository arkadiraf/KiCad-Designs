# AGENTS.md – KiCad-Designs workflow

Guide for coding agents (and humans) starting or changing a hardware project in this repository.
The reference implementation is **`Pico_Alvik_Adapter/`**. Copy its `tools/` folder as the template
for a new board, and read its `README.md` for a complete worked example.

## 1. Principles

1. **Design as code.** One Python file (`tools/design.py`) is the single source of truth: pin map,
   netlist, parts, board geometry. The symbol and footprint libraries, schematic, PCB and firmware
   pin maps are *generated* from it, so they can't disagree. Don't hand-edit generated files and
   then regenerate over them. Change `design.py` or the generator instead.
2. **Every claim needs a source.** Pinouts, power paths, footprints and keep-outs come from
   datasheets and schematics, not memory. Store the sources in `<Project>/Materials/`, with excerpts
   (cropped figures, copied source files) in `Materials/extracted/`. When a source is missing or
   ambiguous, say so, ask the user, and design so both readings work (solder jumpers, DNP options).
3. **Verify before you commit.** Each stage has a check (section 4). Report the real result
   (counts, DRC numbers), and say plainly what could *not* be verified, such as a test not run on
   hardware or a site that couldn't be fetched.
4. **The user decides the electrical intent.** When the user knows how the target system behaves
   (e.g. "the Alvik takes power on VUSB, VIN is its output"), follow it, explain the consequences,
   and keep the alternative as a footprint option (e.g. diode vs 0 Ω on the same pads).

## 2. Project layout (per board)

```
<Project>/
  README.md                       overview, pin map, power design, mechanical notes, how to regenerate
  <Project>.kicad_pro/.kicad_sch/.kicad_pcb    generated KiCad project (KiCad 7 format, opens in 8/9)
  <Lib>.kicad_sym, <Lib>.pretty/  project-local symbols/footprints (generated)
  sym-lib-table, fp-lib-table     use ${KIPRJMOD}
  Materials/                      datasheets, pinouts, schematics; extracted/ = figures & excerpts
  tools/                          design.py + generators + checks (see section 3)
  firmware/                       pin maps / port kits for the target software, checked against design.py
  fabrication/                    generated production outputs (committed)
  build/                          scratch: netlists, DRC report, router files (git-ignored)
```

## 3. Pipeline (`<Project>/tools/`)

| Step | Command | Output / check |
|---|---|---|
| 1. Libraries | `python3 gen_libs.py` | `<Lib>.kicad_sym`, `<Lib>.pretty/*.kicad_mod`, lib tables |
| 2. Schematic | `python3 gen_schematic.py` | `.kicad_sch`; parts placed with net labels on every pin, notes, title block |
| 3. Netlist check | `kicad-cli sch export netlist -o ../build/net.net ../<P>.kicad_sch && python3 check_netlist.py ../build/net.net` | must print `NETLIST OK` |
| 4. Place PCB | `/usr/bin/python3 gen_pcb.py place` | `.kicad_pro` (rules, net classes), placed board, outline, keep-outs, silkscreen, `.dsn` |
| 5. Router input | `/usr/bin/python3 gen_pcb.py geom` | `build/geometry.json` |
| 6. Route | `python3 router.py` | `build/routes.json`; prints failed nets per pass (GND is completed by pours) |
| 7. Finish | `/usr/bin/python3 gen_pcb.py finish` | re-places, imports routes, GND pours both layers, zone fill, `build/drc_report.txt` |
| 8. Firmware check | `python3 check_firmware.py` | firmware pin map == `design.py` |
| 9. Outputs | `bash export_fab.sh` (from `<Project>/`) | fab zips, stencils, BOM, PDFs, renders, fab README |

Run steps 1–3 after any schematic or library change, and steps 4–8 after any PCB-affecting change.
`finish` always rebuilds from a fresh placement, so it is safe to re-run.

**Acceptance gates before committing:** `NETLIST OK`; DRC **0 violations, 0 unconnected pads, 0
footprint errors**; `FIRMWARE OK` when firmware exists; the silkscreen meets section 5a; then look at the renders.

## 4. Environment setup (cloud container, Ubuntu 24.04)

```sh
sudo apt-get update && sudo apt-get install -y --no-install-recommends kicad kicad-symbols kicad-footprints
pip install numpy scipy cairosvg     # router + renders (run with python3)
```

* Ubuntu 24.04 provides **KiCad 7.0.x**. The KiCad PPA is usually blocked by the network policy.
* **The committed boards are KiCad 10 files** (the user edits in KiCad 10; `.kicad_pcb` version 20260206). KiCad 7
  cannot open them. `sudo bash tools/setup_kicad10.sh` installs KiCad 10.0.8 from the official `kicad/kicad` image
  (layers pulled from `mirror.gcr.io`, unpacked to `/opt/kicad10/rootfs`, no Docker needed) and a `kicad10` wrapper:
  `kicad10 kicad-cli ...` / `kicad10 python3 script.py` run inside that rootfs with the repo copied to
  `/work/KiCad-Designs` (outputs: write to `/work/out`, found at `/opt/kicad10/rootfs/work/out`). KiCad 10's
  `kicad-cli` has **ERC and DRC** (`sch erc`, `pcb drc --schematic-parity`). Generators written for the KiCad 7
  `pcbnew` API must be checked before running them under KiCad 10.
* Schematic↔PCB parity: generated PCBs name nets without the sheet prefix (`VSYS` vs `/VSYS`) and put the reference in
  the footprint Value field, so `--schematic-parity` reports many `net_conflict` / `footprint_symbol_mismatch`
  warnings that are cosmetic. Compare pad→net with names normalised (strip a leading `/`) to see real mismatches.
* `pcbnew` is importable only from the **system** interpreter: run PCB scripts with
  `/usr/bin/python3`, and router/render/check scripts with `python3`.
* KiCad 7 `kicad-cli` has **no DRC/ERC**. DRC runs through `pcbnew.WriteDRCReport()` in `gen_pcb.py`.
  The schematic is checked by `check_netlist.py` against `design.py`. Tell the user to run ERC once
  in the KiCad GUI.
* Running downloaded binaries or third-party code (e.g. the Freerouting jar, importing a downloaded
  library for a test) may be blocked by the sandbox's safety check. Don't work around it. The
  in-repo `router.py` replaces Freerouting. If you need to test third-party code, check it by
  inspection, and tell the user it was not executed.
* Many vendor sites (docs.arduino.cc, fab sites) are outside the network allowlist. Ask the user for
  the PDF or a screenshot rather than guessing. Network changes need the user's approval.

## 5. KiCad / generator gotchas (learned the hard way)

* **Bottom-side footprints:** `FOOTPRINT.Flip(pos, True)` mirrors X. A connector that must match
  a *top-view* pinout when mounted underneath (e.g. Nano headers) must be drawn **pre-mirrored** in
  its footprint. Assert pad positions after placement (`gen_pcb.py` checks pin 1 / pin 16 of J1).
* **Through-hole headers can short against a module on top** when rows overlap (Nano 15.24 mm vs
  Pico 17.78 mm). Use SMD headers on the bottom, or keep THT joints clear of the module.
* **Solder-jumper "Bridged" footprints are net ties** (`net_tie_pad_groups`). The router must treat
  their copper as belonging to both nets (`geometry.json` exports them as `shapes`).
* **Schematic labels:** put a wire stub on every pin and attach the label to the stub end. Never run
  a vertical wire past adjacent pin stubs (2.54 mm pitch): it silently shorts nets. Rotate GND
  symbols outward instead. `check_netlist.py` catches this.
* **KiCad 7 SWIG bug:** after removing tracks or zones from a loaded board, `board.Zones()` and
  `zone.Outline()` return untyped `SwigPyObject`s. Never edit a finished board. Rebuild from
  placement (`finish` calls `place()` first).
* **`pcbnew.ImportSpecctraSES` needs the GUI board.** `gen_pcb.py` parses `.ses` itself if you use
  Freerouting outside the sandbox.
* **Router output is not reproducible run to run:** re-running `router.py` gives different tracks. Once a board is
  routed and checked, don't re-route it for a non-copper change (silkscreen, labels): load the committed board and
  add to it, without refilling the pours (see `gen_pcb.py <board> silk` in Drone_1S_Pico2W).
* **Router (`router.py`):** a 0.2 mm grid A* on two layers with 45° moves and vias. Clearance comes from
  a distance transform of foreign copper, plus a `G/2` margin (`G` is the grid pitch). Board-edge
  distance uses a full `G` margin and a 1 mm grid border, because points on the edge count as inside.
  Required nets route first, then optional ones, then GND, which the pours complete. If routing fails,
  **change the pin mapping** so each group of signals keeps the same order on both connectors
  (fewer crossings). Spending more router passes rarely helps.
* **Pin-map strategy:** map the signals the target actually uses first, to hardware-capable pins
  (UART/I2C/SPI pin pairs, ADC). Wire spare pins only where they route cleanly. Check the full MCU
  function table, not just the pinout card (e.g. RP2040 UART1 on GP20/GP21 isn't on the Pico card).
* **Antenna / RF modules:** respect the datasheet keep-out. Cut a board notch rather than just
  leaving out copper, and keep copper out from under module test pads.
* **Silkscreen markings:** see section 5a (a design requirement, not decoration).
* **Schematic style:** follow [docs/schematic_style/SCHEMATIC_STYLE.md](docs/schematic_style/SCHEMATIC_STYLE.md)
  (SparkFun-style: one dashed block per function, power path left to right, rails as power symbols, wires
  inside blocks and global labels between them). Apply it to a board's schematic the next time it changes.
  Also (SparkFun KiCad boards, 2 Dec): a **Power Rails** table + power-path diagram on the power sheet, converter
  limits and set-point maths beside the part, decoupling caps in a row under their IC, and a hierarchical top sheet
  with sheet pins and buses once a board outgrows two sheets (SCHEMATIC_STYLE 3.1, 6).

## 5c. Routing guidelines

Route in this order and size power for its current: see [docs/routing_guidelines/ROUTING_GUIDELINES.md](docs/routing_guidelines/ROUTING_GUIDELINES.md).
0. the datasheet layout pattern round each IC first (hot loop, SW node, local power areas, each pin's link to its
   own caps / control parts, as the layout example draws it; ROUTING_GUIDELINES section 0),
1. power paths (width from the current: IPC-2221 table; zones above 3 A; one via per amp; small switching loops),
2. decoupling caps, each to its IC pin, right after the main power path (the router does them first: `route_pair`),
3. fast data lines (USB pairs, SPI clock, DShot, crystals: short, over an unbroken GND plane),
4. analog paths (ADC, shunt Kelvin lines, filtered sensor rails: >= 2 mm from SW nodes, motor copper and clocks),
5. regular signals. Write each power net's current in the design file next to its width.

## 5b. Placement checks before routing

Full rules (block placement, alignment, spacing, air wires, silkscreen, assembly PDFs):
[docs/placement_guidelines/PLACEMENT_GUIDELINES.md](docs/placement_guidelines/PLACEMENT_GUIDELINES.md). The items below
are the short form.

Routing time and success are decided at placement. Do these before starting the router, and again after any
placement change (reference: `Pico2W_TestBoard/tools/`).

1. **Air wires and orientation** (`layout_check.py --opt`, run with KiCad 10's Python; it draws the air wires on
   Eco1.User in `build/airwires.kicad_pcb`, `render_place.sh` renders them to `build/air.png`). Layout rule:
   * **Parts align to each other** (rows of resistors, caps along their IC's edge, one axis per block). The 90° / 270°
     choice comes from that alignment and the block's arrangement, not from a search: don't turn a part out of its row.
   * **180° is decided by the air wires**: for every free part (no hand track or power zone on its pads, not a
     connector, module or mechanically placed part) try the flip and keep it when the board's air-wire length
     (minimum spanning tree per signal net, pad to pad: every track, via, stub and zone ignored) drops by more than
     0.5 mm. Repeat until nothing improves; then run the check again: it must report `flip180: none`. Typical wins: a
     crystal whose XIN / XOUT face the wrong pins (one crossing that cost the router 26 minutes), an LGA sensor turned
     toward its MCU pins, a 2-pin part whose signal pad faced away from its net.
   * GND / BAT pads are not in the air-wire sum (they drop to the planes), but **their plane vias must not land under
     a part** (next item). Check the whole board's air-wire picture too: a long fan of wires across a block means a
     part or block is in the wrong place, which no rotation fixes.
   * `--free U3` also tries a part that is normally fixed (here the Pico), to measure what moving it would gain.
2. **No vias under parts.** Fan-out and plane vias (GND, power) sit beside the pad, outside the part's pad / body
   envelope (courtyard less its margin), on both sides of the board: never between a part's pads or under its body.
   The exceptions are the vias the **datasheet asks for**: thermal vias inside an exposed pad (QFN / PowerPAD grid),
   the USB-C A/B pin joins between the pad rows, a module's own underside pads, and the cell-holder contact via
   islands (no top part over them either). List each exception in the check (`EXEMPT` in `layout_check.py`) with its
   reason. The generator enforces it with `plane_fanout(keepout=...)` (`via_keepout()` in
   `Pico2W_TestBoard/tools/gen_pcb.py`); `layout_check.py` must report `vias under parts: 0`.
3. **Spacing for hand assembly** (the user hand-assembles every board), between the **KiCad library courtyards**
   (pads + body + library margin; a courtyard gap holds for pad-pad, body-body and pad-body; PLACEMENT_GUIDELINES 3):
   * **1.0 mm preferred** wherever nothing constrains the placement.
   * **0.5 mm minimum** where it is tight. **Anything below 0.5 mm is agreed with the user first** (`SPACING_OK`).
   * **2.0 mm round special ICs** (pin pitch ≤ 0.65 mm) for every part not in that IC's own circuit; its own parts
     keep the 0.5 mm minimum.
   * Spread passives rather than pack them, rows included. When a part moves off copper built for it (a frame block's
     zone), the generator adds a same-net bridge zone (`zone_bridges()` in `Pico2W_TestBoard/tools/gen_pcb.py`) and
     checks every served pad still touches it (`zone_pad_check()`).
   * `layout_check.py` finds the special ICs from their pad pitch and lists pairs below 0.5 mm, unrelated parts within
     2 mm of a special IC, and pairs between 0.5 and 1.0 mm (acceptable only where constrained).
4. **Alignment round special ICs** (placement order, the user's practice):
   0. **Consult the datasheet's layout guidelines and layout example first** (PLACEMENT_GUIDELINES rule 9): place
      the IC's input / output caps, inductor and control parts on the sides the example shows, mapped pin by pin onto
      the IC's orientation, and keep the analog / control pins' side free for their own small parts.
   1. **Decoupling caps first**, each at its pin (shortest loop pin -> cap -> GND via), per the datasheet layout.
   2. **Their orientation sets each side of the IC**: the caps on one side share one orientation and line up in one
      row (top / bottom side) or column (left / right side), horizontally and vertically aligned with each other and
      with the IC's pins.
   3. **Then the resistors and other parts** of the IC's circuit (pull-ups, dividers, set resistors: less critical for
      short paths) around it, turned like the caps on their side and aligned to the same rows / columns.
   4. Inductors and the hot loop follow the datasheet layout (section 5c, ROUTING_GUIDELINES 1.2), not the caps.
   `layout_check.py` lists, per special IC, parts turned against their side's caps, parts out of the side's row /
   column, and parts aligned with nothing (no other cluster part, pin or IC centre line within 0.05 mm).
5. **Room at fine-pitch parts:** keep 2-3 mm free beside 0.5 mm-pitch LGA / QFN parts for escapes and vias. Watch for
   same-net pins split by another pin (BMI088 MISO on pins 10 and 15 round VDDIO 11): they need a via and space to
   reach it. Keep decoupling caps close but not in that escape path.
6. **Vias go through every layer:** a part on one side can sit under a module on the other, but its vias land in the
   module's pads. Under a castellated Pico, put such parts between the two pin rows. Likewise, holder / connector pegs
   (NPTH) and THT pins pass through: keep them clear of the other side's pads and test pads.
7. **Reusing a tuned bottom-side block on the top:** mirror it across a horizontal line, (x, y) -> (x + dx, dy - y),
   and find each part's top rotation by matching its pads (`mirror_rot` in `Pico2W_TestBoard/tools/gen_pcb.py`); its
   copper areas mirror the same way. That keeps the block's geometry (and its routing) intact.
8. **Long router runs:** background jobs stop after 2 hours (run the router detached with `nohup`). Give it a cap on A* expansions per attempt (an
   unreachable target in a wide window otherwise searches for half an hour; but at a 0.05 mm grid a long valid net needs
   ~10 M expansions, so a 1.5 M cap failed 27 of 63 nets) and a checkpoint after every net; route the
   rest incrementally with the saved routes as fixed copper (`TB_FIXED` + `merge_routes.py`). If a net fails, spread
   the parts round it before re-running: more passes rarely help.

## 5a. Silkscreen for hand assembly (required)

Full rules: [PLACEMENT_GUIDELINES.md](docs/placement_guidelines/PLACEMENT_GUIDELINES.md) section 5. **Two assembly PDFs**
come from one set of label positions: values / names and reference designators on different layers at the same spots;
the silkscreen carries the values for hand assembly (default) or the designators for machine assembly
(`tools/export_release.py`: `<P>_assembly_hand.pdf` / `<P>_assembly_machine.pdf` for every finished board; the
silkscreen itself follows `TB_ASSEMBLY` / `FRAME_ASSEMBLY=machine`).

The user hand-assembles every board from the silkscreen, so a board is not ready for fabrication until
anyone can place every part correctly from the silkscreen alone, without the schematic.

1. **Every passive shows its value** (R, C, L, ferrite) next to its footprint, in short form: `5k1`, `240R`,
   `0R`, `10u`, `100n`, `4u7`, `1uH`. Values come from the BOM in `design.py`, never typed into the
   generator. A DNP (not populated) part prints **`DNP`**, no value: the user
   decides from the design what to fit there if it is needed.
2. **Every IC and module shows pin 1** with a solid dot (≥ 0.35 mm) just outside the package corner, clear
   of the pads, so it stays visible after the part is placed. A stock footprint's small triangle or corner
   tick doesn't count. Print the IC's reference or part name beside it (`U1 BQ25606`).
3. **Every polarised part shows its direction**: diodes and LEDs with a diode symbol (bar at the cathode) plus
   `K` or the cathode net name, from the real pad positions (`diode_mark()`); electrolytic or tantalum
   capacitors with `+`.
4. **Every connector shows pin 1 and its pin functions** where there's room: power polarity (`+` / `-`,
   `BAT+`), signal names (`GND D- D+ GND`, `- - S +` on ESC seats), switch positions (`ON` / `OFF`),
   cell tab polarity.
5. **Board identity**: board name and revision (`V01`), and a `FRONT` / orientation arrow where it matters.
   Drone frames also carry each motor's spin direction (circular arrow + `CW` / `CCW`, PLACEMENT_GUIDELINES rule 39).
5b. **User-facing labels (SparkFun study, 2 Dec; PLACEMENT_GUIDELINES 5.1, rules 33-38)**: header pin names in filled
   tags (knocked-out text), connector names on their outer side; buttons, LEDs and test points named by function
   (`RESET`, `BOOT`, `CHG`, `STAT`, `MEAS`); input limits and polarity (`6-15V`, `11V MAX!`, + -o- -); assembly-direction
   notes; bracket outlines on connectors / buttons / modules; board name (and our own logo) in free space; ordering
   notes on Fab outside the outline. Machine-assembly boards drop the values from the silk, the user labels stay.
6. **Legibility**: the fixed text sizes of PLACEMENT_GUIDELINES rule 31 (values and pin names 0.7 mm,
   IC / connector names 1.0 mm, block titles 1.2 mm, board title 3.0 mm; strokes ≥ 0.15 mm), never shrunk; never over
   pads or exposed copper (silk is clipped by the mask), never under a part where it disappears once fitted. Bottom-side text is
   mirrored so it reads correctly from below.
7. **Reference implementation**: `PicoBalancer/tools/gen_pcb.py` `silk_pass()`; the two-sided version is in
   `Drone_1S_Pico2W/tools/gen_pcb.py` (labels placed automatically in the first free spot beside the part, pin-1
   dots and cathode bars placed first, a label that doesn't fit is reported, never printed over pads). Make room by
   moving parts, not by moving labels away from their part.
   **Value position and labelling order** (user practice, full text in PLACEMENT_GUIDELINES section 5): small parts'
   values first, then IC names, then connector names, then block titles. A value is **rotated with its part, on the
   part's top side, 0.1 mm above the part's silk box** (passives and ICs: a silk box round the pads, 0.05 mm off
   them, 0.1 mm line; the IC pin-1 dot outside its corner): horizontal part -> horizontal value centred above; vertical part ->
   vertical value centred on its left - along the long side, never off the part's ends (user 5 Dec; reference: the
   test board's silkscreen, `Pico2W_TestBoard/Pico2W_TestBoard.kicad_pcb`). Connectors the same. IC names horizontal at the nearest free spot. Passives'
   stock silk body marks are removed (diode / LED polarity marks stay). Fixed sizes, never shrunk (table in
   PLACEMENT_GUIDELINES rule 31): values / designators / pin names 0.7 mm, IC / connector / test-pad names 1.0 mm,
   block titles and board notes 1.2 mm bold, board title 3.0 mm bold; a label that does not fit is discussed with the
   user.
   **Titles are horizontal:** block titles, IC names and connector names are printed horizontally (the generator
   never rotates them: `horizontal=` in `silk_pass`); if one finds no horizontal spot, it is reported and the user is
   consulted for another solution (a shorter or shared title, moving parts) instead of rotating it.
   **Block titles follow their parts:** never fixed coordinates. They are computed from the block's courtyards
   (`block_title()` in `Pico2W_TestBoard/tools/gen_pcb.py`: candidate spots above first, then below / beside the
   block) and placed after the values (`late`), so a moved block takes its title along and a title never pushes a
   value out. Agreed exceptions sit next to the label in the generator with the reason (test board: `MOTOR` vertical).
8. **Check it**: render each side's silkscreen + mask openings (`kicad-cli pcb export pdf`, bottom
   mirrored), and confirm that every BOM line has a value, every IC a pin-1 dot, every polarised part a
   direction mark and every connector its pin functions. Report anything that couldn't fit and where its
   value is shown instead (the assembly PDF).

## 6. Manufacturing defaults

Design to the **strictest** fab the user might use, so one copper design fits all of them:

| Rule | Value used | Driven by |
|---|---|---|
| Track / space | ≥ 0.25 / 0.20 mm (signals), 0.5 mm power | margin over 6 mil |
| Via | 0.6 / 0.3 mm (power 0.8 / 0.4) | 0.3 mm min drill at JLCPCB / Seeed / 4project |
| Copper to edge | **0.4 mm** | OSH Park 15 mil |
| Silkscreen | strokes ≥ 0.15 mm | OSH Park ~5 mil, JLC 0.15 mm |
| Finish | ENIG recommended (flat pads for castellations / stencils) | |
| Passives | R / C **0603**; bulk capacitors (≥ 10 µF) **0805 or 1206**; LEDs **0805**; nothing smaller than 0603 | hand assembly (root README "Design rules", checked by `check_bom.py`) |
| Custom parts | symbols / footprints in the shared `Libraries/` (KD_*), not project-local | reuse across designs |

`export_fab.sh` produces one board zip per fab, all from the same copper:

| Fab | Package |
|---|---|
| OSH Park | RS-274X, no X2, Protel names `.GTL/.GBL/.GTS/.GBS/.GTO/.GBO/.GKO`, drill `.XLN` (inch) |
| JLCPCB | KiCad default names (Protel extensions), Excellon mm, PTH/NPTH |
| Seeed Fusion | as OSH Park, drill `.TXT` |
| 4project.co.il | any of the above; default "6 mil / 0.3 mm" settings |
| Stencils | separate top / bottom zips: paste layer + outline. Apply module datasheet over-paste (e.g. Pico W +0.3 mm per side) via `solder_paste_margin` |

The user **hand-assembles**. Don't generate assembly-service files (CPL/LCSC BOM) unless asked. Do
write a hand-assembly order in the fab README (double-sided boards: which side first, alignment jigs,
polarity, pre-power checks).

## 7. Firmware

When a board replaces or adapts a controller, ship a port kit in `<Project>/firmware/`:
drop-in pin definition files, plus a patch script for the upstream library. The script must apply
every edit all-or-nothing, check the exact number of matches, and refuse to run twice. Add a
`check_firmware.py` that compares the pin map to `design.py`. Document platform limits (e.g. RP2040:
one extra thread).

## 8. Git workflow

* Work on the session's feature branch, and commit after each verified step with a descriptive message.
* Bump the board revision (`gen_schematic.py` title block, `gen_pcb.py` title block and silkscreen)
  for any change to copper or the electrical design, and regenerate outputs so file headers carry it.
* Push to `main` only when the user asks: fast-forward `main` to the feature branch.
* `build/`, `*.kicad_prl`, `*-backups/`, `__pycache__/` are ignored. Generated KiCad files and
  `fabrication/` **are** committed, so the repo is usable without running the tools.
* Never commit downloaded tools, wheels or other build debris.

## 9. Starting a new project – checklist

1. Collect datasheets, pinouts and schematics into `<NewProject>/Materials/`. Extract the key figures.
2. Copy `Pico_Alvik_Adapter/tools/` → `<NewProject>/tools/` and rename `PROJECT`/`LIB` in `design.py`.
3. Rewrite `design.py` with the pin tables, `SIGNALS` (required first), `build_nets()`, `COMPONENTS`,
   board geometry, keep-outs and the power design (state assumptions in comments).
4. Adapt `gen_libs.py` (custom symbols/footprints), `gen_schematic.py` (placement, notes) and
   `gen_pcb.py` (`BOTTOM_PARTS`, outline, keep-outs, silkscreen).
5. Run the pipeline (section 3) until all gates pass; before routing, do the placement checks of section 5b
   (docs/placement_guidelines/PLACEMENT_GUIDELINES.md)
   (rotation check, room at fine-pitch parts, vias / pegs vs the other side). Review the schematic PDF and the renders.
6. Write `<NewProject>/README.md` (overview, pin map, power design with sources, mechanical notes,
   regenerate steps) and `tools/fabrication_README.md` (fab table, stencils, hand assembly).
7. Add the project to the root `README.md` table. Commit and push the branch. Push `main` when
   asked.
