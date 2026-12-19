#!/usr/bin/env python3
"""Build a placed 2-layer EasyEDA Standard PCB JSON for Modular Programmer STM32 v2."""

from __future__ import annotations

import copy
import json
import math
import os
import re
from collections import defaultdict

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PCB_PATH = os.path.join(_ROOT, "hardware", "pcb_v2_raw.json")
OUT_PCB_PATH = os.path.join(_ROOT, "hardware", "PCB_Modular-Programmer-STM32_v2.json")
STAGE_PCB_PATH = OUT_PCB_PATH
PLOT_PATH = os.path.join(_ROOT, "docs", "_verify_pcb_placement.png")

MM_TO_U = 1.0 / 0.254  # 3.937007874 EasyEDA units per mm (10 mil grid)
U_TO_MM = 0.254

BOARD_W_MM = 64.0
BOARD_H_MM = 44.0
CORNER_R_MM = 2.5
X0_U = 4000.0
Y0_U = 3000.0

M3_HOLES_MM = [
    (4.0, 4.0),
    (BOARD_W_MM - 4.0, 4.0),
    (4.0, BOARD_H_MM - 4.0),
    (BOARD_W_MM - 4.0, BOARD_H_MM - 4.0),
]
M3_DRILL_D_MM = 3.2
M3_KEEPOUT_R_MM = 3.0  # 6.0 mm screw head clearance circle

