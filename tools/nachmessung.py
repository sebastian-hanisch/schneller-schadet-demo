"""Nachmessung der Befunde mit dem Zufallsgenerator der Demo: Häufigkeiten der fünf Anlagen und lange Läufe gegen Warteschlangenformeln.

Aufruf:  python tools/nachmessung.py [--prozesse 3]      schreibt tools/nachmessung.json
Die Tabellen der 14 Modelle stehen in precomputed_sweep.json (generate_precomputed.py).
"""

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean, stdev

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ssn_constants as C  # noqa: E402
import ssn_evaluation as E  # noqa: E402
from ssn_simulation import ankunftsplan, simuliere  # noqa: E402
from ssn_zufall import ziehe_ticks  # noqa: E402
from ssn_zuordnung import Zahlen, laenge_fuer, ziehe_zahlen  # noqa: E402

ZIEL = Path(__file__).resolve().parent / "nachmessung.json"
UMFAENGE = (("eine", C.DEFAULT_FAKTOR), ("gruppe", C.FAKTOR_GRUPPE), ("alle", C.DEFAULT_FAKTOR))
FAELLE = [("A1", "auftrag", "abweisen", "bedienung"), ("A1", "auftrag", "abweisen", "ankunft"),
          ("A1", "bedienung", "abweisen", "bedienung"), ("A1", "bedienung", "abweisen", "ankunft"),
          ("A2", "auftrag", "abweisen", "bedienung"), ("A2", "auftrag", "abweisen", "ankunft"),
          ("A2", "kran", "abweisen", "bedienung"), ("A2", "kran", "abweisen", "ankunft"),
          ("A3", "station", "abweisen", "bedienung"), ("A4", "station", "abweisen", "bedienung"),
          ("A5", "station", "abweisen", "bedienung"), ("A5", "station", "abweisen", "ankunft"),
          ("A5", "station", "anhalten", "bedienung"), ("A5", "station", "anhalten", "ankunft")]


def einstellung(fall, umfang, faktor):
    anlage, regel, verhalten, ziel = fall
    return E.Einstellung(anlage, zu_a1=regel if anlage == "A1" else "auftrag", zu_a2=regel if anlage == "A2" else "auftrag",
                         voll=verhalten, ziel=ziel, umfang=umfang, faktor=faktor)


def schluessel(fall, umfang):
    return "|".join(fall + (umfang,))


def zelle(aufgabe):
    fall, umfang, faktor = aufgabe
    z = E.haeufigkeit(einstellung(fall, umfang, faktor))
    mediane = E.paare_medians(z)
    return schluessel(fall, umfang), {
        "abgang": z.anteil("abgang"), "auftrag": z.anteil("auftrag"), "durchlauf": z.anteil("durchlauf"),
        "abweichend": z.anteil("abweichend"), "mit_wahl": z.anteil("mit_wahl"), "ohne_wahl": z.ohne_wahl,
        "neu_abgewiesen": z.anteil("neu_abgewiesen"),
        "median_abgang_min": None if mediane["abgang"] is None else mediane["abgang"] / C.TICKS_JE_MIN,
        "median_auftrag_min": None if mediane["auftrag"] is None else mediane["auftrag"] / C.TICKS_JE_MIN,
        "blockierungen_median": E.quantil(z.blockierungen, 0.5), "blockierungen_min": z.blockierungen[0]}


# ---------------------------------------------------------------------- lange Läufe gegen Formeln (beide Zuordnungen, eigene Ströme)


def _eigene_zahlen(anlage, regel, seed, n):
    """Zahlen für die zweite Zuordnung aus **eigenen** Strömen (nicht aus einem Ausgangslauf abgeleitet): So prüft der Vergleich mit den
    Formeln die zweite Zuordnung für sich."""
    z = ziehe_zahlen(anlage, seed, laenge_fuer(n), mit_faktoren=False)
    mittel = 2.0 * C.TICKS_JE_MIN
    if regel == "bedienung":
        z.werte["folge"] = ziehe_ticks(seed, 50, mittel, n)
    if regel == "kran":
        z.werte["kran1"], z.werte["kran2"] = ziehe_ticks(seed, 51, mittel, n), ziehe_ticks(seed, 52, mittel, n)
    return Zahlen(z.werte, {})


def formel_lauf(aufgabe):
    """Mittlere Wartezeiten in Minuten eines langen Laufs (ohne die ersten `vorlauf` Aufträge): A1 je Klasse, A2 gesamt."""
    anlage, regel, seed, n, vorlauf = aufgabe
    z = _eigene_zahlen(anlage, regel, seed, n)
    quellen = len(C.ANLAGEN[anlage].abstand_min)
    plan = ankunftsplan([z.werte[f"a{q}"] for q in range(quellen)], n)
    lauf = simuliere(anlage, regel, z, plan)
    beginn = {b.auftrag: b.start for b in lauf.bearbeitungen}

    def warte(auftraege):
        return mean((beginn[a] - lauf.ankunft[a]) / C.TICKS_JE_MIN for a in auftraege if a >= vorlauf)

    if anlage == "A1":
        return (anlage, regel, warte(plan.nummern[0]), warte(plan.nummern[1]))
    return (anlage, regel, warte(range(n)), None)


SOLL = {"A1": (8 / 3, 40 / 3), "A2": (32 / 9, None)}        # Cobham (Eil, Standard); Erlang C


