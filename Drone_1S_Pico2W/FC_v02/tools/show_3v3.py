"""3V3 trunk view (bottom view, as show_power.py): In2 3V3 strip, B / F 3V3 drops, vias, the parts they feed."""
import json, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/tools')
d = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
edge = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
import ast, re
src = open('/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/tools/gen_fc2.py').read()
STRIP = ast.literal_eval(re.search(r"V3_STRIP = (\[.*?\])\n", src, re.S).group(1))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
NAMES = {"U2": "IMU", "U3": "BARO", "U4": "ToF", "U5": "FLOW", "U6": "LDO", "L1": "L1", "SW1": "SW1"}
sc = 42
xs = [p[0] for p in edge]; ys = [p[1] for p in edge]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
W, H = int((x1 - x0) * sc), int((y1 - y0) * sc)
im = Image.new('RGB', (W, H + 100), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x1 - x) * sc, (y - y0) * sc + 100)          # bottom view (mirrored)
g.polygon([T(*p) for p in edge], fill=(242, 247, 242), outline=(90, 90, 90))
g.polygon([T(150 + x, 100 - y) for x, y in STRIP], fill=(255, 205, 160), outline=(220, 110, 40))
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl and r[0] in "UCLR" and r != "U1" or r == "SW1":
        (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(150, 170, 200))
        if r in NAMES or r[0] in "CLR":
            t = NAMES.get(r, r); f = FB(22) if r in NAMES and r[0] == "U" else F(15)
            cx, cy = (u0 + u1) / 2, (v0 + v1) / 2
            g.text((cx, cy), t, fill=(40, 40, 120), font=f, anchor="mm")
for p in d["pads"]:
    if p[2] == "3V3" and (p[7] or p[0] == "U1") and not p[0].startswith("R"):
        (u0, v0), (u1, v1) = T(p[3], p[4]), T(p[5], p[6])
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], fill=(220, 30, 30))
for n, xa, ya, xb, yb, w, lay in d.get("tracks", []):
    if n == "3V3":
        g.line([T(xa, ya), T(xb, yb)], fill=(200, 0, 0) if lay == "B.Cu" else (0, 140, 0), width=max(3, int(w * sc)))
for n, x, y in d["vias"]:
    u, v = T(x, y)
    col = (200, 0, 0) if n == "3V3" else (170, 170, 170)
    g.ellipse([u - 0.3 * sc, v - 0.3 * sc, u + 0.3 * sc, v + 0.3 * sc], fill=col, outline=(60, 60, 60))
g.text((20, 15), "3V3 trunk: In2 copper strip 2.0-2.4 mm (orange), drops 0.3 mm on B (red) / F (green), 3V3 vias (red dots)",
       fill=(0, 0, 0), font=FB(26))
g.text((20, 55), "Bottom view (front = left).  Grey dots: other vias (the strip clears round them, >= 0.9 mm copper stays)",
       fill=(60, 60, 60), font=F(22))
im.save('/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/docs/3v3_trunk.png')
print(im.size)
