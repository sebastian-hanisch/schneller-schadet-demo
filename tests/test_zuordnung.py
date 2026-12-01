"""Zuordnung der Zufallszahlen und Verkürzen: jede Regel einzeln, dann die Zusage „dieselben Zahlen, andere Zuordnung“."""

import pytest

import ssn_constants as C
import ssn_evaluation as E
from ssn_simulation import simuliere
from ssn_zuordnung import Auswahl, Zahlen, kuerze_wert, kuerzen, zahl_fuer


@pytest.mark.parametrize("regel,erwartet", [
    ("auftrag", ("k1", 4)), ("bedienung", ("folge", 7)), ("kran", ("kran2", 3)), ("station", ("kran2", 3))])
def test_zahl_fuer_waehlt_die_verlangte_zahl(regel, erwartet):
    assert zahl_fuer(regel, ("k1", 4), 7, ("kran2", 3)) == erwartet


def test_zahl_fuer_unbekannte_regel():
    with pytest.raises(ValueError):
        zahl_fuer("zufall", ("job", 0), 0, ("kran1", 0))


@pytest.mark.parametrize("alt,faktor,teiler,neu", [
    (8, 75, 100, 6), (6, 34, 100, 2), (1, 30, 100, 1), (3, 30, 100, 1), (10, 30, 100, 3), (7, 95, 100, 6),
    (1000, 500_000, 1_000_000, 500), (1000, 999_999, 1_000_000, 999)])
def test_kuerze_wert_rundet_ab_mindestens_ein_tick(alt, faktor, teiler, neu):
    assert kuerze_wert(alt, faktor, teiler) == neu


def test_kuerzen_ist_monoton_und_nie_laenger():
    """Fehlerklasse „Rundung erzeugt Scheinfunde“: aus alt <= alt' folgt neu <= neu', und neu <= alt."""
    for faktor in range(C.FAKTOR_MIN, C.FAKTOR_MAX + 1):
        werte = [kuerze_wert(v, faktor, 100) for v in range(1, 400)]
        assert werte == sorted(werte) and all(n <= v for n, v in zip(werte, range(1, 400)))


def test_kuerzen_aendert_nur_die_ausgewaehlten_plaetze_und_nicht_das_original():
    z = Zahlen({"x": [100] * 6, "y": [100] * 6}, {"y": [500_000, 600_000, 700_000, 800_000, 900_000, 999_999]})
    eine = kuerzen(z, Auswahl(stellen=(("x", 2),)), 30)
    assert eine.werte == {"x": [100, 100, 30, 100, 100, 100], "y": [100] * 6}
    jede_zweite = kuerzen(z, Auswahl(reihen=(("x", 1, 2),)), 70)
    assert jede_zweite.werte["x"] == [100, 70, 100, 70, 100, 70]
    alle = kuerzen(z, Auswahl(einzeln=("y",)), 30)                      # der Faktor-Regler wirkt hier nicht
    assert alle.werte["y"] == [50, 60, 70, 80, 90, 99] and alle.werte["x"] == [100] * 6
    assert z.werte == {"x": [100] * 6, "y": [100] * 6}


def _neue_dauern_je_balken(p):
    """{(Station im Ausgangslauf, Auftrag): (alte, neue Dauer der Zahl, die dort stand)} unter der gewählten Zuordnung."""
    ergebnis = {}
    for b in p.basis.bearbeitungen:
        strom, platz = E.platz_unter_regel(p.einstellung.regel, b)
        ergebnis[(b.station, b.auftrag)] = (p.zahlen_basis.werte[strom][platz], p.zahlen_schnell.werte[strom][platz])
        assert p.zahlen_basis.werte[strom][platz] == b.ende - b.start
    return ergebnis


