"""The typed index card taped onto the radio that tells you what you're listening to."""
from __future__ import annotations

from . import theme as T
from .canvas import ScaledCanvas

CARD = (480, 334, 930, 440)


def _fit(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


class StationCard:
    def __init__(self, c: ScaledCanvas) -> None:
        self.c = c
        x0, y0, x1, y1 = CARD
        c.rect(x0 + 4, y0 + 5, x1 + 4, y1 + 5, fill="#1e0e05", outline="")
        c.rect(x0, y0, x1, y1, fill=T.PAPER, outline="#c9b98f")
        c.line(x0 + 8, y0 + 35, x1 - 8, y0 + 35, fill="#e0a49a")           # red header rule
        for y in (y0 + 57, y0 + 77, y0 + 97):
            c.line(x0 + 8, y, x1 - 8, y, fill="#cdd7de")                   # blue rules
        for tx in (x0 - 8, x1 - 30):                                       # sticky tape
            c.polygon(tx, y0 - 6, tx + 36, y0 - 10, tx + 40, y0 + 8, tx + 4, y0 + 12,
                      fill="#e6dca6", outline="#cfc48b")
        self.title = c.text(x0 + 16, y0 + 19, anchor="w", font=c.font(T.TYPEWRITER, 20, "bold"),
                            fill=T.TYPE_INK)
        self.lines = [c.text(x0 + 16, y, anchor="w", font=c.font(T.TYPEWRITER, 13), fill=T.TYPE_INK)
                      for y in (y0 + 47, y0 + 67, y0 + 87)]
        self.stamp = c.text(x1 - 78, y0 + 20, angle=7, font=c.font(T.SERIF, 15, "bold"),
                            fill=T.STAMP_RED)
        self.counter = c.text(x1 - 10, y1 - 9, anchor="e", font=c.font(T.SERIF, 10, "italic"),
                              fill="#6b5a40")

    def show(self, title: str, lines, stamp: str = "", stamp_color: str = T.STAMP_RED,
             counter: str = "") -> None:
        c = self.c
        c.itemconfigure(self.title, text=_fit(title, 25 if stamp else 36))
        for item, text in zip(self.lines, list(lines) + ["", "", ""]):
            c.itemconfigure(item, text=_fit(text, 54))
        c.itemconfigure(self.stamp, text=stamp, fill=stamp_color)
        c.itemconfigure(self.counter, text=counter)
