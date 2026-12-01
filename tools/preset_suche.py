"""Sucht Zufalls-Seed, Station und Auftragsnummer der Presets nach den vorher festgelegten Kriterien (tools/PRESET_SWEEP.md).

Aufruf:  python tools/preset_suche.py
"""

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ssn_constants as C  # noqa: E402
import ssn_evaluation as E  # noqa: E402

MIN = C.TICKS_JE_MIN
NAMEN = list(C.PRESETS)


def band(zelle, groesse):
    """(Median, 90. Perzentil) der größten Verspätung in den betroffenen Paaren, in Ticks."""
    werte = zelle.verspaetung_abgang if groesse == "abgang" else zelle.verspaetung_auftrag
    return E.quantil(werte, 0.5), E.quantil(werte, 0.9)


def im_band(x, b):
    return b[0] <= x <= b[1]


def kriterium(nr: int, p, v, baender: dict) -> bool:
    """Kriterium des Presets Nummer nr (1 bis 7) für das Paar p mit Vergleich v."""
    if nr == 1:
        return bool(v.spaet_n) and v.groesste_n >= MIN and im_band(v.groesste_n, baender[1])
    if nr == 2:
        return not v.spaet_n and v.groesste_auftrag >= MIN and im_band(v.groesste_auftrag, baender[2])
    if nr == 3:
        return bool(v.spaet_n) and im_band(v.groesste_n, baender[3])
    if nr == 4:
        return not v.spaet_n and not v.spaet_auftrag and v.frueher_n > 0
    if nr == 5:
        return (bool(v.spaet_n) and v.wahl is not None and v.wahl[0] == "rueckfahrt" and v.wahl_vor_verspaetung
                and im_band(v.groesste_n, baender[5]))
    if nr == 6:
        if not (v.spaet_n and im_band(v.groesste_n, baender[6])):
            return False
        return not E.vergleiche(E.rechne_paar(replace(p.einstellung, ziel="bedienung"))).spaet_n
    if nr == 7:
        return p.basis.blockierungen >= 5 and not v.spaet_n and not v.spaet_auftrag
    raise ValueError(nr)


def ergebnis(nr, e):
    p = E.rechne_paar(e)
    return p, E.vergleiche(p)


def erfuellt(nr, e, baender):
    p, v = ergebnis(nr, e)
    return kriterium(nr, p, v, baender)


def baender_rechnen() -> dict:
    baender = {}
    for nr, groesse in ((1, "abgang"), (2, "auftrag"), (3, "abgang"), (5, "abgang"), (6, "abgang")):
        e = E.haeufigkeit_schluessel(E.aus_preset(NAMEN[nr - 1]))
        baender[nr] = band(E.haeufigkeit(e), groesse)
        print(f"Preset {nr}: Median {baender[nr][0] / MIN:.2f} min, 90. Perzentil {baender[nr][1] / MIN:.2f} min", flush=True)
    return baender


def suche(baender) -> dict:
    gefunden = {}
    eins, zwei = E.aus_preset(NAMEN[0]), E.aus_preset(NAMEN[1])
    for seed in range(1, C.SEED_MAX + 1):
        treffer = next((k for k in range(1, C.NUMMER_MAX + 1)
                        if erfuellt(1, replace(eins, seed=seed, nummer=k), baender)
                        and erfuellt(2, replace(zwei, seed=seed, nummer=k), baender)), None)
        if treffer:
            gefunden[1] = gefunden[2] = {"seed": seed, "nummer": treffer}
            break
    drei, vier = E.aus_preset(NAMEN[2]), E.aus_preset(NAMEN[3])
    seed = next(s for s in range(1, C.SEED_MAX + 1)
                if erfuellt(3, replace(drei, seed=s), baender) and erfuellt(4, replace(vier, seed=s), baender))
    gefunden[3] = gefunden[4] = {"seed": seed}
    fuenf = E.aus_preset(NAMEN[4])
    gefunden[5] = next({"seed": s, "gruppe": g, "nummer": k} for s in range(1, C.SEED_MAX + 1)
                       for g in C.STATIONSCODES["A3"] for k in range(1, C.NUMMER_MAX + 1)
                       if erfuellt(5, replace(fuenf, seed=s, gruppe=g, nummer=k), baender))
    sechs = E.aus_preset(NAMEN[5])
    gefunden[6] = next({"seed": s, "nummer": k} for s in range(1, C.SEED_MAX + 1) for k in range(1, C.NUMMER_MAX + 1)
                       if erfuellt(6, replace(sechs, seed=s, nummer=k), baender))
    sieben = E.aus_preset(NAMEN[6])
    gefunden[7] = next({"seed": s} for s in range(1, C.SEED_MAX + 1) if erfuellt(7, replace(sieben, seed=s), baender))
    return gefunden


def beschreibe(nr, baender):
    e = E.aus_preset(NAMEN[nr - 1])
    p, v = ergebnis(nr, e)
    return (f"Preset {nr} „{NAMEN[nr - 1]}“: Seed {e.seed}, Nummer {e.nummer}, Gruppe {e.gruppe}: spätere n-te Abgänge {len(v.spaet_n)} "
            f"(größte {v.groesste_n / MIN:.2f} min), spätere Aufträge {len(v.spaet_auftrag)} (größte {v.groesste_auftrag / MIN:.2f} min), "
            f"frühere n-te Abgänge {v.frueher_n}, Blockierungen {p.basis.blockierungen}, Kriterium {kriterium(nr, p, v, baender)}")


def main():
    baender = baender_rechnen()
    for nr, werte in sorted(suche(baender).items()):
        print(f"gefunden {nr}: {werte}", flush=True)
    for nr in range(1, 8):
        print(beschreibe(nr, baender), flush=True)


if __name__ == "__main__":
    main()
