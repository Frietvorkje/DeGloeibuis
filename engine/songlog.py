"""The song log: every song the ♪ key recognised in the last 24 hours, with when and where."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from .userdata import load_json, save_json

FILE = "logboek.json"
KEEP = timedelta(hours=24)                 # older songs are dropped: you won't remember them
MAX_ENTRIES = 1000
SAME_SONG_WINDOW = timedelta(minutes=20)   # a song is recognised several times while it plays


@dataclass
class LoggedSong:
    when: str        # ISO time, local
    artist: str
    title: str
    station: str
    frequency: str

    @property
    def time(self) -> datetime:
        return datetime.fromisoformat(self.when)

    @property
    def text(self) -> str:
        return f"{self.artist} – {self.title}" if self.artist else self.title


class SongLog:
    def __init__(self) -> None:
        raw = load_json(FILE, [])
        self.entries: list[LoggedSong] = []
        for item in raw if isinstance(raw, list) else ():
            try:
                entry = LoggedSong(**{k: str(item[k]) for k in LoggedSong.__dataclass_fields__})
                entry.time   # skip entries with a broken date
                self.entries.append(entry)
            except (KeyError, TypeError, ValueError):
                continue
        self.prune()

    def prune(self, now: datetime | None = None) -> bool:
        """Forget songs older than 24 hours. True if anything was dropped."""
        cutoff = (now or datetime.now()) - KEEP
        kept = [e for e in self.entries if e.time >= cutoff]
        dropped = len(kept) != len(self.entries)
        self.entries = kept
        return dropped

    def add(self, artist: str, title: str, station: str, frequency: str,
            now: datetime | None = None) -> bool:
        """Log a song; returns False if it's the same song still playing on the same station."""
        now = now or datetime.now()
        self.prune(now)
        for entry in reversed(self.entries[-10:]):
            if (entry.station == station and entry.artist == artist and entry.title == title
                    and now - entry.time < SAME_SONG_WINDOW):
                return False
        self.entries.append(LoggedSong(now.isoformat(timespec="seconds"), artist, title,
                                       station, frequency))
        del self.entries[:-MAX_ENTRIES]
        save_json(FILE, [asdict(e) for e in self.entries])
        return True

    def clear(self) -> None:
        self.entries = []
        save_json(FILE, [])
