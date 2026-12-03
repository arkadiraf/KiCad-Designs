import json, math, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/tools')
import fc2_design as D
SUP = {"3V3", "1V8", "3V3_SENS", "FLOW_VREG"}
d = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
edge = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
vals = {r: v for r, (s_, v, f_) in D.parts().items()}
CAPMAP = {"U4": {"C5": "1", "C6": "16", "C7": "8", "C9": "9", "C8": "14", "C10": "16"},
          "U5": {"C15": "4", "C14": "4", "C13": "3", "C11": "2", "C12": "3"},
          "U2": {"C1": "3", "C2": "11"}, "U3": {"C3": "10"}, "U6": {"C16": "1", "C17": "5"}}
COL = {"U4": (230, 120, 0), "U5": (200, 0, 160), "U2": (0, 120, 220), "U3": (0, 160, 160), "U6": (150, 90, 0)}
NAMES = {"U4": "TMF8829 ToF", "U5": "PMW3901 flow", "U2": "BMI088 IMU", "U3": "BMP581 baro", "U6": "TLV70218 LDO"}
sc = 42
xs = [p[0] for p in edge]; ys = [p[1] for p in edge]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
W, H = int((x1 - x0) * sc), int((y1 - y0) * sc)
im = Image.new('RGB', (W, H + 110), 'white')
g = ImageDraw.Draw(im)
T = lambda x, y: ((x1 - x) * sc, (y - y0) * sc + 110)          # mirrored: bottom seen from below
g.polygon([T(*p) for p in edge], fill=(236, 246, 236), outline=(90, 90, 90))
# Pico 2 W footprint on the top, for orientation (its pads)
for r, num, net, a0, b0, a1, b1, onb in d["pads"]:
    if r == "U1":
        (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(200, 200, 200))
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl and r != "U1":
        (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(160, 190, 220))
for n, vx, vy in d["vias"]:
    u, v = T(vx, vy)
    g.ellipse([u - 0.3 * sc, v - 0.3 * sc, u + 0.3 * sc, v + 0.3 * sc], outline=(0, 120, 0) if n == "GND" else ((200, 40, 40) if n in SUP else (140, 140, 140)), width=2)
capref = {c: ic for ic, m in CAPMAP.items() for c in m}
for r, num, net, a0, b0, a1, b1, onb in d["pads"]:
    if r == "U1" or not onb:
        if onb and r != "U1":
            pass
        if r != "U1" and not onb:
            continue
        if r == "U1":
            continue
    if r in COL:
        col = (220, 50, 50) if net in SUP else ((60, 60, 60) if net == "GND" else (160, 160, 160))
    elif r in capref:
        c = COL[capref[r]]
        col = c if net != "GND" else tuple(int(k * 0.55) for k in c)
    else:
        col = (200, 200, 200)
    (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
    g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], fill=col)
pads = [p for p in d["pads"] if p[7]]
legend = []
for ic, m in CAPMAP.items():
    pc = {p[1]: ((p[3] + p[5]) / 2, (p[4] + p[6]) / 2) for p in pads if p[0] == ic}
    for c, pin in m.items():
        cp = {q[2]: q for q in pads if q[0] == c}
        net = [n for n in cp if n != "GND"][0]
        a = cp[net]; ax, ay = (a[3] + a[5]) / 2, (a[4] + a[6]) / 2
        px, py = pc[pin]
        g.line([*T(px, py), *T(ax, ay)], fill=COL[ic], width=4)
        gq = cp["GND"]; gx, gy = (gq[3] + gq[5]) / 2, (gq[4] + gq[6]) / 2
        gv = min((v for v in d["vias"] if v[0] == "GND"), key=lambda v: math.hypot(v[1] - gx, v[2] - gy))
        for j in range(0, 10, 2):
            g.line([*T(gx + (gv[1] - gx) * j / 10, gy + (gv[2] - gy) * j / 10), *T(gx + (gv[1] - gx) * (j + 1) / 10, gy + (gv[2] - gy) * (j + 1) / 10)], fill=(0, 100, 0), width=3)
        bx = d["crt"][c]
        u, v = T((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)
        g.text((u, v), c, fill=(0, 0, 0), font=FB(13), anchor="mm")
        legend.append((ic, f"{c} {vals[c]} -> {ic} pin {pin}: {math.hypot(px - ax, py - ay):.1f} mm"))
    cx = sum(p[0] for p in pc.values()) / len(pc); cy = sum(p[1] for p in pc.values()) / len(pc)
    u, v = T(cx, cy)
    bb = d["crt"][ic]; ut, vt = T((bb[0] + bb[2]) / 2, bb[1])
    g.text((u, v), ic, fill=(255, 255, 255) if ic != "U3" else (0, 0, 0), font=FB(16), anchor="mm")
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl and r not in capref and r not in COL and r[0] in "RLJSU":
        u, v = T((a0 + a1) / 2, (b0 + b1) / 2)
        g.text((u, v), r, fill=(110, 110, 110), font=F(12), anchor="mm")
g.text((12, 8), "FC v02 bottom, seen from below (front = left): decoupling caps per IC, supply pin -> cap (solid), cap GND -> via (dashed)", fill=(0, 0, 0), font=FB(20))
g.text((12, 38), "red pads = IC supply pins, dark = GND pins; circles: green GND via, red 3V3/1V8 via, grey signal via; light outline = Pico 2 W on the top", fill=(60, 60, 60), font=F(15))
xk = 12
for ic in CAPMAP:
    g.rectangle([xk, 66, xk + 20, 84], fill=COL[ic]); g.text((xk + 26, 66), NAMES[ic], fill=(0, 0, 0), font=F(16)); xk += 230
leg = Image.new('RGB', (W, 24 * ((len(legend) + 2) // 3) + 14), 'white')
gl = ImageDraw.Draw(leg)
for i, (ic, t) in enumerate(legend):
    gl.text((12 + (i % 3) * (W // 3), 7 + 24 * (i // 3)), t, fill=COL[ic], font=F(16))
o = Image.new('RGB', (W, im.size[1] + leg.size[1]), 'white'); o.paste(im, (0, 0)); o.paste(leg, (0, im.size[1]))
o.save('/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/docs/placement_vs_datasheet/full_board_decoupling.png'); print(o.size)
