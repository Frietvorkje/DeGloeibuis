"""Background thread that refreshes the station list without touching the GUI or audio."""
from __future__ import annotations

import queue
import threading

from .stations import Snapshot


class StationMonitor:
    """Fetches a new Snapshot every `interval` seconds on its own thread.

    The GUI calls poll() from its own loop, so no Tk calls ever happen off the main thread.
    Events: ("busy", True) when a fetch starts, ("snapshot", Snapshot) when it ends.
    """

    def __init__(self, scraper, interval: float = 60.0) -> None:
        self._scraper = scraper
        self.interval = interval
        self._events: queue.Queue = queue.Queue()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._last: Snapshot | None = None
        self._thread = threading.Thread(target=self._run, name="zenderspeurder", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def refresh_now(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def poll(self) -> list[tuple[str, object]]:
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                return events

    def _run(self) -> None:
        while not self._stop.is_set():
            self._events.put(("busy", True))
            try:
                snapshot = self._scraper.fetch()
                self._last = snapshot
            except Exception as exc:  # network trouble: keep showing the last known list
                prev = self._last
                snapshot = Snapshot(
                    stations=prev.stations if prev else [],
                    total_listeners=prev.total_listeners if prev else None,
                    fetched_at=prev.fetched_at if prev else None,
                    error=str(exc) or exc.__class__.__name__,
                    source_counts=prev.source_counts if prev else {},
                )
            self._events.put(("snapshot", snapshot))
            self._wake.wait(self.interval)
            self._wake.clear()
