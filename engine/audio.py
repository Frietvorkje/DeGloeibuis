"""Sound without VLC: one player for the station, one for the static loop.

Windows uses its built-in media player (WinRT), Linux uses GStreamer; see audio_players.py.
All slow work (stop, opening a network stream, resolving playlists) happens on a worker
thread, so neither the GUI nor the station refresh can make the sound stutter.
"""
from __future__ import annotations

import queue
import threading
import time

from .audio_players import create_player, file_uri

RETRY_DELAY = 4.0
MAX_RETRIES = 3
START_GRACE = 6.0   # seconds a fresh stream may sit in 'Stopped' before we call it dead


class AudioEngine:
    def __init__(self, resolver, static_wav: str | None = None) -> None:
        self._resolver = resolver
        self._cmds: queue.Queue = queue.Queue()
        self._lock = threading.Lock()
        self._levels = (0.0, 0.0, 0.0)       # volume 0-100, radio gain 0-1, static gain 0-1
        self._status = ("idle", "", None)    # (state, detail, station key)
        self._key: str | None = None
        self._url: str | None = None
        self._attempts = 0
        self._retry_at = 0.0
        self._started_at = 0.0
        self.error: str | None = None
        self.available = False
        self._static_url = file_uri(static_wav) if static_wav else None
        self._ready = threading.Event()
        self._closing = threading.Event()
        self._thread = threading.Thread(target=self._run, name="audio-worker", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=10):
            self.error = "Audio initialization timed out"
            self._closing.set()

    def tune(self, key: str, url: str) -> None:
        """url may be a playlist (.pls etc.) or a direct stream; the resolver sorts it out."""
        self._put(("tune", key, url))

    def silence(self) -> None:
        self._put(("tune", None, None))

    def set_static(self, on: bool) -> None:
        self._put(("static", on))

    def set_levels(self, volume: float, radio_gain: float, static_gain: float) -> None:
        levels = (round(volume, 1), round(radio_gain, 3), round(static_gain, 3))
        with self._lock:
            if levels == self._levels:
                return
            self._levels = levels
        self._put(("levels",))

    def status(self) -> tuple[str, str, str | None]:
        with self._lock:
            return self._status

    def shutdown(self) -> None:
        self._closing.set()
        self._cmds.put(("quit",))
        self._thread.join(timeout=2.0)

    def _put(self, cmd) -> None:
        if self.available:
            self._cmds.put(cmd)

    def _run(self) -> None:
        players = []
        try:
            self._radio = create_player()
            players.append(self._radio)
            self._static = create_player(loop=True)
            players.append(self._static)
            self.available = not self._closing.is_set()
        except Exception as exc:
            self.error = f"{exc.__class__.__name__}: {exc}"
        finally:
            self._ready.set()
        try:
            if self.available:
                self._work()
        except Exception as exc:
            self.error = f"{exc.__class__.__name__}: {exc}"
            self.available = False
            self._set_status("error", self.error)
        finally:
            for player in reversed(players):
                try:
                    player.close()
                except Exception:
                    pass

    def _work(self) -> None:
        running = True
        while running and not self._closing.is_set():
            try:
                cmds = [self._cmds.get(timeout=0.1)]
            except queue.Empty:
                cmds = []
            while True:
                try:
                    cmds.append(self._cmds.get_nowait())
                except queue.Empty:
                    break
            # Only the newest tune request matters when several piled up during a drag.
            last_tune = max((i for i, c in enumerate(cmds) if c[0] == "tune"), default=-1)
            for i, cmd in enumerate(cmds):
                if cmd[0] == "quit":
                    running = False
                    break
                if cmd[0] == "tune" and i == last_tune:
                    self._do_tune(cmd[1], cmd[2])
                elif cmd[0] == "static":
                    if cmd[1] and self._static_url:
                        self._static.play(self._static_url)
                    else:
                        self._static.stop()
            if not running or self._closing.is_set():
                break
            self._apply_levels()
            self._watch_stream()
            self._static.state()  # drain events and loop the Linux static WAV

    def _set_status(self, state: str, detail: str = "") -> None:
        with self._lock:
            self._status = (state, detail, self._key)

    def _apply_levels(self) -> None:
        with self._lock:
            volume, radio_gain, static_gain = self._levels
        self._radio.set_volume(volume * radio_gain / 100)
        self._static.set_volume(volume * static_gain / 100)

    def _do_tune(self, key: str | None, url: str | None, force: bool = False) -> None:
        if not force and key == self._key and self._status[0] in ("connecting", "playing"):
            return
        if key != self._key:
            self._attempts = 0
        self._radio.stop()
        self._key, self._url = key, url
        self._started_at = time.monotonic()
        if key is None:
            self._set_status("idle")
            return
        self._set_status("connecting")
        try:
            stream_url = self._resolver.resolve(url)
            if self._closing.is_set():
                return
            self._radio.set_volume(0)
            self._radio.play(stream_url)
            self._started_at = time.monotonic()
        except Exception as exc:
            self._set_status("error", f"Failed to open stream ({exc})")
            self._retry_at = time.monotonic() + RETRY_DELAY

    def _watch_stream(self) -> None:
        if self._key is None:
            return
        now = time.monotonic()
        if self._status[0] == "error":
            if self._attempts < MAX_RETRIES and now >= self._retry_at:
                self._attempts += 1
                self._resolver.forget(self._url)
                self._do_tune(self._key, self._url, force=True)
            return
        state, detail = self._radio.state()
        if state == "playing":
            if self._status[0] != "playing":
                self._attempts = 0
                self._set_status("playing")
        elif state == "error" or (
            state == "stopped" and now - self._started_at > START_GRACE
        ):
            self._set_status("error", detail or "Stream disconnected")
            self._retry_at = now + RETRY_DELAY
        elif self._status[0] != "connecting" and state == "connecting":
            self._set_status("connecting")
