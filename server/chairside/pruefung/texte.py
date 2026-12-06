"""Stoppwörter und Synonyme für die Belegdeckung (V3). Mit der Praxis erweitern."""

STOPPWOERTER = frozenset(
    [
        "der",
        "die",
        "das",
        "den",
        "dem",
        "des",
        "ein",
        "eine",
        "einer",
        "eines",
        "einem",
        "einen",
        "und",
        "oder",
        "aber",
        "auch",
        "auf",
        "an",
        "am",
        "im",
        "in",
        "ist",
        "sind",
        "war",
        "wird",
        "wurde",
        "werden",
        "hat",
        "haben",
        "mit",
        "ohne",
        "von",
        "vom",
        "zu",
        "zum",
        "zur",
        "für",
        "bei",
        "nach",
        "vor",
        "über",
        "unter",
        "nicht",
        "kein",
        "keine",
        "sehr",
        "noch",
        "schon",
        "dann",
        "so",
        "wie",
        "als",
        "es",
        "er",
        "sie",
        "wir",
        "ihr",
        "ich",
        "du",
        "man",
        "sich",
        "dass",
        "da",
        "hier",
        "zahn",
        "zähne",
        "patient",
        "patientin",
        "wieder",
        "bitte",
    ]
)

SYNONYME: dict[str, tuple[str, ...]] = {
    "füllung": ("plombe", "gefüllt", "füllen"),
    "extraktion": ("ziehen", "gezogen", "raus", "entfernen", "entfernt"),
    "anästhesie": ("spritze", "betäubung", "betäuben", "anästhesieren"),
    "leitungsanästhesie": ("leitung", "spritze", "betäubung"),
    "infiltrationsanästhesie": ("infiltration", "spritze", "betäubung"),
    "undicht": ("dicht", "leck", "kaputt", "rand"),
    "karies": ("loch", "kariös"),
    "schmerzen": ("weh", "schmerz", "tut", "zieht"),
    "kontrolle": ("kontrollieren", "anschauen", "schauen"),
    "einverstanden": ("passt", "ok", "okay", "gut", "ja"),
    "wochen": ("woche",),
    "möglich": ("kann", "können", "eventuell"),
    "empfindlich": ("empfindlichkeit", "weh"),
    "kälte": ("kalt", "kaltem", "kälteempfindlich"),
}

ZIFFERN_WORT = {
    1: "eins",
    2: "zwei",
    3: "drei",
    4: "vier",
    5: "fünf",
    6: "sechs",
    7: "sieben",
    8: "acht",
    9: "neun",
}

# Verben, mit denen das Modell einen Auftrag formuliert ("Kostenvoranschlag erstellen"). Sie zählen bei
# Aufgaben nicht für die Belegdeckung (V3), weil sie nichts Inhaltliches behaupten.
AUFTRAGSVERBEN = frozenset(
    ["erstellen", "machen", "vereinbaren", "schicken", "senden", "ausstellen", "vorbereiten", "anrufen",
     "zurückrufen", "bestellen", "einplanen", "ausmachen", "termin", "folgetermin", "auftrag"]
)  # fmt: skip

# Wörter, die eine Kurzfassung als Überblick braucht, ohne etwas zu behaupten (V15).
KURZFASSUNG_META = frozenset(
    ["aufgeklärt", "aufklärung", "besprochen", "heute", "behandlung", "behandelt", "zusätzlich", "sowie",
     "erfolgt", "dokumentiert"]
)  # fmt: skip
