"""Orakel: andere Rechenwege und Definitionen gegen den Simulator mit Auftragsnummern.

1. Uhrenmodell (zählt nur, kennt keine Aufträge) gegen den Simulator: gleiche Abgangszeiten auf denselben Zahlen.
2. Rekursionen ohne Ereignisliste (n-te Bedienung, Kiefer-Wolfowitz, Tandem mit Blockieren, zwei Plätze abweisen und anhalten).
3. Auftragsweise Rechnung (eine Schleife über Bedienungen) für A1 und A2.
4. „Später“ gegen seine Definition: Kein n-ter Abgang liegt später genau dann, wenn bis zu jedem Zeitpunkt mindestens so viele
   Aufträge abgegangen sind.
5. Warteschlangenformeln (Cobham, Erlang C, M/M/1/2) gegen lange Läufe.
Instanzen mit kleinen ganzen Zeiten erzeugen viele Gleichstände. Alle Rechenwege stammen aus derselben Hand; einen gemeinsamen
Denkfehler in den Annahmen selbst können sie nicht finden.
"""

from statistics import mean, stdev

import numpy as np
import pytest

import ssn_constants as C
import ssn_evaluation as E
import ssn_modelle as M
import ssn_rekursion as R
import ssn_simulation as S
from ssn_zuordnung import Zahlen, kuerze_wert, leite_ab, ziehe_zahlen

LAENGE = 220
HINTEN = 10**9
FOLGEN = {"A1": ("a0", "a1", "k0", "k1"), "A2": ("a0", "job"), "A3": ("kai1", "kai2", "block"), "A4": ("a0", "gate", "kran"),
          "A5": ("a0", "station")}


def instanz(rng, anlage):
    """Kleine ganze Zeiten 1 bis hoch: viele Gleichstände."""
    werte = {}
    for name in FOLGEN[anlage]:
        hoch = int(rng.integers(2, 7)) * (2 if name.startswith("a") and anlage == "A1" else 1)
        werte[name] = rng.integers(1, hoch + 1, LAENGE).tolist()
    return Zahlen(werte, {})


def plan_fuer(anlage, zahlen, n):
    q = len(C.ANLAGEN[anlage].abstand_min)
    return S.ankunftsplan([zahlen.werte[f"a{i}"] for i in range(q)], n) if q else None


def kuerzer(rng, zahlen, welche):
    """Zufällige Auswahl von Zahlen der Folgen `welche` kürzer."""
    werte = dict(zahlen.werte)
    anteil = rng.random()
    for name in welche:
        maske = rng.random(len(werte[name])) < anteil
        werte[name] = [kuerze_wert(v, int(rng.integers(30, 96)), 100) if m else v for v, m in zip(werte[name], maske)]
    return Zahlen(werte, {})


def lauf_basis(anlage, regel, zahlen, n, verhalten="abweisen"):
    plan = plan_fuer(anlage, zahlen, n)
    halt = S.Halt(n, frozenset()) if anlage == "A3" else None
    basis_regel = "auftrag" if anlage in ("A1", "A2") else "station"
    basis = S.simuliere(anlage, basis_regel, zahlen, plan, halt=halt, verhalten=verhalten)
    return plan, basis, leite_ab(basis, zahlen, regel, seed=1, laenge=LAENGE) if regel in ("bedienung", "kran") else zahlen


# ---------------------------------------------------------------------- 1. Uhrenmodell


