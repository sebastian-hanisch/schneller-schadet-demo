"""Erzeugt `precomputed_sweep.json`: Tabelle der 14 Modelle, „im Mittel“ und Gleichstände.

Aufruf:  python generate_precomputed.py [--prozesse 3]
Rechnet nur mit ssn_vorrechnen.py; alle Zufalls-Seeds stehen in ssn_constants.py.
"""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ssn_constants as C
import ssn_modelle as M
import ssn_vorrechnen as V

ZIEL = Path(__file__).resolve().parent / "precomputed_sweep.json"


def _positivkontrolle(kuerzel):
    return kuerzel, V.gemeinsamer_strom(kuerzel)


def erzeuge(prozesse: int) -> dict:
    dauer = {}
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        t = time.time()
        tabelle = list(pool.map(V.tabellenzeile, list(M.MODELLE)))
        dauer["tabelle"] = time.time() - t
        print(f"Tabelle der Modelle: {dauer['tabelle']:.0f} s", flush=True)
        t = time.time()
        ohne_verstoss = [z["modell"] for z in tabelle if not z["m_verletzt"]]
        kontrolle = dict(pool.map(_positivkontrolle, ohne_verstoss))
        dauer["positivkontrolle"] = time.time() - t
        print(f"Positivkontrolle: {dauer['positivkontrolle']:.0f} s", flush=True)
        t = time.time()
        mittel = list(pool.map(V.mittelwert_zeile, list(M.MODELLE) + list(M.KRANWERTE)))
        dauer["mittel"] = time.time() - t
        print(f"Im Mittel: {dauer['mittel']:.0f} s", flush=True)
        t = time.time()
        gleich = list(pool.map(V.gleichstand_zeile, list(M.MODELLE)))
        dauer["gleichstaende"] = time.time() - t
        print(f"Gleichstände: {dauer['gleichstaende']:.0f} s", flush=True)
    meta = {"paare": C.PAARE, "paar_seed_start": C.PAAR_SEED_START, "ereignisse": C.TABELLE_EREIGNISSE,
            "mittel_paare": C.MITTEL_PAARE, "gleichstand_saetze": C.GLEICHSTAND_SAETZE,
            "gleichstand_ereignisse": C.GLEICHSTAND_EREIGNISSE}
    return {"meta": meta, "tabelle": tabelle, "positivkontrolle": kontrolle, "mittel": mittel, "gleichstaende": gleich}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prozesse", type=int, default=3)
    args = parser.parse_args()
    daten = erzeuge(args.prozesse)
    ZIEL.write_text(json.dumps(daten, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("geschrieben:", ZIEL.name, flush=True)


if __name__ == "__main__":
    main()
