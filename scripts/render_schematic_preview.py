#!/usr/bin/env python3
"""Render an EasyEDA Standard-style schematic preview (v2.0) for Modular Programmer STM32."""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches


# EasyEDA Standard palette
C_BG = "#FFFFFF"
C_GRID = "#ECECEC"
C_BORDER = "#000080"
C_BLOCK_EDGE = "#8BA8C4"
C_BLOCK_HDR = "#EDF3F9"
C_WIRE = "#008800"
C_PIN = "#880000"
C_BODY_EDGE = "#880000"
C_BODY_FILL = "#FFFDF0"
C_IC_FILL = "#FFFFE8"
C_DES = "#000080"
C_VAL = "#000080"
C_PIN_NUM = "#444444"
C_PIN_NAME = "#000080"
C_PWR = "#CC0000"
C_GND = "#000000"
C_NET = "#0055AA"
C_NC = "#AA0000"
C_NOTE = "#335577"

FONT = "DejaVu Sans"


def setup_canvas():
    fig, ax = plt.subplots(figsize=(24, 15), dpi=190)
    fig.patch.set_facecolor(C_BG)
    ax.set_facecolor(C_BG)
    ax.set_xlim(0, 240)
    ax.set_ylim(0, 150)
    ax.set_aspect("equal")
    ax.axis("off")

    gx, gy = [], []
    for x in range(4, 238, 4):
        for y in range(4, 148, 4):
            gx.append(x)
            gy.append(y)
    ax.scatter(gx, gy, s=0.6, color=C_GRID, marker=".", zorder=0)

    ax.add_patch(patches.Rectangle((2, 3), 236, 144, fill=False, ec=C_BORDER, lw=1.4, zorder=1))
    ax.add_patch(patches.Rectangle((3.5, 4.5), 233, 141, fill=False, ec=C_BORDER, lw=0.8, zorder=1))

    for idx, x_mid in enumerate([23, 62, 101, 140, 179, 218], start=1):
        ax.text(x_mid, 146.2, str(idx), ha="center", va="center", fontsize=7.5, color=C_BORDER, fontfamily=FONT)
        ax.text(x_mid, 3.7, str(idx), ha="center", va="center", fontsize=7.5, color=C_BORDER, fontfamily=FONT)
    for x_tick in [42.5, 81.5, 120.5, 159.5, 198.5]:
        ax.plot([x_tick, x_tick], [145.5, 147], color=C_BORDER, lw=0.7)
        ax.plot([x_tick, x_tick], [3, 4.5], color=C_BORDER, lw=0.7)
    for letter, y_mid in [("A", 127.5), ("B", 92.5), ("C", 57.5), ("D", 22.5)]:
        ax.text(2.75, y_mid, letter, ha="center", va="center", fontsize=7.5, color=C_BORDER, fontfamily=FONT)
        ax.text(237.25, y_mid, letter, ha="center", va="center", fontsize=7.5, color=C_BORDER, fontfamily=FONT)
    for y_tick in [110, 75, 40]:
        ax.plot([2, 3.5], [y_tick, y_tick], color=C_BORDER, lw=0.7)
        ax.plot([236.5, 238], [y_tick, y_tick], color=C_BORDER, lw=0.7)

    return fig, ax


def draw_block(ax, x1, y1, x2, y2, title):
    w, h = x2 - x1, y2 - y1
    ax.add_patch(
        patches.Rectangle((x1, y1), w, h, fill=False, ec=C_BLOCK_EDGE, lw=0.9, ls="--", zorder=1)
    )
    hdr_h = 3.4
    ax.add_patch(
        patches.Rectangle((x1, y2 - hdr_h), w, hdr_h, facecolor=C_BLOCK_HDR, ec=C_BLOCK_EDGE, lw=0.8, zorder=1)
    )
    ax.text(
        x1 + 1.5, y2 - hdr_h / 2, title,
        ha="left", va="center", fontsize=8.3, fontweight="bold", color=C_DES, fontfamily=FONT, zorder=2
    )


def wire(ax, pts, color=C_WIRE, lw=1.15):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=3)


def dot(ax, x, y, color=C_WIRE):
    ax.add_patch(patches.Circle((x, y), 0.36, facecolor=color, edgecolor=color, zorder=6))


def draw_nc(ax, x, y):
    d = 0.52
    ax.plot([x - d, x + d], [y - d, y + d], color=C_NC, lw=1.05, zorder=5)
    ax.plot([x - d, x + d], [y + d, y - d], color=C_NC, lw=1.05, zorder=5)


def draw_gnd(ax, x, y, wire_len=1.2):
    wire(ax, [(x, y), (x, y - wire_len)], color=C_GND, lw=1.0)
    yb = y - wire_len
    ax.plot([x - 1.45, x + 1.45], [yb, yb], color=C_GND, lw=1.2, zorder=4)
    ax.plot([x - 0.9, x + 0.9], [yb - 0.6, yb - 0.6], color=C_GND, lw=1.1, zorder=4)
    ax.plot([x - 0.4, x + 0.4], [yb - 1.2, yb - 1.2], color=C_GND, lw=1.0, zorder=4)
    ax.text(x, yb - 2.1, "GND", ha="center", va="center", fontsize=5.8, color=C_GND, fontfamily=FONT, zorder=5)


def draw_pwr(ax, x, y, name, direction="up", wire_len=1.3, fs=6.3):
    if direction == "up":
        wire(ax, [(x, y), (x, y + wire_len)], color=C_PWR, lw=1.1)
        yt = y + wire_len
        ax.plot([x - 1.15, x + 1.15], [yt, yt], color=C_PWR, lw=1.4, zorder=4)
        ax.text(x, yt + 0.95, name, ha="center", va="center", fontsize=fs, fontweight="bold", color=C_PWR, fontfamily=FONT, zorder=5)
    elif direction == "left":
        wire(ax, [(x, y), (x - wire_len, y)], color=C_PWR, lw=1.1)
        xt = x - wire_len
        ax.plot([xt, xt], [y - 1.0, y + 1.0], color=C_PWR, lw=1.4, zorder=4)
        ax.text(xt - 0.5, y, name, ha="right", va="center", fontsize=fs, fontweight="bold", color=C_PWR, fontfamily=FONT, zorder=5)
    elif direction == "right":
        wire(ax, [(x, y), (x + wire_len, y)], color=C_PWR, lw=1.1)
        xt = x + wire_len
        ax.plot([xt, xt], [y - 1.0, y + 1.0], color=C_PWR, lw=1.4, zorder=4)
        ax.text(xt + 0.5, y, name, ha="left", va="center", fontsize=fs, fontweight="bold", color=C_PWR, fontfamily=FONT, zorder=5)


def draw_netflag(ax, x, y, name, side="right", color=C_NET, fs=5.8):
    # Generous width scaled to bold uppercase DejaVu Sans metrics so text never overflows
    char_w = 0.72 * (fs / 5.8)
    w = max(5.6, len(name) * char_w + 2.15)
    h = 1.72
    if side == "right":
        poly = [(x, y), (x + 0.95, y + h / 2), (x + w, y + h / 2), (x + w, y - h / 2), (x + 0.95, y - h / 2)]
        tx, ha = x + 1.25, "left"
    else:
        poly = [(x, y), (x - 0.95, y + h / 2), (x - w, y + h / 2), (x - w, y - h / 2), (x - 0.95, y - h / 2)]
        tx, ha = x - 1.25, "right"
    ax.add_patch(patches.Polygon(poly, closed=True, facecolor="#F2F7FF", edgecolor=color, lw=0.85, zorder=5))
    ax.text(tx, y, name, ha=ha, va="center", fontsize=fs, fontweight="bold", color=color, fontfamily=FONT, zorder=6)