def uhrenmodell_abgaenge(anlage, regel, verhalten, zahlen, plan, n_abgaenge):
    """Dieselben Zahlen im zählenden Uhrenmodell; Vorrang bei Gleichstand: Enden nach Stationsnummer, dann Ankünfte nach Quelle."""
    modell = M.modell_zur_anlage(anlage, regel, verhalten)
    w = zahlen.werte
    quellen = {} if plan is None else {q: w[f"a{q}"][:plan.anzahl[q]] + [HINTEN] * LAENGE for q in range(len(plan.anzahl))}
    omega, rang = {
        ("A1", "auftrag"): lambda: ({"an_h": quellen[0], "an_l": quellen[1], "ab_h": w["k0"], "ab_l": w["k1"]},
                                    ("ab_h", "ab_l", "an_h", "an_l")),
        ("A1", "bedienung"): lambda: ({"an_h": quellen[0], "an_l": quellen[1], "ab": w["folge"] + [1] * LAENGE},
                                      ("ab", "an_h", "an_l")),
        ("A2", "kran"): lambda: ({"an": quellen[0], "s1": w["kran1"], "s2": w["kran2"]}, ("s1", "s2", "an")),
        ("A3", "station"): lambda: ({"br1": w["kai1"], "br2": w["kai2"], "block": w["block"]}, ("br1", "br2", "block")),
        ("A4", "station"): lambda: ({"an": quellen[0], "b1": w["gate"], "b2": w["kran"]}, ("b1", "b2", "an")),
        ("A5", "station"): lambda: ({"an": quellen[0], "ab": w["station"]}, ("ab", "an")),
    }[(anlage, regel)]()
    ablauf = M.Ablauf(modell)
    zeiten, _, _ = ablauf.laufe(omega, abgaenge=n_abgaenge, rang=rang)
    return M.systemabgaenge(modell, zeiten)


@pytest.mark.parametrize("anlage,regel,verhalten", [
    ("A1", "auftrag", "abweisen"), ("A1", "bedienung", "abweisen"), ("A2", "kran", "abweisen"), ("A3", "station", "abweisen"),
    ("A4", "station", "abweisen"), ("A5", "station", "abweisen"), ("A5", "station", "anhalten")])
def test_uhrenmodell_und_simulator_liefern_dieselben_abgaenge(anlage, regel, verhalten):
    """100 Instanzen je Fall (zusammen 700), je Ausgangslauf und verkürzter Lauf."""
    rng = np.random.default_rng(1000 + hash_frei(anlage, regel, verhalten))
    gleichstaende = 0
    for _ in range(100):
        n = int(rng.integers(1, 60))
        zahlen = instanz(rng, anlage)
        plan, _, z = lauf_basis(anlage, regel, zahlen, n, verhalten)
        halt = S.Halt(n, frozenset()) if anlage == "A3" else None
        for eingabe in (z, kuerzer(rng, z, [k for k in z.werte if not k.startswith("a")]),
                        kuerzer(rng, z, [k for k in z.werte if k.startswith("a")])):
            lauf = S.simuliere(anlage, regel, eingabe, plan, halt=halt, verhalten=verhalten)
            gleichstaende += lauf.gleichstaende
            if not lauf.abgaenge:
                continue
            assert uhrenmodell_abgaenge(anlage, regel, verhalten, eingabe, plan, len(lauf.abgaenge)) == lauf.abgaenge
    assert gleichstaende > 200          # die Vorrangregel wird tatsächlich gebraucht


def hash_frei(*teile):
    return sum(ord(c) * (i + 1) for i, c in enumerate("|".join(teile)))


# ---------------------------------------------------------------------- 2. Rekursionen


def rekursion_abgaenge(anlage, regel, verhalten, zahlen, plan, n):
    """Abgangszeiten (n-te Reihenfolge) aus der passenden Rekursion; nur für die Fälle, die eine haben."""
    w = zahlen.werte
    if anlage == "A1":
        zeiten = []
        for q in (0, 1):
            t = 0
            for platz in range(plan.anzahl[q]):
                t += w[f"a{q}"][platz]
                zeiten.append(t)
        return R.n_te_bedienung(zeiten, w["folge"])
    ankunft = np.cumsum(w["a0"]).tolist()
    if anlage == "A2":
        return sorted(R.kiefer_wolfowitz(ankunft[:n], w["job"][:n]))
    if anlage == "A4":
        return R.tandem_blockierung(ankunft[:n], w["gate"][:n], w["kran"][:n])[0]
    if verhalten == "anhalten":
        return R.angehalten(w["a0"], w["station"], n)
    return R.abweisen(ankunft[:n], w["station"])[0]


