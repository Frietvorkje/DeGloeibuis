"""Bakelite knobs, piano keys, the magic eye and pilot lamps."""
from __future__ import annotations

import itertools
import math

from . import theme as T
from .canvas import ScaledCanvas, blend

_ids = itertools.count()


class Knob:
    def __init__(self, c: ScaledCanvas, cx: float, cy: float, r: float, label: str,
                 marks: tuple[float, ...] = ()) -> None:
        self.c, self.cx, self.cy, self.r = c, cx, cy, r
        self.tag = f"knob{next(_ids)}"
        self.angle = 0.0
        for a in marks:
            rad = math.radians(a)
            c.circle(cx + math.sin(rad) * (r + 9), cy - math.cos(rad) * (r + 9), 2,
                     fill=T.BRASS, outline="")
        c.circle(cx + 4, cy + 6, r, fill="#120803", outline="")
        c.circle(cx, cy, r, fill=T.BAKELITE, outline="#0e0703", width=2)
        self._rotating_layer = c.circle(cx, cy, r * 0.78, fill="#3a2213", outline=T.BRASS, width=2)
        c.circle(cx, cy, r * 0.64, fill=T.BAKELITE_MID, outline="")
        c.arc(cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55, start=100, extent=75,
              style="arc", outline=T.BAKELITE_LIGHT, width=3)
        c.text(cx, cy + r + 18, text=label, font=c.font(T.SERIF, 11, "bold"), fill=T.BRASS_LIGHT)
        self._draw_rotating()

    def _draw_rotating(self) -> None:
        c, cx, cy, r = self.c, self.cx, self.cy, self.r
        c.delete(self.tag)
        for i in range(30):   # grip ridges on the skirt
            a = math.radians(self.angle + i * 12)
            s, co = math.sin(a), math.cos(a)
            c.line(cx + s * r * 0.84, cy - co * r * 0.84, cx + s * r * 0.97, cy - co * r * 0.97,
                   fill="#4f2f19", width=3, tags=self.tag)
        a = math.radians(self.angle)
        s, co = math.sin(a), math.cos(a)
        c.line(cx + s * r * 0.15, cy - co * r * 0.15, cx + s * r * 0.6, cy - co * r * 0.6,
               fill=T.IVORY, width=4, capstyle="round", tags=self.tag)

    def set_angle(self, degrees: float) -> None:
        if abs(degrees - self.angle) > 0.2:
            self.angle = degrees
            self._draw_rotating()

    def hit(self, x: float, y: float) -> bool:
        return math.hypot(x - self.cx, y - self.cy) <= self.r + 4

    def angle_at(self, x: float, y: float) -> float:
        return math.degrees(math.atan2(x - self.cx, -(y - self.cy)))


