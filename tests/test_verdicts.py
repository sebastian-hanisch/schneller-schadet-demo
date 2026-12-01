"""Verdikte an von Hand gesetzten Werten: jeder Zweig, Einzahl und Mehrzahl bei 0, 1 und mehr, jede Zahl im Text."""

import pytest

import ssn_evaluation as E
from ssn_pruefer import ZeugeC, ZeugeM

NACHWEIS = E.Beweis("Rekursion", "Grund.", "Bedingung X")
SATZ = E.Beweis("Satz", "Grund S.", "Bedingung Y")


# ---------------------------------------------------------------- drei Zustände der Häufigkeit


@pytest.mark.parametrize("zaehlung,nachweis,zustand", [
    (0, None, "nicht gesehen"), (1, None, "kommt vor"), (7, None, "kommt vor"), (0, NACHWEIS, "ausgeschlossen"),
    (1, NACHWEIS, "widerspruch")])
def test_drei_zustaende_und_widerspruch(zaehlung, nachweis, zustand):
    assert E.zustand(zaehlung, nachweis) == zustand


def test_kommt_vor_mit_anteil_und_einzahl_mehrzahl():
    art, text = E.verdict_haeufigkeit("abgang", 1, 2000, None)
    assert art == "warning" and "kommt vor" in text and "0,1 % der Paare (in 1 Paar von 2 000)" in text
    art, text = E.verdict_haeufigkeit("auftrag", 379, 2000, None)
    assert "19,0 %" not in text and "18,9 % der Paare (in 379 Paaren von 2 000)" in text and "Auftrag wird später fertig" in text


def test_nicht_gesehen_ist_ausdruecklich_kein_beweis():
    art, text = E.verdict_haeufigkeit("durchlauf", 0, 2000, None)
    assert art == "info" and "in 2 000 Paaren nicht gesehen" in text and "kein Beweis" in text and "ausgeschlossen" not in text


def test_ausgeschlossen_nennt_art_und_voraussetzung():
    art, text = E.verdict_haeufigkeit("abgang", 0, 2000, NACHWEIS)
    assert art == "success" and "ausgeschlossen** (Rekursion; Voraussetzung: Bedingung X). Grund." in text and "0 von 2 000" in text
    assert "(Satz; Voraussetzung: Bedingung Y)" in E.verdict_haeufigkeit("abgang", 0, 2000, SATZ)[1]


def test_widerspruch_ist_ein_fehler():
    art, text = E.verdict_haeufigkeit("abgang", 3, 2000, NACHWEIS)
    assert art == "error" and "Widerspruch" in text and "3 von 2 000" in text


def test_jeder_nachweis_nennt_eine_voraussetzung():
    for anlage, regel, verhalten in [("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A4", "station", "abweisen"),
                                     ("A5", "station", "abweisen"), ("A5", "station", "anhalten")]:
        for ziel in ("bedienung", "ankunft"):
            for groesse in E.GROESSEN:
                b = E.beweis(anlage, regel, verhalten, ziel, groesse)
                if b:
                    assert b.art in ("Satz", "Rekursion") and len(b.voraussetzung) > 5 and b.grund


# ---------------------------------------------------------------- das gezeigte Paar


@pytest.mark.parametrize("anzahl,wort", [(1, "1 Abgang kommt später"), (3, "3 Abgänge kommen später")])
def test_paar_spaetere_abgaenge(anzahl, wort):
    art, text = E.verdict_paar(anzahl, 126000, 5, 200000, 2, None, True, "bedienung")
    assert art == "warning" and wort in text and "um 2,10 min" in text and "kürzeren Bearbeitungszeiten" in text
    assert "Vorher fällt eine Wahl anders aus" in text


def test_paar_ohne_wahl_und_bei_ankuenften():
    art, text = E.verdict_paar(2, 60000, 0, 0, 0, None, False, "ankunft")
    assert "kürzeren Ankunftsabstände" in text and "Vorher fällt" not in text


@pytest.mark.parametrize("anzahl,wort", [(1, "aber 1 Auftrag wird später fertig"), (6, "aber 6 Aufträge werden später fertig")])
def test_paar_nur_auftraege_spaeter(anzahl, wort):
    art, text = E.verdict_paar(0, 0, anzahl, 219600, 9, NACHWEIS, True, "bedienung")
    assert art == "warning" and wort in text and "um 3,66 min" in text and "heißt nicht „kein Lkw später“" in text


@pytest.mark.parametrize("frueher,wort", [(1, "1 Abgang kommt früher"), (150, "150 Abgänge kommen früher")])
def test_paar_nichts_spaeter(frueher, wort):
    art, text = E.verdict_paar(0, 0, 0, 0, frueher, None, False, "bedienung")
    assert art == "success" and wort in text and "einzelnes Paar" in text


@pytest.mark.parametrize("anzahl,wort", [(1, "aber 1 vorher bedienter Lkw wird abgewiesen"), (4, "aber 4 vorher bediente Lkw werden abgewiesen")])
def test_paar_nur_neu_abgewiesene(anzahl, wort):
    # Kein bedienter Lkw wird später, aber ein vorher bedienter fällt weg: das darf nicht grün als „Nichts wird später“ erscheinen.
    art, text = E.verdict_paar(0, 0, 0, 0, 7, None, True, "bedienung", anzahl)
    assert art == "warning" and wort in text and "Nichts wird später" not in text


def test_paar_ohne_jede_aenderung():
    art, text = E.verdict_paar(0, 0, 0, 0, 0, None, False, "bedienung")
    assert art == "info" and "ändert sich kein Abgang" in text


def test_paar_widerspruch_zum_nachweis():
    assert E.verdict_paar(1, 5, 1, 5, 0, NACHWEIS, True, "bedienung")[0] == "error"


