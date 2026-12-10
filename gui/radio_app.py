"""The radio window: draws the set and turns knob/key/mouse input into tuning."""
from __future__ import annotations

import ctypes
import sys
import time
import tkinter as tk
from tkinter import messagebox

from engine.presets import COUNT as PRESET_COUNT, Presets
from engine.recognizer import Target
from engine.songlog import SongLog
from engine.userdata import load_json, save_json
from engine.stations import band_by_key, is_known

from . import theme as T
from . import window_chrome as chrome
from .cabinet import draw_cabinet
from .canvas import ScaledCanvas
from .card import StationCard
from .dial import Dial
from .paper_menu import PaperMenu
from .songlog_window import SongLogWindow, song_menu
from .widgets import Knob, Lamp, MagicEye, PianoKeys, PresetButtons

BASE_W, BASE_H = 980, 640
KEY_LABELS = ("UIT", "FM", "MG", "KG", "◀ ZOEK", "ZOEK ▶", "WISSEL", "♪")
KEY_OFF, KEY_SEEK_DOWN, KEY_SEEK_UP, KEY_SWITCH, KEY_MUSIC = 0, 4, 5, 6, 7
BAND_KEY = {"FM": 1, "MG": 2, "KG": 3}
LATCHING = {KEY_OFF, *BAND_KEY.values(), KEY_MUSIC}
SONG_KEEP_SECONDS = 75     # a missed recognition doesn't wipe a song found this recently
STEPS_PER_TURN = 25        # one full turn of the tuning knob = 25 band steps (2.5 MHz on FM)
TUNE_DELAY_MS = 300        # needle must rest on a station this long before we connect
POLL_MS = 120
SEEK_FRAME_MS = 16
PRESET_HOLD_MS = 700      # hold a preset button this long to store the station
STATE_FILE = "laatst.json"   # band, frequency, station and volume from last time
FLASH_MS = 3000           # how long a short message stays in the status line


def _enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


