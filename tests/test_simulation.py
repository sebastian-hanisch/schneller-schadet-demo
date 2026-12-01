"""Jede Regel einzeln, dann die Mini-Instanzen M1 bis M4, M6 und M7 von Hand (Herleitung in conftest.py)."""

from collections import deque

import pytest
from conftest import auffuellen

import ssn_evaluation as E
import ssn_simulation as S
from ssn_zulaessig import klassen_aus_plan, pruefe_lauf
from ssn_zuordnung import Auswahl, kuerzen, leite_ab


def plan_der(lauf):
    return [(b.station, b.auftrag, b.start, b.ende) for b in sorted(lauf.bearbeitungen, key=lambda b: (b.start, b.station))]


# ---------------------------------------------------------------------- Regeln


def test_naechstes_ereignis_ist_zeit_dann_rang_dann_nummer():
    uhren = {(1, 0): (5, 1, 0), (0, 2): (5, 0, 2), (0, 1): (5, 0, 1), (0, 0): (6, 0, 0)}
    assert S.naechstes_ereignis(uhren) == (5, 0, 1)
    del uhren[(0, 1)]
    assert S.naechstes_ereignis(uhren) == (5, 0, 2)
    del uhren[(0, 2)]
    assert S.naechstes_ereignis(uhren) == (5, 1, 0)


def test_waehle_auftrag_nimmt_eil_vor_standard():
    assert S.waehle_auftrag((deque([1]), deque([0]))) == 0
    assert S.waehle_auftrag((deque(), deque([0]))) == 1


def test_waehle_kran_nimmt_die_kleinste_nummer():
    assert S.waehle_kran([1, 0]) == 0 and S.waehle_kran([1]) == 1


def test_waehle_rueckfahrt_zum_kai_mit_weniger_fahrzeugen():
    assert (S.waehle_rueckfahrt(2, 1), S.waehle_rueckfahrt(1, 2), S.waehle_rueckfahrt(1, 1)) == (1, 0, 0)


@pytest.mark.parametrize("belegt,frei", [(0, True), (1, True), (2, False)])
def test_annahme_quelle_und_blockieren_haengen_an_zwei_plaetzen(belegt, frei):
    assert S.annahme(belegt, 2) is frei and S.quelle_laeuft(belegt, 2) is frei and S.kran_hat_platz(belegt, 2) is frei


def test_ankunftsplan_nimmt_die_ersten_n_ueber_alle_quellen():
    plan = S.ankunftsplan([[7, 1000, 1000], [0, 2, 1000]], 3)
    assert plan.anzahl == (1, 2) and plan.nummern == ((2,), (0, 1))
    gleich = S.ankunftsplan([[5, 5, 5], [5, 5, 5]], 3)    # gleiche Zeiten: kleinere Quelle zuerst
    assert gleich.nummern == ((0, 2), (1,))
    assert plan.nummer(1, 1) == 1


# ---------------------------------------------------------------------- M1


def test_m1_basis(m1):
    zahlen, plan = m1
    lauf = S.simuliere("A1", "auftrag", zahlen, plan)
    assert plan_der(lauf) == [(0, 0, 0, 8), (0, 2, 8, 10), (0, 1, 10, 20)]
    assert lauf.abgaenge == [8, 10, 20]


def test_m1_zum_auftrag_ein_abgang_und_ein_auftrag_spaeter(m1):
    zahlen, plan = m1
    kurz = kuerzen(zahlen, Auswahl(stellen=(("k1", 0),)), 75)
    assert kurz.werte["k1"][0] == 6
    basis, lauf = S.simuliere("A1", "auftrag", zahlen, plan), S.simuliere("A1", "auftrag", kurz, plan)
    assert plan_der(lauf) == [(0, 0, 0, 6), (0, 1, 6, 16), (0, 2, 16, 18)]
    assert E.spaeter_nter_abgang(basis.abgaenge, lauf.abgaenge) == [(2, 6)]
    assert E.spaeter_auftrag(basis.fertig, lauf.fertig) == {2: 8}
    assert E.erste_geaenderte_wahl(basis, lauf) == ("reihenfolge", 1, 2, 1, 8, 6)


