import json, math, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/home/user/KiCad-Designs/Drone_1S_Pico2W/FC_v02/tools')
import fc2_design as D
S = '/tmp/claude-0/-home-user-KiCad-Designs/5515876f-8fd9-54d6-ae70-0f49d476d1a7/scratchpad/'
d = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
vals = {r: v for r, (s_, v, f_) in D.parts().items()}
SUP = {"3V3", "1V8", "3V3_SENS", "FLOW_VREG"}
CAPMAP = {"U4": {"C5": "1", "C6": "16", "C7": "8", "C9": "9", "C8": "14", "C10": "16"},
          "U5": {"C15": "4", "C14": "4", "C13": "3", "C11": "2", "C12": "3"},
          "U2": {"C1": "3", "C2": "11"}, "U3": {"C3": "10"}, "U6": {"C16": "1", "C17": "5"}}
ORIENT = {"U4": ("1", "8", "16"), "U6": ("1", "3", "5")}     # want: first top-left, second below it, third right of it
NAME = {"U4": {"1": "VDDC", "8": "VDD", "16": "VDDV", "14": "VDDD", "9": "VIO", "10": "SCL=VIO"},
        "U5": {"2": "VDD", "3": "VDDIO", "4": "VREG"},
        "U2": {"3": "VDD", "11": "VDDIO"}, "U3": {"10": "VDD", "1": "VDDIO", "5": "SDO", "6": "CSB"},
        "U6": {"1": "IN", "3": "EN", "5": "OUT"}}


