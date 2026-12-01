"""Ereignisdiskrete Simulation der fünf Anlagen mit Auftragsnummern: je Ereignisart ein Handler, jede Wahlregel eine eigene Funktion.

Zeit in ganzen Ticks (1 Tick = 1 ms). **Vorrangregel:** das Ereignis mit der kleinsten (Zeit, Rang, laufende Nummer); Rang 0 ist ein
Bearbeitungsende (laufende Nummer: Nummer der Station), Rang 1 eine Ankunft (laufende Nummer: Nummer der Quelle). Jedes Ereignis wird
einzeln behandelt, danach wird sofort neu belegt (Stationen in der Reihenfolge ihrer Nummern). Keine Bearbeitung wird unterbrochen: Eine
einmal gestellte Uhr läuft ab.

Ein Lauf endet, wenn keine Uhr mehr läuft. Bei A3 (geschlossen) und beim verkürzten Lauf von A5 „abweisen“ endet er nach einem
Haltekriterium (`Halt`), damit jeder n-te Abgang des Ausgangslaufs im verkürzten Lauf vorkommt.
"""

from collections import deque
from dataclasses import dataclass, field
from typing import NamedTuple

import ssn_constants as C
from ssn_zuordnung import zahl_fuer

RANG_ENDE, RANG_ANKUNFT = 0, 1


class ZahlenErschoepft(Exception):
    """Eine Zahlenfolge ist zu kurz; der Aufrufer zieht mit größerer Länge neu."""


class Bearbeitung(NamedTuple):
    station: int
    auftrag: object
    start: int
    ende: int
    strom: str        # Folge, aus der die Dauer stammt
    index: int        # Platz in der Folge
    n: int            # wievielte Bedienung insgesamt (ab 0)
    m: int            # wievielte Bedienung dieser Station (ab 0)


@dataclass
class Lauf:
    bearbeitungen: list = field(default_factory=list)
    ankunft: dict = field(default_factory=dict)      # Auftrag -> Ankunft im System (A3: Einreihen des Fahrzeugs am Kaikran)
    fertig: dict = field(default_factory=dict)       # Auftrag -> Abgang aus dem System
    abgaenge: list = field(default_factory=list)     # Zeitpunkte der Systemabgänge in zeitlicher Reihenfolge (n-ter Abgang)
    wahlen: list = field(default_factory=list)       # (Art, Schlüssel, Wert, Zeitpunkt)
    abgewiesen: list = field(default_factory=list)
    gleichstaende: int = 0                           # Ereignisse zum selben Tick wie ihr Vorgänger
    ende: int = 0                                    # Zeit des letzten behandelten Ereignisses
    blockierungen: int = 0                           # A4: Gate fertig, Kran voll
    anhalten: int = 0                                # A5 „anhalten“: Quelle wurde abgestellt
    protokoll: list = field(default_factory=list)    # je Ereignis (Zeit, Text, belegte Stationen, Schlangen)


@dataclass(frozen=True)
class Plan:
    """Welche Ankünfte es gibt: je Quelle eine Anzahl und die Auftragsnummern in der Reihenfolge des Ausgangslaufs.

    `anzahl[q] = None` heißt unbegrenzt (verkürzter Lauf von A5 „abweisen“)."""

    anzahl: tuple
    nummern: tuple     # je Quelle ein Tupel: Platz in der Quelle -> Auftragsnummer (0 bis N-1)

    def nummer(self, quelle: int, platz: int) -> int:
        folge = self.nummern[quelle]
        return folge[platz] if platz < len(folge) else platz


def ankunftsplan(abstaende: list, n: int) -> Plan:
    """Die ersten n Ankünfte aller Quellen in der Reihenfolge (Zeit, Nummer der Quelle); `abstaende`: je Quelle mindestens n Ticks."""
    alle = []
    for quelle, folge in enumerate(abstaende):
        t = 0
        for platz in range(n):
            t += folge[platz]
            alle.append((t, quelle, platz))
    alle.sort()
    nummern = [[] for _ in abstaende]
    for nr, (_, quelle, _) in enumerate(alle[:n]):
        nummern[quelle].append(nr)
    return Plan(tuple(len(x) for x in nummern), tuple(tuple(x) for x in nummern))


