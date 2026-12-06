#!/usr/bin/env python3
"""Simple VRML 3D models for the KD library parts that have no stock KiCad model (renders only, not mechanical CAD).

Boxes in the footprint's own frame: x right, y = footprint -y (VRML y up = KiCad footprint y down), z up from the
copper. KiCad reads VRML in 0.1 inch units, so every mm value is divided by 2.54. Body sizes from the datasheets in
Drone_1S_Pico2W/Materials; the board generators attach them (FC v02: gen_fc2.py MODELS).

    python3 Libraries/tools/gen_3d.py      -> Libraries/3dmodels/KD_3D.3dshapes/*.wrl
"""
import os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "3dmodels", "KD_3D.3dshapes")
COL = {"black": (0.08, 0.08, 0.09), "grey": (0.35, 0.35, 0.38), "glass": (0.55, 0.65, 0.75), "metal": (0.55, 0.56, 0.6),
       "pcb": (0.05, 0.35, 0.15), "white": (0.92, 0.92, 0.92), "gold": (0.85, 0.65, 0.2), "sub": (0.15, 0.25, 0.15)}


def box(x0, x1, y0, y1, z0, z1, col):
    """Box from footprint coordinates (mm, KiCad y down) to a VRML shape."""
    s = 1 / 2.54
    X0, X1, Y0, Y1, Z0, Z1 = x0 * s, x1 * s, -y1 * s, -y0 * s, z0 * s, z1 * s
    pts = [(X0, Y0, Z0), (X1, Y0, Z0), (X1, Y1, Z0), (X0, Y1, Z0), (X0, Y0, Z1), (X1, Y0, Z1), (X1, Y1, Z1), (X0, Y1, Z1)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    r, g, b = COL[col]
    return ("Shape {\n appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f specularColor 0.2 0.2 0.2 "
            "shininess 0.3 } }\n geometry IndexedFaceSet { solid FALSE\n  coord Coordinate { point [ %s ] }\n"
            "  coordIndex [ %s ] }\n}\n" % (r, g, b, ", ".join("%.4f %.4f %.4f" % p for p in pts),
                                            ", ".join("%d, %d, %d, %d, -1" % f for f in faces)))


def cbox(cx, cy, w, h, z0, z1, col):
    return box(cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2, z0, z1, col)


MODELS = {
    # ams OSRAM TMF8829 OLGA-18, 2.9 (x, pad columns) x 5.7 (y) x 1.5 mm; emitter / receiver windows on top (DS001140)
    "TMF8829_OLGA-18": [cbox(0, 0, 2.9, 5.7, 0, 1.5, "black"),
                        cbox(0, -1.45, 1.3, 1.3, 1.5, 1.52, "glass"), cbox(0, 1.35, 1.6, 1.9, 1.5, 1.52, "glass")],
    # PixArt PMW3901MB-TXQT COB-28 6 x 6 mm substrate + LN03 lens holder and lens (datasheet Fig. 7, approx.)
    "PMW3901MB_COB-28_LN03": [cbox(0, 0, 6.0, 6.0, 0, 0.6, "sub"), cbox(0, 0, 5.4, 5.4, 0.6, 2.9, "black"),
                              cbox(0, 0, 2.6, 2.6, 2.9, 3.3, "glass")],
    # Bosch BMI088 LGA-16, 4.5 (x) x 3.0 (y) x 0.95 mm
    "BMI088_LGA-16": [cbox(0, 0, 4.5, 3.0, 0, 0.95, "black"), cbox(-1.75, -1.05, 0.4, 0.4, 0.95, 0.96, "white")],
    # Bosch BMP581 LGA-10, 2.0 x 2.0 x 0.75 mm, metal lid with vent hole
    "BMP581_LGA-10": [cbox(0, 0, 2.0, 2.0, 0, 0.75, "metal"), cbox(0.45, 0.45, 0.35, 0.35, 0.75, 0.76, "black")],
    # Raspberry Pi Pico 2 W (castellated, sits on the copper): 21 x 51 x 1.0 PCB, micro-USB at the pad-1 end (-y),
    # RP2350, flash, BOOTSEL, CYW43439 shield, antenna end (+y) left bare
    "RPi_Pico_2_W": [cbox(0, 0, 21.0, 51.0, 0, 1.0, "pcb"), cbox(0, -24.0, 7.5, 5.6, 1.0, 3.7, "metal"),
                     cbox(0, -6.0, 7.0, 7.0, 1.0, 1.9, "black"), cbox(0, -14.5, 3.0, 2.0, 1.0, 1.8, "black"),
                     cbox(-5.0, -13.0, 3.5, 4.5, 1.0, 2.4, "white"), cbox(0, 9.5, 11.0, 10.0, 1.0, 2.6, "metal"),
                     cbox(5.5, -1.0, 2.5, 2.5, 1.0, 2.2, "grey")],
    # TI TPS22998 / TPS22997 RYZ0010A WQFN-HR-10, 1.5 (x) x 2.0 (y) x 0.75 mm, pin 1 at -x / -y
    "TI_RYZ0010A_WQFN-HR-10": [cbox(0, 0, 1.5, 2.0, 0, 0.75, "black"), cbox(-0.45, -0.7, 0.2, 0.2, 0.75, 0.76, "white")],
    # TI TPS61235P RWL0009A VQFN-HR-9, 2.5 x 2.5 x 0.9 mm, pin 1 at -x / -y
    "TI_RWL0009A_VQFN-HR-9": [cbox(0, 0, 2.5, 2.5, 0, 0.9, "black"), cbox(-0.9, -0.9, 0.3, 0.3, 0.9, 0.91, "white")],
    # Sullins NPPN101BFLD-RC 1x10 2.00 mm SMD female socket: body 20.5 x 2.4 x 4.4 mm (drawing 10489), contact openings
    # on top, gull-wing tails at the alternating pads (+-1.6 mm)
    "Sullins_NPPN101BFLD_1x10": [cbox(0, 0, 20.5, 2.4, 0, 4.4, "black")] +
        [cbox(-9 + 2 * i, 0, 0.8, 0.8, 4.4, 4.41, "grey") for i in range(10)] +
        [cbox(-9 + 2 * i, 1.6 if i % 2 == 0 else -1.6, 0.6, 1.6, 0, 0.15, "gold") for i in range(10)],
    # PicoBalancer (6 Dec): Pico W / Pico 2 W on two 1x20 female sockets (8.5 mm) through its soldered male headers
    # (2.5 mm plastic): module bottom at z 11.0; headers at x +-8.89, pads 1 / 40 at the micro-USB end (-y)
    "RPi_Pico_W_on_sockets": [cbox(x, 0, 2.54, 50.8, 8.5, 11.0, "black") for x in (-8.89, 8.89)] +
        [cbox(0, 0, 21.0, 51.0, 11.0, 12.0, "pcb"), cbox(0, -24.0, 7.5, 5.6, 12.0, 14.7, "metal"),
         cbox(0, -6.0, 7.0, 7.0, 12.0, 12.9, "black"), cbox(0, -14.5, 3.0, 2.0, 12.0, 12.8, "black"),
         cbox(-5.0, -13.0, 3.5, 4.5, 12.0, 13.4, "white"), cbox(0, 9.5, 11.0, 10.0, 12.0, 13.6, "metal"),
         cbox(5.5, -1.0, 2.5, 2.5, 12.0, 13.2, "grey")],
    # Littelfuse 1812L PPTC: 4.6 x 3.4 x 1.0 mm, tinned ends along x
    "Littelfuse_1812L": [cbox(0, 0, 3.6, 3.4, 0, 1.0, "grey")] + [cbox(sx * 2.05, 0, 0.5, 3.4, 0, 1.0, "metal") for sx in (-1, 1)],
    # GCT USB4235-03-C vertical USB-C receptacle: shell 8.94 x 3.16 mm, 6.6 mm tall, plug opening on top
    "GCT_USB4235_Vertical": [cbox(0, 0, 8.94, 3.16, 0, 6.6, "metal"), cbox(0, 0, 8.2, 2.4, 6.6, 6.61, "black")],
    # NKK AS12AP subminiature slide switch (vertical, 3 pins at 2.54 mm along y): body 4.4 x 8.6 x 4.6 mm + actuator
    "NKK_AS12AP": [cbox(0, 0, 4.4, 8.6, 0, 4.6, "black"), cbox(0, 0, 2.0, 2.0, 4.6, 7.1, "white")],
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, shapes in MODELS.items():
        with open(os.path.join(OUT, name + ".wrl"), "w") as f:
            f.write("#VRML V2.0 utf8\n# KD library render model (Libraries/tools/gen_3d.py), dimensions in 0.1 inch\n")
            f.write("".join(shapes))
        print(name)