def test_m1_zur_n_ten_bedienung_kein_abgang_spaeter_aber_auftrag_c(m1):
    zahlen, plan = m1
    basis = S.simuliere("A1", "auftrag", zahlen, plan)
    abgeleitet = leite_ab(basis, zahlen, "bedienung", seed=1, laenge=12)
    assert abgeleitet.werte["folge"] == [8, 2, 10]
    assert S.simuliere("A1", "bedienung", abgeleitet, plan).abgaenge == basis.abgaenge
    lauf = S.simuliere("A1", "bedienung", kuerzen(abgeleitet, Auswahl(stellen=(("folge", 0),)), 75), plan)
    assert plan_der(lauf) == [(0, 0, 0, 6), (0, 1, 6, 8), (0, 2, 8, 18)]
    assert E.spaeter_nter_abgang(basis.abgaenge, lauf.abgaenge) == []
    assert E.spaeter_auftrag(basis.fertig, lauf.fertig) == {2: 8}
    # dieselbe Wahl ändert sich wie bei „zum Auftrag“, aber ohne späteren Abgang
    assert E.erste_geaenderte_wahl(basis, lauf) == ("reihenfolge", 1, 2, 1, 8, 6)


def test_m1_ein_ende_sieht_eine_ankunft_zum_selben_tick_nicht():
    """Vorrangregel in A1: Das Ende wird zuerst behandelt und sofort neu belegt; ein Eilauftrag zum selben Tick kommt zu spät."""
    zahlen = auffuellen({"a0": [8], "a1": [0, 2], "k0": [2], "k1": [8, 10]})
    plan = S.ankunftsplan([zahlen.werte["a0"], zahlen.werte["a1"]], 3)
    lauf = S.simuliere("A1", "auftrag", zahlen, plan)
    assert plan_der(lauf) == [(0, 0, 0, 8), (0, 1, 8, 18), (0, 2, 18, 20)]
    assert lauf.gleichstaende == 1


# ---------------------------------------------------------------------- M2


def test_m2_basis_gleich_fuer_beide_zuordnungen(m2):
    zahlen, plan = m2
    basis = S.simuliere("A2", "auftrag", zahlen, plan)
    assert plan_der(basis) == [(0, 0, 0, 4), (1, 1, 1, 7), (0, 2, 4, 6)]
    assert basis.abgaenge == [4, 6, 7]
    abgeleitet = leite_ab(basis, zahlen, "kran", seed=1, laenge=12)
    assert abgeleitet.werte["kran1"][:2] == [4, 2] and abgeleitet.werte["kran2"][:1] == [6]


def test_m2_zum_kran_dritter_abgang_spaeter(m2):
    zahlen, plan = m2
    basis = S.simuliere("A2", "auftrag", zahlen, plan)
    je_kran = auffuellen({"a0": [0, 1, 1], "kran1": [4, 2], "kran2": [6, 10]})
    assert S.simuliere("A2", "kran", je_kran, plan).abgaenge == basis.abgaenge
    lauf = S.simuliere("A2", "kran", kuerzen(je_kran, Auswahl(stellen=(("kran2", 0),)), 34), plan)
    assert plan_der(lauf) == [(0, 0, 0, 4), (1, 1, 1, 3), (1, 2, 3, 13)]
    assert lauf.abgaenge == [3, 4, 13]
    assert E.spaeter_nter_abgang(basis.abgaenge, lauf.abgaenge) == [(3, 6)]
    assert E.erste_geaenderte_wahl(basis, lauf) == ("kran", 2, 0, 1, 4, 3)


def test_m2_zum_auftrag_nichts_spaeter_trotz_geaenderter_wahl(m2):
    zahlen, plan = m2
    basis = S.simuliere("A2", "auftrag", zahlen, plan)
    kurz = kuerzen(zahlen, Auswahl(stellen=(("job", 1),)), 34)
    assert kurz.werte["job"][1] == 2
    lauf = S.simuliere("A2", "auftrag", kurz, plan)
    assert lauf.abgaenge == [3, 4, 5]
    assert E.spaeter_nter_abgang(basis.abgaenge, lauf.abgaenge) == [] and E.spaeter_auftrag(basis.fertig, lauf.fertig) == {}
    assert E.erste_geaenderte_wahl(basis, lauf) == ("kran", 2, 0, 1, 4, 3)     # nicht jede geänderte Wahl schadet


