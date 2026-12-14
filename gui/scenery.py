"""Full-screen backdrop: a meadow at dusk with the pirate radio mast in front of the edge of a wood,
and an Achterhoek farm against the setting sun, where someone is secretly spinning records.

Drawn in the same flat, warm style as the radio. Coordinates here are real screen pixels
(the radio itself uses base coordinates); (0, 0) is the top-left of the monitor.
"""
from __future__ import annotations

import math
import random
import tkinter as tk

from .canvas import blend

SKY_TOP, SKY_MID, SKY_GLOW = "#141a33", "#3b3556", "#e59a58"
FOREST_FAR, FOREST_NEAR = "#3a4f4a", "#1d3023"
MEADOW_FAR, MEADOW_NEAR = "#6d8441", "#2f4a1f"
MAST_RED, MAST_WHITE, MAST_DARK = "#b8402c", "#e9dfcf", "#2a1a14"
BLINK_MS = 120


class Scenery:
    def __init__(self, c: tk.Canvas, ox: float, oy: float, width: int, height: int,
                 hidden=None) -> None:
        """Draw on canvas `c`, where screen pixel (x, y) is canvas point (x - ox, y - oy).

        `hidden`: a screen rectangle the radio covers completely. Nothing is drawn there,
        so moving the needle or a knob doesn't make Tk repaint landscape nobody can see.
        """
        self.c, self.ox, self.oy, self.w, self.h = c, ox, oy, width, height
        self.hidden = hidden
        self.u = height / 1000          # one 'unit': sizes follow the monitor's height
        self.horizon = height * 0.50
        self.rng = random.Random(1979)  # same landscape every time
        self.side = max(ox, 0)          # free space left and right of the (centred) radio
        self.light = None
        self._sky()
        self._forest()
        self._meadow()
        # Mast left, farm right of the radio. On a narrow (portrait) monitor there's little room
        # beside the radio: then the mast stands half off screen and the farm partly behind the
        # radio, with its front gable in view.
        side = self.side
        self._mast(side / 2 if side > self.u * 60 else side * 0.25, 1.0)
        s = max(self.u * 0.8, min(side * 0.85 / 300, self.u * 1.5))
        if 290 * s <= side * 0.95:
            gable_x = width - side / 2 + 82.5 * s   # the whole farm fits: centre it
        else:
            gable_x = width - side / 2 + 25 * s                 # gable in view, the rest behind
        self._farm(gable_x, s)
        self._fence_and_grass()         # in front of everything in the field
        self._tick_count = 0
        self._lit = False
        self._job = c.after(BLINK_MS, self._tick)

    # ---- helpers: screen pixels -> canvas ----
    def _p(self, *xy):
        return [v - (self.ox if i % 2 == 0 else self.oy) for i, v in enumerate(xy)]

    def _covered(self, xs, ys) -> bool:
        if not self.hidden:
            return False
        hx0, hy0, hx1, hy1 = self.hidden
        return hx0 <= min(xs) and max(xs) <= hx1 and hy0 <= min(ys) and max(ys) <= hy1

    def _split(self, x0, x1, y0, y1):
        """A full-width band behind the radio: the pieces left and right of it (or itself)."""
        if self.hidden:
            hx0, hy0, hx1, hy1 = self.hidden
            if hy0 <= min(y0, y1) and max(y0, y1) <= hy1 and x0 < hx0 and x1 > hx1:
                return [(x0, hx0), (hx1, x1)]
        return [(x0, x1)]

    def _rect(self, x0, y0, x1, y1, **kw):
        if self._covered((x0, x1), (y0, y1)):
            return None
        items = [self.c.create_rectangle(*self._p(a, y0, b, y1), **kw) for a, b in self._split(x0, x1, y0, y1)]
        return items[0]

    def _poly(self, *xy, **kw):
        if self._covered(xy[0::2], xy[1::2]):
            return None
        return self.c.create_polygon(*self._p(*xy), **kw)

    def _line(self, *xy, **kw):
        if self._covered(xy[0::2], xy[1::2]):
            return None
        if len(xy) == 4 and xy[1] == xy[3]:   # a horizontal line, e.g. fence wire
            items = [self.c.create_line(*self._p(a, xy[1], b, xy[1]), **kw)
                     for a, b in self._split(min(xy[0], xy[2]), max(xy[0], xy[2]), xy[1], xy[1])]
            return items[0]
        return self.c.create_line(*self._p(*xy), **kw)

    def _oval(self, x0, y0, x1, y1, **kw):
        if self._covered((x0, x1), (y0, y1)):
            return None
        return self.c.create_oval(*self._p(x0, y0, x1, y1), **kw)

    # ---- the landscape ----
    def _sky(self) -> None:
        h, band = self.horizon, max(2, round(self.h / 300))
        y = 0
        while y < h + band:
            t = y / h
            color = blend(SKY_TOP, SKY_MID, t / 0.5) if t < 0.5 else \
                blend(SKY_MID, SKY_GLOW, ((t - 0.5) / 0.5) ** 1.4)
            self._rect(0, y, self.w, y + band, fill=color, outline="")
            y += band
        # the sun, half set behind the trees, with a small warm halo
        cx, cy = self.w - max(self.ox, 0) * 0.2, h - self.u * 10   # setting next to the farm
        for i in range(6, 0, -1):
            r = self.u * (40 + 9 * i)
            self._oval(cx - r, cy - r, cx + r, cy + r, outline="",
                       fill=blend("#f6b36a", SKY_GLOW, i / 7))
        r = self.u * 40
        self._oval(cx - r, cy - r, cx + r, cy + r, fill="#ffd894", outline="")
        for _ in range(70):   # first stars in the dark part
            x, y = self.rng.uniform(0, self.w), self.rng.uniform(0, h * 0.45)
            s = self.u * self.rng.choice((1.2, 1.2, 1.8, 2.6))
            self._oval(x - s, y - s, x + s, y + s, outline="",
                       fill=blend("#fff4d6", SKY_TOP, y / (h * 0.5)))

    def _forest(self) -> None:
        for color, base, height, step in ((FOREST_FAR, self.horizon + self.u * 4, 70, 26),
                                          (FOREST_NEAR, self.horizon + self.u * 14, 95, 34)):
            x = -self.u * 30
            while x < self.w + self.u * 60:
                th = self.u * height * self.rng.uniform(0.55, 1.15)
                tw = self.u * step * self.rng.uniform(0.8, 1.3)
                if self.rng.random() < 0.45:   # a fir
                    for j in range(3):
                        top = base - th + j * th * 0.22
                        half = tw * (0.35 + j * 0.2)
                        self._poly(x, top, x + half, top + th * 0.45, x - half, top + th * 0.45,
                                   fill=color, outline="")
                    self._rect(x - tw * 0.06, base - th * 0.2, x + tw * 0.06, base, fill=color, outline="")
                else:                          # a round leafy tree
                    self._oval(x - tw * 0.6, base - th, x + tw * 0.6, base - th * 0.2,
                               fill=color, outline="")
                    self._rect(x - tw * 0.07, base - th * 0.35, x + tw * 0.07, base, fill=color, outline="")
                x += tw * self.rng.uniform(0.45, 0.8)
            self._rect(0, base - self.u * 6, self.w, base + self.u * 2, fill=color, outline="")

    def _meadow(self) -> None:
        top = self.horizon + self.u * 14
        band = max(2, round(self.h / 300))
        y = top
        while y < self.h:
            t = (y - top) / (self.h - top)
            self._rect(0, y, self.w, y + band, fill=blend(MEADOW_FAR, MEADOW_NEAR, t ** 0.8), outline="")
            y += band
        for i in range(7):   # mowing stripes, getting wider towards you
            y0 = top + (self.h - top) * (i / 7) ** 1.6
            y1 = top + (self.h - top) * ((i + 0.5) / 7) ** 1.6
            t = (y0 - top) / (self.h - top)
            self._rect(0, y0, self.w, y1, outline="",
                       fill=blend(blend(MEADOW_FAR, MEADOW_NEAR, t ** 0.8), "#a7b86a", 0.10))

    def _fence_and_grass(self) -> None:
        top = self.horizon + self.u * 14
        # a wooden fence with wire across the field
        fy = top + self.u * 70
        posts = [x for x in range(int(-self.u * 20), int(self.w + self.u * 40), int(self.u * 70))]
        for x in posts:
            self._rect(x - self.u * 3, fy - self.u * 30, x + self.u * 3, fy, fill="#4a3322", outline="")
        for dy in (22, 12):
            self._line(0, fy - self.u * dy, self.w, fy - self.u * dy, fill="#2c2a22", width=max(1, self.u))
        for _ in range(260):   # grass tufts, bigger near the front
            y = self.rng.uniform(fy + self.u * 10, self.h)
            t = (y - top) / (self.h - top)
            x = self.rng.uniform(0, self.w)
            size = self.u * (4 + 18 * t)
            color = blend("#8aa055", "#22381a", self.rng.uniform(0.2, 0.9))
            for dx in (-0.5, 0, 0.6):
                self._line(x, y, x + dx * size * 0.6, y - size, fill=color, width=max(1, self.u * (1 + t)))

    def _mast(self, x: float, scale: float) -> None:
        """A red-and-white lattice mast with guy wires, a warning light and a pirate flag."""
        u = self.u * scale
        base = self.horizon + self.u * (40 if scale > 0.6 else 16)
        top = base - u * 420
        half_base, half_top = u * 16, u * 5
        sections = 10
        for wx in (-1, 1):   # guy wires down to the field
            for f in (0.35, 0.7):
                yy = base - (base - top) * f
                self._line(x, yy, x + wx * u * (140 + 160 * f), base + u * 8, fill="#5d5a55",
                           width=max(1, self.u * 0.8 * scale))
        for i in range(sections):
            y0 = base - (base - top) * i / sections
            y1 = base - (base - top) * (i + 1) / sections
            w0 = half_base + (half_top - half_base) * i / sections
            w1 = half_base + (half_top - half_base) * (i + 1) / sections
            color = MAST_RED if i % 2 == 0 else MAST_WHITE
            lw = max(1, self.u * 2.2 * scale)
            self._line(x - w0, y0, x - w1, y1, fill=color, width=lw)
            self._line(x + w0, y0, x + w1, y1, fill=color, width=lw)
            self._line(x - w0, y0, x + w1, y1, fill=color, width=max(1, lw * 0.5))   # bracing
            self._line(x + w0, y0, x - w1, y1, fill=color, width=max(1, lw * 0.5))
            self._line(x - w1, y1, x + w1, y1, fill=color, width=max(1, lw * 0.6))
        self._line(x, top, x, top - u * 40, fill=MAST_DARK, width=max(1, self.u * 2 * scale))   # antenna
        # the pirate flag, waving off the antenna
        fx, fy = x, top - u * 38
        self._poly(fx, fy, fx + u * 42, fy + u * 4, fx + u * 38, fy + u * 14, fx + u * 44, fy + u * 24,
                   fx, fy + u * 22, fill="#111111", outline="")
        self.c.create_text(*self._p(fx + u * 20, fy + u * 12), text="☠", fill="#f1e8cf",
                           font=("Segoe UI Symbol", -max(6, round(u * 15))))
        self.light = self._oval(x - u * 6, top - u * 6, x + u * 6, top + u * 6, fill="#5a1410", outline="")

    def _farm(self, gable_x: float, s: float) -> None:
        """An Achterhoek 'hallehuis': brick gable with a big barn door, a thatched roof with a
        half-hip and an owl board, green-and-white shutters, a TV antenna on the ridge, and one
        lit window where someone sits at a turntable with headphones on."""
        gy = self.horizon + self.u * 62           # where it stands in the field
        fw, fh, gable = 120 * s, 44 * s, 130 * s  # front: width, wall height (= eave), gable height
        dx, dy = -165 * s, -16 * s                # the long side runs back to the left
        fx = gable_x - fw / 2                     # left of the front gable
        bl, br = (fx, gy), (fx + fw, gy)
        tl, tr = (fx, gy - fh), (fx + fw, gy - fh)
        peak = (fx + fw / 2, gy - fh - gable)
        cut = 0.74                                # the half-hip ('wolfseind') starts here
        cl = (tl[0] + (peak[0] - tl[0]) * cut, tl[1] + (peak[1] - tl[1]) * cut)
        cr = (tr[0] + (peak[0] - tr[0]) * cut, tr[1] + (peak[1] - tr[1]) * cut)

        def back(pt, f=1.0):
            return pt[0] + dx * f, pt[1] + dy * f

        brick, brick_dark = "#8b4a32", "#6a3522"
        thatch, thatch_dark, thatch_light = "#6f5d3c", "#4f422b", "#8a7650"
        green, white = "#2f5b3e", "#e9e2cf"
        # long side wall (low) and the big thatched roof over it, down to just above the ground
        eave = 44 * s
        self._poly(*bl, *back(bl), *back((fx, gy - eave)), fx, gy - eave, fill=brick_dark, outline="")
        # the lit window in the long side, and the DJ behind it at the turntable
        a, b = 0.30, 0.62                         # along the side wall
        top_y, bot_y = gy - eave + 10 * s, gy - 7 * s
        p0, p1 = back((fx, top_y), a), back((fx, top_y), b)
        q0, q1 = back((fx, bot_y), a), back((fx, bot_y), b)
        glow = "#f3c46d"
        self._poly(*p1, *p0, *q0, *q1, fill=glow, outline="")
        px, py = (p1[0] + p0[0]) / 2, bot_y + (dy * (a + b) / 2) - 2 * s
        ink, hair = "#c08c40", "#b07c34"          # only faintly darker than the light
        f = s * 1.2                               # the person, a bit bigger
        self._oval(px - 9 * f, py - 11 * f, px + 9 * f, py + 4 * f, fill=ink, outline="")  # shoulders
        # head: face, hair, headphones and ear cups
        (
            self._oval(px - 4 * f, py - 20 * f, px + 4 * f, py - 11 * f, fill=ink, outline=""),
            self.c.create_arc(*self._p(px - 4.5 * f, py - 21 * f, px + 4.5 * f, py - 13 * f), start=0,
                              extent=180, style="chord", fill=hair, outline=""),                  # hair
            self.c.create_arc(*self._p(px - 6 * f, py - 23 * f, px + 6 * f, py - 11 * f), start=10,
                              extent=160, style="arc", outline="#a87530", width=max(1, s * 1.3)),  # headphones
            self._oval(px - 6.5 * f, py - 17.5 * f, px - 3.5 * f, py - 13.5 * f, fill="#a87530", outline=""),
            self._oval(px + 3.5 * f, py - 17.5 * f, px + 6.5 * f, py - 13.5 * f, fill="#a87530", outline=""),
        )
        tx0, tx1 = px - 13 * f, px + 13 * f                                                      # turntable
        self._rect(tx0, py - 4 * f, tx1, py + 1 * f, fill="#b98a3f", outline="")
        self._oval(tx0 + 3 * f, py - 6 * f, px + 4 * f, py - 3 * f, fill="#a47634", outline="")
        # the wall around the window, over the person: you only see them through the glass
        def wall(f0, f1, y0, y1):
            self._poly(*back((fx, y0), f0), *back((fx, y0), f1), *back((fx, y1), f1), *back((fx, y1), f0),
                       fill=brick_dark, outline="")
        wall(0, a, gy - eave, gy)
        wall(b, 1, gy - eave, gy)
        wall(a, b, gy - eave, top_y)
        wall(a, b, bot_y, gy)
        frame = max(1, s * 1.2)
        self._poly(*p1, *p0, *q0, *q1, fill="", outline=white, width=frame)

        e0 = (tl[0] + (tl[0] - peak[0]) * 0.08, tl[1] + (tl[1] - peak[1]) * 0.08)   # eave sticks out
        self._poly(*e0, *back(e0), *back(peak), *peak, fill=thatch, outline="")
        for i in range(1, 11):   # thatch texture: lines along the slope
            f = i / 11
            a = (e0[0] + (peak[0] - e0[0]) * f, e0[1] + (peak[1] - e0[1]) * f)
            self._line(*a, *back(a), fill=thatch_dark if i % 2 else thatch_light, width=max(1, s * 0.8))
        self._line(*e0, *back(e0), fill=thatch_dark, width=max(1, s * 2))     # eave edge
        self._line(*peak, *back(peak), fill="#3f3524", width=max(1, s * 3))   # the ridge
        # front gable in brick, with the half-hip roof on top
        self._poly(*bl, *br, *tr, *cr, *cl, *tl, fill=brick, outline="")
        for row in range(1, 30):   # brick courses, inside the gable
            y = gy - row * 9 * s
            if y < cl[1] + 2 * s:
                break
            inset = 0.0 if y >= tl[1] else (tl[1] - y) / (tl[1] - peak[1]) * (fw / 2)
            self._line(fx + inset + 1, y, fx + fw - inset - 1, y, fill="#7a3f2a", width=max(1, s * 0.5))
        self._poly(*cl, *cr, *peak, fill=thatch, outline="")                    # the half-hip
        # wind boards along the gable, the white owl board with a green 'makelaar'
        er = (tr[0] + (tr[0] - peak[0]) * 0.08, tr[1] + (tr[1] - peak[1]) * 0.08)
        for a, b in ((e0, cl), (er, cr)):   # following the roof edge, past the wall a little
            self._line(*a, *b, fill=white, width=max(1, s * 3.2))
            self._line(*a, *b, fill=green, width=max(1, s * 1.4))
        self._poly(cl[0] + 4 * s, cl[1] + 1 * s, cr[0] - 4 * s, cr[1] + 1 * s, peak[0], cl[1] + 22 * s,
                   fill=white, outline="")
        self._line(peak[0], cl[1] - 4 * s, peak[0], cl[1] + 26 * s, fill=green, width=max(1, s * 3))
        self._oval(peak[0] - 3 * s, cl[1] + 10 * s, peak[0] + 3 * s, cl[1] + 16 * s, fill=green, outline="")
        # the big arched barn door ('baanderdeur'), green with white
        d0, d1, dt = fx + 36 * s, fx + 84 * s, gy - 50 * s
        self._oval(d0 - 4 * s, dt - 14 * s, d1 + 4 * s, dt + 14 * s, fill=brick_dark, outline="")
        self._rect(d0 - 4 * s, dt, d1 + 4 * s, gy, fill=brick_dark, outline="")
        self._oval(d0, dt - 10 * s, d1, dt + 10 * s, fill=green, outline="")
        self._rect(d0, dt, d1, gy, fill=green, outline="")
        mid = (d0 + d1) / 2
        for x in range(1, 8):   # planks
            px_ = d0 + (d1 - d0) * x / 8
            self._line(px_, dt - 8 * s, px_, gy, fill="#244a31", width=max(1, s * 0.7))
        self.c.create_arc(*self._p(d0, dt - 10 * s, d1, dt + 10 * s), start=0, extent=180, style="arc",
                          outline=white, width=max(1, s * 1.6))
        for x in (d0, d1):
            self._line(x, dt, x, gy, fill=white, width=max(1, s * 1.6))
        self._line(mid, dt - 10 * s, mid, gy, fill=white, width=max(1, s * 1.6))
        for y in (dt + 8 * s, gy - 12 * s):     # cross rails
            self._line(d0, y, d1, y, fill=white, width=max(1, s * 1.3))
        # two small windows with green-and-white shutters
        for wx in (fx + 10 * s, fx + 94 * s):
            wy0, wy1 = gy - 44 * s, gy - 24 * s
            self._rect(wx + 4 * s, wy0, wx + 12 * s, wy1, fill="#2a2a30", outline=white, width=max(1, s))
            for sx in (wx - 2 * s, wx + 12 * s):
                self._rect(sx, wy0, sx + 6 * s, wy1, fill=green, outline="")
                for k in range(3):   # the diagonal white stripes
                    yy = wy0 + (k + 0.5) * (wy1 - wy0) / 3
                    self._line(sx, yy + 2 * s, sx + 6 * s, yy - 2 * s, fill=white, width=max(1, s * 1.2))
        # the chimney and the TV antenna on the ridge (receiving only: no light)
        ch = back(peak, 0.30)
        self._rect(ch[0] - 4 * s, ch[1] - 14 * s, ch[0] + 4 * s, ch[1] + 4 * s, fill=brick_dark, outline="")
        self._rect(ch[0] - 5 * s, ch[1] - 16 * s, ch[0] + 5 * s, ch[1] - 13 * s, fill="#5a2c1c", outline="")
        ant = back(peak, 0.66)
        self._line(ant[0], ant[1] + 2 * s, ant[0], ant[1] - 52 * s, fill="#3a3a3a", width=max(1, s * 1.4))
        boom_y = ant[1] - 46 * s
        self._line(ant[0] - 24 * s, boom_y, ant[0] + 18 * s, boom_y, fill="#3a3a3a", width=max(1, s * 1.1))
        for i, half in enumerate((9, 8, 7, 6, 5, 4)):
            ex = ant[0] - 22 * s + i * 7.5 * s
            self._line(ex, boom_y - half * s, ex, boom_y + half * s, fill="#3a3a3a", width=max(1, s * 0.9))
    # ---- animation ----
    def _tick(self) -> None:
        self._tick_count += 1
        n = self._tick_count
        lit = n % 12 < 2                           # a short red flash about once a second
        # Only touch the canvas when the light really changes: every change makes Tk
        # repaint that spot, and it merges with other changes (like the scrolling card
        # text) into one big rectangle to repaint.
        if self.light and lit != self._lit:
            self._lit = lit
            self.c.itemconfigure(self.light, fill="#ff3b26" if lit else "#5a1410")
        try:
            self._job = self.c.after(BLINK_MS, self._tick)
        except tk.TclError:
            self._job = None

    def stop(self) -> None:
        if self._job is not None:
            try:
                self.c.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
