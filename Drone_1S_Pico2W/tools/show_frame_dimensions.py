#!/usr/bin/env python3
"""Frame dimension drawing with 2512 props -> Frame/docs/Drone_1S_Frame_dimensions.svg (PNG: render the SVG, e.g. with
Chromium / Playwright at 2x). Input: build/frame_outline.json = the frame's Edge.Cuts polylines and NPTH holes in KiCad
mm, exported from Frame/Drone_1S_Frame.kicad_pcb with KiCad 10's pcbnew (segments, arcs, circles, polygons). Motor
positions follow design.SCAD: wheelbase 140 mm (diagonal), 2512 props = 63.5 mm, motor bell 15.76 mm.
Run from tools/: python3 show_frame_dimensions.py
"""
import os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import json, math
o = json.load(open('build/frame_outline.json'))
WB, PROP, BELL = 140.0, 63.5, 15.76
L = WB / (2 * math.sqrt(2))                  # motor offset from the centre on each axis
CX, CY = 150.0, 100.0                        # KiCad board centre (design.to_kicad: 150 + x, 100 - y)
motors = [(L, L, "FL"), (L, -L, "FR"), (-L, -L, "RR"), (-L, L, "RL")]   # scad x forward, y left
K = lambda x, y: (CX + x, CY - y)            # scad -> KiCad (front = +x = right)
side = WB / math.sqrt(2); env = side + PROP; diag_env = WB + PROP; gap = side - PROP
xs = [x for s in o["segs"] for x, y in s]; ys = [y for s in o["segs"] for x, y in s]
bw, bh = max(xs) - min(xs), max(ys) - min(ys)
S = 5.0                                      # px per mm
pad = 60                                     # mm around the prop envelope
X0, Y0 = CX - env / 2 - pad + 10, CY - env / 2 - pad + 4
W, H = (env + 2 * pad) * S, (env + 2 * pad - 4) * S
P = lambda x, y: ((x - X0) * S, (y - Y0) * S)
el = []
def line(a, b, c="#333", w=1.2, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    el.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{c}" stroke-width="{w}"{d}/>')
def text(p, t, size=15, c="#111", anchor="middle", rot=0, weight="normal"):
    tr = f' transform="rotate({rot} {p[0]:.1f} {p[1]:.1f})"' if rot else ""
    el.append(f'<text x="{p[0]:.1f}" y="{p[1]:.1f}" font-family="Helvetica,Arial,sans-serif" font-size="{size}" fill="{c}" text-anchor="{anchor}" font-weight="{weight}"{tr}>{t}</text>')
def dim(a, b, label, off, c="#c0392b", size=15, pos=0.5, side=None):
    """dimension line between KiCad points a, b, offset `off` mm perpendicular (left of a->b), with extension lines."""
    ax, ay = a; bx, by = b; dx, dy = bx - ax, by - ay; n = math.hypot(dx, dy); nx, ny = -dy / n, dx / n
    a2, b2 = (ax + nx * off, ay + ny * off), (bx + nx * off, by + ny * off)
    for p, q in ((a, a2), (b, b2)):
        line(P(*p), P(q[0] + nx * 2 * math.copysign(1, off), q[1] + ny * 2 * math.copysign(1, off)), c, 0.8)
    line(P(*a2), P(*b2), c, 1.4)
    for p, s in ((a2, 1), (b2, -1)):          # arrow heads
        ux, uy = dx / n * s, dy / n * s
        tip = P(*p); l1 = P(p[0] + 3.5 * ux + 1.2 * nx, p[1] + 3.5 * uy + 1.2 * ny); l2 = P(p[0] + 3.5 * ux - 1.2 * nx, p[1] + 3.5 * uy - 1.2 * ny)
        el.append(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {l1[0]:.1f},{l1[1]:.1f} {l2[0]:.1f},{l2[1]:.1f}" fill="{c}"/>')
    mx, my = a2[0] + (b2[0] - a2[0]) * pos, a2[1] + (b2[1] - a2[1]) * pos
    ang = math.degrees(math.atan2(dy, dx))
    if ang > 90 or ang < -90: ang += 180
    sd = side if side is not None else math.copysign(1, off)
    tp = P(mx + nx * 2.2 * sd, my + ny * 2.2 * sd)
    text((tp[0], tp[1] + 5), label, size, c, rot=ang, weight="bold")
# props (2512 = 63.5 mm), motor bells, motor centres
for x, y, nm in motors:
    cx, cy = P(*K(x, y))
    el.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{PROP / 2 * S:.1f}" fill="#d6eaf8" fill-opacity="0.55" stroke="#2e86c1" stroke-width="1.2" stroke-dasharray="7 4"/>')
# board outline (Edge.Cuts) and holes
for s in o["segs"]:
    pts = " ".join(f"{P(x, y)[0]:.1f},{P(x, y)[1]:.1f}" for x, y in s)
    el.append(f'<polyline points="{pts}" fill="none" stroke="#1e8449" stroke-width="1.6"/>')
for x, y, d in o["holes"]:
    cx, cy = P(x, y); el.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{d / 2 * S:.1f}" fill="none" stroke="#1e8449" stroke-width="0.8"/>')
for x, y, nm in motors:
    cx, cy = P(*K(x, y))
    el.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{BELL / 2 * S:.1f}" fill="#aab7b8" fill-opacity="0.7" stroke="#566573" stroke-width="1"/>')
    line((cx - 6, cy), (cx + 6, cy), "#000", 1); line((cx, cy - 6), (cx, cy + 6), "#000", 1)
    ox, oy = (1 if x > 0 else -1), (-1 if y > 0 else 1)          # label at the outer corner of the bell
    text((cx + ox * (BELL / 2 + 9) * S, cy + oy * (BELL / 2 + 7) * S + 5), nm, 15, "#000", weight="bold")
# dimensions (KiCad coordinates; front = right; SVG y points down: a positive offset on a left-to-right line goes down)
FL, FR, RR, RL = (K(x, y) for x, y, _ in motors)
dim(RL, FL, f"motor to motor {side:.1f} mm", 0.001)                               # top motor line
dim(RR, RL, f"motor to motor {side:.1f} mm", 0.001, side=-1)                               # left motor line (RR below, RL above)
dim(RR, FL, f"diagonal (wheelbase) {WB:.0f} mm", 0.001, pos=0.3, side=-1)
e = env / 2
dim((CX - e, CY - e), (CX + e, CY - e), f"outer, 2512 props: {env:.1f} mm", -12)
dim((CX + e, CY + e), (CX + e, CY - e), f"outer, 2512 props: {env:.1f} mm", 12)
d2 = diag_env / 2 / math.sqrt(2)
dim((CX - d2, CY - d2), (CX + d2, CY + d2), f"prop tip to tip {diag_env:.1f} mm", 0.001, "#2e86c1", pos=0.72)
dim((min(xs), max(ys)), (max(xs), max(ys)), f"frame PCB {bw:.0f} mm", 7, "#1e8449")
dim((min(xs), max(ys)), (min(xs), min(ys)), f"frame PCB {bh:.0f} mm", -7, "#1e8449")
g0, g1 = (FR[0], FR[1] - PROP / 2), (FL[0], FL[1] + PROP / 2)
dim(g0, g1, f"{gap:.1f} mm gap", 0.001, "#7d3c98", 13)
text(P(CX, CY - e - 34), "1S toothpick frame: dimensions with 2512 (63.5 mm) props", 22, "#111", weight="bold")
text(P(CX, CY - e - 27), "top view, front to the right; motor centres on a 140 mm diagonal (99.0 mm square); props drawn as 63.5 mm discs", 14, "#444")
text(P(CX + e + 28, CY), "FRONT", 16, "#111", rot=90, weight="bold")
lx, ly = P(CX - e - 2, CY + e + 30)
for i, (c, t) in enumerate((("#1e8449", "frame PCB outline (Edge.Cuts) and holes"), ("#2e86c1", "2512 prop disc, 63.5 mm"),
                            ("#566573", "motor bell, 15.8 mm"), ("#7d3c98", "gap between neighbouring prop tips"))):
    el.append(f'<rect x="{lx:.1f}" y="{ly + i * 22 - 11:.1f}" width="14" height="14" fill="{c}"/>'); text((lx + 22, ly + i * 22), t, 14, "#222", "start")
svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}"><rect width="100%" height="100%" fill="white"/>' + "".join(el) + "</svg>"
open("Frame/docs/Drone_1S_Frame_dimensions.svg", "w").write(svg)
print(f"board {bw:.2f} x {bh:.2f}; side {side:.2f}; envelope {env:.2f}; diag {diag_env:.2f}; gap {gap:.2f}; svg {W:.0f}x{H:.0f}")
