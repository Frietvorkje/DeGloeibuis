"""Platform audio players. Imported lazily so Linux never loads Windows modules."""
from __future__ import annotations

from pathlib import Path
import queue
import sys


class WindowsPlayer:
    def __init__(self, loop: bool = False) -> None:
        from winrt.windows.foundation import Uri
        from winrt.windows.media.core import MediaSource
        from winrt.windows.media.playback import MediaPlayer, MediaPlaybackState

        self._uri = Uri
        self._source_type = MediaSource
        self._states = MediaPlaybackState
        self._source = None
        self._failure: queue.SimpleQueue[str] = queue.SimpleQueue()
        self._player = MediaPlayer()
        self._player.auto_play = False
        self._player.is_looping_enabled = loop
        self._player.command_manager.is_enabled = False
        # MediaControls owns the single visible keyboard/lock-screen session.
        self._player.system_media_transport_controls.is_enabled = False
        self._token = self._player.add_media_failed(self._on_failure)
        self.set_volume(0)

    def _on_failure(self, _sender, args) -> None:
        self._failure.put(args.error_message or "Windows could not play this stream")

    def play(self, url: str) -> None:
        self.stop()
        self._source = self._source_type.create_from_uri(self._uri(url))
        self._player.source = self._source
        self._player.play()

    def stop(self) -> None:
        self._player.pause()
        self._player.source = None
        if self._source is not None:
            self._source.close()
            self._source = None
        while not self._failure.empty():
            self._failure.get_nowait()

    def set_volume(self, value: float) -> None:
        self._player.volume = max(0.0, min(1.0, value))

    def state(self) -> tuple[str, str]:
        try:
            return "error", self._failure.get_nowait()
        except queue.Empty:
            pass
        state = self._player.playback_session.playback_state
        if state == self._states.PLAYING:
            return "playing", ""
        if state in (self._states.OPENING, self._states.BUFFERING):
            return "connecting", ""
        return "stopped", ""

    def close(self) -> None:
        self.stop()
        self._player.remove_media_failed(self._token)
        self._player.close()


class LinuxPlayer:
    def __init__(self, loop: bool = False) -> None:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        Gst.init(None)
        self._gst = Gst
        self._loop = loop
        self._url = None
        self._error = ""
        self._buffering = False
        self._player = Gst.ElementFactory.make("playbin", None)
        if self._player is None:
            raise RuntimeError("GStreamer playbin is missing; install gstreamer1.0-plugins-base")
        self._player.set_property("flags", 2)  # audio only; never open a video window
        self._bus = self._player.get_bus()
        self.set_volume(0)

    def play(self, url: str) -> None:
        self.stop()
        self._url = url
        self._player.set_property("uri", url)
        self._set_state(self._gst.State.PLAYING)

    def _set_state(self, state) -> None:
        if self._player.set_state(state) == self._gst.StateChangeReturn.FAILURE:
            raise RuntimeError("GStreamer could not start the audio output or stream")

    def stop(self) -> None:
        self._player.set_state(self._gst.State.NULL)
        self._bus.set_flushing(True)
        self._bus.set_flushing(False)
        self._url = None
        self._error = ""
        self._buffering = False

    def set_volume(self, value: float) -> None:
        self._player.set_property("volume", max(0.0, min(1.0, value)))

    def state(self) -> tuple[str, str]:
        Gst = self._gst
        while (msg := self._bus.pop()) is not None:
            if msg.type == Gst.MessageType.ERROR:
                error, _debug = msg.parse_error()
                self._error = error.message
            elif msg.type == Gst.MessageType.EOS:
                if self._loop and self._url:
                    # The static WAV is local and seekable.
                    if not self._player.seek_simple(Gst.Format.TIME, Gst.SeekFlags.FLUSH, 0):
                        self._error = "Could not restart the static loop"
                else:
                    self._error = "Stream ended"
            elif msg.type == Gst.MessageType.BUFFERING:
                self._buffering = msg.parse_buffering() < 100
                self._set_state(Gst.State.PAUSED if self._buffering else Gst.State.PLAYING)
            elif msg.type == Gst.MessageType.CLOCK_LOST:
                self._set_state(Gst.State.PAUSED)
                self._set_state(Gst.State.PLAYING)
        if self._error:
            return "error", self._error
        _, state, _pending = self._player.get_state(0)
        if state == Gst.State.PLAYING and not self._buffering:
            return "playing", ""
        if self._url:
            return "connecting", ""
        return "stopped", ""

    def close(self) -> None:
        self.stop()


def create_player(loop: bool = False):
    if sys.platform == "win32":
        return WindowsPlayer(loop)
    if sys.platform.startswith("linux"):
        return LinuxPlayer(loop)
    raise RuntimeError("Audio playback is supported on Windows and Linux")


def file_uri(path: str) -> str:
    return Path(path).resolve().as_uri()
