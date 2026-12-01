#!/usr/bin/env python3
"""Generate the Pico 2 W test board schematic in the SparkFun style (docs/schematic_style/SCHEMATIC_STYLE.md).

    python3 gen_schematic.py          -> ../Pico2W_TestBoard.kicad_sch (root: Power) + ../MCU_Sensors.kicad_sch,
                                         ../TB_Power.kicad_sym (rail symbols), sym-lib-table

Rules implemented (style guide sections 2-6):
  * Each sheet is split into functional blocks by dashed lines; 3 mm block titles, 1.27 mm notes inside the block.
  * Rails (tb_design.RAILS) are power symbols only: arrow up for supplies, GND down; one symbol per pin.
  * Nets whose pins are all in one block are drawn as WIRES (a small Manhattan router; junction dots at T-joints).
    A wire never touches a connection point of another net; if no clean path exists the net falls back to a local
    label, which is reported.
  * Nets that reach two or more blocks get a GLOBAL label (shape input) on a short stub at every pin.
  * Unconnected pins get a no-connect flag. Capacitors show value + voltage; DNP parts are marked.
  * Two sheets: the root sheet holds the power blocks and a pin-less sheet symbol for "MCU & Sensors"; everything
    connects through global labels and power symbols (SparkFun Thing Plus ESP32-S3 structure).
Connectivity is checked afterwards against tb_design.build_nets() by check_netlist.py (KiCad's own netlist).
"""
import os
import re
import sys

import tb_design as D
import sch_layout as L

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
KD = os.path.normpath(os.path.join(PRJ, D.SHARED_LIBS))
STOCK = next(p for p in ("C:/Program Files/KiCad/10.0/share/kicad/symbols", "/usr/share/kicad/symbols",
                         "/opt/kicad10/rootfs/usr/share/kicad/symbols")
             if os.path.isfile(os.path.join(p, "Device.kicad_sym")))
G = 1.27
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
    if lib == "TB_Power":
        return rail_symbol(name)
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

    def symbol(self, ref, lib_id, value, footprint, x, y, rot=0, fields=(), dnp=False, hide_value=False, power=False):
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
            f'  (symbol (lib_id "{lib_id}") (at {fmt(x)} {fmt(y)} {rot}) (unit 1)\n'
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
            lib, vat = f"TB_Power:{net}", (x, y + 3.556 if flip else y - 3.556)
        self.symbol(ref, lib, net, "", x, y, rot, fields=[("Value", net, vat, "", True)], power=True)
        self.add_point(net, x, y)

    def flag(self, net, x, y):
        """PWR_FLAG at (x, y) over a short wire to the rail symbol."""
        self.pwr += 1
        self.symbol(f"#FLG{self.page}{self.pwr:03d}", "power:PWR_FLAG", "PWR_FLAG", "", x, y,
                    fields=[("Value", "PWR_FLAG", (x, y - 3.81), "", True)], power=True)
        self.add_point(net, x, y)
        self.wire(net, (x, y), (x, y + 2.54))
        self.power_sym(net, x, y + 2.54, flip=(net != "GND"))   # supply arrow points down into the flag stub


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


