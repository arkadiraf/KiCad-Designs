#!/usr/bin/env python3
"""Compare a KiCad netlist export with frame_design.build_nets(). usage: check_netlist.py <.net>"""
import re
import sys
from sch_design import build_nets


def parse(path):
    txt = open(path).read()
    nets = {}
    for m in re.finditer(r'\(net\s+\(code\s+"\d+"\)\s+\(name\s+"([^"]*)"\)(.*?)(?=\(net\s+\(code|\Z)', txt, re.S):
        nodes = re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', m.group(2))
        nets[m.group(1).lstrip("/")] = sorted(n for n in nodes if not n[0].startswith("#"))
    return nets


got = parse(sys.argv[1])
got_sets = {frozenset(v) for v in got.values() if v}
ok = True
for net, conns in build_nets().items():
    if frozenset(conns) not in got_sets:
        ok = False
        print("MISMATCH", net, sorted(conns))
print("NETLIST OK" if ok else "NETLIST ERRORS")
sys.exit(0 if ok else 1)
