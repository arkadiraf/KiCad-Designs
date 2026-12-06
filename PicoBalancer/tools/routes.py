"""Hand routing, board coordinates in mm (centre origin, y down, top view) - imported by gen_pcb.py.

T(net, width, points..., layer="F")   track through the points (F = top, B = bottom copper)
V(net, x, y, d=0.6, drill=0.3)        via (power vias 0.8 / 0.4)
Z(net, points..., layer="F")          solid local copper area (priority 2 over the GND pour)

Re-routed block by block after the 5 Dec 2026 placement rework (the routes of the earlier placement are in git history,
before this file's 5 Dec rewrite). Each block follows its datasheet layout; nets that leave a block end in a stub or a
via at the block's edge and are carried on with the next block.
"""
TRACKS, VIAS, ZONES = [], [], []
PAD_SOLID = []                                    # (ref, pad): solid to the GND pour (pins also tied to an exposed pad)


def T(net, w, *pts, layer="F"):
    TRACKS.append((net, layer, w, pts))


def V(net, x, y, d=0.6, drill=0.3):
    VIAS.append((net, x, y, d, drill))


def Z(net, *pts, layer="F"):
    ZONES.append((net, layer, pts))


def gvia(x, y, px=None, py=None, w=0.4):
    """GND via at (x, y), with a short track from the pad centre (px, py) when given."""
    if px is not None:
        T("GND", w, (px, py), (x, y))
    V("GND", x, y)


# ===================================================================================================================
# 1. Charger U6 BQ25606 (RGE VQFN-24, rotation 0, centre (-1.36, -35.0)); everything below is relative to U6 (R()).
#    Pins: left x -1.96: 1 VBUS, 2 NC, 3 D+, 4 D-, 5 STAT, 6 GND (y -1.25 .. 1.25); bottom y 1.96: 7 PG, 8 ILIM, 9 GND,
#    10 ICHG, 11 TS, 12 VSET (x -1.25 .. 1.25); right x 1.96: 13 BAT, 14 BAT, 15 SYS, 16 SYS, 17 GND, 18 GND (y 1.25 ..
#    -1.25); top y -1.96: 19 SW, 20 SW, 21 BTST, 22 REGN, 23 PMID, 24 VBUS (x 1.25 .. -1.25); exposed pad 2.7 mm GND.
#
#    Datasheet 12.1 / Fig. 12-2, in its order, with the frame's tuned charger copper (FRAME_CHG_AREAS_REL in
#    Drone_1S_Pico2W/tools/gen_pcb.py: the same block, mirrored, so its offsets apply here 1:1):
#    1. Input caps at PMID: C21 / C22 straight up from pin 23 in one local area, between C26 and the VBUS lane; their
#       GND pads with vias to the bottom GND pour.
#    2. SW: pins 19 / 20 -> L1 pad 1 and C27 in one small area (the frame's shape), top layer only, nothing under it
#       but the GND pour (REGN crosses it once, at right angles, on the bottom).
#    3. Output caps near L1 and the IC: SYS area pins 15 / 16 -> C23 -> L1 pad 2 -> C24; BAT area pins 13 / 14 -> C25.
#    4.-5. One ground point: the exposed pad. GND pins 6, 9, 17, 18 tie into it on top; 5 thermal vias in the gaps of
#       its paste grid take it to the bottom pour (7). Cap grounds go to the pours by their own vias.
#    6. Small caps at their pins: C26 (REGN) and C27 (BTST) right above pins 22 / 21; C20 (VBUS) by pin 1.
#    8. Vias sized for the current: BAT area -> 6 vias (3 A charge, ~0.5 A per via, as the frame).
#    Signals: D+ / D- / PG / CHG_STAT end at vias for the next blocks (USB, Pico); VBUS leaves as a 1.5 mm lane up the
#    left of the channel (to J5); VSET (pin 12) stays unconnected (4.208 V).
#
#    Up to 3 A charge (user 5 Dec). ICHG = KICHG / R15 = 677 / 240 = 2.82 A (2.66-2.98 A; 1.41 A per cell); input limit
#    = D+/D- detection (DCP / divider 4: 2.4 A, SDP 0.5 A) or ILIM = 478 / R16 150 = 3.19 A for an unknown adapter
#    (VINDPM 4.3 V backs off a weaker source). From 5 V at ~90 %, 2.4 A in gives ~2.8 A out at 3.7 V, less near 4.2 V.
#    Copper (IPC-2221, 1 oz outer: 3 A ~1.4 mm at +10 C, ~0.9 mm at +20 C; short areas may be narrower):
#      VBUS J5 -> U6   1.5 mm lane (J5 VBUS pins 5 A together, A/B pairs joined at the connector)
#      SW              frame area, >= 1.2 mm, ~5 mm long (L1 Isat 6.2 A, IR 10 A)
#      SYS             L1.2 column 2.9 mm, neck at pins 15 / 16 2.4 mm, the space by L1 filled
#      BAT             pins 13 / 14 -> area -> 9 vias (~0.35 A each) -> bottom area + 2.0 mm trunk to the cells
#      GND             3 x 3 thermal vias in the exposed pad (~1.3 W in the IC + L1 at 3 A); top and bottom pours,
#                      the bottom left whole under the IC (only REGN / SYS-LED tracks and the BAT trunk beside it)
# ===================================================================================================================
_U6 = (-1.36, -35.0)


def R(x, y):
    return (round(_U6[0] + x, 3), round(_U6[1] + y, 3))


def RT(net, w, *pts, layer="F"):
    T(net, w, *[R(*p) for p in pts], layer=layer)


def RV(net, x, y, d=0.6, drill=0.3):
    V(net, *R(x, y), d, drill)


def RZ(net, x0, y0, x1, y1, layer="F"):
    Z(net, R(x0, y0), R(x1, y0), R(x1, y1), R(x0, y1), layer=layer)


def RZP(net, *pts, layer="F"):
    Z(net, *[R(*p) for p in pts], layer=layer)


# --- power areas (frame / Fig. 12-2) ---------------------------------------------------------------------------------
RZP("CHG_SW", (0.6, -2.2), (2.4, -2.2), (2.4, -5.4), (5.0, -5.4), (5.0, -7.0), (2.4, -7.0), (2.4, -7.6), (0.6, -7.6),
    (0.6, -6.2), (1.2, -6.2), (1.2, -2.6), (0.6, -2.6))                       # pins 19 / 20 -> C27.2, L1.1
RZP("SYS", (2.05, 0.42), (7.6, 0.42), (7.6, -2.45), (9.2, -2.45), (9.2, -10.6), (6.3, -10.6), (6.3, -8.3),
    (6.06, -8.3), (6.06, -4.1), (4.58, -4.1), (4.58, -5.15), (2.65, -5.15), (2.65, -0.42), (2.05, -0.42))
#   pins 15 / 16 -> C23, L1.2, C24. 3 A (5 Dec): the neck at the pins 2.4 mm, the L1.2 column 1.9 -> 2.9 mm (to 0.25 mm
#   from L1.1); the free space between the SW area and the column, under L1.1, filled (user: the 0.6 mm link from the
#   column round C23's GND pad was tight; that space was a GND island the pour dropped). 0.25 mm from the SW copper,
#   L1.1 and the C23 / C24 GND pads
RZP("BAT", (2.05, 0.6), (2.05, 1.45), (2.8, 1.45), (2.8, 3.4), (7.6, 3.4), (7.6, 0.6))   # pins 13 / 14 -> C25
#   (C23 / C25 1 mm east, user 5 Dec: SYS and BAT areas 1 mm wider)
RZP("PMID", (-0.55, -2.9), (-0.55, -3.9), (-2.8, -3.9), (-2.8, -10.3), (-5.15, -10.3), (-5.15, -9.3), (-3.95, -9.3),
    (-3.95, -3.9), (-4.15, -3.9), (-4.15, -5.3), (-5.15, -5.3), (-5.15, -2.9))
