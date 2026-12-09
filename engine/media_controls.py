"""Windows media controls: the overlay on the lock screen and volume flyout, plus the
play/pause/next/previous keys on your keyboard (like Spotify or a browser has).

Uses Windows' System Media Transport Controls (SMTC). A desktop app gets them through a
WinRT MediaPlayer whose built-in command handling is switched off, so the buttons only
raise events for us. Button presses arrive on a Windows thread; they're queued, and the
GUI picks them up with poll() on its own thread.
"""
from __future__ import annotations

import asyncio
import queue
import sys


class MediaControls:
    def __init__(self, artwork_path: str | None = None) -> None:
        self.available = False
        self.error: str | None = None
        self._events: queue.Queue[str] = queue.Queue()
        self._shown: tuple | None = None
        if sys.platform != "win32":
            self.error = "alleen beschikbaar op Windows"
            return
        try:
            from winrt.windows.media import (MediaPlaybackStatus, MediaPlaybackType,
                                             SystemMediaTransportControlsButton as Button)
            from winrt.windows.media.playback import MediaPlayer

            self._status = MediaPlaybackStatus
            self._buttons = {Button.PLAY: "play", Button.PAUSE: "pause",
                             Button.NEXT: "next", Button.PREVIOUS: "previous"}
            self._player = MediaPlayer()
            self._player.command_manager.is_enabled = False   # we handle the buttons ourselves
            smtc = self._smtc = self._player.system_media_transport_controls
            smtc.is_enabled = True
            smtc.is_play_enabled = smtc.is_pause_enabled = True
            smtc.is_next_enabled = smtc.is_previous_enabled = True
            self._token = smtc.add_button_pressed(self._on_button)
            smtc.display_updater.type = MediaPlaybackType.MUSIC
        except Exception as exc:   # winrt packages missing, old Windows, ...
            self.error = f"{exc.__class__.__name__}: {exc}"
            return
        self.available = True
        if artwork_path:
            self._set_artwork(artwork_path)

    def _set_artwork(self, path: str) -> None:
        try:
            from winrt.windows.storage import StorageFile
            from winrt.windows.storage.streams import RandomAccessStreamReference

            async def load():
                return await StorageFile.get_file_from_path_async(path)

            file = asyncio.run(load())
            self._smtc.display_updater.thumbnail = RandomAccessStreamReference.create_from_file(file)
        except Exception:
            pass   # artwork is a nicety; the controls work without it

    def _on_button(self, _sender, args) -> None:   # runs on a Windows thread
        name = self._buttons.get(args.button)
        if name:
            self._events.put(name)

    # ---- called from the GUI thread ----
    @property
    def shown(self) -> tuple | None:
        """(title, artist, album, playing) currently on the overlay, or None."""
        return self._shown

    def poll(self) -> list[str]:
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except queue.Empty:
                return events

    def show(self, title: str, artist: str, album: str, playing: bool) -> None:
        """Update what the overlay shows; cheap to call often (only real changes go out)."""
        state = (title, artist, album, playing)
        if not self.available or state == self._shown:
            return
        self._shown = state
        try:
            updater = self._smtc.display_updater
            props = updater.music_properties
            props.title, props.artist, props.album_title = title, artist, album
            updater.update()
            self._smtc.playback_status = self._status.PLAYING if playing else self._status.PAUSED
        except Exception:
            pass

    def close(self) -> None:
        if not self.available:
            return
        try:
            self._smtc.remove_button_pressed(self._token)
            self._smtc.display_updater.clear_all()
            self._smtc.is_enabled = False
            self._player.close()
        except Exception:
            pass
        self.available = False