@pytest.mark.parametrize("anlage,regel,verhalten", [
    ("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A4", "station", "abweisen"), ("A5", "station", "abweisen"),
    ("A5", "station", "anhalten")])
def test_rekursion_gleich_dem_simulator(anlage, regel, verhalten):
    rng = np.random.default_rng(2000 + hash_frei(anlage, regel, verhalten))
    for _ in range(250):
        n = int(rng.integers(1, 70))
        zahlen = instanz(rng, anlage)
        plan, _, z = lauf_basis(anlage, regel, zahlen, n, verhalten)
        eingabe = z if rng.random() < 0.5 else kuerzer(rng, z, [k for k in z.werte if not k.startswith("a")])
        lauf = S.simuliere(anlage, regel, eingabe, plan, verhalten=verhalten)
        assert rekursion_abgaenge(anlage, regel, verhalten, eingabe, plan, n) == lauf.abgaenge
        if anlage == "A2":
            je_auftrag = R.kiefer_wolfowitz(np.cumsum(eingabe.werte["a0"])[:n].tolist(), eingabe.werte["job"][:n])
            assert je_auftrag == [lauf.fertig[j] for j in range(n)]
        if anlage == "A4":
            assert R.tandem_blockierung(np.cumsum(eingabe.werte["a0"])[:n].tolist(), eingabe.werte["gate"][:n],
                                        eingabe.werte["kran"][:n]) == ([lauf.fertig[j] for j in range(n)], lauf.blockierungen)


def test_abweisen_rekursion_nennt_dieselben_angenommenen():
    rng = np.random.default_rng(5)
    for _ in range(200):
        n = int(rng.integers(1, 60))
        zahlen = instanz(rng, "A5")
        plan = plan_fuer("A5", zahlen, n)
        lauf = S.simuliere("A5", "station", zahlen, plan)
        assert R.abweisen(np.cumsum(zahlen.werte["a0"])[:n].tolist(), zahlen.werte["station"])[1] == sorted(lauf.fertig)


# ---------------------------------------------------------------------- 3. auftragsweise Rechnung


@pytest.mark.parametrize("anlage,regel", [("A1", "auftrag"), ("A1", "bedienung"), ("A2", "auftrag"), ("A2", "kran")])
def test_auftragsweise_rechnung_gleich_dem_simulator(anlage, regel):
    """500 Instanzen je Fall, je Ausgangslauf oder verkürzt; verglichen wird jeder Fertigzeitpunkt."""
    rng = np.random.default_rng(3000 + hash_frei(anlage, regel))
    for _ in range(500):
        n = int(rng.integers(1, 40))
        zahlen = instanz(rng, anlage)
        plan, _, z = lauf_basis(anlage, regel, zahlen, n)
        wahl = rng.random()               # Ausgangslauf, kürzere Bearbeitungen oder kürzere Ankunftsabstände
        eingabe = z if wahl < 0.34 else kuerzer(rng, z, [k for k in z.werte if k.startswith("a") == (wahl > 0.67)])
        lauf = S.simuliere(anlage, regel, eingabe, plan)
        w = eingabe.werte
        if anlage == "A1":
            ankunft, klasse, platz = [0] * n, [0] * n, [0] * n
            for q in (0, 1):
                t = 0
                for i, nr in enumerate(plan.nummern[q]):
                    t += w[f"a{q}"][i]
                    ankunft[nr], klasse[nr], platz[nr] = t, q, i
            dauer = (lambda a, k: w[f"k{klasse[a]}"][platz[a]]) if regel == "auftrag" else (lambda a, k: w["folge"][k])
            fertig = R.auftragsweise_vorrang(ankunft, klasse, dauer)
        else:
            ankunft = np.cumsum(w["a0"])[:n].tolist()
            dauer = (lambda a, kr, m: w["job"][a]) if regel == "auftrag" else (lambda a, kr, m: w[f"kran{kr + 1}"][m])
            fertig = R.auftragsweise_zwei_kraene(ankunft, dauer)
        assert fertig == [lauf.fertig[j] for j in range(n)]


# ---------------------------------------------------------------------- 4. „später“ gegen die Definition; Nachweise


