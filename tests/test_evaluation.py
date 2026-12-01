"""Auswertung: jede Einheit von Hand, dazu Häufigkeit, Gruppenwahl und die Texte zur Anzeige."""

from dataclasses import replace

import pytest

import ssn_constants as C
import ssn_evaluation as E
from ssn_simulation import Lauf
from ssn_zulaessig import klassen_aus_plan


def test_spaeter_nter_abgang_von_hand():
    assert E.spaeter_nter_abgang([8, 10, 20], [6, 16, 18]) == [(2, 6)]
    assert E.spaeter_nter_abgang([8, 10], [8, 10, 11]) == []


def test_spaeter_auftrag_nur_in_beiden_laeufen():
    assert E.spaeter_auftrag({1: 5, 2: 7, 3: 9}, {1: 6, 2: 7}) == {1: 1}


def test_durchlaufsummen_und_exakter_vergleich():
    lauf = Lauf(ankunft={0: 0, 1: 2, 2: 3}, fertig={0: 5, 1: 9})
    assert E.durchlaufsummen(lauf, range(3)) == (12, 2)
    assert E.durchlauf_laenger((12, 2), (19, 3)) and not E.durchlauf_laenger((12, 2), (18, 3))
    assert E.durchlauf_laenger((10**18, 3), (10**18 + 1, 3)) and not E.durchlauf_laenger((10**18 + 1, 3), (10**18, 3))


def test_nie_fertig_nur_wenn_das_ende_spaeter_liegt():
    basis = Lauf(fertig={(1, 2): 31, (0, 0): 11})
    schnell = Lauf(fertig={(0, 0): 3}, ende=32)
    assert E.nie_fertig(basis, schnell) == {(1, 2): 1}
    assert E.nie_fertig(basis, Lauf(fertig={(0, 0): 3}, ende=31)) == {}


def test_erste_geaenderte_wahl_nimmt_die_frueheste_im_verkuerzten_lauf():
    basis = Lauf(wahlen=[("kran", 0, 0, 10), ("kran", 1, 1, 20), ("kran", 2, 0, 30)])
    schnell = Lauf(wahlen=[("kran", 0, 0, 5), ("kran", 2, 1, 12), ("kran", 1, 0, 18), ("kran", 9, 1, 19)])
    assert E.erste_geaenderte_wahl(basis, schnell) == ("kran", 2, 0, 1, 30, 12)
    assert E.erste_geaenderte_wahl(basis, basis) is None


@pytest.mark.parametrize("werte,q,erwartet", [([1, 2, 3, 4], 0.5, 2.5), ([1, 2, 3, 4], 0.9, 3.7), ([7], 0.9, 7), ([], 0.5, None),
                                              ([1, 3], 0.0, 1), ([1, 3], 1.0, 3)])
def test_quantil(werte, q, erwartet):
    assert E.quantil(werte, q) == (None if erwartet is None else pytest.approx(erwartet))


def test_einstellung_regel_und_verhalten():
    assert E.Einstellung("A1", zu_a1="bedienung", zu_a2="kran").regel == "bedienung"
    assert E.Einstellung("A2", zu_a1="bedienung", zu_a2="kran").regel == "kran"
    assert E.Einstellung("A3", zu_a1="bedienung").regel == "station" and E.Einstellung("A3").basis_regel == "station"
    assert E.Einstellung("A4", voll="anhalten").verhalten == "abweisen"
    assert E.Einstellung("A5", voll="anhalten").verhalten == "anhalten"
    assert E.Einstellung("A1", zu_a1="bedienung").basis_regel == "auftrag"


def test_normalisiere_ankuenfte_nur_wo_erlaubt_und_gueltige_gruppe():
    assert E.normalisiere(E.Einstellung("A3", ziel="ankunft")).ziel == "bedienung"
    assert E.normalisiere(E.Einstellung("A4", ziel="ankunft")).ziel == "bedienung"
    assert E.normalisiere(E.Einstellung("A5", ziel="ankunft")).ziel == "ankunft"
    assert E.normalisiere(E.Einstellung("A3", umfang="gruppe", gruppe="eil")).gruppe == "kai1"
    assert E.normalisiere(E.Einstellung("A2", zu_a2="kran", umfang="gruppe", gruppe="kran2")).gruppe == "kran2"
    assert E.normalisiere(E.Einstellung("A5", umfang="eine", gruppe="eil")).gruppe == "eil"      # ohne Wirkung bleibt sie


@pytest.mark.parametrize("anlage,regel,ziel,umfang,wirkt", [
    ("A1", "auftrag", "bedienung", "eine", False), ("A1", "auftrag", "bedienung", "gruppe", True),
    ("A3", "station", "bedienung", "eine", True), ("A4", "station", "bedienung", "eine", True),
    ("A5", "station", "bedienung", "eine", False), ("A4", "station", "bedienung", "alle", False)])
def test_gruppe_wirkt(anlage, regel, ziel, umfang, wirkt):
    assert E.gruppe_wirkt(anlage, regel, ziel, umfang) is wirkt