#   pin 23 west, up into C21's PMID pad, and up between C21 and C26 into C22's PMID pad (above C21's GND pad)
RZP("VBUS", (-7.9, -12.5), (-6.4, -12.5), (-6.4, -2.5), (-1.1, -2.5), (-1.1, -1.75), (-7.9, -1.75))
#   pin 24 (top end) and C20, and the lane north, left of the PMID caps (under BT1's plastic body): 1.5 mm for up to
#   3.2 A input (ILIM; IPC-2221 1 oz outer ~1.4 mm for 3 A at +10 C)
# pin escapes into the areas (0.25 mm, the pin width)
RT("CHG_SW", 0.25, (1.25, -1.96), (1.25, -2.5))
RT("CHG_SW", 0.25, (0.75, -1.96), (0.75, -2.5))
RT("PMID", 0.3, (-0.75, -1.96), (-0.75, -3.4))
RT("VBUS", 0.25, (-1.96, -1.25), (-2.55, -1.25), (-2.55, -2.0))            # pin 1 up into the VBUS area
RT("SYS", 0.25, (1.96, -0.25), (2.4, -0.25))
RT("SYS", 0.25, (1.96, 0.25), (2.4, 0.25))
RT("BAT", 0.25, (1.96, 0.75), (2.4, 0.75))
RT("BAT", 0.25, (1.96, 1.25), (2.4, 1.25))
for x in (4.0, 4.8, 5.6):
    for y in (1.2, 2.1, 3.0):
        RV("BAT", x, y)                           # BAT area -> bottom: 9 vias for 3 A (~0.35 A each)
RZP("BAT", (3.65, 0.6), (8.2, 0.6), (8.2, 42.4), (6.2, 42.4), (6.2, 3.4), (3.65, 3.4), layer="B")
#   bottom BAT area under the vias and a 2.0 mm trunk south (3 A charge current) to the BAT bus between the cell FETs
#   (section 3, board y +4.5 .. +7.6)

# --- small caps at their pins --------------------------------------------------------------------------------------
RT("CHG_BTST", 0.25, (0.25, -1.96), (0.25, -4.55), (0.5, -4.85))            # pin 21 -> C27.1
RT("REGN", 0.25, (-0.25, -1.96), (-0.25, -4.4), (-1.95, -4.4), (-1.95, -5.33))   # pin 22 -> C26.1
RV("REGN", -1.2, -4.4)                            # REGN -> R17 (TS bias) on the bottom, round the IC's east side
RT("REGN", 0.25, (-1.2, -4.4), (3.3, -4.4), (3.3, 3.8), (5.15, 4.2), layer="B")
RV("REGN", 5.15, 4.2)
RT("REGN", 0.25, (5.15, 4.2), (5.15, 5.28))

# --- ground: exposed pad, GND pins, cap grounds ------------------------------------------------------------------
for x in (-0.95, 0.0, 0.95):
    for y in (-0.95, 0.0, 0.95):
        RV("GND", x, y)                           # 3 x 3 thermal vias (Fig. 12-2; 3 A: ~1.3 W in the IC + L1)
PAD_SOLID += [("U6", n) for n in ("6", "9", "17", "18")]
RT("GND", 0.2, (-1.96, 1.25), (-1.3, 1.25))       # pin 6
RT("GND", 0.2, (-0.25, 1.96), (-0.25, 1.3))       # pin 9
RT("GND", 0.2, (1.96, -0.75), (1.3, -0.75))       # pin 17
RT("GND", 0.2, (1.96, -1.25), (1.3, -1.25))       # pin 18
for (px, py), (vx, vy) in (
        ((-5.35, -0.47), (-6.25, -0.45)),         # C20 (VBUS cap)
        ((-4.65, -7.27), (-5.85, -7.27)),         # C21 (PMID)
        ((-4.65, -11.7), (-4.65, -12.8)),         # C22 (PMID)
        ((8.45, -1.45), (10.0, -1.45)),           # C23 (SYS)
        ((5.55, -10.47), (4.4, -10.47)),          # C24 (SYS)
        ((8.45, 1.5), (10.0, 1.5)),               # C25 (BAT), east of the bottom BAT trunk
        ((-1.95, -6.88), (-1.95, -7.95)),         # C26 (REGN)
        ((-2.2, 6.92), (-2.2, 7.8)),              # R16 (ILIM)
        ((0.25, 6.92), (0.25, 7.8)),              # R15 (ICHG)
        ((2.7, 6.92), (1.9, 7.75)),               # R18 (TS)
        ((7.6, 6.92), (8.9, 6.92))):              # R19 (TS), east of the bottom BAT trunk
    T("GND", 0.4, R(px, py), R(vx, vy))
    RV("GND", vx, vy)

# --- signals -------------------------------------------------------------------------------------------------------
RT("USB_DP", 0.2, (-1.96, -0.25), (-2.6, -0.25), (-3.3, -0.45))
RV("USB_DP", -3.3, -0.45)                         # -> J5 on the bottom
RT("USB_DM", 0.2, (-1.96, 0.25), (-2.6, 0.25), (-3.9, 0.45))
RV("USB_DM", -3.9, 0.45)                          # 0.6 west of D+'s: the pair from J5 comes straight down onto both
RT("CHG_ILIM", 0.2, (-0.75, 1.96), (-0.75, 3.9), (-2.2, 4.6), (-2.2, 5.28))         # pin 8 -> R16
RT("CHG_ICHG", 0.2, (0.25, 1.96), (0.25, 5.28))                                       # pin 10 -> R15
RT("CHG_TS", 0.2, (0.75, 1.96), (0.75, 3.8), (2.7, 4.6), (2.7, 5.28))               # pin 11 -> R18.1
RT("CHG_TS", 0.2, (2.7, 5.28), (3.9, 5.28), (3.9, 6.92), (5.15, 6.92))              # -> R17.2 between the rows
RT("CHG_TS", 0.2, (5.15, 6.92), (6.4, 6.92), (6.4, 5.28), (7.6, 5.28))              # -> R19.1
RT("CHG_TS", 0.2, (6.4, 6.92), (6.4, 12.0), (-1.27, 12.0), (-1.27, 13.45))          # -> TH1.1 under the LED row
RT("CHG_PG", 0.2, (-1.25, 1.96), (-1.25, 2.8), (-1.6, 3.3))
RV("CHG_PG", -1.6, 3.3)                           # -> Pico GP (CHG_PG) on the bottom
RT("CHG_STAT_OD", 0.2, (-1.96, 0.75), (-2.6, 0.75), (-3.4, 1.55), (-3.4, 8.5), (-3.46, 9.7))   # pin 5 -> D1.1
RT("CHG_STAT_OD", 0.2, (-3.4, 8.5), (4.55, 8.5), (4.55, 9.7))                       # -> R36.1 above the row
RT("CHG_LED", 0.25, (-5.34, 9.7), (-5.34, 11.0), (-1.07, 11.0), (-1.07, 9.7))       # D1.2 -> R20.2 under the row
RV("SYS", 2.6, 0.0)                               # SYS area -> R20.1 (LED supply) on the bottom
RT("SYS", 0.3, (2.6, 0.0), (2.6, 11.0), (0.58, 11.0), layer="B")
RV("SYS", 0.58, 11.0)
RT("SYS", 0.3, (0.58, 11.0), (0.58, 9.7))
RT("CHG_STAT", 0.2, (2.89, 9.7), (2.89, 10.5), (3.3, 11.2))
RV("CHG_STAT", 3.3, 11.2)                         # -> Pico GP4 on the bottom (east of the SYS run)


