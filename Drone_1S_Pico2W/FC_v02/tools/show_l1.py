import json, math
from PIL import Image, ImageDraw, ImageFont
d = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
edge = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
sc = 42
xs = [p[0] for p in edge]; ys = [p[1] for p in edge]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
W, H = int((x1 - x0) * sc), int((y1 - y0) * sc)
im = Image.new('RGB', (W, H + 90), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x1 - x) * sc, (y - y0) * sc + 90)
g.polygon([T(*p) for p in edge], fill=(240, 246, 240), outline=(90, 90, 90))
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl:
        (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(170, 195, 220))
        g.text(((u0 + u1) / 2, min(v0, v1) - 2), r, fill=(110, 110, 110), font=F(13), anchor="md")
C3V3, CS = (220, 40, 40), (0, 90, 230)
pads = [p for p in d["pads"] if p[7]]
for r, num, net, a0, b0, a1, b1, onb in pads:
    col = CS if net == "3V3_SENS" else (C3V3 if (net == "3V3" and r == "L1") else (205, 205, 205))
    (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
    g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], fill=col)
for t in d.get("tracks", []):
    if t[0] == "3V3_SENS":
        g.line([*T(t[1], t[2]), *T(t[3], t[4])], fill=CS, width=max(2, int(t[5] * sc)))
for n, vx, vy in d["vias"]:
    if n == "3V3_SENS":
        u, v = T(vx, vy); g.ellipse([u - 0.3 * sc, v - 0.3 * sc, u + 0.3 * sc, v + 0.3 * sc], outline=CS, width=4)
c = lambda p: ((p[3] + p[5]) / 2, (p[4] + p[6]) / 2)
L1 = {p[2]: p for p in pads if p[0] == "L1"}
src = c(L1["3V3_SENS"])
targets = [p for p in pads if p[2] == "3V3_SENS" and p[0] != "L1"]
# air wires from L1's 3V3_SENS pad: one per part (nearest pad of each)
parts = {}
for p in targets:
    parts.setdefault(p[0], []).append(p)
for r, ps in parts.items():
    p = min(ps, key=lambda q: math.dist(c(q), src))
    a, b = T(*src), T(*c(p))
    for k in range(0, 20, 2):
        g.line([a[0] + (b[0] - a[0]) * k / 20, a[1] + (b[1] - a[1]) * k / 20, a[0] + (b[0] - a[0]) * (k + 1) / 20, a[1] + (b[1] - a[1]) * (k + 1) / 20], fill=CS, width=3)
    lab = {"U2": "IMU VDD / VDDIO", "U3": "BMP581 VDD / VDDIO / SDO / CSB", "C1": "C1 (IMU VDD)", "C2": "C2 (IMU VDDIO)", "C3": "C3 (baro)", "C4": "C4 bulk"}.get(r, r)
    g.text((b[0], b[1] + 14), lab, fill=CS, font=FB(15), anchor="mt")
# L1 3V3 side: its plane via
v3 = min((v for v in d["vias"] if v[0] == "3V3"), key=lambda v: math.dist((v[1], v[2]), c(L1["3V3"])))
a, b = T(*c(L1["3V3"])), T(v3[1], v3[2])
g.line([*a, *b], fill=C3V3, width=4); g.ellipse([b[0] - 0.3 * sc, b[1] - 0.3 * sc, b[0] + 0.3 * sc, b[1] + 0.3 * sc], outline=C3V3, width=4)
u, v = T(*c(L1["3V3"]))
g.text((u + 40, v - 30), "L1 pad: 3V3 (via to the In2 3V3 plane)", fill=C3V3, font=FB(15))
u, v = T(*src)
g.text((u + 40, v + 4), "L1 pad: 3V3_SENS", fill=CS, font=FB(15))
g.text((12, 8), "FC v02 bottom (seen from below, front = left): L1 = 1 uH filter 3V3 -> 3V3_SENS", fill=(0, 0, 0), font=FB(20))
g.text((12, 38), "red: L1's 3V3 pad and its plane via;  blue: every 3V3_SENS pad, the hand escapes (solid) and air wires from L1 (dashed)", fill=(60, 60, 60), font=F(15))
im.save('/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/docs/L1_connections.png'); print(im.size, sorted(parts))
