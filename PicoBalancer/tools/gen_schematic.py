#!/usr/bin/env python3
"""Generate the schematic in the SparkFun style (docs/schematic_style/SCHEMATIC_STYLE.md).

Copy of FC_v02/tools/gen_schematic.py (= Pico2W_TestBoard reference implementation); the board-specific parts are
sch_design.py (rails, part names, from design.py) and sch_layout.py (blocks and positions).

    python3 gen_schematic.py          -> ../<PROJECT>.kicad_sch (+ a sub-sheet if sch_layout has two sheets),
                                         ../<RAIL_LIB>.kicad_sym (rail symbols)

Rules implemented (style guide sections 2-6):
  * Each sheet is split into functional blocks by dashed lines; 3 mm block titles, 1.27 mm notes inside the block.
  * Rails (sch_design.RAILS) are power symbols only, never rotated: arrow up for supplies, GND down, each on a
    vertical wire; same-side pins of a part share one symbol; small ICs' decoupling caps are wired to their pins.
  * Nets whose pins are all in one block are drawn as WIRES (a small Manhattan router; junction dots at T-joints).
    A wire never touches a connection point of another net; if no clean path exists the net falls back to a local
    label, which is reported.
  * Nets that reach two or more blocks get a GLOBAL label (shape input) on a short stub at every pin.
  * Unconnected pins get a no-connect flag. Capacitors show value + voltage; DNP parts are marked.
  * One sheet, or two: the root sheet holds the power blocks and a pin-less sheet symbol for the second; everything
    connects through global labels and power symbols (SparkFun Thing Plus ESP32-S3 structure).
Connectivity is checked afterwards against the design's build_nets() by check_netlist.py (KiCad's own netlist).
"""
import os
import re
import sys

import sch_design as D
import sch_layout as L

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
KD = os.path.normpath(os.path.join(PRJ, D.SHARED_LIBS))
STOCK = next(p for p in ("C:/Program Files/KiCad/10.0/share/kicad/symbols", "/usr/share/kicad/symbols",
                         "/opt/kicad10/rootfs/usr/share/kicad/symbols")
             if os.path.isfile(os.path.join(p, "Device.kicad_sym")))
G = 1.27
CHAR_W = 1.25            # width of one 1.27 mm character (measured on the KiCad PDF)
ROOT_UUID = D.uid("root-sheet")


# ---------------------------------------------------------------------------
# library symbols
# ---------------------------------------------------------------------------
_libcache = {}


def _block(txt, start):
    depth = 0
    for i in range(start, len(txt)):
        if txt[i] == "(":
            depth += 1
        elif txt[i] == ")":
            depth -= 1
            if depth == 0:
                return txt[start:i + 1]
    raise ValueError("unbalanced")


def find_symbol(lib, name):
    if lib == D.RAIL_LIB:
        return rail_symbol(name)
    if lib == getattr(D, "LIB", None):
        path = os.path.join(PRJ, f"{lib}.kicad_sym")
    else:
        path = os.path.join(KD if lib.startswith("KD_") else STOCK, f"{lib}.kicad_sym")
    txt = _libcache.setdefault(path, open(path, encoding="utf8").read())
    m = re.search(r'\n\s*\(symbol "%s"\s' % re.escape(name), txt)
    if not m:
        raise KeyError(f"{lib}:{name}")
    return _block(txt, m.start() + txt[m.start():].index("("))


def lib_symbol_text(lib_id):
    lib, name = lib_id.split(":")
    body = find_symbol(lib, name)
    ext = re.search(r'\(extends "([^"]+)"\)', body)
    if ext:                                   # flatten derived symbols
        parent = find_symbol(lib, ext.group(1))
        props = re.findall(r'\(property "[^"]+".*?\n\s*\)', body, re.S)
        pbody = parent
        for pr in props:
            key = re.match(r'\(property "([^"]+)"', pr).group(1)
            pm = re.search(r'\(property "%s".*?\n\s*\)' % re.escape(key), pbody, re.S)
            if pm:
                pbody = pbody[:pm.start()] + pr + pbody[pm.end():]
        body = pbody.replace(f'(symbol "{ext.group(1)}_', f'(symbol "{name}_').replace(
            f'(symbol "{ext.group(1)}"', f'(symbol "{name}"', 1)
    return body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)


PIN_RE = re.compile(r'\(pin\s+(\w+)\s+\w+\s+\(at\s+([-\d.]+)\s+([-\d.]+)\s+(\d+)\)\s+\(length\s+([-\d.]+)\)'
                    r'.*?\(number\s+"([^"]*)"', re.S)


def lib_pins(lib_id):
    """pin number -> (x, y, angle, length) in symbol (y-up) coordinates."""
    return {m.group(6): (float(m.group(2)), float(m.group(3)), int(m.group(4)), float(m.group(5)))
            for m in PIN_RE.finditer(lib_symbol_text(lib_id))}


def rail_symbol(name):
    """Up-arrow power symbol (power:VCC graphic) whose hidden pin name and value are the rail name."""
    return f'''(symbol "{name}" (power) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "#PWR" (at 0 -3.81 0) (effects (font (size 1.27 1.27)) hide))
      (property "Value" "{name}" (at 0 3.556 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_keywords" "global power" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (property "ki_description" "Power symbol creates a global label with name \\"{name}\\"" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))
      (symbol "{name}_0_1"
        (polyline (pts (xy -0.762 1.27) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))
        (polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none)))
      )
      (symbol "{name}_1_1"
        (pin power_in line (at 0 0 90) (length 0) hide (name "{name}" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )'''


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def fmt(v):
    return f"{round(v, 4):g}"


def snap(v):
    return round(v / G) * G


def rot_pt(px, py, rot):
    r = rot % 360
    return {0: (px, py), 90: (-py, px), 180: (-px, -py), 270: (py, -px)}[r]


DIRS = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}    # angle (y-up, CCW) -> sheet vector (y down)


def pin_world(sx, sy, pin, rot):
    """(x, y, outward) of a pin of a symbol at (sx, sy) rotated rot (CCW): outward points away from the body."""
    px, py, pang, plen = pin
    qx, qy = rot_pt(px, py, rot)
    out = DIRS[(pang + rot + 180) % 360]
    return round(sx + qx, 4), round(sy - qy, 4), out, plen


def K(x, y):
    return (round(x, 3), round(y, 3))