# ===================================================================================================================
# 2. USB-C J5 (GCT USB4235 vertical, USB 2.0: pad rows A y -93.86 / B y -92.14, 0.5 mm pitch) -> charger U6
#    * VBUS (5 A for the 4 pins together; up to 3.2 A here): each A / B pair tied in the row gap (A4-B9 x -1.25,
#      A9-B4 x +1.25), both pairs joined over the top of the connector (0.8 mm, each carries half), then 1.5 mm west
#      and down the left of the channel (x -8.5, under BT1's plastic body, 1.2 mm clear of its locating hole) into the
#      charger's VBUS area (section 1).
#    * CC1 (A5, enclosed by the VBUS loop) -> via -> bottom -> R13; CC2 (B5) -> R14 on top (5.1 k pull-downs: sink; R13 / R14 mirrored
#      about the USB centre line, x -3.0 / +3.0).
#    * D+ : A6 -> B6 across the row gap on top, B6 -> via. D- : A7 -> via above the row -> bottom -> B7's via below it
#      (the reversible pairs cross; B7 joins on top). D+ / D- then run as a pair on the bottom (0.2 mm, 0.6 mm pitch,
#      no stubs, 2 vias each) down the channel at x -5.26 / -4.66 to the charger's D- / D+ vias; full speed BC1.2
#      detection only, so no length tuning (ROUTING_GUIDELINES: FS pair rule).
#    * GND: A1-B12 / A12-B1 tied in the row gap, a via each side; the shell pads join the top pour.
# ===================================================================================================================
for x in (-2.75, 2.75):                                          # GND A1-B12, A12-B1
    T("GND", 0.3, (x, -93.86), (x, -92.14))
gvia(-3.3, -91.2, -2.75, -92.14, 0.3)
gvia(3.3, -91.2, 2.75, -92.14, 0.3)
for x, xo in ((-1.25, -1.4), (1.25, 1.4)):                       # VBUS A4-B9, A9-B4 and the stubs north
    T("VBUS", 0.3, (x, -93.86), (x, -92.14))
    T("VBUS", 0.3, (x, -93.86), (x, -94.5), (xo, -94.65))
    T("VBUS", 0.5, (xo, -94.65), (xo, -96.4))
T("VBUS", 0.8, (1.4, -96.4), (-1.4, -96.4))                      # over the top: joins the pairs
T("VBUS", 1.5, (-1.4, -96.4), (-8.51, -96.4), (-8.51, -47.6))    # west and down the channel into the VBUS area
T("USB_CC1", 0.2, (-0.75, -93.86), (-0.75, -94.7), (-0.4, -95.0))
V("USB_CC1", -0.4, -95.0)
T("USB_CC1", 0.2, (-0.4, -95.0), (-2.3, -95.0), (-2.3, -91.1), (-3.0, -90.4), layer="B")
V("USB_CC1", -3.0, -90.4)
T("USB_CC1", 0.25, (-3.0, -90.4), (-3.0, -89.23))
T("USB_CC2", 0.2, (0.75, -92.14), (0.75, -91.6), (2.2, -90.15), (3.0, -90.15), (3.0, -89.23))
gvia(-4.1, -87.58, -3.0, -87.58)                                 # R13 / R14 GND
gvia(4.1, -87.58, 3.0, -87.58)
T("USB_DP", 0.2, (-0.25, -93.86), (-0.25, -93.2), (0.25, -92.8), (0.25, -92.14))   # A6 -> B6 in the row gap
T("USB_DP", 0.2, (0.25, -92.14), (0.25, -90.8))
V("USB_DP", 0.25, -90.8)
T("USB_DM", 0.2, (0.25, -93.86), (0.25, -94.7), (0.5, -95.0))    # A7 north
V("USB_DM", 0.5, -95.0)
T("USB_DM", 0.2, (-0.25, -92.14), (-0.25, -91.4), (-0.75, -90.8))   # B7 south
V("USB_DM", -0.75, -90.8)
T("USB_DM", 0.2, (0.5, -95.0), (0.5, -93.6), (-0.75, -92.35), (-0.75, -89.8), (-5.26, -85.29), (-5.26, -34.55),
  layer="B")                                                     # A7 -> B7 under the rows, then the pair south
T("USB_DP", 0.2, (0.25, -90.8), (0.25, -89.8), (-4.66, -84.89), (-4.66, -35.45), layer="B")


# ===================================================================================================================
# 3. Cells -> fuses -> reverse-polarity FETs -> BAT (design.py: BTx+ -> Fx -> Qp drain, Qp source -> BAT; Qn pulls the
#    Qp gate low when CELLx > ~1 V; 1M keeps an empty holder off). Up to 2.2 A per cell out (boost at its limit),
#    1.4 A in (2.82 A charge shared).
#    * CELLx: 2.5 mm trunk on top from the holder's + pad (top end, y -89.6) down under the holder's plastic body
#      (x -/+17.5, clear of BT1's locating hole at (-11.68, -22.36)), in to x -/+14 past the - pad, into Fx pad 1.
#    * CELLx_F: Fx pad 2 -> Qp drain pad in one solid area.
#    * BAT: Qp source pins -> one top BAT bus between the FET groups (y +4.5 .. +7.6, x -12.9 .. 12.9: under R28 on the
#      left, over R29 on the right, both Rgs BAT pads in it); the charger's bottom BAT trunk ends under it in 6 vias.
#      Loads (boost, Pico switch) take BAT from here with their blocks.
#    * Gates: Q1's gate pin faces away from Q3 across the BAT copper -> one bottom hop to Q3's drain; Q2's gate pin
#      faces R29 / Q4 -> all on top. Qn gates -> their 10k (R30 / R31) above the Qn.
#    * CELLx sense (0.25 mm, mA): from Fx pad 1 (cell side, design: "Qn senses CELLx at the holder") outward round
#      Fx / Qp, under the 1M and the Qn to the 10k.
#    * Holder - pads (GND): solid to the top pour, 6 vias each beside the pad to the bottom pour.
# ===================================================================================================================
for sx in (-1, 1):
    k = "1" if sx < 0 else "2"
    cell, cellf = f"CELL{k}", f"CELL{k}_F"
    X = lambda x: sx * x
    T(cell, 2.5, (X(19.68), -88.0), (X(17.5), -86.0), (X(17.5), -19.0), (X(14.0), -15.5), (X(14.0), -3.97))
    Z(cellf, (X(15.58), 0.4), (X(13.4), 0.4), (X(13.4), 7.0), (X(15.58), 7.0))           # Fx pad 2 -> Qp drain
    T(cell, 0.25, (X(14.5), -3.97), (X(16.8), -3.97), (X(16.8), 12.8), (X(6.3), 12.8), (X(5.81), 12.3), (X(5.81), 11.62))
    PAD_SOLID.append((f"BT{k}", "2"))
    for x, y in ((23.6, -12.5), (23.6, -10.3), (23.6, -8.1), (21.5, -5.8), (19.7, -5.8), (17.9, -5.8)):
        V("GND", X(x), y)                                                                  # holder - pad -> bottom pour
T("CELL1", 0.25, (-16.8, 11.5), (-15.32, 11.5))                                            # -> R32 (1M) pad 1
T("CELL2", 0.25, (13.68, 12.8), (13.68, 11.5))                                             # -> R33 (1M) pad 1 (west pad)
Z("BAT", (-12.9, 5.49), (-11.0, 5.49), (-11.0, 6.75), (-8.9, 6.75), (-8.9, 4.5), (12.9, 4.5), (12.9, 6.5), (11.0, 6.5),
  (11.0, 5.25), (9.4, 5.25), (9.4, 7.6), (-10.0, 7.6), (-10.0, 8.9), (-12.9, 8.9))        # the BAT bus (+ a tab
#                                                                                            under it for the boost vias)
for x in (5.3, 6.3):
    for y in (5.0, 6.0, 7.0):
        V("BAT", x, y)                                                                     # charger's bottom trunk -> bus
