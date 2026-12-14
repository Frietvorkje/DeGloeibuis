"""A borderless, radio-shaped window.

- overrideredirect(True) removes the Windows title bar and frame.
- On Windows, '-transparentcolor' makes one exact colour see-through (and click-through);
  the canvas is painted that colour around the cabinet, so only the radio is visible.
- A borderless Tk window drops out of the taskbar and Alt+Tab; setting WS_EX_APPWINDOW
  through the Windows API brings it back, and WS_MINIMIZEBOX lets the taskbar minimize it.
"""
from __future__ import annotations

import ctypes
import sys
import tkinter as tk

from . import theme as T
from .canvas import ScaledCanvas

IS_WINDOWS = sys.platform == "win32"
# Never used in the drawing itself, so only the background disappears.
TRANSPARENT = "#fe01fe" if IS_WINDOWS else T.WALL

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_MINIMIZEBOX = 0x00020000
WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = 0x00040000, 0x00000080
SW_HIDE, SW_SHOW, SW_MINIMIZE = 0, 5, 6


def _hwnd(root: tk.Tk) -> int:
    return ctypes.windll.user32.GetParent(root.winfo_id())


def make_borderless(root: tk.Tk) -> None:
    root.overrideredirect(True)
    if IS_WINDOWS:
        root.attributes("-transparentcolor", TRANSPARENT)
        root.after(10, lambda: _show_in_taskbar(root))


def _show_in_taskbar(root: tk.Tk) -> None:
    user32 = ctypes.windll.user32
    root.update()   # let Tk map the window first; mapping re-applies Tk's own styles
    hwnd = _hwnd(root)
    ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW)
    style = user32.GetWindowLongW(hwnd, GWL_STYLE)
    user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX)
    # Hide + show natively so the taskbar picks up the new style. (Tk's own
    # withdraw/deiconify would re-apply its tool-window style and undo this.)
    user32.ShowWindow(hwnd, SW_HIDE)
    user32.ShowWindow(hwnd, SW_SHOW)
    root.after(30, root.focus_force)


def minimize(root: tk.Tk) -> None:
    if IS_WINDOWS:
        ctypes.windll.user32.ShowWindow(_hwnd(root), SW_MINIMIZE)
    else:
        # Tk refuses to iconify an override-redirect window: hand it back to the
        # window manager for a moment and go borderless again once it is restored.
        root.overrideredirect(False)
        root.iconify()

        def restored(_event=None):
            root.unbind("<Map>")
            root.overrideredirect(True)
        root.bind("<Map>", restored)


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", ctypes.c_long * 4),
                ("rcWork", ctypes.c_long * 4), ("dwFlags", ctypes.c_ulong)]


def _monitor_rect(monitor, work: bool) -> tuple[int, int, int, int] | None:
    info = _MonitorInfo()
    info.cbSize = ctypes.sizeof(_MonitorInfo)
    if not monitor or not ctypes.windll.user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    left, top, right, bottom = info.rcWork if work else info.rcMonitor
    return left, top, right - left, bottom - top


def monitor_of(root: tk.Misc, work: bool = False) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the monitor the window is on (most of it).

    `work`: leave out the taskbar. Without Windows we only know the whole screen.
    """
    if IS_WINDOWS:
        try:
            monitor = ctypes.windll.user32.MonitorFromWindow(_hwnd(root), 2)   # 2 = nearest
            rect = _monitor_rect(monitor, work)
            if rect:
                return rect
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def monitor_at(root: tk.Misc, x: int, y: int, work: bool = True) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the monitor with the screen point (x, y) on it."""
    if IS_WINDOWS:
        try:
            point = ctypes.c_longlong((y << 32) | (x & 0xFFFFFFFF))   # a POINT, passed by value
            monitor = ctypes.windll.user32.MonitorFromPoint(point, 2)
            rect = _monitor_rect(monitor, work)
            if rect:
                return rect
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def center_on_screen(root: tk.Tk, width_px: int, height_px: int) -> None:
    x = max(0, (root.winfo_screenwidth() - width_px) // 2)
    y = max(0, (root.winfo_screenheight() - height_px) // 2 - 20)
    root.geometry(f"{width_px}x{height_px}+{x}+{y}")


class WindowButton:
    """A brass rivet on the cabinet that acts as a window button (minimize / close)."""

    def __init__(self, c: ScaledCanvas, cx: float, cy: float, glyph: str, hover_fill: str,
                 hover_ink: str) -> None:
        self.c, self.cx, self.cy, self.r = c, cx, cy, 10
        self.hover_fill, self.hover_ink = hover_fill, hover_ink
        self.hovered = False
        c.circle(cx + 1.5, cy + 2, self.r, fill="#140802", outline="")
        self.body = c.circle(cx, cy, self.r, fill=T.BRASS, outline=T.BRASS_DARK, width=1.5)
        self.shine = c.arc(cx - 7, cy - 7, cx + 7, cy + 7, start=100, extent=80, style="arc",
                           outline=T.BRASS_LIGHT, width=1.5)
        self.glyph = c.text(cx, cy, text=glyph, font=c.font(T.SYMBOL, 11, "bold"), fill="#3a2a12")

    def hit(self, x: float, y: float) -> bool:
        return (x - self.cx) ** 2 + (y - self.cy) ** 2 <= (self.r + 3) ** 2

    def set_hover(self, on: bool) -> None:
        if on == self.hovered:
            return
        self.hovered = on
        self.c.itemconfigure(self.body, fill=self.hover_fill if on else T.BRASS)
        self.c.itemconfigure(self.glyph, fill=self.hover_ink if on else "#3a2a12")
        self.c.itemconfigure(self.shine, state="hidden" if on else "normal")
