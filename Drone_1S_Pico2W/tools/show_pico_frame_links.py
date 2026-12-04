"""Frame top view (to scale, front = right) with the FC below it (same coordinates): Pico 2 W pads with their GPIOs
(FC v01 pin map), the FC J1 / J2 <-> frame J5 / J6 pins, and where each signal lands on the frame (ESC DShot pad,
motor-switch ON pin, J7 to the Pi, boost EN, charger /PG). Solid thin line = FC side (Pico pad -> header pin), thick
line = frame side (header pin -> destination)."""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from design import B2B_J1, B2B_J2                                        # noqa: E402
import fc_design as FD                                                    # noqa: E402
fr = json.load(open('/opt/kicad10/rootfs/work/out/frame_dump.json'))
fc = json.load(open('/opt/kicad10/rootfs/work/out/fc2/dump.json'))
fce = json.load(open('/opt/kicad10/rootfs/work/out/fc2/edge.json'))
F = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
FB = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', n)


def col(n):
    if not n:
        return (200, 200, 200)                        # spare pin (no net)
    return ((230, 120, 0) if n.startswith("DSHOT") else (0, 140, 70) if n.startswith("ON") else
            (40, 40, 40) if n == "GND" else (215, 30, 30) if n == "VSYS" else (150, 40, 190) if n.startswith("PI_INT") else
            (0, 150, 220) if n == "UART0_TX" else (30, 90, 220) if n == "UART0_RX" else (0, 150, 170))


sc = 26
X0, X1, Y0, Y1 = -42, 42, -36, 36
W, H = int((X1 - X0) * sc) + 820, int((Y1 - Y0) * sc) + 170
im = Image.new('RGB', (W, H), 'white'); g = ImageDraw.Draw(im)
T = lambda x, y: ((x - X0) * sc + 20, (Y1 - y) * sc + 140)
g.text((20, 20), "Pico 2 W (FC, below the frame) -> FC J1 / J2 = frame J5 / J6 -> frame destinations  (top view, to scale, front = right)",
       fill=(0, 0, 0), font=FB(32))
g.text((20, 66), "thin line: FC copper (Pico pad -> header pin)    thick line: frame copper (header pin -> ESC / switch / J7 / boost / charger)",
       fill=(90, 90, 90), font=F(24))
for e in fr["edge"]:
    pts = [T(*p) for p in e if X0 - 5 < p[0] < X1 + 5 and Y0 - 5 < p[1] < Y1 + 5]
    if len(pts) > 1:
        g.line(pts, fill=(170, 170, 170), width=2)
g.line([T(x - 150, 100 - y) for x, y in fce] + [T(fce[0][0] - 150, 100 - fce[0][1])], fill=(120, 170, 120), width=2)
u0, v0 = T(-25.5, 10.5); u1, v1 = T(25.5, -10.5)
g.rectangle([u0, v0, u1, v1], outline=(60, 140, 60), width=3)
g.text(T(0, 0), "Pico 2 W (FC top, facing the frame)", fill=(60, 140, 60), font=FB(26), anchor="mm")
g.text(T(-21, 0), "USB", fill=(60, 140, 60), font=FB(22), anchor="mm")
# Pico pads + GPIO
gp_of_pin = {v: k for k, v in FD.PICO_GP_PIN.items()}
net_of_gp = dict(FD.PINMAP)
pico = {int(p[1]): ((p[3] + p[5]) / 2 - 150, 100 - (p[4] + p[6]) / 2) for p in fc["pads"] if p[0] == "U1" and p[1].isdigit()}
for pin, (x, y) in pico.items():
    u, v = T(x, y)
    gp = gp_of_pin.get(pin)
    net = net_of_gp.get(gp, "") if gp is not None else ("GND" if pin in FD.PICO_GND else {36: "3V3", 39: "VSYS"}.get(pin, ""))
    net_hdr = net.replace("_MCU", "")
    c = col(net_hdr) if net_hdr and (net_hdr in [n for n in B2B_J1 + B2B_J2 if n] or net_hdr == "PI_INT") else (200, 200, 200)
    g.rectangle([u - 10, v - 18, u + 10, v + 18], fill=c)
    lab = f"GP{gp}" if gp is not None else {36: "3V3", 39: "VSYS", 33: "AGND"}.get(pin, "GND" if pin in FD.PICO_GND else "")
    if lab:
        txt = Image.new('RGBA', (110, 26), (255, 255, 255, 0)); ImageDraw.Draw(txt).text((0, 2), lab, fill=c if c != (200, 200, 200) else (150, 150, 150), font=FB(18))
        if y > 0:
            t = txt.rotate(90, expand=True); im.paste(t, (int(u - 13), int(v - 18 - 6 - 110)), t)
        else:
            t = txt.rotate(-90, expand=True); im.paste(t, (int(u - 13), int(v + 18 + 6)), t)