# left: Q1 (rot 180, gate pin 4 on top) - R28 - Q3 - R30
T("Q1P_G", 0.25, (-12.5, 5.03), (-10.12, 5.03), (-10.12, 6.0))
T("Q1P_G", 0.25, (-10.12, 5.03), (-9.6, 4.2))
V("Q1P_G", -9.6, 4.2)
T("Q1P_G", 0.25, (-9.6, 4.2), (-7.3, 4.2), (-7.3, 11.7), layer="B")                        # under the BAT bus
V("Q1P_G", -7.3, 11.7)
T("Q1P_G", 0.25, (-7.3, 11.7), (-8.56, 10.8))                                              # -> Q3 drain
T("Q1N_G", 0.25, (-10.44, 9.85), (-9.8, 9.2), (-6.4, 9.2), (-5.81, 9.97))                 # Q3 gate -> R30
gvia(-13.68, 10.25, -13.68, 11.5)                                                          # R32 GND
gvia(-8.9, 12.1, -10.44, 11.75)                                                            # Q3 source (east: the
#                                                                                            boost BAT trunk runs below)
# right: Q2 (rot 0, gate pin 4 at the bottom) - R29 - Q4 - R31
T("Q2P_G", 0.25, (12.5, 6.97), (10.12, 6.97), (10.12, 9.9), (10.44, 10.5), (10.44, 10.8))
T("Q2P_G", 0.25, (10.12, 6.97), (10.12, 6.0))
T("Q2N_G", 0.25, (8.56, 9.85), (8.0, 9.2), (6.4, 9.2), (5.81, 9.97))                       # Q4 gate -> R31
gvia(15.32, 10.25, 15.32, 11.5)                                                            # R33 GND
gvia(7.3, 11.9, 8.56, 11.75)                                                               # Q4 source


# ===================================================================================================================
# 4. Boost U5 TPS61235P (RWL VQFN-HR-9, rotation 180, (-20.5, 45.0)): bottom row y 45.77 = VOUT (pin 9, west) and
#    PGND (1, east); SW (2) a full-width bar at y 45.17 leaving east; VIN (3) east at y 44.53; INACT (8, = GND) west;
#    top row y 43.85 = EN 7, FB 6, AGND 5, CC 4 (x -21.25 .. -19.75) under R11 / R12 / C19.
#    Datasheet 11.1 / Fig. 39: inductor, input and output caps close to the IC; wide short power traces; the critical
#    loop SW FET -> sync FET -> output caps -> PGND kept tight on the IC's layer; power and analog grounds as separate
#    nodes joined near the IC's ground pins; bottom a large GND plane with vias.
#    * VOUT -> C16 / C17 / C18 5V1 pads in one area down the cap column; PGND -> their GND pads in one solid area with
#      a via grid (the frame's 5V1 column, Fig. 39's VOUT / PGND fields).
#    * SW: pin 2 east -> L2 pad 2 in a small area, 0.3 mm clear of VIN above and PGND below at the pins.
#    * VIN: pin 3 -> L2 pad 1 -> C15 / C14 in one BAT area. BAT arrives from the cell FETs' BAT bus on a 2.4 mm bottom
#      trunk (x -14.4 .. -11.4 below y 13; up to ~4.7 A: 2.44 A CC limit at 5.1 V from 3.0 V at ~90 %), 7 vias at the
#      bus, 14 into the BAT area beside the input caps.
#    * CC (4) -> C19 straight up, -> R12 along the row. AGND (5) -> its own via to the plane (Fig. 39: AGND node);
#      R12 / C19 / R11 grounds by their own vias. FB (6) -> VOUT on the far edge: via north of the pin, bottom, a via
#      in the 5V1 area. EN (7) -> R11 (pull-down) -> Pico GP3 (BOOST_EN, pin 5) on top, round the block's west side.
#    * INACT (8, GND) -> a via west of the IC.
# ===================================================================================================================
Z("5V1", (-23.0, 45.62), (-20.6, 45.62), (-20.6, 59.6), (-23.0, 59.6))                    # VOUT + output caps
#                                                     (+ a tab south for the motor drivers' 5V1 vias)
PAD_SOLID += [("U5", "1"), ("U5", "5"), ("U5", "8")] + [(c, "2") for c in ("C16", "C17", "C18")]
Z("GND", (-20.3, 45.62), (-18.95, 45.62), (-18.6, 46.5), (-14.0, 46.5), (-14.0, 57.4), (-20.3, 57.4))   # PGND field
for x in (-17.6, -16.4, -15.2):
    for y in (47.0, 48.6, 50.2, 51.8, 53.4, 55.0, 56.6):
        V("GND", x, y)
Z("BOOST_SW", (-19.3, 45.02), (-18.75, 45.02), (-18.35, 44.7), (-12.7, 44.7), (-12.7, 46.25), (-18.35, 46.25),
  (-18.75, 45.32), (-19.3, 45.32))                                     # pin 2 -> L2.2; 1.55 mm (5.1 V / 3 A out peak:
#                                                                        ~5.7 A inductor current from 3.0 V, 6 Dec)
Z("BAT", (-19.3, 41.6), (-16.45, 41.6), (-16.45, 34.3), (-11.4, 34.3), (-11.4, 44.4), (-18.6, 44.4), (-18.95, 44.72),
  (-19.3, 44.72))                                   # VIN, L2.1, C14 / C15 (1.8 mm west, user 6 Dec: their BAT pads right
#                                                     above L2.1, no neck) and the trunk's via field; east edge x -11.4:
#                                                     a 1.66 mm channel beside the Pico's left row for its wiring
Z("BAT", (-12.9, 5.9), (-9.5, 5.9), (-9.5, 9.0), (-10.2, 9.0), (-10.2, 12.5), (-11.4, 13.7), (-11.4, 41.6),
  (-15.6, 41.6), (-15.6, 14.6), (-12.9, 11.9), layer="B")              # 4.2 mm below y 14.6 (boost 3 A out peak:
#                                                                        ~5.7 A from 3.0 V cells, 6 Dec)                                  # BAT trunk (west of the
#                                                                                            Pico's left row below y 13)
for x, y in ((-11.6, 6.3), (-11.6, 7.15), (-10.7, 7.15), (-9.8, 7.15), (-12.3, 8.3), (-11.4, 8.3), (-10.5, 8.3)):
    V("BAT", x, y)                                                                         # bus -> trunk
for x in (-13.8, -12.0):
    for y in (35.0, 36.0, 37.0, 38.0, 39.0, 40.0, 41.0):
        V("BAT", x, y)                                                                     # trunk -> boost BAT area
T("BOOST_CC", 0.25, (-19.75, 43.85), (-19.75, 40.47))                                      # CC -> C19.1
T("BOOST_CC", 0.25, (-19.75, 40.5), (-22.2, 40.5))                                         # -> R12.1
T("GND", 0.25, (-20.25, 43.85), (-20.25, 42.0), (-20.42, 41.5))                            # AGND -> via
V("GND", -20.42, 41.5)
T("5V1", 0.25, (-20.75, 43.85), (-20.75, 42.6), (-21.0, 42.2))                             # FB north -> via
V("5V1", -21.0, 42.2)
T("5V1", 0.25, (-21.0, 42.2), (-21.0, 47.0), (-21.6, 47.6), layer="B")                    # straight south under the IC
V("5V1", -21.6, 47.6)                                                                      # in the 5V1 area
T("BOOST_EN", 0.25, (-21.25, 43.85), (-21.25, 43.3), (-21.6, 42.95), (-23.4, 42.95), (-24.67, 41.7), (-24.67, 40.53))
T("BOOST_EN", 0.25, (-24.67, 41.7), (-25.9, 41.7), (-25.9, 33.5), (-8.89, 33.5))           # -> Pico GP3 (pin 5)
gvia(-22.6, 44.4, -21.65, 44.53, 0.25)                                                     # INACT (GND)
for x in (-24.67, -22.2, -19.75):
    gvia(x, 37.9, x, 38.9)                                                                 # R11 / R12 / C19 GND
for y in (36.7, 39.7):
    gvia(-18.3, y, -17.21, y)                                                              # C14 / C15 GND


