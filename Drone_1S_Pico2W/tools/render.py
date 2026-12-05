#!/usr/bin/env python3
"""Render docs/*.png from the boards (run from tools/ with the normal Python; needs kicad-cli, PyMuPDF, Pillow).

3D (kicad-cli pcb render, high quality), with parts:
    Frame / FC / QwiicDeck: <board>/docs/render/<P>_render_{top,bottom,iso_top,iso_bottom}.png (as ../../tools/export_release.py)
plot2d() / sheet(): 2D copper + silkscreen sheets (kicad-cli pcb export pdf -> PyMuPDF), for ad-hoc use.
Replaces the cairosvg version (cairosvg isn't installed on the Windows build machine).
"""
import os
import subprocess

import pymupdf
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "build", "render")
DOCS = os.path.join(ROOT, "docs")
os.makedirs(B, exist_ok=True)
CLI = next((p for p in (os.environ.get("KICAD_CLI", ""), "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe", "/usr/bin/kicad-cli")
            if p and os.path.isfile(p)), "kicad-cli")
BOARDS = {"fc": "FC/Drone_1S_FC.kicad_pcb", "deck": "QwiicDeck/Drone_1S_QwiicDeck.kicad_pcb",
          "frame": "Frame/Drone_1S_Frame.kicad_pcb"}
try:
    FONT = ImageFont.truetype("arial.ttf", 36)
except OSError:
    FONT = ImageFont.load_default()


def crop(im, pad=20):
    """Trim the transparent (or white) margin, then flatten onto white."""
    im = im.convert("RGBA")
    box = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox() or (0, 0, im.width, im.height)
    im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    out = Image.new("RGB", im.size, "white")
    out.paste(im, mask=im.getchannel("A"))
    return out


def render3d(board, out, side="top", rotate=None, zoom=1.0, size=(2400, 1800)):
    png = os.path.join(B, os.path.basename(out))
    cmd = [CLI, "pcb", "render", "--quality", "high", "--background", "transparent", "--width", str(size[0]),
           "--height", str(size[1]), "--zoom", str(zoom), "-o", png]
    cmd += ["--rotate", rotate, "--perspective"] if rotate else ["--side", side]
    subprocess.run(cmd + [os.path.join(ROOT, BOARDS[board])], check=True, capture_output=True)
    im = crop(Image.open(png))
    im.save(os.path.join(DOCS, out))
    return im


def plot2d(board, layers, mirror, dpi=300):
    pdf = os.path.join(B, f"{board}_{layers.split(',')[1]}.pdf")
    cmd = [CLI, "pcb", "export", "pdf", "--mode-single", "-l", layers, "-o", pdf]
    if mirror:
        cmd.append("--mirror")
    subprocess.run(cmd + [os.path.join(ROOT, BOARDS[board])], check=True, capture_output=True)
    pg = pymupdf.open(pdf)[0]
    r = None
    for d in pg.get_drawings():
        if d["rect"].width < pg.rect.width * 0.9:
            r = d["rect"] if r is None else r | d["rect"]
    pix = pg.get_pixmap(dpi=dpi, clip=r + (-3, -3, 3, 3))
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def sheet(items, out, height):
    ims = [(im.resize((int(im.width * height / im.height), height)), label) for im, label in items]
    w = sum(i.width for i, _ in ims) + 60 * (len(ims) + 1)
    o = Image.new("RGB", (w, height + 100), "white")
    d, x = ImageDraw.Draw(o), 60
    for im, label in ims:
        o.paste(im, (x, 90))
        d.text((x, 25), label, fill="black", font=FONT)
        x += im.width + 60
    o.save(os.path.join(DOCS, out))


if __name__ == "__main__":
    # 5 Dec: the same file names as ../../tools/export_release.py (which also makes the fab files, assembly PDFs and
    # layer sheets; it runs kicad-cli in the Linux KiCad 10 chroot - this script is the Windows fallback for renders)
    for board, folder, P, size in (("frame", "Frame", "Drone_1S_Frame", (2400, 2400)), ("fc", "FC", "Drone_1S_FC", (2400, 1800)),
                                   ("deck", "QwiicDeck", "Drone_1S_QwiicDeck", (1800, 2000))):
        d = os.path.join(ROOT, folder, "docs", "render")
        os.makedirs(d, exist_ok=True)
        rel = os.path.relpath(d, DOCS)
        render3d(board, f"{rel}/{P}_render_top.png", "top", size=size)
        render3d(board, f"{rel}/{P}_render_bottom.png", "bottom", size=size)
        render3d(board, f"{rel}/{P}_render_iso_top.png", rotate="-40,0,30", zoom=0.9, size=size)
        render3d(board, f"{rel}/{P}_render_iso_bottom.png", rotate="140,0,-30", zoom=0.9, size=size)
    print("rendered: <board>/docs/render/<P>_render_{top,bottom,iso_top,iso_bottom}.png")
