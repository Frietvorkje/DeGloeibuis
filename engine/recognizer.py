"""Which song is playing? Records a few seconds of the station and asks Shazam.

Uses shazamio, which talks to Shazam's own (unofficial) recognition service: free and
without a key, but it may stop working if Shazam changes things. Everything happens on
a worker thread with its own small recording connection, so the sound never notices.

Rhythm: right away when switched on or on a new station, then every 30 s after a hit
(so a new song shows up within half a minute), 20 / 25 / 30 s after a miss, and a long
pause if Shazam says we're asking too often.

Every question gets its own fresh event loop and Shazam connection. shazamio (0.9+)
keeps one pooled HTTPS connection alive, but between two questions our loop stands
still for half a minute, so that connection quietly goes stale on Shazam's side; reusing
it made every question after the first one fail (only the first song was ever found).
"""
from __future__ import annotations

import asyncio
import queue
import threading
import time
from dataclasses import dataclass

import requests

CLIP_SECONDS = 12       # Shazam's own apps send a 12 s window; shazamio expects the same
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
        self.last_error: str | None = None   # why the last question failed (for debugging)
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
        current: Target | None = None
        next_at, misses = 0.0, 0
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
                if self._closing.is_set():
                    break
                # a brand-new loop + connection per question: nothing stale carried over
                song = asyncio.run(self._ask_shazam(clip))
                self.last_error = None
            except Exception as exc:
                self.last_error = f"{exc.__class__.__name__}: {exc}"
                if "429" in str(exc) or "RateLimited" in exc.__class__.__name__:
                    delay = THROTTLED_DELAY   # too many requests: give Shazam a break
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

    @staticmethod
    async def _ask_shazam(clip: bytes) -> Song | None:
        from aiohttp_retry import ExponentialRetry
        from shazamio import HTTPClient, Shazam

        # no automatic retries: a slow answer is worse than trying again next round
        http = HTTPClient(retry_options=ExponentialRetry(attempts=1))
        try:
            shazam = Shazam(http_client=http)
            result = await asyncio.wait_for(shazam.recognize(clip), RECOGNIZE_TIMEOUT)
        finally:
            close = getattr(http, "close", None)   # older shazamio has nothing to close
            if close is not None:
                try:
                    await close()
                except Exception:
                    pass
        return _song_from(result)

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


def _song_from(result) -> Song | None:
    """shazamio 0.9 answers with a dict; newer versions with an object. Accept both."""
    track = result.get("track") if isinstance(result, dict) else getattr(result, "track", None)
    if not track:
        return None
    if isinstance(track, dict):
        title, artist = track.get("title"), track.get("subtitle")
    else:
        title, artist = getattr(track, "title", None), getattr(track, "subtitle", None)
    if not title:
        return None
    return Song((artist or "").strip(), title.strip())