# ===================================================================================================================
# 5. IMU U2 BNO086 (LGA-28, rotation 180, (0, 86)): top row y 83.69 = MISO 20 (corner, x -1.56), SCK 19, CS 18, MOSI 17,
#    ENV_SDA 16 (x -0.75 .. 0.75); right column x 1.56 = ENV_SCL 15 (83.75), INT 14, NC 13 / 12, RST 11 (85.75), GND 10,
#    CAP 9 (86.75), NC 8 / 7, WAKE 6 (88.25); bottom row y 88.31 = NC 1, GND 2, VDD 3, BOOTN 4, PS1 5 (x -1.56 .. 0.75);
#    left column x -1.56 = NC 21-24, GND 25 (86.25), XOUT 26, XIN 27, VDDIO 28 (87.75). Pico W antenna keep-out
#    x +-7, y 64 .. 74 (no copper either layer): 1 mm gaps beside it to the socket rows.
#    1. Decoupling (BNO08X datasheet / SparkFun breakout): VDD (3) straight down to C3, VDDIO (28) out west clear of
#       NC pin 1 and down to C4 (outside the crystal guard), CAP (9) east to C5; GND pins 2 / 10 / 25 tied under the
#       package, one via south of it; C3 / C4 / C5 grounds by their own vias. Crystal: XOUT / XIN from Y1 and the
#       22 pF pads to pins 26 / 27 inside the guard (section of design.XTAL_GUARD).
#    2. SPI, top layer only, no vias, no crossings (pin map 2026-11-28): SCK / CS up the left keep-out gap (x -7.65 /
#       -7.25) into Pico pins 19 / 17; MOSI up the right gap (x 7.5) and across above the keep-out (y 60.2) into pin
#       15; MISO up outside the left socket row (x -10.45) into pin 16.
#    3. The rest: INT / RST on the bottom to Pico pins 20 / 14 (round the keep-out's south side, x -8.89 / -10.6);
#       CS -> pull-up R4 by a bottom hop round the guard's west side; WAKE on the bottom outside the right row from
#       pin 29 to R3 / pin 6; 3V3 on the bottom inside the right row from pin 36 to the pull-up column (top bus x
#       10.42, -> R2) and the cap / pull-up row under the IC (top bus y 91.53); PS1 by a hop to R7; BOOTN on top
#       under the pull-up column to TP1 and round TP2 to R2; ENV_SDA / ENV_SCL to their pull-ups R5 / R6.
# ===================================================================================================================
# 1. decoupling, ground, crystal
T("3V3", 0.25, (-0.25, 88.31), (-0.25, 91.53))                                             # VDD -> C3.1
T("3V3", 0.25, (-1.56, 87.75), (-2.3, 87.75), (-2.3, 88.9), (-2.7, 89.3), (-2.7, 91.53))   # VDDIO -> C4.1
T("3V3", 0.3, (-5.15, 91.53), (3.4, 91.53))                                                # R4 C4 C3 R7 3V3 row
T("IMU_CAP", 0.25, (1.56, 86.75), (4.88, 86.75))                                           # CAP -> C5.1
PAD_SOLID += [("U2", n) for n in ("2", "10", "25")]                                       # tied by copper already
T("GND", 0.2, (1.56, 86.25), (-1.56, 86.25))                                               # GND 10 - GND 25, under it
T("GND", 0.2, (-0.75, 88.31), (-0.75, 86.25))                                              # GND 2
gvia(-1.2, 89.6, -0.75, 89.0, 0.25)
T("GND", 0.25, (-0.75, 88.31), (-0.75, 89.0))
gvia(-0.25, 94.15, -0.25, 93.17)                                                           # C3
gvia(-2.7, 94.15, -2.7, 93.17)                                                             # C4
gvia(6.42, 87.9, 6.42, 86.75)                                                              # C5
T("IMU_XOUT", 0.2, (-8.18, 85.75), (-3.0, 85.75), (-2.0, 86.75), (-1.56, 86.75))          # C2 - Y1 - pin 26
T("IMU_XIN", 0.2, (-8.18, 88.25), (-3.5, 88.25), (-2.5, 87.25), (-1.56, 87.25))           # C1 - Y1 - pin 27
# 2. SPI
T("SPI1_SCK", 0.2, (-8.89, 69.09), (-8.2, 69.09), (-7.65, 69.64), (-7.65, 75.8), (-7.15, 76.3), (-1.45, 76.3),
  (-0.75, 77.0), (-0.75, 83.69))
T("SPI1_CS", 0.2, (-8.89, 64.01), (-7.75, 64.01), (-7.25, 64.51), (-7.25, 75.1), (-6.75, 75.6), (-0.75, 75.6),
  (-0.25, 76.1), (-0.25, 83.69))
T("SPI1_MOSI", 0.2, (0.25, 83.69), (0.25, 78.0), (0.75, 77.5), (7.0, 77.5), (7.5, 77.0), (7.5, 60.7), (7.0, 60.2),
  (-7.6, 60.2), (-8.89, 58.93))
T("SPI1_MISO", 0.2, (-8.89, 61.47), (-10.0, 61.47), (-10.45, 61.92), (-10.45, 77.5), (-9.95, 78.0), (-2.06, 78.0),
  (-1.56, 78.5), (-1.56, 83.75))
# 3. the other nets
V("SPI1_CS", -3.5, 75.6)                                                                   # CS -> pull-up R4
T("SPI1_CS", 0.2, (-3.5, 75.6), (-4.3, 76.4), (-11.3, 76.4), (-11.3, 92.4), (-6.6, 92.4), (-6.3, 92.7), (-6.3, 93.3),
  layer="B")                                                                               # round the guard's west side
V("SPI1_CS", -6.3, 93.3)
T("SPI1_CS", 0.2, (-6.3, 93.3), (-5.15, 93.17))
T("IMU_INT", 0.2, (1.56, 84.25), (2.4, 84.25), (3.0, 84.85))
V("IMU_INT", 3.0, 84.85)
T("IMU_INT", 0.2, (3.0, 84.85), (3.0, 74.3), (-8.4, 74.3), (-8.89, 73.8), (-8.89, 71.63), layer="B")   # -> pin 20
T("IMU_RST", 0.2, (1.56, 85.75), (7.7, 85.75), (8.4, 86.45), (8.78, 87.2))                # -> pull-up R1
V("IMU_RST", 2.3, 85.75)
T("IMU_RST", 0.2, (2.3, 85.75), (2.3, 74.9), (-10.6, 74.9), (-10.6, 57.2), (-9.79, 56.39), (-8.89, 56.39),
  layer="B")                                                                               # -> pin 14
T("IMU_ENV_SCL", 0.2, (1.56, 83.75), (7.8, 83.75), (8.78, 84.73), (8.78, 84.75))           # -> R6
T("IMU_ENV_SDA", 0.2, (0.75, 83.69), (0.75, 82.9), (1.2, 82.45), (8.6, 82.45), (8.78, 82.3))   # -> R5
T("IMU_WAKE", 0.2, (8.89, 51.31), (10.2, 52.62), (10.2, 87.85), (9.6, 88.45), (9.0, 88.45), layer="B")
V("IMU_WAKE", 9.0, 88.45)                                                                  # pin 29 -> R3 / pin 6
T("IMU_WAKE", 0.2, (9.0, 88.45), (8.78, 89.65))
T("IMU_WAKE", 0.2, (9.0, 88.45), (8.4, 88.6), (2.3, 88.6), (1.56, 88.25))
T("3V3", 0.3, (8.89, 33.5), (7.6, 34.79), (7.6, 92.4), (4.3, 92.4), (3.4, 91.53), layer="B")   # Pico 3V3 (pin 36)
V("3V3", 3.4, 91.53)                                                                       # -> the row under the IC
V("3V3", 7.6, 81.2)                                                                        # -> the pull-up column
T("3V3", 0.3, (7.6, 81.2), (10.42, 81.2), (10.42, 89.65))
T("3V3", 0.3, (10.42, 81.2), (12.4, 81.2), (13.35, 80.25), (13.35, 79.68))                 # -> R2
T("IMU_PS1", 0.2, (0.75, 88.31), (1.2, 88.85), (1.2, 89.5))
V("IMU_PS1", 1.2, 89.5)
T("IMU_PS1", 0.2, (1.2, 89.5), (1.2, 93.6), (1.85, 94.25), (2.2, 94.25), layer="B")
V("IMU_PS1", 2.2, 94.25)
T("IMU_PS1", 0.2, (2.2, 94.25), (2.2, 93.17))                                              # -> R7.2
T("IMU_BOOTN", 0.2, (0.25, 88.31), (0.25, 90.45), (11.8, 90.45), (12.4, 89.85), (12.4, 86.6), (13.35, 86.1))
T("IMU_BOOTN", 0.2, (13.35, 86.1), (14.9, 85.3), (14.9, 78.6), (14.3, 78.02), (13.35, 78.02))   # TP1 -> R2, round TP2
gvia(12.7, 83.6, 13.35, 82.6)                                                              # TP2 (GND), clear of ENC2


