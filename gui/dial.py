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
LABEL_LANES = (162, 186)   # two rows of station labels above the dots
LABEL_INDENT = 0.5         # the text starts this far right of its dotted line
LABEL_HALF_HEIGHT = 7      # the dotted line stops this far under the middle of the text
LINE_GAP = 1               # a dotted line passing a label stops this far from its text
LABEL_GAP = 5              # space between two labels in the same row
CROSSING_COST = 0.5        # a dotted line through another label is fine, but not preferred
JOIN_COST = 1.5            # sharing a neighbour's streek label beats a cryptic code
BEAM_WIDTH = 60            # label arrangements kept while placing them left to right
RIGHT_EDGE_ZONE = 60       # this close to the end of the scale a label may hang left of its line


class Label(NamedTuple):
    x: float
    y: float
    text: str
    anchor: str        # "w": starts at x, "e": ends at x
    dot_x: float
    width: float
    also: tuple[float, ...] = ()   # neighbouring dots of the same place that share this label

    @property
    def left(self) -> float:
        return self.x if self.anchor == "w" else self.x - self.width

    @property
    def right(self) -> float:
        return self.left + self.width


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
        for dot_x, label in _line_targets(labels).items():
            for y0, y1 in _line_pieces(dot_x, label, labels):
                c.line(dot_x, y0, dot_x, y1, fill=leader, dash=".", tags="dial")
        for label in labels:
            c.text(label.x, label.y, text=label.text, anchor=label.anchor, font=label_font,
                   fill=faint, tags="dial")
        c.tag_raise("needle")

    def _place_labels(self, band, stations, width_of) -> list[Label]:
        """Give every station a label in one of the two rows above its dot.

        Per station it may use the place (city/village), a shortened place, the streek,
        its code or a cut-off place name: whatever it takes so no dot goes without one.
        The text starts just right of the dotted line from its dot. Near the right end of
        the scale (108 MHz is popular) it may end left of the line instead, and must if it
        would run off the glass. Labels in a row may not touch; a dotted line may pass
        behind a label in the lower row (it is interrupted there), but that costs a little.
        A small beam search goes left to right and keeps the arrangements that label the
        most dots, then prefer the longer names. Neighbouring dots of the same place share
        one label (each with its own line up to it); two stations on exactly the same
        frequency get their names stacked above the one dot.
        """
        gx0, _, gx1, _ = GLASS
        lo, hi = gx0 + 6, gx1 - 6
        lanes = sorted(LABEL_LANES, reverse=True)   # from the dots upwards

        items = []   # [x, [(text, width), ...], [x of dots sharing it]] per label wanted
        for station in stations:
            x = self._x_for(band, station.khz)
            options = label_options(station)
            if (items and items[-1][1][0][0] == options[0]
                    and x - max([items[-1][0], *items[-1][2]]) < 14):
                items[-1][2].append(x)   # practically the same spot and the same place
                continue
            items.append([x, [(t, width_of(t)) for t in options], []])

        # state: (score, row ends, row owners, labels): a row's end is the right edge of its
        # last label, the owner is that label's dot (names on one dot may stack freely)
        none = (-1e9,) * len(lanes)
        beam = [(0.0, none, none, ())]
        for x, options, also in items:
            nxt = {}
            for score, ends, owners, labels in beam:
                choices = [(score - 1000, ends, owners, labels)]   # bare: only if nothing fits
                texts = [t for t, _ in options]
                for i in range(max(0, len(labels) - 2), len(labels)):
                    # too crowded for its own name: join a recent label that fits it too
                    # ('Twente' for a few Twentse dots), if this dot sits right under it
                    shared = labels[i]
                    if shared.text in texts and shared.left - 1 <= x <= shared.right + 1:
                        joined = shared._replace(also=shared.also + (x, *also))
                        gain = 100 - texts.index(shared.text) - JOIN_COST
                        choices.append((score + gain, ends, owners,
                                        labels[:i] + (joined,) + labels[i + 1:]))
                for rank, (text, w) in enumerate(options):
                    right = (x + LABEL_INDENT, "w", 0.0)
                    left = (x - LABEL_INDENT - w, "e", 0.5)
                    if x + LABEL_INDENT + w > hi:          # runs off the glass: left only
                        sides = [left]
                    elif x > SCALE_X1 - RIGHT_EDGE_ZONE:   # near the edge: whatever fits
                        sides = [right, left]
                    else:
                        sides = [right]
                    for start, anchor, cost in sides:
                        if start < lo:
                            continue
                        for depth in range(len(lanes)):
                            if owners[depth] == x:
                                continue   # this dot already has a name in this row
                            if start < ends[depth] + LABEL_GAP:
                                continue
                            crossings = sum(1 for d in range(depth)
                                            if ends[d] + LINE_GAP > x and owners[d] != x)
                            new_ends, new_owners = list(ends), list(owners)
                            new_ends[depth], new_owners[depth] = start + w, x
                            gain = 100 - rank - cost - crossings * CROSSING_COST - depth * .05
                            tx = start if anchor == "w" else start + w
                            label = Label(tx, lanes[depth], text, anchor, x, w, tuple(also))
                            choices.append((score + gain, tuple(new_ends), tuple(new_owners),
                                            labels + (label,)))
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


def _line_targets(labels: list[Label]) -> dict[float, Label]:
    """Which label each dot's dotted line runs up to. A dot with names stacked above it
    gets one line all the way to the top one (hopping over the text below it); dots
    sharing a label each get a line up to it."""
    targets: dict[float, Label] = {}
    for label in labels:
        for x in (label.dot_x, *label.also):
            if x not in targets or label.y < targets[x].y:
                targets[x] = label
    return targets


def _line_pieces(x: float, target: Label, labels: list[Label]) -> list[tuple[float, float]]:
    """The dotted line from the dot at x up to just under its label, with a gap wherever
    it passes behind another label, so that text always stays readable on top."""
    top = target.y + LABEL_HALF_HEIGHT
    pieces = [(MARKER_Y - 5, top)]
    for other in labels:
        if other is target or not other.left - LINE_GAP <= x <= other.right + LINE_GAP:
            continue
        hole_lo = other.y + LABEL_HALF_HEIGHT + LINE_GAP     # (y grows downwards)
        hole_hi = other.y - LABEL_HALF_HEIGHT - LINE_GAP
        cut = []
        for y0, y1 in pieces:                                # y0 below, y1 above
            if hole_hi >= y0 or hole_lo <= y1:
                cut.append((y0, y1))
                continue
            if y0 > hole_lo:
                cut.append((y0, hole_lo))
            if hole_hi > y1:
                cut.append((hole_hi, y1))
        pieces = cut
    return [(y0, y1) for y0, y1 in pieces if y0 - y1 > 1]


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
    """Labels to try for a station, most precise first, down to a couple of letters."""
    options = []
    # "Beuningen, Overijssel" -> "Beuningen": the province is the streek's job
    place = station.location.split(",")[0].strip() if is_known(station.location) else ""
    if place:
        options += [place, short_place(place)]
    if station.region:
        options.append(station.region)
    if place:                          # 'Vriez.' says more than 'TW'
        options.append(_cut(short_place(place), 5))
    if station.region:
        options.append(streek_code(station.region))
    if place:
        options.append(_cut(short_place(place), 3))
    if not options:
        options = [_cut(station.name, 4)]
    return list(dict.fromkeys(options))   # without repeats, order kept


def _cut(name: str, letters: int) -> str:
    name = name.strip()
    return name if len(name) <= letters + 1 else name[:letters].rstrip(" -.") + "."
