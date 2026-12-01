"""Prüfer: Mini-Instanz M5 (die vier Urteile der Arbeit), Zeugen abspielen und (M') gegen die direkte Aufzählung der Definition (M).

Definition (M) nach Glasserman und Yao (1992), Abschnitt 3: Sind s1 und s2 ausführbar und N(s1) <= N(s2) komponentenweise, so gilt
E(nach s1) ohne A  ⊂  E(nach s2)  mit  A = {a : N_a(s1) < N_a(s2)}.
"""

import pytest

import ssn_modelle as M
import ssn_pruefer as P
from ssn_constants import PRUEFTIEFE

MODELLE = dict(M.MODELLE)


def tiefe(m):
    return PRUEFTIEFE[len(m.ereignisse)]


def test_m5_die_vier_urteile_der_arbeit():
    a, b, c, d = (MODELLE[k] for k in "ABCD")
    assert P.pruefe_M_strich(a, tiefe(a)) is None and P.pruefe_C(a, tiefe(a)) is None          # 3.6: (C)
    assert P.pruefe_M_strich(b, tiefe(b)) is not None                                          # 3.7: Verlust verletzt (M)
    ganz = P.pruefe_C_ganz(c)
    assert ganz.vollstaendig and ganz.zeuge is None and ganz.zustaende == 3                    # 3.7: angehalten erfüllt (C)
    assert P.pruefe_M_strich(d, tiefe(d)) is None and P.pruefe_C(d, tiefe(d)) is not None      # 3.8: (M), nicht (C)


def test_m5_zeuge_fuer_den_verlust():
    zeuge = P.pruefe_M_strich(MODELLE["B"], 16)
    assert zeuge == P.ZeugeM("gleich", ("an", "ab", "an", "ab", "an"), ("an", "an", "an", "ab", "ab"))
    s1, s2 = P.spiele_ab(MODELLE["B"], zeuge.folge1), P.spiele_ab(MODELLE["B"], zeuge.folge2)
    assert s1[-1][1:] == (1, ("ab", "an")) and s2[-1][1:] == (0, ("an",))
    assert P.verletzte_eigenschaft(MODELLE["B"], zeuge) == ("ab",)


@pytest.mark.parametrize("kuerzel", list("BEFGIJLN") + ["G*", "I*", "J*"])
def test_jeder_zeuge_ist_ausfuehrbar_und_verletzt_die_bedingung(kuerzel):
    m = M.KRANWERTE.get(kuerzel) or MODELLE[kuerzel]
    zeuge = P.pruefe_M_strich(m, tiefe(m))
    assert zeuge is not None
    n1 = [zeuge.folge1.count(e) for e in m.ereignisse]
    n2 = [zeuge.folge2.count(e) for e in m.ereignisse]
    if zeuge.art == "gleich":
        assert n1 == n2
    else:
        assert [y - x for x, y in zip(n1, n2)] == [int(e == zeuge.zusatz) for e in m.ereignisse]
    assert P.verletzte_eigenschaft(m, zeuge)


def direkte_definition_M(modell, laenge):
    """Zählt alle ausführbaren Folgen bis zur Länge auf und prüft (M) wörtlich für alle Paare (Zählung, aktive Ereignisse)."""
    paare = set()

    def tiefer(z, zaehlung, rest):
        paare.add((zaehlung, frozenset(modell.aktiv(z))))
        if rest == 0:
            return
        for e in modell.aktiv(z):
            neu = tuple(n + (x == e) for n, x in zip(zaehlung, modell.ereignisse))
            tiefer(modell.uebergang(z, e), neu, rest - 1)

    tiefer(modell.start, (0,) * len(modell.ereignisse), laenge)
    for n1, e1 in paare:
        for n2, e2 in paare:
            if all(x <= y for x, y in zip(n1, n2)):
                ausser = {a for a, x, y in zip(modell.ereignisse, n1, n2) if x < y}
                if not (e1 - ausser) <= e2:
                    return False
    return True


@pytest.mark.parametrize("kuerzel", list(M.MODELLE))
def test_m_strich_gleich_der_direkten_definition_bis_laenge_8(kuerzel):
    m = MODELLE[kuerzel]
    assert (P.pruefe_M_strich(m, 8) is None) is direkte_definition_M(m, 8)


def test_direkte_definition_findet_bei_laenge_8_beide_urteile():
    """Gegenprobe: Bis Länge 8 gibt es Modelle mit und ohne Verstoß, die Prüfung ist also nicht trivial wahr."""
    urteile = {k: direkte_definition_M(m, 8) for k, m in MODELLE.items()}
    assert urteile["B"] is False and urteile["C"] is True and sum(urteile.values()) >= 4 and sum(urteile.values()) <= 10


def test_urteile_der_14_modelle_bis_zur_prueftiefe():
    """(M) bis zur Prüftiefe verletzt bei B, E, F, G, I, J, L, N."""
    verletzt = {k for k, m in MODELLE.items() if P.pruefe_M_strich(m, tiefe(m)) is not None}
    assert verletzt == set("BEFGIJLN")


def test_C_im_ganzen_zustandsraum_nur_wo_er_endlich_und_vertauschbar_ist():
    bewiesen = {k for k, m in MODELLE.items() if (g := P.pruefe_C_ganz(m)).vollstaendig and g.zeuge is None}
    assert bewiesen == {"C", "K", "M"}


@pytest.mark.parametrize("kuerzel", list(M.MODELLE))
def test_alle_14_modelle_ohne_unterbrechen(kuerzel):
    assert P.ohne_unterbrechen(MODELLE[kuerzel], tiefe(MODELLE[kuerzel]))


def test_unterbrechen_wird_erkannt():
    from dataclasses import replace
    unterbrechend = replace(MODELLE["B"], aktiv=lambda n: frozenset({"an"} if n == 2 else {"an", "ab"} if n else {"an"}))
    assert not P.ohne_unterbrechen(unterbrechend, 6)


def test_C_impliziert_M_an_allen_modellen_mit_C():
    for k, m in MODELLE.items():
        if P.pruefe_C(m, tiefe(m)) is None:
            assert P.pruefe_M_strich(m, tiefe(m)) is None, k


def test_spiele_ab_lehnt_nicht_ausfuehrbare_folgen_ab():
    with pytest.raises(ValueError):
        P.spiele_ab(MODELLE["C"], ("ab",))


@pytest.mark.parametrize("kuerzel,erwartet", [("A", True), ("B", True), ("D", True), ("I", False), ("J", False), ("L", False),
                                               ("M", True), ("H", True)])
def test_faustregel_nach_den_merkmalen(kuerzel, erwartet):
    assert M.faustregel(MODELLE[kuerzel]) is erwartet


def test_jede_anlage_hat_ihr_uhrenmodell_ausser_zwei_kraene_zum_auftrag():
    assert M.modell_zur_anlage("A2", "auftrag", "abweisen") is None
    erwartet = {("A1", "auftrag"): "G*", ("A1", "bedienung"): "H*", ("A2", "kran"): "I*", ("A3", "station"): "L",
                ("A4", "station"): "A"}
    for (a, r), k in erwartet.items():
        assert M.modell_zur_anlage(a, r, "abweisen").kuerzel == k
    assert M.modell_zur_anlage("A5", "station", "abweisen").kuerzel == "B"
    assert M.modell_zur_anlage("A5", "station", "anhalten").kuerzel == "C"