# ===================================================================================================================
# 6. Motor drivers U3 (left, (-21.5, 76)) / U4 (right, (19.44, 76)), MP6550 at 0 deg: top edge MOTOR_EN 12 / ISENSE 11;
#    left IN1 1, OUT1 2, GND 3, V3P3 4; bottom GND 5, VCC 6; right ISET 7, OUT2 8, VIN 9, IN2 10. Caps per the pin
#    table (section placement notes in design.py). Motor current: 1.16 A ISET limit (stall 1.5 A).
#    * 5V1: boost output area -> 2 vias -> 1.0 mm bottom trunk down the left to U3's VIN track (via on it) and on
#      along the board's bottom edge (y 98.6, inside the standoff squares' gap) to U4's VIN track; VIN -> C6 / C7
#      0.5 mm on top, the via between pin and cap.
#    * OUT1 / OUT2: 0.8 mm (0.3 mm at the pins), the planned paths (pb_motor_paths.png): OUT2 straight out east under
#      the VIN cap and down to pad 6 (left: just outside the crystal guard), OUT1 out west round the cap row to pad 5.
#    * VCC / V3P3 / ISET straight to their caps / resistor in the row below; GND 3 + 5 tied under the IC, one via;
#      cap / resistor grounds by their own vias.
#    * U3 -> Pico: IN1 / ISENSE / IN2 on top in three parallel lines up the channel between the boost block and the
#      Pico's left row, peeling off into pins 11 / (between 11 and 12) / 12; ISENSE crosses under the module to pin 31
#      (GP26) and C12 on the right. MOTOR_EN on the bottom round the west side to R10 (pull-down) and Pico pin 4.
#    * U4 -> Pico: IN1 / IN2 on top up the east side into pins 26 / 27; ISENSE on the bottom (x 12.4) to C13 and pin 32
#      (GP27); MOTOR_EN on the bottom (x 14.6) north past the Pico, across its top end (y 20) into pin 4 from inside.
# ===================================================================================================================
for x in (-22.4, -21.2):
    for y in (58.0, 59.0):
        V("5V1", x, y, 0.6, 0.3)                                                           # boost 5V1 area -> bottom
#   1.5 A stall per motor (user 6 Dec): boost -> U3 carries both (3 A worst case): 1.5 mm, 4 vias; U3 -> U4 1.0 mm
#   (1.5 A, IPC-2221 1 oz outer ~0.55 mm at +10 C); 2 vias at each driver, VIN 0.6 mm
T("5V1", 1.5, (-21.8, 58.5), (-21.8, 60.0), (-18.3, 63.5), (-18.3, 75.3), layer="B")
T("5V1", 1.0, (-18.3, 75.3), (-18.3, 97.6), (-17.3, 98.6), (20.5, 98.6), (21.5, 97.6), (21.5, 75.3), (22.2, 75.3),
  layer="B")
for sx, u in ((-1, "U3"), (1, "U4")):
    pass
# --- U3 (left) ---
for x in (-18.3, -17.6):
    V("5V1", x, 75.3)
T("5V1", 0.25, (-20.5, 75.75), (-19.7, 75.75), (-19.25, 75.3))                            # VIN pin 9
T("5V1", 0.6, (-19.25, 75.3), (-16.94, 75.3))                                              # -> C6 (vias on the way)
T("M1_OUT1", 0.3, (-22.5, 75.75), (-23.6, 75.75))
T("M1_OUT1", 0.8, (-23.6, 75.75), (-25.6, 75.75), (-25.6, 86.0), (-13.4, 86.0), (-13.0, 86.4), (-13.0, 94.5))
T("M1_OUT2", 0.3, (-20.5, 76.25), (-18.7, 76.25))
T("M1_OUT2", 0.8, (-18.7, 76.25), (-11.9, 76.25), (-11.5, 76.65), (-11.5, 92.6), (-11.0, 93.1), (-11.0, 94.5))
T("M1_V3P3", 0.25, (-22.5, 76.75), (-23.0, 76.75), (-23.7, 77.45), (-23.7, 80.29))
T("M1_VCC", 0.25, (-21.25, 77.0), (-21.25, 80.29))
T("M1_ISET", 0.25, (-20.5, 76.75), (-20.0, 76.75), (-19.55, 77.2), (-18.8, 77.95), (-18.8, 80.25))
T("GND", 0.25, (-22.5, 76.25), (-21.75, 76.25), (-21.75, 77.0), (-21.75, 77.6), (-22.3, 78.15))   # GND 3 + 5
V("GND", -22.3, 78.3)
T("GND", 0.4, (-22.3, 78.3), (-22.2, 79.1))
V("GND", -22.2, 79.1)                                                                      # 2nd GND via (1.5 A)
PAD_SOLID += [("U3", "3"), ("U3", "5"), ("U4", "3"), ("U4", "5")]
for (px, py), (vx, vy) in (((-23.7, 81.84), (-23.7, 82.9)), ((-21.25, 81.84), (-21.25, 82.9)),
                           ((-18.8, 81.9), (-19.6, 82.9)), ((-16.94, 72.95), (-16.94, 71.9))):
    gvia(vx, vy, px, py)                                                                   # C10 C8 R8 C6 grounds
T("M1_IN1", 0.2, (-22.5, 75.25), (-22.9, 75.25), (-23.3, 74.85), (-23.3, 69.0), (-13.3, 59.0), (-13.3, 49.3),
  (-12.8, 48.77), (-8.89, 48.77))                                                          # -> pin 11 (GP8)
T("M1_ISENSE", 0.2, (-21.25, 75.0), (-21.25, 67.85), (-12.6, 59.2), (-12.6, 50.6), (-12.04, 50.04), (6.5, 50.04),
  (7.0, 49.54), (7.0, 46.73), (7.5, 46.23), (8.89, 46.23))                                 # -> pin 31 (GP26)
T("M1_ISENSE", 0.2, (8.89, 46.23), (10.8, 46.23), (11.6, 47.03), (12.6, 47.68))           # -> C12 (VISEN filter)
T("M1_IN2", 0.2, (-20.5, 75.25), (-20.5, 68.0), (-11.9, 59.4), (-11.9, 51.8), (-11.4, 51.31), (-8.89, 51.31))
T("MOTOR_EN", 0.2, (-21.75, 75.0), (-21.75, 74.2), (-22.2, 73.75))
V("MOTOR_EN", -22.2, 73.6)
T("MOTOR_EN", 0.25, (-22.2, 73.6), (-26.3, 69.5), (-26.3, 32.0), (-25.3, 31.0), (-16.4, 31.0), layer="B")
V("MOTOR_EN", -16.4, 31.0)
T("MOTOR_EN", 0.25, (-16.4, 31.0), (-15.32, 31.0), (-15.32, 29.9), (-9.5, 29.9), (-8.89, 30.5), (-8.89, 31.0))
# --- U4 (right) ---
T("5V1", 0.25, (20.44, 75.75), (21.24, 75.75), (21.69, 75.3))                              # VIN pin 9
T("5V1", 0.6, (21.69, 75.3), (24.0, 75.3))                                                 # -> C7
for x in (21.5, 22.2):
    V("5V1", x, 75.3)
