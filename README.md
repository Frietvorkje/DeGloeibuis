# ☠ Etherpiraat

**Een ouderwetse buizenradio voor Nederlandse piratenzenders**, Achterhoekse editie.
Draai aan de knop, zoek door de ruis en stuit op de zenders die nu in de lucht zijn.

![Etherpiraat](docs/screenshot.png)

Etherpiraat haalt elke minuut de live streams op van
[geheimezender.com](https://geheimezender.com) en [piraten.fm](https://piraten.fm) en zet
ze op hun eigen frequentie op de afstemschaal. Tussen de zenders hoor je ruis, net als vroeger.

## Wat kan het?

- 📻 **Afstemmen zoals op een echte radio**: sleep de rode naald, draai aan de afstemknop of gebruik
  het muiswiel. FM in stappen van 0,1 MHz, plus middengolf (MG) en korte golf (KG).
- 🔎 **ZOEK ◀ ▶**: de naald zoekt door de ruis naar de vorige of volgende zender.
- 🟢 **Afstemoog**: het groene 'magische oog' sluit zich als je goed op een zender zit.
- 🗂 **Zenderkaartje** met de naam, frequentie, regio, het verzoeknummer en het aantal luisteraars.
- 🔀 **Twee bronnen in één**: staat een zender op allebei de sites, dan krijg je hem één keer,
  van Geheimezender, tenzij Piraten.FM duidelijk betere geluidskwaliteit heeft.
- 🔒 **Windows-mediabediening**: pauze, vorige en volgende vanaf het vergrendelscherm,
  de volume-pop-up en de mediatoetsen op je toetsenbord.
- 🪵 **Geen saai venster**: de radio zelf is het venster. Sleep hem aan het hout over je bureaublad.

## Downloaden

1. Installeer **[VLC media player](https://www.videolan.org/vlc/)** (64-bit). Etherpiraat speelt het geluid af via VLC.
2. Download `Etherpiraat.exe` bij de nieuwste **[release](../../releases/latest)**.
3. Dubbelklik en draaien maar.

> Windows SmartScreen kan de eerste keer waarschuwen, omdat de exe niet ondertekend is:
> kies *Meer info* → *Toch uitvoeren*.

## Bediening

| | Muis | Toetsenbord |
|---|---|---|
| Afstemmen | naald slepen, afstemknop draaien, muiswiel | ← → (Shift = 1 MHz) |
| Volgende / vorige zender | ZOEK ▶ / ◀ ZOEK | Page Up / Page Down, mediatoetsen |
| Volume | volumeknop draaien of muiswiel erboven | ↑ ↓ |
| Golfband | FM / MG / KG | F / M / K |
| Aan / uit | UIT, of een golfband om aan te zetten | U |
| Meerdere zenders op één frequentie | WISSEL | spatiebalk |
| Venster verplaatsen | het hout vastpakken en slepen | |

## Zelf draaien vanaf de broncode

Benodigd: Windows, [Python](https://www.python.org/) 3.10 of nieuwer (getest met 3.15) en VLC (64-bit).

```bat
pip install -r requirements.txt
python etherpiraat.py
```

Zelf een exe bouwen: dubbelklik `build_exe.bat`. Het resultaat komt in `program\Etherpiraat.exe`.

## Hoe zit het in elkaar?

```
etherpiraat.py      start de radio: koppelt de engine aan de GUI
engine/             alles zonder scherm
  scraper.py          zenderlijst van geheimezender.com (+ .pls-afspeellijsten volgen)
  piratenfm.py        zenderlijst van piraten.fm (de JSON-API achter hun app)
  catalog.py          beide lijsten samenvoegen en de beste stream kiezen
  monitor.py          ververst de lijst elke minuut op de achtergrond
  tuner.py            welke zender pakt de naald op?
  audio.py            geluid via VLC (zender + ruis), in een eigen thread
  media_controls.py   Windows-mediabediening (vergrendelscherm, mediatoetsen)
  noise.py, artwork.py  ruis, hoesje en icoon, gemaakt in code
gui/                de radio zelf (tkinter-canvas)
```

## Disclaimer

Etherpiraat is een hobbyproject en heeft **niets te maken met** Geheimezender.com, Piraten.FM
of de zenders zelf. Het programma speelt alleen af wat die sites openbaar online zetten: het
zendt niets uit en slaat niets op. Alle namen, streams en gegevens zijn van hun eigenaren.
Werken de sites op een dag anders, dan kan het nodig zijn de app bij te werken.

## Licentie

[GNU General Public License v3.0](LICENSE): je mag het gebruiken, aanpassen en delen.
Verspreid je een aangepaste versie, dan moet die ook open source zijn onder de GPL.

Copyright © 2026 Frietvorkje
