"""14 kleine Modelle als Uhrenmodelle (generalized semi-Markov scheme ohne Zufall in den Übergängen) und ihr Ablauf.

Ein Modell besteht aus Startzustand, Ereignisarten, `aktiv(z)` (welche Uhren laufen) und `uebergang(z, ereignis)`. Der Zustand zählt nur,
er kennt keine Auftragsnummern. Die n-te Zahl `omega[ereignis][n]` gehört zum n-ten Stellen der Uhr des Ereignisses. Die Modelle A bis D
entsprechen den Beispielen 3.6 bis 3.8 bei Glasserman und Yao (1992); alle Werte (mittlere Uhrzeiten in Minuten) sind Annahmen.
Ereignisarten, deren Name mit „an“ beginnt, sind Ankünfte; alle anderen sind Bearbeitungen.
"""

import math
from dataclasses import dataclass, replace
from typing import Callable


@dataclass(frozen=True, kw_only=True)
class Modell:
    kuerzel: str
    name: str
    start: object
    ereignisse: tuple
    aktiv: Callable
    uebergang: Callable
    mittel: tuple                 # mittlere Uhrzeit je Ereignisart in Minuten
    abgang: tuple                 # diese Ereignisarten sind Abgänge aus dem Gesamtsystem
    blockieren: bool = False      # Merkmale für die Faustregel
    verlust: bool = False
    vorrang: bool = False


def ist_ankunft(ereignis: str) -> bool:
    return ereignis.startswith("an")


def faustregel(modell: Modell) -> bool:
    """„Schaden ist möglich genau dann, wenn das Modell Blockieren, Verlust oder Vorrang enthält.“ True: möglich."""
    return modell.blockieren or modell.verlust or modell.vorrang


def _an(*paare) -> frozenset:
    return frozenset(e for e, laeuft in paare if laeuft)


def _tandem_blockieren() -> Modell:
    """Zwei Stationen in Reihe, die zweite mit zwei Plätzen; die erste hält einen fertigen Auftrag fest, wenn die zweite voll ist."""
    def aktiv(z):
        n1, n2, blockiert = z
        return _an(("an", True), ("b1", n1 > 0 and not blockiert), ("b2", n2 > 0))

    def uebergang(z, e):
        n1, n2, blockiert = z
        if e == "an":
            return (n1 + 1, n2, blockiert)
        if e == "b1":
            return (n1 - 1, n2 + 1, False) if n2 < 2 else (n1, n2, True)
        if blockiert:                               # Platz frei: der blockierte Auftrag rückt nach
            return (n1 - 1, n2, False)
        return (n1, n2 - 1, False)

    return Modell(kuerzel="A", name="Zwei Stationen in Reihe, die zweite blockiert die erste (Beispiel 3.6)", start=(0, 0, False),
                  ereignisse=("an", "b1", "b2"), aktiv=aktiv, uebergang=uebergang, mittel=(1.0, 0.8, 0.9), abgang=("b2",),
                  blockieren=True)


def _verlust() -> Modell:
    return Modell(kuerzel="B", name="Station mit zwei Plätzen, volle Station verliert die Ankunft (Beispiel 3.7)", start=0,
                  ereignisse=("an", "ab"), aktiv=lambda n: _an(("an", True), ("ab", n > 0)),
                  uebergang=lambda n, e: min(n + 1, 2) if e == "an" else n - 1, mittel=(1.0, 1.0), abgang=("ab",), verlust=True)


def _angehalten() -> Modell:
    return Modell(kuerzel="C", name="Station mit zwei Plätzen, volle Station hält die Zufahrt an (Beispiel 3.7)", start=0,
                  ereignisse=("an", "ab"), aktiv=lambda n: _an(("an", n < 2), ("ab", n > 0)),
                  uebergang=lambda n, e: n + 1 if e == "an" else n - 1, mittel=(1.0, 1.0), abgang=("ab",), blockieren=True)


