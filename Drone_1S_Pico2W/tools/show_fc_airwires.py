"""FC v01 air wires (minimum spanning tree per net, pad to pad, every track ignored), top view (front = right), to
help pick part rotations. GND is left out (it drops to the planes). Bottom parts solid outline, top parts dashed.
Input: build dump /opt/kicad10/rootfs/work/out/fc1_air.json (tmp/fc1air.py on the `gen_pcb.py fc geom` board)."""
import colorsys, json, math, os
from PIL import Image, ImageDraw, ImageFont
d = json.load(open('/opt/kicad10/rootfs/work/out/fc1_air.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
sc = 40
X0, X1, Y0, Y1 = -29, 29, -22, 22
W, H = int((X1 - X0) * sc) + 640, int((Y1 - Y0) * sc) + 140
im = Image.new('RGB', (W, H), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x - X0) * sc + 20, (Y1 - y) * sc + 110)
g.text((20, 20), "FC v01 air wires (shortest tree per net, tracks ignored), top view, front = right", fill=(0, 0, 0), font=FB(32))
g.text((20, 64), "GND omitted (planes). Solid boxes: bottom parts; dashed: top. Lines: net connections to route.", fill=(90, 90, 90), font=F(24))
nets = {}
for r, n, net, x0, y0, x1, y1, side in d["pads"]:
    if net and net != "GND":
        nets.setdefault(net, []).append(((x0 + x1) / 2, (y0 + y1) / 2, r))
names = sorted(nets)
col = {n: tuple(int(255 * c) for c in colorsys.hsv_to_rgb((i * 0.61803) % 1, 0.85, 0.85)) for i, n in enumerate(names)}
col["3V3"] = (215, 30, 30); col["VSYS"] = (180, 0, 0); col["3V3_SENS"] = (240, 110, 110)


def dashed_rect(box, c):
    (u0, v0), (u1, v1) = T(box[0], box[3]), T(box[2], box[1])
    for a, b in (((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1)), ((u0, v1), (u0, v0))):
        L = math.dist(a, b); n = max(1, int(L / 14))
        for i in range(0, n, 2):
            t0, t1 = i / n, min(1, (i + 1) / n)
            g.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0), (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], fill=c, width=2)


for ref, x0, y0, x1, y1, side, val in d["fp"]:
    if ref.startswith("H"):
        continue
    if side == "B":
        (u0, v0), (u1, v1) = T(x0, y1), T(x1, y0)
        g.rectangle([u0, v0, u1, v1], outline=(70, 110, 170), width=2)
        g.text(((u0 + u1) / 2, v0 - 2), ref, fill=(70, 110, 170), font=FB(16), anchor="mb")
    else:
        dashed_rect((x0, y0, x1, y1), (160, 160, 160))
for r, n, net, x0, y0, x1, y1, side in d["pads"]:
    (u0, v0), (u1, v1) = T(x0, y1), T(x1, y0)
    c = col.get(net, (60, 60, 60) if net == "GND" else (205, 205, 205))
    g.rectangle([u0, v0, u1, v1], fill=c if side != "F" else None, outline=c, width=2)
total = 0
for net, ps in nets.items():
    done, rest = [ps[0]], ps[1:]
    while rest:
        dd, i, j = min((math.dist(q[:2], done[k][:2]), i, k) for i, q in enumerate(rest) for k in range(len(done)))
        a, b = done[j], rest.pop(i); done.append(b); total += dd
        g.line([T(*a[:2]), T(*b[:2])], fill=col[net], width=4)
g.text((20, H - 30), f"total {total:.0f} mm", fill=(0, 0, 0), font=FB(22))
tx, ty = int((X1 - X0) * sc) + 50, 110
g.text((tx, ty), "Nets", fill=(0, 0, 0), font=FB(26)); ty += 36
for n in sorted(names, key=lambda n: -sum(1 for _ in nets[n])):
    if len(nets[n]) < 2:
        continue
    g.rectangle([tx, ty + 5, tx + 30, ty + 15], fill=col[n]); g.text((tx + 40, ty), f"{n} ({len(nets[n])})", fill=(0, 0, 0), font=F(20)); ty += 26
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "FC", "docs", "routing", "fc1_airwires.png")
im.save(out); print(out, im.size, round(total))
