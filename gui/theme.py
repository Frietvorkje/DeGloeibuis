"""Colours, fonts and the (Achterhoekse) texts of the radio."""

# ---- colours ----
WALL = "#1a130f"
WOOD_DARK = "#3a1b0a"
WOOD_MID = "#6b3815"
WOOD_LIGHT = "#9a5a28"
BRASS = "#c49a4c"
BRASS_DARK = "#6e5024"
BRASS_LIGHT = "#ecd08a"
IVORY = "#efe3c4"
IVORY_PRESSED = "#d4c398"
IVORY_SHADE = "#a8946a"
CLOTH = "#b89a68"
CLOTH_DARK = "#9c7f50"
BAKELITE = "#2a170c"
BAKELITE_MID = "#4b2d19"
BAKELITE_LIGHT = "#7d573a"
DIAL_ON_EDGE = "#d4b46f"
DIAL_ON_CENTER = "#fcefc8"
DIAL_OFF_EDGE = "#3f382a"
DIAL_OFF_CENTER = "#5f5643"
INK = "#3b2611"
NEEDLE = "#c4231b"
MARKER = "#b3261e"
PAPER = "#f1e8cf"
TYPE_INK = "#2b2219"
STAMP_RED = "#b3261e"
STAMP_GREEN = "#2f6b2f"
STAMP_AMBER = "#9a6a12"
LAMP_POWER = "#ff7a2a"
LAMP_OK = "#5bd46d"
LAMP_BUSY = "#ffc53d"
LAMP_ERROR = "#ff3b30"
LAMP_OFF = "#3a1d12"

# ---- fonts (sizes are in base pixels, the canvas scales them) ----
SERIF = "Georgia"
TYPEWRITER = "Courier New"
SYMBOL = "Segoe UI Symbol"
SKULL = "☠"

# ---- texts ----
WINDOW_TITLE = "De Gloeibuis ☠ Achterhoekse piratenontvanger"
BRAND = "DE GLOEIBUIS"
BRAND_SUB = "Achterhoek  ·  Altied in de lucht  ·  Model GZ-1"

# Shown on the card while you're between stations (light Achterhoeks dialect).
NOISE_MESSAGES = (
    "Allene mar ruus... draai wieter!",
    "Hier is niks te heurn, joh.",
    "Kraak, piep, sjjjjj...",
    "Gin zender. Of steet de peilwagen in de straat?",
    "Effen wieter zoeken, d'r zit vast wat.",
    "Stille op de golf. Vrogger was 't drukker!",
    "Hier zit alleen de buurman met z'n bromfiets.",
)

POWER_OFF_TITLE = "Radio steet uut"
POWER_OFF_LINES = ("Druk op FM, MG of KG um an te zetten.", "", "")

STATIC_LEVEL = 0.40   # static volume relative to the volume knob

# Short codes for the dial when a name doesn't fit. Provinces use the usual codes;
# for the 'streken' there is no official list, so these are our own.
STREEK_CODES = {
    # provinces
    "drenthe": "DR", "flevoland": "FL", "friesland": "FR", "fryslan": "FR", "fryslân": "FR",
    "gelderland": "GE", "groningen": "GR", "limburg": "LI", "noord-brabant": "NB",
    "brabant": "NB", "noord-holland": "NH", "overijssel": "OV", "utrecht": "UT",
    "zeeland": "ZE", "zuid-holland": "ZH",
    # streken
    "achterhoek": "AH", "twente": "TW", "salland": "SL", "ijsselland": "IJ",
    "veluwe": "VL", "liemers": "LM", "betuwe": "BT", "rivierenland": "RL",
    "kop van overijssel": "KvO", "vechtdal": "VD", "noordoostpolder": "NOP",
    "westerkwartier": "WK", "oldambt": "OA", "ommelanden": "OM", "westerwolde": "WW",
    "stellingwerven": "SW", "west-friesland": "WF", "westfriesland": "WF",
    "het gooi": "GO", "gooi": "GO", "kempen": "KP", "peel": "PL", "de peel": "PL",
    "zeeuws-vlaanderen": "ZV", "hoeksche waard": "HW", "alblasserwaard": "AW",
}

