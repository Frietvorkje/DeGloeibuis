"""Reads the station list of piraten.fm.

The site is a Flutter app, so the HTML has no stations in it; the app itself loads them
from a small JSON API, which is what we read here:

    GET https://piraten.fm/stations/                     -> [{id, frequency, name, location,
                                                              phoneNumber, listeners, ...}]
    GET https://piraten.fm/stations/<id>/listen/mp3      -> the audio (MP3 192 kbps)
    GET https://piraten.fm/stations/<id>/listen/aac      -> the audio (AAC 96 kbps)
"""
from __future__ import annotations

from urllib.parse import quote

import requests

from .stations import Station, format_phone, parse_frequency

SOURCE = "Piraten.FM"
API_URL = "https://piraten.fm/stations/"
LISTEN_URL = "https://piraten.fm/stations/{id}/listen/{fmt}"
BEST_STREAM = ("MP3", 192, "mp3")   # codec, kbps, url part: the best quality the site offers
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Etherpiraat/1.0"


class PiratenFmScraper:
    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})

    def fetch(self) -> list[Station]:
        response = self._session.get(API_URL, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            raise ValueError("onverwacht antwoord van piraten.fm")
        return [s for s in (_parse_station(item) for item in data if isinstance(item, dict)) if s]


def _parse_station(item: dict) -> Station | None:
    station_id = str(item.get("id") or "").strip()
    if not station_id:
        return None
    frequency = str(item.get("frequency") or "").strip()
    codec, kbps, fmt = BEST_STREAM
    try:
        listeners = int(item.get("listeners") or 0)
    except (TypeError, ValueError):
        listeners = 0
    return Station(
        stream_id=f"pfm-{station_id.lower()}",
        label=station_id,
        regio="",
        name=str(item.get("name") or station_id).strip(),
        frequency_text=frequency,
        khz=parse_frequency(frequency),
        phone=format_phone(str(item.get("phoneNumber") or "")),
        listeners=listeners,
        streamer="",
        location=str(item.get("location") or "").strip(),   # the API sends 'Vriezenveen\r'
        url=LISTEN_URL.format(id=quote(station_id), fmt=fmt),
        codec=codec,
        kbps=kbps,
        source=SOURCE,
    )