def draw_resistor(ax, cx, cy, des, val, orient="H", length=4.6, label_side="top", fs=5.8):
    half = length / 2.0
    bw = 3.0
    bh = 0.92
    if orient == "H":
        x1, x2 = cx - half, cx + half
        bx1 = cx - bw / 2.0
        wire(ax, [(x1, cy), (bx1, cy)], color=C_PIN, lw=1.0)
        wire(ax, [(bx1 + bw, cy), (x2, cy)], color=C_PIN, lw=1.0)
        ax.add_patch(patches.Rectangle((bx1, cy - bh / 2.0), bw, bh, facecolor=C_BODY_FILL, ec=C_BODY_EDGE, lw=1.0, zorder=4))
        if label_side == "top":
            ax.text(cx, cy + bh / 2.0 + 0.32, f"{des} {val}", ha="center", va="bottom", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
        elif label_side == "bottom":
            ax.text(cx, cy - bh / 2.0 - 0.32, f"{des} {val}", ha="center", va="top", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
        elif label_side == "split":
            ax.text(cx, cy + bh / 2.0 + 0.28, des, ha="center", va="bottom", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
            ax.text(cx, cy - bh / 2.0 - 0.28, val, ha="center", va="top", fontsize=fs, color=C_VAL, fontfamily=FONT, zorder=5)
        return (x1, cy), (x2, cy)
    else:
        y1, y2 = cy - half, cy + half
        by1 = cy - bw / 2.0
        wire(ax, [(cx, y1), (cx, by1)], color=C_PIN, lw=1.0)
        wire(ax, [(cx, by1 + bw), (cx, y2)], color=C_PIN, lw=1.0)
        ax.add_patch(patches.Rectangle((cx - bh / 2.0, by1), bh, bw, facecolor=C_BODY_FILL, ec=C_BODY_EDGE, lw=1.0, zorder=4))
        if label_side == "right":
            ax.text(cx + bh / 2.0 + 0.42, cy + 0.48, des, ha="left", va="center", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
            ax.text(cx + bh / 2.0 + 0.42, cy - 0.62, val, ha="left", va="center", fontsize=fs, color=C_VAL, fontfamily=FONT, zorder=5)
        elif label_side == "left":
            ax.text(cx - bh / 2.0 - 0.42, cy + 0.48, des, ha="right", va="center", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
            ax.text(cx - bh / 2.0 - 0.42, cy - 0.62, val, ha="right", va="center", fontsize=fs, color=C_VAL, fontfamily=FONT, zorder=5)
        elif label_side == "right_inline":
            ax.text(cx + bh / 2.0 + 0.42, cy, f"{des} {val}", ha="left", va="center", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
        return (cx, y1), (cx, y2)


def draw_cap(ax, cx, cy, des, val, orient="V", length=3.6, label_side="right", fs=5.7):
    half = length / 2.0
    gap = 0.5
    plate = 1.7
    if orient == "V":
        y1, y2 = cy - half, cy + half
        wire(ax, [(cx, y1), (cx, cy - gap / 2)], color=C_PIN, lw=1.0)
        wire(ax, [(cx, cy + gap / 2), (cx, y2)], color=C_PIN, lw=1.0)
        ax.plot([cx - plate / 2, cx + plate / 2], [cy - gap / 2, cy - gap / 2], color=C_BODY_EDGE, lw=1.35, zorder=4)
        ax.plot([cx - plate / 2, cx + plate / 2], [cy + gap / 2, cy + gap / 2], color=C_BODY_EDGE, lw=1.35, zorder=4)
        if label_side == "right":
            ax.text(cx + plate / 2 + 0.38, cy + 0.48, des, ha="left", va="center", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
            ax.text(cx + plate / 2 + 0.38, cy - 0.58, val, ha="left", va="center", fontsize=fs, color=C_VAL, fontfamily=FONT, zorder=5)
        elif label_side == "left":
            ax.text(cx - plate / 2 - 0.38, cy + 0.48, des, ha="right", va="center", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
            ax.text(cx - plate / 2 - 0.38, cy - 0.58, val, ha="right", va="center", fontsize=fs, color=C_VAL, fontfamily=FONT, zorder=5)
        return (cx, y1), (cx, y2)
    else:
        x1, x2 = cx - half, cx + half
        wire(ax, [(x1, cy), (cx - gap / 2, cy)], color=C_PIN, lw=1.0)
        wire(ax, [(cx + gap / 2, cy), (x2, cy)], color=C_PIN, lw=1.0)
        ax.plot([cx - gap / 2, cx - gap / 2], [cy - plate / 2, cy + plate / 2], color=C_BODY_EDGE, lw=1.35, zorder=4)
        ax.plot([cx + gap / 2, cx + gap / 2], [cy - plate / 2, cy + plate / 2], color=C_BODY_EDGE, lw=1.35, zorder=4)
        if label_side == "top":
            ax.text(cx, cy + plate / 2 + 0.35, f"{des} {val}", ha="center", va="bottom", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
        elif label_side == "bottom":
            ax.text(cx, cy - plate / 2 - 0.35, f"{des} {val}", ha="center", va="top", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
        return (x1, cy), (x2, cy)


def draw_led(ax, cx, cy, des, color_lbl, led_fill="#FF4444", dir_sign=1, fs=5.7):
    half = 2.0
    x1, x2 = cx - half, cx + half
    wire(ax, [(x1, cy), (cx - 0.8, cy)], color=C_PIN, lw=1.0)
    wire(ax, [(cx + 0.8, cy), (x2, cy)], color=C_PIN, lw=1.0)
    if dir_sign > 0:
        tri = [(cx - 0.8, cy + 0.8), (cx - 0.8, cy - 0.8), (cx + 0.8, cy)]
        kx = cx + 0.8
    else:
        tri = [(cx + 0.8, cy + 0.8), (cx + 0.8, cy - 0.8), (cx - 0.8, cy)]
        kx = cx - 0.8
    ax.add_patch(patches.Polygon(tri, closed=True, facecolor=led_fill, edgecolor=C_BODY_EDGE, lw=0.9, zorder=4))
    ax.plot([kx, kx], [cy - 0.85, cy + 0.85], color=C_BODY_EDGE, lw=1.35, zorder=4)
    ax.annotate("", xy=(cx + 0.4 * dir_sign, cy + 1.7), xytext=(cx - 0.1 * dir_sign, cy + 0.95),
                arrowprops=dict(arrowstyle="->", color=C_BODY_EDGE, lw=0.8), zorder=5)
    ax.text(cx, cy + 1.85, des, ha="center", va="bottom", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
    ax.text(cx, cy - 1.2, color_lbl, ha="center", va="top", fontsize=fs - 0.3, color=C_VAL, fontfamily=FONT, zorder=5)
    return (x1, cy), (x2, cy)


def draw_schottky(ax, cx, cy, des, val, fs=5.8):
    half = 2.2
    x1, x2 = cx - half, cx + half
    wire(ax, [(x1, cy), (cx - 0.85, cy)], color=C_PIN, lw=1.0)
    wire(ax, [(cx + 0.85, cy), (x2, cy)], color=C_PIN, lw=1.0)
    tri = [(cx - 0.85, cy + 0.88), (cx - 0.85, cy - 0.88), (cx + 0.85, cy)]
    ax.add_patch(patches.Polygon(tri, closed=True, facecolor=C_BODY_FILL, edgecolor=C_BODY_EDGE, lw=1.0, zorder=4))
    kx = cx + 0.85
    ax.plot([kx - 0.3, kx, kx, kx + 0.3], [cy - 0.88, cy - 0.88, cy + 0.88, cy + 0.88], color=C_BODY_EDGE, lw=1.2, zorder=4)
    ax.text(cx, cy + 1.2, f"{des} ({val})", ha="center", va="bottom", fontsize=fs, color=C_DES, fontfamily=FONT, zorder=5)
    ax.text(x1 + 0.45, cy - 1.1, "A", ha="center", va="top", fontsize=5.1, color=C_PIN_NUM, fontfamily=FONT)
    ax.text(x2 - 0.45, cy - 1.1, "K", ha="center", va="top", fontsize=5.1, color=C_PIN_NUM, fontfamily=FONT)
    return (x1, cy), (x2, cy)


def draw_pmos(ax, cx, cy, des="Q1", val="AO3401A"):
    r = 3.0
    ax.add_patch(patches.Circle((cx, cy), r, facecolor=C_BODY_FILL, edgecolor=C_BODY_EDGE, lw=1.1, zorder=4))
    gx_bar = cx - 1.25
    ch_x = cx - 0.4
    ax.plot([gx_bar, gx_bar], [cy - 1.4, cy + 1.4], color=C_BODY_EDGE, lw=1.2, zorder=5)
    for yy in [cy + 1.05, cy, cy - 1.05]:
        ax.plot([ch_x, ch_x], [yy - 0.4, yy + 0.4], color=C_BODY_EDGE, lw=1.2, zorder=5)
    ax.annotate("", xy=(cx + 0.85, cy), xytext=(ch_x, cy),
                arrowprops=dict(arrowstyle="->", color=C_BODY_EDGE, lw=1.0), zorder=5)
    ax.plot([ch_x, cx + 1.0, cx + 1.0], [cy + 1.1, cy + 1.1, cy + 4.1], color=C_BODY_EDGE, lw=1.0, zorder=5)
    ax.plot([ch_x, cx + 1.0, cx + 1.0], [cy - 1.1, cy - 1.1, cy - 4.1], color=C_BODY_EDGE, lw=1.0, zorder=5)
    ax.plot([ch_x, cx + 1.0], [cy, cy], color=C_BODY_EDGE, lw=0.9, zorder=5)

    dx = cx + 1.75
    ax.plot([cx + 1.0, dx, dx, cx + 1.0], [cy - 1.1, cy - 1.1, cy + 1.1, cy + 1.1], color=C_BODY_EDGE, lw=0.8, zorder=5)
    dtri = [(dx - 0.42, cy - 0.35), (dx + 0.42, cy - 0.35), (dx, cy + 0.4)]
    ax.add_patch(patches.Polygon(dtri, closed=True, facecolor=C_BODY_EDGE, edgecolor=C_BODY_EDGE, lw=0.7, zorder=6))
    ax.plot([dx - 0.42, dx + 0.42], [cy + 0.4, cy + 0.4], color=C_BODY_EDGE, lw=0.9, zorder=6)

    g_pt = (cx - 4.6, cy - 1.1)
    s_pt = (cx + 1.0, cy + 4.3)
    d_pt = (cx + 1.0, cy - 4.3)
    wire(ax, [g_pt, (gx_bar, cy - 1.1)], color=C_PIN, lw=1.0)
    wire(ax, [(cx + 1.0, cy + 2.8), s_pt], color=C_PIN, lw=1.0)
    wire(ax, [(cx + 1.0, cy - 2.8), d_pt], color=C_PIN, lw=1.0)

    ax.text(cx - 3.3, cy - 0.45, "1:G", ha="center", va="bottom", fontsize=5.5, color=C_PIN_NUM, fontfamily=FONT, zorder=6)
    ax.text(cx + 1.65, cy + 3.45, "2:S", ha="left", va="center", fontsize=5.5, color=C_PIN_NUM, fontfamily=FONT, zorder=6)
    ax.text(cx + 1.65, cy - 3.45, "3:D", ha="left", va="center", fontsize=5.5, color=C_PIN_NUM, fontfamily=FONT, zorder=6)

    ax.text(cx - 0.4, cy + 4.4, des, ha="right", va="bottom", fontsize=6.3, fontweight="bold", color=C_DES, fontfamily=FONT)
    ax.text(cx - 0.4, cy + 3.2, val, ha="right", va="bottom", fontsize=5.6, color=C_VAL, fontfamily=FONT)
    return g_pt, s_pt, d_pt


def draw_tact_switch(ax, cx, cy, des, sub_lbl, fs=5.7):
    p_top = (cx, cy + 2.3)
    p_bot = (cx, cy - 2.3)
    wire(ax, [p_top, (cx, cy + 0.95)], color=C_PIN, lw=1.0)
    wire(ax, [p_bot, (cx, cy - 0.95)], color=C_PIN, lw=1.0)
    ax.add_patch(patches.Circle((cx, cy + 0.95), 0.25, facecolor=C_BG, ec=C_BODY_EDGE, lw=0.9, zorder=5))
    ax.add_patch(patches.Circle((cx, cy - 0.95), 0.25, facecolor=C_BG, ec=C_BODY_EDGE, lw=0.9, zorder=5))
    ax.plot([cx - 0.9, cx - 0.9], [cy - 0.95, cy + 0.95], color=C_BODY_EDGE, lw=1.2, zorder=4)
    ax.plot([cx - 1.45, cx - 0.9], [cy, cy], color=C_BODY_EDGE, lw=1.0, zorder=4)
    ax.text(cx - 1.75, cy + 0.48, des, ha="right", va="center", fontsize=fs, fontweight="bold", color=C_DES, fontfamily=FONT)
    ax.text(cx - 1.75, cy - 0.68, sub_lbl, ha="right", va="center", fontsize=fs - 0.4, color=C_VAL, fontfamily=FONT)
    return p_top, p_bot


def draw_slide_switch(ax, x, y, des="SW_PWR", val="MSK12C02"):
    p1 = (x, y + 2.8)
    p3 = (x, y - 2.8)
    p2 = (x + 3.8, y)
    ax.add_patch(patches.Rectangle((x + 0.4, y - 3.3), 3.0, 6.6, fill=False, ec=C_BODY_EDGE, lw=0.8, ls=":", zorder=3))
    wire(ax, [p1, (x + 1.0, y + 2.8)], color=C_PIN, lw=1.0)
    wire(ax, [p3, (x + 1.0, y - 2.8)], color=C_PIN, lw=1.0)
    wire(ax, [p2, (x + 2.75, y)], color=C_PIN, lw=1.0)
    for px, py in [(x + 1.0, y + 2.8), (x + 1.0, y - 2.8), (x + 2.75, y)]:
        ax.add_patch(patches.Circle((px, py), 0.25, facecolor=C_BG, ec=C_BODY_EDGE, lw=0.9, zorder=5))
    ax.plot([x + 2.75, x + 1.15], [y, y + 2.65], color=C_BODY_EDGE, lw=1.3, zorder=5)
    ax.text(x + 2.0, y + 3.65, des, ha="center", va="bottom", fontsize=5.9, fontweight="bold", color=C_DES, fontfamily=FONT)
    ax.text(x + 2.0, y - 3.65, val, ha="center", va="top", fontsize=5.3, color=C_VAL, fontfamily=FONT)
    ax.text(x + 0.85, y + 2.0, "1", ha="center", va="top", fontsize=4.9, color=C_PIN_NUM, fontfamily=FONT)
    ax.text(x + 0.85, y - 2.0, "3", ha="center", va="bottom", fontsize=4.9, color=C_PIN_NUM, fontfamily=FONT)
    ax.text(x + 3.1, y + 0.48, "2", ha="left", va="bottom", fontsize=4.9, color=C_PIN_NUM, fontfamily=FONT)
    return p1, p2, p3


def draw_crystal(ax, cx, cy, des="Y1", val="8 MHz"):
    p_top = (cx, cy + 2.2)
    p_bot = (cx, cy - 2.2)
    wire(ax, [p_top, (cx, cy + 0.82)], color=C_PIN, lw=1.0)
    wire(ax, [p_bot, (cx, cy - 0.82)], color=C_PIN, lw=1.0)
    ax.plot([cx - 1.1, cx + 1.1], [cy + 0.82, cy + 0.82], color=C_BODY_EDGE, lw=1.2, zorder=4)
    ax.plot([cx - 1.1, cx + 1.1], [cy - 0.82, cy - 0.82], color=C_BODY_EDGE, lw=1.2, zorder=4)
    ax.add_patch(patches.Rectangle((cx - 0.88, cy - 0.4), 1.76, 0.8, facecolor=C_BODY_FILL, ec=C_BODY_EDGE, lw=1.0, zorder=5))
    ax.text(cx + 1.35, cy + 0.5, des, ha="left", va="center", fontsize=5.9, fontweight="bold", color=C_DES, fontfamily=FONT)
    ax.text(cx + 1.35, cy - 0.65, val, ha="left", va="center", fontsize=5.7, color=C_VAL, fontfamily=FONT)
    return p_top, p_bot


def draw_ic(ax, x1, y1, x2, y2, des, val, sub="", left_pins=None, right_pins=None, pin_len=2.1, fs_pin=5.9, stack_title=False):
    w, h = x2 - x1, y2 - y1
    ax.add_patch(patches.Rectangle((x1, y1), w, h, facecolor=C_IC_FILL, ec=C_BODY_EDGE, lw=1.2, zorder=2))
    if stack_title:
        cx = (x1 + x2) / 2
        ax.text(cx, y2 + 1.75, des, ha="center", va="bottom", fontsize=6.7, fontweight="bold", color=C_DES, fontfamily=FONT)
        ax.text(cx, y2 + 0.45, val, ha="center", va="bottom", fontsize=5.9, color=C_VAL, fontfamily=FONT)
    else:
        ax.text(x1 + 0.4, y2 + 0.55, des, ha="left", va="bottom", fontsize=7.0, fontweight="bold", color=C_DES, fontfamily=FONT)
        ax.text(x2 - 0.4, y2 + 0.55, val, ha="right", va="bottom", fontsize=6.2, color=C_VAL, fontfamily=FONT)
    if sub:
        ax.text((x1 + x2) / 2, y1 - 0.7, sub, ha="center", va="top", fontsize=5.6, color=C_NOTE, fontfamily=FONT)

    pts = {}
    if left_pins:
        for num, name, py in left_pins:
            tx = x1 - pin_len
            wire(ax, [(tx, py), (x1, py)], color=C_PIN, lw=1.05)
            ax.text(x1 - 0.35, py + 0.32, str(num), ha="right", va="bottom", fontsize=fs_pin - 0.7, color=C_PIN_NUM, fontfamily=FONT)
            ax.text(x1 + 0.55, py, name, ha="left", va="center", fontsize=fs_pin, color=C_PIN_NAME, fontfamily=FONT)
            pts[f"L_{num}"] = (tx, py)
    if right_pins:
        for num, name, py in right_pins:
            tx = x2 + pin_len
            wire(ax, [(x2, py), (tx, py)], color=C_PIN, lw=1.05)
            ax.text(x2 + 0.35, py + 0.32, str(num), ha="left", va="bottom", fontsize=fs_pin - 0.7, color=C_PIN_NUM, fontfamily=FONT)
            ax.text(x2 - 0.55, py, name, ha="right", va="center", fontsize=fs_pin, color=C_PIN_NAME, fontfamily=FONT)
            pts[f"R_{num}"] = (tx, py)
    return pts


def draw_jumper(ax, x1, x2, y, des="JP1", val="TGT_PWR"):
    cx = (x1 + x2) / 2
    ax.add_patch(patches.Rectangle((cx - 2.2, y - 1.05), 4.4, 2.1, facecolor=C_BODY_FILL, ec=C_BODY_EDGE, lw=0.9, zorder=3))
    wire(ax, [(x1, y), (cx - 1.15, y)], color=C_PIN, lw=1.0)
    wire(ax, [(cx + 1.15, y), (x2, y)], color=C_PIN, lw=1.0)
    ax.add_patch(patches.Circle((cx - 1.15, y), 0.3, facecolor=C_BODY_EDGE, ec=C_BODY_EDGE, zorder=5))
    ax.add_patch(patches.Circle((cx + 1.15, y), 0.3, facecolor=C_BODY_EDGE, ec=C_BODY_EDGE, zorder=5))
    ax.plot([cx - 1.15, cx + 1.15], [y, y], color=C_BODY_EDGE, lw=1.4, ls="--", zorder=5)
    ax.text(cx, y + 1.25, f"{des} ({val})", ha="center", va="bottom", fontsize=5.8, fontweight="bold", color=C_DES, fontfamily=FONT)
    ax.text(cx - 1.15, y - 1.25, "1", ha="center", va="top", fontsize=5.0, color=C_PIN_NUM, fontfamily=FONT)
    ax.text(cx + 1.15, y - 1.25, "2", ha="center", va="top", fontsize=5.0, color=C_PIN_NUM, fontfamily=FONT)
    return (x1, y), (x2, y)


def build_schematic(out_path: Path):
    fig, ax = setup_canvas()

    # =========================================================================
    # BLOCK 1: POWER (USB-C + TP4056 + Power-Path + AP2112K-3.3)
    # =========================================================================
    draw_block(ax, 5, 87, 118, 144, "1. ПИТАНИЕ И ЗАРЯД: USB-C + TP4056 + POWER-PATH + AP2112K-3.3")

    # J1 USB-C (shifted slightly left for comfortable flag clearance before C4)
    j1_pins = [
        ("A4/B9..", "VBUS", 131.0),
        ("A6/B6", "D+", 126.0),
        ("A7/B7", "D-", 121.0),
        ("A5", "CC1", 116.0),
        ("B5", "CC2", 110.5),
        ("A1/SH..", "GND", 104.5),
    ]
    j1 = draw_ic(ax, 7.0, 102, 20.5, 134, "J1", "TYPE-C-31-M-12", sub="LCSC: C165948", right_pins=j1_pins, pin_len=1.9)

    wire(ax, [j1["R_A4/B9.."], (26.5, 131.0), (26.5, 134.8)])
    draw_pwr(ax, 26.5, 134.8, "+5V_USB", direction="up", wire_len=1.2)

    wire(ax, [j1["R_A6/B6"], (24.0, 126.0)])
    draw_netflag(ax, 24.0, 126.0, "USB_DP_CON", side="right", fs=5.5)
    wire(ax, [j1["R_A7/B7"], (24.0, 121.0)])
    draw_netflag(ax, 24.0, 121.0, "USB_DM_CON", side="right", fs=5.5)

    p1, p2 = draw_resistor(ax, 27.0, 116.0, "R_CC1", "5.1k", orient="H", length=4.2, label_side="top", fs=5.6)
    wire(ax, [j1["R_A5"], p1])
    wire(ax, [p2, (32.0, 116.0), (32.0, 101.0)])
    p1, p2 = draw_resistor(ax, 27.0, 110.5, "R_CC2", "5.1k", orient="H", length=4.2, label_side="top", fs=5.6)
    wire(ax, [j1["R_B5"], p1])
    wire(ax, [p2, (32.0, 110.5)])
    dot(ax, 32.0, 110.5)
    wire(ax, [j1["R_A1/SH.."], (32.0, 104.5)])
    dot(ax, 32.0, 104.5)
    draw_gnd(ax, 32.0, 101.0, wire_len=1.1)

    # U3 TP4056
    u3_left = [
        ("4", "VCC", 126.5),
        ("8", "CE", 122.0),
        ("2", "PROG", 115.0),
        ("1", "TEMP", 109.5),
        ("3,9", "GND/EP", 105.0),
    ]
    u3_right = [
        ("7", "CHRG", 126.5),
        ("6", "STDBY", 120.0),
        ("5", "BAT", 110.0),
    ]
    u3 = draw_ic(ax, 46.8, 102.5, 59.5, 130.0, "U3", "TP4056", sub="ESOP-8 | C16581",
                 left_pins=u3_left, right_pins=u3_right, pin_len=2.0)

    wire(ax, [u3["L_4"], (42.5, 126.5), (42.5, 134.5)])
    dot(ax, 42.5, 126.5)
    wire(ax, [u3["L_8"], (42.5, 122.0)])
    dot(ax, 42.5, 122.0)
    draw_pwr(ax, 42.5, 134.5, "+5V_USB", direction="up", wire_len=1.2)
    cp1, cp2 = draw_cap(ax, 38.2, 121.0, "C4", "10µF", orient="V", length=3.6, label_side="left", fs=5.6)
    wire(ax, [(42.5, 126.5), (38.2, 126.5), cp2])
    wire(ax, [cp1, (38.2, 116.5)])
    draw_gnd(ax, 38.2, 116.5, wire_len=1.1)

    rp1, rp2 = draw_resistor(ax, 41.2, 109.0, "R_PROG", "3.3k", orient="V", length=4.2, label_side="left", fs=5.5)
    wire(ax, [u3["L_2"], (41.2, 115.0), rp2])
    wire(ax, [rp1, (41.2, 101.8), (44.4, 101.8)])
    wire(ax, [u3["L_1"], (44.4, 109.5), (44.4, 97.5)])
    wire(ax, [u3["L_3,9"], (44.4, 105.0)])
    dot(ax, 44.4, 105.0)
    dot(ax, 44.4, 101.8)
    draw_gnd(ax, 44.4, 97.5, wire_len=1.1)
    ax.text(37.6, 104.2, "(~360 мА)", ha="center", va="center", fontsize=5.2, color=C_NOTE, fontfamily=FONT)

    l3_1, l3_2 = draw_led(ax, 64.5, 126.5, "LED3", "CHRG", led_fill="#FF4444", dir_sign=-1, fs=5.5)
    r24_1, r24_2 = draw_resistor(ax, 69.8, 126.5, "R24", "1k", orient="H", length=4.0, label_side="top", fs=5.5)
    wire(ax, [u3["R_7"], l3_1])
    wire(ax, [l3_2, r24_1])
    wire(ax, [r24_2, (73.2, 126.5), (73.2, 134.5)])
    dot(ax, 73.2, 126.5)

    l4_1, l4_2 = draw_led(ax, 64.5, 120.0, "LED4", "FULL", led_fill="#44CC44", dir_sign=-1, fs=5.5)
    r25_1, r25_2 = draw_resistor(ax, 69.8, 120.0, "R25", "1k", orient="H", length=4.0, label_side="top", fs=5.5)
    wire(ax, [u3["R_6"], l4_1])
    wire(ax, [l4_2, r25_1])
    wire(ax, [r25_2, (73.2, 120.0), (73.2, 126.5)])
    draw_pwr(ax, 73.2, 134.5, "+5V_USB", direction="up", wire_len=1.2)

    wire(ax, [u3["R_5"], (68.0, 110.0)])
    dot(ax, 64.2, 110.0)
    c5_1, c5_2 = draw_cap(ax, 64.2, 104.5, "C5", "10µF", orient="V", length=3.6, label_side="left", fs=5.6)
    wire(ax, [(64.2, 110.0), c5_2])
    wire(ax, [c5_1, (64.2, 99.5)])
    draw_gnd(ax, 64.2, 99.5, wire_len=1.1)

    jbat_pins = [("1", "VBAT+", 101.0), ("2", "GND-", 96.5)]
    jbat = draw_ic(ax, 70.6, 93.5, 79.2, 103.5, "J_BAT", "JST-PH 2P", sub="C131337 (Li-Ion)",
                   left_pins=jbat_pins, pin_len=2.0, fs_pin=5.5, stack_title=True)
    wire(ax, [(68.0, 110.0), (68.0, 101.0), jbat["L_1"]])
    dot(ax, 68.0, 110.0)
    draw_netflag(ax, 68.0, 110.0, "VBAT_LI", side="right", color=C_PWR, fs=5.6)
    wire(ax, [jbat["L_2"], (67.6, 96.5), (67.6, 92.5)])
    draw_gnd(ax, 67.6, 92.5, wire_len=1.1)

    # Power-Path: D1 + Q1 + R_G (clean space around Q1; C1 moved right of VSYS drop!)
    d1_a, d1_k = draw_schottky(ax, 85.2, 131.5, "D1", "B5819W", fs=5.7)
    wire(ax, [(81.2, 131.5), d1_a])
    dot(ax, 81.2, 131.5)
    wire(ax, [(81.2, 131.5), (81.2, 134.8)])
    draw_pwr(ax, 81.2, 134.8, "+5V_USB", direction="up", wire_len=1.2)

    q_g, q_s, q_d = draw_pmos(ax, 86.6, 118.5, des="Q1", val="AO3401A")
    wire(ax, [q_g, (81.2, q_g[1]), (81.2, 131.5)])
    dot(ax, 81.2, q_g[1])
    rg_1, rg_2 = draw_resistor(ax, 81.2, 109.5, "R_G", "5.1k", orient="V", length=4.0, label_side="left", fs=5.5)
    wire(ax, [(81.2, q_g[1]), rg_2])
    wire(ax, [rg_1, (81.2, 104.0)])
    draw_gnd(ax, 81.2, 104.0, wire_len=1.1)
    wire(ax, [q_d, (q_d[0], 109.2)])
    draw_netflag(ax, q_d[0], 109.2, "VBAT_LI", side="right", color=C_PWR, fs=5.5)

    wire(ax, [d1_k, (98.8, 131.5)])
    wire(ax, [q_s, (q_s[0], 131.5)])
    dot(ax, q_s[0], 131.5)
    draw_pwr(ax, 92.2, 131.5, "VSYS", direction="up", wire_len=2.5)
    dot(ax, 92.2, 131.5)

    # SW_PWR + U2 (AP2112K-3.3) + C1 (label on right, clear of Q1!) + C2/C6
    sw_p1, sw_p2, sw_p3 = draw_slide_switch(ax, 98.8, 128.0, des="SW_PWR", val="MSK12C02")
    u2_left = [("1", "VIN", 111.5), ("3", "EN", 106.5), ("2", "GND", 101.5)]
    u2_right = [("5", "VOUT", 111.5), ("4", "NC", 103.5)]
    u2 = draw_ic(ax, 102.8, 98.5, 110.2, 114.2, "U2", "AP2112K-3.3", sub="SOT-23-5 | C51118",
                 left_pins=u2_left, right_pins=u2_right, pin_len=1.8, fs_pin=5.5, stack_title=True)

    wire(ax, [(98.8, 131.5), sw_p1])
    dot(ax, 98.8, 131.5)
    # VSYS drop at x=94.2 -> U2.1 VIN, with C1 on x=96.8 (label on RIGHT, clear of Q1!)
    wire(ax, [(94.2, 131.5), (94.2, 111.5), u2["L_1"]])
    dot(ax, 94.2, 131.5)
    c1_1, c1_2 = draw_cap(ax, 96.8, 119.5, "C1", "10µF", orient="V", length=3.6, label_side="right", fs=5.5)
    wire(ax, [(94.2, 123.5), (96.8, 123.5), c1_2])
    dot(ax, 94.2, 123.5)
    wire(ax, [c1_1, (96.8, 115.2)])
    draw_gnd(ax, 96.8, 115.2, wire_len=1.0)

    wire(ax, [sw_p3, (103.5, 125.2), (103.5, 122.2)])
    draw_gnd(ax, 103.5, 122.2, wire_len=1.1)
    wire(ax, [sw_p2, (106.5, 128.0)])
    draw_netflag(ax, 106.5, 128.0, "LDO_EN", side="right", fs=5.6)

    wire(ax, [u2["L_3"], (99.2, 106.5)])
    draw_netflag(ax, 99.2, 106.5, "LDO_EN", side="left", fs=5.4)
    ren1, ren2 = draw_resistor(ax, 99.2, 101.4, "R_EN", "100k", orient="V", length=3.6, label_side="left", fs=5.4)
    wire(ax, [(99.2, 106.5), ren2])
    dot(ax, 99.2, 106.5)
    wire(ax, [ren1, (99.2, 97.2)])
    draw_gnd(ax, 99.2, 97.2, wire_len=1.1)

    wire(ax, [u2["L_2"], (101.0, 92.8)])
    draw_gnd(ax, 101.0, 92.8, wire_len=1.1)

    draw_nc(ax, *u2["R_4"])
    wire(ax, [u2["R_5"], (112.0, 111.5), (112.0, 116.2)])
    draw_pwr(ax, 112.0, 116.2, "+3V3", direction="up", wire_len=1.2)
    wire(ax, [(112.0, 111.5), (112.0, 100.5)])
    dot(ax, 112.0, 111.5)
    c2_l, c2_r = draw_cap(ax, 114.2, 107.0, "C2", "10µF", orient="H", length=3.0, label_side="top", fs=5.3)
    c6_l, c6_r = draw_cap(ax, 114.2, 100.5, "C6", "100nF", orient="H", length=3.0, label_side="top", fs=5.3)
    wire(ax, [(112.0, 107.0), c2_l])
    dot(ax, 112.0, 107.0)
    wire(ax, [(112.0, 100.5), c6_l])
    wire(ax, [c2_r, (116.3, 107.0), (116.3, 94.5)])
    wire(ax, [c6_r, (116.3, 100.5)])
    dot(ax, 116.3, 100.5)
    draw_gnd(ax, 116.3, 94.5, wire_len=1.1)

    # =========================================================================
    # BLOCK 2: MCU STM32F103C8T6 + HSE + RESET + BOOT + DECOUPLING + USB
    # =========================================================================
    draw_block(ax, 5, 6, 118, 84, "2. МИКРОКОНТРОЛЛЕР: STM32F103C8T6 + HSE 8 МГц + СБРОС + РАЗВЯЗКА + USB")

    u1_left = [
        ("1", "VBAT", 74.0),
        ("24", "VDD_1", 70.8),
        ("36", "VDD_2", 67.6),
        ("48", "VDD_3", 64.4),
        ("9", "VDDA", 61.2),
        ("5", "PD0-OSC_IN", 52.0),
        ("6", "PD1-OSC_OUT", 44.5),
        ("7", "NRST", 36.0),
        ("44", "BOOT0", 28.5),
        ("20", "PB2/BOOT1", 24.0),
        ("8", "VSSA", 19.6),
        ("23", "VSS_1", 16.8),
        ("35", "VSS_2", 14.0),
        ("47", "VSS_3", 11.2),
    ]
    u1_right = [
        ("18", "PB0 (LED_ERR)", 74.2),
        ("19", "PB1 (BTN_PROG)", 70.9),
        ("21", "PB10 (LED_OK)", 67.6),
        ("13", "PA3 (SD_DET)", 63.1),
        ("14", "PA4 (SD_CS)", 59.8),
        ("15", "PA5 (SPI1_SCK)", 56.5),
        ("16", "PA6 (SPI1_MISO)", 53.2),
        ("17", "PA7 (SPI1_MOSI)", 49.9),
        ("25", "PB12 (T_NRST)", 45.4),
        ("26", "PB13 (T_SWCLK)", 42.1),
        ("27", "PB14 (T_SWDIO)", 38.8),
        ("28", "PB15 (T_BOOT0)", 35.5),
        ("30", "PA9 (UART_TX)", 32.2),
        ("31", "PA10 (UART_RX)", 28.9),
        ("32", "PA11 (USB_DM)", 24.4),
        ("33", "PA12 (USB_DP)", 21.1),
        ("34", "PA13 (SWDIO)", 16.6),
        ("37", "PA14 (SWCLK)", 13.3),
    ]
    u1 = draw_ic(ax, 46.5, 9.5, 74.5, 76.5, "U1", "STM32F103C8T6", sub="LQFP-48 | LCSC: C8734",
                 left_pins=u1_left, right_pins=u1_right, pin_len=2.1, fs_pin=5.6)

    ax.text(60.5, 11.2, "NC: 2..4, 10..12, 22,\n29, 38..43, 45..46",
            ha="center", va="bottom", fontsize=5.0, color=C_NOTE, fontfamily=FONT,
            bbox=dict(boxstyle="round,pad=0.25", facecolor="#F8F8EC", edgecolor="#C8C8A8", lw=0.6))

    wire(ax, [(40.5, 74.0), (40.5, 77.2)])
    draw_pwr(ax, 40.5, 77.2, "+3V3", direction="up", wire_len=1.2)
    for pk in ["L_1", "L_24", "L_36", "L_48", "L_9"]:
        px, py = u1[pk]
        wire(ax, [(40.5, py), (px, py)])
        if pk not in ("L_1", "L_9"):
            dot(ax, 40.5, py)
    wire(ax, [(40.5, 74.0), (40.5, 61.2)])
    dot(ax, 40.5, 74.0)

    wire(ax, [(40.5, 74.0), (11.5, 74.0)])
    wire(ax, [(11.5, 61.5), (34.0, 61.5)])
    caps_u1 = [("C11", "100nF", 11.5), ("C12", "100nF", 17.0), ("C13", "100nF", 22.5),
               ("C14", "100nF", 28.0), ("C15", "1µF", 34.0)]
    for des, val, cx in caps_u1:
        c_b, c_t = draw_cap(ax, cx, 67.8, des, val, orient="V", length=3.8, label_side="right", fs=5.5)
        wire(ax, [(cx, 74.0), c_t])
        wire(ax, [c_b, (cx, 61.5)])
        if cx not in (11.5, 34.0):
            dot(ax, cx, 74.0)
            dot(ax, cx, 61.5)
    dot(ax, 22.5, 61.5)
    draw_gnd(ax, 22.5, 58.2, wire_len=1.0)
    wire(ax, [(22.5, 61.5), (22.5, 58.2)])

    wire(ax, [u1["L_5"], (26.5, 52.0)])
    wire(ax, [u1["L_6"], (26.5, 44.5)])
    y1_t, y1_b = draw_crystal(ax, 32.5, 48.25, des="Y1", val="8 MHz")
    wire(ax, [(32.5, 52.0), y1_t])
    dot(ax, 32.5, 52.0)
    wire(ax, [(32.5, 44.5), y1_b])
    dot(ax, 32.5, 44.5)
    c7_l, c7_r = draw_cap(ax, 24.5, 52.0, "C7", "33pF", orient="H", length=3.4, label_side="top", fs=5.5)
    c8_l, c8_r = draw_cap(ax, 24.5, 44.5, "C8", "33pF", orient="H", length=3.4, label_side="bottom", fs=5.5)
    wire(ax, [(26.5, 52.0), c7_r])
    wire(ax, [(26.5, 44.5), c8_r])
    wire(ax, [c7_l, (19.5, 52.0), (19.5, 41.2)])
    wire(ax, [c8_l, (19.5, 44.5)])
    dot(ax, 19.5, 44.5)
    draw_gnd(ax, 19.5, 41.2, wire_len=1.0)

    wire(ax, [u1["L_7"], (11.5, 36.0)])
    draw_netflag(ax, 11.5, 36.0, "NRST", side="left", fs=5.7)

    r10_b, r10_t = draw_resistor(ax, 13.8, 40.5, "R10", "10k", orient="V", length=4.0, label_side="left", fs=5.5)
    wire(ax, [(13.8, 36.0), r10_b])
    dot(ax, 13.8, 36.0)
    wire(ax, [r10_t, (13.8, 43.2)])
    draw_pwr(ax, 13.8, 43.2, "+3V3", direction="up", wire_len=1.1)

    sw1_t, sw1_b = draw_tact_switch(ax, 16.0, 31.2, "SW1", "RESET", fs=5.6)
    wire(ax, [(16.0, 36.0), sw1_t])
    dot(ax, 16.0, 36.0)
    wire(ax, [sw1_b, (16.0, 27.0), (22.2, 27.0)])

    c9_b, c9_t = draw_cap(ax, 22.2, 31.2, "C9", "100nF", orient="V", length=3.6, label_side="right", fs=5.5)
    wire(ax, [(22.2, 36.0), c9_t])
    dot(ax, 22.2, 36.0)
    wire(ax, [c9_b, (22.2, 27.0), (19.1, 27.0), (19.1, 24.5)])
    dot(ax, 19.1, 27.0)
    draw_gnd(ax, 19.1, 24.5, wire_len=1.0)

    r11_l, r11_r = draw_resistor(ax, 35.5, 28.5, "R11", "10k", orient="H", length=4.2, label_side="top", fs=5.5)
    wire(ax, [u1["L_44"], r11_r])
    wire(ax, [r11_l, (29.8, 28.5), (29.8, 11.2)])

    r12_l, r12_r = draw_resistor(ax, 35.5, 24.0, "R12", "10k", orient="H", length=4.2, label_side="top", fs=5.5)
    wire(ax, [u1["L_20"], r12_r])
    wire(ax, [r12_l, (29.8, 24.0)])
    dot(ax, 29.8, 24.0)

    for pk in ["L_8", "L_23", "L_35", "L_47"]:
        px, py = u1[pk]
        wire(ax, [(40.5, py), (px, py)])
        if pk not in ("L_8", "L_47"):
            dot(ax, 40.5, py)
    wire(ax, [(40.5, 19.6), (40.5, 9.8)])
    wire(ax, [(29.8, 11.2), (40.5, 11.2)])
    dot(ax, 40.5, 11.2)
    draw_gnd(ax, 40.5, 9.8, wire_len=0.9)

    direct_flags = [
        ("R_18", "LED_ERR", C_NET),
        ("R_19", "BTN_PROG", C_NET),
        ("R_21", "LED_OK", C_NET),
        ("R_13", "SD_DET", C_NET),
        ("R_14", "SD_CS", C_NET),
    ]
    for pk, nname, ncol in direct_flags:
        px, py = u1[pk]
        wire(ax, [(px, py), (px + 2.5, py)])
        draw_netflag(ax, px + 2.5, py, nname, side="right", color=ncol, fs=5.6)

    series_res = [
        ("R_15", "R1", "22Ω", "SD_SCK"),
        ("R_16", "R3", "22Ω", "SD_MISO"),
        ("R_17", "R2", "22Ω", "SD_MOSI"),
        ("R_25", "R22", "100Ω", "T_NRST"),
        ("R_26", "R20", "100Ω", "T_SWCLK"),
        ("R_27", "R21", "100Ω", "T_SWDIO"),
        ("R_28", "R23", "100Ω", "T_BOOT0"),
        ("R_30", "R5", "33Ω", "UART_TX"),
        ("R_31", "R4", "33Ω", "UART_RX"),
        ("R_32", "R13", "22Ω", "USB_DM_CON"),
    ]
    for pk, rdes, rval, nname in series_res:
        px, py = u1[pk]
        rl, rr = draw_resistor(ax, px + 4.8, py, rdes, rval, orient="H", length=4.4, label_side="top", fs=5.5)
        wire(ax, [(px, py), rl])
        wire(ax, [rr, (rr[0] + 2.0, py)])
        draw_netflag(ax, rr[0] + 2.0, py, nname, side="right", fs=5.6)

    px12, py12 = u1["R_33"]
    r14_l, r14_r = draw_resistor(ax, px12 + 4.8, py12, "R14", "22Ω", orient="H", length=4.4, label_side="top", fs=5.5)
    wire(ax, [(px12, py12), r14_l])
    wire(ax, [r14_r, (105.5, py12)])
    draw_netflag(ax, 105.5, py12, "USB_DP_CON", side="right", fs=5.5)
    r15_b, r15_t = draw_resistor(ax, 103.5, py12 + 4.5, "R15", "1.5k", orient="V", length=3.8, label_side="right", fs=5.5)
    wire(ax, [(103.5, py12), r15_b])
    dot(ax, 103.5, py12)
    wire(ax, [r15_t, (103.5, py12 + 7.5)])
    draw_pwr(ax, 103.5, py12 + 7.5, "+3V3", direction="up", wire_len=1.1)

    for pk, nname in [("R_34", "SELF_SWDIO"), ("R_37", "SELF_SWCLK")]:
        px, py = u1[pk]
        wire(ax, [(px, py), (px + 2.5, py)])
        draw_netflag(ax, px + 2.5, py, nname, side="right", fs=5.6)

    # =========================================================================
    # BLOCK 3: MICROSD SLOT (Molex 473521001 + SPI1 pull-ups + decoupling)
    # =========================================================================
    draw_block(ax, 121, 87, 235, 144, "3. КАРТА ПАМЯТИ MICROSD (SPI1 + PULL-UP + РАЗВЯЗКА ПО ПИТАНИЮ)")

    sd_left = [
        ("2", "CD/DAT3 (CS)", 129.0),
        ("3", "CMD (MOSI)", 122.0),
        ("5", "CLK (SCK)", 115.0),
        ("7", "DATA0 (MISO)", 108.0),
        ("9", "DETECT", 101.0),
    ]
    sd_right = [
        ("4", "VDD", 129.0),
        ("6", "Vss", 116.5),
        ("EH", "SHELL", 111.5),
        ("1", "DATA2", 104.5),
        ("8", "DATA1", 99.5),
    ]
    sd = draw_ic(ax, 174.0, 95.5, 204.0, 133.0, "CARDREADER", "Molex 473521001", sub="LCSC: C293569",
                 left_pins=sd_left, right_pins=sd_right, pin_len=2.2, fs_pin=5.8)

    sd_sigs = [
        ("L_2", "SD_CS", ("R16", "10k")),
        ("L_3", "SD_MOSI", ("R18", "10k")),
        ("L_5", "SD_SCK", None),
        ("L_7", "SD_MISO", ("R17", "10k")),
        ("L_9", "SD_DET", ("R7", "10k")),
    ]
    for pk, nname, pullup in sd_sigs:
        px, py = sd[pk]
        wire(ax, [(138.5, py), (px, py)])
        draw_netflag(ax, 138.5, py, nname, side="left", fs=5.7)
        if pullup:
            rdes, rval = pullup
            rb, rt = draw_resistor(ax, 159.0, py + 2.45, rdes, rval, orient="V", length=2.9, label_side="right_inline", fs=5.5)
            wire(ax, [(159.0, py), rb])
            dot(ax, 159.0, py)
            draw_pwr(ax, 159.0, rt[1], "+3V3", direction="up", wire_len=0.85, fs=5.6)

    wire(ax, [sd["R_4"], (225.0, 129.0), (225.0, 134.0)])
    draw_pwr(ax, 225.0, 134.0, "+3V3", direction="up", wire_len=1.2)
    c16_b, c16_t = draw_cap(ax, 212.0, 123.0, "C16", "100nF", orient="V", length=3.6, label_side="right", fs=5.6)
    c17_b, c17_t = draw_cap(ax, 221.0, 123.0, "C17", "10µF", orient="V", length=3.6, label_side="right", fs=5.6)
    wire(ax, [(212.0, 129.0), c16_t])
    dot(ax, 212.0, 129.0)
    wire(ax, [(221.0, 129.0), c17_t])
    dot(ax, 221.0, 129.0)
    wire(ax, [c16_b, (212.0, 116.5), (226.0, 116.5)])
    wire(ax, [c17_b, (221.0, 116.5)])
    dot(ax, 221.0, 116.5)

    wire(ax, [sd["R_6"], (226.0, 116.5), (226.0, 108.0)])
    dot(ax, 226.0, 116.5)
    wire(ax, [sd["R_EH"], (226.0, 111.5)])
    dot(ax, 226.0, 111.5)
    draw_gnd(ax, 226.0, 108.0, wire_len=1.1)

    draw_nc(ax, *sd["R_1"])
    draw_nc(ax, *sd["R_8"])

    # =========================================================================
    # BLOCK 4: HEADERS (TARGET SWD H1 + JP1, TARGET UART J4, SELF SWD J2)
    # =========================================================================
    draw_block(ax, 121, 43, 235, 84, "4. РАЗЪЁМЫ ПРОШИВКИ ЦЕЛЕВОГО МК (SWD + UART) И ОТЛАДКИ ПРОГРАММАТОРА")

    # JP1 TGT_PWR -> H1.1 (shifted slightly right so H1.3 GND clears all flags!)
    jp_l, jp_r = draw_jumper(ax, 132.5, 140.5, 72.5, des="JP1", val="TGT_PWR")
    draw_pwr(ax, 132.5, 72.5, "+3V3", direction="left", wire_len=1.3, fs=6.0)

    h1_pins = [
        ("1", "TGT_3V3", 66.5),
        ("2", "T_SWCLK", 62.7),
        ("3", "GND", 58.9),
        ("4", "T_SWDIO", 55.1),
        ("5", "T_NRST", 51.3),
        ("6", "T_BOOT0", 47.5),
    ]
    h1 = draw_ic(ax, 149.5, 45.5, 163.5, 69.0, "H1", "TARGET_SWD", sub="2x3P 2.54 | C77761",
                 left_pins=h1_pins, pin_len=2.1, fs_pin=5.6)

    wire(ax, [jp_r, (145.5, 72.5), (145.5, 66.5), h1["L_1"]])
    dot(ax, 145.5, 66.5)
    draw_netflag(ax, 145.5, 66.5, "TGT_3V3", side="left", color=C_PWR, fs=5.6)
    for pk, nname in [("L_2", "T_SWCLK"), ("L_4", "T_SWDIO"), ("L_5", "T_NRST"), ("L_6", "T_BOOT0")]:
        px, py = h1[pk]
        wire(ax, [(px, py), (px - 2.0, py)])
        draw_netflag(ax, px - 2.0, py, nname, side="left", fs=5.6)
    # H1.3 GND runs out to x=131.5 (well left of T_SWDIO flag ending ~138.2)
    wire(ax, [h1["L_3"], (131.5, 58.9), (131.5, 57.5)])
    draw_gnd(ax, 131.5, 57.5, wire_len=1.0)

    # J4 TARGET_UART
    j4_pins = [("1", "UART_TX", 64.5), ("2", "UART_RX", 59.5), ("3", "GND", 54.5)]
    j4 = draw_ic(ax, 183.5, 51.5, 196.0, 68.0, "J4", "TARGET_UART", sub="1x3P 2.54 мм",
                 left_pins=j4_pins, pin_len=2.1, fs_pin=5.6)
    wire(ax, [j4["L_1"], (179.0, 64.5)])
    draw_netflag(ax, 179.0, 64.5, "UART_TX", side="left", fs=5.6)
    wire(ax, [j4["L_2"], (179.0, 59.5)])
    draw_netflag(ax, 179.0, 59.5, "UART_RX", side="left", fs=5.6)
    wire(ax, [j4["L_3"], (177.0, 54.5), (177.0, 52.0)])
    draw_gnd(ax, 177.0, 52.0, wire_len=1.0)

    # J2 SELF_SWD (GND at x=201.5 — well left of NRST flag ending ~209.0!)
    j2_pins = [
        ("1", "+3V3", 66.5),
        ("2", "SWDIO", 62.2),
        ("3", "SWCLK", 57.9),
        ("4", "GND", 53.6),
        ("5", "NRST", 49.3),
    ]
    j2 = draw_ic(ax, 218.5, 46.5, 231.5, 69.5, "J2", "SELF_SWD", sub="1x5P 2.54 мм",
                 left_pins=j2_pins, pin_len=2.1, fs_pin=5.6)
    draw_pwr(ax, *j2["L_1"], "+3V3", direction="left", wire_len=1.3, fs=6.0)
    wire(ax, [j2["L_2"], (214.0, 62.2)])
    draw_netflag(ax, 214.0, 62.2, "SELF_SWDIO", side="left", fs=5.5)
    wire(ax, [j2["L_3"], (214.0, 57.9)])
    draw_netflag(ax, 214.0, 57.9, "SELF_SWCLK", side="left", fs=5.5)
    wire(ax, [j2["L_4"], (201.5, 53.6), (201.5, 52.0)])
    draw_gnd(ax, 201.5, 52.0, wire_len=1.0)
    wire(ax, [j2["L_5"], (214.0, 49.3)])
    draw_netflag(ax, 214.0, 49.3, "NRST", side="left", fs=5.6)

    # =========================================================================
    # BLOCK 5: USER CONTROLS & STATUS LEDS (SW2 PROG, LED1, LED2)
    # =========================================================================
    draw_block(ax, 121, 6, 185, 40, "5. УПРАВЛЕНИЕ И ИНДИКАЦИЯ (КНОПКА PROG + СВЕТОДИОДЫ)")

    wire(ax, [(132.5, 25.5), (149.0, 25.5)])
    draw_netflag(ax, 132.5, 25.5, "BTN_PROG", side="left", fs=5.6)

    r19_b, r19_t = draw_resistor(ax, 136.5, 29.8, "R19", "10k", orient="V", length=3.8, label_side="left", fs=5.6)
    wire(ax, [(136.5, 25.5), r19_b])
    dot(ax, 136.5, 25.5)
    wire(ax, [r19_t, (136.5, 32.6)])
    draw_pwr(ax, 136.5, 32.6, "+3V3", direction="up", wire_len=1.1)

    sw2_t, sw2_b = draw_tact_switch(ax, 139.0, 20.5, "SW2", "PROG", fs=5.7)
    wire(ax, [(139.0, 25.5), sw2_t])
    dot(ax, 139.0, 25.5)
    wire(ax, [sw2_b, (139.0, 15.2), (149.0, 15.2)])

    c3_b, c3_t = draw_cap(ax, 149.0, 20.5, "C3", "100nF", orient="V", length=3.8, label_side="right", fs=5.6)
    wire(ax, [(149.0, 25.5), c3_t])
    wire(ax, [c3_b, (149.0, 15.2)])
    dot(ax, 144.0, 15.2)
    wire(ax, [(144.0, 15.2), (144.0, 12.6)])
    draw_gnd(ax, 144.0, 12.6, wire_len=1.0)
    ax.text(138.0, 7.6, "C3 подключён ПАРАЛЛЕЛЬНО SW2 (антидребезг)", ha="center", va="center", fontsize=5.3, color=C_NOTE, fontfamily=FONT)

    # LED1 (ERR) & LED2 (OK) with clean green stub between flag and R6/R8
    draw_netflag(ax, 163.5, 29.0, "LED_ERR", side="left", fs=5.6)
    r6_l, r6_r = draw_resistor(ax, 168.0, 29.0, "R6", "1k", orient="H", length=4.2, label_side="top", fs=5.6)
    l1_a, l1_k = draw_led(ax, 174.2, 29.0, "LED1", "RED (ERR)", led_fill="#FF4444", dir_sign=1, fs=5.6)
    wire(ax, [(163.5, 29.0), r6_l])
    wire(ax, [r6_r, l1_a])
    wire(ax, [l1_k, (180.5, 29.0), (180.5, 13.5)])

    draw_netflag(ax, 163.5, 19.0, "LED_OK", side="left", fs=5.6)
    r8_l, r8_r = draw_resistor(ax, 168.0, 19.0, "R8", "330Ω", orient="H", length=4.2, label_side="top", fs=5.6)
    l2_a, l2_k = draw_led(ax, 174.2, 19.0, "LED2", "GREEN (OK)", led_fill="#44CC44", dir_sign=1, fs=5.6)
    wire(ax, [(163.5, 19.0), r8_l])
    wire(ax, [r8_r, l2_a])
    wire(ax, [l2_k, (180.5, 19.0)])
    dot(ax, 180.5, 19.0)
    draw_gnd(ax, 180.5, 13.5, wire_len=1.0)

    # =========================================================================
    # REVISION NOTES BOX (above Title Block)
    # =========================================================================
    ax.add_patch(patches.Rectangle((188, 29.5), 47, 10.5, facecolor="#FFFDF2", ec="#C9A227", lw=0.9, zorder=2))
    ax.text(189.5, 38.6, "Ключевые исправления относительно v1.0:", ha="left", va="center",
            fontsize=6.5, fontweight="bold", color="#7A5600", fontfamily=FONT, zorder=3)
    notes = (
        "• Запитан VDDA/VSSA/VBAT, добавлены C11..C15 (развязка), Y1 8 МГц, NRST, BOOT0/1\n"
        "• Питание: USB-C + TP4056 + Li-Ion (J_BAT) + Power-Path (Q1, D1) + AP2112K-3.3\n"
        "• microSD: подключён CS (PA4) и корпус EH->GND, подтяжки 10 кОм, C16/C17\n"
        "• Светодиоды LED1/LED2 разделены (PB0 и PB10), C3 стоит параллельно SW2\n"
        "• Выведены TARGET_SWD (H1 + джампер JP1), TARGET_UART (J4) и SELF_SWD (J2)"
    )
    ax.text(189.5, 33.7, notes, ha="left", va="center", fontsize=5.35, color="#333333", linespacing=1.38, fontfamily=FONT, zorder=3)

    # =========================================================================
    # EASYEDA TITLE BLOCK (bottom-right)
    # =========================================================================
    tx1, ty1, tx2, ty2 = 188, 6, 235, 28
    ax.add_patch(patches.Rectangle((tx1, ty1), tx2 - tx1, ty2 - ty1, facecolor="#FFFFFF", ec=C_BORDER, lw=1.2, zorder=2))
    for yy in [11.5, 17.0, 22.5]:
        ax.plot([tx1, tx2], [yy, yy], color=C_BORDER, lw=0.75, zorder=3)
    ax.plot([211.5, 211.5], [ty1, 17.0], color=C_BORDER, lw=0.75, zorder=3)
    ax.plot([223.5, 223.5], [ty1, 11.5], color=C_BORDER, lw=0.75, zorder=3)

    ax.text((tx1 + tx2) / 2, 25.3, "Modular Programmer STM32", ha="center", va="center",
            fontsize=9.2, fontweight="bold", color=C_DES, fontfamily=FONT, zorder=4)
    ax.text((tx1 + tx2) / 2, 19.7, "Одноплатный программатор (СПбПУ ИЭиТ НИР)", ha="center", va="center",
            fontsize=6.6, color=C_NOTE, fontfamily=FONT, zorder=4)
    ax.text(tx1 + 1.2, 14.3, "MCU: STM32F103C8T6", ha="left", va="center", fontsize=6.2, color=C_DES, fontfamily=FONT, zorder=4)
    ax.text(212.7, 14.3, "Author: looklikecarti", ha="left", va="center", fontsize=6.2, color=C_DES, fontfamily=FONT, zorder=4)
    ax.text(tx1 + 1.2, 8.8, "САПР: EasyEDA Standard", ha="left", va="center", fontsize=6.0, color=C_VAL, fontfamily=FONT, zorder=4)
    ax.text(212.7, 8.8, "Rev: 2.1", ha="left", va="center", fontsize=6.2, fontweight="bold", color=C_DES, fontfamily=FONT, zorder=4)
    ax.text(224.5, 8.8, "2026-12-13", ha="left", va="center", fontsize=5.8, color=C_VAL, fontfamily=FONT, zorder=4)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=190, bbox_inches="tight", pad_inches=0.12, facecolor=C_BG)
    plt.close(fig)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    out_path = Path(__file__).resolve().parent.parent / "docs" / "schematic_preview_v2.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    build_schematic(out_path)
