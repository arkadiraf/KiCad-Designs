#!/usr/bin/env python3
"""Pico2W_TestBoard BOM for ordering (fabrication/BOM_DigiKey.csv + BOM.md).

Every line of tb_design.BOM gets a manufacturer part number: the parts this board shares with the drone frame / FC /
PicoBalancer reuse those BOMs' choices (Drone_1S_Pico2W/tools/parts.py, PicoBalancer/tools/parts.py); the parts that
are new here come from tb_design.DIGIKEY_NEW. Digi-Key numbers come from the same parts lists; a Yageo resistor not
listed there gets Digi-Key's 311-<value>HRCT-ND pattern (marked "confirm"). Order quantity = board quantity x BOARDS
plus spares for 0603 / 0805 passives; DNP parts are listed with quantity 0.
usage: python3 export_bom.py [boards]    (default 1 board; the BMP581 line keeps the 5 the user orders)"""
import csv
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import tb_design as D                                        # noqa: E402


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DRONE = _load(os.path.join(PRJ, "..", "Drone_1S_Pico2W", "tools", "parts.py"), "drone_parts")
PB = _load(os.path.join(PRJ, "..", "PicoBalancer", "tools", "parts.py"), "pb_parts")
DK = {**{k: v[0] for k, v in PB.DIGIKEY.items()}, **{k: v[0] for k, v in DRONE.DIGIKEY.items()}}

