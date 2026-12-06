from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chairside.normalisierung import finde_flaechen, flaechen_passen, ist_gueltige_fdi, normalisiere
from chairside.normalisierung.zahlen import ZAHLWORT

GUELTIG = [f"{q}{p}" for q in range(1, 5) for p in range(1, 9)] + [
    f"{q}{p}" for q in range(5, 9) for p in range(1, 6)
]
WORT_FUER = {v: k for k, v in ZAHLWORT.items() if "ue" not in k and "ss" not in k and not k.startswith("ein")}
WORT_FUER.update({v: k for k, v in ZAHLWORT.items() if k.startswith("einund")})
EINZEL = {1: "eins", 2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs", 7: "sieben", 8: "acht"}
POS = {
    1: "Einser",
    2: "Zweier",
    3: "Dreier",
    4: "Vierer",
    5: "Fünfer",
    6: "Sechser",
    7: "Siebener",
    8: "Achter",
}
LAGE = {1: ("oben", "rechts"), 2: ("oben", "links"), 3: ("unten", "links"), 4: ("unten", "rechts")}
ADJ = {"oben": "obere", "unten": "untere", "links": "linke", "rechts": "rechte"}


def zaehne(text: str) -> list[list[str]]:
    return [a.kandidaten for a in normalisiere(text)[1] if a.typ == "zahn"]


def sprechweisen(nummer: str) -> list[str]:
    q, p = int(nummer[0]), int(nummer[1])
    formen = [
        f"Zahn {nummer} hat Karies",
        f"auf {WORT_FUER[int(nummer)]} ist die Füllung undicht",
        f"{EINZEL[q]} {EINZEL[p]} hat eine Füllung",
        f"{EINZEL[q]}-{EINZEL[p]}",
        f"{nummer}er distal",
    ]
    if q <= 4:
        v, h = LAGE[q]
        formen += [
            f"der {POS[p]} {v} {h} ist kariös",
            f"der {ADJ[h]} {ADJ[v]} {POS[p]}",
            f"{v} {h} der {POS[p]}",
        ]
    return formen


@given(st.sampled_from([z for z in GUELTIG if int(z[0]) <= 4]))
def test_jede_eindeutige_sprechweise_liefert_genau_die_nummer(nummer: str) -> None:
    for text in sprechweisen(nummer):
        assert zaehne(text) == [[nummer]], text


@given(st.integers(1, 8), st.sampled_from(["", "oben", "unten", "links", "rechts"]))
def test_ohne_quadrant_nie_geraten(position: int, teil: str) -> None:
    text = f"der {POS[position]} {teil} hat Karies".replace("  ", " ")
    erg = zaehne(text)
    assert len(erg) == 1
    assert len(erg[0]) >= 2
    assert all(int(k[1]) == position for k in erg[0])


@pytest.mark.parametrize(
    "text",
    [
        "Kommen Sie in drei vier Tagen wieder",
        "vor zwölf Jahren",
        "um 11 Uhr",
        "36 Grad Fieber",
        "eine Karpule, zwei Ampullen",
        "seit zwei Monaten ein Blutdruckmittel",
        "Das kostet 45 Euro",
        "sechsundzwanzig Jahre alt",
    ],
)
def test_keine_zahnnummer_ohne_zahn(text: str) -> None:
    assert zaehne(text) == []


def test_milchzahn() -> None:
    assert zaehne("beim Milchzahn unten rechts der Vierer") == [["84"]]


def test_zahlwoerter_werden_ziffern() -> None:
    assert normalisiere("sechsunddreißig MOD")[0] == "36 MOD"
    assert normalisiere("Eine Füllung")[0] == "Eine Füllung"


def test_gueltigkeit() -> None:
    assert ist_gueltige_fdi("36") and ist_gueltige_fdi("85")
    assert not ist_gueltige_fdi("19") and not ist_gueltige_fdi("86") and not ist_gueltige_fdi("90")


@pytest.mark.parametrize(
    ("text", "erwartet"),
    [
        ("mesial-okklusal", ["M", "O"]),
        ("mesial und okklusal", ["M", "O"]),
        ("mesiookklusal-distal", ["M", "O", "D"]),
        ("MOD", ["M", "O", "D"]),
        ("M-O", ["M", "O"]),
        ("bukkal", ["B"]),
        ("palatinal", ["L"]),
    ],
)
def test_flaechen(text: str, erwartet: list[str]) -> None:
    assert [a.kandidaten for a in finde_flaechen(text)] == [erwartet]


def test_flaechen_getrennt_durch_text() -> None:
    assert [a.kandidaten for a in finde_flaechen("mesial ist alles gut, aber distal Karies")] == [
        ["M"],
        ["D"],
    ]


def test_flaechen_passen() -> None:
    assert flaechen_passen("36", ["M", "O"])
    assert not flaechen_passen("11", ["O"])
    assert flaechen_passen("11", ["I", "M"])
    assert not flaechen_passen("46", ["I"])
    assert not flaechen_passen("36", ["M", "M"])