@dataclass(frozen=True)
class Halt:
    """Haltekriterium: mindestens `abgaenge` Abgänge, alle Aufträge aus `auftraege` erledigt (abgegangen oder abgewiesen).

    Notbremse (`notfalls_nach`, nur A3): Bekommt ein Kaikran nie wieder ein Fahrzeug, wird sein nächster Container nie fertig. Sind dann
    doppelt so viele Abgänge erreicht und ist die Uhr schon hinter `notfalls_nach` (dem Ende des Ausgangslaufs), endet der Lauf. Jeder
    dann noch fehlende Container ist sicher später als im Ausgangslauf."""

    abgaenge: int
    auftraege: frozenset
    notfalls_nach: int | None = None


# ---------------------------------------------------------------------- Regeln (jede eine eigene Funktion)


def naechstes_ereignis(uhren: dict) -> tuple:
    """(Zeit, Rang, Nummer) des nächsten Ereignisses nach der Vorrangregel. uhren: {(Rang, Nummer): (Zeit, Rang, Nummer)}."""
    return min(uhren.values())


def waehle_auftrag(schlangen) -> int:
    """A1: Eil vor Standard (Vorrang ohne Unterbrechen); Rückgabe: Klasse mit dem nächsten Auftrag."""
    return 0 if schlangen[0] else 1


def waehle_kran(frei: list) -> int:
    """A2: der freie Kran mit der kleinsten Nummer."""
    return min(frei)


def waehle_rueckfahrt(an_kai1: int, an_kai2: int) -> int:
    """A3: zum Kaikran mit weniger Fahrzeugen (wartend plus in Arbeit); bei Gleichstand zum Kaikran 1."""
    return 0 if an_kai1 <= an_kai2 else 1


def annahme(belegt: int, plaetze: int) -> bool:
    """A5 „abweisen“: Ein Lkw wird angenommen, wenn noch ein Platz frei ist."""
    return belegt < plaetze


def quelle_laeuft(belegt: int, plaetze: int) -> bool:
    """A5 „anhalten“: Die Ankunftsuhr läuft nur, solange ein Platz frei ist."""
    return belegt < plaetze


def kran_hat_platz(belegt: int, plaetze: int) -> bool:
    """A4: Das Gate gibt einen fertigen Auftrag nur weiter, wenn am Kran ein Platz frei ist; sonst blockiert es."""
    return belegt < plaetze


# ---------------------------------------------------------------------- gemeinsamer Ablauf


