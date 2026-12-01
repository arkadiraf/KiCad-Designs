#!/usr/bin/env python3
"""List the DRC errors of ../build/Pico2W_TestBoard_drc.txt in board coordinates (warnings and unconnected skipped)."""
import collections
import re
import sys
t = open(sys.argv[1] if len(sys.argv) > 1 else "../build/Pico2W_TestBoard_drc.txt").read()
c = collections.Counter()
for b in re.split(r"\n(?=\[)", t):
    m = re.match(r"\[(\w+)\]: (.*)\n\s+(.*)", b)
    if not m or "warning" in m.group(3) or m.group(1) == "unconnected_items":
        continue
    c[m.group(1)] += 1
    items = re.findall(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)", b)
    print(m.group(1), "|", " ; ".join(f"{i[2][:45]} @({float(i[0]) - 150:.1f},{100 - float(i[1]):.1f})" for i in items))
print(dict(c) or "no DRC errors")