def _kreis_vorrang() -> Modell:
    """Ring aus drei Stationen mit drei Aufträgen; einer ist markiert und hat Vorrang ohne Unterbrechen."""
    def aktiv(z):
        n = z[0]
        return _an(*[(f"s{i}", n[i] > 0) for i in range(3)])

    def uebergang(z, e):
        n, ort, wartet = z                          # wartet: der markierte steht vorn, ist aber noch nicht in Arbeit
        i = int(e[1])
        j = (i + 1) % 3
        n = list(n)
        markierter_geht = ort == i and not wartet
        n[i] -= 1
        n[j] += 1
        if markierter_geht:
            return (tuple(n), j, n[j] > 1)
        if ort == i:                                # ein anderer ist fertig: der markierte kommt jetzt dran
            wartet = False
        return (tuple(n), ort, wartet)

    return Modell(kuerzel="D", name="Ring aus drei Stationen mit einem bevorrechtigten Auftrag (Beispiel 3.8)",
                  start=((3, 0, 0), 0, False), ereignisse=("s0", "s1", "s2"), aktiv=aktiv, uebergang=uebergang,
                  mittel=(1.0, 1.0, 1.0), abgang=("s1",), vorrang=True)


def _zubringer(kuerzel, name, fester_vorrang) -> Modell:
    """Zwei stets beschäftigte Zubringer, gemeinsamer Puffer mit zwei Plätzen, eine Folgestation."""
    def aktiv(z):
        n, blockiert = z
        return _an(("z1", 1 not in blockiert), ("z2", 2 not in blockiert), ("f", n > 0))

    def uebergang(z, e):
        n, blockiert = z
        if e == "f":
            n -= 1
            if blockiert:
                wer = min(blockiert) if fester_vorrang else blockiert[0]
                return (n + 1, tuple(x for x in blockiert if x != wer))
            return (n, blockiert)
        i = int(e[1])
        if n < 2:
            return (n + 1, blockiert)
        neu = blockiert + (i,)
        return (n, tuple(sorted(neu)) if fester_vorrang else neu)

    return Modell(kuerzel=kuerzel, name=name, start=(0, ()), ereignisse=("z1", "z2", "f"), aktiv=aktiv, uebergang=uebergang,
                  mittel=(1.0, 1.0, 0.6), abgang=("f",), blockieren=True, vorrang=fester_vorrang)


def _vorrang_je_klasse() -> Modell:
    """Eine Station, Eil vor Standard ohne Unterbrechen; je Klasse eine eigene Bedienuhr."""
    def aktiv(z):
        h, std, lauft = z
        return _an(("an_h", True), ("an_l", True), ("ab_h", lauft == "h"), ("ab_l", lauft == "l"))

    def uebergang(z, e):
        h, std, lauft = z
        if e.startswith("an"):
            h, std = h + (e == "an_h"), std + (e == "an_l")
        else:
            h, std, lauft = h - (e == "ab_h"), std - (e == "ab_l"), None
        if lauft is None:
            lauft = "h" if h else ("l" if std else None)
        return (h, std, lauft)

    return Modell(kuerzel="G", name="Ein Kran, Eil vor Standard, eine Bedienuhr je Klasse", start=(0, 0, None),
                  ereignisse=("an_h", "an_l", "ab_h", "ab_l"), aktiv=aktiv, uebergang=uebergang, mittel=(2.5, 2.5, 1.0, 1.0),
                  abgang=("ab_h", "ab_l"), vorrang=True)


def _vorrang_eine_uhr() -> Modell:
    def aktiv(z):
        return _an(("an_h", True), ("an_l", True), ("ab", z[2] is not None))

    def uebergang(z, e):
        h, std, lauft = z
        if e == "ab":
            h, std, lauft = h - (lauft == "h"), std - (lauft == "l"), None
        else:
            h, std = h + (e == "an_h"), std + (e == "an_l")
        if lauft is None:
            lauft = "h" if h else ("l" if std else None)
        return (h, std, lauft)

    return Modell(kuerzel="H", name="Ein Kran, Eil vor Standard, eine Bedienuhr für alle (n-te Bedienung)", start=(0, 0, None),
                  ereignisse=("an_h", "an_l", "ab"), aktiv=aktiv, uebergang=uebergang, mittel=(2.5, 2.5, 1.0), abgang=("ab",),
                  vorrang=True)