# header pins (FC J1 / J2 = frame J5 / J6)
hdr = {}
for ref, frf, sig in (("J1", "J5", B2B_J1), ("J2", "J6", B2B_J2)):
    for p in fr["pads"][frf]:
        k = int(p[0]); net = sig[k - 1]; x, y = p[1], (15.0 if frf == "J5" else -15.0)
        hdr[(ref, k)] = (x, y, net)
        u, v = T(x, y); c = col(net)
        (g.rectangle if k == 1 else g.ellipse)([u - 13, v - 13, u + 13, v + 13], fill=c, outline=(0, 0, 0), width=2)
        g.text((u, v), str(k), fill="white", font=FB(16), anchor="mm")
    xs = [hdr[(ref, k)][0] for k in range(1, 11)]
    u, v = T(min(xs) - 1.6, 15.0 if ref == "J1" else -15.0)
    g.text((u, v), f"{ref} / {frf}", fill=(0, 0, 0), font=FB(22), anchor="rm")
# FC side: Pico pad -> header pin (via the DShot resistor for DSHOTk: drawn straight)
pin_of_net = {}
for gp, net in FD.PINMAP.items():
    pin_of_net[net.replace("_MCU", "")] = FD.PICO_GP_PIN[gp]
pin_of_net.pop("SPARE", None)
for (ref, k), (x, y, net) in hdr.items():
    if net in pin_of_net:
        px, py = pico[pin_of_net[net]]
        g.line([T(px, py), T(x, y)], fill=col(net), width=3)
# frame side: header pin -> destination
pads = {r: {p[0]: (p[1], p[2]) for p in fr["pads"][r]} for r in fr["pads"]}
dest = {f"DSHOT{k}": (pads[f"J{k}"]["2"], f"ESC J{k} S") for k in range(1, 5)}
dest.update({f"ON{k}": (pads[u]["10"], f"{u} ON") for k, u in zip(range(1, 5), ("U3", "U4", "U5", "U6"))})
dest.update({"BOOST_EN": (pads["U7"]["7"], "boost EN"), "CHG_PG": (pads["U1"]["7"], "charger /PG"),
             "UART0_TX": (pads["J7"]["3"], "J7.3"), "UART0_RX": (pads["J7"]["2"], "J7.2"), "PI_INT": (pads["J7"]["4"], "J7.4")})
for (ref, k), (x, y, net) in hdr.items():
    if net in dest:
        (dx, dy), lab = dest[net]
        g.line([T(x, y), T(dx, dy)], fill=col(net), width=7)
        u, v = T(dx, dy); g.ellipse([u - 11, v - 11, u + 11, v + 11], fill=col(net), outline=(0, 0, 0), width=2)
        g.text((u + 14, v - 14), lab, fill=col(net), font=FB(18))
# ESC pads + labels
for k in range(1, 5):
    for n in ("1", "2", "3", "4"):
        u, v = T(*pads[f"J{k}"][n])
        c = (0, 140, 70) if n == "1" else (230, 120, 0) if n == "2" else (40, 40, 40)
        g.ellipse([u - 8, v - 8, u + 8, v + 8], outline=c, width=3)
# legend + reading
tx, ty = int((X1 - X0) * sc) + 60, 150
items = [("DShot", "DSHOT1"), ("motor switch ON", "ON1"), ("UART0 TX (Pico out)", "UART0_TX"), ("UART0 RX (Pico in)", "UART0_RX"),
         ("PI_INT", "PI_INT"), ("BOOST_EN / CHG_PG", "BOOST_EN"), ("GND", "GND"), ("VSYS", "VSYS")]
g.text((tx, ty), "Legend", fill=(0, 0, 0), font=FB(26)); ty += 40
for t, n in items:
    g.rectangle([tx, ty + 4, tx + 26, ty + 30], fill=col(n)); g.text((tx + 40, ty), t, fill=(0, 0, 0), font=F(24)); ty += 38
ty += 20
notes = ["Optimised header (4 Dec), pin 1 = front:",
         "J1/J5 (+y): GND GND DSHOT1 ON1 BOOST_EN",
         "   PI_INT TX RX ON4 DSHOT4",
         "J2/J6 (-y): GND GND DSHOT2 ON2 VSYS VSYS",
         "   (nc) CHG_PG ON3 DSHOT3",
         "",
         "FC v01 GPIOs:",
         "J1: GP16 DSHOT1, GP17 ON1, GP18 BOOST_EN,",
         "   GP19 PI_INT (R8 1k / R7 10k), GP0 TX,",
         "   GP1 RX, GP22 ON4, GP27 DSHOT4",
         "J2: GP15 DSHOT2, GP14 ON2, GP13 CHG_PG,",
         "   GP9 ON3, GP2 DSHOT3",
         "",
         "Frame: every signal stays on its own side;",
         "FC: only UART0 (GP0 / GP1, fixed UART0",
         "pins) crosses to the +y header."]
for t in notes:
    g.text((tx, ty), t, fill=(60, 60, 60) if not t.endswith(":") else (0, 0, 0), font=F(22) if not t.endswith(":") else FB(22)); ty += 32
out = os.path.join(os.path.dirname(HERE), "Frame", "docs", "pico_frame_links.png")
im.save(out); print(out, im.size)