def zaehlfunktion_nie_weniger(basis, schnell):
    """Definition ohne Reihenfolgeindex: Bis zu jedem Zeitpunkt t sind verkürzt mindestens so viele abgegangen wie vorher."""
    return all(sum(y <= t for y in schnell) >= sum(x <= t for x in basis) for t in basis)


def test_spaeter_gegen_die_zaehlfunktion():
    rng = np.random.default_rng(6)
    beide = {True: 0, False: 0}
    for _ in range(3000):
        k = int(rng.integers(1, 8))
        basis = sorted(rng.integers(0, 12, k).tolist())
        schnell = sorted(rng.integers(0, 12, k + int(rng.integers(0, 3))).tolist())
        keiner = E.spaeter_nter_abgang(basis, schnell) == []
        assert keiner is zaehlfunktion_nie_weniger(basis, schnell)
        beide[keiner] += 1
    assert min(beide.values()) > 300


def test_spaeter_nter_abgang_verlangt_jeden_abgang():
    with pytest.raises(ValueError):
        E.spaeter_nter_abgang([1, 2, 3], [1, 2])


NACHWEISE = [(a, r, v, ziel, groesse)
             for a, r, v in [("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A4", "station", "abweisen"),
                             ("A5", "station", "abweisen"), ("A5", "station", "anhalten")]
             for ziel in ("bedienung", "ankunft") for groesse in ("abgang", "auftrag", "durchlauf")
             if E.beweis(a, r, v, ziel, groesse) is not None and (a != "A4" or ziel == "bedienung")]


@pytest.mark.parametrize("anlage,regel,verhalten,ziel,groesse", NACHWEISE)
def test_ausgeschlossenes_kommt_auf_instanzen_mit_vielen_gleichstaenden_nie_vor(anlage, regel, verhalten, ziel, groesse):
    rng = np.random.default_rng(4000 + hash_frei(anlage, regel, verhalten, ziel, groesse))
    abweichend = 0
    for _ in range(400):
        n = int(rng.integers(1, 50))
        zahlen = instanz(rng, anlage)
        plan, basis, z = lauf_basis(anlage, regel, zahlen, n, verhalten)
        welche = [k for k in z.werte if k.startswith("a") == (ziel == "ankunft") and k in FOLGEN[anlage] + ("folge",)]
        neu = kuerzer(rng, z, welche)
        e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2="auftrag", voll=verhalten, ziel=ziel, n=n)
        plan_s, halt = E.haltekriterium_schnell(e, basis, plan)
        schnell = S.simuliere(anlage, regel, neu, plan_s, halt=halt, verhalten=verhalten)
        if groesse == "abgang":
            assert E.spaeter_nter_abgang(basis.abgaenge, schnell.abgaenge) == []
        elif groesse == "auftrag":
            assert E.spaeter_auftrag(basis.fertig, schnell.fertig) == {}
        else:
            menge = E.vergleichsmenge(e, basis, schnell)
            assert not E.durchlauf_laenger(E.durchlaufsummen(basis, menge), E.durchlaufsummen(schnell, menge))
        abweichend += basis.abgaenge != schnell.abgaenge[:len(basis.abgaenge)]
    assert abweichend > 100             # die Nullzeile ist kein toter Zweig: die verkürzten Läufe weichen ab


def test_liste_der_nachweise():
    """Welche Größe ist wo ausgeschlossen? Jeder Eintrag steht im Test darüber."""
    erwartet = {("A1", "bedienung", "abweisen", "bedienung", "abgang"), ("A1", "bedienung", "abweisen", "ankunft", "abgang"),
                ("A1", "bedienung", "abweisen", "bedienung", "durchlauf"),
                ("A2", "auftrag", "abweisen", "bedienung", "durchlauf"),
                ("A4", "station", "abweisen", "bedienung", "durchlauf"),
                ("A5", "station", "abweisen", "bedienung", "abgang")}
    erwartet |= {(a, r, "abweisen", z, g) for a, r in (("A2", "auftrag"),) for z in ("bedienung", "ankunft")
                 for g in ("abgang", "auftrag")}
    erwartet |= {("A4", "station", "abweisen", "bedienung", g) for g in ("abgang", "auftrag")}
    erwartet |= {("A5", "station", "anhalten", z, g) for z in ("bedienung", "ankunft") for g in ("abgang", "auftrag")}
    assert set(NACHWEISE) == erwartet
    for anlage, regel in (("A1", "auftrag"), ("A2", "kran"), ("A3", "station")):
        assert all(E.beweis(anlage, regel, "abweisen", z, g) is None for z in ("bedienung", "ankunft")
                   for g in ("abgang", "auftrag", "durchlauf"))


