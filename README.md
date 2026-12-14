# ☠ De Gloeibuis

**Een ouderwetse buizenradio voor Nederlandse piratenzenders**, Achterhoekse editie.
Draai aan de knop, zoek door de ruis en stuit op de zenders die nu in de lucht zijn.

![De Gloeibuis](docs/screenshot.png)

De Gloeibuis haalt elke minuut de live streams op van
[geheimezender.com](https://geheimezender.com) en [piraten.fm](https://piraten.fm) en zet
ze op hun eigen frequentie op de afstemschaal. Tussen de zenders hoor je ruis, net als vroeger.

> Tot versie 1.0.1 heette dit project *Etherpiraat*.

## Wat kan het?

- 📻 **Afstemmen zoals op een echte radio**: sleep de rode naald, draai aan de afstemknop of gebruik
  het muiswiel. FM in stappen van 0,1 MHz, plus middengolf (MG) en korte golf (KG).
- 🗺️ **Plaatsnamen op de schaal**, zoals op oude radio's. Geeft een zender alleen zijn plaats
  door, dan zoekt de radio de streek erbij (via de gratis
  [PDOK Locatieserver](https://www.pdok.nl/) van de overheid, één keer per plaats).
- 🔎 **ZOEK ◀ ▶**: de naald zoekt door de ruis naar de vorige of volgende zender.
- 🟢 **Afstemoog**: het groene 'magische oog' sluit zich als je goed op een zender zit.
- 🗂 **Zenderkaartje** met de naam, frequentie, regio, het verzoeknummer en het aantal luisteraars.
  Past een naam niet, dan schuift hij langzaam voorbij, zoals op een autoradio.
- ⭐ **Favorieten 1 t/m 5**: houd een knopje vast om de zender op te slaan, klik om terug te
  springen (de naald zoekt er door de ruis naartoe), rechtsklik om te vervangen of te wissen. Verhuist een zender naar een andere frequentie,
  dan vindt het knopje hem toch. De radio onthoudt ook waar je was: band, zender en volume.
- 🎵 **Welk nummer is dit?** Zet de ♪-toets aan en de radio luistert mee: artiest en titel komen
  op het zenderkaartje en op het vergrendelscherm. Herkenning via Shazam (gratis, maar onofficieel:
  er gaan korte geluidsfragmentjes van de zender naar Shazam). Onbekende of zelfgemaakte nummers
  blijven soms onherkend. Klik op het nummer om het te kopiëren of op te zoeken op YouTube of
  Spotify.
- 📒 **Logboek** (toets L): elk herkend nummer van de afgelopen 24 uur, met tijd en zender, in een
  ouderwets spiraalschrift. Zo vind je dat ene nummer van gisteravond terug. Dubbelklik voor YouTube,
  rechtsklik voor meer.

  <img src="docs/logboek.png" alt="Het logboek" width="460">

- 🔀 **Twee bronnen in één**: staat een zender op allebei de sites, dan krijg je hem één keer,
  van Geheimezender, tenzij Piraten.FM duidelijk betere geluidskwaliteit heeft.
- 🔒 **Windows-mediabediening**: pauze, vorige en volgende vanaf het vergrendelscherm,
  de volume-pop-up en de mediatoetsen op je toetsenbord.
- 🪵 **Geen saai venster**: de radio zelf is het venster. Sleep hem aan het hout over je bureaublad.
- 🐧 **Windows én Linux**, zonder VLC: op Windows speelt de ingebouwde mediaspeler van Windows,
  op Linux GStreamer.

## Downloaden (Windows)

1. Download `DeGloeibuis.exe` bij de nieuwste **[release](../../releases/latest)**.
2. Dubbelklik en draaien maar. VLC is niet meer nodig.

> Windows SmartScreen kan de eerste keer waarschuwen, omdat de exe niet ondertekend is:
> kies *Meer info* → *Toch uitvoeren*.

## Linux

Eenmalig de systeempakketten installeren (Debian/Ubuntu):

```sh
sudo apt install python3 python3-venv python3-tk python3-gi gir1.2-gstreamer-1.0 \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
  gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-pulseaudio
```

Download de broncode van de nieuwste release (of `git clone`) en start:

```sh
bash gloeibuis.sh
```

De eerste keer maakt het script een `.venv-linux` aan en installeert de Python-pakketten.
De mediabediening op het vergrendelscherm is (nog) alleen voor Windows.

## Bediening

| | Muis | Toetsenbord |
|---|---|---|
| Afstemmen | naald slepen, afstemknop draaien, muiswiel | ← → (Shift = 1 MHz) |
| Volgende / vorige zender | ZOEK ▶ / ◀ ZOEK | Page Up / Page Down, mediatoetsen |
| Volume | volumeknop draaien of muiswiel erboven | ↑ ↓ |
| Golfband | FM / MG / KG | F / M / K |
| Aan / uit | UIT, of een golfband om aan te zetten | U |
| Meerdere zenders op één frequentie | WISSEL | spatiebalk |
| Muziekherkenning aan / uit | ♪ | H |
| Herkend nummer kopiëren / opzoeken | klik op de ♪-regel op het kaartje | |
| Logboek met herkende nummers | via de ♪-regel | L |
| Favoriet afstemmen | knopje 1 t/m 5 | 1 t/m 5 |
| Favoriet opslaan | knopje 1 t/m 5 vasthouden | Ctrl + 1 t/m 5 |
| Favoriet vervangen / wissen | rechtsklik op het knopje | |
| Venster verplaatsen | het hout vastpakken en slepen | |
| Groter / kleiner (50% tot schermvullend) | een rand of hoek van de kast slepen (of het koperen hoekje rechtsonder) | Ctrl + / Ctrl − (Ctrl 0 = normaal), Ctrl + muiswiel |
| Schermvullend aan / uit (de radio staat dan in een Achterhoeks weiland, met een piratenmast en een boerderij waar stiekem iemand platen draait) | het ▢-knopje, of dubbelklik op het hout | F11 (Esc = terug) |

## Zelf draaien vanaf de broncode (Windows)

Benodigd: [Python](https://www.python.org/) 3.10 of nieuwer (getest met 3.15).

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python gloeibuis.py
```

Zelf een exe bouwen: dubbelklik `build_exe.bat` (gebruikt `.venv` als die er is).
Het resultaat komt in `program\DeGloeibuis.exe`.

## Hoe zit het in elkaar?

```
gloeibuis.py        start de radio: koppelt de engine aan de GUI
gloeibuis.sh        starter voor Linux
engine/             alles zonder scherm
  scraper.py          zenderlijst van geheimezender.com (+ .pls-afspeellijsten volgen)
  piratenfm.py        zenderlijst van piraten.fm (de JSON-API achter hun app)
  catalog.py          beide lijsten samenvoegen en de beste stream kiezen
  monitor.py          ververst de lijst elke minuut op de achtergrond
  tuner.py            welke zender pakt de naald op?
  audio.py            geluid (zender + ruis), in een eigen thread
  audio_players.py    de spelers zelf: Windows-mediaspeler of GStreamer (Linux)
  media_controls.py   Windows-mediabediening (vergrendelscherm, mediatoetsen)
  recognizer.py       welk nummer speelt er? (♪-toets, via Shazam)
  places.py           streek opzoeken bij een plaatsnaam
  presets.py          de favorietenknopjes 1 t/m 5
  songlog.py          het logboek met herkende nummers
  userdata.py         waar favorieten, logboek en de laatste zender staan
                      (%LOCALAPPDATA%\DeGloeibuis of ~/.local/share/gloeibuis)
  noise.py, artwork.py  ruis, hoesje en icoon, gemaakt in code
gui/                de radio zelf (tkinter-canvas)
```

## Disclaimer

De Gloeibuis is een hobbyproject en heeft **niets te maken met** Geheimezender.com, Piraten.FM
of de zenders zelf. Het programma speelt alleen af wat die sites openbaar online zetten: het
zendt niets uit en slaat niets op. Alle namen, streams en gegevens zijn van hun eigenaren.
Werken de sites op een dag anders, dan kan het nodig zijn de app bij te werken.

## Licentie

[GNU General Public License v3.0](LICENSE): je mag het gebruiken, aanpassen en delen.
Verspreid je een aangepaste versie, dan moet die ook open source zijn onder de GPL.

Copyright © 2026 Frietvorkje