Y, M, TI = "Yageo", "Murata", "Texas Instruments"
# refs of a tb_design.BOM line -> (manufacturer, MPN, note); reused choices name where they come from
MPN = {
    "J1": ("GCT", "USB4105-GF-A", "frame J10"),
    "R1 R2": (Y, "RC0603FR-075K1L", "frame"),
    "U1": (TI, "BQ25606RGER", "frame"),
    "L1": ("Wurth Elektronik", "74438357010", "frame"),
    "C1": ("Samsung", "CL10B105KA8NNNC", "frame; Digi-Key PN to confirm"),
    "C2 C8": (M, "GRM21BR61E106KA73L", "frame"),
    "C3 C4": (M, "GRM21BR61E106KA73L", "frame"),
    "C5": (M, "GRM21BR61E106KA73L", "frame"),
    "C6": (M, "GRM188R61A475KAAJD", "frame (GRM188R61A475KE15D obsolete)"),
    "C7": ("Samsung", "CL10B473KB8NNNC", "47 nF 50 V X7R 0603 (user 2 Dec)"),
    "R3": (Y, "RC0603FR-07240RL", "frame: ICHG 2.82 A"),
    "R4": (Y, "RC0603FR-07150RL", "frame"),
    "R5": (Y, "RC0603FR-075K1L", "frame"),
    "R6": (Y, "RC0603FR-0730KL", "frame"),
    "TH1": ("Semitec", "103AT-2", "frame"),
    "R8": (Y, "RC0603FR-0710KL", "DNP (TH1 fitted)"),
    "D1": ("Lite-On", "LTST-C171KRKT", "frame; Digi-Key PN to confirm"),
    "R7": (Y, "RC0603FR-072K2L", "frame"),
    "SW1": ("Nidec Components", "CUS-12TB", "frame; 12 weeks lead time (Nov 2026)"),
    "R9": (Y, "RC0603JR-070RL", "frame"),
    "R10 R11": (Y, "RC0603FR-07100KL / RC0603FR-071M27L", "DNP: UVLO divider option"),
    "U2": (TI, "TPS22810DBVT", "frame"),
    "C9 C10": ("Taiyo Yuden", "UMK107AB7105KA-T", "1 uF 50 V X7R 0603 (user 2 Dec)"),
    "D2": ("onsemi", "MBR120VLSFT1G", "frame"),
    "U3": ("Raspberry Pi", "SC1633", "Pico 2 W without headers (Mouser, not Digi-Key)"),
    "R12": (Y, "RC0603FR-07100RL", "FC"),
    "R13 R14": (Y, "RC0603FR-074K7L", "FC"),
    "BT1": ("Keystone", "1042", "PicoBalancer"),
    "R15 R16": (Y, "RC0603FR-07100KL", ""),
    "C11": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "U4": ("Bosch Sensortec", "BMI088", "FC"),
    "C12": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "C30": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "C13": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "L2": ("TDK", "MLZ1608N1R0LT000", "FC"),
    "C14": (M, "GRM188R61A475KAAJD", "FC"),
    "U6": ("CEVA", "BNO086", "PicoBalancer"),
    "Y1": ("Epson", "FC-135 32.7680KA-A5", "PicoBalancer"),
    "C15 C16": (M, "GRM1885C1H220JA01D", "PicoBalancer (stock)"),
    "C17 C18 C19": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "R17 R18 R19 R20": (Y, "RC0603FR-0710KL", "PicoBalancer"),
    "R21 R22": (Y, "RC0603FR-074K7L", ""),
    "R23": (Y, "RC0603FR-0710KL", ""),
    "TP1": ("-", "-", "copper test pad, no part"),
    "TP2": ("-", "-", "copper test pad, no part"),
    "P1 P2": ("Samtec", "TMM-110-01-T-S-SM-P-TR", "FC: trim the posts to ~1.9 mm after soldering"),
    "J2": ("JST", "B2B-PH-K-S(LF)(SN)", "frame J8"),
    "J3": ("JST", "BM04B-SRSS-TBT(LF)(SN)", "frame J7 (TBT: peel off the pick-and-place cap)"),
    "U7": (TI, "TPS61235PRWLR", "frame"),
    "L3": ("Wurth Elektronik", "74438357010", "frame"),
    "C20 C21": (M, "GRM21BR61E106KA73L", "frame"),
    "C22 C23 C24": ("Samsung", "CL31B226KPHNFNE", "frame"),
    "R24": (Y, "RC0603FR-07100KL", "frame"),
    "R25": (Y, "RC0603FR-0751KL", "frame: CC 2.44 A"),
    "C25": ("Samsung", "CL10B103KC8NNNC", "10 nF 100 V X7R 0603 (user 2 Dec)"),
    "U8": (TI, "TPS22998RYZR", "frame"),
    "C26": (M, "GRM21BR61E106KA73L", "frame"),
    "R26": (Y, "RC0603JR-070RL", "frame"),
    "R27": (Y, "RC0603FR-07100KL", "frame"),
    "R28": ("Vishay Dale", "WSL25125L000FEA18", "new"),
    "U9": ("Microchip", "MCP6C04T-050E/CHY", "new"),
    "C27": ("Samsung", "CL10B103KC8NNNC", "10 nF 100 V X7R 0603 (user 2 Dec)"),
    "C28": (M, "GRM188R71C104KA01D", "100 nF 16 V X7R 0603 (stock value)"),
    "R29": (Y, "RC0603FR-071KL", ""),
    "C29": (M, "GRM188R72A472KA01D", "new (user 2 Dec)"),
    "U5": ("Bosch Sensortec", "BMP581", "new (user 2 Dec): BMP390 drop-in"),
    "J4": ("Sullins", "PRPC040SAAN-RC", "ESC seat: 1x40 strip cut to 4 + 3 (frame)"),
}
NEW_DK = {mpn: dk for _r, (_m, mpn, dk, _n) in D.DIGIKEY_NEW.items()}
ORDER_FIXED = {"U5": 5}                                      # user 2 Dec: order 5 BMP581


def yageo_dk(mpn):
    """Digi-Key's Yageo RC0603 pattern: 311-<value, 3 significant digits><unit>HRCT-ND (J = 0R: 311-0.0GRCT-ND)."""
    if mpn == "RC0603JR-070RL":
        return "311-0.0GRCT-ND"
    if not mpn.startswith("RC0603FR-07") or "/" in mpn:
        return ""
    v = mpn[len("RC0603FR-07"):-1]
    unit = next((u for u in "KM" if u in v), "")
    num = float(v.replace(unit, ".") if unit else v.replace("R", "."))
    s = f"{num:.2f}" if num < 10 else (f"{num:.1f}" if num < 100 else f"{num:.0f}")
    return f"311-{s}{unit}HRCT-ND"