@pytest.mark.parametrize("anlage,regel,verhalten,ziel", [
    ("A1", "auftrag", "abweisen", "bedienung"), ("A1", "auftrag", "abweisen", "ankunft"), ("A2", "kran", "abweisen", "bedienung"),
    ("A2", "kran", "abweisen", "ankunft"), ("A5", "station", "abweisen", "ankunft")])
def test_vor_jedem_spaeteren_abgang_liegt_eine_geaenderte_wahl(anlage, regel, verhalten, ziel):
    """Bei gleichen Wahlen entsteht der n-te Abgang aus Maximum, Summe und Sortieren, also kommt er nicht später: Jeder spätere n-te Abgang braucht davor eine
    geänderte Wahl. Hier auf Instanzen mit vielen Gleichständen."""
    rng = np.random.default_rng(5000 + hash_frei(anlage, regel, verhalten, ziel))
    spaet = 0
    for _ in range(400):
        n = int(rng.integers(2, 50))
        zahlen = instanz(rng, anlage)
        plan, basis, z = lauf_basis(anlage, regel, zahlen, n, verhalten)
        neu = kuerzer(rng, z, [k for k in z.werte if k.startswith("a") == (ziel == "ankunft") and k in z.werte])
        e = E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag", n=n)
        plan_s, halt = E.haltekriterium_schnell(e, basis, plan)
        schnell = S.simuliere(anlage, regel, neu, plan_s, halt=halt, verhalten=verhalten)
        spaete = E.spaeter_nter_abgang(basis.abgaenge, schnell.abgaenge)
        if not spaete:
            continue
        spaet += 1
        wahl = E.erste_geaenderte_wahl(basis, schnell)
        assert wahl is not None and wahl[5] < schnell.abgaenge[spaete[0][0] - 1]
    assert spaet > 5


def test_vor_jedem_spaeteren_abgang_liegt_ein_geaendertes_rueckfahrtziel():
    """Dasselbe für den Umlauf (A3), mit gezogenen Dauern und je einer verkürzten Bearbeitung."""
    spaet = 0
    for seed in range(1, 301):
        p = E.rechne_paar(E.Einstellung("A3", nummer=1 + seed % 40, gruppe=("kai1", "kai2", "block")[seed % 3], n=60), seed)
        v = E.vergleiche(p)
        assert v.wahl_vor_verspaetung, seed
        spaet += bool(v.spaet_n)
    assert spaet > 30


# ---------------------------------------------------------------------- 5. Formeln


def _wiederholungen(anlage, verhalten, anzahl, n, vorlauf, groesse):
    werte = []
    for seed in range(500_000, 500_000 + anzahl):
        e = E.Einstellung(anlage, voll=verhalten, n=n)
        zahlen = ziehe_zahlen(anlage, seed, E.laenge_fuer(n), mit_faktoren=False)
        plan, lauf = E.basislauf(e, zahlen)
        werte.append(groesse(plan, lauf, vorlauf))
    return np.array(werte)


def _wartezeit(lauf, auftraege):
    beginn = {b.auftrag: b.start for b in lauf.bearbeitungen}
    return mean((beginn[a] - lauf.ankunft[a]) / C.TICKS_JE_MIN for a in auftraege)


def _innerhalb(werte, soll, faktor=3.5):
    se = stdev(werte) / len(werte) ** 0.5
    assert abs(mean(werte) - soll) < faktor * se, (mean(werte), soll, se)


