"""The lit glass dial with the frequency scale, station markers and the red needle."""
from __future__ import annotations

import math
import tkinter.font as tkfont
from typing import NamedTuple

from engine.stations import is_known

from . import theme as T
from .canvas import ScaledCanvas, blend

BEZEL = (384, 122, 930, 322)
GLASS = (394, 132, 920, 312)
SCALE_X0, SCALE_X1 = 424, 890
BASELINE_Y = 238
LOGGING_Y = 284
MARKER_Y = 206
LABEL_LANES = (168, 185)   # two rows of station labels above the dots
LABEL_PAD = 1              # the text starts this far left of its dotted line
LABEL_HALF_HEIGHT = 7      # the dotted line stops this far under the middle of the text
BEAM_WIDTH = 60            # label arrangements kept while placing them left to right


class Label(NamedTuple):
    x: float
    y: float
    text: str
    anchor: str        # "w": text starts at x, "e": text ends at x
    dot_x: float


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

        # station markers, with place names like the city names printed on old dials:
        # each name stands on a faint dotted line straight up from its dot
        label_font = c.font(T.SERIF, 10, "italic")
        measure = tkfont.Font(root=c, font=label_font).measure
        leader = blend(faint, center, .45)
        for station in stations:
            c.circle(self._x_for(band, station.khz), MARKER_Y, 3.5,
                     fill=T.MARKER if power else faint, outline="", tags="dial")
        labels = self._place_labels(band, stations, lambda s: measure(s) / c.k)
        lowest: dict[float, float] = {}   # two names on one dot share one (shorter) line
        for label in labels:
            lowest[label.dot_x] = max(lowest.get(label.dot_x, 0), label.y)
        for dot_x, y in lowest.items():
            c.line(dot_x, MARKER_Y - 5, dot_x, y + LABEL_HALF_HEIGHT, fill=leader, dash=".",
                   tags="dial")
        for label in labels:
            c.text(label.x, label.y, text=label.text, anchor=label.anchor, font=label_font,
                   fill=faint, tags="dial")
        c.tag_raise("needle")

    def _place_labels(self, band, stations, width_of) -> list[Label]:
        """Give stations a label in one of the lanes above their dot.

        Per station it may use the place (city/village), a shortened place, the streek name
        or its short code. The text starts right above its dot, so the dotted line from the
        dot ends just under the first letter (only at the right edge of the glass does the
        text end above the line instead). A dotted line may not cut through a label in a
        lower lane, and labels in a lane may not touch. A small beam search goes left to
        right and keeps the arrangements that label the most dots, preferring longer names.
        Neighbouring dots with the same place share one label; two stations on exactly the
        same frequency get their names stacked above the one dot.
        """
        gx0, _, gx1, _ = GLASS
        lo, hi = gx0 + 6, gx1 - 6
        gap = 8
        # lanes ordered from the dots upwards: a label in lane i crosses lanes 0..i-1
        lanes = sorted(LABEL_LANES, reverse=True)

        items = []   # (x, [(text, width), ...]) per dot that wants its own label
        last = (None, -1e9)
        for station in stations:
            x = self._x_for(band, station.khz)
            options = label_options(station)
            if options[0] == last[0] and x - last[1] < 14:
                continue   # practically the same spot and the same place: one label is enough
            last = (options[0], x)
            items.append((x, [(t, width_of(t)) for t in options]))

        # state: (score, lane ends, lane owners, labels). A lane's end is the right edge of
        # what is in it; its owner says which dot put it there: +x for a name, -x for a
        # dotted line passing through. Names on one dot may share its line (it stops at the
        # lowest name), so a dot's own name or line never blocks its other names.
        none = (-1e9,) * len(lanes)
        beam = [(0.0, none, none, ())]
        for x, options in items:
            nxt = {}
            for score, ends, owners, labels in beam:
                choices = [(score - 0.01, ends, owners, labels)]   # a bare dot is allowed
                for rank, (text, w) in enumerate(options):
                    if x - LABEL_PAD + w <= hi:            # text starts above the line
                        start, anchor, tx = x - LABEL_PAD, "w", x - LABEL_PAD
                    else:                                  # right edge: text ends above it
                        start, anchor, tx = x + LABEL_PAD - w, "e", x + LABEL_PAD
                    for depth in range(len(lanes)):
                        if any(ends[d] + 3 > x and abs(owners[d]) != x for d in range(depth)):
                            break   # the dotted line would cut through a lower label
                        if owners[depth] == x:
                            continue   # this dot already has a name in this lane
                        if owners[depth] != -x and start < max(lo, ends[depth] + gap):
                            continue
                        if start < lo:
                            continue
                        new_ends, new_owners = list(ends), list(owners)
                        new_ends[depth], new_owners[depth] = max(start + w, x), x
                        for d in range(depth):              # the dotted line passes here
                            if abs(new_owners[d]) != x:
                                new_ends[d], new_owners[d] = max(new_ends[d], x), -x
                        gain = 100 - rank - depth * 0.05   # a label beats any nicer layout
                        choices.append((score + gain, tuple(new_ends), tuple(new_owners),
                                        labels + (Label(tx, lanes[depth], text, anchor, x),)))
                for choice in choices:
                    key = tuple(round(e) for e in choice[1]) + choice[2]
                    if key not in nxt or choice[0] > nxt[key][0]:
                        nxt[key] = choice
            beam = sorted(nxt.values(), key=lambda s: -s[0])[:BEAM_WIDTH]
        return list(beam[0][3])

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


def streek_code(name: str) -> str:
    key = name.strip().lower()
    if key in T.STREEK_CODES:
        return T.STREEK_CODES[key]
    letters = [p[0] for p in key.replace("-", " ").split() if p]
    return ("".join(letters) if len(letters) > 1 else key[:2]).upper()


PLACE_WORDS = {"nieuwe": "Nw.", "nieuw": "Nw.", "sint": "St.", "oude": "O.", "oud": "O.",
               "noord": "N.", "zuid": "Z.", "oost": "O.", "west": "W.", "groot": "Gr.",
               "klein": "Kl.", "hoog": "H.", "laag": "L."}


def short_place(name: str) -> str:
    """'Nieuwe Pekela' -> 'Nw. Pekela', 'Sint-Oedenrode' -> 'St.-Oedenrode'."""
    words = name.strip().split(" ")
    out = []
    for word in words[:-1]:
        head, dash, rest = word.partition("-")
        out.append(PLACE_WORDS.get(head.lower(), head) + dash + rest)
    last = words[-1]
    head, dash, rest = last.partition("-")
    if dash and rest:
        last = PLACE_WORDS.get(head.lower(), head) + dash + rest
    return " ".join(out + [last])


def label_options(station) -> list[str]:
    """Labels to try for a station, longest/most precise first."""
    options = []
    if is_known(station.location):
        options.append(station.location)
        short = short_place(station.location)
        if short != station.location:
            options.append(short)
    if station.region:
        options += [station.region, streek_code(station.region)]
    elif is_known(station.location):
        options.append(station.location[:3] + ".")   # no streek known: shortened place name
    return options or [station.name[:3] + "."]