# ---------------------------------------------------------------------------
# one sheet
# ---------------------------------------------------------------------------
class Sheet:
    def __init__(self, spec, path_uuid, page):
        self.spec, self.path_uuid, self.page = spec, path_uuid, page
        self.items, self.lib_ids = [], set()
        self.segs = []            # (net, (x1, y1), (x2, y2))
        self.points = {}          # K(x, y) -> set of nets having a connection point there
        self.bodies = []          # (ref, x0, y0, x1, y1) symbol body boxes
        self.fallbacks = []
        self.pwr = 0
        self.pinpts = {}          # ref -> set of K(x, y) of all its pins
        self.last_tree = []
        self.pinlines = set()     # grid nodes covered by pin lines (no wire may run over a pin)
        self.pinends = set()      # grid nodes of every pin end
        self.symboxes = []        # (net, x0, y0, x1, y1) placed power symbols
        self.texts = []           # (x0, y0, x1, y1) visible part field text boxes
        self.mid_ok = {}          # K(x, y) -> net: 1.27 mm point of a horizontal pin's stub (a rail wire may cross it)
        self.avoid = []           # boxes kept clear of rail wires (global label text at a pin's stub end)
        self.rot_fallbacks = []   # rail pins that could not get an upright symbol
        self.exits = []           # in front of every signal pin (local 10.16 mm, global 5.08): no power symbol

    # ---- registration (for the router's conflict checks) ----
    def add_point(self, net, x, y):
        self.points.setdefault(K(x, y), set()).add(net)

    def wire(self, net, a, b):
        if K(*a) == K(*b):
            return
        self.segs.append((net, a, b))
        self.add_point(net, *a)
        self.add_point(net, *b)
        self.items.append(f'  (wire (pts (xy {fmt(a[0])} {fmt(a[1])}) (xy {fmt(b[0])} {fmt(b[1])}))\n'
                          f'    (stroke (width 0) (type default))\n'
                          f'    (uuid {D.uid(f"{self.page}w{a}{b}")})\n  )')

    # ---- primitives ----
    def text(self, txt, x, y, size=1.27, just="left top"):
        lines = txt.split("\n")
        w = CHAR_W * size / 1.27 * max(len(l) for l in lines)
        h = size * 1.7 * len(lines)
        if just == "left top":
            self.texts.append((x, y - 0.3, x + w, y + h))
        else:                                       # centred title, "bottom" anchored
            self.texts.append((x - w / 2, y - h - 0.3, x + w / 2, y + 0.3))
        t = txt.replace('"', "'").replace("\n", "\\n")
        self.items.append(f'  (text "{t}" (at {fmt(x)} {fmt(y)} 0)\n    (effects (font (size {size:g} {size:g})) (justify {just}))\n'
                          f'    (uuid {D.uid(f"{self.page}t{txt[:40]}{x}{y}")})\n  )')

    def dashed(self, a, b):
        self.items.append(f'  (polyline (pts (xy {fmt(a[0])} {fmt(a[1])}) (xy {fmt(b[0])} {fmt(b[1])}))\n'
                          f'    (stroke (width 0) (type dash))\n    (uuid {D.uid(f"{self.page}d{a}{b}")})\n  )')

    def junction(self, x, y):
        self.items.append(f'  (junction (at {fmt(x)} {fmt(y)}) (diameter 0) (color 0 0 0 0)\n'
                          f'    (uuid {D.uid(f"{self.page}j{x:.3f},{y:.3f}")})\n  )')

    def no_connect(self, x, y):
        self.add_point("__NC__", x, y)
        self.texts.append((x - 0.9, y - 0.9, x + 0.9, y + 0.9))   # the X glyph
        self.items.append(f'  (no_connect (at {fmt(x)} {fmt(y)}) (uuid {D.uid(f"{self.page}nc{x:.3f},{y:.3f}")}))')

    def label(self, net, x, y, out, glob=True):
        ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[out]
        just = "left" if ang in (0, 90) else "right"
        name = label_text(net)
        self.add_point(net, x, y)
        if glob:
            self.items.append(
                f'  (global_label "{name}" (shape input) (at {fmt(x)} {fmt(y)} {ang}) (fields_autoplaced)\n'
                f'    (effects (font (size 1.27 1.27)) (justify {just}))\n'
                f'    (uuid {D.uid(f"{self.page}gl{net}{x:.3f},{y:.3f}")})\n'
                f'    (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {fmt(x)} {fmt(y)} 0)\n'
                f'      (effects (font (size 1.27 1.27)) hide)\n    )\n  )')
        else:
            self.items.append(f'  (label "{name}" (at {fmt(x)} {fmt(y)} {ang}) (fields_autoplaced)\n'
                              f'    (effects (font (size 1.27 1.27)) (justify {just} bottom))\n'
                              f'    (uuid {D.uid(f"{self.page}ll{net}{x:.3f},{y:.3f}")})\n  )')

    def symbol(self, ref, lib_id, value, footprint, x, y, rot=0, fields=(), dnp=False, hide_value=False, power=False,
               mirror=False):
        """fields: [(name, text, (x, y), justify, visible)] for Reference / Value / extra fields."""
        self.lib_ids.add(lib_id)
        pins = lib_pins(lib_id)
        props = []
        have = {f[0] for f in fields}
        base = [("Reference", ref, (x, y - 3), "", not power), ("Value", value, (x, y + 3), "", not hide_value)]
        for f in [b for b in base if b[0] not in have] + list(fields):
            name, txt, (fx, fy), just, vis = f
            eff = f'(font (size 1.27 1.27))' + (f' (justify {just})' if just else '') + ('' if vis else ' hide')
            props.append(f'    (property "{name}" "{txt}" (at {fmt(fx)} {fmt(fy)} {rot % 180})\n      (effects {eff})\n    )')
        props.append(f'    (property "Footprint" "{footprint}" (at {fmt(x)} {fmt(y)} 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )')
        props.append(f'    (property "Datasheet" "~" (at {fmt(x)} {fmt(y)} 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )')
        pin_lines = "\n".join(f'    (pin "{n}" (uuid {D.uid(f"pin-{ref}-{n}")}))' for n in pins)
        virt = ref.startswith("#")
        self.items.append(
            f'  (symbol (lib_id "{lib_id}") (at {fmt(x)} {fmt(y)} {rot}){" (mirror y)" if mirror else ""} (unit 1)\n'
            f'    (in_bom {"no" if virt else "yes"}) (on_board {"no" if virt else "yes"}) (dnp {"yes" if dnp else "no"})\n'
            f'    (uuid {D.uid(f"sym-{ref}")})\n' + "\n".join(props) + "\n" + pin_lines + "\n"
            f'    (instances\n      (project "{D.PROJECT}"\n        (path "{self.path_uuid}" (reference "{ref}") (unit 1))\n      )\n    )\n  )')
        return {n: pin_world(x, y, p, rot) for n, p in pins.items()}

    def power_sym(self, net, x, y, flip=False):
        """Rail / GND symbol with its pin at (x, y): supplies point up, GND points down; flip=True reverses."""
        self.pwr += 1
        ref = f"#PWR{self.page}{self.pwr:03d}"
        rot = 180 if flip else 0
        if net == "GND":
            lib, vat = "power:GND", (x, y - 3.81 if flip else y + 3.81)
        else:
            lib, vat = f"{D.RAIL_LIB}:{net}", (x, y + 3.556 if flip else y - 3.556)
        self.symbol(ref, lib, net, "", x, y, rot, fields=[("Value", net, vat, "", True)], power=True)
        self.add_point(net, x, y)

    def flag(self, net, x, y, side=1):
        """PWR_FLAG at (x, y). GND: GND symbol under the flag. Supply: the rail arrow stands upright 7.62 mm to the
        `side` of the flag and a U-shaped wire joins the two pins from below (power symbols are never rotated)."""
        self.pwr += 1
        self.symbol(f"#FLG{self.page}{self.pwr:03d}", "power:PWR_FLAG", "PWR_FLAG", "", x, y,
                    fields=[("Value", "PWR_FLAG", (x, y - 3.81), "", True)], power=True)
        self.add_point(net, x, y)
        if net == "GND":
            self.wire(net, (x, y), (x, y + 2.54))
            self.power_sym(net, x, y + 2.54)
            return
        gap = CHAR_W * (len("PWR_FLAG") + len(net)) / 2 + 1.5
        ax = x + side * 2.54 * -(-gap // 2.54)
        for a, b in (((x, y), (x, y + 2.54)), ((x, y + 2.54), (ax, y + 2.54)), ((ax, y + 2.54), (ax, y))):
            self.wire(net, a, b)
        self.power_sym(net, ax, y)


def label_text(net):
    """Overbar for active-low nets (style guide 4.3): nFOO / FOO_N -> ~{FOO}."""
    if net.startswith("n") and net[1:2].isupper():
        return "~{" + net[1:] + "}"
    return net


# ---------------------------------------------------------------------------
# net classification and drawing
# ---------------------------------------------------------------------------
NETS = D.build_nets()
NETMAP = {(r, p): n for n, cs in NETS.items() for r, p in cs}
PARTS = D.parts()
BLOCK_OF = {}
for _sh in L.SHEETS:
    for _b in _sh["blocks"]:
        for _r in _b["parts"]:
            BLOCK_OF[_r] = _b["title"]


def net_class(net):
    if net in D.RAILS:
        return "rail"
    blocks = {BLOCK_OF.get(r) for r, _p in NETS[net]}
    return "local" if len(blocks) == 1 else "global"


def seg_contains(a, b, p, interior=True):
    (x1, y1), (x2, y2), (px, py) = a, b, p
    if abs(x1 - x2) < 1e-6 and abs(px - x1) < 1e-6:
        lo, hi = sorted((y1, y2))
        return lo + 1e-6 < py < hi - 1e-6 if interior else lo - 1e-6 <= py <= hi + 1e-6
    if abs(y1 - y2) < 1e-6 and abs(py - y1) < 1e-6:
        lo, hi = sorted((x1, x2))
        return lo + 1e-6 < px < hi - 1e-6 if interior else lo - 1e-6 <= px <= hi + 1e-6
    return False


def overlap(a, b, c, d):
    """collinear overlap of two axis-parallel segments (more than a point)"""
    if abs(a[0] - b[0]) < 1e-6 and abs(c[0] - d[0]) < 1e-6 and abs(a[0] - c[0]) < 1e-6:
        lo1, hi1 = sorted((a[1], b[1]))
        lo2, hi2 = sorted((c[1], d[1]))
        return min(hi1, hi2) - max(lo1, lo2) > 1e-6
    if abs(a[1] - b[1]) < 1e-6 and abs(c[1] - d[1]) < 1e-6 and abs(a[1] - c[1]) < 1e-6:
        lo1, hi1 = sorted((a[0], b[0]))
        lo2, hi2 = sorted((c[0], d[0]))
        return min(hi1, hi2) - max(lo1, lo2) > 1e-6
    return False


def path_ok(sh, net, pts):
    for a, b in zip(pts, pts[1:]):
        if K(*a) == K(*b):
            continue
        for n2, x0, y0, x1, y1 in sh.symboxes:          # never through another net's power symbol
            if n2 != net and min(a[0], b[0]) < x1 and x0 < max(a[0], b[0]) and min(a[1], b[1]) < y1 \
                    and y0 < max(a[1], b[1]):
                return False
        for p, nets in sh.points.items():
            if (nets - {net}) and seg_contains(a, b, p, interior=False):
                return False
        for n2, c, d in sh.segs:
            if n2 == net:
                continue
            if overlap(a, b, c, d) or seg_contains(c, d, a) or seg_contains(c, d, b):
                return False
    return True


def body_hits(sh, pts, own):
    n = 0
    for a, b in zip(pts, pts[1:]):
        for x0, y0, x1, y1 in sh.texts:                # field text costs like a body
            for t in (0.25, 0.5, 0.75):
                x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                if x0 < x < x1 and y0 < y < y1:
                    n += 1
        for ref, x0, y0, x1, y1 in sh.bodies:
            if ref in own:
                continue
            for t in (0.25, 0.5, 0.75):
                x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                if x0 < x < x1 and y0 < y < y1:
                    n += 1
    return n


def route_net(sh, net, terms):
    """terms: [(x, y, out, ref)] pin ends. Connect them with a Manhattan tree; returns False on fallback."""
    starts = []
    for x, y, out, ref in terms:
        s = (snap(x + out[0] * G * 2), snap(y + out[1] * G * 2))   # 2.54 mm stub
        starts.append(((x, y), s, ref))
    for (p, s, _r) in starts:                  # stubs must be clean too
        if not path_ok(sh, net, [p, s]):
            return None
    tree = [starts[0][1]]
    tree_segs = [(starts[0][0], starts[0][1])]
    pending = starts[1:]
    pending.sort(key=lambda t: min(abs(t[1][0] - q[0]) + abs(t[1][1] - q[1]) for q in tree))
    own = {r for *_x, r in starts}
    plan = []
    for p, s, ref in pending:
        best = None
        for t in sorted(tree, key=lambda q: abs(q[0] - s[0]) + abs(q[1] - s[1]))[:6]:
            cands = [[p, s, (t[0], s[1]), t], [p, s, (s[0], t[1]), t]]
            for mid in (0.5,):                                 # Z-shapes through the middle
                mx, my = snap(s[0] + mid * (t[0] - s[0])), snap(s[1] + mid * (t[1] - s[1]))
                cands += [[p, s, (mx, s[1]), (mx, t[1]), t], [p, s, (s[0], my), (t[0], my), t]]
            for c in cands:
                c = [c[0]] + [q for i, q in enumerate(c[1:], 1) if K(*q) != K(*c[i - 1])]
                if not path_ok(sh, net, c):
                    continue
                L_ = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(c, c[1:]))
                score = L_ + 2.0 * len(c) + 40.0 * body_hits(sh, c[1:], own)
                if best is None or score < best[0]:
                    best = (score, c)
        if best is None:
            return None
        c = best[1]
        plan.append(c)
        tree += c[1:]
        # register provisionally so later branches of the same net see it
        for a, b in zip(c, c[1:]):
            tree_segs.append((a, b))
    # commit
    sh.wire(net, starts[0][0], starts[0][1])
    for c in plan:
        for a, b in zip(c, c[1:]):
            sh.wire(net, a, b)
    sh.last_tree = [st[1] for st in starts] + [q for c in plan for q in c[1:]]
    return [st[1] for st in starts]


