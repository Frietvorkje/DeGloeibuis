"""Which song is playing? Records a few seconds of the station and asks Shazam.

Uses shazamio, which talks to Shazam's own (unofficial) recognition service: free and
without a key, but it may stop working if Shazam changes things. Everything happens on
a worker thread with its own small recording connection, so the sound never notices.

Rhythm: right away when switched on or on a new station, then every 30 s after a hit
(so a new song shows up within half a minute), 20 / 25 / 30 s after a miss, and a long
pause if Shazam says we're asking too often.
"""
from __future__ import annotations

import asyncio
import queue
import threading
import time
from dataclasses import dataclass

import requests

CLIP_SECONDS = 6
HIT_DELAY = 30.0
MISS_DELAYS = (20.0, 25.0, 30.0)
THROTTLED_DELAY = 300.0
RECOGNIZE_TIMEOUT = 20.0


@dataclass(frozen=True)
class Song:
    artist: str
    title: str


@dataclass(frozen=True)
class Target:
    key: str        # station key, so late answers for a previous station are ignored
    url: str
    kbps: int


class SongRecognizer:
    def __init__(self, resolver, user_agent: str = "") -> None:
        self._resolver = resolver
        self._headers = {"User-Agent": user_agent} if user_agent else {}
        self._lock = threading.Lock()
        self._target: Target | None = None
        self._events: queue.Queue = queue.Queue()
        self._wake = threading.Event()
        self._closing = threading.Event()
        self.error: str | None = None
        try:
            import shazamio  # noqa: F401  (checked here so the GUI knows up front)
            self.available = True
        except Exception as exc:
            self.available = False
            self.error = f"{exc.__class__.__name__}: {exc}"
            return
        self._thread = threading.Thread(target=self._run, name="song-recognizer", daemon=True)
        self._thread.start()

    # ---- called from the GUI thread ----
    def follow(self, target: Target | None) -> None:
        """Listen to this station (None: stop listening). Cheap to call every poll."""
        with self._lock:
            if target == self._target:
                return
            self._target = target
        self._wake.set()

    def poll(self) -> list[tuple]:
        """('listening', key) | ('song', key, Song) | ('unknown', key)"""
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                return events

    def shutdown(self) -> None:
        self._closing.set()
        self._wake.set()

    # ---- worker thread ----
    def _run(self) -> None:
        from aiohttp_retry import ExponentialRetry
        from shazamio import HTTPClient, Shazam

        loop = asyncio.new_event_loop()
        # no automatic retries: a slow answer is worse than trying again next round
        http = HTTPClient(retry_options=ExponentialRetry(attempts=1))
        shazam = Shazam(http_client=http)
        current: Target | None = None
        next_at, misses = 0.0, 0
        try:
            while not self._closing.is_set():
                self._wake.wait(timeout=0.5)
                self._wake.clear()
                with self._lock:
                    target = self._target
                if target != current:
                    current, next_at, misses = target, 0.0, 0
                if current is None or time.monotonic() < next_at:
                    continue

                self._events.put(("listening", current.key))
                song, delay = None, None
                try:
                    clip = self._record(current)
                    result = loop.run_until_complete(
                        asyncio.wait_for(shazam.recognize(clip), RECOGNIZE_TIMEOUT))
                    track = result.get("track") or {}
                    if track.get("title"):
                        song = Song(track.get("subtitle", "").strip(), track["title"].strip())
                except Exception as exc:
                    if "429" in str(exc):   # too many requests: give Shazam a break
                        delay = THROTTLED_DELAY
                with self._lock:
                    if self._target != current:
                        continue   # tuned away meanwhile: this answer is old news
                if song:
                    misses = 0
                    self._events.put(("song", current.key, song))
                else:
                    misses += 1
                    self._events.put(("unknown", current.key))
                if delay is None:
                    delay = HIT_DELAY if song else MISS_DELAYS[min(misses, len(MISS_DELAYS)) - 1]
                next_at = time.monotonic() + delay
        finally:
            try:
                loop.run_until_complete(http.close())
            except Exception:
                pass
            loop.close()

    def _record(self, target: Target) -> bytes:
        """A few seconds of the stream. Servers send a buffer burst first, so it's quick."""
        url = self._resolver.resolve(target.url)
        want = int((target.kbps or 128) * 1000 / 8 * CLIP_SECONDS)
        deadline = time.monotonic() + CLIP_SECONDS + 6
        clip = bytearray()
        with requests.get(url, headers=self._headers, stream=True, timeout=8) as r:
            r.raise_for_status()
            for chunk in r.iter_content(8192):
                clip += chunk
                if len(clip) >= want or time.monotonic() > deadline or self._closing.is_set():
                    break
        return bytes(clip)