class PianoKeys:
    """A row of ivory push keys. Some latch (band keys), some spring back (seek)."""

    def __init__(self, c: ScaledCanvas, x0: float, y0: float, key_w: float, key_h: float,
                 gap: float, labels: tuple[str, ...], font_px: float = 12) -> None:
        self.c = c
        self.font_px = font_px
        n = len(labels)
        x1 = x0 + n * key_w + (n - 1) * gap
        c.rounded(x0 - 8, y0 - 8, x1 + 8, y0 + key_h + 10, 6, fill="#120803", outline="#000000")
        self.keys = []
        for i, label in enumerate(labels):
            kx = x0 + i * (key_w + gap)
            self.keys.append({"label": label, "rect": (kx, y0, kx + key_w, y0 + key_h),
                              "pressed": False, "tag": f"pkey{next(_ids)}"})
            self._draw(i)

    def _draw(self, i: int) -> None:
        c, key = self.c, self.keys[i]
        c.delete(key["tag"])
        x0, y0, x1, y1 = key["rect"]
        down = 6 if key["pressed"] else 0
        face_bottom = y1 - (4 if key["pressed"] else 12)
        c.rect(x0, y0 + down, x1, y1, fill=T.IVORY_SHADE, outline="#5d4b2c", tags=key["tag"])
        c.rect(x0 + 1, y0 + down, x1 - 1, face_bottom,
               fill=T.IVORY_PRESSED if key["pressed"] else T.IVORY, outline="", tags=key["tag"])
        if not key["pressed"]:
            c.line(x0 + 2, y0 + 2, x1 - 2, y0 + 2, fill="#fff8e6", tags=key["tag"])
        symbol = len(key["label"]) == 1   # a lone symbol like ♪ gets a bigger font
        font = c.font(T.SYMBOL, 22) if symbol else c.font(T.SERIF, self.font_px, "bold")
        c.text((x0 + x1) / 2, (y0 + down + face_bottom) / 2, text=key["label"],
               font=font, fill=T.INK, tags=key["tag"])

    def key_at(self, x: float, y: float) -> int | None:
        for i, key in enumerate(self.keys):
            x0, y0, x1, y1 = key["rect"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    def set_pressed(self, i: int, pressed: bool) -> None:
        if self.keys[i]["pressed"] != pressed:
            self.keys[i]["pressed"] = pressed
            self._draw(i)

    def latch(self, indices: set[int], latching: set[int]) -> None:
        """Press exactly `indices` among the latching keys."""
        for i in latching:
            self.set_pressed(i, i in indices)


class MagicEye:
    """The green 'magic eye' tuning tube: the dark wedge closes as the signal gets stronger."""

    def __init__(self, c: ScaledCanvas, cx: float, cy: float, r: float) -> None:
        self.c = c
        c.circle(cx + 3, cy + 4, r + 8, fill="#120803", outline="")
        c.circle(cx, cy, r + 8, fill="#2b2b2b", outline="#0a0a0a", width=2)
        c.circle(cx, cy, r + 3, fill="#030603", outline=T.BRASS_DARK, width=1.5)
        self.glow = c.arc(cx - r, cy - r, cx + r, cy + r, start=100, extent=340,
                          style="pieslice", fill="#163a1f", outline="")
        c.circle(cx, cy, r * 0.33, fill="#0c0c0c", outline="#2a2a2a")
        c.text(cx, cy + r + 20, text="AFSTEMOOG", font=c.font(T.SERIF, 9, "bold"),
               fill=T.BRASS_LIGHT)

    def set(self, strength: float, on: bool) -> None:
        if not on:
            self.c.itemconfigure(self.glow, start=91, extent=358, fill="#0f2213")
            return
        wedge = 14 + 120 * (1.0 - strength)
        self.c.itemconfigure(self.glow, start=90 + wedge / 2, extent=360 - wedge,
                             fill=blend("#1f7a3a", "#74ffa0", strength))


class Lamp:
    def __init__(self, c: ScaledCanvas, cx: float, cy: float, r: float, label: str) -> None:
        self.c = c
        self.color = ""
        c.circle(cx, cy, r + 3, fill=T.BRASS_DARK, outline="#2a1b0a")
        self.bulb = c.circle(cx, cy, r, fill=T.LAMP_OFF, outline="")
        self.shine = c.circle(cx - r * 0.35, cy - r * 0.35, r * 0.3, fill=T.LAMP_OFF, outline="")
        c.text(cx + r + 9, cy, text=label, anchor="w", font=c.font(T.SERIF, 10, "bold"),
               fill=T.BRASS_LIGHT)

    def set(self, color: str) -> None:
        if color != self.color:
            self.color = color
            self.c.itemconfigure(self.bulb, fill=color)
            self.c.itemconfigure(self.shine, fill=blend(color, "#ffffff", .55))


class PresetButtons:
    """Small bakelite push buttons 1-5 in a brass ring: click to jump to a station, hold to store.

    The number is faint while a button is empty, ivory once a station is stored under it,
    and glows like the pilot lamp while you're listening to that station.
    """

    def __init__(self, c: ScaledCanvas, x0: float, y: float, count: int, spacing: float,
                 r: float, label: str) -> None:
        self.c, self.r = c, r
        self.centers = [(x0 + i * spacing, y) for i in range(count)]
        self.state = [None] * count
        self.tags = [f"preset{next(_ids)}" for _ in range(count)]
        for cx, cy in self.centers:
            c.circle(cx + 1.5, cy + 2.5, r + 2.5, fill="#120803", outline="")    # shadow
            # Brass ring: dark at the outer edge, shading up to light where it meets the button.
            # Brass ring, lit from above: brass at the top, falling into shadow at the bottom.
            # Each layer is a bit smaller and nudged up, so the dark only shows underneath.
            outer, steps = r + 2.5, 9
            for i in range(steps):
                t = i / (steps - 1)
                shrink = t * 2.8
                c.circle(cx, cy - shrink / 2, outer - shrink / 2,
                         fill=blend("#0d0802", T.BRASS, t ** 1.1), outline="")
            c.arc(cx - outer + 1, cy - outer + 1, cx + outer - 1, cy + outer - 1, start=50,
                  extent=80, style="arc", outline=T.BRASS_LIGHT, width=1.2)          # top shine
        lx = self.centers[-1][0] + r + 10
        c.text(lx, y, text=label, anchor="w", font=c.font(T.SERIF, 9, "bold"), fill=T.BRASS_LIGHT)
        for slot in range(1, count + 1):
            self.set(slot, saved=False, active=False, pressed=False)

    def set(self, slot: int, saved: bool, active: bool, pressed: bool) -> None:
        state = (saved, active, pressed)
        if self.state[slot - 1] == state:
            return
        self.state[slot - 1] = state
        c, tag, r = self.c, self.tags[slot - 1], self.r
        cx, cy = self.centers[slot - 1]
        c.delete(tag)
        down = 1.2 if pressed else 0.0
        cy += down
        # Bakelite dome: dark rim fading into a lighter top-left, so it looks rounded.
        edge, top = ("#1a0e06", "#2e1a0d") if pressed else ("#2a170b", "#5a3920")
        steps = 8
        for i in range(steps):
            t = i / steps
            rr = r * (1 - t * 0.75)
            ox, oy = -t * r * 0.22, -t * r * 0.22 + 0   # the light comes from the top left
            c.circle(cx + ox, cy + oy, rr, fill=blend(edge, top, t ** 1.4), outline="", tags=tag)
        if active:
            c.circle(cx, cy, r * 0.62, fill="#5a2410", outline="", tags=tag)   # warm glow
            ink = "#ffb15c"
        else:
            ink = T.IVORY if saved else "#6a4a30"
        # Georgia's old-style digits hang low (3, 4 and 5 most): lift them to look centred.
        lift = 2.5 if slot in (3, 4, 5) else 1.5
        c.text(cx, cy - lift, text=str(slot), font=c.font(T.SERIF, r * 1.2, "bold"), fill=ink, tags=tag)

    def button_at(self, x: float, y: float) -> int | None:
        for i, (cx, cy) in enumerate(self.centers):
            if math.hypot(x - cx, y - cy) <= self.r + 4:
                return i + 1
        return None
