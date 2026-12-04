"""Pi Zero 2 W 40-pin header vs the frame's J7 (Pi UART link) and the FC J2 / frame J6 pins. Pi header seen from the
top, pin 1 at the SD-card end (rear, left), even pins on the board edge (as mounted on the frame)."""
import os
from PIL import Image, ImageDraw, ImageFont
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
PI = {1: "3V3", 2: "5V", 3: "GPIO2 SDA", 4: "5V", 5: "GPIO3 SCL", 6: "GND", 7: "GPIO4", 8: "GPIO14 TXD", 9: "GND",
      10: "GPIO15 RXD", 11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND", 15: "GPIO22", 16: "GPIO23", 17: "3V3",
      18: "GPIO24", 19: "GPIO10 MOSI", 20: "GND", 21: "GPIO9 MISO", 22: "GPIO25", 23: "GPIO11 SCLK", 24: "GPIO8 CE0",
      25: "GND", 26: "GPIO7 CE1", 27: "ID_SD", 28: "ID_SC", 29: "GPIO5", 30: "GND", 31: "GPIO6", 32: "GPIO12",
      33: "GPIO13", 34: "GND", 35: "GPIO19", 36: "GPIO16", 37: "GPIO26", 38: "GPIO20", 39: "GND", 40: "GPIO21"}
C = {"GND": (40, 40, 40), "RX": (30, 90, 220), "TX": (0, 150, 220), "INT": (150, 40, 190), "PWR": (215, 30, 30),
     "IO": (170, 170, 170)}
LINK = {6: "GND", 8: "RX", 10: "TX", 12: "INT"}           # Pi pin -> J7 signal (J7.1 GND, .2 RX, .3 TX, .4 INT)
W, H = 3000, 1800
im = Image.new('RGB', (W, H), 'white'); g = ImageDraw.Draw(im)
g.text((60, 40), "Pi Zero 2 W header  <->  frame J7 (Pi UART)  <->  frame J6 / FC J2", fill=(0, 0, 0), font=FB(44))
g.text((60, 105), "Pi header seen from above, pin 1 at the SD-card end (rear); even pins on the board edge. "
       "Signal names from the Pico side.", fill=(80, 80, 80), font=F(28))
# --- Pi header ---
px0, py_even, py_odd, pitch = 200, 470, 570, 64
g.rounded_rectangle([px0 - 70, 370, px0 + 19 * pitch + 70, 670], 20, outline=(0, 120, 60), width=4, fill=(240, 250, 242))
g.text((px0 + 19 * pitch + 100, 440), "Raspberry Pi Zero 2 W\n40-pin header\n(board edge above)", fill=(0, 120, 60), font=FB(30))
pos = {}
for k in range(1, 41):
    col = (k - 1) // 2
    x = px0 + col * pitch
    y = py_odd if k % 2 else py_even
    pos[k] = (x, y)
    name = PI[k]
    c = C[LINK[k]] if k in LINK else (C["GND"] if name == "GND" else C["PWR"] if name in ("3V3", "5V") else C["IO"])
    r = 24
    (g.rectangle if k == 1 else g.ellipse)([x - r, y - r, x + r, y + r], fill=c, outline=(0, 0, 0) if k in LINK else None,
                                           width=3)
    g.text((x, y), str(k), fill="white", font=FB(20), anchor="mm")
    if k in LINK or k <= 12:
        txt = Image.new('RGBA', (300, 34), (255, 255, 255, 0)); tg = ImageDraw.Draw(txt)
        tg.text((0, 2), name, fill=c if k in LINK else (110, 110, 110), font=FB(24) if k in LINK else F(22))
        if k % 2 == 0:
            t = txt.rotate(90, expand=True); im.paste(t, (int(x - 17), int(y - r - 8 - 300)), t)
        else:
            t = txt.rotate(-90, expand=True); im.paste(t, (int(x - 17), int(y + r + 8)), t)
g.text((px0 + 7 * pitch, 700), "... pins 13-40 not used by the link", fill=(130, 130, 130), font=F(24))
# --- J7 ---
jx0, jy = 1700, 1080
g.rounded_rectangle([jx0 - 60, jy - 70, jx0 + 3 * 110 + 60, jy + 70], 14, outline=(0, 0, 0), width=4, fill=(250, 250, 250))
g.text((jx0 - 60, jy - 125), "Frame J7  JST-SH 4 (BM04B-SRSS-TB, top entry), next to J8 Pi 5V1", fill=(0, 0, 0), font=FB(28))
J7 = [(1, "GND", "GND"), (2, "UART0_RX", "RX"), (3, "UART0_TX", "TX"), (4, "PI_INT", "INT")]
jpos = {}
for i, (n, net, k) in enumerate(J7):
    x = jx0 + i * 110
    jpos[k] = (x, jy)
    g.rectangle([x - 26, jy - 26, x + 26, jy + 26], fill=C[k])
    g.text((x, jy), str(n), fill="white", font=FB(24), anchor="mm")
    g.text((x, jy + 50), k, fill=C[k], font=FB(24), anchor="mt")