def formeln(pool, wiederholungen=40, n=60000, vorlauf=5000):
    aufgaben = [(a, r, 700_000 + i, n, vorlauf) for a, r in (("A1", "auftrag"), ("A1", "bedienung"), ("A2", "auftrag"), ("A2", "kran"))
                for i in range(wiederholungen)]
    ergebnis = {}
    for a, r, x, y in pool.map(formel_lauf, aufgaben):
        ergebnis.setdefault((a, r), []).append((x, y))
    zeilen = []
    for (a, r), werte in ergebnis.items():
        for k, soll in enumerate(SOLL[a]):
            if soll is None:
                continue
            reihe = [w[k] for w in werte]
            se = stdev(reihe) / len(reihe) ** 0.5
            zeilen.append({"anlage": a, "regel": r, "groesse": ("Eil", "Standard")[k] if a == "A1" else "alle", "soll": soll,
                           "mittel": mean(reihe), "standardfehler": se, "abstand_se": (mean(reihe) - soll) / se})
    return {"wiederholungen": wiederholungen, "auftraege": n, "vorlauf": vorlauf, "zeilen": zeilen}


def a3_nie_in_den_paaren(aufgabe):
    """A3: Paare, in denen ein Container des Ausgangslaufs nie fertig wird (2 000 Paare je Umfang)."""
    umfang, faktor = aufgabe
    e = E.normalisiere(einstellung(("A3", "station", "abweisen", "bedienung"), umfang, faktor))
    anzahl = 0
    for i in range(C.PAARE):
        seed = C.PAAR_SEED_START + i
        anzahl += bool(E.vergleiche(E.rechne_paar(E.wahl_je_paar(e, seed), seed)).nie)
    return umfang, anzahl


def a3_kaikran_1_auf_30_prozent(seeds=range(1, 401)):
    """A3, Gruppe Kaikran 1 auf 30 %, 150 Aufträge: bei wie vielen Zufalls-Seeds wird ein Container nie fertig, von welchem Kaikran
    stammen diese Container, und welcher Anteil der Rückfahrten geht in diesen Läufen zu Kaikran 2 (Ausgangslauf, verkürzt)?"""
    e = E.Einstellung("A3", umfang="gruppe", gruppe="kai1", faktor=C.FAKTOR_MIN)
    betroffen, kaikraene, anteile = 0, set(), []
    for s in seeds:
        p = E.rechne_paar(e, s)
        v = E.vergleiche(p)
        if v.nie:
            betroffen += 1
            kaikraene |= {kai + 1 for kai, _ in v.nie}
            anteile.append([mean(wert == 1 for _, _, wert, _ in lauf.wahlen) for lauf in (p.basis, p.schnell)])
    return {"seeds": len(seeds), "mit_nie": betroffen, "kaikraene": sorted(kaikraene),
            "rueckfahrten_kai2_basis": 100.0 * mean(a for a, _ in anteile),
            "rueckfahrten_kai2_verkuerzt": 100.0 * mean(b for _, b in anteile)}


def zeiten_messen():
    """Dauer eines gezeigten Paars und einer Häufigkeit über 2 000 Paare (ein Prozess, ohne Pool)."""
    t = time.time()
    for seed in range(50):
        E.vergleiche(E.rechne_paar(E.Einstellung("A1"), seed + 1))
    paar_ms = (time.time() - t) / 50 * 1000
    werte = {}
    for name, e in (("A1, eine Zahl, 150 Aufträge", E.Einstellung("A1")),
                    ("A4, alle einzeln, 150 Aufträge", E.Einstellung("A4", umfang="alle")),
                    ("A3, eine Zahl, 300 Aufträge", E.Einstellung("A3", gruppe="kai1", n=300)),
                    ("A4, alle einzeln, 300 Aufträge", E.Einstellung("A4", umfang="alle", n=300))):
        t = time.time()
        E.haeufigkeit(e)
        werte[name] = time.time() - t
    return {"paar_ms": paar_ms, "haeufigkeit_s": werte}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prozesse", type=int, default=3)
    args = parser.parse_args()
    t0 = time.time()
    aufgaben = [(fall, umfang, faktor) for fall in FAELLE for umfang, faktor in UMFAENGE]
    with ProcessPoolExecutor(max_workers=args.prozesse) as pool:
        zellen = dict(pool.map(zelle, aufgaben))
        print(f"Häufigkeiten: {time.time() - t0:.0f} s", flush=True)
        lange = formeln(pool)
        print(f"Formeln: {time.time() - t0:.0f} s", flush=True)
        a3_paare = dict(pool.map(a3_nie_in_den_paaren, UMFAENGE))
        print(f"A3: {time.time() - t0:.0f} s", flush=True)
    daten = {"paare": C.PAARE, "auftraege": C.DEFAULT_N, "zellen": zellen, "formeln": lange,
             "a3_nie": {"paare_je_umfang": a3_paare, "kai1_30_prozent": a3_kaikran_1_auf_30_prozent()},
             "zeiten": zeiten_messen()}
    ZIEL.write_text(json.dumps(daten, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for k, v in zellen.items():
        print(f"{k:44s} n-ter {v['abgang']:5.1f}  Auftrag {v['auftrag']:5.1f}  Durchlauf {v['durchlauf']:5.1f}  abw {v['abweichend']:5.1f}"
              f"  Wahl {v['mit_wahl']:5.1f}  ohneWahl {v['ohne_wahl']}  neu_abg {v['neu_abgewiesen']:5.1f}  Median {v['median_abgang_min']}"
              f" / {v['median_auftrag_min']}  Blk {v['blockierungen_median']} min {v['blockierungen_min']}")
    for z in lange["zeilen"]:
        print(z)
    print(daten["zeiten"])
    print(f"Gesamt {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