def place_junctions(sh):
    for net in {s[0] for s in sh.segs}:
        ends = {}
        for n, a, b in sh.segs:
            if n == net:
                ends[K(*a)] = ends.get(K(*a), 0) + 1
                ends[K(*b)] = ends.get(K(*b), 0) + 1
        done = set()
        for p, c in ends.items():
            on_mid = any(n == net and seg_contains(a, b, p) for n, a, b in sh.segs)
            if (c >= 3 or on_mid) and p not in done:
                sh.junction(*p)
                done.add(p)


def cap_fields(ref, val_text):
    """Value / Voltage split for capacitors ("10uF 25V" -> "10uF", "25V")."""
    toks = val_text.split()
    v = next((t for t in toks if t.endswith("V") and t[:-1].replace(".", "").isdigit()), "")
    return toks[0], v


def draw_part(sh, ref, x, y, rot, block, below=False, mirror=False, right=False):
    sym, val, fp = PARTS[ref]
    bom_val = next(v for refs, v, *_ in D.BOM if ref in refs.split())
    pins = lib_pins(sym)
    world = {n: pin_world(x, y, p, rot) for n, p in pins.items()}
    if mirror:                                  # (mirror y): left-right flip about the symbol origin
        world = {n: (round(2 * x - w[0], 4), w[1], (-w[2][0], w[2][1]), w[3]) for n, w in world.items()}
    # body box from the pins' inner ends
    inner = []
    for n, (px, py, out, plen) in world.items():
        inner.append((px - out[0] * plen, py - out[1] * plen))
    xs, ys = [p[0] for p in inner], [p[1] for p in inner]
    two = len(pins) <= 2
    if two:                                     # 2-pin parts: a cap's plates are ~4 mm wide across the pin axis
        wx_, wy_ = (2.0, 1.0) if abs(max(ys) - min(ys)) > abs(max(xs) - min(xs)) else (1.0, 2.0)
        bx0, bx1, by0, by1 = min(xs) - wx_, max(xs) + wx_, min(ys) - wy_, max(ys) + wy_
    else:
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
    sh.bodies.append((ref, bx0, by0, bx1, by1))
    dnp = ref in D.DNP
    shown = val + (" (DNP)" if dnp else "")
    fields = []
    vertical = two and abs(max(ys) - min(ys)) > abs(max(xs) - min(xs))
    if sym in ("Device:C",):
        cv, volt = cap_fields(ref, bom_val)
        shown = cv + (" (DNP)" if dnp else "")
        lines = [("Reference", ref), ("Value", shown)] + ([("Voltage", volt)] if volt else [])
    else:
        lines = [("Reference", ref), ("Value", shown)]
    if two and vertical:
        x0 = x + 2.54
        y0 = y - 1.27 * (len(lines) - 1) - 0.635
        just = "right" if rot in (90, 180) else "left"   # KiCad flips the justification of a field turned 180 deg
        for i, (k, t) in enumerate(lines):           # (horizontal-native parts, e.g. LEDs, drawn upright at 90 deg)
            fields.append((k, t, (x0, y0 + 2.54 * i), just, True))
    elif two and below:                         # horizontal 2-pin part, fields under the body (a header's last row)
        y0 = by1 + 2.03
        for i, (k, t) in enumerate(lines):
            fields.append((k, t, (x, y0 + 2.54 * i), "", True))
    elif two:
        y0 = by0 - 1.27 - 2.54 * (len(lines) - 1)
        for i, (k, t) in enumerate(lines):
            fields.append((k, t, (x, y0 + 2.54 * i), "", True))
    elif right:                                 # deck J3: pins left, MP below -> the right side is the free one
        fields.append(("Reference", ref, (bx1 + 1.27, (by0 + by1) / 2 - 1.27), "left", True))
        fields.append(("Value", shown, (bx1 + 1.27, (by0 + by1) / 2 + 1.27), "left", True))
    elif below:
        fields.append(("Reference", ref, (bx0, by1 + 2.54), "left", True))
        fields.append(("Value", shown, (bx0, by1 + 5.08), "left", True))
    else:
        fields.append(("Reference", ref, (bx0, by0 - 3.81), "left", True))
        fields.append(("Value", shown, (bx0, by0 - 1.5), "left", True))
    if mirror:                                  # KiCad mirrors the fields too: write them pre-mirrored
        flip = {"left": "right", "right": "left", "": ""}
        put = [(k, t, (2 * x - fx, fy), flip[j], v) for k, t, (fx, fy), j, v in fields]
    else:
        put = fields
    sh.symbol(ref, sym, shown, fp, x, y, rot, fields=put, dnp=dnp, mirror=mirror)
    for n, (px, py, out, plen) in world.items():
        sh.pinends.add((gk(px), gk(py)))
        for k in range(1, int(round(plen / G)) + 1):        # pin line from the end (excluded) to the body
            sh.pinlines.add((gk(px - out[0] * G * k), gk(py - out[1] * G * k)))
    for _k, t, (fx, fy), just, vis in fields:
        L_ = CHAR_W * len(t)
        x0 = fx if just == "left" else fx - L_ / 2
        sh.texts.append((x0, fy - 0.8, x0 + L_, fy + 0.8))
    return world


