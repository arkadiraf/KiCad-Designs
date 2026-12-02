"""Escape vias (routing step 5, user 2 Dec): for each blocked pin, the shortest top-layer stub from the pad to the
nearest spot where a via clears every layer and lies outside every part envelope (router.Board clearance maps).
Writes ../build/tb_escapes.json (router routes format); the router continues from the vias.
usage: python3 escape.py NET:REF:PIN [...]   (geometry: ../build/tb_geometry.json)"""
import json, os, sys
import numpy as np
import router as R

geom = json.load(open(os.path.join(R.BUILD, "tb_geometry.json")))
R.G = geom.get("grid", R.G); R.DIAG = geom.get("diag", R.DIAG); R.WIDTH.update(geom.get("widths", {}))
b = R.Board(geom)
b.reset()
out_t, out_v = [], []
for spec in sys.argv[1:]:
    net, ref, pin = spec.split(":")
    cells = [m for layers, m in b.pad_cells.get((ref, pin), []) if "F" in layers]
    if not cells:
        print(f"{spec}: pad not found"); continue
    pad = cells[0]
    free, via_ok = b.free_maps(net, "signal")
    jj, ii = np.nonzero(pad)
    cx, cy = b.X[jj, ii].mean(), b.Y[jj, ii].mean()
    near = (b.X - cx) ** 2 + (b.Y - cy) ** 2 <= 4.0 ** 2
    tgt = {"B": via_ok & free["B"] & free["I"] & near}
    path = b.astar(free, via_ok, {"F": pad}, tgt, margin=4.0, via_cost=0.5)
    if not path:
        print(f"{spec}: no escape found"); continue
    n0t, n0v = len(b.tracks), len(b.vias)
    tree = {l: np.zeros((b.ny, b.nx), bool) for l in R.LAYERS}
    b.commit(net, "signal", path, tree)
    new_v = b.vias[n0v:]
    print(f"{spec}: via at {[(v['x'], v['y']) for v in new_v]}, stub {len(b.tracks) - n0t} segment(s)")
json.dump({"tracks": b.tracks, "vias": b.vias, "failed": [], "failed_pins": []},
          open(os.path.join(R.BUILD, "tb_escapes.json"), "w"), indent=0)