# ---------------------------------------------------------------------- M3, M4


def test_m3_frueherer_ankunft_wird_abgewiesen(m3):
    zahlen, plan = m3
    basis = S.simuliere("A5", "station", zahlen, plan)
    assert basis.abgaenge == [5, 9, 13, 24] and basis.abgewiesen == []
    kurz = kuerzen(zahlen, Auswahl(stellen=(("a0", 2),)), 34)
    assert kurz.werte["a0"][2] == 2
    schnell = S.simuliere("A5", "station", kurz, S.Plan((None,), plan.nummern), halt=S.Halt(4, frozenset(range(4))))
    assert schnell.abgaenge == [5, 9, 20, 120] and schnell.abgewiesen == [2]
    assert E.spaeter_nter_abgang(basis.abgaenge, schnell.abgaenge) == [(3, 7), (4, 96)]
    assert E.erste_geaenderte_wahl(basis, schnell) == ("annahme", 2, True, False, 8, 4)


def test_m3_mit_vier_ankuenften_endet_der_lauf_bei_drei_abgaengen(m3):
    zahlen, plan = m3
    kurz = kuerzen(zahlen, Auswahl(stellen=(("a0", 2),)), 34)
    assert S.simuliere("A5", "station", kurz, plan).abgaenge == [5, 9, 20]


def test_m4_ende_vor_ankunft_bei_gleichem_tick(m4):
    zahlen, plan = m4
    normal = S.simuliere("A5", "station", zahlen, plan)
    assert normal.abgewiesen == [] and normal.abgaenge == [5, 9, 13] and normal.gleichstaende == 1
    vertauscht = S.simuliere("A5", "station", zahlen, plan, rang_ende=1, rang_ankunft=0)
    assert vertauscht.abgewiesen == [2] and vertauscht.abgaenge == [5, 9]


def test_a5_angehalten_stellt_die_quelle_ab_und_wieder_an():
    """Bearbeitung 10, Abstände je 1: Ankünfte 1 und 2 füllen die Station; bei 11 geht Lkw 1, erst dann läuft der nächste Abstand."""
    zahlen = auffuellen({"a0": [1, 1, 1, 1], "station": [10, 10, 10, 10]})
    plan = S.ankunftsplan([zahlen.werte["a0"]], 4)
    lauf = S.simuliere("A5", "station", zahlen, plan, verhalten="anhalten")
    assert [lauf.ankunft[j] for j in range(4)] == [1, 2, 12, 22]
    assert lauf.abgaenge == [11, 21, 31, 41] and lauf.abgewiesen == [] and lauf.anhalten == 3
    assert S.simuliere("A5", "station", zahlen, plan).abgewiesen == [2, 3]      # derselbe Zahlensatz, abweisen


# ---------------------------------------------------------------------- M6, M7


def test_m6_gate_blockiert_und_rueckt_nach(m6):
    zahlen, plan = m6
    lauf = S.simuliere("A4", "station", zahlen, plan, protokoll=True)
    assert plan_der(lauf) == [(0, 0, 1, 2), (0, 1, 2, 3), (1, 0, 2, 12), (0, 2, 3, 4), (1, 1, 12, 13), (1, 2, 13, 14)]
    assert lauf.abgaenge == [12, 13, 14] and lauf.blockierungen == 1
    assert any("Gate blockiert" in z[1] for z in lauf.protokoll)


def test_m7_umlauf_rueckfahrt_und_vorrang_der_stationsnummer(m7):
    lauf = S.simuliere("A3", "station", m7, halt=S.Halt(2, frozenset()))
    assert lauf.abgaenge == [5, 7]
    assert [(art, k, w, t) for art, k, w, t in lauf.wahlen] == [("rueckfahrt", 0, 0, 5), ("rueckfahrt", 1, 1, 7)]
    assert lauf.fertig == {(0, 0): 5, (1, 0): 7} and lauf.ankunft[(0, 0)] == 0
    assert lauf.gleichstaende == 2