def draw_sheet(spec, path_uuid, page):
    sh = Sheet(spec, path_uuid, page)
    W, H = spec["size"]
    # block grid (dashed partition lines, deduplicated, not on the frame)
    edges = set()
    for b in spec["blocks"]:
        x0, y0, x1, y1 = b["cell"]
        for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1))):
            edges.add(tuple(sorted((a, c))))
    frame = spec["frame"]
    for a, c in sorted(edges):
        on_frame = (a[0] == c[0] and a[0] in (frame[0], frame[2])) or (a[1] == c[1] and a[1] in (frame[1], frame[3]))
        if not on_frame:
            sh.dashed(a, c)
    # parts
    terms = {}                                   # net -> [(x, y, out, ref)]
    for b in spec["blocks"]:
        x0, y0, x1, y1 = b["cell"]
        sh.text(b["title"], (x0 + x1) / 2, y0 + 7.0, 3.0, "bottom")
        for txt, nx, ny in b.get("notes", []):
            sh.text(txt, x0 + nx, y0 + ny)
        for ref, pos in b["parts"].items():
            px, py, rot = pos[:3]
            opts = set(pos[3:])                    # "below" / "right": fields under / beside the part, "mirror": left-right flip
            world = draw_part(sh, ref, x0 + px, y0 + py, rot, b, below="below" in opts, mirror="mirror" in opts,
                              right="right" in opts)
            sh.pinpts[ref] = {K(w[0], w[1]) for w in world.values()}
            for n, (wx, wy, out, _l) in world.items():
                net = NETMAP.get((ref, n))
                if net is None:
                    if n in [str(q) for q in D.NO_CONNECT.get(ref, [])]:
                        sh.no_connect(wx, wy)
                    else:
                        raise SystemExit(f"{ref}.{n}: no net and not in NO_CONNECT")
                    continue
                sh.add_point(net, wx, wy)
                terms.setdefault(net, []).append((wx, wy, out, ref))
        for net, fx, fy, *side in b.get("flags", []):
            sh.flag(net, x0 + fx, y0 + fy, side[0] if side else 1)
    # reserve every pin's stub points, so no wire drawn early can run through a stub or label drawn later
    for net, ts in terms.items():
        for wx, wy, out, ref in ts:
            for d in (1.27, 2.54):
                sh.add_point(net, wx + out[0] * d, wy + out[1] * d)
            if net_class(net) != "rail":
                d_ = 10.16 if net_class(net) == "local" else 5.08     # a local wire leaves along this line
                ex, ey = wx + out[0] * d_, wy + out[1] * d_
                px_, py_ = (0.0, 0.4) if out[1] == 0 else (0.4, 0.0)     # margin across the pin axis only
                sh.exits.append((min(wx, ex) - px_, min(wy, ey) - py_, max(wx, ex) + px_, max(wy, ey) + py_))
            if out[1] == 0:
                sh.mid_ok[K(wx + out[0] * 1.27, wy)] = net
                if net_class(net) == "global":
                    sh.avoid.append(label_box(net, wx + out[0] * 2.54, wy, out[0]))
            elif net_class(net) == "global":
                L_ = 1.0 * len(label_text(net)) + 3.0
                y2 = wy + out[1] * (2.54 + L_)
                sh.avoid.append((wx - 1.0, min(wy + out[1] * 2.54, y2), wx + 1.0, max(wy + out[1] * 2.54, y2)))
    # rails, then global labels (they fix connection points), then local nets.
    #  * rail: see draw_rails (upright symbols only, same-side pins bussed, decoupling caps wired to their IC)
    #  * global: all pins of the net inside one block are wired together, ONE label (SparkFun: R15/R16/C11 -> one flag)
    for net, ts in terms.items():
        cls = net_class(net)
        if cls != "global":
            continue
        uniq = []
        for t in ts:
            if all(K(t[0], t[1]) != K(q[0], q[1]) for q in uniq):
                uniq.append(t)
        byblock = {}
        for t in uniq:
            byblock.setdefault(BLOCK_OF[t[3]], []).append(t)
        groups = []
        for ts_ in byblock.values():               # clusters: a pin joins if within 30 mm of the cluster
            cl = []
            for t in ts_:
                hit = [c for c in cl if any(abs(t[0] - q[0]) + abs(t[1] - q[1]) <= 30.0 for q in c)]
                merged = [t] + [q for c in hit for q in c]
                cl = [c for c in cl if c not in hit] + [merged]
            groups += cl
        for g in groups:                            # label at the outermost pin (largest stub reach)
            g.sort(key=lambda t: -(t[0] * t[2][0] + t[1] * t[2][1]))
        for g in groups:
            ref = g[0][3]
            ends = route_net(sh, net, g) if len(g) > 1 else None
            if ends and cls == "global" and label_spot(sh, net, sh.last_tree):
                pass                                   # one label on a free horizontal branch of the group's wires
            elif ends:                                 # wired group: attach at the first pin's stub end
                (wx, wy, out, _r) = g[0]
                attach(sh, net, cls, ends[0][0], ends[0][1], out, wired=True, ref=ref, pin=(wx, wy))
            else:
                if len(g) > 1 and cls == "global":
                    sh.fallbacks.append(f"{net}(group)")
                for wx, wy, out, r in g:
                    attach(sh, net, cls, wx, wy, out, ref=r)
    for net, ts in sorted(terms.items(), key=lambda kv: len(kv[1])):
        if net_class(net) != "local":
            continue
        if len(ts) < 2:
            continue
        if route_net(sh, net, ts) is None:
            sh.fallbacks.append(net)
            for wx, wy, out, ref in ts:
                ex, ey = wx + out[0] * 2.54, wy + out[1] * 2.54
                sh.wire(net, (wx, wy), (ex, ey))
                sh.label(net, ex, ey, out, glob=False)
    draw_rails(sh, spec, terms)                    # last: the rail search bends around the fixed wires
    place_junctions(sh)
    return sh


