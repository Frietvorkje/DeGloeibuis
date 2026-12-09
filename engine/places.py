"""Find the streek for stations that only tell us their place (Piraten.FM does that).

1. Learn from Geheimezender, which gives place and streek: 'Vriezenveen' -> 'Twente'.
2. Otherwise ask PDOK, the free Dutch government location server, for the municipality
   and province of the place, then map the municipality to its streek (or use the province).

Every place is looked up only once and remembered in a small cache file, so the API sees
a handful of requests per new place name, ever. Runs on the monitor thread, never the GUI.
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading

import requests

from .stations import Station, is_known

PDOK_URL = "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free"
MAX_LOOKUPS_PER_REFRESH = 8   # be gentle: new places trickle in over a few refreshes
TIMEOUT = 6

# municipality -> streek, for the streken Geheimezender uses itself
STREKEN = {
    "Twente": ("Almelo", "Borne", "Dinkelland", "Enschede", "Haaksbergen", "Hellendoorn",
               "Hengelo", "Hof van Twente", "Losser", "Oldenzaal", "Rijssen-Holten",
               "Tubbergen", "Twenterand", "Wierden"),
    "Achterhoek": ("Aalten", "Berkelland", "Bronckhorst", "Doetinchem", "Lochem", "Montferland",
                   "Oost Gelre", "Oude IJsselstreek", "Winterswijk"),
    "Salland": ("Deventer", "Olst-Wijhe", "Raalte"),
    "Veluwe": ("Apeldoorn", "Barneveld", "Ede", "Elburg", "Epe", "Ermelo", "Harderwijk",
               "Hattem", "Heerde", "Nunspeet", "Oldebroek", "Putten"),
    "Liemers": ("Duiven", "Westervoort", "Zevenaar"),
}
GEMEENTE_STREEK = {g.lower(): streek for streek, gemeenten in STREKEN.items() for g in gemeenten}
PROVINCE_NAMES = {"Fryslân": "Friesland"}


def _cache_path() -> str:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "DeGloeibuis")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
        folder = os.path.join(base, "gloeibuis")
    return os.path.join(folder, "plaatsen.json")


def place_key(location: str) -> str:
    """'Hardenberg / Ommen' -> 'hardenberg': the first place, lower case."""
    return re.split(r"[/,(&+]| en ", location)[0].strip().lower()


class RegionFinder:
    def __init__(self, session: requests.Session | None = None, cache_path: str | None = None,
                 user_agent: str = "") -> None:
        self._session = session or requests.Session()
        if user_agent:
            self._session.headers["User-Agent"] = user_agent
        self._path = cache_path or _cache_path()
        self._learned: dict[str, str] = {}             # from Geheimezender
        self._lookups: dict[str, dict | None] = {}     # PDOK answers (None = not found)
        self._lock = threading.Lock()
        try:
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
            self._learned.update(data.get("learned", {}))
            self._lookups.update(data.get("pdok", {}))
        except (OSError, ValueError):
            pass

    def fill(self, stations: list[Station]) -> None:
        """Give stations without a streek one, where we can find it. Changes them in place."""
        changed = False
        for s in stations:
            if s.region and is_known(s.location):
                key = place_key(s.location)
                if self._learned.get(key) != s.region:
                    self._learned[key] = s.region
                    changed = True
        budget = MAX_LOOKUPS_PER_REFRESH
        for s in stations:
            if s.region or not is_known(s.location):
                continue
            key = place_key(s.location)
            if key in self._learned:
                s.region = self._learned[key]
                continue
            if key not in self._lookups:
                if budget <= 0:
                    continue
                budget -= 1
                try:
                    self._lookups[key] = self._ask_pdok(key)
                    changed = True
                except (requests.RequestException, ValueError, KeyError):
                    continue   # try again on a later refresh
            found = self._lookups[key]
            if found:
                s.region = (GEMEENTE_STREEK.get(found["gemeente"].lower())
                            or PROVINCE_NAMES.get(found["provincie"], found["provincie"]))
        if changed:
            self._save()

    def _ask_pdok(self, place: str) -> dict | None:
        r = self._session.get(PDOK_URL, timeout=TIMEOUT, params={
            "q": f'woonplaatsnaam:"{place}"', "fq": "type:woonplaats", "rows": 1,
            "fl": "woonplaatsnaam,gemeentenaam,provincienaam"})
        r.raise_for_status()
        docs = r.json()["response"]["docs"]
        if not docs:
            return None
        return {"gemeente": docs[0]["gemeentenaam"], "provincie": docs[0]["provincienaam"]}

    def _save(self) -> None:
        with self._lock:
            try:
                os.makedirs(os.path.dirname(self._path), exist_ok=True)
                tmp = self._path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"learned": self._learned, "pdok": self._lookups}, f,
                              ensure_ascii=False, indent=1)
                os.replace(tmp, self._path)
            except OSError:
                pass   # no cache then; we'll just ask again next time
