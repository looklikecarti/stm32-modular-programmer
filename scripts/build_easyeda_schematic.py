#!/usr/bin/env python3
"""Assemble an official EasyEDA Standard schematic JSON (Rev 2.1) for Modular Programmer STM32
using authentic v1.0 & LCSC-fetched symbols/footprints, and run full structural + netlist verification.
"""

from __future__ import annotations

import copy
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARDWARE_DIR = ROOT / "hardware"
V1_SCH_PATH = HARDWARE_DIR / "SCH_Modular-Programmer-STM32_v2.json"
LCSC_PATH = HARDWARE_DIR / "lcsc_symbols_v2.json"
OUT_SCH_PATH = HARDWARE_DIR / "SCH_Modular-Programmer-STM32_v2.json"
DIAG_PNG_PATH = ROOT / "docs" / "_verify_easyeda_layout.png"


class IdGen:
    def __init__(self, start: int = 1000):
        self.n = start
        self.fn = 1

    def gge(self) -> str:
        self.n += 1
        return f"gge{self.n}"

    def flag(self) -> str:
        self.fn += 1
        return f"flag_gge{self.fn}"


def shift_svg_path(path_str: str, dx: float, dy: float) -> str:
    """Shift absolute SVG path commands (M/L/H/V/C/S/Q/T/A) while keeping relative commands and arc radii untouched."""
    tokens = re.findall(r"[A-Za-z]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?", path_str)
    out: list[str] = []
    i = 0
    cmd = ""

    def fmt(v: float) -> str:
        if abs(v - round(v)) < 1e-6:
            return str(int(round(v)))
        return f"{v:.3f}".rstrip("0").rstrip(".")

    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            out.append(cmd)
            i += 1
            if cmd in ("Z", "z"):
                continue
        else:
            # Repeated implicit coordinates follow previous command (M -> L, m -> l)
            if cmd == "M":
                cmd = "L"
            elif cmd == "m":
                cmd = "l"

        if cmd in ("Z", "z"):
            continue

        if cmd in ("m", "l", "t"):
            out.extend([tokens[i], tokens[i + 1]])
            i += 2
        elif cmd in ("h", "v"):
            out.append(tokens[i])
            i += 1
        elif cmd in ("c",):
            out.extend(tokens[i : i + 6])
            i += 6
        elif cmd in ("s", "q"):
            out.extend(tokens[i : i + 4])
            i += 4
        elif cmd == "a":
            out.extend(tokens[i : i + 7])
            i += 7
        elif cmd in ("M", "L", "T"):
            x, y = float(tokens[i]) + dx, float(tokens[i + 1]) + dy
            out.extend([fmt(x), fmt(y)])
            i += 2
        elif cmd == "H":
            x = float(tokens[i]) + dx
            out.append(fmt(x))
            i += 1
        elif cmd == "V":
            y = float(tokens[i]) + dy
            out.append(fmt(y))
            i += 1
        elif cmd == "C":
            for k in range(0, 6, 2):
                out.append(fmt(float(tokens[i + k]) + dx))
                out.append(fmt(float(tokens[i + k + 1]) + dy))
            i += 6
        elif cmd in ("S", "Q"):
            for k in range(0, 4, 2):
                out.append(fmt(float(tokens[i + k]) + dx))
                out.append(fmt(float(tokens[i + k + 1]) + dy))
            i += 4
        elif cmd == "A":
            # A rx ry xrot large sweep x y -> only shift final (x, y)
            out.extend(tokens[i : i + 5])
            out.append(fmt(float(tokens[i + 5]) + dx))
            out.append(fmt(float(tokens[i + 6]) + dy))
            i += 7
        else:
            out.append(tokens[i])
            i += 1

    return " ".join(out)


def fmt_num(v: float) -> str:
    if abs(v - round(v)) < 1e-6:
        return str(int(round(v)))
    return f"{v:.3f}".rstrip("0").rstrip(".")


def shift_subshape(shape: str, dx: float, dy: float, idgen: IdGen) -> str:
    if shape.startswith("P~"):
        segs = shape.split("^^")
        f0 = segs[0].split("~")
        f0[4] = fmt_num(float(f0[4]) + dx)
        f0[5] = fmt_num(float(f0[5]) + dy)
        f0[7] = idgen.gge()
        segs[0] = "~".join(f0)
        if len(segs) > 1 and "~" in segs[1]:
            dxy = segs[1].split("~")
            segs[1] = f"{fmt_num(float(dxy[0]) + dx)}~{fmt_num(float(dxy[1]) + dy)}"
        if len(segs) > 2 and segs[2]:
            s2 = segs[2].split("~")
            s2[0] = shift_svg_path(s2[0], dx, dy)
            segs[2] = "~".join(s2)
        for idx in (3, 4):
            if len(segs) > idx and segs[idx]:
                si = segs[idx].split("~")
                if len(si) > 2 and si[1] and si[2]:
                    si[1] = fmt_num(float(si[1]) + dx)
                    si[2] = fmt_num(float(si[2]) + dy)
                segs[idx] = "~".join(si)
        if len(segs) > 5 and segs[5]:
            s5 = segs[5].split("~")
            if len(s5) > 2 and s5[1] and s5[2]:
                s5[1] = fmt_num(float(s5[1]) + dx)
                s5[2] = fmt_num(float(s5[2]) + dy)
            segs[5] = "~".join(s5)
        if len(segs) > 6 and segs[6]:
            s6 = segs[6].split("~")
            if len(s6) > 1 and s6[1]:
                s6[1] = shift_svg_path(s6[1], dx, dy)
            segs[6] = "~".join(s6)
        return "^^".join(segs)

    if shape.startswith("T~"):
        tf = shape.split("~")
        tf[2] = fmt_num(float(tf[2]) + dx)
        tf[3] = fmt_num(float(tf[3]) + dy)
        if len(tf) > 15:
            tf[15] = idgen.gge()
        return "~".join(tf)

    if shape.startswith(("PL~", "PG~")):
        pf = shape.split("~")
        coords = [float(x) for x in pf[1].split()]
        shifted = []
        for k in range(0, len(coords) - 1, 2):
            shifted.append(fmt_num(coords[k] + dx))
            shifted.append(fmt_num(coords[k + 1] + dy))
        pf[1] = " ".join(shifted)
        if len(pf) > 6:
            pf[6] = idgen.gge()
        return "~".join(pf)

    if shape.startswith("PT~"):
        pf = shape.split("~")
        pf[1] = shift_svg_path(pf[1], dx, dy)
        if len(pf) > 6:
            pf[6] = idgen.gge()
        return "~".join(pf)

    if shape.startswith("A~"):
        af = shape.split("~")
        af[1] = shift_svg_path(af[1], dx, dy)
        if len(af) > 6:
            af[6] = idgen.gge()
        return "~".join(af)

    if shape.startswith("R~"):
        rf = shape.split("~")
        rf[1] = fmt_num(float(rf[1]) + dx)
        rf[2] = fmt_num(float(rf[2]) + dy)
        if len(rf) > 11:
            rf[11] = idgen.gge()
        return "~".join(rf)

    if shape.startswith("E~"):
        ef = shape.split("~")
        ef[1] = fmt_num(float(ef[1]) + dx)
        ef[2] = fmt_num(float(ef[2]) + dy)
        if len(ef) > 9:
            ef[9] = idgen.gge()
        return "~".join(ef)

    if shape.startswith("C~"):
        cf = shape.split("~")
        cf[1] = fmt_num(float(cf[1]) + dx)
        cf[2] = fmt_num(float(cf[2]) + dy)
        if len(cf) > 7:
            cf[7] = idgen.gge()
        return "~".join(cf)

    if shape.startswith("Pimage~"):
        imf = shape.split("~")
        imf[3] = idgen.gge()
        imf[5] = fmt_num(float(imf[5]) + dx)
        imf[6] = fmt_num(float(imf[6]) + dy)
        return "~".join(imf)

    raise ValueError(f"Unsupported EasyEDA subshape: {shape[:60]}")


def make_text(mark: str, x: float, y: float, text: str, idgen: IdGen,
              color: str = "#000080", font_size: str = "", show: str = "1",
              anchor: str = "start", tag: str = "pinpart", rot: str = "0") -> str:
    return f"T~{mark}~{fmt_num(x)}~{fmt_num(y)}~{rot}~{color}~Arial~{font_size}~~~~comment~{text}~{show}~{anchor}~{idgen.gge()}~0~{tag}"


def extract_pin_map(lib_str: str) -> dict[str, tuple[float, float]]:
    pins: dict[str, tuple[float, float]] = {}
    for p in lib_str.split("#@$")[1:]:
        if p.startswith("P~"):
            segs = p.split("^^")
            f0 = segs[0].split("~")
            num = f0[3]
            if len(segs) > 4 and len(segs[4].split("~")) > 4 and segs[4].split("~")[4]:
                num = segs[4].split("~")[4]
            if len(segs) > 1 and "~" in segs[1]:
                xy = segs[1].split("~")
                px, py = float(xy[0]), float(xy[1])
            else:
                px, py = float(f0[4]), float(f0[5])
            pins[num] = (px, py)
    return pins


def place_from_v1(tmpl: str, tx: float, ty: float, des: str, val: str, idgen: IdGen,
                  des_pos: tuple[float, float] | None = None,
                  val_pos: tuple[float, float] | None = None,
                  extra_cpara: dict[str, str] | None = None) -> tuple[str, dict[str, tuple[float, float]]]:
    parts = tmpl.split("#@$")
    hdr = parts[0].split("~")
    ox, oy = float(hdr[1]), float(hdr[2])
    dx, dy = tx - ox, ty - oy
    hdr[1] = fmt_num(tx)
    hdr[2] = fmt_num(ty)
    if extra_cpara:
        kv = hdr[3].split("`")
        mp = {kv[i]: kv[i + 1] for i in range(0, len(kv) - 1, 2)}
        mp.update(extra_cpara)
        hdr[3] = "`".join(f"{k}`{v}" for k, v in mp.items())
    hdr[6] = idgen.gge()
    if len(hdr) > 10 and hdr[10]:
        hdr[10] = idgen.gge()

    new_parts = ["~".join(hdr)]
    for sub in parts[1:]:
        s = shift_subshape(sub, dx, dy, idgen)
        if s.startswith("T~"):
            tf = s.split("~")
            if tf[1] == "P":
                tf[12] = des
                tf[13] = "1"
                if des_pos:
                    tf[2], tf[3] = fmt_num(des_pos[0]), fmt_num(des_pos[1])
            elif tf[1] == "N":
                tf[12] = val
                tf[13] = "1"
                if val_pos:
                    tf[2], tf[3] = fmt_num(val_pos[0]), fmt_num(val_pos[1])
            s = "~".join(tf)
        new_parts.append(s)

    lib = "#@$".join(new_parts)
    return lib, extract_pin_map(lib)


