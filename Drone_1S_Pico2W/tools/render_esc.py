#!/usr/bin/env python3
"""Render docs/frame_esc_pads.png: the four ESC seats J1-J4 with pad numbers, nets and the XSD7A pad each pin meets.

Pad positions come from the placed frame board (dump them first with KiCad's python):
    "<kicad python>" -c "..."   -> build/esc_pads.json   (see README "Frame netlist")
View: from ABOVE, through the frame (front up), or with "bottom" from BELOW (docs/frame_esc_pads_bottom.png), the view
the pad order was checked on (user, 2026-11-29).
"""
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
from matplotlib.patches import Polygon, Rectangle, Circle   # noqa: E402

from frame_design import ESC_PADS, ESC_PAD_ROLE      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = json.load(open(os.path.join(ROOT, "build", "esc_pads.json")))
NAMES = ["FL", "FR", "RR", "RL"]


BOTTOM = "bottom" in sys.argv     # view from BELOW (board turned over left-right), as when fitting the ESCs


def P(x, y):            # scad (x forward, y left) -> plot (right, up); from below the y axis is mirrored
    return (y, x) if BOTTOM else (-y, x)


def esc_rect(k):
    mx, my = D["motors"][k]
    r = math.hypot(mx, my)
    ux, uy = mx / r, my / r
    vx, vy = -uy, ux
    cx, cy = D["esc"]["r"] * ux, D["esc"]["r"] * uy
    hl, hw = D["esc"]["l"] / 2, D["esc"]["w"] / 2
    return [P(cx + a * hl * ux + b * hw * vx, cy + a * hl * uy + b * hw * vy) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def draw(ax, zoom=None):
    ax.add_patch(Polygon([P(x, y) for x, y in D["edge"]], closed=True, fill=False, lw=0.8, ec="0.4"))
    for k in range(4):
        ref = f"J{k + 1}"
        ax.add_patch(Polygon(esc_rect(k), closed=True, fc="0.15", ec="k", alpha=0.85, lw=0.8))
        mx, my = D["motors"][k]
        ax.add_patch(Circle(P(mx, my), 6.0, fill=False, ls="--", ec="0.5"))
        tx, ty = P(mx, my)
        ax.text(tx, ty, f"motor {NAMES[k]}", ha="center", va="center", fontsize=7 if zoom is None else 9, color="0.4")
        for num, x, y in D["pads"][ref]:
            n = int(num)
            net = ESC_PADS.get(n, "").format(k=k + 1) if n in ESC_PADS else "no net"
            px, py = P(x, y)
            big = ESC_PAD_ROLE[n].endswith("big")
            col = {"GND": "#3b6fd6", "no net": "#999999"}.get(net, "#d63b3b" if net.endswith("_V") else "#e0a020")
            if big:
                ax.add_patch(Rectangle((px - 1.0, py - 1.0), 2.0, 2.0, fc=col, ec="k", lw=0.6))
            else:
                ax.add_patch(Circle((px, py), 0.75, fc=col, ec="k", lw=0.6))
            if zoom is not None:
                # label outward from the ESC centre line, across the arm
                r = math.hypot(mx, my)
                vx, vy = P(-my / r, mx / r)
                vx, vy = vx - 0, vy - 0
                ox, oy = (P(x, y)[0] - P(D["esc"]["r"] * mx / r, D["esc"]["r"] * my / r)[0],
                          P(x, y)[1] - P(D["esc"]["r"] * mx / r, D["esc"]["r"] * my / r)[1])
                L = math.hypot(ox, oy) or 1
                lx, ly = px + 4.5 * ox / L, py + 4.5 * oy / L
                ax.annotate(f"{ref}.{n}  {net}\nXSD7A: {ESC_PAD_ROLE[n]}", (px, py), (lx, ly), fontsize=8,
                            ha="center", va="center", arrowprops=dict(arrowstyle="-", lw=0.5, color="0.3"),
                            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="0.6", lw=0.5))
            else:
                ax.text(px, py, num, ha="center", va="center", fontsize=5, color="white", weight="bold")
        cx, cy = P(*[sum(c) / 4 for c in zip(*[(x, y) for _, x, y in D["pads"][ref][:4]])])
        if zoom is None:
            ax.text(cx * 0.8, cy * 0.8, ref, ha="center", va="center", fontsize=8, weight="bold")
    ax.set_aspect("equal")
    ax.axis("off")
    if zoom:
        ax.set_xlim(*zoom[0]), ax.set_ylim(*zoom[1])
    else:
        ex, ey = zip(*[P(x, y) for x, y in D["edge"]])
        ax.set_xlim(min(ex) - 3, max(ex) + 3), ax.set_ylim(min(ey) - 3, max(ey) + 8)


fig, (a1, a2) = plt.subplots(1, 2, figsize=(16, 8.5), gridspec_kw=dict(width_ratios=[1, 1.15]))
draw(a1)
a1.set_title(("Frame seen from BELOW (turned over left-right, front up)" if BOTTOM else "Frame from ABOVE (front up)") +
             ": ESC seats J1-J4, pad numbers\n"
             "ESCs hang under the arms; label = the XSD7A pad each frame pin meets (user-checked 2026-11-29)", fontsize=10)
a1.annotate("FRONT", P(55, 0), P(45, 0), ha="center", fontsize=9, arrowprops=dict(arrowstyle="->"))
# zoom on J1 (front left): ESC power end at the inner row, motor phases at the outer row
xs = [P(x, y)[0] for _, x, y in D["pads"]["J1"]]
ys = [P(x, y)[1] for _, x, y in D["pads"]["J1"]]
cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
draw(a2, zoom=((cx - 18, cx + 16), (cy - 15, cy + 19)))
a2.set_title("J1 (front-left arm), seen from " + ("BELOW\n" if BOTTOM else "ABOVE (through the frame)\n") +
             "blue = GND, orange = DShot, red = switched + (ESC1_V), grey = motor phases (no frame net)", fontsize=10)
fig.subplots_adjust(left=0.02, right=0.98, top=0.9, bottom=0.02, wspace=0.05)
out = os.path.join(ROOT, "docs", "frame_esc_pads_bottom.png" if BOTTOM else "frame_esc_pads.png")
fig.savefig(out, dpi=130)
print("rendered", os.path.relpath(out, ROOT))