class RadioApp:
    def __init__(self, tuner, monitor, audio, media=None, icon: str | None = None,
                 recognizer=None, presets=None, songlog=None) -> None:
        self.tuner, self.monitor, self.audio = tuner, monitor, audio
        self.media = media   # optional Windows media controls (lock screen + media keys)
        self.recognizer = recognizer   # optional: which song is playing (the ♪ key)
        self.presets = presets if presets is not None else Presets()
        self.songlog = songlog if songlog is not None else SongLog()
        self.icon = icon

        _enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.title(T.WINDOW_TITLE)
        if icon:
            try:
                self.root.iconbitmap(default=icon)   # window, taskbar and dialogs
            except tk.TclError:
                pass
        self.root.configure(bg=chrome.TRANSPARENT)
        self.root.resizable(False, False)
        self.c = ScaledCanvas(self.root, BASE_W, BASE_H, self._pick_scale(), bg=chrome.TRANSPARENT)
        self.c.pack()
        chrome.center_on_screen(self.root, int(self.c["width"]), int(self.c["height"]))
        chrome.make_borderless(self.root)   # the radio itself is the window

        self.power = True
        self.volume = 50.0
        self.choice = 0                  # which station when several share one frequency
        self.current = None              # station the needle is on
        self.strength = 0.0
        self.candidate_count = 0
        self.target_key = None           # station we told (or will tell) the audio engine to play
        self.snapshot = None
        self.fetching = False
        self._tune_job = None
        self._seek_job = None
        self._drag = None
        self._drag_angle = 0.0
        self._cursor = ""
        self._last_audio_status = None
        self._move_offset = (0, 0)
        self._closed = False
        self.music_on = False            # ♪ key: recognise the songs on the station
        self.song = None                 # (station key, Song, time found) of the last hit
        self.song_state = ""             # "listening" / "song" / "unknown" for the current station
        self._song_station = None        # station song_state belongs to
        self._log_window = None          # the song log, when it's open
        self._preset_pressed = None
        self._preset_hold = None         # timer that stores a preset when the button is held
        self._hover_preset = None
        self._song_hover = False
        self._resume_at = None             # band + needle position restored at start
        self._flash_until = 0.0          # a short message is in the status line until then

        draw_cabinet(self.c)
        self.btn_minimize = chrome.WindowButton(self.c, 872, 62, "–", T.BRASS_LIGHT, T.INK)
        self.btn_close = chrome.WindowButton(self.c, 904, 62, "✕", T.STAMP_RED, "#fff3e0")
        self.dial = Dial(self.c)
        self.eye = MagicEye(self.c, 432, 376, 30)
        self.card = StationCard(self.c)
        self.preset_buttons = PresetButtons(self.c, 502, 456, PRESET_COUNT, 27, 9, "FAVORIETEN")
        self.volume_knob = Knob(self.c, 128, 510, 46, "VOLUME", marks=tuple(-135 + 27 * i for i in range(11)))
        self.tune_knob = Knob(self.c, 856, 510, 52, "AFSTEMMING")
        self.keys = PianoKeys(self.c, 232, 480, 53, 66, 4, KEY_LABELS, font_px=10.5)
        self.power_lamp = Lamp(self.c, 714, 494, 8, "AAN")
        self.net_lamp = Lamp(self.c, 714, 530, 8, "LIJST")
        self.status = self.c.text(457, 572, text="", font=self.c.font(T.SERIF, 12, "italic"),
                                  fill=T.BRASS_LIGHT)

        self._resume_id = self._load_state()   # station to find again once the list is in
        self._bind_input()
        self._set_volume(self.volume)
        self._redraw_dial()
        self._sync_keys()
        self._update_status()
        self._retune()

    def _pick_scale(self) -> float:
        k = self.root.winfo_fpixels("1i") / 96.0
        fit_w = self.root.winfo_screenwidth() * 0.95 / BASE_W
        fit_h = self.root.winfo_screenheight() * 0.88 / BASE_H
        return max(0.6, min(k, fit_w, fit_h))

    # ------------------------------------------------------------------ lifecycle
    def run(self) -> None:
        self.monitor.start()
        self.audio.set_static(True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(POLL_MS, self._poll)
        if not self.audio.available:
            if sys.stderr is not None:   # None in the windowed exe
                print(f"Audio initialization failed: {self.audio.error}", file=sys.stderr)
            self.root.after(500, lambda: messagebox.showwarning(
                "Geen geluid",
                "Het geluid kon niet worden gestart, dus je hoort niks.\n\n"
                "Windows: installeer de pakketten uit requirements.txt.\n"
                "Linux: installeer GStreamer en Python GObject (zie README.md).\n\n"
                f"Details: {self.audio.error}"))
        self.root.mainloop()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._save_state()
        self._cancel_seek()
        self._cancel_tune()
        self.monitor.stop()
        self.audio.shutdown()
        if self.recognizer:
            self.recognizer.shutdown()
        if self.media:
            self.media.close()
        self.root.destroy()

    # ------------------------------------------------------------------ input
    def _bind_input(self) -> None:
        c, r = self.c, self.root
        c.bind("<ButtonPress-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_motion)
        c.bind("<ButtonRelease-1>", self._on_release)
        c.bind("<Motion>", self._on_hover)
        c.bind("<MouseWheel>", self._on_wheel)
        c.bind("<Button-3>", self._on_right_click)
        r.bind("<Left>", lambda e: self._nudge(-1))
        r.bind("<Right>", lambda e: self._nudge(1))
        r.bind("<Shift-Left>", lambda e: self._nudge(-10))
        r.bind("<Shift-Right>", lambda e: self._nudge(10))
        r.bind("<Prior>", lambda e: self._seek(1))      # Page Up
        r.bind("<Next>", lambda e: self._seek(-1))      # Page Down
        r.bind("<Up>", lambda e: self._set_volume(self.volume + 5))
        r.bind("<Down>", lambda e: self._set_volume(self.volume - 5))
        r.bind("<space>", lambda e: self._switch_station())
        for key, band in (("f", "FM"), ("m", "MG"), ("k", "KG")):
            r.bind(f"<KeyPress-{key}>", lambda e, b=band: self._select_band(b))
        r.bind("<KeyPress-u>", lambda e: self._set_power(False))
        r.bind("<KeyPress-h>", lambda e: self._toggle_music())   # h = herkennen
        r.bind("<KeyPress-l>", lambda e: self._open_log())       # l = logboek
        for slot in range(1, PRESET_COUNT + 1):
            r.bind(f"<KeyPress-{slot}>", lambda e, n=slot: self._goto_preset(n))
            r.bind(f"<Control-Key-{slot}>", lambda e, n=slot: self._store_preset(n))
        r.bind("<Alt-F4>", lambda e: self.close())

    def _on_press(self, event) -> None:
        self.root.focus_force()   # borderless windows don't take keyboard focus by themselves
        x, y = self.c.to_base(event)
        if self.btn_close.hit(x, y):
            self._drag = "close"           # acts on release, like a real window button
        elif self.btn_minimize.hit(x, y):
            self._drag = "minimize"
        elif self.dial.contains(x, y):
            self._drag = "dial"
            self._cancel_seek()
            self._set_from_dial(x)
        elif self.tune_knob.hit(x, y):
            self._drag = "tune"
            self._cancel_seek()
            self._drag_angle = self.tune_knob.angle_at(x, y)
        elif self.volume_knob.hit(x, y):
            self._drag = "volume"
            self._drag_angle = self.volume_knob.angle_at(x, y)
        elif self.preset_buttons.button_at(x, y) is not None:
            slot = self.preset_buttons.button_at(x, y)
            self._drag = ("preset", slot)
            self._preset_pressed = slot
            self._sync_presets()
            self._preset_hold = self.root.after(PRESET_HOLD_MS, lambda: self._hold_preset(slot))
        elif self._on_song_line(x, y):
            self._show_song_menu(event)
        else:
            index = self.keys.key_at(x, y)
            if index is not None:
                self._press_key(index)
            else:   # grabbed the wood: move the whole radio
                self._drag = "move"
                self._move_offset = (event.x_root - self.root.winfo_x(),
                                     event.y_root - self.root.winfo_y())

    def _on_motion(self, event) -> None:
        x, y = self.c.to_base(event)
        if self._drag == "move":
            dx, dy = self._move_offset
            self.root.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")
        elif self._drag == "dial":
            self._set_from_dial(x)
        elif self._drag in ("tune", "volume"):
            knob = self.tune_knob if self._drag == "tune" else self.volume_knob
            angle = knob.angle_at(x, y)
            delta = (angle - self._drag_angle + 180) % 360 - 180
            self._drag_angle = angle
            if self._drag == "volume":
                self._set_volume(self.volume + delta / 270 * 100)
            elif self.power:
                band = self.tuner.band
                self.tuner.set_position(self.tuner.position + delta / 360 * STEPS_PER_TURN * band.step)
                self.choice = 0
                self._retune()

    def _on_release(self, event) -> None:
        drag, self._drag = self._drag, None
        x, y = self.c.to_base(event)
        if isinstance(drag, tuple) and drag[0] == "preset":
            self._preset_pressed = None
            if self._preset_hold is not None:   # let go before it was stored: a click
                self.root.after_cancel(self._preset_hold)
                self._preset_hold = None
                self._goto_preset(drag[1])
            self._sync_presets()
        elif drag in ("dial", "tune") and self.power:
            self.tuner.settle()
            self._retune()
        elif drag == "close" and self.btn_close.hit(x, y):
            self.close()
        elif drag == "minimize" and self.btn_minimize.hit(x, y):
            self.btn_minimize.set_hover(False)
            chrome.minimize(self.root)

    def _on_hover(self, event) -> None:
        x, y = self.c.to_base(event)
        on_close, on_min = self.btn_close.hit(x, y), self.btn_minimize.hit(x, y)
        self.btn_close.set_hover(on_close)
        self.btn_minimize.set_hover(on_min)
        preset = self.preset_buttons.button_at(x, y)
        if preset != self._hover_preset:
            self._hover_preset = preset
            if preset is not None:
                self._flash(self._preset_hint(preset))
        hot = (on_close or on_min or self.dial.contains(x, y) or self.tune_knob.hit(x, y)
               or self.volume_knob.hit(x, y) or self.keys.key_at(x, y) is not None
               or preset is not None or self._hover_song(x, y))
        cursor = "hand2" if hot else "fleur"   # fleur = 'move' cross over the wood
        if cursor != self._cursor:
            self._cursor = cursor
            self.c.configure(cursor=cursor)

    def _on_wheel(self, event) -> None:
        x, y = self.c.to_base(event)
        notch = 1 if event.delta > 0 else -1
        if self.volume_knob.hit(x, y):
            self._set_volume(self.volume + 4 * notch)
        else:
            self._nudge(notch)

    def _press_key(self, index: int) -> None:
        if index == KEY_OFF:
            self._set_power(False)
        elif index == KEY_MUSIC:
            self._toggle_music()
        elif index in BAND_KEY.values():
            self._select_band(KEY_LABELS[index])
        else:   # spring-loaded keys: press briefly, then do the thing
            self.keys.set_pressed(index, True)
            self.root.after(170, lambda: self.keys.set_pressed(index, False))
            if index == KEY_SEEK_DOWN:
                self._seek(-1)
            elif index == KEY_SEEK_UP:
                self._seek(1)
            elif index == KEY_SWITCH:
                self._switch_station()

    # ------------------------------------------------------------------ actions
    def _set_power(self, on: bool) -> None:
        if self.power == on:
            return
        self.power = on
        self._cancel_seek()
        if on:
            self.audio.set_static(True)
        else:
            self._cancel_tune()
            self.target_key = None
            self.audio.silence()
            self.audio.set_static(False)
        self._redraw_dial()
        self._sync_keys()
        self._retune()

    def _select_band(self, key: str) -> None:
        self._cancel_seek()
        self.tuner.set_band(key)
        self.choice = 0
        if not self.power:
            self._set_power(True)   # also redraws everything
            return
        self._redraw_dial()
        self._sync_keys()
        self._retune()

    def _set_volume(self, value: float) -> None:
        self.volume = max(0.0, min(100.0, value))
        self.volume_knob.set_angle(-135 + 2.7 * self.volume)
        self._apply_levels()

    def _set_from_dial(self, x: float) -> None:
        if not self.power:
            return
        self.tuner.set_fraction(self.dial.fraction_at(x))
        self.choice = 0
        self._retune()

    def _nudge(self, steps: int) -> None:
        if not self.power:
            return
        self._cancel_seek()
        self.choice = 0
        self.tuner.nudge(steps)
        self._retune()

    def _switch_station(self) -> None:
        if self.power and self.candidate_count > 1:
            self.choice += 1
            self._retune()

    def _seek(self, direction: int) -> None:
        """Sweep the needle to the next station, through the static."""
        if not self.power:
            return
        self._cancel_seek()
        band = self.tuner.band
        target = self.tuner.seek_target(direction)
        if target is None:   # nothing on this band: sweep to the end anyway, for the drama
            target = band.hi if direction > 0 else band.lo
        self._sweep(target)

    def _sweep(self, target: float, arrived=None) -> None:
        """Move the needle to `target` in steps, so you hear the static (and stations) pass by."""
        self._cancel_seek()
        band = self.tuner.band
        speed = max(band.step, band.span / 160)
        self.choice = 0

        def frame() -> None:
            pos = self.tuner.position
            diff = target - pos
            if abs(diff) <= speed:
                self.tuner.set_position(target)
                self._seek_job = None
                if arrived:
                    arrived()
            else:
                self.tuner.set_position(pos + (speed if diff > 0 else -speed))
                self._seek_job = self.root.after(SEEK_FRAME_MS, frame)
            self._retune()

        frame()

    def _cancel_seek(self) -> None:
        if self._seek_job is not None:
            self.root.after_cancel(self._seek_job)
            self._seek_job = None

    def _cancel_tune(self) -> None:
        if self._tune_job is not None:
            self.root.after_cancel(self._tune_job)
            self._tune_job = None

    # ------------------------------------------------------------------ tuning core
    def _retune(self) -> None:
        """Work out what the needle picks up and update sound, eye and card to match."""
        band = self.tuner.band
        self.dial.set_needle(self.tuner.fraction, self.power)
        self.tune_knob.set_angle((self.tuner.position - band.lo) / (band.step * STEPS_PER_TURN) * 360)

        if not self.power:
            self.current, self.strength, self.candidate_count = None, 0.0, 0
            self.eye.set(0.0, False)
            self._apply_levels()
            self._show_card()
            self._sync_presets()
            return

        candidates = self.tuner.candidates()
        self.candidate_count = len(candidates)
        if candidates:
            self.current, self.strength = candidates[self.choice % len(candidates)]
        else:
            self.current, self.strength = None, 0.0

        key = self.current.stream_id if self.current else None
        if key != self.target_key:
            self.target_key = key
            self._cancel_tune()
            if key is None:
                self.audio.silence()
            else:
                self._tune_job = self.root.after(TUNE_DELAY_MS, self._commit_tune)

        self.eye.set(self.strength, True)
        self._apply_levels()
        self._show_card()
        self._sync_presets()

    def _commit_tune(self) -> None:
        self._tune_job = None
        if self.current is not None:
            self.audio.tune(self.current.stream_id, self.current.url)

    def _is_live(self) -> bool:
        state, _detail, key = self.audio.status()
        return self.current is not None and state == "playing" and key == self.current.stream_id

    def _apply_levels(self) -> None:
        if not self.power:
            self.audio.set_levels(0, 0, 0)
            return
        if self.current is None:
            radio, static = 0.0, T.STATIC_LEVEL
        elif self._is_live():
            radio = self.strength ** 0.5
            static = T.STATIC_LEVEL * (1.0 - self.strength) * 0.8
        else:   # on a station but still connecting: soft static while we wait
            radio, static = 0.0, T.STATIC_LEVEL * 0.5
        self.audio.set_levels(self.volume, radio, static)

    # ------------------------------------------------------------------ display
    def _redraw_dial(self) -> None:
        self.dial.redraw(self.tuner.band, self.tuner.stations_in_band(), self.power)
        self.dial.set_needle(self.tuner.fraction, self.power)

    def _sync_keys(self) -> None:
        pressed = {BAND_KEY[self.tuner.band.key]} if self.power else {KEY_OFF}
        if self.music_on:
            pressed.add(KEY_MUSIC)
        self.keys.latch(pressed, LATCHING)

    def _show_card(self) -> None:
        band = self.tuner.band
        if not self.power:
            self.card.show(T.POWER_OFF_TITLE, T.POWER_OFF_LINES)
            return

        station = self.current
        if station is None:
            count = len(self.tuner.stations_in_band())
            message = T.NOISE_MESSAGES[int(self.tuner.snapped / (band.step * 7)) % len(T.NOISE_MESSAGES)]
            self.card.show("~ ~ ruis ~ ~", [
                f"{band.format(self.tuner.position)}  ·  {band.name}",
                message,
                f"{count} zender(s) op {band.key}  ·  draai of druk op ZOEK",
            ])
            return

        state, _detail, key = self.audio.status()
        if not self.audio.available:
            stamp, color = "GEEN GELUID", T.STAMP_RED
        elif key != station.stream_id or state == "connecting":
            stamp, color = "AFSTEMMEN…", T.STAMP_AMBER
        elif state == "playing":
            stamp, color = ("IN DE LUCHT", T.STAMP_GREEN) if self.strength >= 0.75 else ("ZWAK SIGNAAL", T.STAMP_AMBER)
        elif state == "error":
            stamp, color = "VALT WEG", T.STAMP_RED
        else:
            stamp, color = "", T.STAMP_RED

        place = [p for p in (station.region, station.location) if is_known(p)]
        first = "  ·  ".join([station.frequency_text, *place])
        source = f"Via {station.source}"
        if station.kbps:
            source += f": {station.kbps} kbps {station.codec}".rstrip()
        if station.also_on:
            source += f"  (ook op {', '.join(station.also_on)})"
        counter = ""
        if self.candidate_count > 1:
            counter = f"{self.choice % self.candidate_count + 1}/{self.candidate_count} op deze golf · WISSEL"
        song_line = self._song_line(station)   # with the ♪/? key in front, not in the text
        song_key = ""
        if song_line:
            song_key = "♪" if self._current_song() else "?"
            song_line = song_line.removeprefix("♪ ")
        self.card.show(station.name, [
            first,
            f"☎ {station.phone or 'onbekend'}  ·  {station.listeners} luisteraars",
            song_line or source,
        ], stamp=stamp, stamp_color=color, counter=counter, song_key=song_key)

    def _flash(self, text: str) -> None:
        """Show a short message in the status line for a few seconds."""
        self._flash_until = time.monotonic() + FLASH_MS / 1000
        self.c.itemconfigure(self.status, text=text)
        self.root.after(FLASH_MS + 50, self._update_status)

    def _update_status(self) -> None:
        if time.monotonic() < self._flash_until:
            return
        snap = self.snapshot
        if not self.audio.available:
            text = "Geen geluid: audio kon niet starten (zie de melding bij het opstarten)"
        elif snap is None:
            text = "Zenders opzoeken op geheimezender.com…"
        elif snap.fetched_at is None:
            text = "Gin verbinding met de zenderlijsten — straks nog een keer"
        else:
            on_air = f"{len(snap.stations)} zenders in de lucht"
            if snap.source_counts:
                on_air += " (" + ", ".join(f"{k} {v}" for k, v in snap.source_counts.items()) + ")"
            parts = [f"Bijgewerkt {snap.fetched_at:%H:%M}", on_air]
            if snap.total_listeners:
                parts.append(f"{snap.total_listeners} luisteraars")
            unplaced = sum(1 for s in snap.stations if s.band is None)
            if unplaced:
                parts.append(f"{unplaced} zonder frequentie")
            if snap.error:
                parts.append("⚠ verbinding hapert")
            text = "  ·  ".join(parts)
        self.c.itemconfigure(self.status, text=text)

    def _update_lamps(self) -> None:
        self.power_lamp.set(T.LAMP_POWER if self.power else T.LAMP_OFF)
        if self.fetching:
            blink = int(time.monotonic() * 4) % 2 == 0
            self.net_lamp.set(T.LAMP_BUSY if blink else T.LAMP_OFF)
        elif self.snapshot is None:
            self.net_lamp.set(T.LAMP_OFF)
        elif self.snapshot.error:
            self.net_lamp.set(T.LAMP_ERROR)
        else:
            self.net_lamp.set(T.LAMP_OK)

    # ------------------------------------------------------------------ background bridge
    def _poll(self) -> None:
        for kind, payload in self.monitor.poll():
            if kind == "busy":
                self.fetching = True
            elif kind == "snapshot":
                self.fetching = False
                self.snapshot = payload
                self.tuner.set_stations(payload.stations)
                self._resume_station()
                self._redraw_dial()
                self._update_status()
                self._retune()

        if self.media:
            for button in self.media.poll():
                self._on_media_button(button)
        self._poll_recognizer()

        audio_status = self.audio.status()
        if audio_status != self._last_audio_status:
            self._last_audio_status = audio_status
            self._show_card()
        self._apply_levels()
        self._update_lamps()
        self._update_media_overlay()
        self.root.after(POLL_MS, self._poll)

    # ------------------------------------------------------------------ Windows media overlay
    def _on_media_button(self, button: str) -> None:
        """Lock screen / media keys: pause = UIT, play = aan, next/previous = ZOEK."""
        if button == "pause":
            self._set_power(False)
        elif button == "play":
            self._set_power(True)
        elif button in ("next", "previous"):
            self._set_power(True)
            self._seek(1 if button == "next" else -1)

    def _update_media_overlay(self) -> None:
        if not self.media:
            return
        band = self.tuner.band
        station = self.current
        if not self.power and self.media.shown:
            title, artist, album = self.media.shown[:3]   # keep showing what was last on
        elif station is not None and self._current_song():
            song = self._current_song()
            title, artist = song.title, song.artist
            album = f"{station.name}  ·  {station.frequency_text}"
        elif station is not None:
            place = [p for p in (station.region, station.location) if is_known(p)]
            title = station.name
            artist = "  ·  ".join([station.frequency_text, *place])
            album = f"De Gloeibuis · via {station.source}"
        else:
            title = "~ ruis ~"
            artist = f"{band.format(self.tuner.snapped)}  ·  zoeken…"
            album = "De Gloeibuis"
        self.media.show(title, artist, album, playing=self.power)

    # ------------------------------------------------------------------ song recognition (♪)
    def _toggle_music(self) -> None:
        self.music_on = not self.music_on
        if self.music_on and not (self.recognizer and self.recognizer.available):
            self.music_on = False
            detail = self.recognizer.error if self.recognizer else "niet meegeleverd"
            messagebox.showinfo("Muziekherkenning",
                                "De muziekherkenning werkt niet op deze computer.\n\n"
                                "Installeer de pakketten uit requirements.txt (shazamio).\n\n"
                                f"Details: {detail}")
        if not self.music_on:
            self.song, self.song_state = None, ""
        self._sync_keys()
        self._poll_recognizer()
        self._show_card()

    def _poll_recognizer(self) -> None:
        """Tell the recognizer what to listen to, and pick up what it heard."""
        if not self.recognizer or not self.recognizer.available:
            return
        station = self.current
        listen = self.music_on and self.power and station is not None and self._is_live()
        self.recognizer.follow(Target(station.stream_id, station.url, station.kbps)
                               if listen else None)
        changed = False
        key_now = station.stream_id if station else None
        if key_now != self._song_station:   # another station: start with a clean slate
            self._song_station, self.song_state, changed = key_now, "", True
        for event in self.recognizer.poll():
            kind, key = event[0], event[1]
            if station is None or key != station.stream_id:
                continue   # an answer about a station we already left
            if kind == "song":
                self.song = (key, event[2], time.monotonic())
                self._log_song(station, event[2])
            self.song_state = kind
            changed = True
        if changed:
            self._show_card()

    def _current_song(self):
        """The song on the current station, if it was recognised not too long ago."""
        if not self.music_on or self.song is None or self.current is None:
            return None
        key, song, found = self.song
        if key != self.current.stream_id:
            return None
        if self.song_state == "song" or time.monotonic() - found < SONG_KEEP_SECONDS:
            return song
        return None

    def _song_line(self, station) -> str:
        """Third card line while ♪ is on (otherwise the card shows where the sound comes from)."""
        if not self.music_on:
            return ""
        song = self._current_song()
        if song:
            return f"♪ {song.artist} – {song.title}" if song.artist else f"♪ {song.title}"
        if self.song_state == "unknown":
            return "♪ Nie herkend… ik luuster wieter"
        return "♪ Effen luustern wat dit is…"

    def _log_song(self, station, song) -> None:
        if self.songlog.add(song.artist, song.title, station.name, station.frequency_text):
            if self._log_window and self._log_window.alive:
                self._log_window.refresh()

    # ------------------------------------------------------------------ song menu + log
    def _on_song_line(self, x: float, y: float) -> bool:
        return self.card.line_at(x, y) == 2 and bool(self.card.song_shown)

    def _hover_song(self, x: float, y: float) -> bool:
        on = self._on_song_line(x, y)
        if on != self._song_hover:
            self._song_hover = on
            self.card.set_song_hover(on)
            if on and self._current_song():
                self._flash("Klik op het nummer: kopiëren, opzoeken op YouTube of Spotify, of het logboek")
            elif on:
                self._flash("Nog niks gevonden  ·  klik voor het logboek met eerder herkende nummers")
        return on

    def _song_text(self) -> str:
        song = self._current_song()
        return f"{song.artist} – {song.title}" if song.artist else song.title

    def _show_song_menu(self, event) -> None:
        if not self._current_song():   # still listening: only the log
            PaperMenu(self.root, [("Logboek openen…", "L", self._open_log)],
                      self.c.k).popup(event.x_root + 2, event.y_root + 2)
            return
        song_menu(self.root, self._song_text(), self.c.k,
                  open_log=self._open_log).popup(event.x_root + 2, event.y_root + 2)

    def _open_log(self) -> None:
        if self._log_window and self._log_window.alive:
            self._log_window.show()
        else:
            self._log_window = SongLogWindow(self.root, self.songlog, self.c.k, self.icon)

    # ------------------------------------------------------------------ presets (1-5)
    def _sync_presets(self) -> None:
        active = self.presets.slot_of(self.current) if self.power else None
        for slot in range(1, PRESET_COUNT + 1):
            self.preset_buttons.set(slot, saved=self.presets.get(slot) is not None,
                                    active=slot == active, pressed=slot == self._preset_pressed)

    def _preset_hint(self, slot: int) -> str:
        preset = self.presets.get(slot)
        if preset is None:
            return f"Favoriet {slot} is nog leeg  ·  vasthouden (of Ctrl+{slot}) = zender opslaan"
        band = band_by_key(preset.band)
        return (f"Favoriet {slot}: {preset.name} ({band.format(preset.khz)})  ·  "
                f"klik = afstemmen  ·  rechtsklik = vervangen of wissen")

    def _hold_preset(self, slot: int) -> None:
        self._preset_hold = None
        self._store_preset(slot)

    def _store_preset(self, slot: int) -> None:
        station = self.current
        if not self.power or station is None or station.band is None:
            self._flash(f"Hier zit gin zender um op te slaan onder {slot}")
            return
        self.presets.store(slot, station)
        self._flash(f"Opgeslagen onder {slot}: {station.name}")
        self._sync_presets()

    def _goto_preset(self, slot: int) -> None:
        preset = self.presets.get(slot)
        if preset is None:
            self._flash(f"Favoriet {slot} is nog leeg  ·  houd de knop vast um de zender op te slaan")
            return
        found = self._jump_to(preset.band, preset.khz, preset.stream_id)
        if not found and self.snapshot is not None:
            self._flash(f"{preset.name} is noe nie in de lucht")

    def _clear_preset(self, slot: int) -> None:
        preset = self.presets.get(slot)
        if preset:
            self.presets.clear(slot)
            self._flash(f"Favoriet {slot} gewist ({preset.name})")
            self._sync_presets()

    def _preset_menu(self, slot: int, event) -> None:
        preset = self.presets.get(slot)
        here = self.current.name if self.power and self.current else None
        items = []
        if preset:
            items.append((f"Afstemmen: {preset.name}", str(slot), lambda: self._goto_preset(slot)))
        if here:
            label = f"{here} hier opslaan" if not preset else f"Vervangen door {here}"
            items.append((label, f"Ctrl+{slot}", lambda: self._store_preset(slot)))
        if preset:
            items += [None, (f"Favoriet {slot} wissen", "", lambda: self._clear_preset(slot))]
        if not items:
            self._flash(f"Favoriet {slot} is nog leeg  ·  stem eerst af op een zender")
            return
        PaperMenu(self.root, items, self.c.k).popup(event.x_root + 2, event.y_root + 2)

    def _on_right_click(self, event) -> None:
        x, y = self.c.to_base(event)
        slot = self.preset_buttons.button_at(x, y)
        if slot is not None:
            self._preset_menu(slot, event)
        elif self._on_song_line(x, y):
            self._show_song_menu(event)

    # ------------------------------------------------------------------ jumping to a station
    def _jump_to(self, band_key: str, khz: int, stream_id: str) -> bool:
        """Tune to a station we know by id; it may have moved since. False if it's not on air."""
        self._cancel_seek()
        moved = next((s for s in self.tuner.stations
                      if s.stream_id == stream_id and s.band is not None), None)
        if moved:
            band_key, khz = moved.band.key, moved.khz
        if band_key != self.tuner.band.key:
            self.tuner.set_band(band_key)
            self._redraw_dial()
            self._sync_keys()
        if not self.power:
            self._set_power(True)   # also redraws everything

        def arrived() -> None:   # several stations on this frequency: pick ours
            ids = [s.stream_id for s, _strength in self.tuner.candidates()]
            self.choice = ids.index(stream_id) if stream_id in ids else 0

        self._sweep(khz, arrived)   # through the static, like ZOEK
        return moved is not None

    # ------------------------------------------------------------------ where we left off
    def _load_state(self) -> str | None:
        state = load_json(STATE_FILE, {})
        if not isinstance(state, dict):
            return None
        try:
            self.volume = max(0.0, min(100.0, float(state.get("volume", self.volume))))
            if state.get("band"):
                self.tuner.set_band(str(state["band"]))
                self.tuner.set_position(float(state["khz"]))
                self._resume_at = (self.tuner.band.key, self.tuner.position)
                return str(state.get("stream_id") or "") or None
        except (KeyError, TypeError, ValueError):
            pass
        return None

    def _resume_station(self) -> None:
        """First station list: pick last time's station again (if the needle wasn't moved since)."""
        stream_id, self._resume_id = self._resume_id, None
        if stream_id and self._resume_at == (self.tuner.band.key, self.tuner.position):
            self._jump_to(self.tuner.band.key, round(self.tuner.position), stream_id)

    def _save_state(self) -> None:
        save_json(STATE_FILE, {
            "band": self.tuner.band.key,
            "khz": round(self.tuner.position),
            "stream_id": self.current.stream_id if self.current else "",
            "volume": round(self.volume),
        })