class _Simulator:
    STATIONEN = 1

    def __init__(self, regel, zahlen, plan, halt, protokoll, rang_ende, rang_ankunft):
        self.regel = regel
        self.werte = zahlen.werte
        self.plan = plan
        self.halt = halt
        self.mit_protokoll = protokoll
        self.rang_ende, self.rang_ankunft = rang_ende, rang_ankunft
        self.uhren = {}
        self.t = 0
        self.lauf = Lauf()
        self.belegt = [None] * self.STATIONEN       # laufender Auftrag je Station
        self.gestartet = 0                          # Bedienungen insgesamt
        self.je_station = [0] * self.STATIONEN
        self.naechster_platz = [0] * (0 if plan is None else len(plan.anzahl))
        self.offen = set() if halt is None else set(halt.auftraege)
        self.letzter_text = ""

    # -- Uhren stellen
    def wert(self, name, platz):
        try:
            return self.werte[name][platz]
        except IndexError:
            raise ZahlenErschoepft(name) from None

    def starte(self, station, auftrag, auftragszahl, stationsfolge):
        """Eine Bearbeitung beginnt: Zahl nach der Zuordnungsregel holen, Uhr stellen, festhalten."""
        m = self.je_station[station]
        strom, platz = zahl_fuer(self.regel, auftragszahl, self.gestartet, (stationsfolge, m))
        dauer = self.wert(strom, platz)
        self.belegt[station] = auftrag
        self.uhren[(self.rang_ende, station)] = (self.t + dauer, self.rang_ende, station)
        self.lauf.bearbeitungen.append(Bearbeitung(station, auftrag, self.t, self.t + dauer, strom, platz, self.gestartet, m))
        self.gestartet += 1
        self.je_station[station] = m + 1

    def stelle_ankunft(self, quelle):
        """Die Ankunftsuhr der Quelle stellen, falls diese Quelle noch eine Ankunft hat."""
        platz = self.naechster_platz[quelle]
        anzahl = self.plan.anzahl[quelle]
        if anzahl is None or platz < anzahl:
            zeit = self.t + self.wert(("a0", "a1")[quelle], platz)
            self.uhren[(self.rang_ankunft, quelle)] = (zeit, self.rang_ankunft, quelle)

    def nimm_ankunft(self, quelle):
        platz = self.naechster_platz[quelle]
        self.naechster_platz[quelle] = platz + 1
        auftrag = self.plan.nummer(quelle, platz)
        self.lauf.ankunft[auftrag] = self.t
        return auftrag, platz

    def abgang(self, auftrag):
        self.lauf.fertig[auftrag] = self.t
        self.lauf.abgaenge.append(self.t)
        self.offen.discard(auftrag)

    def waehlt(self, art, schluessel, wert):
        self.lauf.wahlen.append((art, schluessel, wert, self.t))

    # -- Schleife
    def fertig(self):
        if self.halt is None or len(self.lauf.abgaenge) < self.halt.abgaenge:
            return False
        if not self.offen:
            return True
        grenze = self.halt.notfalls_nach
        return grenze is not None and self.t > grenze and len(self.lauf.abgaenge) >= 2 * self.halt.abgaenge

    def laufe(self, grenze=1_000_000):
        self.anfang()
        self.belege()
        vorher = None
        schritte = 0
        while self.uhren and not self.fertig():
            zeit, rang, nummer = naechstes_ereignis(self.uhren)
            del self.uhren[(rang, nummer)]
            self.t = zeit
            if zeit == vorher:
                self.lauf.gleichstaende += 1
            vorher = zeit
            if rang == self.rang_ende:
                self.ende(nummer)
            else:
                self.ankunft(nummer)
            self.belege()
            if self.mit_protokoll:
                self.lauf.protokoll.append((self.t, self.letzter_text, tuple(self.belegt), self.schlangen()))
            schritte += 1
            if schritte > grenze:
                raise RuntimeError("Der Lauf erreicht sein Haltekriterium nicht.")
        self.lauf.ende = self.t
        return self.lauf

    def anfang(self):
        for quelle in range(len(self.naechster_platz)):
            self.stelle_ankunft(quelle)