# ---------------------------------------------------------------------------
# rails: upright power symbols on a 1.27 mm grid search (SCHEMATIC_STYLE section 3.2)
# ---------------------------------------------------------------------------
DIRS4 = ((1, 0), (-1, 0), (0, 1), (0, -1))


def gk(v):
    return int(round(v / G))


def gw(i):
    return round(i * G, 3)


def sym_box(net, x, y):
    """Area a power symbol with its pin at (x, y) covers, value text included (supply: above, GND: below)."""
    L_ = CHAR_W * len(net) + 0.6
    if net == "GND":
        return [(x - 1.6, y + 0.3, x + 1.6, y + 2.6), (x - L_ / 2, y + 2.6, x + L_ / 2, y + 4.7)]
    return [(x - 1.5, y - 2.9, x + 1.5, y - 0.3), (x - L_ / 2, y - 4.5, x + L_ / 2, y - 2.9)]


def _boxes_hit(a, boxes):
    x0, y0, x1, y1 = a
    return any(b0 < x1 and x0 < b2 and b1 < y1 and y0 < b3 for b0, b1, b2, b3 in boxes)


def sym_free(sh, net, x, y, cell):
    boxes = sym_box(net, x, y)
    cx0, cy0, cx1, cy1 = cell
    for b in boxes:
        if b[0] < cx0 + 0.6 or b[2] > cx1 - 0.6 or b[1] < cy0 + 8.5 or b[3] > cy1 - 0.6:
            return False
        if _boxes_hit(b, [q[1:] for q in sh.bodies] + sh.texts + sh.avoid + sh.exits):
            return False
        for p in sh.points:
            if b[0] < p[0] < b[2] and b[1] < p[1] < b[3]:
                return False
        for q in sh.pinlines:
            if b[0] < gw(q[0]) < b[2] and b[1] < gw(q[1]) < b[3]:
                return False
            if b[0] < gw(q[0]) < b[2] and b[1] < gw(q[1]) - 1.0 < b[3]:   # pin number printed above the pin line
                return False
        for _n, c, d in sh.segs:
            if K(*c) == K(x, y) or K(*d) == K(x, y):
                continue
            if min(c[0], d[0]) < b[2] and b[0] < max(c[0], d[0]) and min(c[1], d[1]) < b[3] and b[1] < max(c[1], d[1]):
                return False
    return True


