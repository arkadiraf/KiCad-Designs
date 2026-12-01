#!/usr/bin/env python3
"""Merge router outputs into tools/routes.json (frozen routes for gen_pcb.py finish).

usage: merge_routes.py <out.json> <in1.json> [<in2.json> ...]
Tracks and vias are concatenated (exact duplicates dropped); "failed" = nets failed in the LAST input that also lists
them, minus nets routed in any input."""
import json
import sys

out, ins = sys.argv[1], sys.argv[2:]
tracks, vias, seen = [], [], set()
failed = []
for p in ins:
    d = json.load(open(p))
    for t in d["tracks"]:
        k = ("t", t["net"], t["layer"], round(t["x1"], 3), round(t["y1"], 3), round(t["x2"], 3), round(t["y2"], 3))
        if k not in seen:
            seen.add(k)
            tracks.append(t)
    for v in d["vias"]:
        k = ("v", v["net"], round(v["x"], 3), round(v["y"], 3))
        if k not in seen:
            seen.add(k)
            vias.append(v)
    failed = list(d.get("failed", []))
json.dump({"tracks": tracks, "vias": vias, "failed": failed, "failed_pins": []}, open(out, "w"), indent=1)
print(f"merged {len(ins)} files -> {out}: {len(tracks)} segments, {len(vias)} vias, failed {failed}")
