"""Reads the station list from geheimezender.com and resolves playlists to real streams."""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .stations import Snapshot, Station, parse_frequency

SOURCE = "Geheimezender"
BASE_URL = "https://geheimezender.com/"
STREAMS_URL = urljoin(BASE_URL, "?page=desktop_streams")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Etherpiraat/1.0"
PLAYLIST_SUFFIXES = (".pls", ".m3u", ".m3u8", ".asx")


def _new_session() -> requests.Session:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    return session


class GeheimezenderScraper:
    """Fetches and parses the 'Streams Live' page."""

    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout
        self._session = _new_session()

    def fetch(self) -> Snapshot:
        response = self._session.get(STREAMS_URL, timeout=self.timeout)
        response.raise_for_status()
        # Hand bs4 the raw bytes so it picks up the <meta charset> itself.
        return parse_streams_page(response.content)


def parse_streams_page(html: bytes | str) -> Snapshot:
    soup = BeautifulSoup(html, "html.parser")
    # Only the real pirate boxes carry data-regio; the sponsor streams don't.
    stations = [s for s in (_parse_box(b) for b in soup.select("div.stream-box[data-regio]")) if s]
    return Snapshot(stations, _total_listeners(soup), datetime.now())


def _text(element) -> str:
    return element.get_text(" ", strip=True) if element is not None else ""


def _to_int(text: str) -> int:
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else 0


def _parse_box(box) -> Station | None:
    label = _text(box.select_one(".stream-name"))
    pls_link = box.select_one('a[href$=".pls"]')
    if not label or pls_link is None:
        return None

    playlist_url = urljoin(BASE_URL, pls_link["href"])
    stream_id = urlparse(playlist_url).path.rsplit("/", 1)[-1].rsplit(".", 1)[0] or label.lower()

    # field2 holds three <p>: frequency, station name, phone number
    fields = [_text(p) for p in box.select(".stream-box-field2 p")] + ["", "", ""]
    frequency_text, name, phone = fields[:3]

    details: dict[str, str] = {}
    for p in box.select(".stream-box-details p"):
        key, sep, value = _text(p).partition(":")
        if sep:
            details[key.strip().lower()] = value.strip()

    # e.g. title="Winamp - 192kbps (audio/mpeg - 44100 kHz)"
    img = pls_link.find("img")
    title = (img.get("title", "") if img else "").lower()
    bitrate_match = re.search(r"(\d+)\s*kbps", title)
    codec = "AAC" if "aac" in title else "MP3" if "mpeg" in title else ""

    return Station(
        stream_id=stream_id,
        label=label,
        regio=box.get("data-regio", "").strip(),
        name=name or label,
        frequency_text=frequency_text,
        khz=parse_frequency(frequency_text),
        phone=phone,
        listeners=_to_int(_text(box.select_one(".stream-listeners"))),
        streamer=details.get("streamer", ""),
        location=details.get("ontvangstlocatie", ""),
        url=playlist_url,
        codec=codec,
        kbps=int(bitrate_match.group(1)) if bitrate_match else 0,
        source=SOURCE,
    )


def _total_listeners(soup) -> int | None:
    for span in soup.select(".sub-header span"):
        text = _text(span)
        if text.lower().startswith("luisteraars"):
            return _to_int(text)
    return None


def _is_playlist(url: str) -> bool:
    return urlparse(url).path.lower().endswith(PLAYLIST_SUFFIXES)


class PlaylistResolver:
    """Follows playlist hops to the actual audio URL, with a small cache.

    tunein/achterhoek1.pls -> geheimezender.com:9000/listen.pls?sid=1 -> geheimezender.com:9000/stream
    It never downloads the final URL itself, because that would start pulling audio.
    Thread-safe: it has its own session and the cache is locked.
    """

    def __init__(self, timeout: float = 8.0, ttl: float = 15 * 60, max_hops: int = 4) -> None:
        self.timeout = timeout
        self.ttl = ttl
        self.max_hops = max_hops
        self._session = _new_session()
        self._cache: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def resolve(self, url: str) -> str:
        now = time.monotonic()
        with self._lock:
            hit = self._cache.get(url)
            if hit and now - hit[1] < self.ttl:
                return hit[0]
            current = url
            for _ in range(self.max_hops):
                if not _is_playlist(current):
                    break
                nxt = self._first_entry(current)
                if not nxt:
                    break
                current = nxt
            self._cache[url] = (current, now)
            return current

    def forget(self, url: str | None) -> None:
        with self._lock:
            self._cache.pop(url, None)

    def _first_entry(self, url: str) -> str | None:
        response = self._session.get(url, timeout=self.timeout)
        response.raise_for_status()
        text = response.text
        match = re.search(r"^\s*File\d+\s*=\s*(\S+)", text, re.IGNORECASE | re.MULTILINE)  # .pls
        if match:
            return match.group(1)
        match = re.search(r'<ref\s+href\s*=\s*"([^"]+)"', text, re.IGNORECASE)  # .asx
        if match:
            return match.group(1)
        for line in text.splitlines():  # .m3u
            line = line.strip()
            if line and not line.startswith("#") and "://" in line:
                return line
        return None
