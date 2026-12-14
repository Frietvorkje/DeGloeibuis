"""The parts of the radio that never change: wooden cabinet, brass name plate and speaker grille."""
from __future__ import annotations

import math
import random

from . import theme as T
from .canvas import ScaledCanvas, blend

CABINET = (24, 18, 956, 600)
GRILLE = (60, 122, 360, 432)


def draw_cabinet(c: ScaledCanvas) -> None:
    rng = random.Random(1975)   # fixed seed: the same wood grain every time
    x0, y0, x1, y1 = CABINET
    for fx in (110, 790):       # feet
        c.rounded(fx, y1 - 16, fx + 80, y1 + 18, 8, fill="#120803", outline="")
    c.rounded(x0 + 6, y0 + 10, x1 + 6, y1 + 10, 48, fill="#0c0805", outline="")   # shadow
    _wood(c, x0, y0, x1, y1, 46, rng)
    c.rounded(x0, y0, x1, y1, 46, fill="", outline="#1c0c03", width=3)
    c.rounded(x0 + 5, y0 + 4, x1 - 5, y0 + 60, 40, fill="", outline=blend(T.WOOD_LIGHT, "#ffffff", .15), width=1)
    c.rounded(38, 32, 942, 586, 36, fill="", outline="#2a1206", width=2)   # inlay
    c.rounded(42, 36, 938, 582, 33, fill="", outline=T.BRASS_DARK, width=1)
    _plate(c)
    _grille(c, rng)


def _corner_inset(t: float, lo: float, hi: float, r: float) -> float:
    if t < lo + r:
        d = lo + r - t
    elif t > hi - r:
        d = t - (hi - r)
    else:
        return 0.0
    d = min(d, r)
    return r - math.sqrt(r * r - d * d)


def _wood(c: ScaledCanvas, x0, y0, x1, y1, r, rng) -> None:
    """Polished walnut: a base fill plus a few hundred wavy grain lines."""
    c.rounded(x0, y0, x1, y1, r, fill=blend(T.WOOD_DARK, T.WOOD_MID, .6), outline="")
    y = y0 + 2.0
    while y < y1 - 2:
        inset = _corner_inset(y, y0, y1, r) + 2
        xa, xb = x0 + inset, x1 - inset
        if xb - xa > 6:
            flame = 0.5 + 0.5 * math.sin(y * 0.05) * math.sin(y * 0.013 + 1.3)
            tone = blend(T.WOOD_DARK, T.WOOD_LIGHT, 0.15 + 0.7 * flame * rng.uniform(0.55, 1.0))
            amp, phase, freq = rng.uniform(0.3, 1.6), rng.uniform(0, 6.3), rng.uniform(0.006, 0.02)
            pts = []
            for i in range(17):
                x = xa + (xb - xa) * i / 16
                pts += [x, y + amp * math.sin(x * freq + phase)]
            width = rng.choice((1, 1, 2, 2, 3))
            # Four pieces instead of one long line: when a knob or the needle moves, Tk only
            # has to repaint the few pieces near it, not every grain line across the cabinet.
            for part in range(4):
                c.line(*pts[part * 8:part * 8 + 10], fill=tone, width=width, smooth=True)
        y += 2.6


def _plate(c: ScaledCanvas) -> None:
    cx = 490
    c.rounded(318, 40, 662, 108, 12, fill=T.BRASS_DARK, outline="#2b1c08", width=2)
    c.rounded(322, 44, 658, 104, 10, fill=T.BRASS, outline="")
    c.rounded(326, 46, 654, 74, 9, fill=blend(T.BRASS, T.BRASS_LIGHT, .45), outline="")
    for sx in (336, 644):   # screws
        c.circle(sx, 74, 5, fill=blend(T.BRASS, "#ffffff", .25), outline=T.BRASS_DARK)
        c.line(sx - 3.5, 76, sx + 3.5, 72, fill=T.BRASS_DARK, width=1.5)
    font = c.font(T.SERIF, 32, "bold")
    c.text(cx + 1.5, 67.5, text=T.BRAND, font=font, fill=T.BRASS_LIGHT)   # embossed look
    c.text(cx, 66, text=T.BRAND, font=font, fill="#3a2a12")
    c.text(cx, 92, text=T.BRAND_SUB, font=c.font(T.SERIF, 11, "italic"), fill="#3a2a12")
    for sx in (290, 690):   # skulls on both sides
        c.text(sx + 2, 76, text=T.SKULL, font=c.font(T.SYMBOL, 40), fill="#120803")
        c.text(sx, 74, text=T.SKULL, font=c.font(T.SYMBOL, 40), fill=T.BRASS_LIGHT)


def _grille(c: ScaledCanvas, rng) -> None:
    x0, y0, x1, y1 = GRILLE
    c.rounded(x0 - 7, y0 - 7, x1 + 7, y1 + 7, 16, fill="#241005", outline="#120602", width=2)
    c.rect(x0, y0, x1, y1, fill=T.CLOTH, outline="")
    # woven speaker cloth: two sets of diagonal threads clipped to the rectangle
    for s in range(int(x0 + y0), int(x1 + y1), 5):            # lines x + y = s
        xa, xb = max(x0, s - y1), min(x1, s - y0)
        if xa < xb:
            c.line(xa, s - xa, xb, s - xb, fill=T.CLOTH_DARK)
    for t in range(int(x0 - y1), int(x1 - y0), 5):            # lines x - y = t
        xa, xb = max(x0, t + y0), min(x1, t + y1)
        if xa < xb:
            c.line(xa, xa - t, xb, xb - t, fill=blend(T.CLOTH, T.CLOTH_DARK, .6))
    # wooden slats
    for i in range(6):
        sx = x0 + 22 + i * 51
        c.rect(sx + 18, y0 + 4, sx + 23, y1 - 4, fill="#6f5530", outline="")   # shadow on the cloth
        c.rounded(sx, y0 + 2, sx + 18, y1 - 2, 6, fill=T.WOOD_MID, outline="#2a1206")
        for gx in (sx + 5, sx + 9, sx + 13):
            c.line(gx, y0 + 8, gx + rng.uniform(-1, 1), y1 - 8,
                   fill=blend(T.WOOD_MID, T.WOOD_DARK, rng.uniform(.2, .6)))
        c.line(sx + 3, y0 + 8, sx + 3, y1 - 8, fill=T.WOOD_LIGHT, width=2)
    # brass badge with skull in the middle
    bx, by = (x0 + x1) / 2, (y0 + y1) / 2
    c.circle(bx + 3, by + 4, 39, fill="#2a1206", outline="")
    c.circle(bx, by, 39, fill=T.BRASS_DARK, outline="#2b1c08", width=2)
    c.circle(bx, by, 35, fill=T.BRASS, outline="")
    c.circle(bx, by, 28, fill="#2a1408", outline=T.BRASS_DARK)
    c.text(bx, by - 1, text=T.SKULL, font=c.font(T.SYMBOL, 36), fill=T.BRASS_LIGHT)
