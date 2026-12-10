"""De Gloeibuis - an old-fashioned radio for the pirate streams on geheimezender.com and piraten.fm.

Turn the knob or drag the red needle across the dial to find stations.
The station list refreshes in the background every minute.

    python gloeibuis.py        (Windows)
    bash gloeibuis.sh          (Linux)

Copyright (C) 2026 Frietvorkje - licensed under the GNU GPL v3 (see LICENSE).
"""
__version__ = "1.2.0"

from engine import (AudioEngine, GeheimezenderScraper, MediaControls, PiratenFmScraper,
                    PlaylistResolver, RegionFinder, SongRecognizer, StationCatalog, StationMonitor,
                    Tuner, ensure_artwork_png, ensure_icon_ico, ensure_static_wav)
from engine.scraper import USER_AGENT
from gui import RadioApp

REFRESH_SECONDS = 60


def main() -> None:
    tuner = Tuner(band_key="FM")
    catalog = StationCatalog(GeheimezenderScraper(), PiratenFmScraper(),
                             regions=RegionFinder(user_agent=USER_AGENT))
    monitor = StationMonitor(catalog, interval=REFRESH_SECONDS)
    resolver = PlaylistResolver()
    audio = AudioEngine(resolver, static_wav=ensure_static_wav())
    media = MediaControls(artwork_path=ensure_artwork_png())   # lock screen / media keys
    songs = SongRecognizer(resolver, user_agent=USER_AGENT)    # the ♪ key (Shazam)
    RadioApp(tuner, monitor, audio, media, icon=ensure_icon_ico(), recognizer=songs).run()


if __name__ == "__main__":
    main()
