"""Zufall: die vektorisierte Fassung gegen die skalare Vorlage `ssn_rng` (decimal), Ströme je Zweck, Ticks."""

import math

import numpy as np
import pytest

import ssn_constants as C
import ssn_rng
import ssn_zufall as F
from ssn_zuordnung import folgen_beschreibung, ziehe_zahlen


def ulp_abstand(a, b):
    """Zahl der darstellbaren Gleitkommazahlen zwischen a und b (gleiches Vorzeichen vorausgesetzt)."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    assert np.all(np.signbit(a) == np.signbit(b))
    return np.abs(np.abs(a).view(np.int64) - np.abs(b).view(np.int64))


def test_splitmix64_startwerte():
    """Veröffentlichte erste Ausgabe von SplitMix64 mit Zustand 0."""
    assert ssn_rng.SplitMix64(0).next_u64() == 0xE220A8397B1DCDAF


def test_ssn_rng_ist_die_unveraenderte_vorlage():
    from pathlib import Path
    vorlage = Path(__file__).resolve().parents[2] / "sebastianhanisch-website" / "tools" / "templates" / "rng_splitmix64_exact.py"
    if not vorlage.exists():
        pytest.skip("Vorlage liegt nur im Projektordner")
    kopie = Path(__file__).resolve().parent.parent / "ssn_rng.py"
    assert kopie.read_text(encoding="utf-8") == vorlage.read_text(encoding="utf-8")


@pytest.mark.parametrize("zustand", [0, 1, 35, 2**63 + 12345, 2**64 - 1])
def test_gleichverteilung_ist_bitgleich_zur_vorlage(zustand):
    ref = ssn_rng.SplitMix64(zustand)
    assert F.gleichverteilt(zustand, 500).tolist() == [ref.random() for _ in range(500)]


def test_logarithmus_hoechstens_ein_ulp():
    x = 1.0 - F.gleichverteilt(7, 3000)
    x = np.concatenate([x, [1.0, 2.0**-53, 1.0 - 2.0**-53, 1e-12, 0.5, 0.75, 1.4142135623730951]])
    ref = np.array([ssn_rng.exact_log(float(v)) for v in x])
    assert ulp_abstand(F.vln(x)[ref != 0], ref[ref != 0]).max() <= 1
    assert F.vln(np.array([1.0]))[0] == 0.0


@pytest.mark.parametrize("mittel_min", [1.6, 2.0, 4.57, 5.0])
def test_ticks_gleich_der_skalaren_vorlage(mittel_min):
    """Aufgerundet auf ganze Ticks liefern Vorlage (`expovariate`) und vektorisierte Fassung dieselben Dauern."""
    zustand = F.strom_zustand(35, 3)
    ref = ssn_rng.SplitMix64(zustand)
    mittel = mittel_min * C.TICKS_JE_MIN
    soll = [max(1, math.ceil(ref.expovariate(mittel))) for _ in range(1500)]
    assert F.ziehe_ticks(35, 3, mittel, 1500) == soll


def test_ticks_sind_ganze_zahlen_ab_eins():
    u = np.array([0.0, 1e-300, 0.5, 1.0 - 2.0**-53])
    t = F.ticks_aus_gleichverteilt(u, 120000.0)
    assert t.dtype == np.int64 and t.min() >= 1 and t[0] == 1
    assert t[2] == math.ceil(120000.0 * math.log(2.0))
    assert all(isinstance(v, int) for v in F.ziehe_ticks(1, 1, 1000.0, 20))


def test_eine_laengere_liste_beginnt_mit_denselben_zahlen():
    assert F.ziehe_ticks(4, 2, 1000.0, 100) == F.ziehe_ticks(4, 2, 1000.0, 5000)[:100]


def test_zweck_ausserhalb_ist_ein_fehler():
    for zweck in (0, 256):
        with pytest.raises(ValueError):
            F.strom_zustand(1, zweck)


def test_stroeme_je_zweck_und_seed_verschieden():
    zwecke = set()
    for anlage in C.ANLAGEN:
        zwecke |= {z for _, z, _ in folgen_beschreibung(anlage)}
    zwecke |= set(C.ZWECK_ERWEITERUNG_KRAN) | {C.ZWECK_WAHL}
    zwecke |= {C.ZWECK_FAKTOR + z for z in zwecke if z != C.ZWECK_WAHL}
    zustaende = [F.strom_zustand(s, z) for s in range(1, 60) for z in sorted(zwecke)]
    assert len(set(zustaende)) == len(zustaende)


def test_je_anlage_keine_zwei_folgen_auf_demselben_zweck():
    for anlage in C.ANLAGEN:
        zwecke = [z for _, z, _ in folgen_beschreibung(anlage)]
        assert len(set(zwecke)) == len(zwecke), anlage
        assert not set(zwecke) & set(C.ZWECK_ERWEITERUNG_KRAN) and C.ZWECK_WAHL not in zwecke


def test_einzelfaktoren_liegen_zwischen_der_haelfte_und_eins():
    z = ziehe_zahlen("A1", 9, 5000)
    f = np.array(z.faktoren["k0"])
    assert f.min() >= 500_000 and f.max() < 1_000_000
    assert f.mean() == pytest.approx(750_000, rel=0.01)


@pytest.mark.parametrize("anlage", list(C.ANLAGEN))
def test_mittel_und_streuung_der_gezogenen_dauern(anlage):
    z = ziehe_zahlen(anlage, 7, 200_000, mit_faktoren=False)
    for name, _, mittel in folgen_beschreibung(anlage):
        werte = np.array(z.werte[name]) / C.TICKS_JE_MIN
        assert werte.mean() == pytest.approx(mittel, rel=0.015), name
        assert werte.std() == pytest.approx(mittel, rel=0.025), name