# --- wires Pi <-> J7 (the cable) ---
pi_of = {v: k for k, v in LINK.items()}
for k, (x, y) in jpos.items():
    p = pi_of[k]
    sx, sy = pos[p]
    sy2 = sy + 24 if p % 2 else sy - 24
    mid = 830 + list(jpos).index(k) * 28
    pts = [(sx, sy2), (sx, sy2 + 10 if p % 2 else sy2 - 10)]
    if p % 2 == 0:                                       # even pin (edge row): leave upward then around
        pts = [(sx, sy - 24), (sx, 330 - list(jpos).index(k) * 14), (px0 - 110 - list(jpos).index(k) * 14,
               330 - list(jpos).index(k) * 14), (px0 - 110 - list(jpos).index(k) * 14, mid), (x, mid), (x, y - 26)]
    else:
        pts = [(sx, sy + 24), (sx, mid), (x, mid), (x, y - 26)]
    g.line(pts, fill=C[k], width=7, joint="curve")
g.text((px0 - 60, 760), "cable (crimped JST-SH 4 -> 2.54 mm Dupont / header), 3.3 V logic on both ends",
       fill=(90, 90, 90), font=F(26))
# --- J6 / FC J2 ---
fx0, fy = 1700, 1500
g.rounded_rectangle([fx0 - 60, fy - 60, fx0 + 9 * 90 + 60, fy + 60], 14, outline=(0, 0, 0), width=4, fill=(250, 250, 250))
g.text((fx0 - 60, fy - 110), "Frame J6 = FC J2 (pins 1-10; pin 1 at the front)", fill=(0, 0, 0), font=FB(28))
J2 = ["ON1", "ON2", "ON3", "GND", "GND", "ON4", "PI_INT", "GND", "UART0_TX", "UART0_RX"]
kmap = {"PI_INT": "INT", "UART0_TX": "TX", "UART0_RX": "RX"}
for i, net in enumerate(J2):
    x = fx0 + (9 - i) * 90                                # pin 1 right (front), as on the board
    c = C[kmap[net]] if net in kmap else (C["GND"] if net == "GND" else (120, 180, 140))
    g.ellipse([x - 26, fy - 26, x + 26, fy + 26], fill=c)
    g.text((x, fy), str(i + 1), fill="white", font=FB(22), anchor="mm")
    g.text((x, fy + 40), net.replace("UART0_", ""), fill=c, font=FB(20), anchor="mt")
    if net in kmap:
        jx, jy2 = jpos[kmap[net]]
        g.line([(x, fy - 26), (x, fy - 140 - J2.index(net) * 0), (jx, jy + 150), (jx, jy + 80)], fill=c, width=5)
g.line([(fx0 + 5 * 90, fy - 26), (fx0 + 5 * 90, fy - 90)], fill=C["GND"], width=3)
# --- FC side notes ---
nx, ny = 200, 1000
notes = [("FC v01 (Pico 2 W)", (0, 0, 0)),
         ("J2.9  UART0_TX  = GP0  ->  J7.3  ->  Pi pin 10 GPIO15 RXD", C["TX"]),
         ("J2.10 UART0_RX  = GP1  <-  J7.2  <-  Pi pin 8  GPIO14 TXD", C["RX"]),
         ("J2.7  PI_INT    = GP9 (R8 1k, R7 10k pull-up)  <-  J7.4  <-  Pi pin 12 GPIO18", C["INT"]),
         ("J7.1  GND  -  Pi pin 6 GND", C["GND"]),
         ("Pi side: enable_uart=1, disable the serial console (raspi-config);", (90, 90, 90)),
         ("PI_INT on pin 12 GPIO18: pins 6 / 8 / 10 / 12 all on the edge row in J7 order (straight cable);", (90, 90, 90)),
         ("drive it low = 'Pi ready / attention', release (or high) otherwise.", (90, 90, 90)),
         ("FC v02: same header pins; its GPIOs are assigned in the sensor step.", (150, 40, 190))]
for t, c in notes:
    g.text((nx, ny), t, fill=c, font=FB(26) if c != (90, 90, 90) else F(24)); ny += 44
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "pi_uart_link.png")
im.save(out); print(out)
