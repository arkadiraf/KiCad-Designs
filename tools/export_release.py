#!/usr/bin/env python3
"""Release outputs for the finished KiCad boards, the same set for every board (5 Dec 2026).

    python3 tools/export_release.py [board ...]      (boards: testboard frame fc fc2 deck pico alvik; default: all;
                                                       --renders: 3D renders only)

Runs kicad-cli inside the KiCad 10 chroot (`kicad10`, tools/setup_kicad10.sh) and post-processes on the host
(pdfunite, Pillow, zip). Per board:

  fabrication folder (FAB):
    production_oshpark/  RS-274X Gerbers, Protel names (.GTL [.G2L .G3L] .GBL .GTS .GBS .GTO .GBO .GKO), Excellon .XLN
                         (inch, decimal, PTH + NPTH merged); zipped as <P>_OSHPark.zip
    stencil_top/ stencil_bottom/   paste layer + outline, only for a side that has paste; zipped
    <P>_positions.csv    pick-and-place (both sides, DNP excluded);  <P>_drc.rpt  KiCad DRC report
    docs/<P>_assembly_hand.pdf     hand assembly: part VALUES / IC names (silkscreen), top page + bottom page (mirrored)
    docs/<P>_assembly_machine.pdf  machine assembly: reference DESIGNATORS (Fab), same pages
    docs/<P>_pcb_<layer>.pdf, docs/<P>_schematic.pdf
  design docs folder (DOCS):
    <P>_layers.png       layout file: every copper layer, top view
    render/<P>_render_{top,bottom,iso_top,iso_bottom}.png   3D renders with parts (stock KiCad models + the KD box
                         models of Libraries/tools/gen_3d.py; tools/fetch_kicad_3dmodels.sh fetches missing stock ones)

The Pico Alvik adapter keeps its own fab script (tools/export_fab.sh: OSH Park + JLCPCB + Seeed packages, its fab
README); this script adds its assembly docs, layer sheet and renders (fab=False).
"""
import os
import shutil
import subprocess
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROOT = "/opt/kicad10/rootfs"
OUT = "/work/out/release"                       # inside the chroot
HOST_OUT = CHROOT + OUT
B = {   # key: (folder, project, layers, fab folder, docs folder, fab?, render size)
    "testboard": ("Pico2W_TestBoard", "Pico2W_TestBoard", 4, "Pico2W_TestBoard/fabrication", "Pico2W_TestBoard/docs",
                  True, (2400, 1500)),
    "frame": ("Drone_1S_Pico2W/Frame", "Drone_1S_Frame", 4, "Drone_1S_Pico2W/fabrication/frame",
              "Drone_1S_Pico2W/Frame/docs", True, (2400, 2400)),
    "fc": ("Drone_1S_Pico2W/FC", "Drone_1S_FC", 4, "Drone_1S_Pico2W/fabrication/fc", "Drone_1S_Pico2W/FC/docs",
           True, (2400, 1800)),
    "fc2": ("Drone_1S_Pico2W/FC_v02", "Drone_1S_FC_v02", 4, "Drone_1S_Pico2W/fabrication/fc_v02",
            "Drone_1S_Pico2W/FC_v02/docs", True, (2400, 1800)),
    "deck": ("Drone_1S_Pico2W/QwiicDeck", "Drone_1S_QwiicDeck", 2, "Drone_1S_Pico2W/fabrication/qwiic_deck",
             "Drone_1S_Pico2W/QwiicDeck/docs", True, (1800, 2000)),
    "pico": ("PicoBalancer", "PicoBalancer", 2, "PicoBalancer/fabrication", "PicoBalancer/docs", True, (1500, 4200)),
    "alvik": ("Pico_Alvik_Adapter", "Pico_Alvik_Adapter", 2, "Pico_Alvik_Adapter/fabrication",
              "Pico_Alvik_Adapter/docs", False, (1500, 2400)),
}
ISO_ZOOM = {"pico": "0.42"}                     # long boards: zoom out the perspective views so the whole board fits
COL = {"F.Cu": (200, 40, 40), "In1.Cu": (60, 140, 60), "In2.Cu": (200, 140, 0), "B.Cu": (40, 80, 200)}
NAME = {"F.Cu": "top", "In1.Cu": "inner 1", "In2.Cu": "inner 2", "B.Cu": "bottom (seen from top)"}


def chroot(script):
    path = CHROOT + "/tmp/release.sh"
    with open(path, "w") as f:
        f.write("set -e\nexport KICAD10_3DMODEL_DIR=/usr/share/kicad/3dmodels\nK=/usr/bin/kicad-cli\n" + script)
    r = subprocess.run(["kicad10", "bash", "/tmp/release.sh"], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("kicad-cli step failed")
    return r.stdout


def has_flashes(gbr):
    """A paste Gerber with at least one aperture flash (D03) - else the side needs no stencil."""
    with open(gbr) as f:
        return any(line.rstrip().endswith("D03*") for line in f)


def zipdir(out, d):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(d)):
            z.write(os.path.join(d, f), f)


