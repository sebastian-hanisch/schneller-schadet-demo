"""Jede Zahl aus README und App-Text.

Zwei Ebenen: (1) Die Sätze der README werden aus `precomputed_sweep.json` und `tools/nachmessung.json` neu gebildet und wörtlich
gesucht, dazu die Schwellen selbst geprüft. (2) Stichproben aus diesen Dateien werden mit dem Code der Demo neu gerechnet. Die
Häufigkeiten beruhen auf ganzzahligen Ticks und sind damit auf jeder Plattform gleich; Mittelwerte werden mit relativer Toleranz
1e-9 verglichen. Nicht neu gerechnet werden die vollen Messreihen (dafür generate_precomputed.py und tools/nachmessung.py) und die
Rechenzeiten.
"""

import ast
import json
import re
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import ssn_constants as C
import ssn_evaluation as E
import ssn_modelle as M
import ssn_vorrechnen as V

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nachmessung as NM  # noqa: E402
import preset_suche as PS  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")
FLACH = " ".join(README.split())
APP = (ROOT / "app.py").read_text(encoding="utf-8")
APPTEXT = " ".join(" ".join(k.value for k in ast.walk(ast.parse(APP)) if isinstance(k, ast.Constant) and isinstance(k.value, str)).split())
VOR = json.loads((ROOT / "precomputed_sweep.json").read_text(encoding="utf-8"))
NACH = json.loads((ROOT / "tools" / "nachmessung.json").read_text(encoding="utf-8"))
TAB = {z["modell"]: z for z in VOR["tabelle"]}
ARTEN = ("eine", "gruppe", "alle")


def in_readme(*teile):
    for t in teile:
        assert " ".join(t.split()) in FLACH, t


def z(x, stellen=1):
    return E.zahl(x, stellen)


def zellen(anlage, regel, ziel, groesse, verhalten="abweisen"):
    return [NACH["zellen"][f"{anlage}|{regel}|{verhalten}|{ziel}|{u}"][groesse] for u in ARTEN]


def drei(werte, stellen=1):
    return " / ".join(z(w, stellen) for w in werte)


def modell(k, ziel, einheit="system"):
    return [TAB[k][ziel][einheit][a] for a in V.ARTEN]


# ---------------------------------------------------------------- Umfang der Messungen


def test_messreihen_haben_den_beschriebenen_umfang():
    assert VOR["meta"] == {"paare": 2000, "paar_seed_start": 1_000_000, "ereignisse": 300, "mittel_paare": 4000,
                           "gleichstand_saetze": 200, "gleichstand_ereignisse": 200}
    assert (C.PAARE, C.PAAR_SEED_START, C.DEFAULT_N) == (2000, 1_000_000, 150)
    assert NACH["paare"] == 2000 and NACH["auftraege"] == 150 and len(NACH["zellen"]) == 42 == len(NM.FAELLE) * 3
    assert (C.DEFAULT_FAKTOR, C.FAKTOR_GRUPPE, C.EINZELFAKTOR_MIN, C.EINZELFAKTOR_SPANNE) == (30, 70, 500_000, 500_000)
    assert set(C.PRUEFTIEFE.values()) == {10, 11, 14, 16} and C.NUMMER_MAX == 40
    in_readme("2 000 Paare je Einstellung mit festen Zufalls-Seeds ab 1 000 000, 150 Aufträge", "Länge 10 bis 16",
              "je 2 000 Paare, Ausgangslauf 300 Ereignisse", "4 000 Paare je Vergleich")


def test_annahmen_stehen_gleich_in_app_und_readme():
    assert C.ANNAHMEN_MARKDOWN in README
    assert "st.markdown(C.ANNAHMEN_MARKDOWN)" in APP


