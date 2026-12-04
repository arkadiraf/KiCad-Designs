"""Board-to-board pinout picture (FC J1 / J2 <-> frame J5 / J6, frame J7 to the Pi Zero), FC top view, front = right.
Pin positions from the FC v02 board (pin k at x = 9 - 2 (k - 1), J1 at y +15, J2 at y -15); nets from design.py."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from design import B2B_J1, B2B_J2                                   # noqa: E402
edge = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
GP_V01 = {"DSHOT1": "GP16 (R3)", "DSHOT2": "GP15 (R4)", "DSHOT3": "GP2 (R5)", "DSHOT4": "GP27 (R6)", "BOOST_EN": "GP18",
          "CHG_PG": "GP13", "VSYS": "VSYS", "ON1": "GP17", "ON2": "GP14", "ON3": "GP9", "ON4": "GP22",
          "PI_INT": "GP19 (R8 1k)", "UART0_TX": "GP0", "UART0_RX": "GP1", "GND": ""}
FRAME = {"DSHOT1": "ESC1 S", "DSHOT2": "ESC2 S", "DSHOT3": "ESC3 S", "DSHOT4": "ESC4 S", "BOOST_EN": "5V1 boost EN",
         "CHG_PG": "charger /PG", "VSYS": "logic switch", "ON1": "motor 1 switch", "ON2": "motor 2 switch",
         "ON3": "motor 3 switch", "ON4": "motor 4 switch", "PI_INT": "J7.4", "UART0_TX": "J7.3", "UART0_RX": "J7.2", "GND": ""}
COL = {"GND": (40, 40, 40), "VSYS": (215, 30, 30), "DSHOT": (230, 120, 0), "ON": (0, 140, 70), "UART": (30, 90, 220),
       "PI_INT": (150, 40, 190), "OTHER": (0, 150, 170)}


def col(n):
    if not n:
        return (200, 200, 200)
    for k in ("GND", "VSYS", "DSHOT", "PI_INT"):
        if n.startswith(k):
            return COL[k]
    return COL["ON"] if n.startswith("ON") else COL["UART"] if n.startswith("UART") else COL["OTHER"]


sc = 40
xs = [p[0] - 150 for p in edge]; ys = [100 - p[1] for p in edge]
x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 13, max(ys) + 13
W = int((x1 - x0) * sc) + 900; H = int((y1 - y0) * sc) + 120
im = Image.new('RGB', (W, H), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x - x0) * sc, (y1 - y) * sc + 110)                   # top view, front (+x) right
g.polygon([T(x, y) for x, y in zip(xs, ys)], fill=(238, 246, 238), outline=(90, 90, 90))
u0, v0 = T(-25.5, 10.5); u1, v1 = T(25.5, -10.5)
g.rectangle([u0, v0, u1, v1], outline=(120, 160, 120), width=3)
g.text(((u0 + u1) / 2, (v0 + v1) / 2), "Pico 2 W (FC top)", fill=(90, 130, 90), font=FB(34), anchor="mm")
g.text(T(20, 0), "FRONT >", fill=(120, 120, 120), font=FB(30), anchor="mm")
for ref, frame, sig, sy in (("J1", "J5", B2B_J1, 1), ("J2", "J6", B2B_J2, -1)):
    for k, n in enumerate(sig, 1):
        x = 9 - 2 * (k - 1)
        u, v = T(x, 15 * sy)
        r = 0.8 * sc
        c = col(n)
        (g.rectangle if k == 1 else g.ellipse)([u - r, v - r, u + r, v + r], fill=c)
        g.text((u, v), str(k), fill="white", font=FB(26), anchor="mm")
        # net label outward (away from the board centre), rotated text via a small image
        n = n or "nc"
        lab = n
        txt = Image.new('RGBA', (360, 44), (255, 255, 255, 0)); tg = ImageDraw.Draw(txt)
        tg.text((0, 4), lab, fill=c, font=FB(30))
        if sy > 0:                                   # above J1: reads upward, text ends next to the pin
            txt = txt.rotate(90, expand=True)
            im.paste(txt, (int(u - 22), int(v - r - 8 - 360)), txt)
        else:                                        # below J2: reads downward, text starts next to the pin
            txt = txt.rotate(-90, expand=True)
            im.paste(txt, (int(u - 22), int(v + r + 8)), txt)
    u, v = T(-12.5, 15 * sy)
    g.text((u, v), f"FC {ref}\n<-> frame {frame}", fill=(0, 0, 0), font=FB(30), anchor="rm", align="right")
# side table: pin, net, FC v01 GPIO, frame side
tx = int((x1 - x0) * sc) + 40
ty = 120
g.text((tx, 40), "Board-to-board headers (FC top view, front right)", fill=(0, 0, 0), font=FB(30))
for ref, frame, sig in (("J1", "J5", B2B_J1), ("J2", "J6", B2B_J2)):
    g.text((tx, ty), f"FC {ref} <-> frame {frame}       FC v01 GPIO      frame", fill=(0, 0, 0), font=FB(24)); ty += 36
    for k, n in enumerate(sig, 1):
        n = n or "nc (spare)"
        g.rectangle([tx, ty + 4, tx + 22, ty + 26], fill=col(n) if not n.startswith("nc") else (200, 200, 200))
        g.text((tx + 32, ty), f"{k:>2}  {n}", fill=col(n), font=FB(24))
        g.text((tx + 330, ty), GP_V01.get(n, ""), fill=(60, 60, 60), font=F(24))
        g.text((tx + 560, ty), FRAME.get(n, ""), fill=(60, 60, 60), font=F(24))
        ty += 32
    ty += 22
g.text((tx, ty), "Frame J7 (JST-SH 4) to the Pi Zero header", fill=(0, 0, 0), font=FB(24)); ty += 36
for k, n, pi in ((1, "GND", "GND"), (2, "UART0_RX", "Pi GPIO14 TXD"), (3, "UART0_TX", "Pi GPIO15 RXD"),
                 (4, "PI_INT", "Pi GPIO (pulls low)")):
    g.rectangle([tx, ty + 4, tx + 22, ty + 26], fill=col(n))
    g.text((tx + 32, ty), f"{k:>2}  {n}", fill=col(n), font=FB(24))
    g.text((tx + 330, ty), pi, fill=(60, 60, 60), font=F(24))
    ty += 32
ty += 16
g.text((tx, ty), "FC v02: J1.6 / 7 / 8 GPIOs to assign (sensor step)", fill=(150, 40, 190), font=F(22))
out = os.path.join(os.path.dirname(HERE), "docs", "b2b_pinout.png")
im.save(out)
print(out, im.size)