# Compact 5x7 uppercase/symbol single-stroke font normalized to [0..4] x [0..6]
FONT_5X7 = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.7, 4), (3.3, 4)]],
    "B": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)], [(3, 3), (4, 4), (4, 5), (3, 6), (0, 6)]],
    "C": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5)]],
    "D": [[(0, 6), (0, 0), (2.5, 0), (4, 1.5), (4, 4.5), (2.5, 6), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 3.5), (2, 3.5)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.5)], [(1.2, 2.5), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)]],
    "R": [[(0, 6), (0, 0), (3, 0), (4, 1), (4, 2), (3, 3), (0, 3)], [(2, 3), (4, 6)]],
    "S": [[(4, 1), (3, 0), (1, 0), (0, 1), (0, 2), (1, 3), (3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "V": [[(0, 0), (2, 6), (4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 3), (3, 6), (4, 0)]],
    "0": [[(1, 0), (3, 0), (4, 1), (4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0)]],
    "1": [[(1, 1), (2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "2": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (0, 6), (4, 6)]],
    "3": [[(0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3), (2, 3)], [(3, 3), (4, 4), (4, 5), (3, 6), (1, 6), (0, 5)]],
    "4": [[(3, 6), (3, 0), (0, 4), (4, 4)]],
    "6": [[(3, 0), (1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    "-": [[(0.5, 3), (3.5, 3)]],
    "+": [[(2, 1.5), (2, 4.5)], [(0.5, 3), (3.5, 3)]],
    ".": [[(1.8, 5.5), (2.2, 5.5), (2.2, 6), (1.8, 6), (1.8, 5.5)]],
    "/": [[(0.5, 6), (3.5, 0)]],
    " ": [],
}


class IdGen:
    def __init__(self, start: int = 200000):
        self.n = start

    def gge(self) -> str:
        self.n += 1
        return f"gge{self.n}"


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def mm_to_u(xmm: float, ymm: float) -> tuple[float, float]:
    return X0_U + xmm * MM_TO_U, Y0_U + ymm * MM_TO_U


def u_to_mm(xu: float, yu: float) -> tuple[float, float]:
    return (xu - X0_U) * U_TO_MM, (yu - Y0_U) * U_TO_MM


def rot_ccw_local(dx: float, dy: float, ccw_deg: int) -> tuple[float, float]:
    """Rotate (dx, dy) CCW in EasyEDA Y-down screen coords by 0/90/180/270 deg."""
    c = ccw_deg % 360
    if c == 0:
        return dx, dy
    if c == 90:
        return dy, -dx
    if c == 180:
        return -dx, -dy
    if c == 270:
        return -dy, dx
    rad = math.radians(c)
    return dx * math.cos(rad) + dy * math.sin(rad), -dx * math.sin(rad) + dy * math.cos(rad)


def xform_pt(x: float, y: float, ox: float, oy: float, tx: float, ty: float, ccw_deg: int) -> tuple[float, float]:
    rdx, rdy = rot_ccw_local(x - ox, y - oy, ccw_deg)
    return tx + rdx, ty + rdy


def xform_pt_list(s: str, ox: float, oy: float, tx: float, ty: float, ccw_deg: int) -> str:
    if not s.strip():
        return ""
    nums = [float(v) for v in s.split()]
    out = []
    for i in range(0, len(nums) - 1, 2):
        nx, ny = xform_pt(nums[i], nums[i + 1], ox, oy, tx, ty, ccw_deg)
        out.extend([fmt(nx), fmt(ny)])
    return " ".join(out)


def xform_svg_path(d: str, ox: float, oy: float, tx: float, ty: float, ccw_deg: int) -> str:
    tokens = re.findall(r"[A-Za-z]|[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    out = []
    i = 0
    cmd = ""
    while i < len(tokens):
        t = tokens[i]
        if t.isalpha():
            cmd = t
            out.append(cmd)
            i += 1
            continue
        if cmd in ("M", "L"):
            x, y = float(tokens[i]), float(tokens[i + 1])
            nx, ny = xform_pt(x, y, ox, oy, tx, ty, ccw_deg)
            out.extend([fmt(nx), fmt(ny)])
            i += 2
        elif cmd == "A":
            rx, ry = float(tokens[i]), float(tokens[i + 1])
            xrot, large, sweep = tokens[i + 2], tokens[i + 3], tokens[i + 4]
            ex, ey = float(tokens[i + 5]), float(tokens[i + 6])
            if (ccw_deg % 360) in (90, 270) and float(xrot) == 0.0:
                rx, ry = ry, rx
            nex, ney = xform_pt(ex, ey, ox, oy, tx, ty, ccw_deg)
            out.extend([fmt(rx), fmt(ry), xrot, large, sweep, fmt(nex), fmt(ney)])
            i += 7
        else:
            raise ValueError(f"Unsupported SVG path cmd {cmd!r} in {d!r}")
    return " ".join(out)


def translate_svg_path(d: str, dx: float, dy: float, rot_deg: int = 0, cx: float = 0.0, cy: float = 0.0) -> str:
    return xform_svg_path(d, cx, cy, cx + dx, cy + dy, rot_deg)


def transform_lib(
    lib_str: str,
    tx_mm: float,
    ty_mm: float,
    ccw_deg: int,
    idgen: IdGen,
    lbl_offset_mm: tuple[float, float] = (0.0, -1.6),
    lbl_rot: int = 0,
    hide_value_text: bool = True,
) -> tuple[str, dict]:
    tx, ty = mm_to_u(tx_mm, ty_mm)
    parts = lib_str.split("#@$")
    hdr = parts[0].split("~")
    ox, oy = float(hdr[1]), float(hdr[2])

    hdr[1] = fmt(tx)
    hdr[2] = fmt(ty)
    hdr[4] = ""  # EasyEDA stores explicit rotated subshapes with empty LIB rot
    hdr[6] = idgen.gge()

    des = "?"
    val = "?"
    new_parts = ["~".join(hdr)]
    pads_info = []

    for sub in parts[1:]:
        f = sub.split("~")
        t = f[0]
        if t == "PAD":
            px, py = float(f[2]), float(f[3])
            nx, ny = xform_pt(px, py, ox, oy, tx, ty, ccw_deg)
            f[2], f[3] = fmt(nx), fmt(ny)
            if f[10]:
                f[10] = xform_pt_list(f[10], ox, oy, tx, ty, ccw_deg)
            if len(f) > 14 and f[14]:
                f[14] = xform_pt_list(f[14], ox, oy, tx, ty, ccw_deg)
            orig_r = float(f[11]) if f[11] else 0.0
            new_r = int(round(orig_r + ccw_deg)) % 360
            f[11] = str(new_r)
            f[12] = idgen.gge()
            if len(f) > 19 and "," in f[19]:
                ocx, ocy = [float(v) for v in f[19].split(",")]
                ncx, ncy = xform_pt(ocx, ocy, ox, oy, tx, ty, ccw_deg)
                f[19] = f"{fmt(ncx)},{fmt(ncy)}"
            pads_info.append(
                {
                    "num": f[8],
                    "net": f[7],
                    "x_u": nx,
                    "y_u": ny,
                    "w_u": float(f[4]),
                    "h_u": float(f[5]),
                    "rot": new_r,
                    "layer": f[6],
                    "hole_r_u": float(f[9]) if f[9] else 0.0,
                }
            )
            new_parts.append("~".join(f))
        elif t == "TRACK":
            f[4] = xform_pt_list(f[4], ox, oy, tx, ty, ccw_deg)
            f[5] = idgen.gge()
            new_parts.append("~".join(f))
        elif t == "ARC":
            f[4] = xform_svg_path(f[4], ox, oy, tx, ty, ccw_deg)
            f[6] = idgen.gge()
            new_parts.append("~".join(f))
        elif t == "CIRCLE":
            cx, cy = float(f[1]), float(f[2])
            ncx, ncy = xform_pt(cx, cy, ox, oy, tx, ty, ccw_deg)
            f[1], f[2] = fmt(ncx), fmt(ncy)
            f[6] = idgen.gge()
            new_parts.append("~".join(f))
        elif t == "SOLIDREGION":
            f[3] = xform_svg_path(f[3], ox, oy, tx, ty, ccw_deg)
            f[5] = idgen.gge()
            new_parts.append("~".join(f))
        elif t == "HOLE":
            hx, hy = float(f[1]), float(f[2])
            nhx, nhy = xform_pt(hx, hy, ox, oy, tx, ty, ccw_deg)
            f[1], f[2] = fmt(nhx), fmt(nhy)
            f[4] = idgen.gge()
            new_parts.append("~".join(f))
        elif t == "SVGNODE":
            d = json.loads(sub[len("SVGNODE~") :])
            d["gId"] = idgen.gge()
            attrs = d.get("attrs", {})
            if "id" in attrs:
                attrs["id"] = d["gId"]
            if "c_origin" in attrs and "," in attrs["c_origin"]:
                scx, scy = [float(v) for v in attrs["c_origin"].split(",")]
                nscx, nscy = xform_pt(scx, scy, ox, oy, tx, ty, ccw_deg)
                attrs["c_origin"] = f"{fmt(nscx)},{fmt(nscy)}"
            rx, ry, rz = [float(v) for v in attrs.get("c_rotation", "0,0,0").split(",")]
            rz = (rz + ccw_deg) % 360
            attrs["c_rotation"] = f"{fmt(rx)},{fmt(ry)},{fmt(rz)}"
            for cn in d.get("childNodes", []):
                cn["gId"] = idgen.gge()
                ca = cn.get("attrs", {})
                if "id" in ca:
                    ca["id"] = cn["gId"]
                if ca.get("points"):
                    ca["points"] = xform_pt_list(ca["points"], ox, oy, tx, ty, ccw_deg)
            new_parts.append("SVGNODE~" + json.dumps(d, separators=(",", ":")))
        elif t == "TEXT":
            if f[1] == "P":
                des = f[10]
                otx, oty = float(f[2]), float(f[3])
                orig_tr = int(float(f[5])) % 360 if f[5] else 0
                ntx, nty = mm_to_u(tx_mm + lbl_offset_mm[0], ty_mm + lbl_offset_mm[1])
                delta_r = (lbl_rot - orig_tr) % 360
                f[2], f[3] = fmt(ntx), fmt(nty)
                f[5] = str(lbl_rot % 360)
                f[8] = ""
                if len(f) > 11 and f[11]:
                    f[11] = translate_svg_path(f[11], ntx - otx, nty - oty, delta_r, otx, oty)
                f[13] = idgen.gge()
            else:
                val = f[10]
                otx, oty = float(f[2]), float(f[3])
                nx, ny = xform_pt(otx, oty, ox, oy, tx, ty, ccw_deg)
                orig_tr = int(float(f[5])) % 360 if f[5] else 0
                f[2], f[3] = fmt(nx), fmt(ny)
                f[5] = str((orig_tr + ccw_deg) % 360)
                if hide_value_text:
                    f[8] = "none"
                if len(f) > 11 and f[11]:
                    f[11] = xform_svg_path(f[11], ox, oy, tx, ty, ccw_deg)
                f[13] = idgen.gge()
            new_parts.append("~".join(f))
        else:
            raise ValueError(f"Unexpected subshape {t} in {des}")

    return "#@$".join(new_parts), {"des": des, "val": val, "tx_mm": tx_mm, "ty_mm": ty_mm, "rot": ccw_deg, "pads": pads_info}


def make_silk_text(
    text: str,
    xmm: float,
    ymm: float,
    idgen: IdGen,
    height_mm: float = 1.0,
    stroke_mm: float = 0.16,
    layer: str = "3",
    rot: int = 0,
) -> str:
    """Create EasyEDA PCB TEXT primitive with valid single-stroke vector path."""
    x_u, y_u = mm_to_u(xmm, ymm)
    h_u = height_mm * MM_TO_U
    stroke_u = stroke_mm * MM_TO_U
    scale = h_u / 6.0
    adv = 5.4 * scale
    total_w = max(0.0, len(text) * adv - 1.4 * scale)
    segs = []
    for idx, ch in enumerate(text.upper()):
        strokes = FONT_5X7.get(ch, FONT_5X7[" "])
        ox_ch = idx * adv - total_w / 2.0
        for poly in strokes:
            pts = []
            for px, py in poly:
                lx = ox_ch + px * scale
                ly = (py - 3.0) * scale
                rlx, rly = rot_ccw_local(lx, ly, rot)
                pts.append((x_u + rlx, y_u + rly))
            segs.append(
                "M " + fmt(pts[0][0]) + " " + fmt(pts[0][1]) + " " + " ".join(f"L {fmt(qx)} {fmt(qy)}" for qx, qy in pts[1:])
            )
    path_str = " ".join(segs)
    return f"TEXT~L~{fmt(x_u)}~{fmt(y_u)}~{fmt(stroke_u)}~{rot % 360}~~{layer}~~{fmt(h_u)}~{text}~{path_str}~~{idgen.gge()}~~0~"


def make_board_outline(idgen: IdGen) -> list[str]:
    x0, y0 = mm_to_u(0.0, 0.0)
    x1, y1 = mm_to_u(BOARD_W_MM, BOARD_H_MM)
    r = CORNER_R_MM * MM_TO_U
    return [
        f"TRACK~1~10~~{fmt(x0+r)} {fmt(y0)} {fmt(x1-r)} {fmt(y0)}~{idgen.gge()}~0",
        f"ARC~1~10~~M {fmt(x1-r)} {fmt(y0)} A {fmt(r)} {fmt(r)} 0 0 1 {fmt(x1)} {fmt(y0+r)}~~{idgen.gge()}~0",
        f"TRACK~1~10~~{fmt(x1)} {fmt(y0+r)} {fmt(x1)} {fmt(y1-r)}~{idgen.gge()}~0",
        f"ARC~1~10~~M {fmt(x1)} {fmt(y1-r)} A {fmt(r)} {fmt(r)} 0 0 1 {fmt(x1-r)} {fmt(y1)}~~{idgen.gge()}~0",
        f"TRACK~1~10~~{fmt(x1-r)} {fmt(y1)} {fmt(x0+r)} {fmt(y1)}~{idgen.gge()}~0",
        f"ARC~1~10~~M {fmt(x0+r)} {fmt(y1)} A {fmt(r)} {fmt(r)} 0 0 1 {fmt(x0)} {fmt(y1-r)}~~{idgen.gge()}~0",
        f"TRACK~1~10~~{fmt(x0)} {fmt(y1-r)} {fmt(x0)} {fmt(y0+r)}~{idgen.gge()}~0",
        f"ARC~1~10~~M {fmt(x0)} {fmt(y0+r)} A {fmt(r)} {fmt(r)} 0 0 1 {fmt(x0+r)} {fmt(y0)}~~{idgen.gge()}~0",
    ]


def build_placement() -> dict[str, tuple[float, float, int, tuple[float, float]]]:
    """Return {designator: (x_mm, y_mm, ccw_deg, (lbl_dx_mm, lbl_dy_mm))}."""
    # Ergonomic 2-layer 64 x 44 mm floorplan (M3 holes at (4,4), (60,4), (4,40), (60,40))
    return {
        # --- Edge connectors & switches ---
        "J1": (4.6, 14.5, 270, (0.2, -6.2)),           # USB-C left edge (mouth x=-0.49mm facing LEFT out)
        "SW_PWR": (3.8, 25.2, 270, (0.5, 5.2)),        # Power switch left edge (knob faces LEFT out)
        "J_BAT": (12.0, 4.3, 0, (4.8, 0.0)),           # JST-PH top-left next to M3 hole
        "CARDREADER": (55.3, 16.5, 270, (-3.2, -1.2)), # microSD slot rot=270: card opening faces RIGHT out!

        # --- Bottom target connectors & user UI ---
        "J2": (14.5, 40.5, 0, (0.0, 2.3)),             # SELF_SWD 1x5 bottom-left (lbl below, SELF above)
        "JP1": (24.5, 40.5, 0, (0.0, 2.3)),            # TGT_PWR jumper next to H1 (lbl below, 3V3 above)
        "H1": (31.5, 39.0, 0, (0.0, 0.0)),             # TARGET_SWD 2x3 rot=0 (lbl center, SWD above)
        "J4": (40.5, 40.5, 0, (0.0, 2.3)),             # TARGET_UART 1x3 (lbl below, UART above)

        # --- Tactile switches & LEDs (clear finger zones + non-overlapping silkscreen) ---
        "SW1": (22.5, 32.5, 0, (0.0, 0.0)),            # RESET button below U1 (lbl inside body)
        "SW2": (52.5, 31.8, 0, (0.0, 0.0)),            # PROG button below microSD (lbl inside body)
        "LED3": (24.2, 4.2, 270, (-2.1, 0.0)),         # CHRG Red above TP4056 pin 7
        "LED4": (28.2, 4.2, 270, (-2.1, 0.0)),         # FULL Green above TP4056 pin 6
        "LED1": (49.5, 37.8, 0, (-3.1, 0.0)),          # ERR Red bottom-right
        "LED2": (49.5, 40.6, 0, (-3.1, 0.0)),          # OK Green bottom-right

        # --- Power Block (top-left zone: x=9..28, y=5..28) ---
        "R_CC1": (10.5, 11.2, 0, (0.0, -1.6)),
        "R_CC2": (10.5, 18.0, 0, (0.0, -1.6)),
        "U3": (20.8, 9.8, 0, (-4.1, 0.0)),             # TP4056 rot=0
        "C4": (15.2, 12.2, 90, (-2.0, 0.0)),           # 10u VBUS cap
        "R_PROG": (15.2, 8.6, 90, (0.0, -1.9)),        # 3.3k near U3.2
        "C5": (25.5, 9.8, 90, (2.0, 0.0)),             # 10u VBAT_LI cap
        "R24": (20.0, 2.5, 0, (-3.1, 0.0)),            # 1k LED3 limit
        "R25": (32.2, 4.2, 0, (0.0, 1.7)),             # 1k LED4 limit
        "D1": (15.2, 15.8, 180, (0.0, -1.8)),          # B5819W rot=180
        "Q1": (14.5, 19.8, 180, (2.7, 0.0)),           # AO3401A rot=180
        "R_G": (10.5, 21.6, 0, (0.0, 1.6)),            # 5.1k gate pulldown
        "U2": (14.5, 25.0, 270, (0.0, -2.5)),          # AP2112K-3.3 rot=270
        "C1": (19.0, 23.0, 90, (2.0, 0.0)),            # 10u VSYS cap
        "R_EN": (10.5, 27.2, 0, (0.0, 1.6)),           # 100k EN pulldown
        "C2": (19.0, 26.5, 90, (2.0, 0.0)),            # 10u +3V3 bulk cap
        "C6": (22.5, 26.5, 90, (2.0, 0.0)),            # 100n +3V3 cap

        # --- Central MCU STM32F103C8T6 + Crystal + Decoupling + USB ---
        "U1": (33.5, 17.5, 0, (0.0, 0.0)),             # Center LQFP-48
        "Y1": (32.5, 26.2, 0, (0.0, 2.5)),             # 8MHz directly beneath U1 pins 5 & 6
        "C7": (27.6, 25.5, 180, (0.0, -1.6)),          # 33pF rot=180
        "C8": (37.4, 25.5, 180, (0.0, -1.6)),          # 33pF rot=180
        "C11": (26.2, 21.5, 90, (-2.1, 0.0)),          # 100n
        "C12": (26.2, 17.8, 90, (-2.1, 0.0)),          # 100n
        "C13": (40.5, 12.8, 90, (2.0, 0.0)),           # 100n
        "C14": (35.5, 10.2, 90, (2.0, 0.0)),           # 100n
        "C15": (30.5, 10.2, 90, (0.0, -2.1)),          # 1u
        "R10": (32.2, 31.0, 0, (0.0, 1.6)),            # 10k NRST pullup
        "C9": (28.4, 31.0, 0, (0.0, 1.6)),             # 100n NRST cap
        "R11": (26.2, 14.2, 0, (-2.9, 0.0)),           # 10k BOOT0 pulldown
        "R12": (40.5, 17.2, 90, (2.0, 0.0)),           # 10k BOOT1 pulldown
        "R13": (21.5, 15.6, 0, (0.0, -1.6)),           # 22R USB D-
        "R14": (21.5, 18.0, 0, (0.0, 1.6)),            # 22R USB D+
        "R15": (21.5, 20.4, 0, (0.0, 1.6)),            # 1.5k USB D+ pullup

        # --- microSD corridor (x=44..56, y=7..26) ---
        "C16": (50.8, 7.2, 0, (0.0, -1.6)),            # 100n VDD microSD
        "C17": (54.4, 7.2, 0, (0.0, -1.6)),            # 10u VDD microSD
        "R7":  (46.8, 25.4, 0, (-2.6, 0.0)),           # 10k SD_DET cleanly below rear wall of CARDREADER
        "R16": (44.0, 21.5, 0, (0.0, -1.5)),           # 10k SD_CS
        "R1":  (44.0, 18.8, 0, (0.0, -1.5)),           # 22R SD_SCK
        "R3":  (44.0, 16.1, 0, (0.0, -1.5)),           # 22R SD_MISO
        "R2":  (44.0, 13.4, 0, (0.0, -1.5)),           # 22R SD_MOSI
        "R17": (44.0, 10.7, 0, (0.0, -1.5)),           # 10k SD_MISO
        "R18": (44.0, 8.0, 0, (0.0, -1.5)),            # 10k SD_MOSI

        # --- Bottom SWD/UART/LED series resistors (staggered labels!) ---
        "R20": (36.8, 31.0, 90, (0.0, -2.1)),          # 100R T_SWCLK
        "R21": (39.3, 31.0, 90, (0.0, 2.1)),           # 100R T_SWDIO
        "R22": (41.8, 31.0, 90, (0.0, -2.1)),          # 100R T_NRST
        "R23": (44.3, 31.0, 90, (0.0, 2.1)),           # 100R T_BOOT0
        "R4":  (39.6, 35.2, 90, (-2.1, 0.0)),          # 33R UART_RX right above J4
        "R5":  (42.8, 35.2, 90, (2.1, 0.0)),           # 33R UART_TX right above J4
        "R19": (47.4, 28.2, 0, (-2.8, 0.0)),           # 10k BTN_PROG pullup near SW2
        "C3":  (55.5, 28.0, 0, (2.8, 0.0)),            # 100n SW2 debounce near SW2
        "R6":  (54.2, 36.4, 0, (0.0, -1.6)),            # 1k LED1 (ERR)
        "R8":  (54.2, 39.2, 0, (0.0, 1.6)),             # 330R LED2 (OK)
    }


def pad_aabb_u(pd: dict) -> tuple[float, float, float, float]:
    w, h = pd["w_u"], pd["h_u"]
    if pd["rot"] in (90, 270):
        w, h = h, w
    x, y = pd["x_u"], pd["y_u"]
    return x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0


def box_dist_mm(b1: tuple[float, float, float, float], b2: tuple[float, float, float, float]) -> float:
    dx = max(0.0, max(b1[0] - b2[2], b2[0] - b1[2]))
    dy = max(0.0, max(b1[1] - b2[3], b2[1] - b1[3]))
    return math.hypot(dx, dy) * U_TO_MM


def verify_and_plot(pcb: dict, comp_infos: list[dict], placement: dict) -> None:
    raw = json.load(open(RAW_PCB_PATH))
    orig_by_des = {}
    for s in raw["shape"]:
        if s.startswith("LIB~"):
            parts = s.split("#@$")
            des = next(sub.split("~")[10] for sub in parts[1:] if sub.startswith("TEXT~P~"))
            pads = [sub.split("~") for sub in parts[1:] if sub.startswith("PAD~")]
            orig_by_des[des] = [(float(p[2]), float(p[3])) for p in pads]

    assert len(comp_infos) == 65, f"Expected 65 components, got {len(comp_infos)}"
    assert set(c["des"] for c in comp_infos) == set(placement.keys()), "Component set mismatch!"

    # 1. Rigid body pairwise pad distance invariance
    for c in comp_infos:
        orig_pts = orig_by_des[c["des"]]
        new_pts = [(p["x_u"], p["y_u"]) for p in c["pads"]]
        assert len(orig_pts) == len(new_pts)
        for i in range(len(orig_pts)):
            for j in range(i + 1, len(orig_pts)):
                d0 = math.hypot(orig_pts[i][0] - orig_pts[j][0], orig_pts[i][1] - orig_pts[j][1])
                d1 = math.hypot(new_pts[i][0] - new_pts[j][0], new_pts[i][1] - new_pts[j][1])
                assert abs(d0 - d1) < 0.02, f"Rigid distortion on {c['des']}: {d0} vs {d1}"

    # 2. Pad-to-pad clearance between distinct components (minimum >= 0.45 mm)
    min_clr = 999.0
    min_pair = None
    errs = []
    for i in range(len(comp_infos)):
        ci = comp_infos[i]
        for j in range(i + 1, len(comp_infos)):
            cj = comp_infos[j]
            for pi in ci["pads"]:
                bi = pad_aabb_u(pi)
                for pj in cj["pads"]:
                    # Check layer conflict (layer 11 THT conflicts with both 1 & 2)
                    if pi["layer"] != "11" and pj["layer"] != "11" and pi["layer"] != pj["layer"]:
                        continue
                    bj = pad_aabb_u(pj)
                    d = box_dist_mm(bi, bj)
                    if d < min_clr:
                        min_clr = d
                        min_pair = (ci["des"], pi["num"], cj["des"], pj["num"], d)
                    if d < 0.45:
                        errs.append(f"Pad clr {d:.2f}mm: {ci['des']}.{pi['num']} <-> {cj['des']}.{pj['num']}")
    print(f"Minimum inter-component pad clearance: {min_clr:.2f} mm ({min_pair[0]}.{min_pair[1]} <-> {min_pair[2]}.{min_pair[3]})")

    # 3. M3 mounting hole keepout (3.0 mm radius around each hole)
    min_hole_clr = 999.0
    for c in comp_infos:
        for pi in c["pads"]:
            b = pad_aabb_u(pi)
            for hx, hy in M3_HOLES_MM:
                hxu, hyu = mm_to_u(hx, hy)
                cx = min(max(hxu, b[0]), b[2])
                cy = min(max(hyu, b[1]), b[3])
                dist_mm = math.hypot(cx - hxu, cy - hyu) * U_TO_MM
                min_hole_clr = min(min_hole_clr, dist_mm)
                if dist_mm < M3_KEEPOUT_R_MM - 0.1:
                    errs.append(f"M3 keepout {dist_mm:.2f}mm: {c['des']}.{pi['num']} <-> ({hx},{hy})")
    print(f"Minimum pad-to-M3-hole-center clearance: {min_hole_clr:.2f} mm (hole drill R={M3_DRILL_D_MM/2:.1f} mm)")

    # 4. Inside board outline check (except allowed edge lips of J1 & CARDREADER)
    for c in comp_infos:
        for pi in c["pads"]:
            b = pad_aabb_u(pi)
            x1, y1 = u_to_mm(b[0], b[1])
            x2, y2 = u_to_mm(b[2], b[3])
            if not (-0.6 <= x1 and x2 <= BOARD_W_MM + 0.6 and 0.2 <= y1 and y2 <= BOARD_H_MM - 0.2):
                errs.append(f"Out of bounds: {c['des']}.{pi['num']} [{x1:.2f}..{x2:.2f}, {y1:.2f}..{y2:.2f}]")

    # 5. Unique IDs check
    ids = []
    for s in pcb["shape"]:
        if s.startswith("LIB~"):
            parts = s.split("#@$")
            ids.append(parts[0].split("~")[6])
            for sub in parts[1:]:
                f = sub.split("~")
                t = f[0]
                if t == "PAD":
                    ids.append(f[12])
                elif t == "TRACK":
                    ids.append(f[5])
                elif t == "ARC":
                    ids.append(f[6])
                elif t == "CIRCLE":
                    ids.append(f[6])
                elif t == "SOLIDREGION":
                    ids.append(f[5])
                elif t == "HOLE":
                    ids.append(f[4])
                elif t == "TEXT":
                    ids.append(f[13])
                elif t == "SVGNODE":
                    d = json.loads(sub[len("SVGNODE~") :])
                    ids.append(d["gId"])
        else:
            f = s.split("~")
            t = f[0]
            if t == "TRACK":
                ids.append(f[5])
            elif t == "ARC":
                ids.append(f[6])
            elif t == "HOLE":
                ids.append(f[4])
            elif t == "TEXT":
                ids.append(f[13])
    assert len(ids) == len(set(ids)), f"Duplicate gge IDs found: {len(ids)} vs {len(set(ids))}"

    # 6. Diagnostic plot
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches

    fig, ax = plt.subplots(figsize=(12, 8.5), dpi=160)
    ax.set_facecolor("#111317")
    ax.plot([0, BOARD_W_MM, BOARD_W_MM, 0, 0], [0, 0, BOARD_H_MM, BOARD_H_MM, 0], color="#FF00FF", lw=2)

    for hx, hy in M3_HOLES_MM:
        ax.add_patch(patches.Circle((hx, hy), M3_DRILL_D_MM / 2, fc="#333", ec="#FFF", lw=1.2, zorder=5))
        ax.add_patch(patches.Circle((hx, hy), M3_KEEPOUT_R_MM, fc="none", ec="#777", ls="--", lw=0.8, zorder=4))

    # Draw signal ratlines (exclude GND and +3V3 so signal paths are super clear)
    net_pts = defaultdict(list)
    for c in comp_infos:
        for pi in c["pads"]:
            px, py = u_to_mm(pi["x_u"], pi["y_u"])
            net_pts[pi["net"]].append((px, py))
    for net, pts in net_pts.items():
        if len(pts) < 2 or net in ("GND", "+3V3", "+5V_USB"):
            continue
        for i in range(len(pts) - 1):
            ax.plot([pts[i][0], pts[i + 1][0]], [pts[i][1], pts[i + 1][1]], color="#4DA6FF", lw=0.6, alpha=0.55, zorder=1)

    for s in pcb["shape"]:
        if not s.startswith("LIB~"):
            continue
        parts = s.split("#@$")
        des = next((sub.split("~")[10] for sub in parts[1:] if sub.startswith("TEXT~P~")), "?")
        for sub in parts[1:]:
            f = sub.split("~")
            if f[0] == "PAD":
                px, py = u_to_mm(float(f[2]), float(f[3]))
                w, h = float(f[4]) * U_TO_MM, float(f[5]) * U_TO_MM
                r = int(float(f[11] or 0)) % 360
                if r in (90, 270):
                    w, h = h, w
                col = "#22CC66" if f[7] == "GND" else ("#FF8800" if f[7] in ("+3V3", "+5V_USB", "VSYS", "VBAT_LI") else ("#E5C100" if f[6] == "11" else "#E04444"))
                ax.add_patch(patches.Rectangle((px - w / 2, py - h / 2), w, h, fc=col, ec="#FFF", lw=0.25, alpha=0.9, zorder=3))
            elif f[0] == "TRACK" and f[2] == "3":
                nums = [float(v) for v in f[4].split()]
                pts = [u_to_mm(nums[k], nums[k + 1]) for k in range(0, len(nums) - 1, 2)]
                ax.plot([q[0] for q in pts], [q[1] for q in pts], color="#FFCC00", lw=0.7, alpha=0.85, zorder=2)
            elif f[0] == "TEXT" and f[1] == "P":
                lx, ly = u_to_mm(float(f[2]), float(f[3]))
                ax.text(lx, ly, des, color="#FFEA80", fontsize=5.8, ha="center", va="center", weight="bold", zorder=6)
    for s in pcb["shape"]:
        if s.startswith("TEXT~L~"):
            tf = s.split("~")
            lx, ly = u_to_mm(float(tf[2]), float(tf[3]))
            ax.text(lx, ly, tf[10], color="#FFFFFF", fontsize=6.4, ha="center", va="center", weight="bold", zorder=7)

    ax.set_xlim(-2, BOARD_W_MM + 2)
    ax.set_ylim(BOARD_H_MM + 2, -2)  # Y-down matching EasyEDA!
    ax.set_aspect("equal")
    ax.set_title(f"Modular Programmer STM32 v2 — 64x44 mm Placement Check (min clr={min_clr:.2f} mm)", color="white")
    ax.tick_params(colors="white")
    fig.savefig(PLOT_PATH, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Verified 65 components, {len(ids)} unique IDs. Rendered diagnostic preview: {PLOT_PATH}")
    if errs:
        for e in errs[:25]:
            print("  VIOLATION:", e)
        assert not errs, f"{len(errs)} placement violations found!"


def main() -> None:
    raw = json.load(open(RAW_PCB_PATH))
    idgen = IdGen(start=200000)
    placement = build_placement()

    out = copy.deepcopy(raw)
    out["head"]["x"] = fmt(X0_U)
    out["head"]["y"] = fmt(Y0_U + BOARD_H_MM * MM_TO_U)
    out["BBox"] = {
        "x": round(X0_U - 4, 1),
        "y": round(Y0_U - 4, 1),
        "width": round(BOARD_W_MM * MM_TO_U + 8, 1),
        "height": round(BOARD_H_MM * MM_TO_U + 8, 1),
    }
    out["DRCRULE"] = {
        "Default": {"trackWidth": 1, "clearance": 0.6, "viaHoleDiameter": 2.4, "viaHoleD": 1.2},
        "isRealtime": True,
        "isDrcOnRoutingOrPlaceVia": False,
        "checkObjectToCopperarea": True,
        "showDRCRangeLine": True,
    }
    all_nets = sorted(
        {
            sub.split("~")[7]
            for s in raw["shape"]
            if s.startswith("LIB~")
            for sub in s.split("#@$")
            if sub.startswith("PAD~") and sub.split("~")[7]
        }
    )
    special_nets = []
    for n in all_nets:
        if n in ("+5V_USB", "VBAT_LI", "VSYS", "TGT_3V3"):
            w = "1.77px"
        elif n in ("+3V3", "GND"):
            w = "1.18px"
        else:
            w = "1px"
        special_nets.append({"net": n, "width": w, "clearance": "0.6px", "viaHoleD": "1.2px", "viaHoleDiameter": "2.4px"})
    out["routerRule"] = {
        "unit": "mm",
        "trackWidth": 0.254,
        "trackClearance": 0.152,
        "viaHoleD": 0.305,
        "viaDiameter": 0.61,
        "routerLayers": [1, 2],
        "smdClearance": 0.152,
        "specialNets": special_nets,
        "nets": all_nets,
        "padsCount": 225,
        "skipNets": [],
        "realtime": True,
    }

    new_shapes = []
    comp_infos = []

    for s in raw["shape"]:
        if not s.startswith("LIB~"):
            continue
        parts = s.split("#@$")
        des = next(sub.split("~")[10] for sub in parts[1:] if sub.startswith("TEXT~P~"))
        tx_mm, ty_mm, rot, lbl_off = placement[des]
        lib_new, info = transform_lib(s, tx_mm, ty_mm, rot, idgen, lbl_offset_mm=lbl_off, lbl_rot=0, hide_value_text=True)
        new_shapes.append(lib_new)
        comp_infos.append(info)

    # Board outline + 4x M3 mounting holes (3.2 mm drill -> r = 1.6 mm = 6.2992 EasyEDA units)
    new_shapes.extend(make_board_outline(idgen))
    m3_r_u = (M3_DRILL_D_MM / 2.0) * MM_TO_U
    for hx, hy in M3_HOLES_MM:
        hxu, hyu = mm_to_u(hx, hy)
        new_shapes.append(f"HOLE~{fmt(hxu)}~{fmt(hyu)}~{fmt(m3_r_u)}~{idgen.gge()}~0")

    # Silkscreen legends & title (TopSilkLayer = "3") — positioned clear of all pads & designators
    silk_labels = [
        ("STM32 PROG v2.1", 43.0, 3.0, 1.25, 0.20, 0),
        ("USB-C", 10.4, 14.5, 0.9, 0.16, 0),
        ("PWR", 9.8, 25.0, 0.9, 0.16, 0),
        ("BAT", 12.0, 8.2, 0.85, 0.16, 0),
        ("CHRG", 24.2, 1.4, 0.75, 0.15, 0),
        ("FULL", 28.2, 1.4, 0.75, 0.15, 0),
        ("SD", 52.1, 18.2, 1.0, 0.16, 0),
        ("RST", 22.5, 29.6, 0.9, 0.16, 0),
        ("PROG", 52.5, 28.0, 0.9, 0.16, 0),
        ("ERR", 49.5, 35.8, 0.8, 0.15, 0),
        ("OK", 49.5, 42.6, 0.8, 0.15, 0),
        ("SELF", 14.5, 37.8, 0.8, 0.15, 0),
        ("3V3", 24.5, 37.8, 0.8, 0.15, 0),
        ("SWD", 31.5, 34.0, 0.85, 0.15, 0),
        ("UART", 40.5, 37.8, 0.8, 0.15, 0),
    ]
    for txt, sx, sy, sh, st, sr in silk_labels:
        new_shapes.append(make_silk_text(txt, sx, sy, idgen, height_mm=sh, stroke_mm=st, layer="3", rot=sr))

    out["shape"] = new_shapes
    verify_and_plot(out, comp_infos, placement)

    os.makedirs(os.path.dirname(STAGE_PCB_PATH), exist_ok=True)
    with open(OUT_PCB_PATH, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    with open(STAGE_PCB_PATH, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"Wrote placed PCB JSON ({os.path.getsize(OUT_PCB_PATH)} bytes) to:\n  {OUT_PCB_PATH}\n  {STAGE_PCB_PATH}")


if __name__ == "__main__":
    main()
