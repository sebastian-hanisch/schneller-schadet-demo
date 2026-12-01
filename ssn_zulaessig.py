"""Unabhängiger Zulässigkeitsprüfer eines Laufs: prüft den Plan gegen die Annahmen der Anlage, ohne Ereignisliste und ohne Rekursion.

Er läuft auch in der App für das gezeigte Paar. Rückgabe: Liste der verletzten Regeln (leer: kein Verstoß gefunden)."""

import ssn_constants as C
from ssn_simulation import Lauf


def pruefe_dauern(lauf: Lauf, zahlen) -> list:
    """Jede Bearbeitung dauert genau so lange wie die ihr zugeteilte Zahl."""
    return [f"Dauer stimmt nicht: Station {b.station}, Auftrag {b.auftrag}" for b in lauf.bearbeitungen
            if b.ende - b.start != zahlen.werte[b.strom][b.index]]


def pruefe_zuordnung(lauf: Lauf, anlage: str, regel: str, klassen: dict | None = None) -> list:
    """Die Zahl jeder Bearbeitung ist die, die die Zuordnung verlangt (aus dem Plan selbst abgezählt)."""
    fehler = []
    nach_beginn = sorted(lauf.bearbeitungen, key=lambda b: b.start)
    if regel == "bedienung":
        if [b.index for b in nach_beginn] != list(range(len(nach_beginn))) or {b.strom for b in nach_beginn} - {"folge"}:
            fehler.append("Die n-te Bedienung benutzt nicht die n-te Zahl")
    elif regel in ("kran", "station"):
        namen = {"A2": ("kran1", "kran2"), "A3": ("kai1", "kai2", "block"), "A4": ("gate", "kran"), "A5": ("station",)}[anlage]
        for station, name in enumerate(namen):
            eigene = [b for b in nach_beginn if b.station == station]
            if [(b.strom, b.index) for b in eigene] != [(name, m) for m in range(len(eigene))]:
                fehler.append(f"Station {station}: Die m-te Bedienung benutzt nicht die m-te Zahl")
    elif anlage == "A2":
        if any((b.strom, b.index) != ("job", b.auftrag) for b in lauf.bearbeitungen):
            fehler.append("Ein Auftrag benutzt nicht seine eigene Zahl")
    else:                                    # A1 zum Auftrag: die j-te Zahl der Klasse gehört zum j-ten Auftrag der Klasse
        for klasse in (0, 1):
            eigene = sorted(a for a, k in klassen.items() if k == klasse)
            for b in lauf.bearbeitungen:
                if klassen[b.auftrag] == klasse and (b.strom, b.index) != (f"k{klasse}", eigene.index(b.auftrag)):
                    fehler.append("Ein Auftrag benutzt nicht die Zahl seiner Klasse an seinem Platz")
    return fehler


def pruefe_ueberlappung(lauf: Lauf) -> list:
    """Eine Station bearbeitet höchstens einen Auftrag zugleich."""
    fehler = []
    for station in {b.station for b in lauf.bearbeitungen}:
        eigene = sorted((b.start, b.ende) for b in lauf.bearbeitungen if b.station == station)
        if any(s2 < e1 for (_, e1), (s2, _) in zip(eigene, eigene[1:])):
            fehler.append(f"Station {station} bearbeitet zwei Aufträge zugleich")
    return fehler


def _immer_belegt(intervalle: list, von: int, bis: int) -> bool:
    """Ist [von, bis) lückenlos von den (sortierten, überschneidungsfreien) Bearbeitungsintervallen überdeckt?"""
    stand = von
    for s, e in intervalle:
        if e <= stand:
            continue
        if s > stand:
            break
        stand = e
        if stand >= bis:
            return True
    return stand >= bis


def pruefe_kein_leerlauf(lauf: Lauf, stationen: int) -> list:
    """A1, A2: Solange ein Auftrag wartet, ist jeder Kran belegt."""
    belegt = [sorted((b.start, b.ende) for b in lauf.bearbeitungen if b.station == s) for s in range(stationen)]
    fehler = []
    for b in lauf.bearbeitungen:
        wartet_seit = lauf.ankunft[b.auftrag]
        if b.start > wartet_seit and not all(_immer_belegt(iv, wartet_seit, b.start) for iv in belegt):
            fehler.append(f"Auftrag {b.auftrag} wartet, obwohl ein Kran frei ist")
    return fehler