def rail_occ(sh, net, cell):
    """Grid occupancy seen by a wire of `net`: blocked nodes, crossable nodes, edges taken by other nets."""
    ends = set()
    for n, a, b in sh.segs:
        ends.add((n, K(*a)))
        ends.add((n, K(*b)))
    block, crossH, crossV, hedge, vedge, cheap = set(), set(), set(), set(), set(), set()
    for p, nets in sh.points.items():
        oth = nets - {net}
        if not oth:
            continue
        q = (gk(p[0]), gk(p[1]))
        m = sh.mid_ok.get(p)
        if m is not None and oth == {m} and (m, p) not in ends:
            crossV.add(q)                         # a horizontal pin's stub will pass here: cross it vertically
            if net_class(m) != "rail":
                cheap.add(q)                      # crossing a signal stub (SparkFun header bus); rail-rail: avoid
        else:
            block.add(q)
    for n, a, b in sh.segs:
        if n == net:
            continue
        i0, j0, i1, j1 = gk(a[0]), gk(a[1]), gk(b[0]), gk(b[1])
        sig = net_class(n) != "rail"
        if j0 == j1:
            lo, hi = sorted((i0, i1))
            crossV.update((i, j0) for i in range(lo + 1, hi))
            if sig:
                cheap.update((i, j0) for i in range(lo + 1, hi))
            hedge.update((i, j0) for i in range(lo, hi))
        else:
            lo, hi = sorted((j0, j1))
            crossH.update((i0, j) for j in range(lo + 1, hi))
            if sig:
                cheap.update((i0, j) for j in range(lo + 1, hi))
            vedge.update((i0, j) for j in range(lo, hi))
    block |= sh.pinlines
    block |= sh.pinends                           # pin ends: only as a join target (rail_search allow=)
    for x0, y0, x1, y1 in [q[1:] for q in sh.bodies] + sh.texts + sh.avoid:
        for i in range(gk(x0) - 1, gk(x1) + 2):
            for j in range(gk(y0) - 1, gk(y1) + 2):
                if x0 - 0.01 <= gw(i) <= x1 + 0.01 and y0 - 0.01 <= gw(j) <= y1 + 0.01:
                    block.add((i, j))
    cx0, cy0, cx1, cy1 = cell
    bounds = (gk(cx0) + 1, gk(cy0 + 8.5), gk(cx1) - 1, gk(cy1) - 1)
    return dict(block=block, crossH=crossH, crossV=crossV, hedge=hedge, vedge=vedge, bounds=bounds, cheap=cheap)


def rail_search(occ, sources, goal, allow=()):
    """Dijkstra on the 1.27 mm grid. sources: [(node, dir, forced)]; goal(node, dir, run) -> bool.
    Wires may cross other nets' wires (perpendicular, never bending or ending on them) but never touch their
    connection points, run along them, or enter a part body, a pin line, a field text or a label box."""
    import heapq
    block = occ["block"] - set(allow)
    crossH, crossV, hedge, vedge, cheap = occ["crossH"], occ["crossV"], occ["hedge"], occ["vedge"], occ["cheap"]
    bi0, bj0, bi1, bj1 = occ["bounds"]
    pq, seen, parent, best, n = [], set(), {}, {}, 0
    for q, d, forced in sources:
        heapq.heappush(pq, (0.0, n, (q, d, 0, forced)))
        parent[(q, d, 0, forced)] = None
        n += 1
    while pq:
        c, _i, st = heapq.heappop(pq)
        if st in seen:
            continue
        seen.add(st)
        q, d, run, forced = st
        if parent[st] is not None and goal(q, d, run):
            path = []
            while st is not None:
                path.append(st[0])
                st = parent[st]
            return path[::-1]
        if c > 160:
            break
        crossing = q in crossH or q in crossV
        for nd in DIRS4:
            if d is not None and nd == (-d[0], -d[1]):
                continue
            if (forced or crossing) and nd != d:
                continue
            v = (q[0] + nd[0], q[1] + nd[1])
            if not (bi0 <= v[0] <= bi1 and bj0 <= v[1] <= bj1) or v in block:
                continue
            if nd[1] == 0 and (min(q[0], v[0]), q[1]) in hedge:
                continue
            if nd[0] == 0 and (q[0], min(q[1], v[1])) in vedge:
                continue
            if (v in crossH and nd[0] == 0) or (v in crossV and nd[1] == 0):
                continue
            bend = d is not None and nd != d
            cost = 1.0 + (2.0 if bend else 0.0) + (1.5 if bend and run < 2 else 0.0) \
                + ((3.0 if v in cheap else 20.0) if v in crossH or v in crossV else 0.0)
            ns = (v, nd, min(run + 1, 2) if nd == d else 1, False)
            if ns in seen or best.get(ns, 1e9) <= c + cost:
                continue
            best[ns] = c + cost
            parent[ns] = st
            heapq.heappush(pq, (c + cost, n, ns))
            n += 1
    return None


def draw_path(sh, net, path):
    """Grid node path -> wires (corners only)."""
    pts = [path[0]]
    for i in range(1, len(path) - 1):
        a, b, c = pts[-1], path[i], path[i + 1]
        if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]):
            pts.append(b)
    pts.append(path[-1])
    for a, b in zip(pts, pts[1:]):
        sh.wire(net, (gw(a[0]), gw(a[1])), (gw(b[0]), gw(b[1])))
    return {p for p in path}


def rail_tail(sh, net, cell, tree, pin_srcs):
    """From a group's wires (tree nodes, any direction) or its pins (forced out), find an upright symbol spot:
    the last 2.54 mm run enters the symbol vertically (supply from below, GND from above)."""
    want = (0, 1) if net == "GND" else (0, -1)
    occ = rail_occ(sh, net, cell)
    cross = occ["crossH"] | occ["crossV"]
    srcs = [(q, None, False) for q in tree if q not in sh.pinends] + [(q, out, True) for q, out in pin_srcs]
    cache = {}

    def goal(q, d, run):
        if d != want or run < 2 or q in cross or q in tree or q in sh.pinends:
            return False
        if q not in cache:
            cache[q] = sym_free(sh, net, gw(q[0]), gw(q[1]), cell)
        return cache[q]
    path = rail_search(occ, srcs, goal)
    if path is None:
        return False
    draw_path(sh, net, path)
    x, y = gw(path[-1][0]), gw(path[-1][1])
    sh.power_sym(net, x, y)
    sh.bodies.append(("#PWR", *min_box(sym_box(net, x, y))))
    sh.symboxes.append((net, *min_box(sym_box(net, x, y))))
    return True


def min_box(bs):
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def rail_join(sh, net, cell, src, out, tree):
    """Wire a pin (src, pointing `out`) to an existing group tree; returns the new nodes or None."""
    occ = rail_occ(sh, net, cell)
    cross = occ["crossH"] | occ["crossV"]

    def goal(q, d, run):
        return q in tree and q not in cross and q != src
    path = rail_search(occ, [(src, out, True)], goal, allow=tree)
    if path is None:
        return None
    direct = min(abs(q[0] - src[0]) + abs(q[1] - src[1]) for q in tree)
    if len(path) - 1 > direct + 10:                 # a detour (around labels): separate symbols read better
        return None
    return draw_path(sh, net, path)


