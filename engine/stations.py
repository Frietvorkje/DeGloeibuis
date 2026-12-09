"""Data model: wave bands, stations and the snapshots the monitor produces."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Band:
    """A wave band on the radio. All frequencies are integers in kHz."""

    key: str      # short label on the piano key ("FM", "MG", "KG")
    name: str     # long Dutch name shown on the dial
    unit: str     # "MHz" or "kHz", how frequencies are written for this band
    lo: int
    hi: int
    step: int     # tuning resolution
    major: int    # numbered tick spacing on the dial
    minor: int    # small tick spacing on the dial

    @property
    def span(self) -> int:
        return self.hi - self.lo

    def clamp(self, khz: float) -> float:
        return min(max(khz, self.lo), self.hi)

    def snap(self, khz: float) -> int:
        steps = round((self.clamp(khz) - self.lo) / self.step)
        return min(self.lo + steps * self.step, self.hi)

    def contains(self, khz: float) -> bool:
        return self.lo - self.step <= khz <= self.hi + self.step

    def format(self, khz: float) -> str:
        if self.unit == "MHz":
            decimals = 1 if self.step % 100 == 0 else 3
            return f"{khz / 1000:.{decimals}f} MHz"
        return f"{round(khz)} kHz"

    def scale_label(self, khz: int) -> str:
        if self.unit == "MHz":
            value = khz / 1000
            return f"{value:g}" if self.major % 1000 == 0 else f"{value:.1f}"
        return str(khz)


BANDS: tuple[Band, ...] = (
    Band("FM", "Ultrakorte golf", "MHz", 87_500, 108_000, 100, 2_000, 500),
    # 1611-1710 kHz is the classic Dutch MW pirate playground, so the band runs a bit past 1611.
    Band("MG", "Middengolf", "kHz", 522, 1_710, 9, 200, 50),
    Band("KG", "Korte golf 48 m", "MHz", 5_800, 7_600, 5, 200, 50),
)


def band_by_key(key: str) -> Band:
    for band in BANDS:
        if band.key == key:
            return band
    raise KeyError(key)


def band_for(khz: int | None) -> Band | None:
    if khz is None:
        return None
    for band in BANDS:
        if band.contains(khz):
            return band
    return None


_FREQ_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mhz|khz|mc|kc)?", re.IGNORECASE)


def parse_frequency(text: str) -> int | None:
    """'98.70 MHz' -> 98700, '819 kHz' -> 819. Returns kHz or None."""
    match = _FREQ_RE.search(text or "")
    if not match:
        return None
    value = float(match.group(1).replace(",", "."))
    unit = (match.group(2) or "").lower()
    if unit in ("mhz", "mc"):
        khz = value * 1000
    elif unit in ("khz", "kc"):
        khz = value
    else:  # no unit written: guess from the size of the number
        khz = value * 1000 if value < 300 else value
    return int(round(khz))


def phone_key(raw: str) -> str:
    """'+31646460269' and '06 46 46 02 69' both become '0646460269' (for matching)."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0031"):
        digits = "0" + digits[4:]
    elif digits.startswith("31") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def format_phone(raw: str) -> str:
    """Write mobile numbers the Dutch way: '+31646460269' -> '06 46 46 02 69'."""
    digits = phone_key(raw)
    if len(digits) == 10 and digits.startswith("06"):
        return "06 " + " ".join(digits[i:i + 2] for i in range(2, 10, 2))
    return (raw or "").strip()


def is_known(text: str) -> bool:
    return bool(text) and text.strip().lower() not in ("verborgen", "onbekend", "?", "-")


@dataclass
class Station:
    stream_id: str        # stable key: "achterhoek1" (geheimezender) or "pfm-acu68d" (piraten.fm)
    label: str            # the site's own name for the stream, e.g. "Achterhoek1"
    region: str
    name: str             # "De Vrolijke Bouwvakker"
    frequency_text: str   # "98.70 MHz" exactly as published
    khz: int | None
    phone: str
    listeners: int
    streamer: str
    location: str
    url: str              # playlist (.pls) or direct stream URL; the resolver handles both
    codec: str = ""       # "MP3" / "AAC"
    kbps: int = 0
    source: str = ""      # site the audio comes from: "Geheimezender" or "Piraten.FM"
    also_on: tuple[str, ...] = ()   # other sites that carry the same station

    @property
    def band(self) -> Band | None:
        return band_for(self.khz)

    @property
    def quality(self) -> float:
        """Rough sound-quality score: AAC sounds about as good as MP3 at ~1.4x the bitrate."""
        return self.kbps * (1.4 if self.codec.upper().startswith("AAC") else 1.0)


@dataclass
class Snapshot:
    stations: list[Station]
    total_listeners: int | None
    fetched_at: datetime | None   # time of the last *successful* fetch
    error: str | None = None
    source_counts: dict[str, int] = field(default_factory=dict)
