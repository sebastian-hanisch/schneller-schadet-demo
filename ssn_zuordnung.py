"""Welche Zufallszahl gehört zu welcher Bearbeitung, und wie wird verkürzt?

Alle Zahlen stehen als ganze Ticks in benannten Folgen (`Zahlen.werte`):
  a0, a1                Ankunftsabstände je Quelle (A1: Eil, Standard)
  k0, k1                A1: Bearbeitung des n-ten Auftrags der Klasse
  job                   A2: Bearbeitung des n-ten Auftrags
  kai1, kai2, block     A3: m-te Bearbeitung der Station          gate, kran (A4)          station (A5)
  folge                 A1 „zur n-ten Bedienung“: die n-te Bedienung des Krans
  kran1, kran2          A2 „zum Kran“: die m-te Bedienung dieses Krans

Die beiden zweiten Zuordnungen werden aus dem Ausgangslauf abgeleitet (`leite_ab`): Die Zahl, die im Ausgangslauf die n-te Bedienung (bzw.
die m-te Bedienung eines Krans) hatte, gehört dann zu diesem Platz. So haben beide Zuordnungen **denselben Ausgangslauf** und erst der
verkürzte Lauf unterscheidet sie. In Verteilung ändert das nichts, weil die Auswahlregeln die Dauer eines Auftrags vor seinem Beginn nicht
kennen.

Zu jeder Zahl gehört ein Einzelfaktor (`Zahlen.faktoren`, in Millionsteln) für „alle Zahlen, jede einzeln zufällig“; er wandert beim
Ableiten mit seiner Zahl.
"""

from dataclasses import dataclass

import ssn_constants as C
from ssn_zufall import ziehe_millionstel, ziehe_ticks


@dataclass
class Zahlen:
    werte: dict          # Folgenname -> Liste ganzer Ticks
    faktoren: dict       # Folgenname -> Liste von Faktoren in Millionsteln (gleiche Länge)


def folgen_beschreibung(anlage: str) -> list:
    """(Folgenname, Zweck, mittlere Dauer in Minuten) aller gezogenen Folgen einer Anlage."""
    a = C.ANLAGEN[anlage]
    folgen = [(f"a{q}", C.ZWECK_ANKUNFT[q], mittel) for q, mittel in enumerate(a.abstand_min)]
    namen = {"A1": ("k0", "k1"), "A2": ("job",), "A3": ("kai1", "kai2", "block"), "A4": ("gate", "kran"), "A5": ("station",)}[anlage]
    folgen += [(name, C.ZWECK_BEDIENUNG[i], a.dauer_min[i]) for i, name in enumerate(namen)]
    return folgen


def laenge_fuer(n: int) -> int:
    """So viele Zahlen je Folge werden zuerst gezogen; reicht das nicht, wird mit der doppelten Länge neu gezogen (gleicher Anfang)."""
    return 2 * n + 64


def ziehe_zahlen(anlage: str, seed: int, laenge: int, mit_faktoren: bool = True) -> Zahlen:
    """Alle Folgen der Anlage zum Zufalls-Seed. `mit_faktoren=False` spart die Einzelfaktoren, wenn sie nicht gebraucht werden."""
    werte, faktoren = {}, {}
    for name, zweck, mittel in folgen_beschreibung(anlage):
        werte[name] = ziehe_ticks(seed, zweck, mittel * C.TICKS_JE_MIN, laenge)
        if mit_faktoren:
            faktoren[name] = ziehe_millionstel(seed, C.ZWECK_FAKTOR + zweck, C.EINZELFAKTOR_MIN, C.EINZELFAKTOR_SPANNE, laenge)
    return Zahlen(werte, faktoren)