def test_jeder_zusammenhang_hat_gruppen_mit_gueltigen_codes():
    for (anlage, regel), codes in C.GRUPPEN_BEDIENUNG.items():
        assert codes and set(codes) <= set(C.ALLE_GRUPPENCODES)
        for code in codes:
            e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                              umfang="gruppe", gruppe=code, n=50)
            p = E.rechne_paar(e, 1)
            assert E.verkuerzt_etwas(p), (anlage, regel, code)
    for anlage, codes in C.GRUPPEN_ANKUNFT.items():
        for code in codes:
            p = E.rechne_paar(E.Einstellung(anlage, ziel="ankunft", umfang="gruppe", gruppe=code, n=50), 1)
            assert E.verkuerzt_etwas(p), (anlage, code)


def test_wahl_je_paar_lost_nur_wirksame_felder():
    e = E.Einstellung("A1", umfang="eine", nummer=7)
    nummern = {E.wahl_je_paar(e, s).nummer for s in range(1000, 1400)}
    assert min(nummern) == 1 and max(nummern) == 40 and len(nummern) == 40
    assert {E.wahl_je_paar(e, s).gruppe for s in range(50)} == {"eil"}
    gruppen = {E.wahl_je_paar(E.Einstellung("A3", umfang="eine"), s).gruppe for s in range(100)}
    assert gruppen == {"kai1", "kai2", "block"}
    alle = E.Einstellung("A1", umfang="alle")
    assert all(E.wahl_je_paar(alle, s) == alle for s in range(20))


def test_haeufigkeit_haengt_nicht_am_seed_und_an_gelosten_feldern():
    a = E.haeufigkeit(E.Einstellung("A1", seed=1, nummer=3), paare=60)
    b = E.haeufigkeit(E.Einstellung("A1", seed=999, nummer=17), paare=60)
    assert a == b
    assert E.haeufigkeit_schluessel(E.Einstellung("A3", seed=5, nummer=9, gruppe="block")) == E.haeufigkeit_schluessel(
        E.Einstellung("A3", seed=77, nummer=2, gruppe="kai2"))
    assert E.haeufigkeit_schluessel(E.Einstellung("A1", umfang="gruppe", gruppe="standard", seed=3)).seed == 1


def test_haeufigkeit_zaehlt_wie_die_einzelnen_paare():
    e = E.Einstellung("A2", zu_a2="kran", n=60)
    z = E.haeufigkeit(e, paare=40, start=5)
    vergleiche = [E.vergleiche(E.rechne_paar(E.wahl_je_paar(e, 5 + i), 5 + i)) for i in range(40)]
    assert z.abgang == sum(bool(v.spaet_n) for v in vergleiche) > 0
    assert z.auftrag == sum(bool(v.spaet_auftrag) for v in vergleiche)
    assert z.durchlauf == sum(v.durchlauf_laenger for v in vergleiche)
    assert z.verspaetung_abgang == tuple(sorted(v.groesste_n for v in vergleiche if v.spaet_n))
    assert z.anteil("abgang") == pytest.approx(100 * z.abgang / 40)


def test_zu_kurze_folgen_werden_mit_groesserer_laenge_neu_gezogen(monkeypatch):
    erwartet = E.rechne_paar(E.Einstellung("A5", ziel="ankunft", umfang="alle", n=60), 3)
    monkeypatch.setattr(E, "laenge_fuer", lambda n: n)
    kurz = E.rechne_paar(E.Einstellung("A5", ziel="ankunft", umfang="alle", n=60), 3)
    assert kurz.schnell.abgaenge == erwartet.schnell.abgaenge and kurz.basis.abgaenge == erwartet.basis.abgaenge


def test_beschreibungen_nennen_die_richtige_zahl():
    p = E.rechne_paar(E.aus_preset("Gleiche Zahlen, andere Zuordnung"), protokoll=True)
    klassen = klassen_aus_plan(p.plan)
    text = E.beschreibe_kuerzung(p, klassen)
    folge = E.platz_unter_regel("bedienung", p.ziel_bearbeitung)
    assert folge[0] == "folge" and f"die Zahl der {folge[1] + 1}. Bedienung" in text and "Auftrag 14 (Standard)" in text
    assert E.minuten(p.zahlen_basis.werte["folge"][folge[1]]) in text and E.minuten(p.zahlen_schnell.werte["folge"][folge[1]]) in text


@pytest.mark.parametrize("e,stueck", [
    (E.Einstellung("A3", gruppe="kai1", nummer=2), "die 2. Bearbeitung am Kaikran 1"),
    (E.Einstellung("A4", gruppe="gate", nummer=3), "die Bearbeitung von Lkw 3 am Gate"),
    (E.Einstellung("A5", nummer=3), "die Bearbeitung von Lkw"),
    (E.Einstellung("A2", zu_a2="kran", nummer=3), "Zahl von Kran"),
    (E.Einstellung("A2", ziel="ankunft", nummer=3), "keine schnellere Maschine"),
    (E.Einstellung("A1", umfang="gruppe", gruppe="standard", faktor=70), "alle Standardaufträge: jede dieser Zahlen auf 70 %"),
    (E.Einstellung("A5", ziel="ankunft", umfang="alle"), "jeder Ankunftsabstand (keine schnellere Maschine)")])