def test_anlagen_und_werte():
    erwartet = {"A1": ((5.0, 5.0), (2.0, 2.0)), "A2": ((1.25,), (2.0,)), "A3": ((), (4.57, 4.57, 2.0)), "A4": ((2.5,), (1.6, 2.0)),
                "A5": ((2.5,), (2.0,))}
    for k, (ab, dauer) in erwartet.items():
        assert (C.ANLAGEN[k].abstand_min, C.ANLAGEN[k].dauer_min) == (ab, dauer), k
    assert 2 * 2.0 / 5.0 == 0.8 and 2.0 / (2 * 1.25) == 0.8
    assert (C.FAHRZEUGE_A3, C.PLAETZE_KRAN_A4, C.PLAETZE_A5, C.TICKS_JE_MIN) == ((2, 2), 2, 2, 60000)
    for t in ("je Klasse 5", "1,25", "Kaikran 4,57, Blockkran 2", "Gate 1,6, Kran 2", "2,5"):
        assert t in APP, t
    in_readme("je Klasse im Mittel alle 5 min", "alle 1,25 min ein Auftrag", "je 4,57 min", "Gate (1,6 min)", "alle 2,5 min ein Lkw",
              "1 Tick = 1 ms")


def test_auslastung_a4():
    r = (1 / 1.6) / (1 / 2.0)
    durchsatz = 0.5 * (1 - 1 / (1 + r + r**2 + r**3))
    in_readme(f"höchstens {z(durchsatz, 3)} Lkw je Minute", f"zu {z(100 * 0.4 / durchsatz)} % ausgelastet")


# ---------------------------------------------------------------- Häufigkeiten der fünf Anlagen


def test_haeufigkeiten_a1():
    in_readme(f"Ja: in {drei(zellen('A1', 'auftrag', 'bedienung', 'abgang'))} % der Paare",
              f"in {drei(zellen('A1', 'auftrag', 'bedienung', 'auftrag'))} % später fertig",
              f"in {drei(zellen('A1', 'auftrag', 'bedienung', 'durchlauf'))} % länger")
    assert zellen("A1", "bedienung", "bedienung", "abgang") == [0, 0, 0]
    in_readme(f"in {drei(zellen('A1', 'bedienung', 'bedienung', 'auftrag'))} % der Paare ein Auftrag später fertig",
              f"{drei(zellen('A1', 'bedienung', 'bedienung', 'median_auftrag_min'), 2)} min")


def test_haeufigkeiten_a2():
    in_readme(f"n-ter Abgang später in {drei(zellen('A2', 'kran', 'bedienung', 'abgang'))} %, ein Auftrag in "
              f"{drei(zellen('A2', 'kran', 'bedienung', 'auftrag'))} %, Durchlaufzeit länger in "
              f"{drei(zellen('A2', 'kran', 'bedienung', 'durchlauf'))} %")
    for groesse in ("abgang", "auftrag", "durchlauf"):
        assert zellen("A2", "auftrag", "bedienung", groesse) == [0, 0, 0]
    assert zellen("A2", "auftrag", "ankunft", "abgang") == [0, 0, 0] == zellen("A2", "auftrag", "ankunft", "auftrag")


def test_haeufigkeiten_a3_a4():
    in_readme(f"n-ter Abgang später in {drei(zellen('A3', 'station', 'bedienung', 'abgang'))} %, ein Container in "
              f"{drei(zellen('A3', 'station', 'bedienung', 'auftrag'))} %, Durchlaufzeit länger in "
              f"{drei(zellen('A3', 'station', 'bedienung', 'durchlauf'))} %")
    for groesse in ("abgang", "auftrag", "durchlauf"):
        assert zellen("A4", "station", "bedienung", groesse) == [0, 0, 0]
    assert zellen("A4", "station", "bedienung", "blockierungen_median") == [52, 52, 52]
    assert zellen("A4", "station", "bedienung", "blockierungen_min") == [26, 26, 26]
    in_readme("im Median 52-mal, in jedem Paar mindestens 26-mal")
    assert min(zellen("A4", "station", "bedienung", "abweichend")) > 50       # die Nullzeile ist kein toter Zweig