def test_cobham_beide_klassen():
    """Vorrang ohne Unterbrechen, M/M/1 mit je 0,2 Ankünften und Bedienrate 0,5 je Minute: Eil 8/3 min, Standard 40/3 min."""
    def je_klasse(klasse):
        return lambda plan, lauf, vorlauf: _wartezeit(lauf, [a for a in plan.nummern[klasse] if a >= vorlauf])
    rest = 1.0 / (1 - 0.4), 1.0 / ((1 - 0.4) * (1 - 0.8))
    w0 = 0.4 * (2 * 2.0**2) / 2
    assert w0 * rest[0] == pytest.approx(8 / 3) and w0 * rest[1] == pytest.approx(40 / 3)
    _innerhalb(_wiederholungen("A1", "abweisen", 24, 15000, 2000, je_klasse(0)), 8 / 3)
    _innerhalb(_wiederholungen("A1", "abweisen", 24, 15000, 2000, je_klasse(1)), 40 / 3)


def test_erlang_c_zwei_kraene():
    """M/M/2 mit 0,8 Ankünften je Minute und Bedienrate 0,5 je Kran: Wartewahrscheinlichkeit 64/90, mittlere Wartezeit 32/9 min."""
    a = 0.8 / 0.5
    c_ = (a**2 / 2) / (1 - 0.8)
    erlang_c = c_ / (1 + a + c_)
    assert erlang_c == pytest.approx(6.4 / 9) and erlang_c / (2 * 0.5 - 0.8) == pytest.approx(32 / 9)
    werte = _wiederholungen("A2", "abweisen", 24, 15000, 2000, lambda plan, lauf, v: _wartezeit(lauf, range(v, 15000)))
    _innerhalb(werte, 32 / 9)


def test_zwei_plaetze_verlustwahrscheinlichkeit_und_durchsatz_beider_verhalten():
    """M/M/1/2 mit rho = 0,8: Verlustanteil rho^2 / (1 + rho + rho^2). „Anhalten“ hat wegen der Gedächtnislosigkeit dieselbe Kette:
    gleicher Durchsatz je Minute."""
    soll_verlust = 0.8**2 / (1 + 0.8 + 0.8**2)
    verlust = _wiederholungen("A5", "abweisen", 30, 6000, 0, lambda plan, lauf, v: len(lauf.abgewiesen) / 6000)
    _innerhalb(verlust, soll_verlust)
    durchsatz = 0.4 * (1 - soll_verlust)
    for verhalten in ("abweisen", "anhalten"):
        werte = _wiederholungen("A5", verhalten, 30, 6000, 0,
                                lambda plan, lauf, v: len(lauf.abgaenge) / (lauf.abgaenge[-1] / C.TICKS_JE_MIN))
        _innerhalb(werte, durchsatz)


def test_gate_vor_kran_hoechster_durchsatz():
    """Steht immer ein Lkw vor dem Gate, bilden „am Kran 0, 1, 2, Gate blockiert“ eine Geburts-Sterbe-Kette mit den Raten 1/1,6 und
    1/2 je Minute. Höchster Durchsatz 0,4133 je Minute, also bei 0,4 Ankünften zu 96,8 % ausgelastet."""
    r = (1 / 1.6) / (1 / 2.0)
    pi0 = 1 / (1 + r + r**2 + r**3)
    soll = 0.5 * (1 - pi0)
    assert soll == pytest.approx(0.41328, abs=1e-5) and 0.4 / soll == pytest.approx(0.9679, abs=1e-4)
    werte = []
    for seed in range(20):
        z = ziehe_zahlen("A4", seed + 1, 4000, mit_faktoren=False)
        z.werte["a0"] = [1] * 4000
        lauf = S.simuliere("A4", "station", z, S.ankunftsplan([z.werte["a0"]], 4000))
        werte.append((len(lauf.abgaenge) - 200) / ((lauf.abgaenge[-1] - lauf.abgaenge[199]) / C.TICKS_JE_MIN))
    _innerhalb(werte, soll)