def pruefe_vorrang(lauf: Lauf, klassen: dict) -> list:
    """A1: Kein Standardauftrag beginnt, während ein früher angekommener Eilauftrag wartet; je Klasse der Reihe nach."""
    fehler = []
    beginn = {b.auftrag: b.start for b in lauf.bearbeitungen}
    eil = [a for a, k in klassen.items() if k == 0 and a in beginn]
    for a, k in klassen.items():
        if k == 1 and a in beginn and any(lauf.ankunft[x] < beginn[a] < beginn[x] for x in eil):
            fehler.append(f"Standardauftrag {a} wird einem wartenden Eilauftrag vorgezogen")
    for klasse in (0, 1):
        folge = [beginn[a] for a in sorted(a for a, k in klassen.items() if k == klasse and a in beginn)]
        if folge != sorted(folge):
            fehler.append("Innerhalb einer Klasse wird die Reihenfolge nicht eingehalten")
    return fehler


def pruefe_reihe(lauf: Lauf) -> list:
    """A2: Beginne in Ankunftsfolge."""
    beginn = [b.start for b in sorted(lauf.bearbeitungen, key=lambda b: b.auftrag)]
    return [] if beginn == sorted(beginn) else ["Die Schlange wird nicht der Reihe nach bedient"]


def pruefe_blockieren(lauf: Lauf) -> list:
    """A4: Das Gate beginnt den nächsten Lkw erst, wenn der vorige einen Platz am Kran bekommen hat; der Kran beginnt nach dem Gate."""
    gate = {b.auftrag: b for b in lauf.bearbeitungen if b.station == 0}
    kran = {b.auftrag: b for b in lauf.bearbeitungen if b.station == 1}
    fehler = []
    for j, b in gate.items():
        if j in kran and kran[j].start < b.ende:
            fehler.append(f"Lkw {j} beginnt am Kran vor dem Ende am Gate")
        vorige = j - 1 - C.PLAETZE_KRAN_A4          # bevor Lkw j beginnt, muss j-1 am Kran sein: dann ist j-1-Plätze abgegangen
        if vorige >= 0 and (vorige not in kran or kran[vorige].ende > b.start):
            fehler.append(f"Lkw {j} beginnt am Gate, obwohl der vorige keinen Platz am Kran hat")
    return fehler


def pruefe_plaetze(lauf: Lauf, plaetze: int) -> list:
    """A5: nie mehr als `plaetze` Lkw in der Station; abgewiesen wird nur, wer eine volle Station vorfindet."""
    angenommen = [a for a in lauf.ankunft if a not in lauf.abgewiesen]

    def in_station(t, ohne):
        return sum(1 for x in angenommen if x != ohne and lauf.ankunft[x] <= t < lauf.fertig.get(x, t + 1) and x < ohne)

    fehler = [f"Mehr als {plaetze} Lkw in der Station bei Lkw {a}" for a in angenommen if in_station(lauf.ankunft[a], a) >= plaetze]
    fehler += [f"Lkw {a} abgewiesen, obwohl ein Platz frei war" for a in lauf.abgewiesen if in_station(lauf.ankunft[a], a) < plaetze]
    return fehler


def pruefe_lauf(lauf: Lauf, anlage: str, regel: str, zahlen, klassen: dict | None = None, verhalten: str = "abweisen") -> list:
    """Alle Prüfungen der Anlage. `klassen` (nur A1): Auftrag -> 0 (Eil) oder 1 (Standard)."""
    fehler = pruefe_dauern(lauf, zahlen) + pruefe_zuordnung(lauf, anlage, regel, klassen) + pruefe_ueberlappung(lauf)
    if anlage == "A1":
        fehler += pruefe_kein_leerlauf(lauf, 1) + pruefe_vorrang(lauf, klassen)
    elif anlage == "A2":
        fehler += pruefe_kein_leerlauf(lauf, 2) + pruefe_reihe(lauf)
    elif anlage == "A4":
        fehler += pruefe_blockieren(lauf)
    elif anlage == "A5":
        fehler += pruefe_plaetze(lauf, C.PLAETZE_A5)
    abgaenge = sorted(lauf.fertig.values())
    if abgaenge != lauf.abgaenge:
        fehler.append("Die Abgänge passen nicht zu den Fertigzeitpunkten")
    return fehler


def klassen_aus_plan(plan) -> dict:
    """A1: Auftrag -> Klasse (Quelle) nach dem Ankunftsplan."""
    return {nr: quelle for quelle, nummern in enumerate(plan.nummern) for nr in nummern}