T("M2_OUT1", 0.3, (18.44, 75.75), (16.9, 75.75))
T("M2_OUT1", 0.8, (16.9, 75.75), (15.7, 75.75), (15.7, 86.0), (18.6, 86.0), (19.0, 86.4), (19.0, 94.5))
T("M2_OUT2", 0.3, (20.44, 76.25), (22.24, 76.25))
T("M2_OUT2", 0.8, (22.24, 76.25), (25.4, 76.25), (25.8, 76.65), (25.8, 88.1), (25.4, 88.5), (21.4, 88.5), (21.0, 88.9),
  (21.0, 94.5))
T("M2_V3P3", 0.25, (18.44, 76.75), (17.94, 76.75), (17.24, 77.45), (17.24, 80.29))
T("M2_VCC", 0.25, (19.69, 77.0), (19.69, 80.29))
T("M2_ISET", 0.25, (20.44, 76.75), (20.94, 76.75), (21.39, 77.2), (22.14, 77.95), (22.14, 80.25))
T("GND", 0.25, (18.44, 76.25), (19.19, 76.25), (19.19, 77.0), (19.19, 77.6), (18.7, 78.1))   # GND 3 + 5
V("GND", 18.6, 78.2)
T("GND", 0.4, (18.6, 78.2), (18.75, 79.1))
V("GND", 18.75, 79.1)                                                                      # 2nd GND via (1.5 A)
for (px, py), (vx, vy) in (((17.24, 81.84), (17.24, 82.9)), ((19.69, 81.84), (19.69, 82.9)),
                           ((22.14, 81.9), (23.2, 82.6)), ((24.0, 72.95), (24.0, 71.9))):
    gvia(vx, vy, px, py)                                                                   # C11 C9 R9 C7 grounds
T("M2_IN1", 0.2, (18.44, 75.25), (17.9, 75.25), (17.4, 74.75), (16.2, 73.55), (16.2, 68.0), (11.6, 63.4), (11.6, 59.43),
  (11.1, 58.93), (8.89, 58.93))                                                            # -> pin 26 (GP20)
T("M2_IN2", 0.2, (20.44, 75.25), (20.44, 67.0), (12.0, 58.56), (12.0, 56.89), (11.5, 56.39), (8.89, 56.39))   # pin 27
T("MOTOR_EN", 0.2, (19.19, 75.0), (19.19, 74.2), (18.8, 73.8))
V("MOTOR_EN", 18.8, 73.6)
T("MOTOR_EN", 0.25, (18.8, 73.6), (14.6, 69.4), (14.6, 21.0), (13.6, 20.0), (-7.0, 20.0), (-7.6, 20.6), (-7.6, 30.4),
  (-8.2, 31.0), (-8.89, 31.0), layer="B")                                                  # -> pin 4 from inside
T("M2_ISENSE", 0.2, (19.69, 75.0), (19.69, 72.6), (17.6, 72.6), (17.0, 73.0))
V("M2_ISENSE", 17.0, 73.0)
T("M2_ISENSE", 0.2, (17.0, 73.0), (12.4, 73.0), (12.4, 44.4), layer="B")
V("M2_ISENSE", 12.4, 44.4)
T("M2_ISENSE", 0.2, (12.4, 44.4), (12.6, 43.38), (11.0, 43.69), (8.89, 43.69))             # C13 -> pin 32 (GP27)
gvia(13.6, 46.12, 12.6, 46.12)                                                             # C12 GND
gvia(13.6, 41.82, 12.6, 41.82)                                                             # C13 GND


# ===================================================================================================================
# 7. Pico switch (right column): SYS -> TPS22810 U7 (SOT-23-6, (20.25, 39.1); left VIN 1 / GND 2 / EN 3, right VOUT 6 /
#    QOD 5 (tied to VOUT) / CT 4 (NC)) -> VSW -> Schottky D2 -> VSYS (Pico pin 39). Slide switch SW1 (throws SYS via
#    R34 / GND, common -> R21 -> EN: UVLO divider R21 / R22, hysteresis R23 from VSW). VBAT_SENSE = BAT / 2 (R26 /
#    R27, C30) -> GP28 (pin 34); power LED D3 / R25 on VSYS; user LED D4 / R35.
#    TPS22810 datasheet 12.1: VIN / VOUT short and wide, the 1 uF VIN cap close to the pins.
#    * SYS (review decision 5, 6 Dec: U7 on the charger's SYS output, so the Pico runs from USB with flat or missing
#      cells; was BAT): 2 vias in the charger's SYS area east of C23, on the bottom east along y -41.2 and south down
#      x 16.5 (west of the holder - pad vias), x 17.5 from y 5 (0.8 mm) to vias at R34 (SW1 leg) and at U7 / C28 (input cap at the pin).
#    * VSW: U7 pins 5 / 6 -> D2 anode, C29, R24 in one area (wide, short); -> R23 (hysteresis) down x 24.0.
#    * VBAT_SENSE divider top on BAT (6 Dec, true cell voltage in every state): a via in the BAT bus, 0.25 mm on the
#      bottom down x 16.4 (between MOTOR_EN at x 14.6 and the SYS run, east of C28's GND via), x 15.5 below the SYS
#      via (west of the SW_COM via) to R26.
#    * VSYS: D2 cathode -> Pico pin 39 (0.5 mm) north of C28 / east of the Pico's top end; -> R24 (DNP bypass) and on
#      down the east edge to R25.
#    * EN_UVLO: U7 pin 3 -> R21 / R23 (north pads) over the row, -> R22 (south pad) down between R21 and R22.
#      SW_COM: SW1 common -> bottom (x 18.6) -> R21 south pad.
#    * VBAT_SENSE: R26 north pad -> R27 / C30 south pads round R27's east side; -> Pico pin 34 up x 14.5 past the ISENSE
#      filters (C12 / C13).
# ===================================================================================================================
for y in (-40.2, -41.2):
    V("SYS", 7.2, y, 0.8, 0.4)                                                             # charger SYS area -> bottom
T("SYS", 0.8, (7.2, -40.2), (7.2, -41.2), (15.5, -41.2), (16.5, -40.2), (16.5, 4.0), (17.5, 5.0), (17.5, 36.6), layer="B")
V("SYS", 17.5, 24.4)
T("SYS", 0.4, (17.5, 24.4), (14.6, 24.4), (14.3, 24.12))                                    # -> R34 (SW1 leg)
V("SYS", 17.5, 36.6, 0.8, 0.4)
T("SYS", 0.6, (17.5, 36.6), (18.45, 37.55), (19.11, 38.15))                                # -> U7 VIN
T("SYS", 0.6, (17.5, 36.6), (16.2, 35.3), (15.73, 34.78))                                  # -> C28 (VIN cap)
T("SW_BAT", 0.3, (14.3, 22.47), (15.4, 21.37), (19.6, 21.37), (20.25, 20.76))             # R34 -> SW1 throw
T("SW_COM", 0.25, (20.25, 23.3), (18.6, 23.3), (18.6, 43.9), (17.4, 45.09), (16.9, 45.09), layer="B")
V("SW_COM", 16.9, 45.09)
T("SW_COM", 0.25, (16.9, 45.09), (17.8, 45.09))                                            # -> R21 south pad
Z("VSW", (20.55, 33.5), (21.65, 33.5), (21.65, 34.1), (26.7, 34.1), (26.7, 35.45), (22.3, 35.45), (22.3, 39.45),
  (20.75, 39.45), (20.75, 35.0), (20.55, 35.0))                                            # U7 5/6, D2, C29, R24