def test_m7_kuerzere_zeit_aendert_das_rueckfahrtziel(m7):
    basis = S.simuliere("A3", "station", m7, halt=S.Halt(2, frozenset()))
    kurz = kuerzen(m7, Auswahl(stellen=(("kai2", 0),)), 40)
    assert kurz.werte["kai2"][0] == 2
    schnell = S.simuliere("A3", "station", kurz, halt=S.Halt(2, frozenset(basis.fertig)))
    assert schnell.abgaenge[:2] == [4, 6]
    assert E.erste_geaenderte_wahl(basis, schnell) == ("rueckfahrt", 0, 0, 1, 5, 4)


def test_m8_ein_container_wird_nicht_mehr_fertig():
    """Beide Kaikräne brauchen 9, der Blockkran 2: Abgänge 11, 13, 20, 22, 29, 31. Braucht Kaikran 1 nur noch 1, kehrt fast jedes
    Fahrzeug zu ihm zurück. Der dritte Container von Kaikran 2 ist bis 32 nicht fertig, also sicher später als 31. Die Notbremse
    beendet den Lauf, sobald doppelt so viele Abgänge erreicht sind und die Uhr hinter 31 steht."""
    zahlen = auffuellen({"kai1": [9] * 60, "kai2": [9] * 60, "block": [2] * 60}, 60)
    basis = S.simuliere("A3", "station", zahlen, halt=S.Halt(6, frozenset()))
    assert basis.abgaenge == [11, 13, 20, 22, 29, 31] and basis.fertig[(1, 2)] == 31
    kurz = auffuellen({"kai1": [1] * 600, "kai2": [9] * 600, "block": [2] * 600}, 600)
    lauf = S.simuliere("A3", "station", kurz, halt=S.Halt(6, frozenset(basis.fertig), notfalls_nach=31))
    assert (1, 2) not in lauf.fertig and lauf.ende == 32 and len(lauf.abgaenge) == 15
    assert E.nie_fertig(basis, lauf) == {(1, 2): 1}
    assert E.spaeter_nter_abgang(basis.abgaenge, lauf.abgaenge) == []
    with pytest.raises(S.ZahlenErschoepft):          # ohne Notbremse liefe die Schleife, bis die 600 Zahlen verbraucht sind
        S.simuliere("A3", "station", kurz, halt=S.Halt(6, frozenset({(1, 2)})))


def test_a3_ohne_haltekriterium_ist_ein_fehler(m7):
    with pytest.raises(ValueError):
        S.simuliere("A3", "station", m7)


def test_zu_kurze_folge_wird_gemeldet():
    zahlen = auffuellen({"a0": [1, 1], "station": [4, 4]}, 2)
    with pytest.raises(S.ZahlenErschoepft):
        S.simuliere("A5", "station", zahlen, S.Plan((3,), ((0, 1, 2),)))


# ---------------------------------------------------------------------- Jede Wahlregel ändert mindestens eine Instanz


@pytest.mark.parametrize("name,ersatz,anlage", [
    ("waehle_auftrag", lambda schlangen: 1 if schlangen[1] else 0, "A1"),
    ("waehle_kran", lambda frei: max(frei), "A2"),
    ("waehle_rueckfahrt", lambda x, y: 1 if x >= y else 0, "A3"),
    ("annahme", lambda belegt, plaetze: True, "A5"),
    ("quelle_laeuft", lambda belegt, plaetze: True, "A5-anhalten"),
    ("kran_hat_platz", lambda belegt, plaetze: True, "A4"),
])
def test_jede_wahlregel_wirkt(monkeypatch, name, ersatz, anlage):
    """Wird die Regel durch eine andere ersetzt, ändert sich auf mindestens einem von 20 Zufalls-Seeds der Ausgangslauf."""
    verhalten = "anhalten" if anlage.endswith("anhalten") else "abweisen"
    e = E.Einstellung(anlage[:2], voll=verhalten, n=50)

    def laeufe():
        ergebnis = []
        for seed in range(1, 21):
            _, lauf = E.basislauf(e, E.ziehe_zahlen(e.anlage, seed, 200, mit_faktoren=False))
            ergebnis.append((plan_der(lauf), lauf.fertig))
        return ergebnis

    original = laeufe()
    monkeypatch.setattr(S, name, ersatz)
    assert laeufe() != original