def test_haeufigkeiten_a5():
    assert zellen("A5", "station", "bedienung", "abgang") == [0, 0, 0]
    in_readme(f"in {drei(zellen('A5', 'station', 'bedienung', 'auftrag'))} % wird ein Lkw später fertig, und in "
              f"{drei(zellen('A5', 'station', 'bedienung', 'neu_abgewiesen'))} % wird ein vorher bedienter Lkw abgewiesen",
              f"n-ter Abgang später in {drei(zellen('A5', 'station', 'ankunft', 'abgang'))} %",
              f"Die mittlere Durchlaufzeit der bedienten Lkw wird in {drei(zellen('A5', 'station', 'bedienung', 'durchlauf'))} % länger")
    for ziel in ("bedienung", "ankunft"):
        for groesse in ("abgang", "auftrag"):
            assert zellen("A5", "station", ziel, groesse, "anhalten") == [0, 0, 0]
    in_readme(f"dagegen in {drei(zellen('A5', 'station', 'ankunft', 'durchlauf', 'anhalten'))} % länger", "(C) in 3 Zuständen")


def test_ankuenfte_a1_a2():
    in_readme(f"n-ter Abgang später in {drei(zellen('A1', 'auftrag', 'ankunft', 'abgang'))} % (A1) bzw. "
              f"{drei(zellen('A2', 'kran', 'ankunft', 'abgang'))} % (A2)")


def test_jede_verspaetung_hat_eine_wahl():
    assert all(w["ohne_wahl"] == 0 for w in NACH["zellen"].values())
    assert sum(w["abgang"] > 0 for w in NACH["zellen"].values()) > 15
    in_readme("In allen 42 Zellen zu je 2 000 Paaren")


def test_jede_nullzelle_der_nachweise_ist_gemessen_null_und_weicht_ab():
    """Wo die App „ausgeschlossen“ sagt, steht in der Nachmessung 0; und die verkürzten Läufe weichen ab."""
    gefunden = 0
    for fall in NM.FAELLE:
        for umfang, _ in NM.UMFAENGE:
            zelle = NACH["zellen"][NM.schluessel(fall, umfang)]
            for groesse in ("abgang", "auftrag", "durchlauf"):
                if E.beweis(fall[0], fall[1], fall[2], fall[3], groesse):
                    assert zelle[groesse] == 0, (fall, umfang, groesse)
                    gefunden += 1
            assert zelle["abweichend"] > 50, (fall, umfang)
    assert gefunden > 40


def test_a1_n_te_bedienung_mittlere_durchlaufzeit():
    assert zellen("A1", "bedienung", "bedienung", "durchlauf") == [0, 0, 0]
    in_readme("Bestätigt (0 von 6 000) und aus der Rekursion begründet")


# frühere Messung mit anderem Zufallsgenerator (Erwartungen vor dem Bau): (eine Zahl, eine Gruppe, alle)
FRUEHER = {
    ("A1", "auftrag", "bedienung", "abgang"): (18.4, 79.1, 68.0), ("A1", "auftrag", "bedienung", "auftrag"): (26.1, 98.3, 96.6),
    ("A1", "auftrag", "bedienung", "durchlauf"): (0.5, 0.0, 0.0), ("A1", "bedienung", "bedienung", "abgang"): (0.0, 0.0, 0.0),
    ("A1", "bedienung", "bedienung", "auftrag"): (28.7, 99.8, 99.6), ("A1", "bedienung", "bedienung", "durchlauf"): (0.0, 0.0, 0.0),
    ("A2", "kran", "bedienung", "abgang"): (41.9, 99.5, 99.2), ("A2", "kran", "bedienung", "auftrag"): (59.3, 100.0, 99.9),
    ("A2", "kran", "bedienung", "durchlauf"): (8.2, 0.1, 0.0), ("A2", "auftrag", "bedienung", "abgang"): (0.0, 0.0, 0.0),
    ("A2", "auftrag", "bedienung", "auftrag"): (0.0, 0.0, 0.0), ("A2", "auftrag", "bedienung", "durchlauf"): (0.0, 0.0, 0.0),
    ("A5", "station", "ankunft", "abgang"): (28.8, 40.0, 49.8), ("A5", "station", "bedienung", "abgang"): (0.0, 0.0, 0.0),
}


def test_abstand_zur_frueheren_messung_hoechstens_vier_punkte():
    abstaende = [abs(neu - alt) for (a, r, ziel, g), werte in FRUEHER.items() for neu, alt in zip(zellen(a, r, ziel, g), werte)]
    assert len(abstaende) == 42 and max(abstaende) <= 4
    in_readme(f"größter Abstand {z(max(abstaende))} Punkte in {len(abstaende)} Vergleichen")