T("VSW", 0.5, (24.0, 35.4), (24.0, 45.09), (22.7, 45.09))                                  # -> R23 (hysteresis)
V("BAT", 12.2, 5.5)                                                                        # BAT bus -> bottom (sense)
T("BAT", 0.25, (12.2, 5.5), (15.0, 8.3), (16.4, 8.3), (16.4, 38.0), (15.5, 38.9), (15.5, 50.7), layer="B")   # VBAT_SENSE divider top
V("BAT", 15.5, 50.7)
T("BAT", 0.25, (15.5, 50.7), (15.5, 49.43))                                                # -> R26 (BAT / 2 divider)
T("VSYS", 0.5, (18.25, 34.01), (18.25, 30.5), (14.0, 30.5), (10.6, 27.1), (10.6, 26.4), (10.1, 25.91), (8.89, 25.91))
T("VSYS", 0.5, (18.25, 32.3), (26.2, 32.3), (26.2, 33.19))                                 # -> R24 (DNP bypass)
T("VSYS", 0.3, (26.2, 32.3), (27.6, 32.3), (27.6, 50.3), (26.95, 50.3), (26.7, 49.83))    # -> R25 (power LED)
T("PWR_LED", 0.25, (26.7, 47.78), (23.9, 47.66))                                           # R25 -> D3
T("EN_UVLO", 0.25, (19.11, 40.05), (19.11, 41.6), (17.8, 42.9), (17.8, 43.44))             # -> R21
T("EN_UVLO", 0.25, (19.11, 41.6), (22.7, 41.6), (22.7, 43.44))                             # -> R23
T("EN_UVLO", 0.25, (19.11, 41.6), (19.03, 41.7), (19.03, 45.09), (20.25, 45.09))           # -> R22 south pad
T("VBAT_SENSE", 0.25, (15.5, 47.78), (16.72, 47.78), (16.72, 49.43), (17.95, 49.43))       # R26 -> R27
T("VBAT_SENSE", 0.25, (17.95, 49.43), (17.95, 50.3), (20.4, 50.3), (20.4, 49.38))          # -> C30
T("VBAT_SENSE", 0.25, (15.5, 47.78), (14.5, 47.78), (14.5, 40.6), (13.9, 40.0), (10.4, 40.0), (9.74, 39.4),
  (8.89, 38.61))                                                                           # -> Pico pin 34 (GP28)
T("USER_LED_A", 0.25, (16.82, 54.1), (16.82, 55.4), (21.19, 55.4), (21.19, 54.1))         # R35 -> D4 under D4
PAD_SOLID += [("U7", "2")]
gvia(17.6, 39.1, 19.11, 39.1)                                                              # U7 GND
gvia(15.73, 32.2, 15.73, 33.24)                                                            # C28
gvia(24.6, 33.24, 23.57, 33.24)                                                            # C29
gvia(21.47, 43.44, 20.25, 43.44)                                                           # R22
gvia(17.95, 46.7, 17.95, 47.78)                                                            # R27
gvia(20.4, 46.75, 20.4, 47.82)                                                             # C30
gvia(23.6, 50.8, 23.9, 49.54)                                                              # D3
gvia(19.31, 52.6, 19.31, 54.1)                                                             # D4


# ===================================================================================================================
# 8. The rest: charger status, encoders, encoder 3V3, user LED.
#    * CHG_STAT / CHG_PG: from the charger's via stubs on the bottom down the channel (x 1.94 / -4.4, west of TH1),
#      under the cell block, up through vias above the Pico's top end (y 14 / 16, north of the MOTOR_EN bottom line) and
#      on top under the module into pins 6 / 7 from inside.
#    * ENC1_A / ENC1_B: pins 9 / 10 west on the bottom, down outside the left row (x -12.5 / -11.9, west of CS and the
#      crystal guard), vias north of J7 east of the 5V1 trunk, top into pads 3 / 2.
#    * ENC2_A / ENC2_B: pins 21 / 22 east on top to vias just past the WAKE line, down on the bottom (x 11.7 / 11.0),
#      vias north of J8, top into pads 3 / 2.
#    * 3V3 to the encoders (J7.4 / J8.4): bottom hops from the IMU's 3V3 row and from the Pico 3V3 trunk's end.
#    * USER_LED: pin 25 -> via between WAKE and the U4 ISENSE line, north on the bottom, up south of M2_IN2's entry,
#      top to R35.
# ===================================================================================================================
T("CHG_STAT", 0.2, (1.94, -23.8), (1.94, 16.0), (-6.0, 16.0), layer="B")
V("CHG_STAT", -6.0, 16.0)
T("CHG_STAT", 0.2, (-6.0, 16.0), (-6.0, 35.5), (-7.5, 36.07), (-8.89, 36.07))             # -> pin 6 (GP4)
T("CHG_PG", 0.2, (-2.96, -31.7), (-2.96, -30.6), (-4.4, -29.16), (-4.4, 14.0), layer="B")
V("CHG_PG", -4.4, 14.0)
T("CHG_PG", 0.2, (-4.4, 14.0), (-4.4, 37.9), (-7.6, 37.9), (-8.3, 38.61), (-8.89, 38.61))  # -> pin 7 (GP5)
T("ENC1_A", 0.2, (-8.89, 43.69), (-12.0, 43.69), (-12.5, 44.19), (-12.5, 89.7), (-13.0, 90.2), (-15.9, 90.2),
  layer="B")
V("ENC1_A", -15.9, 90.2)
T("ENC1_A", 0.2, (-15.9, 90.2), (-15.9, 93.8), (-16.6, 94.5), (-17.0, 94.5))               # -> J7 pad 3
T("ENC1_B", 0.2, (-8.89, 46.23), (-11.4, 46.23), (-11.9, 46.73), (-11.9, 90.5), (-12.4, 91.0), (-17.3, 91.0),
  layer="B")
V("ENC1_B", -17.3, 91.0)
T("ENC1_B", 0.2, (-17.3, 91.0), (-19.0, 92.7), (-19.0, 94.5))                              # -> J7 pad 2
V("3V3", -3.9, 94.4)
T("3V3", 0.3, (-3.9, 91.53), (-3.9, 94.4))                                                 # from the IMU 3V3 row
T("3V3", 0.3, (-3.9, 94.4), (-14.4, 94.4), (-15.0, 93.8), (-15.0, 93.6), layer="B")
V("3V3", -15.0, 93.6)
T("3V3", 0.3, (-15.0, 93.6), (-15.0, 94.5))                                                # -> J7 pad 4
T("3V3", 0.3, (7.6, 92.4), (7.6, 93.4), (16.6, 93.4), (16.9, 93.4), layer="B")            # Pico 3V3 trunk end
V("3V3", 16.9, 93.4)
T("3V3", 0.3, (16.9, 93.4), (17.0, 94.5))                                                  # -> J8 pad 4
T("ENC2_B", 0.2, (8.89, 69.09), (11.0, 69.09))
V("ENC2_B", 11.0, 69.09)
T("ENC2_B", 0.2, (11.0, 69.09), (11.0, 92.0), (13.0, 92.0), layer="B")
V("ENC2_B", 13.0, 92.0)
T("ENC2_B", 0.2, (13.0, 92.0), (13.0, 94.5))                                               # -> J8 pad 2
T("ENC2_A", 0.2, (8.89, 71.63), (11.7, 71.63))
V("ENC2_A", 11.7, 71.63)
T("ENC2_A", 0.2, (11.7, 71.63), (11.7, 91.0), (15.0, 91.0), layer="B")
V("ENC2_A", 15.0, 91.0)
T("ENC2_A", 0.2, (15.0, 91.0), (15.0, 94.5))                                               # -> J8 pad 3
T("USER_LED", 0.2, (8.89, 61.47), (10.8, 61.47))
V("USER_LED", 10.8, 61.47)
T("USER_LED", 0.2, (10.8, 61.47), (11.3, 60.97), (11.3, 55.5), layer="B")
V("USER_LED", 11.3, 55.5)
T("USER_LED", 0.2, (11.3, 55.5), (12.7, 54.1), (15.18, 54.1))                              # -> R35
