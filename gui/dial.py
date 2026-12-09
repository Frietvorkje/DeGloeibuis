"""The lit glass dial with the frequency scale, station markers and the red needle."""
from __future__ import annotations

import math

from . import theme as T
from .canvas import ScaledCanvas, blend

BEZEL = (384, 122, 930, 322)
GLASS = (394, 132, 920, 312)
SCALE_X0, SCALE_X1 = 424, 890
BASELINE_Y = 238
LOGGING_Y = 284
MARKER_Y = 206
LABEL_LANES = (172, 189)


class Dial:
    def __init__(self, c: ScaledCanvas) -> None:
        self.c = c
        x0, y0, x1, y1 = BEZEL
        c.rounded(x0 + 3, y0 + 5, x1 + 3, y1 + 5, 14, fill="#140802", outline="")
        c.rounded(x0, y0, x1, y1, 14, fill=T.BRASS_DARK, outline="#2b1c08", width=2)
        c.rounded(x0 + 3, y0 + 3, x1 - 3, y1 - 3, 12, fill=T.BRASS, outline="")
        c.rounded(x0 + 3, y0 + 3, x1 - 3, y0 + 40, 12, fill=blend(T.BRASS, T.BRASS_LIGHT, .35), outline="")

    # ---- geometry ----
    @staticmethod
    def contains(x: float, y: float) -> bool:
        gx0, gy0, gx1, gy1 = GLASS
        return gx0 <= x <= gx1 and gy0 <= y <= gy1

    @staticmethod
    def fraction_at(x: float) -> float:
        return max(0.0, min(1.0, (x - SCALE_X0) / (SCALE_X1 - SCALE_X0)))

    @staticmethod
    def x_at(fraction: float) -> float:
        return SCALE_X0 + (SCALE_X1 - SCALE_X0) * fraction

    def _x_for(self, band, khz: float) -> float:
        return self.x_at((khz - band.lo) / band.span)

    # ---- drawing ----
    def redraw(self, band, stations, power: bool) -> None:
        c = self.c
        c.delete("dial")
        gx0, gy0, gx1, gy1 = GLASS
        edge, center = (T.DIAL_ON_EDGE, T.DIAL_ON_CENTER) if power else (T.DIAL_OFF_EDGE, T.DIAL_OFF_CENTER)
        for i in range(8):   # warm glow from behind the glass
            t = i / 7
            c.rounded(gx0 + i * 7, gy0 + i * 3.5, gx1 - i * 7, gy1 - i * 3.5, 10,
                      fill=blend(edge, center, t), outline="", tags="dial")
        sheen = blend(center, "#ffffff", .25)
        c.polygon(gx0 + 70, gy0 + 4, gx0 + 105, gy0 + 4, gx0 + 60, gy1 - 4, gx0 + 25, gy1 - 4,
                  fill=sheen if power else blend(center, edge, .2), outline="", tags="dial")

        ink = T.INK if power else "#2a2419"
        faint = blend(ink, center, .45)

        c.text(gx0 + 18, gy0 + 16, text=f"{band.key}  ·  {band.name.upper()}", anchor="w",
               font=c.font(T.SERIF, 12, "bold"), fill=ink, tags="dial")
        c.text(gx1 - 18, gy0 + 16, text=f"{band.unit}  {T.SKULL}", anchor="e",
               font=c.font(T.SERIF, 12, "bold"), fill=ink, tags="dial")

        # frequency scale
        c.line(SCALE_X0, BASELINE_Y, SCALE_X1, BASELINE_Y, fill=ink, width=1.5, tags="dial")
        khz = math.ceil(band.lo / band.minor) * band.minor
        while khz <= band.hi:
            x = self._x_for(band, khz)
            major = khz % band.major == 0
            c.line(x, BASELINE_Y - (18 if major else 8), x, BASELINE_Y, fill=ink,
                   width=2 if major else 1, tags="dial")
            if major:
                c.text(x, BASELINE_Y + 17, text=band.scale_label(khz),
                       font=c.font(T.SERIF, 16, "bold"), fill=ink, tags="dial")
            khz += band.minor

        # decorative 0-10 'logging' scale, like on the old sets
        c.line(SCALE_X0, LOGGING_Y, SCALE_X1, LOGGING_Y, fill=faint, tags="dial")
        for i in range(0, 101, 5):
            x = self.x_at(i / 100)
            c.line(x, LOGGING_Y - (6 if i % 10 == 0 else 3), x, LOGGING_Y, fill=faint, tags="dial")
            if i % 20 == 0:
                c.text(x, LOGGING_Y + 12, text=str(i // 10), font=c.font(T.SERIF, 10),
                       fill=faint, tags="dial")

        # station markers: like the city names printed on old dials, but with the region
        lane_end = [-1e9] * len(LABEL_LANES)
        label_font = c.font(T.SERIF, 10, "italic")
        for station in stations:
            x = self._x_for(band, station.khz)
            c.circle(x, MARKER_Y, 3.5, fill=T.MARKER if power else faint, outline="", tags="dial")
            label = station.regio or station.location or station.name
            half = len(label) * 3.2 + 3
            lx = max(gx0 + half + 4, min(gx1 - half - 4, x))
            for lane, y in enumerate(LABEL_LANES):
                if lx - half > lane_end[lane]:
                    c.text(lx, y, text=label, font=label_font, fill=faint, tags="dial")
                    lane_end[lane] = lx + half
                    break
        c.tag_raise("needle")

    def set_needle(self, fraction: float, power: bool) -> None:
        c = self.c
        c.delete("needle")
        x = self.x_at(fraction)
        _, gy0, _, gy1 = GLASS
        top = gy0 + 30   # below the band caption
        c.line(x + 2.5, top + 4, x + 2.5, gy1 - 4, fill="#8f7a4e" if power else "#2f2a20",
               width=3, tags="needle")
        c.line(x, top, x, gy1 - 6, fill=T.NEEDLE if power else "#5e2520", width=3, tags="needle")
        c.rect(x - 4, top - 4, x + 4, top + 3, fill="#7a120d", outline="", tags="needle")