def crop_png(src, dst, title=None):
    im = Image.open(src).convert("RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox() or (0, 0, im.width, im.height)
    im = im.crop((max(bb[0] - 20, 0), max(bb[1] - 20, 0), min(bb[2] + 20, im.width), min(bb[3] + 20, im.height)))
    out = Image.new("RGB", im.size, "white")
    out.paste(im, mask=im.getchannel("A"))
    out.save(dst)


def layer_sheet(pdfs, title, dst):
    fb = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    tiles = []
    for lay, pdf in pdfs:
        base = HOST_OUT + "/sheet_" + lay.replace(".", "_")
        subprocess.run(["pdftoppm", "-r", "250", "-png", "-singlefile", pdf, base], check=True)
        im = Image.open(base + ".png").convert("L")
        bb = ImageOps.invert(im).getbbox()
        im = im.crop((bb[0] - 30, bb[1] - 30, bb[2] + 30, bb[3] + 30))
        rgb = Image.new("RGB", im.size, "white")
        rgb.paste(Image.new("RGB", im.size, COL[lay]), mask=im.point(lambda v: 255 if v < 200 else 0))
        w = 1200
        rgb = rgb.resize((w, int(rgb.height * w / rgb.width)))
        t = Image.new("RGB", (w, rgb.height + 60), "white")
        t.paste(rgb, (0, 60))
        ImageDraw.Draw(t).text((10, 8), f"{lay}  {NAME[lay]}", fill=COL[lay], font=fb)
        tiles.append(t)
    cols = 2
    rows = (len(tiles) + cols - 1) // cols
    W, H = tiles[0].width, max(t.height for t in tiles)
    sheet = Image.new("RGB", (cols * W + 60, rows * H + 110), "white")
    ImageDraw.Draw(sheet).text((20, 20), title, fill=(0, 0, 0), font=fb)
    for i, t in enumerate(tiles):
        sheet.paste(t, (20 + (i % cols) * (W + 20), 90 + (i // cols) * (H + 10)))
    sheet.save(dst)


def release(key, renders_only=False):
    folder, P, nl, fab, docs, do_fab, size = B[key]
    pcb = f"/work/KiCad-Designs/{folder}/{P}.kicad_pcb"
    sch = f"/work/KiCad-Designs/{folder}/{P}.kicad_sch"
    T = f"{OUT}/{key}"
    cu = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"] if nl == 4 else ["F.Cu", "B.Cu"]
    w, h = size
    s = f"rm -rf {T}; mkdir -p {T}/g {T}/s {T}/d {T}/r\n"
    if renders_only:
        do_fab = False
    if do_fab:
        s += (f"$K pcb drc --severity-error -o {T}/drc.rpt {pcb} >/dev/null 2>&1 || true\n"
              f"$K pcb export gerbers --layers \"{','.join(cu)},F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts\" "
              f"--no-x2 --no-netlist --subtract-soldermask --precision 6 -o {T}/g/ {pcb} >/dev/null\n"
              f"$K pcb export drill --format excellon --excellon-units in --excellon-zeros-format decimal "
              f"--drill-origin absolute --excellon-oval-format alternate -o {T}/g/ {pcb} >/dev/null\n"
              f"$K pcb export gerbers --layers \"F.Paste,B.Paste,Edge.Cuts\" --no-x2 --no-netlist --precision 6 "
              f"-o {T}/s/ {pcb} >/dev/null\n"
              f"$K pcb export pos --side both --format csv --units mm --exclude-dnp -o {T}/positions.csv {pcb} >/dev/null\n"
              f"$K sch export pdf -o {T}/d/schematic.pdf {sch} >/dev/null 2>&1 || true\n")
        for lay in cu:
            extra = {"F.Cu": "F.Silkscreen,F.Mask,", "B.Cu": "B.Silkscreen,B.Mask,"}.get(lay, "")
            mir = "--mirror" if lay == "B.Cu" else ""
            s += f"$K pcb export pdf --mode-single {mir} -l \"{lay},{extra}Edge.Cuts\" -o {T}/d/pcb_{ {"F.Cu": "top", "B.Cu": "bottom", "In1.Cu": "in1", "In2.Cu": "in2"}[lay] }.pdf {pcb} >/dev/null 2>&1\n"
    # assembly: hand = values on the silkscreen, machine = designators on Fab (rule 32); top + mirrored bottom
    # (black and white, scaled to the page, with the title block; machine sheets: pad outlines, DNP parts crossed out)
    opt = "--black-and-white --scale 0 --include-border-title"
    for kind, lt, lb, ex in () if renders_only else (("hand", "F.Mask,F.Silkscreen", "B.Mask,B.Silkscreen", ""),
                             ("machine", "F.Fab", "B.Fab", "--sketch-pads-on-fab-layers --crossout-DNP-footprints-on-fab-layers")):
        s += (f"$K pcb export pdf --mode-single {opt} {ex} -l \"Edge.Cuts,{lt}\" -o {T}/d/asm_{kind}_top.pdf {pcb} >/dev/null 2>&1\n"
              f"$K pcb export pdf --mode-single --mirror {opt} {ex} -l \"Edge.Cuts,{lb}\" -o {T}/d/asm_{kind}_bot.pdf {pcb} >/dev/null 2>&1\n")
    for lay in ([] if renders_only else cu):         # layer sheet inputs (top view)
        s += f"$K pcb export pdf --mode-single -l \"{lay},Edge.Cuts\" -o {T}/d/L_{lay}.pdf {pcb} >/dev/null 2>&1\n"
    for n, a in (("top", "--side top"), ("bottom", "--side bottom"), ("iso_top", "--rotate -40,0,30 --perspective"),
                 ("iso_bottom", "--rotate 140,0,-30 --perspective")):
        z = "0.95" if "iso" not in n else ISO_ZOOM.get(key, "0.9")
        s += (f"timeout 900 $K pcb render --quality high --background transparent --width {w} --height {h} --zoom {z} "
              f"{a} -o {T}/r/{n}.png {pcb} >/dev/null 2>&1\n")
    print(f"[{key}] kicad-cli ...", flush=True)
    chroot(s)
    H = HOST_OUT + "/" + key
    F, D = os.path.join(ROOT, fab), os.path.join(ROOT, docs)
    os.makedirs(os.path.join(F, "docs"), exist_ok=True)
    os.makedirs(os.path.join(D, "render"), exist_ok=True)
    if do_fab:
        O, ST, SB = (os.path.join(F, x) for x in ("production_oshpark", "stencil_top", "stencil_bottom"))
        for x in (O, ST, SB):
            shutil.rmtree(x, ignore_errors=True)
        for x in (f"{P}_OSHPark.zip", f"{P}_stencil_top.zip", f"{P}_stencil_bottom.zip"):
            if os.path.exists(os.path.join(F, x)):
                os.remove(os.path.join(F, x))
        os.makedirs(O)
        g = H + "/g"
        ren = {"F_Cu.gtl": "GTL", "In1_Cu.g1": "G2L", "In2_Cu.g2": "G3L", "B_Cu.gbl": "GBL", "F_Mask.gts": "GTS",
               "B_Mask.gbs": "GBS", "F_Silkscreen.gto": "GTO", "B_Silkscreen.gbo": "GBO", "Edge_Cuts.gm1": "GKO"}
        for k, e in ren.items():
            if os.path.exists(f"{g}/{P}-{k}"):
                shutil.copy(f"{g}/{P}-{k}", f"{O}/{P}.{e}")
        shutil.copy(f"{g}/{P}.drl", f"{O}/{P}.XLN")
        zipdir(os.path.join(F, f"{P}_OSHPark.zip"), O)
        for side, src, ext, d in (("top", "F_Paste.gtp", "GTP", ST), ("bottom", "B_Paste.gbp", "GBP", SB)):
            p = f"{H}/s/{P}-{src}"
            if os.path.exists(p) and has_flashes(p):
                os.makedirs(d)
                shutil.copy(p, f"{d}/{P}_stencil_{side}.{ext}")
                shutil.copy(f"{H}/s/{P}-Edge_Cuts.gm1", f"{d}/{P}_outline.GKO")
                zipdir(os.path.join(F, f"{P}_stencil_{side}.zip"), d)
        shutil.copy(f"{H}/positions.csv", os.path.join(F, f"{P}_positions.csv"))
        if os.path.exists(f"{H}/drc.rpt"):
            shutil.copy(f"{H}/drc.rpt", os.path.join(F, f"{P}_drc.rpt"))
        for f in os.listdir(H + "/d"):
            if f.startswith("pcb_"):
                shutil.copy(f"{H}/d/{f}", os.path.join(F, "docs", f"{P}_{f}"))
        if os.path.exists(f"{H}/d/schematic.pdf"):
            shutil.copy(f"{H}/d/schematic.pdf", os.path.join(F, "docs", f"{P}_schematic.pdf"))
    for kind in (() if renders_only else ("hand", "machine")):
        subprocess.run(["pdfunite", f"{H}/d/asm_{kind}_top.pdf", f"{H}/d/asm_{kind}_bot.pdf",
                        os.path.join(F, "docs", f"{P}_assembly_{kind}.pdf")], check=True)
    if not renders_only:
        layer_sheet([(lay, f"{H}/d/L_{lay}.pdf") for lay in cu], f"{P}: copper layers (top view)",
                    os.path.join(D, f"{P}_layers.png"))
    for n in ("top", "bottom", "iso_top", "iso_bottom"):
        crop_png(f"{H}/r/{n}.png", os.path.join(D, "render", f"{P}_render_{n}.png"))
    print(f"[{key}] done: {fab}, {docs}", flush=True)


if __name__ == "__main__":
    ro = "--renders" in sys.argv                       # 3D renders only (6 Dec)
    for k in ([a for a in sys.argv[1:] if not a.startswith("--")] or list(B)):
        release(k, ro)
