"""Tuning logic: where the needle is, and which station (if any) it picks up."""
from __future__ import annotations

from .stations import BANDS, Band, Station, band_by_key

START_POSITIONS = {"FM": 87_500, "MG": 522, "KG": 5_800}


class Tuner:
    # A station is heard while the needle is within this many band steps of it.
    CAPTURE_STEPS = 0.6

    def __init__(self, band_key: str = "FM") -> None:
        self._positions = {b.key: float(START_POSITIONS.get(b.key, b.lo)) for b in BANDS}
        self.band: Band = band_by_key(band_key)
        self.stations: list[Station] = []

    # ---- needle position (continuous, in kHz) ----
    @property
    def position(self) -> float:
        return self._positions[self.band.key]

    def set_position(self, khz: float) -> None:
        self._positions[self.band.key] = self.band.clamp(khz)

    @property
    def snapped(self) -> int:
        return self.band.snap(self.position)

    @property
    def fraction(self) -> float:
        return (self.position - self.band.lo) / self.band.span

    def set_fraction(self, fraction: float) -> None:
        self.set_position(self.band.lo + max(0.0, min(1.0, fraction)) * self.band.span)

    def nudge(self, steps: int) -> None:
        self.set_position(self.band.snap(self.position) + steps * self.band.step)

    def settle(self) -> None:
        """Let go of the knob: lock onto a nearby station, or onto the step grid."""
        candidates = self.candidates()
        if candidates:
            self.set_position(candidates[0][0].khz)
        else:
            self.set_position(self.snapped)

    def set_band(self, key: str) -> None:
        self.band = band_by_key(key)

    # ---- stations ----
    def set_stations(self, stations: list[Station]) -> None:
        self.stations = list(stations)

    def stations_in_band(self, band: Band | None = None) -> list[Station]:
        band = band or self.band
        return sorted((s for s in self.stations if s.band is band), key=lambda s: s.khz)

    @property
    def capture(self) -> float:
        return self.band.step * self.CAPTURE_STEPS

    def candidates(self, position: float | None = None) -> list[tuple[Station, float]]:
        """Stations in range of the needle as (station, strength 0..1), strongest first."""
        pos = self.position if position is None else position
        found = []
        for station in self.stations_in_band():
            diff = abs(station.khz - pos)
            if diff <= self.capture:
                found.append((station, 1.0 - diff / self.capture))
        found.sort(key=lambda item: (-round(item[1], 2), -item[0].listeners))
        return found

    def seek_target(self, direction: int) -> float | None:
        """Frequency of the next station up (+1) or down (-1), wrapping around the band."""
        stations = self.stations_in_band()
        if not stations:
            return None
        pos = self.position
        ahead = [s.khz for s in stations if (s.khz - pos) * direction > self.capture]
        if ahead:
            return min(ahead, key=lambda khz: abs(khz - pos))
        return (stations[0] if direction > 0 else stations[-1]).khz