# ---------------------------------------------------------------- geänderte Wahl


def test_wahlen_alle_zweige():
    art, text = E.verdict_wahlen(0, 0, 2000, 2000)
    assert art == "info" and "Kein Paar mit späterem" in text and "In 2 000 von 2 000 Paaren" in text
    assert "in dem 1 betroffenen Paar" in E.verdict_wahlen(1, 0, 5, 2000)[1]
    assert "in allen 417 betroffenen Paaren" in E.verdict_wahlen(417, 0, 1484, 2000)[1]
    art, text = E.verdict_wahlen(417, 2, 1484, 2000)
    assert art == "error" and "In 2 Paaren" in text


# ---------------------------------------------------------------- Prüfer


def test_pruefer_verstoss_ist_ein_nachweis():
    art, text = E.verdict_pruefer(ZeugeM("gleich", (), ()), None, False, None, 3, 16)
    assert art == "warning" and "(M) ist verletzt" in text and "sagt der Satz nicht" in text


@pytest.mark.parametrize("zustaende,wort", [(1, "in 1 Zustand geprüft"), (3, "in 3 Zuständen geprüft")])
def test_pruefer_c_im_ganzen_raum(zustaende, wort):
    art, text = E.verdict_pruefer(None, None, True, None, zustaende, 16)
    assert art == "success" and wort in text


def test_pruefer_bis_laenge_ist_kein_beweis():
    art, text = E.verdict_pruefer(None, None, False, None, 5001, 14)
    assert art == "info" and "Bis Länge 14 kein Verstoß" in text and "kein Beweis" in text and "(C) ist verletzt" not in text
    art, text = E.verdict_pruefer(None, ZeugeC((), "a", "b"), True, ZeugeC((), "a", "b"), 9, 11)
    assert art == "info" and "(C) ist verletzt; (M) kann trotzdem gelten" in text


# ---------------------------------------------------------------- Tabellen


def _zeile(modell, m_verletzt, system, faustregel, ereignis=None, mit_ankunft=True):
    werte = {"system": dict(zip(("eine", "uhr", "alle"), system)),
             "ereignis": dict(zip(("eine", "uhr", "alle"), ereignis or system))}
    return {"modell": modell, "m_verletzt": m_verletzt, "faustregel": faustregel, "bedienung": werte,
            "ankunft": werte if mit_ankunft else None}


def test_tabelle_zaehlt_modelle_und_faustregel():
    zeilen = [_zeile("a", False, (0, 0, 0), True), _zeile("b", True, (0, 0, 0), True, (1, 0, 0)),
              _zeile("c", True, (0, 3, 0), False), _zeile("d", False, (0, 0, 0), False, mit_ankunft=False)]
    art, text = E.verdict_tabelle(zeilen, "bedienung", "system")
    assert art == "success" and "kam in 2 von 2 Modellen nichts später" in text
    assert "ein späterer n-ter Systemabgang in 1 von 2 Modellen" in text and "bei 3 von 4 Modellen daneben" in text
    art, text = E.verdict_tabelle(zeilen, "bedienung", "ereignis")
    assert "irgendein späteres n-tes Ereignis in 2 von 2" in text and "bei 2 von 4" in text
    assert "kam in 1 von 1 Modellen" in E.verdict_tabelle(zeilen, "ankunft", "system")[1]


def test_tabelle_meldet_einen_bruch_des_satzes():
    assert E.verdict_tabelle([_zeile("a", False, (0.1, 0, 0), False)], "bedienung", "system")[0] == "error"


def test_mittel_zaehlt_gesicherte_vergleiche_und_nennt_den_knappsten():
    zeilen = [{"modell": "N", "varianten": [{"uhr": "k3", "rel": -0.25, "halbbreite": 0.21}]},
              {"modell": "A", "varianten": [{"uhr": "b1", "rel": -6.9, "halbbreite": 0.1}]}]
    art, text = E.verdict_mittel(zeilen)
    assert art == "success" and "In 2 von 2 Vergleichen" in text and "Modell N, k3, −0,25 ± 0,21 %" in text and "kein Satz" in text
    zeilen[0]["varianten"][0]["halbbreite"] = 0.3                      # Intervall berührt die Null
    art, text = E.verdict_mittel(zeilen)
    assert art == "warning" and "In 1 von 2 Vergleichen" in text


def test_gleichstaende_trennt_zeiten_und_zustaende():
    zeilen = [{"m_verletzt": False, "zeiten": 0.0, "zustaende": 98.0}, {"m_verletzt": False, "zeiten": 0.0, "zustaende": 0.0},
              {"m_verletzt": True, "zeiten": 92.0, "zustaende": 92.0}]
    art, text = E.verdict_gleichstaende(zeilen)
    assert art == "success" and "in 2 von 2 Modellen in keinem" in text and "in 1 von 1 Modellen" in text
    assert "trotzdem in 1 von 2 Modellen" in text
    zeilen[0]["zeiten"] = 1.0
    assert E.verdict_gleichstaende(zeilen)[0] == "error"


def test_gegenprobe():
    art, text = E.verdict_gegenprobe(True, 150, "Weg X")
    assert art == "success" and "150 Abgänge" in text and "Weg X" in text
    assert E.verdict_gegenprobe(False, 150, "Weg X")[0] == "error"


# ---------------------------------------------------------------- Zahlenformat


def test_zahlen_in_deutscher_schreibweise():
    assert E.zahl(1234.5) == "1 234,5" and E.zahl(-0.25, 2, True) == "−0,25" and E.zahl(2, 0, True) == "+2"
    assert E.prozent(18.94) == "18,9 %" and E.minuten(90000) == "1,50 min"