class _EinKranVorrang(_Simulator):
    """A1: ein Kran, zwei Klassen, Eil vor Standard, ohne Unterbrechen."""

    def __init__(self, *args):
        super().__init__(*args)
        self.warten = (deque(), deque())

    def ankunft(self, quelle):
        auftrag, platz = self.nimm_ankunft(quelle)
        self.warten[quelle].append((auftrag, platz))
        if self.mit_protokoll:
            self.letzter_text = f"Ankunft {self.name(auftrag)} ({C.KLASSEN_A1[quelle]})"
        self.stelle_ankunft(quelle)

    def ende(self, station):
        auftrag = self.belegt[station]
        self.belegt[station] = None
        self.abgang(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Kran fertig mit {self.name(auftrag)}"

    def belege(self):
        if self.belegt[0] is None and (self.warten[0] or self.warten[1]):
            klasse = waehle_auftrag(self.warten)
            auftrag, platz = self.warten[klasse].popleft()
            self.waehlt("reihenfolge", self.gestartet, auftrag)
            self.starte(0, auftrag, (f"k{klasse}", platz), "kran")

    def schlangen(self):
        return tuple(tuple(a for a, _ in q) for q in self.warten)

    @staticmethod
    def name(auftrag):
        return f"Auftrag {auftrag + 1}"


class _ZweiKraene(_Simulator):
    """A2: eine Schlange, zwei gleiche Kräne."""

    STATIONEN = 2

    def __init__(self, *args):
        super().__init__(*args)
        self.warten = deque()

    def ankunft(self, quelle):
        auftrag, _ = self.nimm_ankunft(quelle)
        self.warten.append(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Ankunft Auftrag {auftrag + 1}"
        self.stelle_ankunft(quelle)

    def ende(self, station):
        auftrag = self.belegt[station]
        self.belegt[station] = None
        self.abgang(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Kran {station + 1} fertig mit Auftrag {auftrag + 1}"

    def belege(self):
        while self.warten:
            frei = [k for k in (0, 1) if self.belegt[k] is None]
            if not frei:
                return
            kran = waehle_kran(frei)
            auftrag = self.warten.popleft()
            self.waehlt("kran", auftrag, kran)
            self.starte(kran, auftrag, ("job", auftrag), f"kran{kran + 1}")

    def schlangen(self):
        return (tuple(self.warten),)


class _Umlauf(_Simulator):
    """A3: vier Fahrzeuge zwischen zwei Kaikränen und einem Blockkran. Ein Auftrag ist ein Container: (Kaikran, wievielter dort)."""

    STATIONEN = 3

    def __init__(self, *args):
        super().__init__(*args)
        # je Kaikran die Zeitpunkte, zu denen sich die wartenden Fahrzeuge eingereiht haben
        self.warten_kai = [deque([0] * C.FAHRZEUGE_A3[0]), deque([0] * C.FAHRZEUGE_A3[1])]
        self.warten_block = deque()
        self.block_enden = 0

    def anfang(self):
        pass

    def fahrzeuge(self, kai):
        return len(self.warten_kai[kai]) + (self.belegt[kai] is not None)

    def ende(self, station):
        auftrag = self.belegt[station]
        self.belegt[station] = None
        if station < 2:
            self.warten_block.append(auftrag)
            if self.mit_protokoll:
                self.letzter_text = f"Kaikran {station + 1} fertig mit Container {self.name(auftrag)}"
            return
        self.abgang(auftrag)
        ziel = waehle_rueckfahrt(self.fahrzeuge(0), self.fahrzeuge(1))
        self.waehlt("rueckfahrt", self.block_enden, ziel)
        self.block_enden += 1
        self.warten_kai[ziel].append(self.t)
        if self.mit_protokoll:
            self.letzter_text = f"Blockkran fertig mit Container {self.name(auftrag)}, Fahrzeug fährt zu Kaikran {ziel + 1}"

    def belege(self):
        for kai in (0, 1):
            if self.belegt[kai] is None and self.warten_kai[kai]:
                seit = self.warten_kai[kai].popleft()
                auftrag = (kai, self.je_station[kai])
                self.lauf.ankunft[auftrag] = seit
                folge = f"kai{kai + 1}"
                self.starte(kai, auftrag, (folge, self.je_station[kai]), folge)
        if self.belegt[2] is None and self.warten_block:
            auftrag = self.warten_block.popleft()
            self.starte(2, auftrag, ("block", self.je_station[2]), "block")

    def schlangen(self):
        # an den Kaikränen warten Fahrzeuge ohne Container: angezeigt wird ihre Anzahl
        return (len(self.warten_kai[0]), len(self.warten_kai[1]), tuple(self.warten_block))

    @staticmethod
    def name(auftrag):
        return f"K{auftrag[0] + 1}-{auftrag[1] + 1}"


class _GateKran(_Simulator):
    """A4: Gate vor dem Kran; am Kran zwei Plätze, sonst hält das Gate den fertigen Auftrag fest (Blockieren nach der Abfertigung)."""

    STATIONEN = 2

    def __init__(self, *args):
        super().__init__(*args)
        self.warten_gate = deque()
        self.warten_kran = deque()
        self.blockiert = False          # belegt[0] ist fertig und wartet auf einen Platz am Kran

    def am_kran(self):
        return len(self.warten_kran) + (self.belegt[1] is not None)

    def ankunft(self, quelle):
        auftrag, _ = self.nimm_ankunft(quelle)
        self.warten_gate.append(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Ankunft Lkw {auftrag + 1}"
        self.stelle_ankunft(quelle)

    def ende(self, station):
        auftrag = self.belegt[station]
        if station == 0:
            if kran_hat_platz(self.am_kran(), C.PLAETZE_KRAN_A4):
                self.belegt[0] = None
                self.warten_kran.append(auftrag)
                if self.mit_protokoll:
                    self.letzter_text = f"Gate fertig mit Lkw {auftrag + 1}"
            else:
                self.blockiert = True
                self.lauf.blockierungen += 1
                if self.mit_protokoll:
                    self.letzter_text = f"Gate fertig mit Lkw {auftrag + 1}, Kran voll: Gate blockiert"
            return
        self.belegt[1] = None
        self.abgang(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Kran fertig mit Lkw {auftrag + 1}"
        if self.blockiert:
            self.warten_kran.append(self.belegt[0])
            self.belegt[0] = None
            self.blockiert = False
            if self.mit_protokoll:
                self.letzter_text += ", der wartende Lkw rückt vom Gate nach"

    def belege(self):
        if self.belegt[0] is None and self.warten_gate:
            auftrag = self.warten_gate.popleft()
            self.starte(0, auftrag, ("gate", self.je_station[0]), "gate")
        if self.belegt[1] is None and self.warten_kran:
            auftrag = self.warten_kran.popleft()
            self.starte(1, auftrag, ("kran", self.je_station[1]), "kran")

    def schlangen(self):
        return (tuple(self.warten_gate), tuple(self.warten_kran))


class _ZweiPlaetze(_Simulator):
    """A5: Station mit zwei Plätzen. Voll: Lkw abweisen oder die Zufahrt anhalten (dann läuft keine Ankunftsuhr)."""

    def __init__(self, *args, verhalten="abweisen"):
        super().__init__(*args)
        self.verhalten = verhalten
        self.warten = deque()
        self.angehalten = False

    def in_station(self):
        return len(self.warten) + (self.belegt[0] is not None)

    def ankunft(self, quelle):
        auftrag, _ = self.nimm_ankunft(quelle)
        if self.verhalten == "abweisen":
            angenommen = annahme(self.in_station(), C.PLAETZE_A5)
            self.waehlt("annahme", auftrag, angenommen)
            if angenommen:
                self.warten.append(auftrag)
            else:
                self.lauf.abgewiesen.append(auftrag)
                self.offen.discard(auftrag)
            if self.mit_protokoll:
                self.letzter_text = f"Ankunft Lkw {auftrag + 1}, " + ("angenommen" if angenommen else "abgewiesen (voll)")
            self.stelle_ankunft(quelle)
            return
        self.warten.append(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Ankunft Lkw {auftrag + 1}"
        if quelle_laeuft(self.in_station(), C.PLAETZE_A5):
            self.stelle_ankunft(quelle)
        else:
            self.angehalten = True
            self.lauf.anhalten += 1
            if self.mit_protokoll:
                self.letzter_text += ", Station voll: Zufahrt angehalten"

    def ende(self, station):
        auftrag = self.belegt[0]
        self.belegt[0] = None
        self.abgang(auftrag)
        if self.mit_protokoll:
            self.letzter_text = f"Station fertig mit Lkw {auftrag + 1}"
        if self.angehalten and quelle_laeuft(self.in_station(), C.PLAETZE_A5):
            self.angehalten = False
            self.stelle_ankunft(0)
            if self.mit_protokoll:
                self.letzter_text += ", Zufahrt wieder offen"

    def belege(self):
        if self.belegt[0] is None and self.warten:
            auftrag = self.warten.popleft()
            self.starte(0, auftrag, ("station", self.je_station[0]), "station")

    def schlangen(self):
        return (tuple(self.warten),)


_SIMULATOREN = {"A1": _EinKranVorrang, "A2": _ZweiKraene, "A3": _Umlauf, "A4": _GateKran, "A5": _ZweiPlaetze}


def simuliere(anlage: str, regel: str, zahlen, plan: Plan | None = None, *, halt: Halt | None = None, verhalten: str = "abweisen",
              protokoll: bool = False, rang_ende: int = RANG_ENDE, rang_ankunft: int = RANG_ANKUNFT) -> Lauf:
    """Ein Lauf der Anlage mit der Zuordnung `regel` auf den Zahlen `zahlen`. A3 braucht ein Haltekriterium."""
    klasse = _SIMULATOREN[anlage]
    args = (regel, zahlen, plan, halt, protokoll, rang_ende, rang_ankunft)
    sim = klasse(*args, verhalten=verhalten) if anlage == "A5" else klasse(*args)
    if anlage == "A3" and halt is None:
        raise ValueError("A3 ist geschlossen und braucht ein Haltekriterium")
    return sim.laufe()
