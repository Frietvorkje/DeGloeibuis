"""The typed index card taped onto the radio that tells you what you're listening to."""
from __future__ import annotations

import tkinter.font as tkfont

from . import theme as T
from .canvas import ScaledCanvas

CARD = (480, 334, 930, 440)

SCROLL_FRAME_MS = 30      # about 33 frames a second
SCROLL_SPEED = 32.0       # base pixels per second: calm enough to read along
SCROLL_PAUSE_MS = 2000    # stand still for a moment at the start of the text
SCROLL_GAP = "     ·     "  # between the end of the text and its next round


class ScrollingText:
    """A line of text that glides sideways when it's wider than its spot on the card.

    Tk can't clip a text item, so only the letters that are (partly) in view are drawn:
    the typewriter font gives every letter the same width, so shifting that piece of
    text by a fraction of a letter makes it glide. Paper-coloured strips at both ends
    hide the half letters, and everything stays on the card. Showing the same text
    again keeps the scroll position, so a card refresh doesn't restart it.
    """

    def __init__(self, c: ScaledCanvas, x: float, y: float, band: tuple[float, float],
                 edges: tuple[float, float], font: tuple) -> None:
        self.c, self.x, self.y = c, x, y
        self.char_w = tkfont.Font(font=font).measure("M") / c.k    # all letters this wide
        # Room for the spot plus one half-shown letter, without leaving the card.
        self.max_chars = int((edges[1] - x) / self.char_w) - 1
        self.item = c.text(x, y, anchor="w", font=font, fill=T.TYPE_INK)
        top, bottom = band
        self.mask_left = c.rect(edges[0], top, x - 0.5, bottom, fill=T.PAPER, outline="")
        self.mask_right = c.rect(edges[1], top, edges[1], bottom, fill=T.PAPER, outline="")
        self.edges, self.band = edges, band
        self.text, self.limit = "", 0
        self.loop, self.offset, self.wait_ms = "", 0.0, 0

    def set(self, text: str, limit: int) -> None:
        """Show `text` in a spot `limit` characters wide (scrolling if it doesn't fit)."""
        if (text, limit) == (self.text, self.limit):
            return
        self.text, self.limit = text, min(limit, self.max_chars)
        right = self.x + self.limit * self.char_w
        self.c.coords(self.mask_right, *self.c._xy((right, self.band[0], self.edges[1], self.band[1])))
        self.loop = text + SCROLL_GAP + text if self.scrolls else text
        self._restart()

    @property
    def scrolls(self) -> bool:
        return len(self.text) > self.limit

    def _restart(self) -> None:
        self.offset, self.wait_ms = 0.0, SCROLL_PAUSE_MS
        self._place()

    def step(self, ms: int) -> None:
        if not self.scrolls:
            return
        if self.wait_ms > 0:
            self.wait_ms -= ms
            return
        self.offset += SCROLL_SPEED * ms / 1000
        if self.offset >= len(self.text + SCROLL_GAP) * self.char_w:   # full round: pause again
            self._restart()
        else:
            self._place()

    def _place(self) -> None:
        first = int(self.offset // self.char_w)
        shift = self.offset - first * self.char_w
        shown = self.loop[first:first + self.limit + 1]
        self.c.itemconfigure(self.item, text=shown)
        self.c.coords(self.item, *self.c._xy((self.x - shift, self.y)))


class StationCard:
    def __init__(self, c: ScaledCanvas) -> None:
        self.c = c
        x0, y0, x1, y1 = CARD
        c.rect(x0 + 4, y0 + 5, x1 + 4, y1 + 5, fill="#1e0e05", outline="")
        c.rect(x0, y0, x1, y1, fill=T.PAPER, outline="#c9b98f")
        c.line(x0 + 8, y0 + 35, x1 - 8, y0 + 35, fill="#e0a49a")           # red header rule
        for y in (y0 + 57, y0 + 77, y0 + 97):
            c.line(x0 + 8, y, x1 - 8, y, fill="#cdd7de")                   # blue rules
        edges = (x0 + 1, x1 - 1)                                           # inside the card border
        self.title = ScrollingText(c, x0 + 16, y0 + 19, (y0 + 3, y0 + 33), edges,
                                   c.font(T.TYPEWRITER, 20, "bold"))
        self.lines = [ScrollingText(c, x0 + 16, y, (y - 9, y + 9), edges, c.font(T.TYPEWRITER, 13))
                      for y in (y0 + 47, y0 + 67, y0 + 87)]
        for tx in (x0 - 8, x1 - 30):                                       # sticky tape, over the strips
            c.polygon(tx, y0 - 6, tx + 36, y0 - 10, tx + 40, y0 + 8, tx + 4, y0 + 12,
                      fill="#e6dca6", outline="#cfc48b")
        self.stamp = c.text(x1 - 78, y0 + 20, angle=7, font=c.font(T.SERIF, 15, "bold"),
                            fill=T.STAMP_RED)
        self.counter = c.text(x1 - 10, y1 - 9, anchor="e", font=c.font(T.SERIF, 10, "italic"),
                              fill="#6b5a40")
        c.after(SCROLL_FRAME_MS, self._tick)

    def show(self, title: str, lines, stamp: str = "", stamp_color: str = T.STAMP_RED,
             counter: str = "") -> None:
        c = self.c
        self.title.set(title, 24 if stamp else 36)
        for scroller, text in zip(self.lines, list(lines) + ["", "", ""]):
            scroller.set(text, 54)
        c.itemconfigure(self.stamp, text=stamp, fill=stamp_color)
        c.itemconfigure(self.counter, text=counter)

    def _tick(self) -> None:
        for scroller in (self.title, *self.lines):
            scroller.step(SCROLL_FRAME_MS)
        try:
            self.c.after(SCROLL_FRAME_MS, self._tick)
        except Exception:      # window already closed
            pass