def _zwei_server() -> Modell:
    """Eine Schlange, zwei Server mit je eigener Uhr; frei und frei: der Server mit der kleineren Nummer."""
    def aktiv(z):
        _, b1, b2 = z
        return _an(("an", True), ("s1", b1), ("s2", b2))

    def uebergang(z, e):
        q, b1, b2 = z
        if e == "an":
            if not b1:
                return (q, True, b2)
            if not b2:
                return (q, b1, True)
            return (q + 1, b1, b2)
        if q:
            return (q - 1, b1, b2)
        return (q, False, b2) if e == "s1" else (q, b1, False)

    return Modell(kuerzel="I", name="Eine Schlange, zwei Server, eine Bedienuhr je Server", start=(0, False, False),
                  ereignisse=("an", "s1", "s2"), aktiv=aktiv, uebergang=uebergang, mittel=(0.7, 1.0, 1.0), abgang=("s1", "s2"))


def _reihe_je_klasse() -> Modell:
    """Eine Station streng in Ankunftsfolge, zwei Klassen mit je eigener Bedienuhr. Der Zustand ist die Warteschlange."""
    def aktiv(q):
        return _an(("an_1", True), ("an_2", True), ("ab_1", q[:1] == (1,)), ("ab_2", q[:1] == (2,)))

    def uebergang(q, e):
        if e.startswith("an"):
            return q + (int(e[-1]),)
        return q[1:]

    return Modell(kuerzel="J", name="Eine Station streng der Reihe nach, eine Bedienuhr je Klasse", start=(),
                  ereignisse=("an_1", "an_2", "ab_1", "ab_2"), aktiv=aktiv, uebergang=uebergang, mittel=(2.5, 2.5, 1.0, 1.0),
                  abgang=("ab_1", "ab_2"))


def _umlauf() -> Modell:
    return Modell(kuerzel="K", name="Fahrzeugumlauf zwischen einem Kaikran und einem Blockkran", start=(4, 0),
                  ereignisse=("bruecke", "block"), aktiv=lambda z: _an(("bruecke", z[0] > 0), ("block", z[1] > 0)),
                  uebergang=lambda z, e: (z[0] - 1, z[1] + 1) if e == "bruecke" else (z[0] + 1, z[1] - 1), mittel=(1.0, 1.1),
                  abgang=("bruecke",))


def _umlauf_disposition() -> Modell:
    """Zwei Kaikräne, ein Blockkran, vier Fahrzeuge; Rückfahrt zum Kaikran mit weniger Fahrzeugen (Gleichstand: Kaikran 1)."""
    def aktiv(z):
        return _an(("br1", z[0] > 0), ("br2", z[1] > 0), ("block", z[2] > 0))

    def uebergang(z, e):
        x, y, w = z
        if e == "br1":
            return (x - 1, y, w + 1)
        if e == "br2":
            return (x, y - 1, w + 1)
        return (x + 1, y, w - 1) if x <= y else (x, y + 1, w - 1)

    return Modell(kuerzel="L", name="Zwei Kaikräne, ein Blockkran, Rückfahrt zum Kaikran mit weniger Fahrzeugen", start=(2, 2, 0),
                  ereignisse=("br1", "br2", "block"), aktiv=aktiv, uebergang=uebergang, mittel=(1.6, 1.6, 0.7), abgang=("block",))


