"""A popup menu that looks like a slip of the station card instead of a grey system menu."""
from __future__ import annotations

import tkinter as tk

from . import theme as T
from . import window_chrome as chrome

HOVER = "#e8d6a2"
BORDER = "#c9b98f"
RULE = "#e0a49a"


class PaperMenu:
    """items: (label, shortcut, command) tuples, or None for a dividing line.

    An optional `title` is typed in bold above the items, e.g. a question to confirm.
    """

    _open: PaperMenu | None = None   # only one menu at a time

    def __init__(self, root: tk.Misc, items, k: float, title: str = "") -> None:
        if PaperMenu._open:
            PaperMenu._open.close()
        PaperMenu._open = self
        self.root = root
        self.win = w = tk.Toplevel(root)
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg="#1e0e05")                      # dark edge = a hint of shadow
        paper = tk.Frame(w, bg=T.PAPER, highlightthickness=1, highlightbackground=BORDER)
        paper.pack(padx=(0, max(1, round(3 * k))), pady=(0, max(1, round(3 * k))))
        font = (T.TYPEWRITER, -max(1, round(13 * k)))
        hint_font = (T.SERIF, -max(1, round(11 * k)), "italic")
        pad_x, pad_y = round(12 * k), round(4 * k)
        tk.Frame(paper, bg=T.PAPER, height=round(4 * k)).pack(fill="x")
        if title:
            tk.Label(paper, text=title, font=(T.TYPEWRITER, -max(1, round(13 * k)), "bold"),
                     bg=T.PAPER, fg=T.TYPE_INK, anchor="w", justify="left", padx=pad_x,
                     pady=pad_y).pack(fill="x")
            tk.Frame(paper, bg=RULE, height=1).pack(fill="x", padx=round(8 * k), pady=round(3 * k))
        for item in items:
            if item is None:
                tk.Frame(paper, bg=RULE, height=1).pack(fill="x", padx=round(8 * k), pady=round(3 * k))
                continue
            label, shortcut, command = item
            row = tk.Frame(paper, bg=T.PAPER, cursor="hand2")
            row.pack(fill="x")
            parts = [tk.Label(row, text=label, font=font, bg=T.PAPER, fg=T.TYPE_INK, anchor="w",
                              padx=pad_x, pady=pad_y)]
            parts[0].pack(side="left", fill="x", expand=True)
            if shortcut:
                parts.append(tk.Label(row, text=shortcut, font=hint_font, bg=T.PAPER, fg="#8a7450",
                                      padx=pad_x))
                parts[1].pack(side="right")
            for widget in (row, *parts):
                widget.bind("<Enter>", lambda e, ws=(row, *parts): self._hover(ws, HOVER))
                widget.bind("<Leave>", lambda e, ws=(row, *parts): self._hover(ws, T.PAPER))
                widget.bind("<ButtonRelease-1>", lambda e, cmd=command: self._choose(cmd))
        tk.Frame(paper, bg=T.PAPER, height=round(4 * k)).pack(fill="x")

        w.bind("<Escape>", lambda e: self.close())
        w.bind("<FocusOut>", lambda e: self.close())
        w.bind("<ButtonPress>", self._click_outside)

    def popup(self, x: int, y: int, above_left: bool = False) -> None:
        """Open at (x, y) on screen; `above_left` puts the menu's bottom-right corner there."""
        w = self.win
        w.update_idletasks()
        width, height = w.winfo_reqwidth(), w.winfo_reqheight()
        if above_left:
            x, y = x - width, y - height
        mx, my, mw, mh = chrome.monitor_at(w, x, y)   # keep it on the monitor it opens on
        x = max(mx, min(x, mx + mw - width - 4))
        y = y if y + height < my + mh else max(my, y - height)
        w.geometry(f"+{x}+{y}")
        w.deiconify()
        w.lift()
        w.focus_force()
        w.after(60, self._grab)   # after the mouse button that opened us is released

    def _grab(self) -> None:
        try:
            self.win.grab_set()
        except tk.TclError:
            pass

    @staticmethod
    def _hover(widgets, color: str) -> None:
        for widget in widgets:
            widget.configure(bg=color)

    def _click_outside(self, event) -> None:
        w = self.win
        inside = (w.winfo_rootx() <= event.x_root < w.winfo_rootx() + w.winfo_width()
                  and w.winfo_rooty() <= event.y_root < w.winfo_rooty() + w.winfo_height())
        if not inside:
            self.close()

    def _choose(self, command) -> None:
        self.close()
        command()

    def close(self) -> None:
        if PaperMenu._open is self:
            PaperMenu._open = None
        try:
            self.win.grab_release()
            self.win.destroy()
        except tk.TclError:
            pass