def zahl_fuer(regel: str, auftrag: tuple, bedienung: int, station: tuple) -> tuple:
    """Die Zuordnungsregel: welche Zahl (Folge, Platz) bekommt eine beginnende Bearbeitung?

    auftrag = (Folge, Platz) des Auftrags, bedienung = wievielte Bedienung insgesamt (ab 0),
    station = (Folge der Station, wievielte Bedienung dieser Station, ab 0)."""
    if regel == "auftrag":
        return auftrag
    if regel == "bedienung":
        return ("folge", bedienung)
    if regel in ("kran", "station"):
        return station
    raise ValueError(f"unbekannte Zuordnung: {regel}")


def leite_ab(basis, zahlen: Zahlen, regel: str, seed: int, laenge: int) -> Zahlen:
    """Zahlen für die Zuordnung `regel` aus dem Ausgangslauf `basis` (gerechnet mit der Grundzuordnung)."""
    if regel in ("auftrag", "station"):
        return zahlen
    werte, faktoren = dict(zahlen.werte), dict(zahlen.faktoren)
    reihe = sorted(basis.bearbeitungen, key=lambda b: b.n)
    mit_faktoren = bool(zahlen.faktoren)
    if regel == "bedienung":
        werte["folge"] = [zahlen.werte[b.strom][b.index] for b in reihe]
        if mit_faktoren:
            faktoren["folge"] = [zahlen.faktoren[b.strom][b.index] for b in reihe]
        return Zahlen(werte, faktoren)
    if regel == "kran":
        for station, name in enumerate(("kran1", "kran2")):
            eigene = [b for b in reihe if b.station == station]
            zweck = C.ZWECK_ERWEITERUNG_KRAN[station]
            mehr = laenge - len(eigene)
            ext = ziehe_ticks(seed, zweck, C.ANLAGEN["A2"].dauer_min[0] * C.TICKS_JE_MIN, mehr)
            werte[name] = [zahlen.werte[b.strom][b.index] for b in eigene] + ext
            if mit_faktoren:
                ext_faktor = ziehe_millionstel(seed, C.ZWECK_FAKTOR + zweck, C.EINZELFAKTOR_MIN, C.EINZELFAKTOR_SPANNE, mehr)
                faktoren[name] = [zahlen.faktoren[b.strom][b.index] for b in eigene] + ext_faktor
        return Zahlen(werte, faktoren)
    raise ValueError(f"unbekannte Zuordnung: {regel}")


# ---------------------------------------------------------------------- Verkürzen


@dataclass(frozen=True)
class Auswahl:
    """Was kürzer wird: einzelne Plätze (`stellen`), ganze Folgen oder jeder k-te Platz (`reihen`: (Folge, Start, Schritt)),
    oder jede Zahl der genannten Folgen mit ihrem Einzelfaktor (`einzeln`)."""

    stellen: tuple = ()
    reihen: tuple = ()
    einzeln: tuple = ()


def kuerze_wert(alt: int, faktor: int, teiler: int) -> int:
    """Neue Dauer: faktor/teiler der alten, abgerundet, mindestens 1 Tick (reine Ganzzahlrechnung, daher monoton)."""
    return max(1, alt * faktor // teiler)


def kuerzen(zahlen: Zahlen, auswahl: Auswahl, faktor_prozent: int) -> Zahlen:
    """Neue Zahlen mit den verkürzten Dauern; alle übrigen Zahlen bleiben dieselben."""
    werte = dict(zahlen.werte)

    def kopie(name):
        if werte[name] is zahlen.werte[name]:
            werte[name] = list(werte[name])
        return werte[name]

    for name, platz in auswahl.stellen:
        liste = kopie(name)
        liste[platz] = kuerze_wert(liste[platz], faktor_prozent, 100)
    for name, start, schritt in auswahl.reihen:
        liste = kopie(name)
        liste[start::schritt] = [kuerze_wert(v, faktor_prozent, 100) for v in liste[start::schritt]]
    for name in auswahl.einzeln:
        werte[name] = [kuerze_wert(v, f, 1_000_000) for v, f in zip(zahlen.werte[name], zahlen.faktoren[name])]
    return Zahlen(werte, zahlen.faktoren)
