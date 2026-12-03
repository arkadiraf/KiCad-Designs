import json, math, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/tools')
d = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
edge = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
NETCOL = {"3V3_SENS": (0, 90, 230), "1V8": (150, 0, 200), "FLOW_VREG": (230, 120, 0), "3V3": (220, 30, 30)}
NAMES = {"U2": "IMU BMI088", "U3": "BARO BMP581", "U4": "ToF TMF8829", "U5": "FLOW PMW3901", "U6": "LDO 1V8", "L1": "L1 1uH", "SW1": "BOOT SW1"}
CAP3V3 = {"C5": ("U4", "1"), "C6": ("U4", "16"), "C7": ("U4", "8"), "C9": ("U4", "9"), "C10": ("U4", "8"),
          "C12": ("U5", "3"), "C13": ("U5", "3"), "C16": ("U6", "1")}
keep = lambda r: (r[0] in "UCLR" and r != "U1") or r in ("SW1",)
sc = 42
xs = [p[0] for p in edge]; ys = [p[1] for p in edge]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
W, H = int((x1 - x0) * sc), int((y1 - y0) * sc)
im = Image.new('RGB', (W, H + 100), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x1 - x) * sc, (y - y0) * sc + 100)
g.polygon([T(*p) for p in edge], fill=(242, 247, 242), outline=(90, 90, 90))
pads = [p for p in d["pads"] if p[7] and keep(p[0])]
c = lambda p: ((p[3] + p[5]) / 2, (p[4] + p[6]) / 2)
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl and keep(r):
        (u0, v0), (u1, v1) = T(a0, b0), T(a1, b1)
        g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(150, 180, 210))
for p in pads:
    col = NETCOL.get(p[2], (60, 60, 60) if p[2] == "GND" else (200, 200, 200))
    (u0, v0), (u1, v1) = T(p[3], p[4]), T(p[5], p[6])
    g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], fill=col)


def mst(ps):
    done, rest, e = [ps[0]], ps[1:], []
    while rest:
        dd, i, j = min((math.dist(c(q), c(done[k])), i, k) for i, q in enumerate(rest) for k in range(len(done)))
        e.append((done[j], rest[i])); done.append(rest.pop(i))
    return e


for net in ("3V3_SENS", "1V8", "FLOW_VREG"):
    ps = [p for p in pads if p[2] == net]
    for a, b in mst(ps):
        g.line([*T(*c(a)), *T(*c(b))], fill=NETCOL[net], width=5)
for cap, (ic, pin) in CAP3V3.items():
    a = [p for p in pads if p[0] == cap and p[2] == "3V3"][0]
    b = [p for p in pads if p[0] == ic and p[1] == pin][0]
    g.line([*T(*c(a)), *T(*c(b))], fill=NETCOL["3V3"], width=5)
lp = [p for p in pads if p[0] == "L1" and p[2] == "3V3"][0]
v3 = min((v for v in d["vias"] if v[0] == "3V3"), key=lambda v: math.dist((v[1], v[2]), c(lp)))
g.line([*T(*c(lp)), *T(v3[1], v3[2])], fill=NETCOL["3V3"], width=5)
u, v = T(v3[1], v3[2]); g.ellipse([u - 9, v - 9, u + 9, v + 9], outline=NETCOL["3V3"], width=4)
for r, (a0, b0, a1, b1, fl) in d["crt"].items():
    if fl and keep(r):
        u, v = T((a0 + a1) / 2, b0)
        g.text((u, v - 3), NAMES.get(r, r), fill=(0, 0, 0), font=FB(15 if r in NAMES else 13), anchor="md")
g.text((12, 8), "FC v02 bottom, seen from below (front = left): supply connections between the sensors, their capacitors, L1 and the LDO",
       fill=(0, 0, 0), font=FB(20))
x = 12
for net, txt in (("3V3_SENS", "3V3_SENS (L1 out: IMU, baro, C1-C4, C18)"), ("1V8", "1V8 (LDO out: ToF VDDD, flow VDD, C8 C11 C17)"),
                 ("FLOW_VREG", "FLOW_VREG (flow VREG, C14 C15)"), ("3V3", "3V3 cap -> pin (In2 trunk strip; L1 in; pull-ups)")):
    g.rectangle([x, 44, x + 24, 62], fill=NETCOL[net]); g.text((x + 30, 44), txt, fill=(0, 0, 0), font=F(15)); x += len(txt) * 9 + 60
g.text((12, 72), "lines = connections to route (air wires, shortest tree per net); dark pads = GND (to the In1 plane); resistors at the Pico pins they serve",
       fill=(70, 70, 70), font=F(14))
# J1 / J2 board-to-board headers (top side, through-hole: seen here from below) with their pin functions
for r in ("J1", "J2"):
    jp = sorted([p for p in d["pads"] if p[0] == r], key=lambda p: int(p[1]))
    xs_ = [c(p)[0] for p in jp]; ys_ = [c(p)[1] for p in jp]
    (u0, v0), (u1, v1) = T(min(xs_) - 1.0, min(ys_) - 1.0), T(max(xs_) + 1.0, max(ys_) + 1.0)
    g.rectangle([min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)], outline=(60, 60, 60), width=3)
    above = ys_[0] > 100                                    # KiCad y down: J2 (scad -y) lies below the board centre
    for p in jp:
        u, v = T(*c(p))
        col = (0, 120, 0) if p[2] == "GND" else ((220, 30, 30) if p[2] == "VSYS" else (60, 60, 60))
        g.ellipse([u - 0.5 * sc, v - 0.5 * sc, u + 0.5 * sc, v + 0.5 * sc], fill=col)
        name = p[2] or "nc"
        g.text((u, v + (32 if above else -32)), name, fill=col, font=FB(13), anchor="mm")
        g.text((u, v), p[1], fill=(255, 255, 255), font=FB(12), anchor="mm")
    u, v = T((min(xs_) + max(xs_)) / 2, (min(ys_) + max(ys_)) / 2)
    g.text((u, v + (58 if above else -58)), r + " (to frame " + ("J5" if r == "J1" else "J6") + ", top side)",
           fill=(0, 0, 0), font=FB(16), anchor="mm")
im.save('/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/docs/power_connections.png'); print(im.size)
