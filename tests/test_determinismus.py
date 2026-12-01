"""Gleicher Zufalls-Seed, gleiches Ergebnis, auch in zwei getrennten Prozessen mit verschiedener Hash-Randomisierung."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROGRAMM = (
    "import hashlib, sys; sys.path.insert(0, sys.argv[1]); import ssn_evaluation as E, ssn_vorrechnen as V; "
    "ergebnis = []\n"
    "for anlage in ('A1', 'A2', 'A3', 'A4', 'A5'):\n"
    "    p = E.rechne_paar(E.Einstellung(anlage, umfang='alle', n=120, zu_a1='bedienung', zu_a2='kran'), 7)\n"
    "    ergebnis.append((p.basis.abgaenge, p.schnell.abgaenge, str(E.vergleiche(p).wahl)))\n"
    "ergebnis.append(E.haeufigkeit(E.Einstellung('A3'), paare=20))\n"
    "ergebnis.append(V.gleichstand_zeile('E', saetze=5, ereignisse=40))\n"
    "print(hashlib.sha256(repr(ergebnis).encode()).hexdigest())"
)


def test_zwei_prozesse_liefern_dasselbe():
    ausgaben = []
    for hashseed in ("1", "2"):
        umgebung = dict(os.environ, PYTHONHASHSEED=hashseed)
        lauf = subprocess.run([sys.executable, "-c", PROGRAMM, str(ROOT)], capture_output=True, text=True, check=True,
                              env=umgebung, stdin=subprocess.DEVNULL)
        ausgaben.append(lauf.stdout)
    assert ausgaben[0] == ausgaben[1] and ausgaben[0].strip()
