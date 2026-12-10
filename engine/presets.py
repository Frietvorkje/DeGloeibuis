"""The favourite buttons 1-5: remember a station and jump back to it."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .stations import Station
from .userdata import load_json, save_json

FILE = "favorieten.json"
COUNT = 5


@dataclass
class Preset:
    band: str        # "FM" / "MG" / "KG"
    khz: int
    stream_id: str   # to find the station again if it moved to another frequency
    name: str


class Presets:
    def __init__(self) -> None:
        self._slots: dict[int, Preset] = {}
        raw = load_json(FILE, {})
        for key, value in (raw.items() if isinstance(raw, dict) else ()):
            try:
                slot = int(key)
                if 1 <= slot <= COUNT:
                    self._slots[slot] = Preset(str(value["band"]), int(value["khz"]),
                                               str(value["stream_id"]), str(value["name"]))
            except (KeyError, TypeError, ValueError):
                continue

    def get(self, slot: int) -> Preset | None:
        return self._slots.get(slot)

    def store(self, slot: int, station: Station) -> Preset:
        preset = Preset(station.band.key, station.khz, station.stream_id, station.name)
        self._slots[slot] = preset
        self._save()
        return preset

    def clear(self, slot: int) -> None:
        self._slots.pop(slot, None)
        self._save()

    def _save(self) -> None:
        save_json(FILE, {str(k): asdict(v) for k, v in sorted(self._slots.items())})

    def slot_of(self, station: Station | None) -> int | None:
        if station is None:
            return None
        for slot, preset in self._slots.items():
            if preset.stream_id == station.stream_id:
                return slot
        return None
