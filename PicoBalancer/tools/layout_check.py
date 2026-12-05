#!/usr/bin/env python3
"""Placement check (user 5 Dec 2026): courtyard gaps >= 1.0 mm between parts and >= 2.0 mm from an IC (U*, except the Pico
module U1, which sits on its sockets), and no part inside the Pico W antenna keep-out.

    <kicad python> layout_check.py [board.kicad_pcb]
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import ANTENNA_KEEPOUT, CLOSE_OK, PROJECT  # noqa: E402

PART_GAP, IC_GAP = 1.0, 2.0
SKIP = ("H",)                                        # mounting holes
BIG = {"BT1", "BT2", "U1"}                           # holders and the Pico: 1 mm, like parts


def boxes(board):
    out = {}
    for fp in board.GetFootprints():
        r = fp.GetReference()
        if r.startswith(SKIP):
            continue
        fp.BuildCourtyardCaches()
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if not c.OutlineCount():
            continue
        b = c.BBox()
        e = 0.05                                     # the cached courtyard box includes the 0.05 mm line: centre lines
        out[r] = (pcbnew.ToMM(b.GetX()) + e, pcbnew.ToMM(b.GetY()) + e, pcbnew.ToMM(b.GetRight()) - e,
                  pcbnew.ToMM(b.GetBottom()) - e)
    return out


def gap(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    if dx == 0.0 and dy == 0.0:
        return -min(a[2] - b[0], b[2] - a[0], a[3] - b[1], b[3] - a[1])     # overlap depth, negative
    return (dx * dx + dy * dy) ** 0.5


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                                f"{PROJECT}.kicad_pcb")
    board = pcbnew.LoadBoard(path)
    bx = boxes(board)
    refs = sorted(bx)
    bad = []
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            ic = (a[0] == "U" and a not in BIG) or (b[0] == "U" and b not in BIG)
            need = IC_GAP if ic else PART_GAP
            if (a, b) in CLOSE_OK or (b, a) in CLOSE_OK:      # agreed exceptions (design.CLOSE_OK): 0.5 mm minimum
                need = 0.5
            g = gap(bx[a], bx[b])
            if g < need - 0.02:                      # 0.02 mm: rounding of the 0603 / 0805 courtyards
                bad.append((round(g, 2), need, a, b))
    from gen_pcb import to_kicad
    (x0, y0), (x1, y1) = to_kicad(*ANTENNA_KEEPOUT[:2]), to_kicad(*ANTENNA_KEEPOUT[2:])
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    ant = []
    for r, v in bx.items():
        if r == "U1":
            continue
        if v[0] < x1 and x0 < v[2] and v[1] < y1 and y0 < v[3]:
            ant.append(r)
    print(f"spacing: {len(bad)} pair(s) below the rule (parts {PART_GAP} mm, ICs {IC_GAP} mm)")
    for g, need, a, b in sorted(bad):
        print(f"  {a}-{b}: {g} mm (needs {need})")
    print(f"antenna keep-out: {ant or 'clear'}")
    return 1 if bad or ant else 0


if __name__ == "__main__":
    sys.exit(main())