def _montage() -> Modell:
    """Zwei Vorstufen liefern in je einen Puffer mit drei Plätzen, die Montage braucht aus beiden ein Teil."""
    def uebergang(z, e):
        x, y = z
        if e == "v1":
            return (x + 1, y)
        if e == "v2":
            return (x, y + 1)
        return (x - 1, y - 1)

    return Modell(kuerzel="M", name="Montage aus zwei Vorstufen mit endlichen Puffern", start=(0, 0), ereignisse=("v1", "v2", "m"),
                  aktiv=lambda z: _an(("v1", z[0] < 3), ("v2", z[1] < 3), ("m", z[0] > 0 and z[1] > 0)), uebergang=uebergang,
                  mittel=(1.0, 1.0, 0.9), abgang=("m",), blockieren=True)


def _lu_kumar() -> Modell:
    """Netz mit vier Stufen auf zwei Maschinen ohne Unterbrechen: Maschine 1 bevorzugt Stufe 4 vor 1, Maschine 2 Stufe 2 vor 3."""
    def aktiv(z):
        _, a, b = z
        return _an(("an", True), ("k1", a == 0), ("k2", b == 1), ("k3", b == 2), ("k4", a == 3))

    def uebergang(z, e):
        n, a, b = list(z[0]), z[1], z[2]
        if e == "an":
            n[0] += 1
        else:
            c = int(e[1]) - 1
            n[c] -= 1
            if c < 3:
                n[c + 1] += 1
            if c in (0, 3):
                a = None
            else:
                b = None
        if a is None:
            a = 3 if n[3] else (0 if n[0] else None)
        if b is None:
            b = 1 if n[1] else (2 if n[2] else None)
        return (tuple(n), a, b)

    return Modell(kuerzel="N", name="Lu-Kumar-Netz ohne Unterbrechen (vier Stufen, zwei Maschinen)", start=((0, 0, 0, 0), None, None),
                  ereignisse=("an", "k1", "k2", "k3", "k4"), aktiv=aktiv, uebergang=uebergang, mittel=(1.0, 0.2, 0.6, 0.1, 0.6),
                  abgang=("k4",), vorrang=True)


def alle_modelle() -> dict:
    liste = (_tandem_blockieren(), _verlust(), _angehalten(), _kreis_vorrang(),
             _zubringer("E", "Zwei Zubringer; frei wird zuerst, wer zuerst blockiert war", False),
             _zubringer("F", "Zwei Zubringer; Zubringer 1 hat Vorrang", True),
             _vorrang_je_klasse(), _vorrang_eine_uhr(), _zwei_server(), _reihe_je_klasse(), _umlauf(), _umlauf_disposition(),
             _montage(), _lu_kumar())
    return {m.kuerzel: m for m in liste}


MODELLE = alle_modelle()

# Vier Modelle noch einmal mit den Grundwerten der Demo: Bearbeitung im Mittel 2 min, Auslastung 80 %.
KRANWERTE = {
    "G*": replace(MODELLE["G"], kuerzel="G*", mittel=(5.0, 5.0, 2.0, 2.0)),
    "H*": replace(MODELLE["H"], kuerzel="H*", mittel=(5.0, 5.0, 2.0)),
    "I*": replace(MODELLE["I"], kuerzel="I*", mittel=(1.25, 2.0, 2.0)),
    "J*": replace(MODELLE["J"], kuerzel="J*", mittel=(5.0, 5.0, 2.0, 2.0)),
}


def modell_zur_anlage(anlage: str, regel: str, verhalten: str) -> Modell | None:
    """Das Uhrenmodell, das dieselbe Anlage beschreibt (nur zählend). None: A2 „zum Auftrag“ hat keines mit endlich vielen Uhren."""
    kuerzel = {("A1", "auftrag"): "G*", ("A1", "bedienung"): "H*", ("A2", "kran"): "I*", ("A3", "station"): "L",
               ("A4", "station"): "A"}.get((anlage, regel))
    if anlage == "A5":
        kuerzel = "B" if verhalten == "abweisen" else "C"
    if kuerzel is None:
        return None
    return KRANWERTE.get(kuerzel) or MODELLE[kuerzel]


# ---------------------------------------------------------------------- Ablauf