# common capacitors not in the drone / PicoBalancer lists (Digi-Key numbers from memory: confirm before ordering)
EXTRA_DK = {"GRM188R61A475KAAJD": "490-14373-1-ND", "GRM188R71C104KA01D": "490-1532-1-ND",
            "GRM1885C1H220JA01D": "490-1404-1-ND"}
# chosen by the user (2 Dec, Digi-Key order lines)
USER_DK = {"UMK107AB7105KA-T": "587-3247-1-ND", "CL10B473KB8NNNC": "1276-1063-1-ND", "CL10B103KC8NNNC": "1276-1196-1-ND"}


def dnp_line(refs):
    return all(r in D.DNP for r in refs.split())


def main():
    boards = int((sys.argv[1:] or ["1"])[0])
    rows = []
    for refs, val, _sym, fp, role in D.BOM:
        mfr, mpn, note = MPN[refs]
        rl = refs.split()
        dnp = all(r in D.DNP for r in rl)
        n = 0 if dnp else len(rl)
        dk, conf = NEW_DK.get(mpn) or USER_DK.get(mpn) or DK.get(mpn, ""), ""
        if mpn.startswith("RC0603"):                         # one consistent pattern for every Yageo 0603
            known = dk
            dk = yageo_dk(mpn) or dk
            conf = "" if known == dk else "Digi-Key PN by pattern - confirm"
        if not dk and mpn in EXTRA_DK:
            dk, conf = EXTRA_DK[mpn], "Digi-Key PN from memory - confirm"
        if not dk and mpn not in ("-",) and not dnp_line(refs):
            conf = "pick an active equivalent at Digi-Key (value / package / voltage as in Value)"
        small = fp.split(":")[-1].startswith(("C_0603", "R_0603", "C_0805", "L_0603"))
        order = ORDER_FIXED.get(rl[0], n * boards + (2 if small and n else 0))
        if mpn == "-":
            order = 0
        rows.append(dict(Quantity=n * boards, Order=order, Refs=refs, Value=val, Footprint=fp.split(":")[-1],
                         Manufacturer=mfr, MPN=mpn, DigiKey=dk, Role=role,
                         Note="; ".join(x for x in (("DNP" if dnp else ""), note, conf) if x)))
    os.makedirs(os.path.join(PRJ, "fabrication"), exist_ok=True)
    with open(os.path.join(PRJ, "fabrication", "BOM_DigiKey.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Quantity", "Order quantity", "Manufacturer", "Manufacturer Part Number", "Digi-Key Part Number",
                    "Customer Reference", "Description", "Note"])
        for r in rows:
            w.writerow([r["Quantity"], r["Order"], r["Manufacturer"], r["MPN"], r["DigiKey"], r["Refs"],
                        f'{r["Value"]} ({r["Footprint"]}); {r["Role"]}', r["Note"]])
    with open(os.path.join(PRJ, "fabrication", "BOM.md"), "w") as f:
        f.write(f"# Pico2W_TestBoard BOM ({boards} board{'s' if boards > 1 else ''})\n\n"
                "Generated by `tools/export_bom.py` from `tools/tb_design.py`. Order quantity adds 2 spares to every "
                "0603 / 0805 line; DNP lines order 0. Upload `BOM_DigiKey.csv` to Digi-Key's BOM manager (columns "
                "Order quantity, Digi-Key Part Number, Customer Reference).\n\n"
                "| Qty | Order | Refs | Value | Manufacturer | MPN | Digi-Key | Note |\n|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            f.write(f'| {r["Quantity"]} | {r["Order"]} | {r["Refs"]} | {r["Value"]} | {r["Manufacturer"]} | '
                    f'{r["MPN"]} | {r["DigiKey"]} | {r["Note"]} |\n')
    missing = [r["Refs"] for r in rows if not r["DigiKey"] and r["MPN"] != "-"]
    print(f"BOM: {len(rows)} lines, {sum(r['Quantity'] for r in rows)} parts; no Digi-Key PN: {missing or 'none'}")


if __name__ == "__main__":
    main()