def test_erwartungen_tabelle():
    in_readme(f"A1 zur n-ten Bedienung bis {z(max(zellen('A1', 'bedienung', 'bedienung', 'auftrag')))} %",
              f"A5 abweisen bis {z(max(zellen('A5', 'station', 'bedienung', 'auftrag')))} %", "Bestätigt (Median 52).")


# ---------------------------------------------------------------- 14 Modelle, Mittel, Gleichstände


def test_modelle_mit_M():
    ohne = [k for k, t in TAB.items() if not t["m_verletzt"]]
    assert ohne == ["A", "C", "D", "H", "K", "M"]
    for k in ohne:
        for ziel in ("bedienung", "ankunft"):
            if TAB[k][ziel]:
                assert modell(k, ziel) == [0, 0, 0] == modell(k, ziel, "ereignis"), k
                assert min(TAB[k][ziel]["abweichend"].values()) > 99, k
    in_readme("ohne gefundenen Verstoß gegen (M) (A, C, D, H, K, M)")


def test_positivkontrolle():
    k = VOR["positivkontrolle"]
    assert [m for m, w in k.items() if max(w.values()) == 0] == ["C"] and len(k) == 6
    in_readme("fiel in 5 von 6 dieser Modelle auf, in Modell C nie")


def test_modelle_mit_verstoss():
    mit = [k for k, t in TAB.items() if t["m_verletzt"]]
    assert mit == ["B", "E", "F", "G", "I", "J", "L", "N"]
    spaet = [k for k in mit if max(modell(k, "bedienung")) > 0]
    assert spaet == ["E", "F", "G", "I", "L", "N"]
    for k in spaet:
        assert f"{k} {drei(modell(k, 'bedienung'))} %" in FLACH, k
    for k in ("B", "J"):
        assert modell(k, "bedienung", "ereignis") == [0, 0, 0] and max(modell(k, "ankunft")) > 0
        assert f"{k} {drei(modell(k, 'ankunft'))} %" in FLACH, k
    # irgendeine Uhr (Bearbeitung oder Ankunft): in allen 8 Modellen kommt etwas später
    assert all(max(max(modell(k, ziel, "ereignis")) for ziel in ("bedienung", "ankunft") if TAB[k][ziel]) > 0 for k in mit)
    in_readme("Ein n-ter Systemabgang kommt in 6 von 8 später")


def test_faustregel():
    falsch = [k for k, t in TAB.items() if (max(modell(k, "bedienung")) > 0) != t["faustregel"]]
    assert falsch == ["A", "B", "C", "D", "H", "I", "L", "M"]
    in_readme("Liegt bei 8 von 14 Modellen daneben (A, B, C, D, H, I, L, M)")


def test_im_mittel():
    werte = [(zeile["modell"], v) for zeile in VOR["mittel"] for v in zeile["varianten"]]
    assert len(VOR["mittel"]) == 18 and len(werte) == 53
    assert all(v["rel"] + v["halbbreite"] < 0 for _, v in werte)
    k, knapp = max(werte, key=lambda w: w[1]["rel"])
    assert (k, knapp["uhr"]) == ("N", "k3")
    i = next(v for m, v in werte if m == "I" and v["uhr"] == "s1")
    in_readme("In 53 von 53 Vergleichen", f"{E.zahl(knapp['rel'], 2)} ± {z(knapp['halbbreite'], 2)} %",
              f"in Modell I (Server 1 schneller) in {z(i['paare_spaeter'])} % der Paare")
    assert "18 Modellfällen" in README


def test_gleichstaende():
    ja = [g for g in VOR["gleichstaende"] if not g["m_verletzt"]]
    nein = [g for g in VOR["gleichstaende"] if g["m_verletzt"]]
    assert len(ja) == 6 and all(g["zeiten"] == 0 for g in ja) and len(nein) == 8 and all(g["zeiten"] > 0 for g in nein)
    zustand = {g["modell"]: g for g in ja if g["zustaende"] > 0}
    assert set(zustand) == {"D", "H"} and all(g["c_verletzt"] for g in zustand.values())
    in_readme(f"({z(min(g['zeiten'] for g in nein))} bis {z(max(g['zeiten'] for g in nein))} % der Sätze)",
              f"D {z(zustand['D']['zustaende'])} %, H {z(zustand['H']['zustaende'])} %")