class Ablauf:
    """Rechnet ein Uhrenmodell; merkt sich Übergänge je (Zustand, Ereignis), weil viele Läufe dieselben Zustände sehen."""

    def __init__(self, modell: Modell):
        self.modell = modell
        self._aktiv = {}
        self._weiter = {}

    def aktiv(self, z) -> tuple:
        r = self._aktiv.get(z)
        if r is None:
            menge = self.modell.aktiv(z)
            r = self._aktiv[z] = tuple(e for e in self.modell.ereignisse if e in menge)
        return r

    def weiter(self, z, e):
        schluessel = (z, e)
        r = self._weiter.get(schluessel)
        if r is None:
            r = self._weiter[schluessel] = self.modell.uebergang(z, e)
        return r

    def laufe(self, omega: dict, *, schritte: int | None = None, bis_zeit: int | None = None, abgaenge: int | None = None,
              rang: tuple | None = None, mit_zustaenden: bool = False):
        """Ereigniszeiten je Ereignisart. Genau eine Grenze angeben: `schritte` Ereignisse, alle Ereignisse bis `bis_zeit`
        (einschließlich) oder bis zum `abgaenge`-ten Systemabgang. Bei Gleichstand entscheidet die Reihenfolge `rang`.

        Rückgabe: (zeiten je Ereignisart, Zeit des letzten Ereignisses, Zustandsfolge als Liste (Zeit, Zustand))."""
        ordnung = {e: i for i, e in enumerate(rang or self.modell.ereignisse)}
        zeiten = {e: [] for e in self.modell.ereignisse}
        benutzt = dict.fromkeys(self.modell.ereignisse, 0)
        uhren = {}
        z, t, anzahl, weg, folge = self.modell.start, 0, 0, 0, []
        raus = set(self.modell.abgang)

        def stelle():
            for e in self.aktiv(z):
                if e not in uhren:
                    uhren[e] = (t + omega[e][benutzt[e]], ordnung[e])
                    benutzt[e] += 1

        stelle()
        while uhren:
            if schritte is not None and anzahl >= schritte:
                break
            if abgaenge is not None and weg >= abgaenge:
                break
            e = min(uhren, key=uhren.__getitem__)
            wann = uhren[e][0]
            if bis_zeit is not None and wann > bis_zeit:
                break
            del uhren[e]
            t = wann
            z = self.weiter(z, e)
            anzahl += 1
            zeiten[e].append(t)
            if e in raus:
                weg += 1
            if mit_zustaenden:
                folge.append((t, z))
            stelle()
        return zeiten, t, folge

    def laufe_gemeinsam(self, folge: list, *, schritte: int | None = None, bis_zeit: int | None = None):
        """Absichtlich falsche Zuordnung (Positivkontrolle): Die k-te gestellte Uhr, gleich welcher Art, bekommt folge[k] mal ihr
        Mittel (aufgerundet, mindestens 1)."""
        ordnung = {e: i for i, e in enumerate(self.modell.ereignisse)}
        mittel = dict(zip(self.modell.ereignisse, self.modell.mittel))
        zeiten = {e: [] for e in self.modell.ereignisse}
        uhren = {}
        z, t, anzahl, gestellt = self.modell.start, 0, 0, 0

        def stelle():
            nonlocal gestellt
            for e in self.aktiv(z):
                if e not in uhren:
                    uhren[e] = (t + max(1, math.ceil(folge[gestellt] * mittel[e])), ordnung[e])
                    gestellt += 1

        stelle()
        while uhren:
            if schritte is not None and anzahl >= schritte:
                break
            e = min(uhren, key=uhren.__getitem__)
            wann = uhren[e][0]
            if bis_zeit is not None and wann > bis_zeit:
                break
            del uhren[e]
            t = wann
            z = self.weiter(z, e)
            anzahl += 1
            zeiten[e].append(t)
            stelle()
        return zeiten, t, []


def systemabgaenge(modell: Modell, zeiten: dict) -> list:
    """Alle Systemabgänge in zeitlicher Reihenfolge (der n-te Eintrag ist der n-te Abgang)."""
    return sorted(t for e in modell.abgang for t in zeiten[e])