@pytest.mark.parametrize("anlage,andere", [("A1", "bedienung"), ("A2", "kran")])
@pytest.mark.parametrize("umfang", ["eine", "alle"])
def test_gleiche_zahlen_gleiche_verkuerzung_in_beiden_zuordnungen(anlage, andere, umfang):
    """Beide Zuordnungen geben jeder Bearbeitung des Ausgangslaufs dieselbe alte und dieselbe neue Dauer."""
    for seed in range(1, 25):
        paare = []
        for regel in ("auftrag", andere):
            e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                              umfang=umfang, nummer=1 + seed % 40, n=60)
            paare.append(E.rechne_paar(e, seed))
        assert paare[0].basis.abgaenge == paare[1].basis.abgaenge
        assert _neue_dauern_je_balken(paare[0]) == _neue_dauern_je_balken(paare[1]), seed


@pytest.mark.parametrize("anlage,regel,verhalten", [
    ("A1", "auftrag", "abweisen"), ("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A2", "kran", "abweisen"),
    ("A3", "station", "abweisen"), ("A4", "station", "abweisen"), ("A5", "station", "abweisen"), ("A5", "station", "anhalten")])
def test_abgeleitete_zahlen_ergeben_denselben_ausgangslauf(anlage, regel, verhalten):
    for seed in range(1, 41):
        e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                          voll=verhalten, n=70)
        p = E.rechne_paar(e, seed)
        nochmal = simuliere(anlage, regel, p.zahlen_basis, p.plan, halt=E.halt_basis(e), verhalten=verhalten)
        assert [(b.station, b.auftrag, b.start, b.ende) for b in nochmal.bearbeitungen] == [
            (b.station, b.auftrag, b.start, b.ende) for b in p.basis.bearbeitungen], seed
        assert nochmal.abgaenge == p.basis.abgaenge and nochmal.abgewiesen == p.basis.abgewiesen


def test_zum_kran_haengt_die_erweiterung_an_eigenen_stroemen():
    """Braucht ein Kran im verkürzten Lauf mehr Zahlen als im Ausgangslauf, kommen sie aus seinem eigenen Zusatzstrom."""
    e = E.Einstellung("A2", zu_a2="kran", umfang="gruppe", gruppe="kran1", faktor=30, n=60)
    p = E.rechne_paar(e, 3)
    je_kran = [sum(b.station == k for b in p.basis.bearbeitungen) for k in (0, 1)]
    schnell = [sum(b.station == k for b in p.schnell.bearbeitungen) for k in (0, 1)]
    assert sum(je_kran) == sum(schnell) == 60 and schnell[0] > je_kran[0]
    from ssn_zufall import ziehe_ticks
    ext = ziehe_ticks(3, C.ZWECK_ERWEITERUNG_KRAN[0], 2.0 * C.TICKS_JE_MIN, 5)
    assert p.zahlen_basis.werte["kran1"][je_kran[0]:je_kran[0] + 5] == ext


@pytest.mark.parametrize("anlage", ["A1", "A2", "A5"])
def test_ankunftsabstaende_kuerzen_laesst_alle_bearbeitungszahlen(anlage):
    e = E.Einstellung(anlage, ziel="ankunft", umfang="alle", n=60)
    p = E.rechne_paar(e, 5)
    for name, werte in p.zahlen_schnell.werte.items():
        if name.startswith("a"):
            assert werte != p.zahlen_basis.werte[name] and all(n <= a for n, a in zip(werte, p.zahlen_basis.werte[name]))
        else:
            assert werte == p.zahlen_basis.werte[name], name


@pytest.mark.parametrize("anlage", list(C.ANLAGEN))
def test_bearbeitung_kuerzen_laesst_alle_ankunftsabstaende(anlage):
    p = E.rechne_paar(E.Einstellung(anlage, umfang="alle", n=60), 5)
    for name, werte in p.zahlen_schnell.werte.items():
        if name.startswith("a"):
            assert werte == p.zahlen_basis.werte[name], name
        assert all(n <= a for n, a in zip(werte, p.zahlen_basis.werte[name]))


def test_nummer_wird_auf_die_vorhandenen_bearbeitungen_begrenzt():
    e = E.Einstellung("A3", nummer=40, gruppe="kai1", n=50)
    p = E.rechne_paar(e, 1)
    kai1 = [b for b in p.basis.bearbeitungen if b.station == 0]
    assert len(kai1) < 40 and p.nummer == len(kai1) and p.ziel_bearbeitung == kai1[-1]