def test_formeln():
    f = NACH["formeln"]
    assert (f["wiederholungen"], f["auftraege"], f["vorlauf"]) == (40, 60000, 5000) and len(f["zeilen"]) == 6
    groesste = max(abs(r["abstand_se"]) for r in f["zeilen"])
    assert groesste <= 3
    in_readme("40 mal 60 000 Aufträge, ohne die ersten 5 000", f"innerhalb von {z(groesste)} Standardfehlern",
              f"Bestätigt (höchstens {z(groesste)}).", "Eil 2,667 min, Standard 13,333 min", "Erlang C (3,556 min)")
    assert (round(8 / 3, 3), round(40 / 3, 3), round(32 / 9, 3)) == (2.667, 13.333, 3.556)


def test_a3_sonderfall():
    n = NACH["a3_nie"]
    assert n["paare_je_umfang"] == {"eine": 0, "gruppe": 0, "alle": 0}
    k = n["kai1_30_prozent"]
    assert k["kaikraene"] == [2]
    in_readme(f"bei {k['mit_nie']} von {k['seeds']} Zufalls-Seeds", "Es sind immer Container von Kaikran 2",
              f"im Mittel nur {z(k['rueckfahrten_kai2_verkuerzt'])} % statt {z(k['rueckfahrten_kai2_basis'])} % der Rückfahrten",
              "In den 3 mal 2 000 Paaren")


def test_rechenzeiten():
    zt = NACH["zeiten"]
    werte = zt["haeufigkeit_s"].values()
    in_readme(f"im Mittel {z(zt['paar_ms'])} ms, 2 000 Paare {z(min(werte))} s (A1, 150 Aufträge) bis {z(max(werte))} s")
    assert min(werte) == zt["haeufigkeit_s"]["A1, eine Zahl, 150 Aufträge"]
    assert max(werte) == zt["haeufigkeit_s"]["A4, alle einzeln, 300 Aufträge"]


# ---------------------------------------------------------------- Voreinstellungen


BAENDER_FUER = (1, 2, 3, 5, 6)


@pytest.fixture(scope="module")
def baender():
    return PS.baender_rechnen()


def test_presets_erfuellen_ihre_kriterien_und_sind_die_kleinsten_treffer(baender):
    for nr in range(1, 8):
        p, v = PS.ergebnis(nr, E.aus_preset(PS.NAMEN[nr - 1]))
        assert PS.kriterium(nr, p, v, baender), nr
    # kein kleinerer Seed (bzw. bei gleichem Seed keine kleinere Station oder Nummer) erfüllt die Kriterien
    eins, zwei = (E.aus_preset(PS.NAMEN[i]) for i in (0, 1))
    for seed in range(1, eins.seed + 1):
        for k in range(1, 41 if seed < eins.seed else eins.nummer):
            assert not (PS.erfuellt(1, replace(eins, seed=seed, nummer=k), baender)
                        and PS.erfuellt(2, replace(zwei, seed=seed, nummer=k), baender)), (seed, k)
    drei_, vier = (E.aus_preset(PS.NAMEN[i]) for i in (2, 3))
    for seed in range(1, drei_.seed):
        assert not (PS.erfuellt(3, replace(drei_, seed=seed), baender) and PS.erfuellt(4, replace(vier, seed=seed), baender))
    fuenf = E.aus_preset(PS.NAMEN[4])
    assert fuenf.seed == 1 and fuenf.gruppe == "kai1"
    assert not any(PS.erfuellt(5, replace(fuenf, nummer=k), baender) for k in range(1, fuenf.nummer))
    sechs = E.aus_preset(PS.NAMEN[5])
    for seed in range(1, sechs.seed + 1):
        for k in range(1, 41 if seed < sechs.seed else sechs.nummer):
            assert not PS.erfuellt(6, replace(sechs, seed=seed, nummer=k), baender), (seed, k)
    assert E.aus_preset(PS.NAMEN[6]).seed == 1


