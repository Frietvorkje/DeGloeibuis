"""A Tk canvas you draw on in fixed 'base' pixels; it scales everything for the screen DPI."""
from __future__ import annotations

import tkinter as tk


def blend(c1: str, c2: str, t: float) -> str:
    """Mix two '#rrggbb' colours, t=0 gives c1, t=1 gives c2."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class ScaledCanvas(tk.Canvas):
    def __init__(self, master, width: int, height: int, k: float, **kw) -> None:
        super().__init__(master, width=round(width * k), height=round(height * k),
                         highlightthickness=0, borderwidth=0, **kw)
        self.k = k

    def _xy(self, coords) -> list[float]:
        return [v * self.k for v in coords]

    def _opts(self, kw: dict) -> dict:
        if "width" in kw:
            kw["width"] = max(1.0, kw["width"] * self.k)
        return kw

    # ---- drawing in base coordinates ----
    def rect(self, *c, **kw):
        return self.create_rectangle(*self._xy(c), **self._opts(kw))

    def oval(self, *c, **kw):
        return self.create_oval(*self._xy(c), **self._opts(kw))

    def circle(self, cx, cy, r, **kw):
        return self.oval(cx - r, cy - r, cx + r, cy + r, **kw)

    def line(self, *c, **kw):
        return self.create_line(*self._xy(c), **self._opts(kw))

    def polygon(self, *c, **kw):
        return self.create_polygon(*self._xy(c), **self._opts(kw))

    def arc(self, *c, **kw):
        return self.create_arc(*self._xy(c), **self._opts(kw))

    def text(self, x, y, **kw):
        return self.create_text(x * self.k, y * self.k, **kw)

    def rounded(self, x0, y0, x1, y1, r, **kw):
        pts = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0,
               x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r, x1, y1,
               x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1,
               x0, y1 - r, x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0]
        return self.polygon(*pts, smooth=True, **kw)

    def font(self, family: str, px: float, *style: str) -> tuple:
        return (family, -max(1, round(px * self.k)), *style)   # negative = pixels

    def to_base(self, event) -> tuple[float, float]:
        # canvasx/y: in full screen the radio sits somewhere in the middle of a bigger canvas
        return self.canvasx(event.x) / self.k, self.canvasy(event.y) / self.k
