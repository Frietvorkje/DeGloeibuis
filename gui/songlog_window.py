"""The song log, drawn as an old spiral notebook, and the little menu behind a recognised song."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from datetime import date
from urllib.parse import quote

from . import theme as T
from . import window_chrome as chrome
from .canvas import ScaledCanvas
from .paper_menu import PaperMenu

YOUTUBE = "https://www.youtube.com/results?search_query={}"
SPOTIFY = "https://open.spotify.com/search/{}"

W, H = 620, 520                    # notebook size in base pixels
PAGE = (14, 34, W - 14, H - 14)    # the paper inside the cover
MARGIN_X = 82                      # red margin line; times go left of it
TEXT_X = 94
FIRST_LINE, ROW = 104, 26          # ruled lines
LAST_LINE = H - 66                 # below this: the buttons
PAGE_INK_FAINT = "#7d6a4c"
COVER = "#5a3520"
HIGHLIGHT = "#f6df7c"              # highlighter pen
HOVER = "#efe3bd"
DAYS = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")
MONTHS = ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
          "september", "oktober", "november", "december")


def search_song(site: str, text: str) -> None:
    webbrowser.open((YOUTUBE if site == "youtube" else SPOTIFY).format(quote(text)))


def copy_text(root: tk.Misc, text: str) -> None:
    root.clipboard_clear()
    root.clipboard_append(text)


def song_menu(root: tk.Misc, text: str, k: float, open_log=None) -> PaperMenu:
    """Copy / YouTube / Spotify (/ log) for one song, as a popup menu."""
    items = [("Kopiëren", "", lambda: copy_text(root, text)),
             ("Zoeken op YouTube", "", lambda: search_song("youtube", text)),
             ("Zoeken op Spotify", "", lambda: search_song("spotify", text))]
    if open_log:
        items += [None, ("Logboek openen…", "L", open_log)]
    return PaperMenu(root, items, k)


def _day_title(day: date) -> str:
    when = f"{day.day} {MONTHS[day.month - 1]}"
    if day.year != date.today().year:
        when += f" {day.year}"
    days_ago = (date.today() - day).days
    if days_ago == 0:
        return f"Vandaag, {when}"
    if days_ago == 1:
        return f"Gisteren, {when}"
    return f"{DAYS[day.weekday()].capitalize()} {when}"


class _Key:
    """A small ivory key drawn on the canvas, like the ones on the radio."""

    def __init__(self, c: ScaledCanvas, x: float, y: float, label: str, command) -> None:
        self.c, self.command = c, command
        width = self.width(c, label)
        self.box = (x, y - 12, x + width, y + 12)
        x0, y0, x1, y1 = self.box
        c.rounded(x0 + 1.5, y0 + 2.5, x1 + 1.5, y1 + 2.5, 4, fill="#9c8a62", outline="")
        self.face = c.rounded(x0, y0, x1, y1, 4, fill=T.IVORY, outline="#8f7a4f")
        c.line(x0 + 4, y0 + 1.5, x1 - 4, y0 + 1.5, fill="#fffaf0")
        c.text((x0 + x1) / 2, (y0 + y1) / 2, text=label, font=c.font(T.SERIF, 11, "bold"), fill=T.INK)

    @staticmethod
    def width(c: ScaledCanvas, label: str) -> float:
        return tkfont.Font(font=c.font(T.SERIF, 11, "bold")).measure(label) / c.k + 22

    @property
    def right(self) -> float:
        return self.box[2]

    def hit(self, x: float, y: float) -> bool:
        x0, y0, x1, y1 = self.box
        return x0 <= x <= x1 and y0 <= y <= y1

    def hover(self, on: bool) -> None:
        self.c.itemconfigure(self.face, fill="#fff6dc" if on else T.IVORY)


class SongLogWindow:
    """Every recognised song, newest on top, typed into a spiral notebook."""

    def __init__(self, root: tk.Tk, log, k: float, icon: str | None = None) -> None:
        self.root, self.log, self.k = root, log, k
        self.win = tk.Toplevel(root)
        self.win.title("Logboek ☠ De Gloeibuis")
        if icon:
            try:
                self.win.iconbitmap(icon)
            except tk.TclError:
                pass
        self.win.configure(bg=chrome.TRANSPARENT)
        self.c = c = ScaledCanvas(self.win, W, H, k, bg=chrome.TRANSPARENT)
        c.pack()
        x = root.winfo_rootx() + (root.winfo_width() - round(W * k)) // 2
        y = root.winfo_rooty() + max(0, (root.winfo_height() - round(H * k)) // 2)
        self.win.geometry(f"{round(W * k)}x{round(H * k)}+{x}+{y}")
        chrome.make_borderless(self.win)

        self.text_font = c.font(T.TYPEWRITER, 13)
        self.char_w = tkfont.Font(font=self.text_font).measure("M") / k
        self.station_font = c.font(T.SERIF, 11, "italic")
        self.station_measure = tkfont.Font(font=self.station_font)
        self._draw_notebook()
        self.close_button = chrome.WindowButton(c, W - 28, 17, "✕", T.STAMP_RED, "#fff3e0")
        keys_y = H - 40
        self.keys, kx = [], PAGE[0] + 18
        for label, command in (("Kopiëren", self._copy), ("YouTube", lambda: self._search("youtube")),
                               ("Spotify", lambda: self._search("spotify")),
                               ("Alles kopiëren", self._copy_all)):
            key = _Key(c, kx, keys_y, label, command)
            self.keys.append(key)
            kx = key.right + 8
        wipe_x = self.page_right - 14 - _Key.width(c, "Wissen")
        self.keys.append(_Key(c, wipe_x, keys_y, "Wissen", self._clear))

        self.rows: list = []          # ("day", date) or ("song", entry)
        self.top = 0                  # first row shown
        self.selected = None          # the entry with highlighter on it
        self.hovered = None
        self._drag = None
        self._thumb_hover = False
        self._cursor = ""
        c.bind("<ButtonPress-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_motion)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Double-Button-1>", lambda e: self._row_at_event(e) and self._search("youtube"))
        c.bind("<Button-3>", self._on_right_click)
        c.bind("<Motion>", self._on_hover)
        c.bind("<MouseWheel>", lambda e: self._scroll(-3 if e.delta > 0 else 3))
        c.bind("<Button-4>", lambda e: self._scroll(-3))   # Linux wheel
        c.bind("<Button-5>", lambda e: self._scroll(3))
        w = self.win
        w.bind("<Escape>", lambda e: self.close())
        w.bind("<Up>", lambda e: self._move_selection(-1))
        w.bind("<Down>", lambda e: self._move_selection(1))
        w.bind("<Return>", lambda e: self._search("youtube"))
        w.bind("<Control-c>", lambda e: self._copy())
        self.refresh()
        self.win.after(60, self.win.focus_force)

    # ------------------------------------------------------------------ drawing
    def _draw_notebook(self) -> None:
        c = self.c
        px0, py0, px1, py1 = PAGE
        c.rounded(6, 8, W, H, 12, fill="#140a04", outline="")                  # shadow on the desk
        c.rounded(0, 0, W - 6, H - 6, 12, fill=COVER, outline="#2a170b")       # back cover
        c.rounded(3, 3, W - 9, H - 9, 10, fill="", outline="#74472b")
        c.text(22, 17, text="LOGBOEK", anchor="w", font=c.font(T.SERIF, 13, "bold"), fill=T.BRASS_LIGHT)
        c.rect(px0 + 3, py0 + 3, px1 - 3, py1 - 3, fill="#ddd0ac", outline="#bfae86")   # pages below
        c.rect(px0, py0, px1 - 6, py1 - 6, fill="#f5edd5", outline="#cbbd97")          # this page
        self.page_right = px1 - 6
        c.text(TEXT_X, 66, text="Wat draaiden ze?", anchor="w",
               font=c.font(T.TYPEWRITER, 20, "bold"), fill=T.TYPE_INK)
        self.count = c.text(self.page_right - 14, 70, anchor="e", font=c.font(T.SERIF, 11, "italic"),
                            fill=PAGE_INK_FAINT)
        for y in range(FIRST_LINE, LAST_LINE + 1, ROW):
            c.line(px0 + 2, y, self.page_right - 2, y, fill="#c9d5df")
        for dx in (0, 3):                                                      # double red margin
            c.line(MARGIN_X + dx, py0 + 1, MARGIN_X + dx, py1 - 7, fill="#e3a59a")
        # Spiral binding: punched holes in the page, wire loops over the top.
        for x in range(120, W - 56, 21):
            c.oval(x - 3.5, py0 + 7, x + 3.5, py0 + 13, fill=COVER, outline="#3b2312")
            c.oval(x - 4, 12, x + 4, py0 + 12, fill="", outline="#5d5d58", width=3)
            c.arc(x - 4, 12, x + 4, py0 + 12, start=60, extent=150, style="arc",
                  outline="#e0e0d8", width=1.5)

    def refresh(self) -> None:
        """Rebuild the rows from the log (newest first, a date line above every day)."""
        self.log.prune()   # the window may have been open for a while
        self.rows, day = [], None
        for entry in reversed(self.log.entries):
            if entry.time.date() != day:
                day = entry.time.date()
                self.rows.append(("day", day))
            self.rows.append(("song", entry))
        n = len(self.log.entries)
        self.c.itemconfigure(self.count, text=f"{n} nummer{'s' if n != 1 else ''}" if n else "")
        if self.selected not in self.log.entries:
            self.selected = None
        self.top = max(0, min(self.top, len(self.rows) - self.visible))
        self._draw_rows()

    @property
    def visible(self) -> int:
        return (LAST_LINE - FIRST_LINE) // ROW + 1

    def _row_y(self, i: int) -> float:
        """Middle of the i-th visible row (text sits just above its ruled line)."""
        return FIRST_LINE + i * ROW - ROW / 2 + 1

    def _draw_rows(self) -> None:
        c = self.c
        c.delete("rows")
        if not self.rows:
            c.text(TEXT_X, self._row_y(1), text="Nog niks herkend. Zet ♪ aan en luuster mee!",
                   anchor="w", font=self.text_font, fill=PAGE_INK_FAINT, tags="rows")
        right = self.page_right - 24   # leave room for the scrollbar
        for i, (kind, value) in enumerate(self.rows[self.top:self.top + self.visible]):
            y = self._row_y(i)
            if kind == "day":
                c.text(TEXT_X, y + 2, text=_day_title(value), anchor="w",
                       font=c.font(T.TYPEWRITER, 13, "bold"), fill="#8a3a2a", tags="rows")
                continue
            if value is self.selected or value is self.hovered:
                color = HIGHLIGHT if value is self.selected else HOVER
                c.rect(TEXT_X - 6, y - ROW / 2 + 3, right + 6, y + ROW / 2 - 2, fill=color,
                       outline="", tags="rows")
            c.text(MARGIN_X - 8, y + 1, text=f"{value.time:%H:%M}", anchor="e",
                   font=c.font(T.TYPEWRITER, 11), fill=PAGE_INK_FAINT, tags="rows")
            station = value.station
            station_w = self.station_measure.measure(station) / self.k
            room = int((right - TEXT_X - station_w - 16) / self.char_w)
            if room < 12:   # long station name: give the song the room, cut the station
                room = int((right - TEXT_X) / self.char_w * 0.62)
                station = self._cut_station(station, right - TEXT_X - room * self.char_w - 16)
            text = value.text if len(value.text) <= room else value.text[:room - 1] + "…"
            c.text(TEXT_X, y + 1, text=text, anchor="w", font=self.text_font, fill=T.TYPE_INK,
                   tags="rows")
            c.text(right, y + 2, text=station, anchor="e", font=self.station_font,
                   fill=PAGE_INK_FAINT, tags="rows")
        self._draw_scrollbar()

    # ------------------------------------------------------------------ scrollbar
    def _track(self) -> tuple[float, float, float, float]:
        x = self.page_right - 9
        return x - 3, FIRST_LINE - ROW + 4, x + 3, LAST_LINE - 4

    def _thumb(self) -> tuple[float, float, float, float] | None:
        """Where the slider is, or None when everything fits on the page."""
        total = len(self.rows)
        if total <= self.visible:
            return None
        x0, y0, x1, y1 = self._track()
        length = max(26.0, (y1 - y0) * self.visible / total)
        top = y0 + (y1 - y0 - length) * self.top / (total - self.visible)
        return x0, top, x1, top + length

    def _draw_scrollbar(self) -> None:
        c = self.c
        c.delete("scroll")
        thumb = self._thumb()
        if thumb is None:
            return
        x0, y0, x1, y1 = self._track()
        c.rounded(x0, y0, x1, y1, 3, fill="#e2d6b4", outline="#cbbd97", tags="scroll")   # groove
        tx0, ty0, tx1, ty1 = thumb
        held = isinstance(self._drag, tuple) and self._drag[0] == "thumb"
        fill = "#8f6c33" if held else ("#b08a48" if self._thumb_hover else T.BRASS)
        c.rounded(tx0 + 1, ty0 + 1.5, tx1 + 1, ty1 + 1.5, 3, fill="#bfae86", outline="", tags="scroll")
        c.rounded(tx0, ty0, tx1, ty1, 3, fill=fill, outline=T.BRASS_DARK, tags="scroll")
        for dy in (-3, 0, 3):                                          # grip lines
            my = (ty0 + ty1) / 2 + dy
            c.line(tx0 + 1.5, my, tx1 - 1.5, my, fill=T.BRASS_DARK, tags="scroll")

    def _on_scrollbar(self, x: float, y: float) -> str | None:
        """'thumb', 'above' or 'below' when the point is on the scrollbar."""
        thumb = self._thumb()
        if thumb is None:
            return None
        x0, y0, x1, y1 = self._track()
        if not (x0 - 4 <= x <= x1 + 4 and y0 <= y <= y1):
            return None
        if y < thumb[1]:
            return "above"
        return "below" if y > thumb[3] else "thumb"

    def _cut_station(self, name: str, width: float) -> str:
        while name and self.station_measure.measure(name + "…") / self.k > width:
            name = name[:-1]
        return name + "…" if name else ""

    # ------------------------------------------------------------------ mouse
    def _row_at(self, x: float, y: float):
        if not (PAGE[0] <= x <= self.page_right and FIRST_LINE - ROW <= y < LAST_LINE):
            return None
        i = int((y - (FIRST_LINE - ROW)) // ROW) + self.top
        if 0 <= i < len(self.rows) and self.rows[i][0] == "song":
            return self.rows[i][1]
        return None

    def _row_at_event(self, event):
        return self._row_at(*self.c.to_base(event))

    def _on_press(self, event) -> None:
        x, y = self.c.to_base(event)
        if self.close_button.hit(x, y):
            self._drag = "close"
            return
        for key in self.keys:
            if key.hit(x, y):
                self._drag = ("key", key)
                return
        part = self._on_scrollbar(x, y)
        if part == "thumb":
            self._drag = ("thumb", y, self.top)
            self._draw_scrollbar()
            return
        if part:   # clicked the groove: a page up or down
            self._scroll(-(self.visible - 1) if part == "above" else self.visible - 1)
            return
        entry = self._row_at(x, y)
        if entry is not None:
            self.selected = entry
            self._draw_rows()
            self._drag = None
        elif not (PAGE[0] <= x <= self.page_right and PAGE[1] <= y <= PAGE[3]):   # the cover
            self._drag = ("move", event.x_root - self.win.winfo_x(), event.y_root - self.win.winfo_y())

    def _on_motion(self, event) -> None:
        if isinstance(self._drag, tuple) and self._drag[0] == "thumb":
            _, start_y, start_top = self._drag
            x0, y0, x1, y1 = self._track()
            tx0, ty0, tx1, ty1 = self._thumb()
            room = (y1 - y0) - (ty1 - ty0)
            rows = len(self.rows) - self.visible
            dy = self.c.to_base(event)[1] - start_y
            self._scroll(round(start_top + dy / room * rows) - self.top)
        elif isinstance(self._drag, tuple) and self._drag[0] == "move":
            _, dx, dy = self._drag
            self.win.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _on_release(self, event) -> None:
        drag, self._drag = self._drag, None
        x, y = self.c.to_base(event)
        if isinstance(drag, tuple) and drag[0] == "thumb":
            self._draw_scrollbar()
        elif drag == "close" and self.close_button.hit(x, y):
            self.close()
        elif isinstance(drag, tuple) and drag[0] == "key" and drag[1].hit(x, y):
            drag[1].command()

    def _on_hover(self, event) -> None:
        x, y = self.c.to_base(event)
        self.close_button.set_hover(self.close_button.hit(x, y))
        on_key = False
        for key in self.keys:
            hit = key.hit(x, y)
            key.hover(hit)
            on_key = on_key or hit
        on_thumb = self._on_scrollbar(x, y) is not None
        if on_thumb != self._thumb_hover:
            self._thumb_hover = on_thumb
            self._draw_scrollbar()
        entry = None if on_thumb else self._row_at(x, y)
        if entry is not self.hovered:
            self.hovered = entry
            self._draw_rows()
        on_page = PAGE[0] <= x <= self.page_right and PAGE[1] <= y <= PAGE[3]
        cursor = "hand2" if (on_key or entry or on_thumb or self.close_button.hit(x, y)) else (
            "arrow" if on_page else "fleur")
        if cursor != self._cursor:
            self._cursor = cursor
            self.c.configure(cursor=cursor)

    def _on_right_click(self, event) -> None:
        entry = self._row_at_event(event)
        if entry is None:
            return
        self.selected = entry
        self._draw_rows()
        song_menu(self.root, entry.text, self.k).popup(event.x_root + 2, event.y_root + 2)

    def _scroll(self, rows: int) -> None:
        top = max(0, min(self.top + rows, len(self.rows) - self.visible))
        if top != self.top:
            self.top = top
            self._draw_rows()

    def _move_selection(self, step: int) -> None:
        songs = [value for kind, value in self.rows if kind == "song"]
        if not songs:
            return
        i = songs.index(self.selected) + step if self.selected in songs else 0
        self.selected = songs[max(0, min(i, len(songs) - 1))]
        index = next(n for n, row in enumerate(self.rows) if row[1] is self.selected)
        if index < self.top:
            self.top = max(0, index - 1)   # keep its date line in view too
        elif index >= self.top + self.visible:
            self.top = index - self.visible + 1
        self._draw_rows()

    # ------------------------------------------------------------------ actions
    def _current(self):
        if self.selected is not None:
            return self.selected
        return next((value for kind, value in self.rows if kind == "song"), None)

    def _copy(self) -> None:
        entry = self._current()
        if entry:
            copy_text(self.root, entry.text)

    def _copy_all(self) -> None:
        entries = [value for kind, value in self.rows if kind == "song"]
        if entries:
            copy_text(self.root, "\n".join(
                f"{e.time:%Y-%m-%d %H:%M}\t{e.text}\t{e.station} ({e.frequency})" for e in entries))

    def _search(self, site: str) -> None:
        entry = self._current()
        if entry:
            search_song(site, entry.text)

    def _clear(self) -> None:
        if not self.log.entries:
            return

        def wipe() -> None:
            self.log.clear()
            self.refresh()

        x, y = self.win.winfo_pointerxy()
        PaperMenu(self.win, [("Ja, alles wissen", "", wipe), ("Nee, laten staan", "", lambda: None)],
                  self.k, title="Alle nummers uit het logboek weghalen?").popup(x, y - 6, above_left=True)

    # ------------------------------------------------------------------ window
    @property
    def alive(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def show(self) -> None:
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    def close(self) -> None:
        self.win.destroy()