def test_preset_tabelle_in_der_readme():
    def v(i):
        return E.vergleiche(E.rechne_paar(E.aus_preset(PS.NAMEN[i])))

    def m(t):
        return z(t / 60000, 2)

    a, b, c, d, e_, f = (v(i) for i in range(6))
    g = E.rechne_paar(E.aus_preset(PS.NAMEN[6]))
    in_readme(f"{len(a.spaet_n)} spätere n-te Abgänge (größte {m(a.groesste_n)} min), {len(a.spaet_auftrag)} spätere Aufträge",
              f"kein späterer n-ter Abgang, {len(b.spaet_auftrag)} spätere Aufträge (größte {m(b.groesste_auftrag)} min)",
              f"{len(c.spaet_n)} spätere n-te Abgänge (größte {m(c.groesste_n)} min)",
              f"nichts später, {d.frueher_n} Abgänge früher",
              f"{len(e_.spaet_n)} spätere n-te Abgänge (größte {m(e_.groesste_n)} min), erste geänderte Wahl: Rückfahrtziel",
              f"{len(f.spaet_n)} spätere n-te Abgänge (größte {m(f.groesste_n)} min); auf „Bearbeitung“ keiner",
              f"{g.basis.blockierungen} Blockierungen, nichts später")


def test_preset_anteile_in_den_vorher_festgelegten_spannen():
    """Anteile über 2 000 Paare je Preset-Einstellung, in den vor dem Bau festgelegten Spannen."""
    a1 = NACH["zellen"]["A1|auftrag|abweisen|bedienung|eine"]
    a1n = NACH["zellen"]["A1|bedienung|abweisen|bedienung|eine"]
    assert 14 <= a1["abgang"] <= 23 and a1n["abgang"] == 0 and 24 <= a1n["auftrag"] <= 34
    assert NACH["zellen"]["A2|kran|abweisen|bedienung|gruppe"]["abgang"] >= 95
    assert NACH["zellen"]["A2|auftrag|abweisen|bedienung|gruppe"]["abgang"] == 0
    assert 17 <= NACH["zellen"]["A3|station|abweisen|bedienung|eine"]["abgang"] <= 25
    assert 24 <= NACH["zellen"]["A5|station|abweisen|ankunft|eine"]["abgang"] <= 33
    assert NACH["zellen"]["A5|station|abweisen|bedienung|eine"]["abgang"] == 0
    assert NACH["zellen"]["A4|station|abweisen|bedienung|alle"]["abgang"] == 0


# ---------------------------------------------------------------- Stichproben neu gerechnet


@pytest.mark.parametrize("schluessel", [
    "A1|auftrag|abweisen|bedienung|eine", "A2|kran|abweisen|bedienung|alle", "A5|station|abweisen|bedienung|eine"])
def test_stichprobe_haeufigkeit_neu_gerechnet(schluessel):
    anlage, regel, verhalten, ziel, umfang = schluessel.split("|")
    faktor = dict(NM.UMFAENGE)[umfang]
    _, neu = NM.zelle(((anlage, regel, verhalten, ziel), umfang, faktor))
    alt = NACH["zellen"][schluessel]
    for feld, wert in neu.items():
        if wert is None:
            assert alt[feld] is None
        else:
            assert alt[feld] == pytest.approx(wert, rel=1e-9), feld


def test_stichprobe_modellzeile_neu_gerechnet():
    neu = V.tabellenzeile("B")
    alt = TAB["B"]
    for ziel in ("bedienung", "ankunft"):
        for einheit in ("system", "ereignis", "abweichend"):
            assert neu[ziel][einheit] == pytest.approx(alt[ziel][einheit], rel=1e-9), (ziel, einheit)
    assert (neu["m_verletzt"], neu["c_bewiesen"], neu["faustregel"]) == (alt["m_verletzt"], alt["c_bewiesen"], alt["faustregel"])


def test_stichprobe_urteile_aller_modelle_neu():
    for k, t in TAB.items():
        m = M.MODELLE[k]
        tiefe = C.PRUEFTIEFE[len(m.ereignisse)]
        from ssn_pruefer import pruefe_C_ganz, pruefe_M_strich
        ganz = pruefe_C_ganz(m)
        assert t["tiefe"] == tiefe and t["name"] == m.name
        assert t["m_verletzt"] is (pruefe_M_strich(m, tiefe) is not None)
        assert t["c_bewiesen"] is (ganz.vollstaendig and ganz.zeuge is None)


