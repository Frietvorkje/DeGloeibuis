"""The typed index card taped onto the radio that tells you what you're listening to."""
from __future__ import annotations

import math
import tkinter.font as tkfont

from . import theme as T
from .canvas import ScaledCanvas

CARD = (480, 330, 930, 436)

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
        self.c, self.base_x, self.x, self.y = c, x, x, y
        self.char_w = tkfont.Font(font=font).measure("M") / c.k    # all letters this wide
        # Room for the spot plus one half-shown letter, without leaving the card.
        self.max_chars = int((edges[1] - x) / self.char_w) - 1
        self.item = c.text(x, y, anchor="w", font=font, fill=T.TYPE_INK)
        top, bottom = band
        self.mask_left = c.rect(edges[0], top, x - 0.5, bottom, fill=T.PAPER, outline="")
        self.mask_right = c.rect(edges[1], top, edges[1], bottom, fill=T.PAPER, outline="")
        self.edges, self.band = edges, band
        self.text, self.limit, self.indent = "", 0, 0.0
        self.loop, self.offset, self.wait_ms = "", 0.0, 0

    def set(self, text: str, limit: int, indent: float = 0.0) -> None:
        """Show `text` in a spot `limit` characters wide (scrolling if it doesn't fit).

        `indent` moves the start to the right (and the spot shrinks to match), to make
        room for something in front of the text.
        """
        lost = math.ceil(indent / self.char_w)
        limit = min(limit, self.max_chars) - lost
        if (text, limit, indent) == (self.text, self.limit, self.indent):
            return
        self.text, self.limit, self.indent = text, limit, indent
        self.x = self.base_x + indent
        self.c.coords(self.mask_left, *self.c._xy((self.edges[0], self.band[0], self.x - 0.5, self.band[1])))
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
        self._make_song_button(x0 + 21, y0 + 87)
        for tx in (x0 - 8, x1 - 30):                                       # sticky tape, over the strips
            c.polygon(tx, y0 - 6, tx + 36, y0 - 10, tx + 40, y0 + 8, tx + 4, y0 + 12,
                      fill="#e6dca6", outline="#cfc48b")
        self.stamp = c.text(x1 - 78, y0 + 20, angle=7, font=c.font(T.SERIF, 15, "bold"),
                            fill=T.STAMP_RED)
        self.counter = c.text(x1 - 10, y1 - 9, anchor="e", font=c.font(T.SERIF, 10, "italic"),
                              fill="#6b5a40")
        self._job = c.after(SCROLL_FRAME_MS, self._tick)

    def stop(self) -> None:
        """Stop scrolling (before the canvas is thrown away)."""
        if self._job is not None:
            self.c.after_cancel(self._job)
            self._job = None

    def _make_song_button(self, cx: float, cy: float) -> None:
        """A small raised ivory key in front of the song line: ♪ for a song, ? while listening."""
        c, w, h = self.c, 12, 8.5
        self.song_center = (cx, cy)
        self.song_button = [
            c.rounded(cx - w + 1.5, cy - h + 2, cx + w + 1.5, cy + h + 2, 4, fill="#b9a77c", outline=""),
            c.rounded(cx - w, cy - h, cx + w, cy + h, 4, fill=T.IVORY, outline="#8f7a4f"),
            c.line(cx - w + 3, cy - h + 1.5, cx + w - 3, cy - h + 1.5, fill="#fffaf0"),
            c.text(cx, cy, text="♪", font=c.font(T.SYMBOL, 13, "bold"), fill=T.INK),
        ]
        self.song_glyph = self.song_button[-1]
        self.song_face = self.song_button[1]
        self.song_shown = None
        self._set_song_button("")

    def _set_song_button(self, glyph: str) -> None:
        if glyph != self.song_shown:
            self.song_shown = glyph
            for item in self.song_button:
                self.c.itemconfigure(item, state="normal" if glyph else "hidden")
            if glyph:
                font = (self.c.font(T.SYMBOL, 13, "bold") if glyph == "♪"
                        else self.c.font(T.SERIF, 12, "bold"))
                self.c.itemconfigure(self.song_glyph, text=glyph, font=font)

    def set_song_hover(self, on: bool) -> None:
        self.c.itemconfigure(self.song_face, fill="#fff6dc" if on else T.IVORY)

    def on_song_button(self, x: float, y: float) -> bool:
        cx, cy = self.song_center
        return bool(self.song_shown) and abs(x - cx) <= 14 and abs(y - cy) <= 10

    def show(self, title: str, lines, stamp: str = "", stamp_color: str = T.STAMP_RED,
             counter: str = "", song_key: str = "") -> None:
        """`song_key`: put a clickable key with this glyph (♪ or ?) in front of the third line."""
        c = self.c
        self.title.set(title, 24 if stamp else 36)
        lines = (list(lines) + ["", "", ""])[:3]
        self.lines[0].set(lines[0], 54)
        self.lines[1].set(lines[1], 54)
        self.lines[2].set(lines[2], 54, indent=22 if song_key else 0)
        self._set_song_button(song_key)
        c.itemconfigure(self.stamp, text=stamp, fill=stamp_color)
        c.itemconfigure(self.counter, text=counter)

    def line_at(self, x: float, y: float) -> int | None:
        """Which of the three typed lines (0-2) is under the point, if any."""
        x0, _y0, x1, _y1 = CARD
        if not x0 <= x <= x1:
            return None
        for i, scroller in enumerate(self.lines):
            if scroller.band[0] <= y <= scroller.band[1]:
                return i
        return None

    def _tick(self) -> None:
        for scroller in (self.title, *self.lines):
            scroller.step(SCROLL_FRAME_MS)
        try:
            self._job = self.c.after(SCROLL_FRAME_MS, self._tick)
        except Exception:      # window already closed
            self._job = None