def draw_rails(sh, spec, terms):
    """Power symbols, SparkFun style: never rotated (supply arrow up, GND down), always on a vertical wire.
    * Pins of one part on the same side and the same rail are wired together (a short bus) under ONE symbol.
    * A decoupling capacitor listed in its block's `decouple` map has its supply pin wired to its IC's supply
      group, so a small IC is drawn together with its caps (our rule; SparkFun keeps them free-standing); the
      cap's GND pin keeps its own GND symbol right below it.
    * Everything else: one symbol per pin.
    Order (all rails of the sheet together): 1. lone 2-pin part pins that point the right way get their symbol in
    line (a cap's GND right under it); 2. IC pin groups; 3. decoupling caps join their IC; 4. the rest."""
    cells = {b["title"]: b["cell"] for b in spec["blocks"]}
    decap = {}
    for b in spec["blocks"]:
        decap.update(b.get("decouple", {}))
    groups, two = [], []
    for net, ts in terms.items():
        if net_class(net) != "rail":
            continue
        uniq = []
        for t in ts:
            if all(K(t[0], t[1]) != K(q[0], q[1]) for q in uniq):
                uniq.append(t)
        by = {}
        for t in uniq:
            if len(lib_pins(PARTS[t[3]][0])) > 2:
                by.setdefault((t[3], t[2]), []).append(t)
            else:
                two.append((net, t))
        up = net != "GND"
        for (ref, _out), g in by.items():
            g.sort(key=lambda t: (t[1] if up else -t[1], t[0]))
            groups.append((net, ref, g))
    rest = []
    for net, t in two:                              # 1. in-line symbols for natural 2-pin pins
        wx, wy, out, ref = t
        if net != "GND" and decap.get(ref):
            rest.append((net, t))
            continue
        cell = cells[BLOCK_OF[ref]]
        if not rail_inline(sh, net, cell, wx, wy, out):
            rest.append((net, t))
    caps = {}                                       # (ic, net) -> decoupling cap pins, not yet placed
    for net, t in rest:
        if net != "GND" and decap.get(t[3]):
            caps.setdefault((decap[t[3]], net), []).append(t)
    placed = set()
    for net, ref, g in groups:                      # 2. IC groups, 3. with their caps joined before the symbol
        mine = [t for t in caps.get((ref, net), []) if K(t[0], t[1]) not in placed]
        cell = cells[BLOCK_OF[ref]]
        if mine:                                    # the caps go to the group nearest to them
            cx = sum(t[0] for t in mine) / len(mine)
            cy = sum(t[1] for t in mine) / len(mine)
            others = [gg for n2, r2, gg in groups if n2 == net and r2 == ref]
            near = min(others, key=lambda gg: min(abs(t[0] - cx) + abs(t[1] - cy) for t in gg))
            if near is not g:
                mine = []
        rail_group(sh, net, cell, g, mine)
        placed |= {K(t[0], t[1]) for t in mine}
    for net, t in rest:                             # 4. the rest (and caps whose join failed: own symbol)
        if K(t[0], t[1]) in placed:
            continue
        rail_group(sh, net, cells[BLOCK_OF[t[3]]], [t])


def rail_inline(sh, net, cell, wx, wy, out):
    """Lone vertical pin pointing the rail's way: symbol 1.27 mm out (2.54 mm if that spot is taken)."""
    if out != ((0, -1) if net != "GND" else (0, 1)):
        return False
    for d in (1.27, 2.54):
        ex, ey = wx, wy + out[1] * d
        if path_ok(sh, net, [(wx, wy), (ex, ey)]) and sym_free(sh, net, ex, ey, cell):
            sh.wire(net, (wx, wy), (ex, ey))
            sh.power_sym(net, ex, ey)
            sh.bodies.append(("#PWR", *min_box(sym_box(net, ex, ey))))
            sh.symboxes.append((net, *min_box(sym_box(net, ex, ey))))
            return True
    return False


def rail_group(sh, net, cell, g, caps=()):
    """Join the pins of g (same part, same side), then its decoupling caps' supply pins, and give the group one
    upright symbol. Returns the tree nodes. A cap that cannot join is left out of `caps` (caller places it)."""
    up = net != "GND"
    wx, wy, out, ref = g[0]
    first = (gk(wx), gk(wy))
    tree = {first}
    natural = out == ((0, -1) if up else (0, 1))
    for t in g[1:]:
        new = rail_join(sh, net, cell, (gk(t[0]), gk(t[1])), t[2], tree)
        if new is None:
            rail_group(sh, net, cell, [t])           # its own symbol; not part of this group's tree
        else:
            tree |= new
    for t in sorted(caps, key=lambda t: min(abs(gk(t[0]) - q[0]) + abs(gk(t[1]) - q[1]) for q in tree)):
        new = rail_join(sh, net, cell, (gk(t[0]), gk(t[1])), t[2], tree)
        if new is None:
            caps.remove(t)
        else:
            tree |= new
    if len(tree) == 1 and natural and rail_inline(sh, net, cell, wx, wy, out):
        return tree | {(gk(wx), gk(wy + out[1] * 1.27))}
    wired = tree - {first}
    pin_srcs = [(first, out)] if not wired else []
    if not rail_tail(sh, net, cell, wired, pin_srcs):
        sh.rot_fallbacks.append(f"{net}@{ref}")
        attach(sh, net, "rail", wx, wy, out, ref=ref)
    return tree


def label_box(net, x, y, d):
    """approximate area of a global label drawn from (x, y) in direction d (horizontal)"""
    L_ = 1.0 * len(label_text(net)) + 3.0
    x2 = x + d * L_
    return (min(x, x2), y - 1.0, max(x, x2), y + 1.0)


def box_free(sh, net, box):
    x0, y0, x1, y1 = box
    for p, nets in sh.points.items():
        if (nets - {net}) and x0 - 0.5 <= p[0] <= x1 + 0.5 and y0 - 0.5 <= p[1] <= y1 + 0.5:
            return False
    for ref, a0, b0, a1, b1 in sh.bodies:
        if a0 < x1 and x0 < a1 and b0 < y1 and y0 < b1:
            return False
    for n2, a, b in sh.segs:
        if n2 == net:
            continue
        if min(a[0], b[0]) <= x1 and x0 <= max(a[0], b[0]) and min(a[1], b[1]) <= y1 and y0 <= max(a[1], b[1]):
            return False
    return True


def label_spot(sh, net, tree):
    """One global label for a wired group: a 2.54 mm horizontal branch from a tree point, text area clear."""
    for p in sorted(tree, key=lambda q: (q[0], q[1])):
        for d in (1, -1):
            e = (p[0] + d * 2.54, p[1])
            if not path_ok(sh, net, [p, e]):
                continue
            if any(n == net and seg_contains(a, b, e, interior=False) for n, a, b in sh.segs):
                continue                               # would run back along its own wire
            if not box_free(sh, net, label_box(net, e[0], e[1], d)):
                continue
            sh.wire(net, p, e)
            sh.label(net, e[0], e[1], (d, 0), glob=True)
            return True
    return False


