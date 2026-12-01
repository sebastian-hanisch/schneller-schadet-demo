"""Gemeinsame Fixtures: die Mini-Instanzen, an denen jede Einheit von Hand geprüft wird. Zeiten in ganzen Ticks.

M1 (ein Kran mit Vorrang): A (Standard, Ankunft 0, Dauer 8), B (Standard, 2, 10), C (Eil, 7, 2).
  Basis:                 A 0–8, C 8–10, B 10–20            Abgänge 8, 10, 20
  A auf 6, zum Auftrag:  A 0–6, B 6–16, C 16–18            Abgänge 6, 16, 18   (2. Abgang 6 später, C 8 später)
  A auf 6, n-te Bed.:    Zahlen 8, 2, 10 in Bedienfolge:
                         A 0–6, B 6–8, C 8–18              Abgänge 6, 8, 18    (kein n-ter Abgang später, C 8 später)
M2 (zwei Kräne): Ankünfte A 0, B 1, C 2.
  Zum Kran (Kran 1: 4, 2; Kran 2: 6, 10): Basis A 0–4 (Kran 1), B 1–7 (Kran 2), C 4–6 (Kran 1)   Abgänge 4, 6, 7
    erste Zahl von Kran 2 auf 2: B 1–3, C auf Kran 2 3–13                                          Abgänge 3, 4, 13
  Zum Auftrag (A 4, B 6, C 2): gleiche Basis; B auf 2: C 3–5                                       Abgänge 3, 4, 5
M3 (zwei Plätze, abweisen): Bearbeitungen je 4, Ankunftsabstände 1, 1, 6, 12 (dann 100):
  Ankünfte 1, 2, 8, 20                                    Abgänge 5, 9, 13, 24
  dritter Abstand auf 2 (Ankünfte 1, 2, 4, 16): Lkw 3 wird abgewiesen   Abgänge 5, 9, 20
M4 (Vorrangregel): zwei Plätze, Bearbeitung 4, Ankünfte 1, 2, 5: Bei Tick 5 endet Lkw 1 und kommt Lkw 3.
  Ende zuerst: Lkw 3 wird angenommen. Mit vertauschtem Rang wird er abgewiesen.
M5 (Prüfer): die vier Urteile der Arbeit, siehe test_pruefer.py.
M6 (Gate vor Kran mit zwei Plätzen): Ankunftsabstände 1, 1, 1; Gate je 1; Kran 10, 1, 1.
  Lkw 1: Gate 1–2, Kran 2–12. Lkw 2: Gate 2–3, wartet am Kran. Lkw 3: Gate 3–4, Kran voll: Gate blockiert.
  Bei 12 rückt Lkw 3 nach                                  Abgänge 12, 13, 14; 1 Blockierung
M7 (Umlauf mit Rückfahrtwahl): kai1 = 3, 4, 9, …; kai2 = 5, 1, 9, …; block = 2, 2, 2, …; 2 Abgänge.
  t0: K1-1 (0–3), K2-1 (0–5). t3: Block K1-1 (3–5), K1-2 (3–7).
  t5: erst Kaikran 2 (Stationsnummer 1), K2-1 an den Block, K2-2 (5–6); dann Blockende: K1-1 geht,
      je ein Fahrzeug an beiden Kaikränen: zurück zu Kaikran 1. Block K2-1 (5–7).
  t7: erst Kaikran 1 (K1-2 fertig), dann Blockende: K2-1 geht; Kaikran 1 hat 1, Kaikran 2 hat 0 Fahrzeuge: zu Kaikran 2.
      Abgänge 5, 7.
  K2-1 auf 2: t2 Block K2-1 (2–4), K2-2 (2–3). t4: K2-1 geht, Kaikran 1 hat 1, Kaikran 2 hat 0 Fahrzeuge:
      zurück zu Kaikran 2 (geänderte Wahl).            Abgänge 4, 6
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ssn_simulation import ankunftsplan  # noqa: E402
from ssn_zuordnung import Zahlen  # noqa: E402

GROSS = 10_000        # „kommt nicht mehr vor“


def auffuellen(werte: dict, laenge: int = 12) -> Zahlen:
    """Jede Folge hinten mit großen Werten auffüllen, damit die Simulation nie am Ende einer Folge steht."""
    return Zahlen({k: list(v) + [GROSS] * (laenge - len(v)) for k, v in werte.items()}, {})


@pytest.fixture
def m1():
    zahlen = auffuellen({"a0": [7], "a1": [0, 2], "k0": [2], "k1": [8, 10]})
    plan = ankunftsplan([zahlen.werte["a0"], zahlen.werte["a1"]], 3)
    return zahlen, plan


@pytest.fixture
def m2():
    zahlen = auffuellen({"a0": [0, 1, 1], "job": [4, 6, 2]})
    plan = ankunftsplan([zahlen.werte["a0"]], 3)
    return zahlen, plan


@pytest.fixture
def m3():
    zahlen = auffuellen({"a0": [1, 1, 6, 12, 100], "station": [4, 4, 4, 4, 4]})
    return zahlen, ankunftsplan([zahlen.werte["a0"]], 4)


@pytest.fixture
def m4():
    zahlen = auffuellen({"a0": [1, 1, 3], "station": [4, 4, 4]})
    return zahlen, ankunftsplan([zahlen.werte["a0"]], 3)


@pytest.fixture
def m6():
    zahlen = auffuellen({"a0": [1, 1, 1], "gate": [1, 1, 1], "kran": [10, 1, 1]})
    return zahlen, ankunftsplan([zahlen.werte["a0"]], 3)


@pytest.fixture
def m7():
    return auffuellen({"kai1": [3, 4, 9], "kai2": [5, 1, 9], "block": [2, 2, 2]})