def draw_part(sh, ref, x, y, rot, block, below=False):
    sym, val, fp = PARTS[ref]
    bom_val = next(v for refs, v, *_ in D.BOM if ref in refs.split())
    pins = lib_pins(sym)
    world = {n: pin_world(x, y, p, rot) for n, p in pins.items()}
    # body box from the pins' inner ends
    inner = []
    for n, (px, py, out, plen) in world.items():
        inner.append((px - out[0] * plen, py - out[1] * plen))
    xs, ys = [p[0] for p in inner], [p[1] for p in inner]
    two = len(pins) <= 2
    if two:
        bx0, bx1, by0, by1 = min(xs) - 1.0, max(xs) + 1.0, min(ys) - 1.0, max(ys) + 1.0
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
        for i, (k, t) in enumerate(lines):
            fields.append((k, t, (x0, y0 + 2.54 * i), "left", True))
    elif two:
        y0 = by0 - 1.27 - 2.54 * (len(lines) - 1)
        for i, (k, t) in enumerate(lines):
            fields.append((k, t, (x, y0 + 2.54 * i), "", True))
    elif below:
        fields.append(("Reference", ref, (bx0, by1 + 2.54), "left", True))
        fields.append(("Value", shown, (bx0, by1 + 5.08), "left", True))
    else:
        fields.append(("Reference", ref, (bx0, by0 - 3.81), "left", True))
        fields.append(("Value", shown, (bx0, by0 - 1.5), "left", True))
    sh.symbol(ref, sym, shown, fp, x, y, rot, fields=fields, dnp=dnp)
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
            world = draw_part(sh, ref, x0 + px, y0 + py, rot, b, below=len(pos) > 3 and pos[3] == "below")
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
        for net, fx, fy in b.get("flags", []):
            sh.flag(net, x0 + fx, y0 + fy)
    # reserve every pin's stub points, so no wire drawn early can run through a stub or label drawn later
    for net, ts in terms.items():
        for wx, wy, out, ref in ts:
            for d in (1.27, 2.54):
                sh.add_point(net, wx + out[0] * d, wy + out[1] * d)
    # rails and global labels first (they fix connection points), then local nets.
    #  * rail: pins of one part that sit next to each other on the same side are wired together, ONE symbol
    #  * global: all pins of the net inside one block are wired together, ONE label (SparkFun: R15/R16/C11 -> one flag)
    for net, ts in terms.items():
        cls = net_class(net)
        if cls == "local":
            continue
        uniq = []
        for t in ts:
            if all(K(t[0], t[1]) != K(q[0], q[1]) for q in uniq):
                uniq.append(t)
        if cls == "rail":
            groups = []
            for t in sorted(uniq, key=lambda t: (t[3], t[2], t[0], t[1])):
                g = groups[-1] if groups else None
                if g and g[-1][3] == t[3] and g[-1][2] == t[2] and abs(g[-1][0] - t[0]) + abs(g[-1][1] - t[1]) <= 2.55:
                    g.append(t)
                else:
                    groups.append([t])
            for g in groups:
                g.sort(key=lambda t: t[1] if net != "GND" else -t[1])
        else:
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
    place_junctions(sh)
    return sh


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
    lib = "power:GND" if net == "GND" else f"TB_Power:{net}"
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
    (rev "V{D.REVISION.replace('.', '')}")
    (company "KiCad-Designs")
    (comment 1 "{spec["comment"]}")
    (comment 2 "SparkFun-style layout: docs/schematic_style/SCHEMATIC_STYLE.md")
    (comment 3 "Generated by tools/gen_schematic.py from tools/tb_design.py + sch_layout.py - do not edit by hand")
  )

  (lib_symbols
{lib_text}
  )

{chr(10).join(sh.items)}

{sheet_sym}{inst})
'''


def write_rail_lib():
    syms = "\n".join("  " + rail_symbol(r) for r in D.RAILS if r != "GND")
    with open(os.path.join(PRJ, "TB_Power.kicad_sym"), "w", newline="\n") as f:
        f.write(f"(kicad_symbol_lib (version 20220914) (generator gen_schematic)\n{syms}\n)\n")


def main():
    write_rail_lib()
    pro = os.path.join(PRJ, f"{D.PROJECT}.kicad_pro")
    if not os.path.exists(pro):                       # gen_pcb.py writes the full project (rules); kicad-cli needs one
        with open(pro, "w") as f:                     # to read the project library tables
            f.write('{"meta": {"filename": "%s.kicad_pro", "version": 1}}\n' % D.PROJECT)
    root_spec, sub_spec = L.SHEETS
    root_spec = dict(root_spec, uuid=ROOT_UUID)
    sub_uuid_file = D.uid("mcu-sensors-file")
    sheet_uuid = D.uid("mcu-sensors-sheet")
    sub_spec = dict(sub_spec, uuid=sub_uuid_file)
    sh1 = draw_sheet(root_spec, f"/{ROOT_UUID}", 1)
    sh2 = draw_sheet(sub_spec, f"/{ROOT_UUID}/{sheet_uuid}", 2)
    sub = dict(root_spec["subsheet"], uuid=sheet_uuid, name=sub_spec["name"], file=sub_spec["file"])
    with open(os.path.join(PRJ, f"{D.PROJECT}.kicad_sch"), "w", newline="\n") as f:
        f.write(sheet_file(sh1, root_spec, True, sub))
    with open(os.path.join(PRJ, sub_spec["file"]), "w", newline="\n") as f:
        f.write(sheet_file(sh2, sub_spec, False))
    placed = {r for s in L.SHEETS for b in s["blocks"] for r in b["parts"]}
    missing = sorted(set(PARTS) - placed)
    extra = sorted(placed - set(PARTS))
    wires = len(sh1.segs) + len(sh2.segs)
    print(f"schematic: {len(placed)} parts on 2 sheets, {wires} wires, "
          f"{sum(1 for i in sh1.items + sh2.items if 'global_label' in i[:20])} global labels, "
          f"local-label fallbacks: {sh1.fallbacks + sh2.fallbacks or 'none'}")
    if missing or extra:
        raise SystemExit(f"parts not placed: {missing}; unknown: {extra}")


if __name__ == "__main__":
    main()
