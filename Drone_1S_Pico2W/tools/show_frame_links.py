"""Frame top view (to scale, front = right): Pi Zero 2 W outline + 40-pin header, J7 (Pi UART) / J8 (Pi 5V1) and the
cable to the Pi pins; ESC headers J1-J4 with their DShot (S) and switched power (+, ONk) pads; J5 / J6 (FC sockets,
bottom) pins. Pi header: pin 1 at the SD-card end (rear), centre line 3.5 mm in from the +y edge, pins from x 8.37 mm
(Pi Zero mechanical drawing). Geometry from Frame/Drone_1S_Frame.kicad_pcb (tmp dump)."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from design import B2B_J1, B2B_J2, SCAD                                  # noqa: E402
d = json.load(open('/opt/kicad10/rootfs/work/out/frame_dump.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)
C = {"GND": (40, 40, 40), "RX": (30, 90, 220), "TX": (0, 150, 220), "INT": (150, 40, 190), "PWR": (215, 30, 30),
     "DSHOT": (230, 120, 0), "ON": (0, 140, 70), "IO": (185, 185, 185), "5V1": (215, 30, 30)}
sc = 22
X0, X1, Y0, Y1 = -60, 60, -60, 60
W, H = int((X1 - X0) * sc) + 900, int((Y1 - Y0) * sc) + 160
im = Image.new('RGB', (W, H), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x - X0) * sc + 20, (Y1 - y) * sc + 120)
g.text((20, 20), "Frame top view (to scale, front = right): Pi Zero 2 W header, J7 / J8, ESC DShot + switched power",
       fill=(0, 0, 0), font=FB(34))
g.text((20, 68), "Pi cable: J7 1-4 -> Pi pins 6 / 8 / 10 / 12, all on the Pi's edge row, same order: a straight 4-wire cable",
       fill=(150, 40, 190), font=FB(26))
for e in d["edge"]:
    g.line([T(*p) for p in e], fill=(120, 120, 120), width=2)
# cell (top) and Pi
cx = SCAD["pi_l"] / 2; cy = SCAD["pi_w"] / 2
g.rectangle([*T(-cx, cy), *T(cx, -cy)], outline=(0, 120, 60), width=4)
g.text(T(0, -4), "Raspberry Pi Zero 2 W (on the battery cover)", fill=(0, 120, 60), font=FB(24), anchor="mm")
g.text(T(-cx + 3, 0), "SD", fill=(0, 120, 60), font=FB(22), anchor="mm")
g.text(T(0, -cy + 2), "micro-USB / mini-HDMI edge", fill=(0, 120, 60), font=F(20), anchor="mm")
PI = {1: "3V3", 2: "5V", 3: "SDA", 4: "5V", 5: "SCL", 6: "GND", 7: "GPIO4", 8: "TXD", 9: "GND", 10: "RXD",
      11: "GPIO17", 12: "GPIO18", 13: "GPIO27", 14: "GND"}
LINK = {6: "GND", 8: "RX", 10: "TX", 12: "INT"}
pin = {}
for k in range(1, 41):
    c = (k - 1) // 2
    x = -cx + 8.37 + 2.54 * c
    y = cy - 3.5 + (1.27 if k % 2 == 0 else -1.27)
    pin[k] = (x, y)
    u, v = T(x, y)
    name = PI.get(k, "")
    col = C[LINK[k]] if k in LINK else C["GND"] if name == "GND" else C["PWR"] if name in ("3V3", "5V") else C["IO"]
    r = 0.95 * sc / 2 + 4
    (g.rectangle if k == 1 else g.ellipse)([u - r, v - r, u + r, v + r], fill=col, outline=(0, 0, 0) if k in LINK else None, width=2)
    if k <= 14:
        g.text((u, v), str(k), fill="white", font=FB(13), anchor="mm")
for k, nm in LINK.items():
    u, v = T(*pin[k])
    g.text((u, v + 60), {"GND": "GND", "RX": "TXD", "TX": "RXD", "INT": "GPIO18"}[nm] + f"\npin {k}", fill=C[nm],
           font=FB(18), anchor="ma", align="center")
# J7 / J8
j7 = {p[0]: (p[1], p[2]) for p in d["pads"]["J7"] if p[0] != "MP"}
J7N = {"1": "GND", "2": "RX", "3": "TX", "4": "INT"}
for n, (x, y) in j7.items():
    u, v = T(x, y); r = 9
    g.rectangle([u - r, v - 14, u + r, v + 14], fill=C[J7N[n]])
    # cable: J7 pad -> Pi edge-row pin, straight
    pk = {"1": 6, "2": 8, "3": 10, "4": 12}[n]
    g.line([(u, v), T(*pin[pk])], fill=C[J7N[n]], width=5)
u, v = T(-4.05, 21.6); g.text((u, v), "J7 Pi UART\n1 GND  2 RX  3 TX  4 INT", fill=(0, 0, 0), font=FB(20), anchor="ms", align="center")
for p in d["pads"]["J8"]:
    u, v = T(p[1], p[2]); g.ellipse([u - 14, v - 14, u + 14, v + 14], fill=C["5V1"] if p[0] == "1" else C["GND"])
u, v = T(4.5, 21.6); g.text((u, v), "J8 Pi 5V1\n1 5V1  2 GND", fill=(0, 0, 0), font=FB(20), anchor="ms", align="center")
g.text(T(4.5, 16.2), "-> Pi pin 2 / 4 (5V) + GND,\n   or the Pi's PP pads", fill=(215, 30, 30), font=F(17), anchor="ma")
# ESC headers
MOTOR = {"J1": "FL", "J2": "FR", "J3": "RR", "J4": "RL"}
SW = {"J1": "U3", "J2": "U4", "J3": "U5", "J4": "U6"}
for k, ref in enumerate(("J1", "J2", "J3", "J4"), 1):
    pads = {p[0]: (p[1], p[2]) for p in d["pads"][ref]}
    for n, nm, col in (("1", f"+ (ON{k})", C["ON"]), ("2", f"S DSHOT{k}", C["DSHOT"]), ("3", "GND", C["GND"]), ("4", "GND", C["GND"])):
        u, v = T(*pads[n]); r = 13
        (g.rectangle if n == "1" else g.ellipse)([u - r, v - r, u + r, v + r], fill=col)
    for n in ("5", "6", "7"):
        u, v = T(*pads[n]); g.ellipse([u - 9, v - 9, u + 9, v + 9], outline=(150, 150, 150), width=2)
    px, py = d["pos"][ref]
    ux, uy = (1 if px > 0 else -1), (1 if py > 0 else -1)
    lu, lv = T(px - ux * 2, py - uy * 12)
    g.text((lu, lv), f"ESC {ref} ({MOTOR[ref]})\nS  = DSHOT{k} <- J5.{k}\n+  = switched by {SW[ref]} (ON{k} <- J6.{[1, 2, 3, 6][k - 1]})",
           fill=(0, 0, 0), font=FB(18), anchor="mm", align="center")
# J5 / J6 (FC sockets, bottom): dashed outline + pin use
for ref, sig in (("J5", B2B_J1), ("J6", B2B_J2)):
    for p in d["pads"][ref]:
        n = int(p[0]); net = sig[n - 1]
        col = C["DSHOT"] if net.startswith("DSHOT") else C["ON"] if net.startswith("ON") else C["GND"] if net == "GND" else \
            C["PWR"] if net == "VSYS" else C["INT"] if net == "PI_INT" else C["TX"] if net == "UART0_TX" else C["RX"] if net == "UART0_RX" else (0, 150, 170)
        u, v = T(p[1], p[2]); g.ellipse([u - 9, v - 9, u + 9, v + 9], outline=col, width=4)
    ys = [p[2] for p in d["pads"][ref]]; xs = [p[1] for p in d["pads"][ref]]
    u, v = T(min(xs) - 1.5, (min(ys) + max(ys)) / 2)
    g.text((u, v), f"{ref} (bottom, FC J{1 if ref == 'J5' else 2})", fill=(90, 90, 90), font=F(18), anchor="rm")
# legend + notes at the right
tx, ty = int((X1 - X0) * sc) + 60, 140
g.text((tx, ty), "Legend", fill=(0, 0, 0), font=FB(26)); ty += 40
for nm, k in (("GND", "GND"), ("Pico RX <- Pi TXD", "RX"), ("Pico TX -> Pi RXD", "TX"), ("PI_INT (Pi pulls low)", "INT"),
              ("DShot signal (ESC S)", "DSHOT"), ("motor power switch / ON", "ON"), ("5V / VSYS", "PWR"), ("other Pi pins", "IO")):
    g.rectangle([tx, ty + 4, tx + 26, ty + 30], fill=C[k]); g.text((tx + 40, ty), nm, fill=(0, 0, 0), font=F(24)); ty += 38
ty += 20
for t in ["Proposed Pi pinout for the frame cable (J7):",
          "  J7.1 GND  -> Pi pin 6  GND",
          "  J7.2 RX   -> Pi pin 8  GPIO14 TXD",
          "  J7.3 TX   -> Pi pin 10 GPIO15 RXD",
          "  J7.4 INT  -> Pi pin 12 GPIO18",
          "  (was pin 7 GPIO4: inner row, crosses)",
          "",
          "All four on the Pi's edge row, 2.54 mm",
          "apart, in J7's pin order: one straight",
          "JST-SH 4 -> 1x4 2.54 mm cable, no twist.",
          "",
          "ESCs (J1-J4), pads 1-4 = +, S, GND, GND;",
          "5-7 motor phases. S = DShot from the FC",
          "(J5 pins 1-4); + = battery through the",
          "TPS22998 switch that ONk (J6) turns on."]:
    g.text((tx, ty), t, fill=(150, 40, 190) if t.startswith("  J7") or t.startswith("Proposed") else (60, 60, 60),
           font=FB(22) if t.startswith("Proposed") else F(22)); ty += 32
out = os.path.join(os.path.dirname(HERE), "Frame", "docs", "frame_pi_esc_links.png")
im.save(out); print(out, im.size)