def panel(ic, half, title, sc=55):
    pads = [p for p in d["pads"] if p[7]]
    mine = [p for p in pads if p[0] == ic]
    cx = sum((p[3] + p[5]) / 2 for p in mine) / len(mine)
    cy = sum((p[4] + p[6]) / 2 for p in mine) / len(mine)
    pc = {p[1]: ((p[3] + p[5]) / 2, (p[4] + p[6]) / 2) for p in mine}

    def rot(k, u, v):
        for _ in range(k):
            u, v = -v, u
        return u, v
    k = 0
    if ic in ORIENT:
        a, b_, c_ = ORIENT[ic]
        for k in range(4):
            A = rot(k, cx - pc[a][0], pc[a][1] - cy); B = rot(k, cx - pc[b_][0], pc[b_][1] - cy); C = rot(k, cx - pc[c_][0], pc[c_][1] - cy)
            if B[1] > A[1] + 0.3 and C[0] > A[0] + 0.3:
                break
    W, H = int(2 * half[0] * sc), int(2 * half[1] * sc)
    if k % 2:
        W, H = H, W
    im = Image.new('RGB', (W, H + 70), 'white')
    g = ImageDraw.Draw(im)

    def T(x, y):                                  # mirrored (seen from below = part top view), then turned k * 90
        u, v = rot(k, cx - x, y - cy)
        return u * sc + W / 2, v * sc + H / 2 + 70

    def box(x0, y0, x1, y1, **kw):
        (a1, b1), (a2, b2) = T(x0, y0), T(x1, y1)
        g.rectangle([min(a1, a2), min(b1, b2), max(a1, a2), max(b1, b2)], **kw)
    for r, (x0, y0, x1, y1, fl) in d["crt"].items():
        if fl:
            box(x0, y0, x1, y1, outline=(170, 200, 230))
    caps = list(CAPMAP[ic])
    for n, vx, vy in d["vias"]:
        col = (0, 120, 0) if n == "GND" else ((200, 40, 40) if n in SUP else (130, 130, 130))
        u, v = T(vx, vy)
        g.ellipse([u - 0.3 * sc, v - 0.3 * sc, u + 0.3 * sc, v + 0.3 * sc], outline=col, width=2)
    for r, num, net, x0, y0, x1, y1, b in pads:
        if r == ic:
            col = (220, 60, 60) if net in SUP else ((60, 60, 60) if net == "GND" else (150, 150, 150))
        elif r in caps:
            col = (255, 150, 0) if net != "GND" else (120, 80, 0)
        else:
            col = (210, 210, 210)
        box(x0, y0, x1, y1, fill=col)
    for num, (x, y) in pc.items():
        if num in NAME.get(ic, {}):
            u, v = T(x, y)
            g.text((u, v), num, fill=(255, 255, 255), font=F(11), anchor="mm")
    lines = []
    for c in caps:
        cp = {q[2]: q for q in pads if q[0] == c}
        net = [n for n in cp if n != "GND"][0]
        a = cp[net]
        ax, ay = (a[3] + a[5]) / 2, (a[4] + a[6]) / 2
        px, py = pc[CAPMAP[ic][c]]
        L = math.hypot(px - ax, py - ay)
        g.line([*T(px, py), *T(ax, ay)], fill=(0, 170, 60), width=5)
        gq = cp["GND"]
        gx, gy = (gq[3] + gq[5]) / 2, (gq[4] + gq[6]) / 2
        gv = min((v for v in d["vias"] if v[0] == "GND"), key=lambda v: math.hypot(v[1] - gx, v[2] - gy))
        for j in range(0, 10, 2):
            g.line([*T(gx + (gv[1] - gx) * j / 10, gy + (gv[2] - gy) * j / 10),
                    *T(gx + (gv[1] - gx) * (j + 1) / 10, gy + (gv[2] - gy) * (j + 1) / 10)], fill=(0, 110, 0), width=4)
        bx = d["crt"][c]
        u, v = T((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)
        g.text((min(max(u, 40), W - 40), min(max(v, 90), H + 60)), c, fill=(0, 0, 0), font=FB(16), anchor="mm")
        lines.append(f"{c} {vals[c]} -> {NAME.get(ic, {}).get(CAPMAP[ic][c], '')} pin {CAPMAP[ic][c]}: {L:.1f} mm")
    u, v = T(cx, cy)
    g.text((u, v), ic, fill=(0, 0, 0), font=FB(22), anchor="mm")
    g.text((10, 6), title + " - our placement", fill=(0, 0, 0), font=FB(20))
    g.text((10, 32), "seen from below (= the part's top view), turned like the datasheet figure", fill=(60, 60, 60), font=F(13))
    g.text((10, 50), "orange = decoupling cap (dark = its GND pad), green = pin -> cap, dashed = cap GND -> via", fill=(60, 60, 60), font=F(13))
    leg = Image.new('RGB', (W, 22 * len(lines) + 10), 'white')
    gl = ImageDraw.Draw(leg)
    for i, t in enumerate(lines):
        gl.text((10, 5 + 22 * i), t, fill=(150, 70, 0), font=F(15))
    o = Image.new('RGB', (W, im.size[1] + leg.size[1]), 'white')
    o.paste(im, (0, 0)); o.paste(leg, (0, im.size[1]))
    return o


def ds(path, box, dpi_note):
    im = Image.open(path).convert('RGB').crop(box)
    return im


def combo(left, right, caption, out):
    h = max(left.size[1], right.size[1])
    sc = h / left.size[1]
    left = left.resize((int(left.size[0] * sc), h))
    o = Image.new('RGB', (left.size[0] + right.size[0] + 30, h + 50), 'white')
    o.paste(left, (0, 50)); o.paste(right, (left.size[0] + 30, 50 + (h - right.size[1]) // 2))
    ImageDraw.Draw(o).text((10, 10), caption, fill=(0, 0, 0), font=FB(24))
    return o


import subprocess
M = '/home/user/KiCad-Designs/Drone_1S_Pico2W/Materials/'
DS = S + 'ds/'
subprocess.run(['pdftoppm', '-r', '150', '-png', '-f', '92', '-l', '92', '-singlefile', M + 'TMF8829_amsOSRAM_datasheet_DS001140_v2-00.pdf', DS + 'tmf92'])
subprocess.run(['pdftoppm', '-r', '150', '-png', '-f', '10', '-l', '10', '-singlefile', M + 'PMW3901MB-TXQT_PixArt_datasheet.pdf', DS + 'pmw10'])
rows = [
    ("U4", (8.5, 6.0), "TMF8829 ToF", ds(DS + 'tmf92.png', (191, 389, 1160, 985), 150),
     "TMF8829: datasheet DS001140 Fig. 25 PCB layout (top view)"),
    ("U5", (9.5, 8.0), "PMW3901 flow", ds(DS + 'pmw10.png', (80, 320, 720, 690), 150),
     "PMW3901: datasheet Fig. 8 reference schematic ('caps as close as possible to VDD, VDDIO, VREG')"),
    ("U2", (5.0, 7.5), "BMI088 IMU", ds(DS + 'bmi-53.png', (95, 195, 720, 470), 100),
     "BMI088: datasheet Fig. 8 SPI connection (100 nF on VDD and VDDIO)"),
    ("U3", (5.0, 5.0), "BMP581 barometer", ds(DS + 'bmp581i2c-48.png', (230, 125, 600, 395), 100),
     "BMP581: datasheet Fig. 26 I2C connection (100 nF on VDDIO and VDD)"),
    ("U6", (6.0, 4.0), "TLV70218 1.8 V LDO", ds(DS + 'tlv-16.png', (300, 222, 548, 420), 100),
     "TLV702: datasheet Fig. 28 layout example DBV (CIN at IN / GND, COUT at OUT)"),
]
outs = []
for ic, half, title, left, cap in rows:
    o = combo(left, panel(ic, half, title), cap, None)
    o.save(S + f'cmp_{ic}.png')
    outs.append(S + f'cmp_{ic}.png')
print(outs)