@pytest.mark.parametrize("anlage,regel,verhalten", [
    ("A1", "auftrag", "abweisen"), ("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A2", "kran", "abweisen"),
    ("A3", "station", "abweisen"), ("A4", "station", "abweisen"), ("A5", "station", "abweisen"), ("A5", "station", "anhalten"),
])
def test_zufallslaeufe_bestehen_den_zulaessigkeitspruefer(anlage, regel, verhalten):
    for seed in range(1, 41):
        e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                          voll=verhalten, umfang="alle", n=60)
        p = E.rechne_paar(e, seed)
        klassen = klassen_aus_plan(p.plan) if anlage == "A1" else None
        assert pruefe_lauf(p.basis, anlage, e.basis_regel, p.zahlen_grund, klassen, verhalten) == [], seed
        assert pruefe_lauf(p.schnell, anlage, regel, p.zahlen_schnell, klassen, verhalten) == [], seed


def test_zulaessigkeitspruefer_lehnt_falsche_plaene_ab(m1, m2, m6, m4):
    """Gegenprobe: gezielt verfälschte Pläne werden erkannt."""
    zahlen, plan = m1
    lauf = S.simuliere("A1", "auftrag", zahlen, plan)
    klassen = klassen_aus_plan(plan)
    assert pruefe_lauf(lauf, "A1", "auftrag", zahlen, klassen) == []
    b = lauf.bearbeitungen
    verfaelscht = [
        [b[0], b[1]._replace(start=9, ende=11), b[2]._replace(start=11, ende=21)],       # Leerlauf
        [b[0], b[1]._replace(start=18, ende=20), b[2]._replace(start=8, ende=18)],       # Standard vor wartendem Eilauftrag
        [b[0], b[1], b[2]._replace(ende=19)],                                           # falsche Dauer
        [b[0], b[1], b[2]._replace(start=9, ende=19)],                                  # Überlappung
        [b[0], b[1], b[2]._replace(index=0)],                                           # falsche Zahl
    ]
    for plan_falsch in verfaelscht:
        kaputt = S.Lauf(bearbeitungen=plan_falsch, ankunft=lauf.ankunft, fertig={x.auftrag: x.ende for x in plan_falsch},
                        abgaenge=sorted(x.ende for x in plan_falsch))
        assert pruefe_lauf(kaputt, "A1", "auftrag", zahlen, klassen), plan_falsch
    # A4 ohne Blockieren: Das Gate liefe weiter, obwohl der Kran voll ist
    zahlen6 = auffuellen({"a0": [1, 1, 1, 1], "gate": [1, 1, 1, 1], "kran": [10, 1, 1, 1]})
    plan6 = S.ankunftsplan([zahlen6.werte["a0"]], 4)
    lauf6 = S.simuliere("A4", "station", zahlen6, plan6)
    assert pruefe_lauf(lauf6, "A4", "station", zahlen6) == []
    gate4 = next(i for i, x in enumerate(lauf6.bearbeitungen) if x.station == 0 and x.auftrag == 3)
    lauf6.bearbeitungen[gate4] = lauf6.bearbeitungen[gate4]._replace(start=4, ende=5)
    assert pruefe_lauf(lauf6, "A4", "station", zahlen6)
    # A5: ein zu Unrecht abgewiesener Lkw
    zahlen4, plan4 = m4
    vertauscht = S.simuliere("A5", "station", zahlen4, plan4, rang_ende=1, rang_ankunft=0)
    assert pruefe_lauf(vertauscht, "A5", "station", zahlen4)
