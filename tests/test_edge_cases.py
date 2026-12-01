"""Randfälle: ein und zwei Aufträge, nur Gleichstände, Faktor an den Grenzen, Reglerränder."""

import pytest
from conftest import auffuellen

import ssn_constants as C
import ssn_evaluation as E
import ssn_rekursion as R
import ssn_simulation as S
from ssn_zuordnung import Auswahl, kuerzen

FAELLE = [("A1", "auftrag", "abweisen"), ("A1", "bedienung", "abweisen"), ("A2", "auftrag", "abweisen"), ("A2", "kran", "abweisen"),
          ("A3", "station", "abweisen"), ("A4", "station", "abweisen"), ("A5", "station", "abweisen"),
          ("A5", "station", "anhalten")]


def einstellung(anlage, regel, verhalten, **werte):
    return E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                         voll=verhalten, **werte)


@pytest.mark.parametrize("anlage,regel,verhalten", FAELLE)
@pytest.mark.parametrize("n", [1, 2, 3])
def test_ein_zwei_drei_auftraege(anlage, regel, verhalten, n):
    for umfang in ("eine", "alle"):
        for seed in (1, 2, 3):
            p = E.rechne_paar(einstellung(anlage, regel, verhalten, n=n, umfang=umfang, nummer=1, gruppe="kai1"), seed)
            v = E.vergleiche(p)
            assert len(p.schnell.abgaenge) >= len(p.basis.abgaenge) >= 1
            assert all(x[4] for x in E.gegenprobe(p))
            if n == 1 and anlage != "A3":
                assert v.spaet_n == [] and v.spaet_auftrag == {}


@pytest.mark.parametrize("faktor", [C.FAKTOR_MIN, C.FAKTOR_MAX])
@pytest.mark.parametrize("anlage,regel,verhalten", FAELLE)
def test_faktor_an_den_grenzen_mit_dem_laengsten_lauf(anlage, regel, verhalten, faktor):
    p = E.rechne_paar(einstellung(anlage, regel, verhalten, n=C.N_MAX, umfang="gruppe", faktor=faktor), 7)
    assert E.verkuerzt_etwas(p) and all(x[4] for x in E.gegenprobe(p))


@pytest.mark.parametrize("seed", [C.SEED_MIN, C.SEED_MAX])
@pytest.mark.parametrize("nummer", [C.NUMMER_MIN, C.NUMMER_MAX])
@pytest.mark.parametrize("anlage", list(C.ANLAGEN))
def test_nummer_und_seed_an_den_raendern(anlage, nummer, seed):
    for station in C.STATIONSCODES.get(anlage, ("alle",)):
        p = E.rechne_paar(E.Einstellung(anlage, nummer=nummer, gruppe=station, n=C.N_MIN), seed)
        assert E.verkuerzt_etwas(p)


def test_nur_gleichstaende_alle_dauern_gleich():
    """Alle Abstände und Dauern gleich: sehr viele Gleichstände; Simulator und Rekursion stimmen überein."""
    zahlen = auffuellen({"a0": [2] * 30, "station": [4] * 30}, 60)
    plan = S.ankunftsplan([zahlen.werte["a0"]], 20)
    lauf = S.simuliere("A5", "station", zahlen, plan)
    assert lauf.gleichstaende > 0
    assert R.abweisen([2 * (i + 1) for i in range(20)], zahlen.werte["station"])[0] == lauf.abgaenge


def test_verkuerzen_auf_das_minimum_ein_tick():
    zahlen = auffuellen({"a0": [5, 5], "job": [1, 2]})
    kurz = kuerzen(zahlen, Auswahl(reihen=(("job", 0, 1),)), 30)
    assert kurz.werte["job"][:2] == [1, 1]
    plan = S.ankunftsplan([zahlen.werte["a0"] + [10**6]], 2)
    assert S.simuliere("A2", "auftrag", kurz, plan).abgaenge == [6, 11]


def test_leere_listen_der_rekursionen():
    assert R.n_te_bedienung([], []) == [] and R.kiefer_wolfowitz([], []) == []
    assert R.tandem_blockierung([], [], []) == ([], 0) and R.abweisen([], []) == ([], [])
    assert R.angehalten([], [], 0) == [] and R.auftragsweise_vorrang([], [], None) == []
    assert R.auftragsweise_zwei_kraene([], None) == []


def test_spaeter_bei_gleichem_lauf_ist_leer():
    p = E.rechne_paar(E.Einstellung("A2", zu_a2="kran", n=50), 4)
    assert E.spaeter_nter_abgang(p.basis.abgaenge, p.basis.abgaenge) == []
    assert E.spaeter_auftrag(p.basis.fertig, p.basis.fertig) == {}
    assert E.erste_geaenderte_wahl(p.basis, p.basis) is None
