"""Combines geheimezender.com and piraten.fm into one list of stations.

A station that's on both sites shows up once. Its audio comes from Geheimezender,
unless Piraten.FM has clearly better quality (a higher quality score, not a tie).
"""
from __future__ import annotations

import re
from dataclasses import replace
from datetime import datetime

from .stations import Snapshot, Station, is_known, phone_key


class StationCatalog:
    """Fetches every source; if one site is down, its last known stations stay on the dial."""

    def __init__(self, geheimezender, piratenfm, regions=None) -> None:
        self._gz = geheimezender
        self._pfm = piratenfm
        self._regions = regions   # RegionFinder: a streek for Piraten.FM-only stations
        self._last_gz: list[Station] = []
        self._last_pfm: list[Station] = []

    def fetch(self) -> Snapshot:
        errors = []
        try:
            self._last_gz = self._gz.fetch().stations
        except Exception as exc:
            errors.append(f"Geheimezender: {exc.__class__.__name__}")
        try:
            self._last_pfm = self._pfm.fetch()
        except Exception as exc:
            errors.append(f"Piraten.FM: {exc.__class__.__name__}")
        if len(errors) == 2:
            raise RuntimeError("; ".join(errors))   # monitor keeps the previous snapshot

        stations = merge_stations(self._last_gz, self._last_pfm)
        if self._regions is not None:
            try:
                self._regions.fill(stations)
            except Exception:
                pass   # a missing streek is cosmetic: never lose the station list over it
        return Snapshot(
            stations=stations,
            total_listeners=sum(s.listeners for s in stations),
            fetched_at=datetime.now(),
            error="; ".join(errors) or None,
            source_counts={"GZ": len(self._last_gz), "PFM": len(self._last_pfm)},
        )


def _name_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def same_station(a: Station, b: Station) -> bool:
    """Same spot on the dial, and the same phone number or the same name."""
    band = a.band
    if band is None or b.khz is None or abs(a.khz - b.khz) > band.step / 2:
        return False
    phone_a, phone_b = phone_key(a.phone), phone_key(b.phone)
    if phone_a and phone_a == phone_b:
        return True
    return bool(_name_key(a.name)) and _name_key(a.name) == _name_key(b.name)


def merge_stations(preferred: list[Station], others: list[Station]) -> list[Station]:
    """Merge two station lists. The first list wins ties and provides the base info."""
    result: list[Station] = []
    unmatched = list(others)
    for main in preferred:
        twin = next((o for o in unmatched if same_station(main, o)), None)
        if twin is None:
            result.append(main)
            continue
        unmatched.remove(twin)
        best = twin if twin.quality > main.quality else main
        other = main if best is twin else twin
        result.append(replace(
            main,
            url=best.url, codec=best.codec, kbps=best.kbps, source=best.source,
            also_on=(other.source,),
            listeners=main.listeners + twin.listeners,
            location=main.location if is_known(main.location) else twin.location,
        ))
    return result + unmatched
