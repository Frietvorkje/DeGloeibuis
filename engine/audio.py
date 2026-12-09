"""Sound through VLC: one player for the station, one for the static loop.

All slow VLC work (stop, opening a network stream, resolving playlists) happens on a
worker thread, so neither the GUI nor the station refresh can make the sound stutter.
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time


def _point_python_vlc_at_vlc() -> None:
    """Help python-vlc find a normal VLC install on Windows."""
    if sys.platform != "win32":
        return
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                 os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        folder = os.path.join(base, "VideoLAN", "VLC")
        if os.path.isfile(os.path.join(folder, "libvlc.dll")):
            os.add_dll_directory(folder)
            os.environ.setdefault("PYTHON_VLC_LIB_PATH", os.path.join(folder, "libvlc.dll"))
            os.environ.setdefault("PYTHON_VLC_MODULE_PATH", os.path.join(folder, "plugins"))
            return


_point_python_vlc_at_vlc()
try:
    import vlc
    VLC_ERROR: str | None = None
except Exception as exc:  # ImportError, OSError (dll), ...
    vlc = None
    VLC_ERROR = f"{exc.__class__.__name__}: {exc}"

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
        self.error = VLC_ERROR
        self.available = vlc is not None
        if not self.available:
            return
        try:
            args = ["--no-video", "--quiet", "--network-caching=2500"]
            if sys.platform == "win32":
                # The default Windows output (mmdevice/WASAPI) shares ONE volume between all
                # players in the process, so muting the static would also mute the station.
                # DirectSound gives every player its own volume.
                args.append("--aout=directsound")
            self._vlc = vlc.Instance(*args)
            if self._vlc is None:
                raise RuntimeError("libvlc kon niet starten")
            self._radio = self._vlc.media_player_new()
            self._static = self._vlc.media_player_new()
            if static_wav:
                media = self._vlc.media_new_path(static_wav)
                media.add_option("input-repeat=65535")
                self._static.set_media(media)
        except Exception as exc:
            self.available = False
            self.error = f"{exc.__class__.__name__}: {exc}"
            return
        self._thread = threading.Thread(target=self._run, name="geluidsman", daemon=True)
        self._thread.start()

    # ---- called from the GUI thread; all of these return immediately ----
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
        if self.available:
            self._put(("quit",))
            self._thread.join(timeout=2.0)

    def _put(self, cmd) -> None:
        if self.available:
            self._cmds.put(cmd)

    # ---- worker thread ----
    def _run(self) -> None:
        running = True
        while running:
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
                    self._static.play() if cmd[1] else self._static.stop()
            self._apply_levels()
            self._watch_stream()
        self._radio.stop()
        self._static.stop()
        self._radio.release()
        self._static.release()

    def _set_status(self, state: str, detail: str = "") -> None:
        with self._lock:
            self._status = (state, detail, self._key)

    def _apply_levels(self) -> None:
        with self._lock:
            volume, radio_gain, static_gain = self._levels
        self._radio.audio_set_volume(int(round(volume * radio_gain)))
        self._static.audio_set_volume(int(round(volume * static_gain)))

    def _do_tune(self, key: str | None, url: str | None, force: bool = False) -> None:
        if not force and key == self._key and self._status[0] in ("connecting", "playing"):
            return
        if key != self._key:
            self._attempts = 0
        self._radio.stop()
        self._key, self._url = key, url
        if key is None:
            self._set_status("idle")
            return
        self._set_status("connecting")
        try:
            stream_url = self._resolver.resolve(url)
        except Exception as exc:
            self._set_status("error", f"afspeellijst onbereikbaar ({exc.__class__.__name__})")
            self._retry_at = time.monotonic() + RETRY_DELAY
            return
        self._radio.set_media(self._vlc.media_new(stream_url))
        self._radio.audio_set_volume(0)   # stay quiet until _apply_levels sets the real volume
        self._radio.play()
        self._started_at = time.monotonic()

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
        state = self._radio.get_state()
        if state == vlc.State.Playing:
            if self._status[0] != "playing":
                self._attempts = 0
                self._set_status("playing")
        elif state == vlc.State.Error or (
            state in (vlc.State.Ended, vlc.State.Stopped) and now - self._started_at > START_GRACE
        ):
            self._set_status("error", "stream valt weg")
            self._retry_at = now + RETRY_DELAY
        elif self._status[0] != "connecting" and state in (vlc.State.Opening, vlc.State.Buffering):
            self._set_status("connecting")