def place_from_lcsc(comp: dict, tx: float, ty: float, des: str, val: str, idgen: IdGen,
                    des_pos: tuple[float, float], val_pos: tuple[float, float],
                    des_anchor: str = "start", val_anchor: str = "start") -> tuple[str, dict[str, tuple[float, float]]]:
    ds = comp["dataStr"]
    head = ds["head"]
    ox, oy = float(head.get("x", 0)), float(head.get("y", 0))
    dx, dy = tx - ox, ty - oy

    c_para = dict(head.get("c_para", {}))
    if "pre" in c_para:
        c_para["spicePre"] = c_para.pop("pre").rstrip("?")
    c_para.setdefault("spiceSymbolName", str(comp.get("title", val)).replace("~", "-"))
    pkg = comp.get("packageDetail", {})
    if pkg.get("title") and not c_para.get("package"):
        c_para["package"] = pkg["title"]
    c_para_str = "`".join(f"{k}`{v}" for k, v in c_para.items())
    uuid = comp["uuid"]
    puuid = pkg.get("uuid", "")

    hdr = f"LIB~{fmt_num(tx)}~{fmt_num(ty)}~{c_para_str}~~0~{idgen.gge()}~{puuid}~{uuid}~0~{idgen.gge()}~yes~yes~~1734048000~"
    parts = [
        hdr,
        make_text("N", val_pos[0], val_pos[1], val, idgen, anchor=val_anchor),
        make_text("P", des_pos[0], des_pos[1], des, idgen, anchor=des_anchor),
    ]
    for sub in ds["shape"]:
        parts.append(shift_subshape(sub, dx, dy, idgen))
    lib = "#@$".join(parts)
    return lib, extract_pin_map(lib)


def wire(x1: float, y1: float, x2: float, y2: float, idgen: IdGen) -> str:
    return f"W~{fmt_num(x1)} {fmt_num(y1)} {fmt_num(x2)} {fmt_num(y2)}~#008800~1~0~none~{idgen.gge()}~0"


def polywire(pts: list[tuple[float, float]], idgen: IdGen) -> str:
    flat = " ".join(f"{fmt_num(x)} {fmt_num(y)}" for x, y in pts)
    return f"W~{flat}~#008800~1~0~none~{idgen.gge()}~0"


def junction(x: float, y: float, idgen: IdGen) -> str:
    return f"J~{fmt_num(x)}~{fmt_num(y)}~2.5~#CC0000~{idgen.gge()}~0"


def gnd_flag(x: float, y: float, idgen: IdGen) -> str:
    # Exact EasyEDA gNd flag template from v1.0 (connection point at (x, y) top)
    tx, ty = x - 13, y + 24
    rx, ry = x - 10, y + 10
    return (
        f"F~part_netLabel_gNd~{fmt_num(x)}~{fmt_num(y)}~0~{idgen.gge()}~~0^^"
        f"{fmt_num(x)}~{fmt_num(y)}^^"
        f"GND~#000000~{fmt_num(tx)}~{fmt_num(ty)}~0~start~1~Times New Roman~9pt~{idgen.flag()}^^"
        f"R~{fmt_num(rx)}~{fmt_num(ry)}~~~20~1~#000000~1~0~#000000~{idgen.gge()}~0~^^"
        f"PL~{fmt_num(x)} {fmt_num(y)} {fmt_num(x)} {fmt_num(y+10)}~#000000~1~0~transparent~{idgen.gge()}~0"
    )


def netport(x: float, y: float, name: str, side: str, idgen: IdGen, color: str = "#0000FF") -> str:
    """EasyEDA netPort flag.
    side='right': wire tip at (x, y), flag & text extend RIGHT (+x).
    side='left': wire tip at (x, y), flag & text extend LEFT (-x).
    """
    if side == "right":
        poly = f"{fmt_num(x)} {fmt_num(y)} {fmt_num(x+5)} {fmt_num(y-5)} {fmt_num(x+20)} {fmt_num(y-5)} {fmt_num(x+20)} {fmt_num(y+5)} {fmt_num(x+5)} {fmt_num(y+5)} {fmt_num(x)} {fmt_num(y)}"
        tx, ty = x + 23, y + 3.5
        rot = "180"
        anchor = "start"
    elif side == "left":
        poly = f"{fmt_num(x)} {fmt_num(y)} {fmt_num(x-5)} {fmt_num(y+5)} {fmt_num(x-20)} {fmt_num(y+5)} {fmt_num(x-20)} {fmt_num(y-5)} {fmt_num(x-5)} {fmt_num(y-5)} {fmt_num(x)} {fmt_num(y)}"
        tx, ty = x - 23 - 6.2 * len(name), y + 3.5
        rot = "0"
        anchor = "start"
    else:
        raise ValueError(side)
    return (
        f"F~part_netLabel_netPort~{fmt_num(x)}~{fmt_num(y)}~{rot}~{idgen.gge()}~~0^^"
        f"{fmt_num(x)}~{fmt_num(y)}^^"
        f"{name}~{color}~{fmt_num(tx)}~{fmt_num(ty)}~0~{anchor}~1~Times New Roman~8pt~{idgen.flag()}^^"
        f"PL~{poly}~{color}~1~0~transparent~{idgen.gge()}~0"
    )