def test_stichprobe_gleichstand_und_mittel_neu_gerechnet():
    neu = V.gleichstand_zeile("H")
    alt = next(g for g in VOR["gleichstaende"] if g["modell"] == "H")
    assert neu["zeiten"] == alt["zeiten"] and neu["zustaende"] == pytest.approx(alt["zustaende"])
    neu = V.mittelwert_zeile("B")
    alt = next(g for g in VOR["mittel"] if g["modell"] == "B")
    assert neu["k"] == alt["k"]
    for a, b in zip(neu["varianten"], alt["varianten"]):
        assert a["rel"] == pytest.approx(b["rel"], rel=1e-9) and a["halbbreite"] == pytest.approx(b["halbbreite"], rel=1e-9)


def test_stichprobe_a3_sonderfall_neu():
    neu, alt = NM.a3_kaikran_1_auf_30_prozent(), NACH["a3_nie"]["kai1_30_prozent"]
    assert (neu["seeds"], neu["mit_nie"], neu["kaikraene"]) == (alt["seeds"], alt["mit_nie"], alt["kaikraene"])
    for feld in ("rueckfahrten_kai2_basis", "rueckfahrten_kai2_verkuerzt"):
        assert neu[feld] == pytest.approx(alt[feld], rel=1e-9)


# ---------------------------------------------------------------- Textregeln und Testzahl


def test_kurze_antwort_in_der_app():
    assert "len(vor[\"mittel\"])" in APP
    for t in ("Am Kran mit Vorrang (A1) ist „zum Auftrag“ die Fassung mit späteren Abgängen",
              "Bei zwei Kränen (A2) ist es die Bindung an den Auftrag, die ohne spätere Abgänge auskommt"):
        assert t in " ".join(APPTEXT.split()), t
    assert E.beweis("A1", "bedienung", "abweisen", "bedienung", "abgang") and not E.beweis("A1", "auftrag", "abweisen", "bedienung", "abgang")
    assert E.beweis("A2", "auftrag", "abweisen", "bedienung", "abgang") and not E.beweis("A2", "kran", "abweisen", "bedienung", "abgang")
    assert zellen("A1", "auftrag", "bedienung", "abgang")[0] > 0 and zellen("A2", "kran", "bedienung", "abgang")[0] > 0
    assert min(zellen("A1", "bedienung", "bedienung", "auftrag")) > 0 and min(zellen("A5", "station", "bedienung", "auftrag")) > 0


def test_literatur_mit_lesestufe():
    for text in (README, APP):
        assert "Gelesen:" in text and "Textauszug der Zeichenerkennung" in text and "ncht gelesen" not in text
        flach = " ".join(text.split())
        assert re.search(r"Kiefer.{0,400}1512\.07284", flach)
        assert "Nicht gelesen" not in flach and "nicht an einer Quelle" not in flach and "Originalarbeit ist **nicht gelesen**" not in flach
    assert "17(1), 1–21" in README and "17(1), 1–21" in APP


def test_keine_planungsbegriffe_in_app_und_readme():
    for text in (README, APPTEXT):
        for wort in ("Vormessung", "AP 0", "Phase 0", "geplant", "Saatwert", "läuft lokal"):
            assert wort not in text, wort
        assert not re.search(r"\bStück\b", text)
        assert not re.search(r"\bträgt\b|\btragen\b", text)


def test_andere_teile_der_linie_nur_beim_titel():
    for titel in ("gleichzeitige-ereignisse-demo", "unterbrochene-uhr-demo", "simulator-pruefen-demo", "volles-netz-demo",
                  "ereignisuhr-demo"):
        assert titel not in README and titel not in APP, titel


def test_testzahl_in_der_readme():
    """Gleich der Zahl, die `pytest --collect-only -q tests` meldet."""
    lauf = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", str(ROOT / "tests")],
                          capture_output=True, text=True, cwd=ROOT, stdin=subprocess.DEVNULL, check=True)
    anzahl = int(re.search(r"(\d+) tests collected", lauf.stdout).group(1))
    assert f"Zahl der Tests: {anzahl}." in README, anzahl