def attach(sh, net, cls, wx, wy, out, wired=False, ref=None, pin=None):
    """Rail symbol or global label for a pin end (wx, wy) pointing `out`; wired=True: (wx, wy) is already a stub end."""
    if cls == "global":
        ex, ey = (wx, wy) if wired else (wx + out[0] * 2.54, wy + out[1] * 2.54)
        if not wired:
            sh.wire(net, (wx, wy), (ex, ey))
        sh.label(net, ex, ey, out, glob=True)
        return
    up = net != "GND"
    if out[1] != 0:                                    # vertical pin: symbol in line (flipped if it points the other way)
        ex, ey = (wx, wy) if wired else (wx, wy + out[1] * 1.27)
        if not wired:
            sh.wire(net, (wx, wy), (ex, ey))
        natural = (out[1] < 0) if up else (out[1] > 0)
        sh.power_sym(net, ex, ey, flip=not natural)
        return
    ex, ey = (wx, wy) if wired else (wx + out[0] * 2.54, wy)
    vy = ey + (-2.54 if up else 2.54)
    px, py = pin or (wx, wy)
    sgn = -1 if up else 1
    crowded = ref is not None and any(K(px, py + sgn * d) in sh.pinpts.get(ref, ()) for d in (2.54, 5.08))
    if not crowded and path_ok(sh, net, [(wx, wy), (ex, ey), (ex, vy)]):
        sh.wire(net, (wx, wy), (ex, ey))
        sh.wire(net, (ex, ey), (ex, vy))
        sh.power_sym(net, ex, vy)
    else:                                              # crowded pin row: symbol rotated outward on the stub
        sh.wire(net, (wx, wy), (ex, ey))
        side_power(sh, net, ex, ey, out)


def side_power(sh, net, x, y, out):
    """Power symbol pointing outward along a horizontal stub (used only where the pin row is crowded)."""
    sh.pwr += 1
    ref = f"#PWR{sh.page}{sh.pwr:03d}"
    rot = {(1, 0): 270, (-1, 0): 90}[out] if net != "GND" else {(1, 0): 90, (-1, 0): 270}[out]
    lib = "power:GND" if net == "GND" else f"{D.RAIL_LIB}:{net}"
    sh.symbol(ref, lib, net, "", x, y, rot, fields=[("Value", net, (x + out[0] * 5.0, y), "", True)], power=True)
    sh.add_point(net, x, y)


def sheet_file(sh, spec, root, sub=None):
    lib_text = "\n".join(lib_symbol_text(l) for l in sorted(sh.lib_ids))
    lib_text = "\n".join("    " + ln for ln in lib_text.splitlines())
    sheet_sym = ""
    if sub:
        sx, sy, sw, shh = sub["at"]
        sheet_sym = f'''  (sheet (at {fmt(sx)} {fmt(sy)}) (size {fmt(sw)} {fmt(shh)}) (fields_autoplaced)
    (stroke (width 0.1524) (type solid))
    (fill (color 0 0 0 0.0000))
    (uuid {sub["uuid"]})
    (property "Sheetname" "{sub["name"]}" (at {fmt(sx)} {fmt(sy - 0.7)} 0)
      (effects (font (size 1.27 1.27)) (justify left bottom))
    )
    (property "Sheetfile" "{sub["file"]}" (at {fmt(sx)} {fmt(sy + shh + 0.6)} 0)
      (effects (font (size 1.27 1.27)) (justify left top))
    )
    (instances
      (project "{D.PROJECT}"
        (path "/{ROOT_UUID}" (page "2"))
      )
    )
  )
'''
    inst = '  (sheet_instances\n    (path "/" (page "1"))\n  )\n' if root else ""
    return f'''(kicad_sch (version 20230121) (generator eeschema)

  (uuid {spec["uuid"]})

  (paper "{spec["paper"]}")

  (title_block
    (title "{spec["title"]}")
    (date "{D.DATE}")
    (rev "{getattr(D, 'REV_TEXT', 'V' + D.REVISION.replace('.', ''))}")
    (company "KiCad-Designs")
    (comment 1 "{spec["comment"]}")
    (comment 2 "SparkFun-style layout: docs/schematic_style/SCHEMATIC_STYLE.md")
    (comment 3 "{getattr(D, 'GENERATED', 'Generated by tools/gen_schematic.py - do not edit by hand')}")
  )

  (lib_symbols
{lib_text}
  )

{chr(10).join(sh.items)}

{sheet_sym}{inst})
'''


def write_rail_lib():
    syms = "\n".join("  " + rail_symbol(r) for r in D.RAILS if r != "GND")
    with open(os.path.join(PRJ, f"{D.RAIL_LIB}.kicad_sym"), "w", newline="\n") as f:
        f.write(f"(kicad_symbol_lib (version 20220914) (generator gen_schematic)\n{syms}\n)\n")


def main():
    write_rail_lib()
    pro = os.path.join(PRJ, f"{D.PROJECT}.kicad_pro")
    if not os.path.exists(pro):                       # gen_pcb.py writes the full project (rules); kicad-cli needs one
        with open(pro, "w") as f:                     # to read the project library tables
            f.write('{"meta": {"filename": "%s.kicad_pro", "version": 1}}\n' % D.PROJECT)
    root_spec = dict(L.SHEETS[0], uuid=ROOT_UUID)
    sh1 = draw_sheet(root_spec, f"/{ROOT_UUID}", 1)
    sheets = [sh1]
    if len(L.SHEETS) > 1:                             # root + one pin-less sub-sheet
        sub_spec = L.SHEETS[1]
        sheet_uuid = D.uid("mcu-sensors-sheet")
        sub_spec = dict(sub_spec, uuid=D.uid("mcu-sensors-file"))
        sh2 = draw_sheet(sub_spec, f"/{ROOT_UUID}/{sheet_uuid}", 2)
        sheets.append(sh2)
        sub = dict(root_spec["subsheet"], uuid=sheet_uuid, name=sub_spec["name"], file=sub_spec["file"])
        with open(os.path.join(PRJ, f"{D.PROJECT}.kicad_sch"), "w", newline="\n") as f:
            f.write(sheet_file(sh1, root_spec, True, sub))
        with open(os.path.join(PRJ, sub_spec["file"]), "w", newline="\n") as f:
            f.write(sheet_file(sh2, sub_spec, False))
    else:
        with open(os.path.join(PRJ, f"{D.PROJECT}.kicad_sch"), "w", newline="\n") as f:
            f.write(sheet_file(sh1, root_spec, True))
    placed = {r for s in L.SHEETS for b in s["blocks"] for r in b["parts"]}
    missing = sorted(set(PARTS) - placed)
    extra = sorted(placed - set(PARTS))
    wires = sum(len(x.segs) for x in sheets)
    items = [i for x in sheets for i in x.items]
    print(f"schematic: {len(placed)} parts on {len(sheets)} sheet(s), {wires} wires, "
          f"{sum(1 for i in items if 'global_label' in i[:20])} global labels, "
          f"local-label fallbacks: {[f for x in sheets for f in x.fallbacks] or 'none'}, "
          f"rotated power symbols: {[f for x in sheets for f in x.rot_fallbacks] or 'none'}")
    if missing or extra:
        raise SystemExit(f"parts not placed: {missing}; unknown: {extra}")


if __name__ == "__main__":
    main()