def make_sheet_frame(v1_frame: str, idgen: IdGen) -> str:
    """Build a clean 1720 x 1180 EasyEDA schematic sheet frame with bottom-right title block."""
    w, h = 1720, 1180
    # Sheet occupies x=[0, 1720], y=[-1180, 0]
    parts = [
        f"LIB~0~-{h}~package`NONE`Manufacturer Part`?`spicePre`.`~~0~frame_lib_1~~~0~{idgen.gge()}~yes~yes~~~",
        make_text("N", 860, -h - 4, "A", idgen, show="0"),
        make_text("P", 860, -h - 14, "A", idgen, show="0"),
        f"R~0~-{h}~~~{w}~{h}~#880000~1~0~none~{idgen.gge()}~0~",
        f"R~10~-{h-10}~~~{w-20}~{h-20}~#880000~1~0~none~{idgen.gge()}~0~",
    ]
    # Grid ticks 1..6 and A..D
    for idx in range(1, 7):
        xm = 10 + (idx - 0.5) * ((w - 20) / 6)
        parts.append(make_text("L", xm, -h + 8, str(idx), idgen, color="#880000", font_size="8pt", anchor="middle", tag="frame_tick"))
        parts.append(make_text("L", xm, -2, str(idx), idgen, color="#880000", font_size="8pt", anchor="middle", tag="frame_tick"))
        if idx < 6:
            xt = 10 + idx * ((w - 20) / 6)
            parts.append(f"PL~{fmt_num(xt)} -{h} {fmt_num(xt)} -{h-10}~#880000~1~0~none~{idgen.gge()}~0")
            parts.append(f"PL~{fmt_num(xt)} -10 {fmt_num(xt)} 0~#880000~1~0~none~{idgen.gge()}~0")
    for idx, ch in enumerate(["A", "B", "C", "D"]):
        ym = -h + 10 + (idx + 0.5) * ((h - 20) / 4)
        parts.append(make_text("L", 5, ym + 3, ch, idgen, color="#880000", font_size="8pt", anchor="middle", tag="frame_tick"))
        parts.append(make_text("L", w - 5, ym + 3, ch, idgen, color="#880000", font_size="8pt", anchor="middle", tag="frame_tick"))
        if idx < 3:
            yt = -h + 10 + (idx + 1) * ((h - 20) / 4)
            parts.append(f"PL~0 {fmt_num(yt)} 10 {fmt_num(yt)}~#880000~1~0~none~{idgen.gge()}~0")
            parts.append(f"PL~{w-10} {fmt_num(yt)} {w} {fmt_num(yt)}~#880000~1~0~none~{idgen.gge()}~0")

    # Title block at bottom-right: x=[1260, 1710], y=[-95, -10]
    tx1, tx2, ty1, ty2 = 1260, 1710, -95, -10
    parts.append(f"R~{tx1}~{ty1}~~~{tx2-tx1}~{ty2-ty1}~#880000~1~0~none~{idgen.gge()}~0~")
    parts.append(f"PL~{tx1} -55 {tx2} -55~#880000~1~0~none~{idgen.gge()}~0")
    parts.append(f"PL~1365 -32 {tx2} -32~#880000~1~0~none~{idgen.gge()}~0")
    parts.append(f"PL~1365 -55 1365 -10~#880000~1~0~none~{idgen.gge()}~0")
    parts.append(f"PL~1625 -95 1625 -32~#880000~1~0~none~{idgen.gge()}~0")
    parts.append(make_text("L", 1266, -78, "TITLE:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1315, -67, "Modular Programmer STM32 v2", idgen, color="#0000FF", font_size="10pt", tag="frame_title"))
    parts.append(make_text("L", 1630, -68, "REV:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1668, -68, "2.1", idgen, color="#0000FF", font_size="9pt", tag="frame_version"))
    parts.append(make_text("L", 1372, -38, "Company:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1438, -38, "SPbPU IEiT NIR", idgen, color="#0000FF", font_size="9pt", tag="frame_company"))
    parts.append(make_text("L", 1630, -38, "Sheet:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1672, -38, "1/1", idgen, color="#0000FF", font_size="9pt", tag="frame_sheet"))
    parts.append(make_text("L", 1372, -16, "Date:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1412, -16, "2026-12-13", idgen, color="#0000FF", font_size="9pt", tag="frame_date"))
    parts.append(make_text("L", 1515, -16, "Drawn By:", idgen, color="#880000", font_size="8pt"))
    parts.append(make_text("L", 1580, -16, "looklikecarti", idgen, color="#0000FF", font_size="9pt", tag="frame_drawn"))
    parts.append(make_text("L", 1266, -30, "STM32F103C8T6", idgen, color="#000080", font_size="8pt"))
    return "#@$".join(parts)


def make_block_box(x1: float, y1: float, x2: float, y2: float, title: str, idgen: IdGen) -> list[str]:
    """Graphical dashed block frame emitted as top-level R~ and T~L~ shapes (never a LIB~ component)."""
    hdr_h = 26
    return [
        f"R~{fmt_num(x1)}~{fmt_num(y1)}~~~{fmt_num(x2-x1)}~{fmt_num(y2-y1)}~#99B3CC~1~1~none~{idgen.gge()}~0~",
        f"R~{fmt_num(x1)}~{fmt_num(y1)}~~~{fmt_num(x2-x1)}~{hdr_h}~#99B3CC~1~0~#EEF4FA~{idgen.gge()}~0~",
        make_text("L", x1 + 10, y1 + 18, title, idgen, color="#000080", font_size="10pt", tag="block_title"),
    ]


def build():
    v1 = json.loads(V1_SCH_PATH.read_text(encoding="utf-8"))
    lcsc = json.loads(LCSC_PATH.read_text(encoding="utf-8"))

    v1_shapes = v1["schematics"][0]["dataStr"]["shape"]
    tmpl = {}
    for s in v1_shapes:
        if not isinstance(s, str) or not s.startswith("LIB~"):
            continue
        if "frame_lib_1" in s:
            tmpl["frame"] = s
        elif "STM32F103C8T6" in s:
            tmpl["U1"] = s
        elif "473521001" in s:
            tmpl["SD"] = s
        elif "C77761" in s:
            tmpl["H1"] = s
        elif "C49234125" in s:
            tmpl["SW"] = s
        elif "C72044" in s:
            tmpl["LED_R"] = s
        elif "C72043" in s:
            tmpl["LED_G"] = s
        elif "R_0603_US" in s and "~90~0~" in s:
            tmpl["R_V"] = s
        elif "R_0603_US" in s and "~~0~" in s:
            tmpl["R_H"] = s
        elif "C_0603_US" in s:
            tmpl["C_V"] = s

    assert len(tmpl) == 10, f"Missing v1 templates: {tmpl.keys()}"

    idgen = IdGen(start=2000)
    shapes: list[str] = [make_sheet_frame(tmpl["frame"], idgen)]

    # Block outlines (visual grouping only, spicePre='.')
    shapes += make_block_box(25, -1155, 885, -735, "1. POWER: USB-C + TP4056 + POWER-PATH + AP2112K-3.3", idgen)
    shapes += make_block_box(25, -720, 885, -25, "2. MCU: STM32F103C8T6 + HSE 8MHz + RESET + BOOT + DECOUPLING + USB", idgen)
    shapes += make_block_box(900, -1155, 1690, -735, "3. MICROSD CARD SLOT (MOLEX 473521001 SPI1 + PULL-UPS + DECOUPLING)", idgen)
    shapes += make_block_box(900, -720, 1690, -385, "4. TARGET PROGRAMMING INTERFACES (SWD + UART) & SELF SWD", idgen)
    shapes += make_block_box(900, -370, 1245, -25, "5. CONTROLS & STATUS LEDS", idgen)

    # Helpers to append resistors & caps cleanly
    def add_r_h(cx: float, cy: float, des: str, val: str, dy_lbl: float = -8):
        lib, pins = place_from_v1(tmpl["R_H"], cx, cy, des, val, idgen,
                                  des_pos=(cx - 18, cy + dy_lbl), val_pos=(cx + 4, cy + dy_lbl))
        shapes.append(lib)
        return pins  # "1"=(cx-20, cy), "2"=(cx+20, cy)

    def add_r_v(cx: float, cy: float, des: str, val: str, dx_lbl: float = 8):
        lib, pins = place_from_v1(tmpl["R_V"], cx, cy, des, val, idgen,
                                  des_pos=(cx + dx_lbl, cy + 3), val_pos=(cx + dx_lbl, cy + 12))
        shapes.append(lib)
        return pins  # "1"=(cx, cy+20), "2"=(cx, cy-20)

    def add_c_v(cx: float, cy: float, des: str, val: str, dx_lbl: float = 10):
        lib, pins = place_from_v1(tmpl["C_V"], cx, cy, des, val, idgen,
                                  des_pos=(cx + dx_lbl, cy + 3), val_pos=(cx + dx_lbl, cy + 12))
        shapes.append(lib)
        return pins  # "1"=(cx, cy+20), "2"=(cx, cy-20)

    # =========================================================================
    # BLOCK 1: POWER (x=25..885, y=-1155..-735)
    # =========================================================================
    # J1: USB-C TYPE-C-31-M-12 (C165948)
    j1_lib, j1 = place_from_lcsc(lcsc["C165948"], 255, -965, "J1", "TYPE-C-31-M-12", idgen,
                                 des_pos=(235, -1045), val_pos=(235, -1035))
    shapes.append(j1_lib)
    # Left pins at x=220: A1B12(-1020), A4B9(-1010), B8(-1000), A5(-990), B7(-980), A6(-970), A7(-960), B6(-950), A8(-940), B5(-930), B4A9(-920), B1A12(-910)
    # Right pins EH 1..4 at x=290
    # A1B12 GND -> GND
    shapes.append(polywire([j1["A1B12"], (185, -1020), (185, -1045)], idgen))
    shapes.append(gnd_flag(185, -1045, idgen))
    # A4B9 VBUS -> +5V_USB
    shapes.append(polywire([j1["A4B9"], (140, -1010), (140, -1035)], idgen))
    shapes.append(netport(140, -1035, "+5V_USB", "left", idgen, color="#CC0000"))
    # A5 CC1 -> R_CC1 (5.1k) -> GND
    rcc1 = add_r_h(150, -990, "R_CC1", "5.1k")
    shapes.append(wire(*j1["A5"], *rcc1["2"], idgen))
    shapes.append(polywire([rcc1["1"], (55, -990), (55, -885)], idgen))
    # B7 DN2 & A7 DN1 -> USB_DM_CON
    shapes.append(polywire([j1["B7"], (195, -980), (195, -960)], idgen))
    shapes.append(wire(*j1["A7"], 150, -960, idgen))
    shapes.append(junction(195, -960, idgen))
    shapes.append(netport(150, -960, "USB_DM_CON", "left", idgen))
    # A6 DP1 & B6 DP2 -> USB_DP_CON (at y=-945, avoiding -940 A8)
    shapes.append(polywire([j1["A6"], (175, -970), (175, -945), (150, -945)], idgen))
    shapes.append(wire(*j1["B6"], 175, -950, idgen))
    shapes.append(junction(175, -950, idgen))
    shapes.append(netport(150, -945, "USB_DP_CON", "left", idgen))
    # B5 CC2 -> R_CC2 (5.1k) -> GND (at y=-915)
    rcc2 = add_r_h(100, -915, "R_CC2", "5.1k")
    shapes.append(polywire([j1["B5"], (195, -930), (195, -915), rcc2["2"]], idgen))
    shapes.append(polywire([rcc2["1"], (55, -915)], idgen))
    shapes.append(junction(55, -915, idgen))
    shapes.append(gnd_flag(55, -885, idgen))
    # B4A9 VBUS -> +5V_USB (route down below B1A12)
    shapes.append(polywire([j1["B4A9"], (210, -920), (210, -880), (150, -880)], idgen))
    shapes.append(netport(150, -880, "+5V_USB", "left", idgen, color="#CC0000"))
    # B1A12 GND -> GND
    shapes.append(polywire([j1["B1A12"], (195, -910), (195, -860)], idgen))
    shapes.append(gnd_flag(195, -860, idgen))
    # EH 1..4 -> GND
    for eh in ["1", "2", "3", "4"]:
        shapes.append(wire(*j1[eh], 305, j1[eh][1], idgen))
        if eh in ("1", "2", "3"):
            shapes.append(junction(305, j1[eh][1], idgen))
    shapes.append(polywire([(305, j1["4"][1]), (305, -885)], idgen))
    shapes.append(gnd_flag(305, -885, idgen))

    # U3: TP4056 (C16581) at (470, -965)
    u3_lib, u3 = place_from_lcsc(lcsc["C16581"], 470, -965, "U3", "TP4056", idgen,
                                 des_pos=(435, -1055), val_pos=(470, -1055))
    shapes.append(u3_lib)
    # 4 VCC & 8 CE -> +5V_USB + C4 (10u) -> GND
    shapes.append(polywire([u3["4"], (350, -1025), (350, -1050)], idgen))
    shapes.append(netport(350, -1050, "+5V_USB", "left", idgen, color="#CC0000"))
    shapes.append(polywire([u3["8"], (350, -995), (350, -1025)], idgen))
    shapes.append(junction(350, -1025, idgen))
    c4 = add_c_v(375, -1005, "C4", "10u", dx_lbl=8)
    shapes.append(wire(*c4["2"], 375, -1025, idgen))
    shapes.append(junction(375, -1025, idgen))
    shapes.append(polywire([c4["1"], (375, -960)], idgen))
    shapes.append(gnd_flag(375, -960, idgen))
    # 7 CHRG# & 6 STDBY# -> TP_CHRG / TP_STDBY
    shapes.append(wire(*u3["7"], 390, -965, idgen))
    shapes.append(netport(390, -965, "TP_CHRG", "left", idgen))
    shapes.append(wire(*u3["6"], 390, -935, idgen))
    shapes.append(netport(390, -935, "TP_STDBY", "left", idgen))
    # 3 GND -> GND
    shapes.append(wire(*u3["3"], 470, -865, idgen))
    shapes.append(gnd_flag(470, -865, idgen))
    # 2 PROG -> R_PROG (3.3k) -> GND
    rprog = add_r_v(538, -895, "R_PROG", "3.3k", dx_lbl=-32)
    shapes.append(polywire([u3["2"], (538, -935), rprog["2"]], idgen))
    shapes.append(wire(*rprog["1"], 538, -855, idgen))
    shapes.append(gnd_flag(538, -855, idgen))
    # 9 EP & 1 TEMP -> GND (past x=545 at x=555)
    shapes.append(polywire([u3["9"], (555, -990), (555, -885)], idgen))
    shapes.append(wire(*u3["1"], 555, -965, idgen))
    shapes.append(junction(555, -965, idgen))
    shapes.append(gnd_flag(555, -885, idgen))
    # 5 BAT -> VBAT_LI + C5 (10u) + J_BAT
    shapes.append(wire(*u3["5"], 595, -1025, idgen))
    c5 = add_c_v(575, -990, "C5", "10u", dx_lbl=-26)
    shapes.append(wire(*c5["2"], 575, -1025, idgen))
    shapes.append(junction(575, -1025, idgen))
    shapes.append(wire(*c5["1"], 575, -955, idgen))
    shapes.append(gnd_flag(575, -955, idgen))
    jbat_lib, jbat = place_from_lcsc(lcsc["C131337"], 620, -1010, "J_BAT", "B2B-PH-K-S", idgen,
                                     des_pos=(595, -1042), val_pos=(595, -1033))
    shapes.append(jbat_lib)
    shapes.append(polywire([(595, -1025), (650, -1025), (650, -1020), jbat["1"]], idgen))
    shapes.append(wire(650, -1025, 650, -1060, idgen))
    shapes.append(junction(650, -1025, idgen))
    shapes.append(netport(650, -1060, "VBAT_LI", "right", idgen, color="#CC0000"))
    shapes.append(polywire([jbat["2"], (660, -1000), (660, -965)], idgen))
    shapes.append(gnd_flag(660, -965, idgen))

    # LED3 (CHRG) & LED4 (FULL) in open bottom-left of Block 1 (x=100..280, y=-830..-770)
    # LED Pin 2=K (left), Pin 1=A (right); R24/R25 on right -> +5V_USB
    led3_lib, led3 = place_from_v1(tmpl["LED_R"], 180, -810, "LED3", "LED_CHRG_R", idgen,
                                   des_pos=(168, -828), val_pos=(168, -819))
    shapes.append(led3_lib)
    r24 = add_r_h(245, -810, "R24", "1k")
    shapes.append(wire(*led3["2"], 135, -810, idgen))
    shapes.append(netport(135, -810, "TP_CHRG", "left", idgen))
    shapes.append(wire(*led3["1"], *r24["1"], idgen))
    shapes.append(wire(*r24["2"], 280, -810, idgen))
    shapes.append(netport(280, -810, "+5V_USB", "right", idgen, color="#CC0000"))

    led4_lib, led4 = place_from_v1(tmpl["LED_G"], 180, -765, "LED4", "LED_FULL_G", idgen,
                                   des_pos=(168, -783), val_pos=(168, -774))
    shapes.append(led4_lib)
    r25 = add_r_h(245, -765, "R25", "1k")
    shapes.append(wire(*led4["2"], 135, -765, idgen))
    shapes.append(netport(135, -765, "TP_STDBY", "left", idgen))
    shapes.append(wire(*led4["1"], *r25["1"], idgen))
    shapes.append(wire(*r25["2"], 280, -765, idgen))
    shapes.append(netport(280, -765, "+5V_USB", "right", idgen, color="#CC0000"))

    # Power-Path: D1 (B5819W, C8598) + Q1 (AO3401A, C15127) + R_G (5.1k)
    # Remember: D1 Pin 1=K (-, left), Pin 2=A (+, right)
    d1_lib, d1 = place_from_lcsc(lcsc["C8598"], 745, -1095, "D1", "B5819W", idgen,
                                 des_pos=(730, -1122), val_pos=(730, -1112))
    shapes.append(d1_lib)
    shapes.append(polywire([d1["2"], (765, -1095), (765, -1122)], idgen))
    shapes.append(netport(765, -1122, "+5V_USB", "right", idgen, color="#CC0000"))
    shapes.append(wire(*d1["1"], 705, -1095, idgen))
    shapes.append(netport(705, -1095, "VSYS", "left", idgen, color="#CC0000"))

    # Q1 AO3401A: 1=G (left), 3=D (top), 2=S (bottom)
    q1_lib, q1 = place_from_lcsc(lcsc["C15127"], 730, -1005, "Q1", "AO3401A", idgen,
                                 des_pos=(745, -1015), val_pos=(745, -1005))
    shapes.append(q1_lib)
    # 3=D -> VBAT_LI
    shapes.append(polywire([q1["3"], (740, -1025), (740, -1055)], idgen))
    shapes.append(netport(740, -1055, "VBAT_LI", "right", idgen, color="#CC0000"))
    # 2=S -> VSYS
    shapes.append(polywire([q1["2"], (740, -985), (740, -965), (765, -965)], idgen))
    shapes.append(netport(765, -965, "VSYS", "right", idgen, color="#CC0000"))
    # 1=G -> +5V_USB (routed up to -1065 so flag stays clear of J_BAT!) + R_G (5.1k) -> GND
    shapes.append(polywire([q1["1"], (705, -1005), (705, -1065)], idgen))
    shapes.append(netport(705, -1065, "+5V_USB", "left", idgen, color="#CC0000"))
    rg = add_r_v(710, -975, "R_G", "5.1k", dx_lbl=-28)
    shapes.append(polywire([(710, -1005), rg["2"]], idgen))
    shapes.append(junction(710, -1005, idgen))
    shapes.append(wire(*rg["1"], 710, -940, idgen))
    shapes.append(gnd_flag(710, -940, idgen))

    # SW_PWR: MSK12C02 (C431540) at (820, -1015): 1=VSYS, 2=LDO_EN, 3=GND, 4=GND
    swp_lib, swp = place_from_lcsc(lcsc["C431540"], 820, -1015, "SW_PWR", "MSK12C02", idgen,
                                   des_pos=(805, -1108), val_pos=(805, -1095))
    shapes.append(swp_lib)
    shapes.append(polywire([swp["1"], (800, -1060), (780, -1060)], idgen))
    shapes.append(netport(780, -1060, "VSYS", "left", idgen, color="#CC0000"))
    shapes.append(polywire([swp["2"], (830, -1065), (845, -1065)], idgen))
    shapes.append(netport(845, -1065, "LDO_EN", "right", idgen))
    shapes.append(polywire([swp["3"], (840, -1045), (855, -1045), (855, -1015), swp["4"]], idgen))
    shapes.append(wire(855, -1015, 855, -990, idgen))
    shapes.append(junction(855, -1015, idgen))
    shapes.append(gnd_flag(855, -990, idgen))

    # U2: AP2112K-3.3TRG1 (C51118) at (765, -860): left 1=VIN(-870), 2=GND(-860), 3=EN(-850); right 5=VOUT(-870), 4=NC(-850)
    u2_lib, u2 = place_from_lcsc(lcsc["C51118"], 765, -860, "U2", "AP2112K-3.3TRG1", idgen,
                                 des_pos=(730, -900), val_pos=(730, -890))
    shapes.append(u2_lib)
    # 1 VIN -> VSYS + C1 (10u) -> GND
    shapes.append(polywire([u2["1"], (665, -870), (665, -905)], idgen))
    shapes.append(netport(665, -905, "VSYS", "left", idgen, color="#CC0000"))
    c1 = add_c_v(685, -835, "C1", "10u", dx_lbl=-26)
    shapes.append(polywire([(685, -870), c1["2"]], idgen))
    shapes.append(junction(685, -870, idgen))
    shapes.append(wire(*c1["1"], 685, -795, idgen))
    shapes.append(gnd_flag(685, -795, idgen))
    # 2 GND -> GND (stops at x=702, above y=-850)
    shapes.append(polywire([u2["2"], (702, -860), (702, -810)], idgen))
    shapes.append(gnd_flag(702, -810, idgen))
    # 3 EN -> LDO_EN + R_EN (100k) -> GND (goes DOWN at x=718, right of 702!)
    shapes.append(polywire([u2["3"], (718, -850), (718, -835), (745, -835)], idgen))
    shapes.append(netport(745, -835, "LDO_EN", "right", idgen))
    ren = add_r_v(725, -800, "R_EN", "100k", dx_lbl=8)
    shapes.append(polywire([(725, -835), ren["2"]], idgen))
    shapes.append(junction(725, -835, idgen))
    shapes.append(wire(*ren["1"], 725, -765, idgen))
    shapes.append(gnd_flag(725, -765, idgen))
    # 5 VOUT -> +3V3 + C2 (10u) + C6 (100n) -> GND
    shapes.append(wire(*u2["5"], 860, -870, idgen))
    shapes.append(wire(830, -870, 830, -905, idgen))
    shapes.append(junction(830, -870, idgen))
    shapes.append(netport(830, -905, "+3V3", "right", idgen, color="#CC0000"))
    c2 = add_c_v(825, -835, "C2", "10u", dx_lbl=8)
    c6 = add_c_v(860, -835, "C6", "100n", dx_lbl=8)
    shapes.append(wire(*c2["2"], 825, -870, idgen))
    shapes.append(junction(825, -870, idgen))
    shapes.append(wire(*c6["2"], 860, -870, idgen))
    shapes.append(polywire([c2["1"], (825, -805), (860, -805), c6["1"]], idgen))
    shapes.append(wire(842, -805, 842, -775, idgen))
    shapes.append(junction(842, -805, idgen))
    shapes.append(gnd_flag(842, -775, idgen))

    # =========================================================================
    # BLOCK 2: MCU STM32F103C8T6 (x=25..885, y=-720..-25)
    # =========================================================================
    u1_lib, u1 = place_from_v1(tmpl["U1"], 470, -395, "U1", "STM32F103C8T6", idgen,
                               des_pos=(455, -535), val_pos=(455, -525))
    shapes.append(u1_lib)

    # Decoupling cap bank C11..C15 at top-left of Block 2 (x=80..260, y=-630)
    shapes.append(polywire([(80, -650), (260, -650)], idgen))
    shapes.append(netport(80, -650, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(polywire([(80, -610), (260, -610)], idgen))
    for cx, des, val in [(90, "C11", "100n"), (130, "C12", "100n"), (170, "C13", "100n"), (210, "C14", "100n"), (250, "C15", "1u")]:
        c = add_c_v(cx, -630, des, val, dx_lbl=8)
        shapes.append(wire(*c["2"], cx, -650, idgen))
        shapes.append(wire(*c["1"], cx, -610, idgen))
        shapes.append(junction(cx, -650, idgen))
        shapes.append(junction(cx, -610, idgen))
    shapes.append(wire(170, -610, 170, -585, idgen))
    shapes.append(gnd_flag(170, -585, idgen))

    # Left pins Power: 1 VBAT (-510), 9 VDDA (-430), 8 VSSA (-440)
    shapes.append(polywire([u1["1"], (365, -510), (365, -545)], idgen))
    shapes.append(netport(365, -545, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(wire(*u1["8"], 350, -440, idgen))
    shapes.append(netport(350, -440, "GND", "left", idgen, color="#000000"))
    shapes.append(polywire([u1["9"], (355, -430), (355, -415)], idgen))
    shapes.append(netport(355, -415, "+3V3", "left", idgen, color="#CC0000"))

    # HSE Y1 (C115962, 8MHz) + C7 (33pF) + C8 (33pF) on 5 PD0 (-470) & 6 PD1 (-460)
    y1_lib, y1 = place_from_lcsc(lcsc["C115962"], 295, -515, "Y1", "8MHz", idgen,
                                 des_pos=(280, -545), val_pos=(280, -535))
    shapes.append(y1_lib)
    shapes.append(polywire([u1["5"], (240, -470)], idgen))
    shapes.append(polywire([y1["1"], (275, -470)], idgen))
    shapes.append(junction(275, -470, idgen))
    shapes.append(polywire([u1["6"], (240, -460)], idgen))
    shapes.append(polywire([y1["2"], (315, -460)], idgen))
    shapes.append(junction(315, -460, idgen))
    c7 = add_c_v(240, -510, "C7", "33pF", dx_lbl=-26)
    c8 = add_c_v(240, -420, "C8", "33pF", dx_lbl=-26)
    shapes.append(wire(*c7["1"], 240, -470, idgen))
    shapes.append(wire(*c7["2"], 240, -550, idgen))
    shapes.append(netport(240, -550, "GND", "left", idgen, color="#000000"))
    shapes.append(wire(*c8["2"], 240, -460, idgen))
    shapes.append(wire(*c8["1"], 240, -385, idgen))
    shapes.append(gnd_flag(240, -385, idgen))

    # NRST (7, -450): R10 (10k to +3V3), C9 (100n to GND), SW1 (RESET to GND), netPort NRST
    shapes.append(wire(*u1["7"], 120, -450, idgen))
    shapes.append(netport(120, -450, "NRST", "left", idgen))
    r10 = add_r_v(160, -485, "R10", "10k", dx_lbl=-26)
    shapes.append(wire(*r10["1"], 160, -450, idgen))
    shapes.append(junction(160, -450, idgen))
    shapes.append(wire(*r10["2"], 160, -520, idgen))
    shapes.append(netport(160, -520, "+3V3", "left", idgen, color="#CC0000"))
    c9 = add_c_v(195, -415, "C9", "100n", dx_lbl=8)
    shapes.append(wire(*c9["2"], 195, -450, idgen))
    shapes.append(junction(195, -450, idgen))
    shapes.append(wire(*c9["1"], 195, -380, idgen))
    shapes.append(gnd_flag(195, -380, idgen))
    sw1_lib, sw1 = place_from_v1(tmpl["SW"], 130, -395, "SW1", "RESET", idgen,
                                  des_pos=(115, -370), val_pos=(115, -360))
    shapes.append(sw1_lib)
    shapes.append(polywire([sw1["1"], (155, -450)], idgen))
    shapes.append(junction(155, -450, idgen))
    shapes.append(polywire([sw1["2"], (90, -395), (90, -375)], idgen))
    shapes.append(gnd_flag(90, -375, idgen))

    # Left GPIO Fan-out for SPI1 & Controls & PB2/BOOT1 & VSS_1/VDD_1
    # 13 PA3 (-390) -> SD_DET
    shapes.append(polywire([u1["13"], (335, -390), (335, -375), (320, -375)], idgen))
    shapes.append(netport(320, -375, "SD_DET", "left", idgen))
    # 14 PA4 (-380) -> SD_CS (fan to -355)
    shapes.append(polywire([u1["14"], (345, -380), (345, -355), (320, -355)], idgen))
    shapes.append(netport(320, -355, "SD_CS", "left", idgen))
    # 15 PA5 (-370) -> R1 (22Ω) -> SD_SCK (-335)
    r1 = add_r_h(305, -335, "R1", "22")
    shapes.append(polywire([u1["15"], (355, -370), (355, -335), r1["2"]], idgen))
    shapes.append(wire(*r1["1"], 265, -335, idgen))
    shapes.append(netport(265, -335, "SD_SCK", "left", idgen))
    # 16 PA6 (-360) -> R3 (22Ω) -> SD_MISO (-310)
    r3 = add_r_h(305, -310, "R3", "22")
    shapes.append(polywire([u1["16"], (365, -360), (365, -310), r3["2"]], idgen))
    shapes.append(wire(*r3["1"], 265, -310, idgen))
    shapes.append(netport(265, -310, "SD_MISO", "left", idgen))
    # 17 PA7 (-350) -> R2 (22Ω) -> SD_MOSI (-285)
    r2 = add_r_h(305, -285, "R2", "22")
    shapes.append(polywire([u1["17"], (375, -350), (375, -285), r2["2"]], idgen))
    shapes.append(wire(*r2["1"], 265, -285, idgen))
    shapes.append(netport(265, -285, "SD_MOSI", "left", idgen))
    # 18 PB0 (-340) -> LED_ERR (-260)
    shapes.append(polywire([u1["18"], (370, -340), (370, -260), (305, -260)], idgen))
    shapes.append(netport(305, -260, "LED_ERR", "left", idgen))
    # 19 PB1 (-330) -> BTN_PROG (-240)
    shapes.append(polywire([u1["19"], (360, -330), (360, -240), (305, -240)], idgen))
    shapes.append(netport(305, -240, "BTN_PROG", "left", idgen))
    # 20 PB2/BOOT1 (-320) -> R12 (10k) -> GND (-215)
    r12 = add_r_h(305, -215, "R12", "10k")
    shapes.append(polywire([u1["20"], (350, -320), (350, -215), r12["2"]], idgen))
    shapes.append(polywire([r12["1"], (265, -215), (265, -195)], idgen))
    shapes.append(gnd_flag(265, -195, idgen))
    # 21 PB10 (-310) -> LED_OK (-185)
    shapes.append(polywire([u1["21"], (340, -310), (340, -185), (305, -185)], idgen))
    shapes.append(netport(305, -185, "LED_OK", "left", idgen))
    # 23 VSS_1 (-290) -> GND, 24 VDD_1 (-280) -> +3V3
    shapes.append(polywire([u1["23"], (335, -290), (335, -155)], idgen))
    shapes.append(gnd_flag(335, -155, idgen))
    shapes.append(polywire([u1["24"], (375, -280), (375, -155)], idgen))
    shapes.append(netport(375, -155, "+3V3", "right", idgen, color="#CC0000"))

    # Right pins of U1 (x=555, y=-280 top? no -280 bottom up to -510 top!):
    # 25 PB12 (-280) -> R22 (100Ω) -> T_NRST (-200)
    # 26 PB13 (-290) -> R20 (100Ω) -> T_SWCLK (-225)
    # 27 PB14 (-300) -> R21 (100Ω) -> T_SWDIO (-250)
    # 28 PB15 (-310) -> R23 (100Ω) -> T_BOOT0 (-275)
    # 30 PA9  (-330) -> R5  (33Ω)  -> UART_TX (-305)
    # 31 PA10 (-340) -> R4  (33Ω)  -> UART_RX (-330)
    # 32 PA11 (-350) -> R13 (22Ω)  -> USB_DM_CON (-355)
    # 33 PA12 (-360) -> R14 (22Ω)  -> USB_DP_CON (-380) + R15 (1.5k) to +3V3
    right_res_specs = [
        ("25", -280, 580, -195, "R22", "100", "T_NRST"),
        ("26", -290, 590, -220, "R20", "100", "T_SWCLK"),
        ("27", -300, 600, -245, "R21", "100", "T_SWDIO"),
        ("28", -310, 610, -270, "R23", "100", "T_BOOT0"),
        ("30", -330, 620, -300, "R5",  "33",  "UART_TX"),
        ("31", -340, 610, -325, "R4",  "33",  "UART_RX"),
        ("32", -350, 600, -350, "R13", "22",  "USB_DM_CON"),
    ]
    for pnum, py, x_elbow, y_row, rdes, rval, nname in right_res_specs:
        r = add_r_h(665, y_row, rdes, rval)
        shapes.append(polywire([u1[pnum], (x_elbow, py), (x_elbow, y_row), r["1"]], idgen))
        shapes.append(wire(*r["2"], 705, y_row, idgen))
        shapes.append(netport(705, y_row, nname, "right", idgen))

    # 33 PA12 (-360) -> R14 (22Ω) -> USB_DP_CON (-375) + R15 (1.5k at x=775!) to +3V3
    r14 = add_r_h(690, -375, "R14", "22")
    shapes.append(polywire([u1["33"], (590, -360), (590, -375), r14["1"]], idgen))
    shapes.append(wire(*r14["2"], 790, -375, idgen))
    shapes.append(netport(790, -375, "USB_DP_CON", "right", idgen))
    r15 = add_r_v(775, -405, "R15", "1.5k", dx_lbl=8)
    shapes.append(wire(*r15["1"], 775, -375, idgen))
    shapes.append(junction(775, -375, idgen))
    shapes.append(wire(*r15["2"], 775, -440, idgen))
    shapes.append(netport(775, -440, "+3V3", "right", idgen, color="#CC0000"))

    shapes.append(wire(*u1["35"], 570, -380, idgen))
    shapes.append(netport(570, -380, "GND", "right", idgen, color="#000000"))
    shapes.append(wire(*u1["36"], 610, -390, idgen))
    shapes.append(netport(610, -390, "+3V3", "right", idgen, color="#CC0000"))
    shapes.append(polywire([u1["34"], (675, -370), (675, -420), (690, -420)], idgen))
    shapes.append(netport(690, -420, "SELF_SWDIO", "right", idgen))
    shapes.append(polywire([u1["37"], (660, -400), (660, -445), (690, -445)], idgen))
    shapes.append(netport(690, -445, "SELF_SWCLK", "right", idgen))

    # 44 BOOT0 (-470) -> R11 (10k) -> GND
    r11 = add_r_h(615, -470, "R11", "10k")
    shapes.append(wire(*u1["44"], *r11["1"], idgen))
    shapes.append(polywire([r11["2"], (650, -470), (650, -455)], idgen))
    shapes.append(gnd_flag(650, -455, idgen))

    # 47 VSS_3 (-500) -> GND & 48 VDD_3 (-510) -> +3V3
    shapes.append(polywire([u1["47"], (600, -500), (600, -485)], idgen))
    shapes.append(gnd_flag(600, -485, idgen))
    shapes.append(polywire([u1["48"], (600, -510), (600, -530)], idgen))
    shapes.append(netport(600, -530, "+3V3", "right", idgen, color="#CC0000"))

    # =========================================================================
    # BLOCK 3: MICROSD SLOT (x=900..1690, y=-1155..-735)
    # =========================================================================
    sd_lib, sd = place_from_v1(tmpl["SD"], 1315, -960, "CARDREADER", "473521001", idgen,
                               des_pos=(1285, -1012), val_pos=(1285, -1002))
    shapes.append(sd_lib)
    # Left pins at x=1250: 1 DATA2(-975), 2 CD/DATA3(-965), 3 CMD(-955), 4 VDD(-945), 5 CLK(-935)
    # Right pins at x=1380: 6 Vss(-940), 7 DATA0(-950), 8 DATA1(-960), 9 DETECT(-970), EH(-985)
    # Fan left pins cleanly (notice gap needed for vertical pull-up resistors!):
    # Put SD_CS at y=-1040, SD_MOSI at y=-980, SD_SCK at y=-935, and 4 VDD routed DOWN at x=1235 to y=-840!
    # 2 CD/DATA3 (CS) -> (-1040) -> SD_CS + R16 (10k to +3V3)
    shapes.append(polywire([sd["2"], (1220, -965), (1220, -1040), (1055, -1040)], idgen))
    shapes.append(netport(1055, -1040, "SD_CS", "left", idgen))
    r16 = add_r_v(1140, -1075, "R16", "10k", dx_lbl=8)
    shapes.append(wire(*r16["1"], 1140, -1040, idgen))
    shapes.append(junction(1140, -1040, idgen))
    shapes.append(wire(*r16["2"], 1140, -1105, idgen))
    shapes.append(netport(1140, -1105, "+3V3", "right", idgen, color="#CC0000"))

    # 3 CMD (MOSI) -> (-980) -> SD_MOSI + R18 (10k to +3V3)
    shapes.append(polywire([sd["3"], (1205, -955), (1205, -980), (1055, -980)], idgen))
    shapes.append(netport(1055, -980, "SD_MOSI", "left", idgen))
    r18 = add_r_v(1140, -1005, "R18", "10k", dx_lbl=8)
    shapes.append(wire(*r18["1"], 1140, -980, idgen))
    shapes.append(junction(1140, -980, idgen))
    shapes.append(wire(*r18["2"], 1140, -1030, idgen))
    shapes.append(netport(1140, -1030, "+3V3", "right", idgen, color="#CC0000"))

    # 5 CLK (SCK) -> (-925) -> SD_SCK
    shapes.append(polywire([sd["5"], (1220, -935), (1220, -925), (1055, -925)], idgen))
    shapes.append(netport(1055, -925, "SD_SCK", "left", idgen))

    # 4 VDD (-945) -> route down at x=1235 to y=-855 -> +3V3 + C16 (100n) + C17 (10u) -> GND
    shapes.append(polywire([sd["4"], (1235, -945), (1235, -855), (1335, -855)], idgen))
    shapes.append(netport(1235, -855, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(junction(1235, -855, idgen))
    c16 = add_c_v(1275, -820, "C16", "100n", dx_lbl=8)
    c17 = add_c_v(1335, -820, "C17", "10u", dx_lbl=8)
    shapes.append(wire(*c16["2"], 1275, -855, idgen))
    shapes.append(junction(1275, -855, idgen))
    shapes.append(wire(*c17["2"], 1335, -855, idgen))
    shapes.append(polywire([c16["1"], (1275, -790), (1335, -790), c17["1"]], idgen))
    shapes.append(wire(1305, -790, 1305, -765, idgen))
    shapes.append(junction(1305, -790, idgen))
    shapes.append(gnd_flag(1305, -765, idgen))

    # Right pins of CARDREADER (x=1380):
    # 6 Vss (-940) & EH (-985): take EH UP to -1010 -> x=1410 -> Vss (-940) or separate GND!
    # Let's keep 7 DATA0 (-950) & 9 DETECT (-970) non-crossing:
    # 9 DETECT (-970) -> fan UP to (-1040) -> SD_DET + R7 (10k to +3V3)
    shapes.append(polywire([sd["9"], (1415, -970), (1415, -1040), (1565, -1040)], idgen))
    shapes.append(netport(1565, -1040, "SD_DET", "right", idgen))
    r7 = add_r_v(1505, -1075, "R7", "10k", dx_lbl=8)
    shapes.append(wire(*r7["1"], 1505, -1040, idgen))
    shapes.append(junction(1505, -1040, idgen))
    shapes.append(wire(*r7["2"], 1505, -1105, idgen))
    shapes.append(netport(1505, -1105, "+3V3", "right", idgen, color="#CC0000"))

    # EH (-985) -> (1400,-985) -> (1400,-1065) -> GND? Wait: GND symbol goes DOWN, hitting -1040!
    # Instead take EH (-985) UP to (1400,-1085) -> (1440,-1085) -> (1440,-1065)? Still hits!
    # Route EH LEFT/UP or RIGHT past 1505? Or take 6 Vss (-940) DOWN to -870 and EH (-985) -> (1395,-985) -> (1395,-905) -> (1415,-905) -> joins Vss at (1415,-940) -> (1415,-870)?
    # Even simpler: 7 DATA0 (-950) -> fan to (-970) at x=1445 -> (1565,-970) `SD_MISO` + `R17 (10k)` at x=1505!
    # Meanwhile 6 Vss (-940) goes straight right to `(1430,-940)` -> `(1430,-870)` `GND`!
    # And EH (-985) goes right to `(1430,-985)` -> `(1430,-940)` (`junction`)? No, `(1430,-985)` crosses `-970`!
    # Put `EH (-985)` -> `netport GND` at `(1400, -985)`? No, `SD_DET` turns at `1415` (`>1400`), so put `EH (-985)` -> `(1395, -985)`? Put `SD_DET` turn at `x=1400` and `EH` turn UP to `(1440,-1005)` -> `(1440,-985)`?
    # Look at `y`: `EH=-985`, `DETECT=-970`, `DATA1=-960`, `DATA0=-950`, `Vss=-940`.
    # From `EH` (`1380,-985`), go right to `1395,-985`, UP to `1395,-1110`, `netport GND` at `(1425,-1110)`! (Wait: completely ABOVE `-1040`, ZERO crossings!).
    # And for `7 DATA0 (-950)`: `(1380,-950) -> (1450,-950) -> (1450,-965) -> (1565,-965)` `SD_MISO` + `R17 (10k)` (`1505,-995`, `-965` to `-1025` -> `+3V3`)!
    # And for `6 Vss (-940)`: `(1380,-940) -> (1425,-940) -> (1425,-895)` `GND`!
    shapes.append(polywire([sd["EH"], (1395, -985), (1395, -1110), (1425, -1110)], idgen))
    shapes.append(netport(1425, -1110, "GND", "right", idgen, color="#000000"))
    shapes.append(polywire([sd["7"], (1450, -950), (1450, -965), (1565, -965)], idgen))
    shapes.append(netport(1565, -965, "SD_MISO", "right", idgen))
    r17 = add_r_v(1505, -995, "R17", "10k", dx_lbl=8)
    shapes.append(wire(*r17["1"], 1505, -965, idgen))
    shapes.append(junction(1505, -965, idgen))
    shapes.append(wire(*r17["2"], 1505, -1025, idgen))
    shapes.append(netport(1505, -1025, "+3V3", "right", idgen, color="#CC0000"))
    shapes.append(polywire([sd["6"], (1425, -940), (1425, -895)], idgen))
    shapes.append(gnd_flag(1425, -895, idgen))

    # =========================================================================
    # BLOCK 4: HEADERS (x=900..1690, y=-720..-385)
    # =========================================================================
    # JP1 (C492401) at (980, -645): pins at x=960, y=-650 (1), -640 (2)
    jp1_lib, jp1 = place_from_lcsc(lcsc["C492401"], 980, -645, "JP1", "TGT_PWR", idgen,
                                   des_pos=(965, -672), val_pos=(965, -662))
    shapes.append(jp1_lib)
    shapes.append(polywire([jp1["1"], (945, -650), (945, -665)], idgen))
    shapes.append(netport(945, -665, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(polywire([jp1["2"], (945, -640), (945, -625), (975, -625)], idgen))
    shapes.append(netport(975, -625, "TGT_3V3", "right", idgen, color="#CC0000"))

    # H1 TARGET_SWD (C77761) at (1095, -525):
    # Left pins (x=1075): 1(-535), 3(-525), 5(-515); Right pins (x=1115): 2(-535), 4(-525), 6(-515)
    h1_lib, h1 = place_from_v1(tmpl["H1"], 1095, -525, "H1", "TARGET_SWD", idgen,
                               des_pos=(1085, -562), val_pos=(1070, -552))
    shapes.append(h1_lib)
    # Fan H1 left pins (1, 3, 5) to y = -565, -525, -485
    shapes.append(polywire([h1["1"], (1040, -535), (1040, -565), (1015, -565)], idgen))
    shapes.append(netport(1015, -565, "TGT_3V3", "left", idgen, color="#CC0000"))
    shapes.append(polywire([h1["3"], (1025, -525), (1025, -500)], idgen))
    shapes.append(gnd_flag(1025, -500, idgen))
    shapes.append(polywire([h1["5"], (1040, -515), (1040, -470), (1015, -470)], idgen))
    shapes.append(netport(1015, -470, "T_NRST", "left", idgen))
    # Fan H1 right pins (2, 4, 6) to y = -565, -525, -485
    shapes.append(polywire([h1["2"], (1145, -535), (1145, -565), (1165, -565)], idgen))
    shapes.append(netport(1165, -565, "T_SWCLK", "right", idgen))
    shapes.append(polywire([h1["4"], (1165, -525)], idgen))
    shapes.append(netport(1165, -525, "T_SWDIO", "right", idgen))
    shapes.append(polywire([h1["6"], (1145, -515), (1145, -485), (1165, -485)], idgen))
    shapes.append(netport(1165, -485, "T_BOOT0", "right", idgen))

    # J4 TARGET_UART (C2937625, 1x3P) at (1395, -535): pins x=1375, y=-545(1), -535(2), -525(3)
    j4_lib, j4 = place_from_lcsc(lcsc["C2937625"], 1395, -535, "J4", "TARGET_UART", idgen,
                                 des_pos=(1380, -572), val_pos=(1365, -562))
    shapes.append(j4_lib)
    shapes.append(polywire([j4["1"], (1355, -545), (1355, -560), (1335, -560)], idgen))
    shapes.append(netport(1335, -560, "UART_TX", "left", idgen))
    shapes.append(wire(*j4["2"], 1335, -535, idgen))
    shapes.append(netport(1335, -535, "UART_RX", "left", idgen))
    shapes.append(polywire([j4["3"], (1355, -525), (1355, -500)], idgen))
    shapes.append(gnd_flag(1355, -500, idgen))

    # J2 SELF_SWD (C492404, 1x5P) at (1615, -535): pins x=1595, y=-555(1), -545(2), -535(3), -525(4), -515(5)
    j2_lib, j2 = place_from_lcsc(lcsc["C492404"], 1615, -535, "J2", "SELF_SWD", idgen,
                                 des_pos=(1600, -582), val_pos=(1585, -572))
    shapes.append(j2_lib)
    shapes.append(polywire([j2["1"], (1565, -555), (1565, -595), (1545, -595)], idgen))
    shapes.append(netport(1545, -595, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(polywire([j2["2"], (1555, -545), (1555, -570), (1545, -570)], idgen))
    shapes.append(netport(1545, -570, "SELF_SWDIO", "left", idgen))
    shapes.append(polywire([j2["3"], (1545, -535)], idgen))
    shapes.append(netport(1545, -535, "SELF_SWCLK", "left", idgen))
    shapes.append(polywire([j2["4"], (1565, -525), (1565, -495)], idgen))
    shapes.append(gnd_flag(1565, -495, idgen))
    shapes.append(polywire([j2["5"], (1550, -515), (1550, -455), (1535, -455)], idgen))
    shapes.append(netport(1535, -455, "NRST", "left", idgen))

    # =========================================================================
    # BLOCK 5: USER CONTROLS & STATUS LEDS (x=900..1245, y=-370..-25)
    # =========================================================================
    # SW2 PROG + parallel C3 (100n) + R19 (10k pull-up)
    sw2_lib, sw2 = place_from_v1(tmpl["SW"], 1045, -185, "SW2", "PROG", idgen,
                                 des_pos=(1030, -162), val_pos=(1030, -153))
    shapes.append(sw2_lib)
    # SW2 pins: 2=(1015,-185) -> GND, 1=(1070,-185) -> BTN_PROG + C3 parallel + R19 pullup
    shapes.append(polywire([sw2["2"], (995, -185), (995, -135)], idgen))
    c3 = add_c_v(1105, -160, "C3", "100n", dx_lbl=8)
    shapes.append(polywire([sw2["1"], (1150, -185)], idgen))
    shapes.append(wire(*c3["1"], 1105, -135, idgen))
    shapes.append(wire(*c3["2"], 1105, -185, idgen))
    shapes.append(junction(1105, -185, idgen))
    shapes.append(polywire([(995, -135), (1105, -135)], idgen))
    shapes.append(wire(1050, -135, 1050, -110, idgen))
    shapes.append(junction(1050, -135, idgen))
    shapes.append(gnd_flag(1050, -110, idgen))

    r19 = add_r_v(1080, -215, "R19", "10k", dx_lbl=-26)
    shapes.append(wire(*r19["1"], 1080, -185, idgen))
    shapes.append(junction(1080, -185, idgen))
    shapes.append(wire(*r19["2"], 1080, -250, idgen))
    shapes.append(netport(1080, -250, "+3V3", "left", idgen, color="#CC0000"))
    shapes.append(netport(1150, -185, "BTN_PROG", "right", idgen))

    # LED1 (Red ERR): GND <- LED1.2(K) | LED1.1(A) <- R6 (1k) <- LED_ERR
    led1_lib, led1 = place_from_v1(tmpl["LED_R"], 1015, -315, "LED1", "LED_ERR_R", idgen,
                                   des_pos=(1000, -333), val_pos=(1000, -324))
    shapes.append(led1_lib)
    r6 = add_r_h(1075, -315, "R6", "1k")
    shapes.append(polywire([led1["2"], (975, -315), (975, -265)], idgen))
    shapes.append(wire(*led1["1"], *r6["1"], idgen))
    shapes.append(wire(*r6["2"], 1115, -315, idgen))
    shapes.append(netport(1115, -315, "LED_ERR", "right", idgen))

    # LED2 (Green OK): GND <- LED2.2(K) | LED2.1(A) <- R8 (330Ω) <- LED_OK
    led2_lib, led2 = place_from_v1(tmpl["LED_G"], 1015, -265, "LED2", "LED_OK_G", idgen,
                                   des_pos=(1000, -283), val_pos=(1000, -274))
    shapes.append(led2_lib)
    r8 = add_r_h(1075, -265, "R8", "330")
    shapes.append(wire(*led2["2"], 975, -265, idgen))
    shapes.append(junction(975, -265, idgen))
    shapes.append(wire(975, -265, 975, -240, idgen))
    shapes.append(gnd_flag(975, -240, idgen))
    shapes.append(wire(*led2["1"], *r8["1"], idgen))
    shapes.append(wire(*r8["2"], 1115, -265, idgen))
    shapes.append(netport(1115, -265, "LED_OK", "right", idgen))

    # =========================================================================
    # REVISION NOTES (x=1260..1690, y=-370..-115) as top-level R~ and T~L~
    # =========================================================================
    note_lines = [
        "REV 2.1 DESIGN NOTES:",
        "1. Power: USB-C (J1) + TP4056 (U3, R_PROG=3.3k, 360mA) + JST-PH (J_BAT)",
        "2. Power-Path: D1 (B5819W) + Q1 (AO3401A, R_G=5.1k) + SW_PWR + AP2112K-3.3",
        "3. MCU: VDDA/VSSA/VBAT wired, C11..C15 decoupling, Y1 8MHz (C7/C8=33pF)",
        "4. microSD: PA4=SD_CS, PA3=SD_DET, 10k pull-ups, EH->GND, C16/C17 caps",
        "5. SW2 (PROG) parallel with C3 (100nF); LED1/LED2 on PB0 & PB10 (R8=330)",
        "6. Target: H1 SWD (R20..R23=100) + JP1, J4 UART, J2 SELF_SWD",
    ]
    shapes.append(f"R~1260~-370~~~430~245~#C9A227~1~0~#FFFDF2~{idgen.gge()}~0~")
    for idx, line in enumerate(note_lines):
        col = "#7A5600" if idx == 0 else "#222222"
        fsz = "9pt" if idx == 0 else "8pt"
        shapes.append(make_text("L", 1272, -342 + idx * 32, line, idgen, color=col, font_size=fsz, tag="note"))

    # Build final EasyEDA Standard JSON document
    out_doc = {
        "editorVersion": "6.5.61",
        "docType": "1",
        "title": "Modular Programmer STM32 v2",
        "description": "Single-board STM32 programmer (Rev 2.1)",
        "colors": {},
        "schematics": [
            {
                "docType": "1",
                "title": "Sheet_1",
                "description": "",
                "dataStr": {
                    "head": {
                        "docType": "1",
                        "editorVersion": "6.5.61",
                        "newgId": True,
                        "c_para": {"Prefix Start": "1"},
                        "c_spiceCmd": "null",
                        "hasIdFlag": True,
                        "uuid": "a1b2c3d4e5f64789901234567890abcd",
                        "x": "0",
                        "y": "0",
                        "portOfADImportHack": "",
                        "importFlag": 0,
                        "transformList": "",
                    },
                    "canvas": "CA~1720~1180~#FFFFFF~yes~#CCCCCC~5~1720~1180~line~5~pixel~5~0~0",
                    "shape": shapes,
                    "BBox": {"x": 0, "y": -1180, "width": 1720, "height": 1180},
                    "colors": {},
                },
            }
        ],
    }

    OUT_SCH_PATH.write_text(json.dumps(out_doc, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT_SCH_PATH} ({OUT_SCH_PATH.stat().st_size} bytes, {len(shapes)} top-level shapes)")

    verify_schematic(OUT_SCH_PATH)
    render_diagnostic(OUT_SCH_PATH, DIAG_PNG_PATH)


def verify_schematic(path: Path):
    """Independent netlist, footprint, designator, and overlap verifier on the generated EasyEDA JSON."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    shapes = doc["schematics"][0]["dataStr"]["shape"]

    comps = {}
    wires = []
    junctions = []
    flags = []

    for s in shapes:
        if s.startswith("LIB~"):
            parts = s.split("#@$")
            hdr = parts[0].split("~")
            kv = hdr[3].split("`")
            c_para = {kv[i]: kv[i + 1] for i in range(0, len(kv) - 1, 2)}
            if c_para.get("package") == "NONE" or c_para.get("spicePre") == ".":
                continue
            puuid = hdr[7] if len(hdr) > 7 else ""
            uuid = hdr[8] if len(hdr) > 8 else ""
            des, val = "", ""
            pins = {}
            pin_coords = []
            for p in parts[1:]:
                if p.startswith("T~"):
                    tf = p.split("~")
                    if tf[1] == "P":
                        des = tf[12]
                    elif tf[1] == "N":
                        val = tf[12]
                elif p.startswith("P~"):
                    segs = p.split("^^")
                    f0 = segs[0].split("~")
                    num = f0[3]
                    if len(segs) > 4 and len(segs[4].split("~")) > 4 and segs[4].split("~")[4]:
                        num = segs[4].split("~")[4]
                    xy = segs[1].split("~")
                    px, py = float(xy[0]), float(xy[1])
                    pins[num] = (px, py)
                    pin_coords.append((px, py))
            assert des and des not in comps, f"Duplicate or empty designator: {des}"
            assert c_para.get("package"), f"Missing package on {des}"
            assert uuid and puuid, f"Missing uuid/puuid on {des}: uuid={uuid}, puuid={puuid}"
            xs = [p[0] for p in pin_coords]
            ys = [p[1] for p in pin_coords]
            comps[des] = {
                "val": val,
                "pkg": c_para["package"],
                "puuid": puuid,
                "pins": pins,
                "bbox": (min(xs), min(ys), max(xs), max(ys)),
            }
        elif s.startswith("W~"):
            wf = s.split("~")
            nums = [float(v) for v in wf[1].split()]
            pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
            wires.append(pts)
        elif s.startswith("J~"):
            jf = s.split("~")
            junctions.append((float(jf[1]), float(jf[2])))
        elif s.startswith("F~"):
            segs = s.split("^^")
            xy = segs[1].split("~")
            fx, fy = float(xy[0]), float(xy[1])
            fname = segs[2].split("~")[0]
            flags.append((fname, fx, fy))

    print(f"\n=== VERIFICATION: {len(comps)} REAL COMPONENTS, {len(wires)} WIRES, {len(junctions)} JUNCTIONS, {len(flags)} FLAGS ===")

    # Connectivity analysis matching EasyEDA rules:
    # - Wire segments connect if endpoints match OR a junction J~ sits on both OR pin/flag sits at wire endpoint/junction
    # - Two crossing continuous wire segments WITHOUT a junction J~ do NOT connect!
    def pt_on_seg(px, py, x1, y1, x2, y2, eps=0.1):
        if min(x1, x2) - eps <= px <= max(x1, x2) + eps and min(y1, y2) - eps <= py <= max(y1, y2) + eps:
            dx, dy = x2 - x1, y2 - y1
            if abs(dx) < eps and abs(dy) < eps:
                return math.hypot(px - x1, py - y1) <= eps
            return abs((px - x1) * dy - (py - y1) * dx) / math.hypot(dx, dy) <= eps
        return False

    def segs_of(poly):
        return [(poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1]) for i in range(len(poly) - 1)]

    pin_list = []
    for des, c in comps.items():
        for pnum, (px, py) in c["pins"].items():
            pin_list.append((des, pnum, px, py))

    nw, np, nf = len(wires), len(pin_list), len(flags)
    parent = list(range(nw + np + nf))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for i in range(nw):
        si = segs_of(wires[i])
        ei = [wires[i][0], wires[i][-1]]
        for j in range(i + 1, nw):
            sj = segs_of(wires[j])
            ej = [wires[j][0], wires[j][-1]]
            conn = False
            for px, py in ei:
                if any(pt_on_seg(px, py, *seg) for seg in sj):
                    conn = True
                    break
            if not conn:
                for px, py in ej:
                    if any(pt_on_seg(px, py, *seg) for seg in si):
                        conn = True
                        break
            if not conn:
                for jx, jy in junctions:
                    if any(pt_on_seg(jx, jy, *seg) for seg in si) and any(pt_on_seg(jx, jy, *seg) for seg in sj):
                        conn = True
                        break
            if conn:
                union(i, j)

    # Connect pins & flags to wires or directly to each other
    pts = [(nw + k, px, py) for k, (_, _, px, py) in enumerate(pin_list)] + [
        (nw + np + k, fx, fy) for k, (_, fx, fy) in enumerate(flags)
    ]
    for nid, px, py in pts:
        for wi in range(nw):
            if any(pt_on_seg(px, py, *seg) for seg in segs_of(wires[wi])):
                union(nid, wi)
    for a in range(len(pts)):
        ia, ax, ay = pts[a]
        for b in range(a + 1, len(pts)):
            ib, bx, by = pts[b]
            if math.hypot(ax - bx, ay - by) <= 0.1:
                union(ia, ib)

    # Merge same-named flags
    f_by_name = defaultdict(list)
    for k, (fname, _, _) in enumerate(flags):
        f_by_name[fname].append(nw + np + k)
    for fname, ids in f_by_name.items():
        for oid in ids[1:]:
            union(ids[0], oid)

    nets = defaultdict(set)
    net_names = defaultdict(set)
    for k, (des, pnum, _, _) in enumerate(pin_list):
        nets[find(nw + k)].add((des, pnum))
    for k, (fname, _, _) in enumerate(flags):
        net_names[find(nw + np + k)].add(fname)

    # Assert ZERO multi-named nets (short between distinct named nets!)
    for r, names in net_names.items():
        assert len(names) == 1, f"SHORTED NAMED NETS: {names} -> {sorted(nets[r])}"

    named_map = {}
    for r, names in net_names.items():
        nm = next(iter(names))
        named_map[nm] = nets[r]

    # Exact assertions for critical nets
    expected = {
        "+5V_USB": {
            ("J1", "A4B9"), ("J1", "B4A9"), ("U3", "4"), ("U3", "8"),
            ("C4", "2"), ("R24", "2"), ("R25", "2"), ("D1", "2"), ("Q1", "1"), ("R_G", "2"),
        },
        "VBAT_LI": {("U3", "5"), ("C5", "2"), ("J_BAT", "1"), ("Q1", "3")},
        "VSYS": {("D1", "1"), ("Q1", "2"), ("SW_PWR", "1"), ("U2", "1"), ("C1", "2")},
        "LDO_EN": {("SW_PWR", "2"), ("U2", "3"), ("R_EN", "2")},
        "+3V3": {
            ("U2", "5"), ("C2", "2"), ("C6", "2"),
            ("U1", "1"), ("U1", "9"), ("U1", "24"), ("U1", "36"), ("U1", "48"),
            ("C11", "2"), ("C12", "2"), ("C13", "2"), ("C14", "2"), ("C15", "2"),
            ("R10", "2"), ("R15", "2"), ("R19", "2"),
            ("CARDREADER", "4"), ("C16", "2"), ("C17", "2"),
            ("R16", "2"), ("R18", "2"), ("R17", "2"), ("R7", "2"),
            ("JP1", "1"), ("J2", "1"),
        },
        "GND": {
            ("J1", "A1B12"), ("J1", "B1A12"), ("J1", "1"), ("J1", "2"), ("J1", "3"), ("J1", "4"),
            ("R_CC1", "1"), ("R_CC2", "1"),
            ("U3", "1"), ("U3", "3"), ("U3", "9"), ("C4", "1"), ("R_PROG", "1"), ("C5", "1"), ("J_BAT", "2"),
            ("R_G", "1"), ("SW_PWR", "3"), ("SW_PWR", "4"), ("U2", "2"), ("C1", "1"), ("R_EN", "1"), ("C2", "1"), ("C6", "1"),
            ("C11", "1"), ("C12", "1"), ("C13", "1"), ("C14", "1"), ("C15", "1"),
            ("C7", "2"), ("C8", "1"), ("SW1", "2"), ("C9", "1"),
            ("R11", "2"), ("R12", "1"), ("U1", "8"), ("U1", "23"), ("U1", "35"), ("U1", "47"),
            ("CARDREADER", "6"), ("CARDREADER", "EH"), ("C16", "1"), ("C17", "1"),
            ("H1", "3"), ("J4", "3"), ("J2", "4"),
            ("SW2", "2"), ("C3", "1"), ("LED1", "2"), ("LED2", "2"),
        },
        "USB_DP_CON": {("J1", "A6"), ("J1", "B6"), ("R14", "2"), ("R15", "1")},
        "USB_DM_CON": {("J1", "A7"), ("J1", "B7"), ("R13", "2")},
        "NRST": {("U1", "7"), ("R10", "1"), ("C9", "2"), ("SW1", "1"), ("J2", "5")},
        "SD_CS": {("U1", "14"), ("CARDREADER", "2"), ("R16", "1")},
        "SD_MOSI": {("R2", "1"), ("CARDREADER", "3"), ("R18", "1")},
        "SD_SCK": {("R1", "1"), ("CARDREADER", "5")},
        "SD_MISO": {("R3", "1"), ("CARDREADER", "7"), ("R17", "1")},
        "SD_DET": {("U1", "13"), ("CARDREADER", "9"), ("R7", "1")},
        "TGT_3V3": {("JP1", "2"), ("H1", "1")},
        "T_SWCLK": {("R20", "2"), ("H1", "2")},
        "T_SWDIO": {("R21", "2"), ("H1", "4")},
        "T_NRST": {("R22", "2"), ("H1", "5")},
        "T_BOOT0": {("R23", "2"), ("H1", "6")},
        "UART_TX": {("R5", "2"), ("J4", "1")},
        "UART_RX": {("R4", "2"), ("J4", "2")},
        "SELF_SWDIO": {("U1", "34"), ("J2", "2")},
        "SELF_SWCLK": {("U1", "37"), ("J2", "3")},
        "BTN_PROG": {("U1", "19"), ("SW2", "1"), ("C3", "2"), ("R19", "1")},
        "LED_ERR": {("U1", "18"), ("R6", "2")},
        "LED_OK": {("U1", "21"), ("R8", "2")},
        "TP_CHRG": {("U3", "7"), ("LED3", "2")},
        "TP_STDBY": {("U3", "6"), ("LED4", "2")},
    }
    for net, exp_pins in expected.items():
        got = named_map.get(net, set())
        assert got == exp_pins, f"NET {net} MISMATCH!\n  missing: {exp_pins - got}\n  extra:   {got - exp_pins}"

    # Verify unnamed 2-pin nets match exact expected local ties
    unnamed_sets = [frozenset(pins) for r, pins in nets.items() if r not in net_names and len(pins) >= 2]
    expected_unnamed = {
        frozenset({("J1", "A5"), ("R_CC1", "2")}),
        frozenset({("J1", "B5"), ("R_CC2", "2")}),
        frozenset({("U3", "2"), ("R_PROG", "2")}),
        frozenset({("LED3", "1"), ("R24", "1")}),
        frozenset({("LED4", "1"), ("R25", "1")}),
        frozenset({("U1", "5"), ("Y1", "1"), ("C7", "1")}),
        frozenset({("U1", "6"), ("Y1", "2"), ("C8", "2")}),
        frozenset({("U1", "15"), ("R1", "2")}),
        frozenset({("U1", "16"), ("R3", "2")}),
        frozenset({("U1", "17"), ("R2", "2")}),
        frozenset({("U1", "20"), ("R12", "2")}),
        frozenset({("U1", "44"), ("R11", "1")}),
        frozenset({("U1", "25"), ("R22", "1")}),
        frozenset({("U1", "26"), ("R20", "1")}),
        frozenset({("U1", "27"), ("R21", "1")}),
        frozenset({("U1", "28"), ("R23", "1")}),
        frozenset({("U1", "30"), ("R5", "1")}),
        frozenset({("U1", "31"), ("R4", "1")}),
        frozenset({("U1", "32"), ("R13", "1")}),
        frozenset({("U1", "33"), ("R14", "1")}),
        frozenset({("LED1", "1"), ("R6", "1")}),
        frozenset({("LED2", "1"), ("R8", "1")}),
    }
    assert set(unnamed_sets) == expected_unnamed, (
        f"UNNAMED NETS MISMATCH!\n  missing: {expected_unnamed - set(unnamed_sets)}\n  extra:   {set(unnamed_sets) - expected_unnamed}"
    )

    # Check component pin-bbox overlaps
    names = sorted(comps.keys())
    for i in range(len(names)):
        x1, y1, x2, y2 = comps[names[i]]["bbox"]
        for j in range(i + 1, len(names)):
            ax1, ay1, ax2, ay2 = comps[names[j]]["bbox"]
            if x1 < ax2 - 2 and x2 > ax1 + 2 and y1 < ay2 - 2 and y2 > ay1 + 2:
                raise AssertionError(f"Component bbox overlap between {names[i]} and {names[j]}")

    # Strict EasyEDA schema & unique gge ID checks across all shapes & subshapes
    seen_ids: set[str] = set()
    def record_id(gid: str, ctx: str):
        assert gid and gid.startswith(("gge", "flag_gge", "frame_lib")), f"Bad ID {gid!r} in {ctx}"
        assert gid not in seen_ids, f"Duplicate ID {gid!r} in {ctx}"
        seen_ids.add(gid)

    def check_primitive(prim: str, ctx: str):
        if prim.startswith("T~"):
            tf = prim.split("~")
            assert len(tf) == 18, f"T~ len={len(tf)} != 18 in {ctx}: {prim}"
            assert tf[14] in ("start", "middle", "end", ""), f"Bad T~ anchor {tf[14]!r} in {ctx}: {prim}"
            assert tf[15].startswith("gge"), f"Bad T~ id {tf[15]!r} in {ctx}: {prim}"
            record_id(tf[15], ctx)
        elif prim.startswith(("PL~", "PG~")):
            pf = prim.split("~")
            assert not pf[5].startswith("gge"), f"PL/PG fill overwritten with gge ID in {ctx}: {prim}"
            assert pf[6].startswith("gge"), f"Bad PL/PG id {pf[6]!r} in {ctx}: {prim}"
            record_id(pf[6], ctx)
        elif prim.startswith(("PT~", "A~")):
            af = prim.split("~")
            record_id(af[6], ctx)
        elif prim.startswith("R~"):
            rf = prim.split("~")
            record_id(rf[11], ctx)
        elif prim.startswith("E~"):
            ef = prim.split("~")
            record_id(ef[9], ctx)
        elif prim.startswith("C~"):
            cf = prim.split("~")
            record_id(cf[7], ctx)
        elif prim.startswith("P~"):
            f0 = prim.split("^^")[0].split("~")
            record_id(f0[7], ctx)

    for s in shapes:
        if s.startswith("LIB~"):
            parts = s.split("#@$")
            hdr = parts[0].split("~")
            record_id(hdr[6], "LIB hdr[6]")
            if len(hdr) > 10 and hdr[10]:
                record_id(hdr[10], "LIB hdr[10]")
            for sub in parts[1:]:
                check_primitive(sub, "LIB subshape")
        elif s.startswith("W~"):
            record_id(s.split("~")[6], "W~")
        elif s.startswith("J~"):
            record_id(s.split("~")[5], "J~")
        elif s.startswith("F~"):
            segs = s.split("^^")
            record_id(segs[0].split("~")[5], "F~ main")
            tseg = segs[2].split("~")
            if len(tseg) > 9:
                record_id(tseg[9], "F~ flag_id")
            for sub in segs[3:]:
                check_primitive(sub, "F~ sub")
        else:
            check_primitive(s, "top-level")

    # Assert ZERO T-junctions missing explicit J~ dots (EasyEDA does not auto-join wire endpoints on segment interiors)
    for i in range(nw):
        for ex, ey in (wires[i][0], wires[i][-1]):
            for j in range(nw):
                if i == j:
                    continue
                for x1, y1, x2, y2 in segs_of(wires[j]):
                    if (
                        pt_on_seg(ex, ey, x1, y1, x2, y2)
                        and math.hypot(ex - x1, ey - y1) > 0.1
                        and math.hypot(ex - x2, ey - y2) > 0.1
                    ):
                        assert any(math.hypot(ex - jx, ey - jy) <= 0.1 for jx, jy in junctions), (
                            f"T-junction at ({ex}, {ey}) missing J~ dot on segment ({x1},{y1})->({x2},{y2})"
                        )

    print(f"ALL NETLIST, PIN, FOOTPRINT UUID, SCHEMA ({len(seen_ids)} unique IDs), AND OVERLAP ASSERTIONS PASSED 100%!")


def render_diagnostic(sch_path: Path, png_path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches

    doc = json.loads(sch_path.read_text(encoding="utf-8"))
    shapes = doc["schematics"][0]["dataStr"]["shape"]
    fig, ax = plt.subplots(figsize=(24, 16), dpi=140)
    ax.set_xlim(-20, 1740)
    ax.set_ylim(-1200, 20)
    ax.invert_yaxis()
    ax.set_aspect("equal")
    ax.set_facecolor("#FFFFFF")

    def draw_r_or_t(prim: str, is_frame: bool):
        if prim.startswith("R~"):
            rf = prim.split("~")
            rx, ry, rw, rh = float(rf[1]), float(rf[2]), float(rf[5]), float(rf[6])
            ec = "#8BA8C4" if is_frame else rf[7]
            fc = "none" if rf[10] == "none" else rf[10]
            ax.add_patch(patches.Rectangle((rx, ry), rw, rh, facecolor=fc, edgecolor=ec, lw=0.8, zorder=1))
        elif prim.startswith("T~"):
            tf = prim.split("~")
            if tf[13] == "1":
                txt = tf[12]
                ax.text(float(tf[2]), float(tf[3]), txt, fontsize=5.3, color=tf[5],
                        ha="center" if tf[14] == "middle" else "left", va="bottom")

    for s in shapes:
        if s.startswith("W~"):
            nums = [float(v) for v in s.split("~")[1].split()]
            ax.plot(nums[0::2], nums[1::2], color="#008800", lw=1.1, zorder=3)
        elif s.startswith("J~"):
            jf = s.split("~")
            ax.scatter([float(jf[1])], [float(jf[2])], color="#CC0000", s=16, zorder=6)
        elif s.startswith("F~"):
            segs = s.split("^^")
            xy = segs[1].split("~")
            fx, fy = float(xy[0]), float(xy[1])
            tseg = segs[2].split("~")
            fname = tseg[0]
            tx, ty = float(tseg[2]), float(tseg[3])
            ax.scatter([fx], [fy], color="#0000FF", s=10, zorder=5)
            ax.text(tx, ty, fname, fontsize=5.2, color="#0000CC", va="bottom")
        elif s.startswith("LIB~"):
            parts = s.split("#@$")
            is_frame = "spicePre`.`" in parts[0]
            for p in parts[1:]:
                if p.startswith(("R~", "T~")):
                    draw_r_or_t(p, is_frame)
                elif p.startswith("PL~"):
                    nums = [float(v) for v in p.split("~")[1].split()]
                    ax.plot(nums[0::2], nums[1::2], color="#880000", lw=0.7, zorder=2)
                elif p.startswith("P~"):
                    segs = p.split("^^")
                    xy = segs[1].split("~")
                    ax.scatter([float(xy[0])], [float(xy[1])], color="#880000", s=6, zorder=4)
        elif s.startswith(("R~", "T~")):
            draw_r_or_t(s, False)

    fig.savefig(png_path, bbox_inches="tight", dpi=140)
    plt.close(fig)
    print(f"Saved diagnostic render: {png_path}")


if __name__ == "__main__":
    build()