def test_beschreibung_je_anlage(e, stueck):
    p = E.rechne_paar(e)
    klassen = klassen_aus_plan(p.plan) if e.anlage == "A1" else None
    assert stueck in E.beschreibe_kuerzung(p, klassen)


@pytest.mark.parametrize("wahl,stueck", [
    (("reihenfolge", 4, 2, 7, 1000, 900), "Als 5. Bedienung"), (("kran", 3, 0, 1, 1, 1), "Auftrag 4 geht"),
    (("rueckfahrt", 0, 1, 0, 1, 1), "zu Kaikran 2, im verkürzten Lauf zu Kaikran 1"),
    (("annahme", 8, True, False, 1, 1), "wird im Ausgangslauf angenommen, im verkürzten Lauf abgewiesen")])
def test_beschreibung_der_geaenderten_wahl(wahl, stueck):
    anlage = {"reihenfolge": "A1", "kran": "A2", "rueckfahrt": "A3", "annahme": "A5"}[wahl[0]]
    p = E.rechne_paar(E.Einstellung(anlage, n=50), 1)
    klassen = klassen_aus_plan(p.plan) if anlage == "A1" else None
    assert stueck in E.beschreibe_wahl(p, wahl, klassen)


def test_beschreibung_ohne_geaenderte_wahl():
    p = E.rechne_paar(E.aus_preset("Das Gate blockiert, und trotzdem nie"))
    assert "trifft keine Wahl" in E.beschreibe_wahl(p, None)
    q = E.rechne_paar(E.Einstellung("A5", n=50), 1)
    assert "Keine Wahl fällt anders aus" in E.beschreibe_wahl(q, None)


def test_zustand_zum_zeitpunkt_zeigt_blockiertes_gate(m6):
    from ssn_simulation import simuliere
    zahlen, plan = m6
    lauf = simuliere("A4", "station", zahlen, plan, protokoll=True)
    zeilen = dict(E.zustand_zum_zeitpunkt(lauf, "A4", 5))
    assert zeilen["Gate"] == "3 (fertig, blockiert)" and zeilen["Kran"] == "1" and zeilen["wartend am Kran"] == "2"
    assert dict(E.zustand_zum_zeitpunkt(lauf, "A4", 0)) == {"zuletzt": "noch kein Ereignis"}
    spaeter = dict(E.zustand_zum_zeitpunkt(lauf, "A4", 12))
    assert spaeter["Gate"] == "frei" and spaeter["Kran"] == "2"


def test_gekuerzte_balken_bei_der_n_ten_bedienung_wandern_zu_einem_anderen_auftrag():
    p = E.rechne_paar(E.aus_preset("Gleiche Zahlen, andere Zuordnung"))
    basis, schnell = E.gekuerzte_balken(p)
    assert basis == {(0, p.ziel_bearbeitung.auftrag)} and len(schnell) == 1
    folge, platz = E.platz_unter_regel("bedienung", p.ziel_bearbeitung)
    assert next(b.auftrag for b in p.schnell.bearbeitungen if b.index == platz) in {a for _, a in schnell}


def test_gekuerzte_ankuenfte_und_abzweigung():
    p = E.rechne_paar(E.aus_preset("Voll: frühere Ankunft, späterer Abgang"))
    assert E.gekuerzte_ankuenfte(p) == {38} and E.abzweigung(p, E.vergleiche(p)) == E.vergleiche(p).wahl[5]
    q = E.rechne_paar(E.aus_preset("Das Gate blockiert, und trotzdem nie"))
    assert E.gekuerzte_ankuenfte(q) == set() and E.abzweigung(q, E.vergleiche(q)) == min(b.start for b in q.basis.bearbeitungen)


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_gegenprobe_je_preset(name):
    proben = E.gegenprobe(E.rechne_paar(E.aus_preset(name)))
    assert len(proben) == 2 and all(gleich and a and len(a) == len(b) for _, _, a, b, gleich in proben)


def test_gegenprobe_erkennt_einen_verfaelschten_lauf():
    p = E.rechne_paar(E.aus_preset("Zwei Kräne: Zahl gehört zum Auftrag"))
    p.schnell.abgaenge[3] += 1
    assert [x[4] for x in E.gegenprobe(p)] == [True, False]


def test_vergleich_zaehlt_frueher_und_spaeter():
    p = E.rechne_paar(E.aus_preset("Ein Auftrag kürzer, ein Abgang später"))
    v = E.vergleiche(p)
    assert v.frueher_n == sum(s < b for b, s in zip(p.basis.abgaenge, p.schnell.abgaenge))
    assert v.erster_spaeter == p.schnell.abgaenge[v.spaet_n[0][0] - 1]
    assert v.groesste_n == max(d for _, d in v.spaet_n) and v.groesste_auftrag == max(v.spaet_auftrag.values())
    assert v.durchlauf_mittel[0] == pytest.approx(sum(p.basis.fertig[j] - p.basis.ankunft[j] for j in range(150)) / 150 / 60000)
    assert replace(p.einstellung, seed=5).seed == 5
