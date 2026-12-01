"""Gepaarte Läufe, die drei Vergleichsgrößen, Häufigkeit über viele Paare, Nachweise („kommt nie vor“) und Verdikte.

Ein Paar: ein Ausgangslauf und ein Lauf, in dem nur die ausgewählten Zahlen kürzer sind. Drei Größen:
  n-ter Abgang       der n-te Abgang aus dem System im verkürzten Lauf liegt später als der n-te im Ausgangslauf
  bestimmter Auftrag derselbe Auftrag (Lkw, Container) wird im verkürzten Lauf später fertig
  Durchlaufzeit      die mittlere Durchlaufzeit der bedienten Aufträge ist im verkürzten Lauf länger
Jedes Verdikt ist eine reine Funktion (Art, Text); die App ruft st.<Art>(Text).
"""

from dataclasses import dataclass, replace
from statistics import median

import ssn_constants as C
import ssn_modelle as M
import ssn_rekursion as R
from ssn_simulation import Halt, Lauf, Plan, ZahlenErschoepft, ankunftsplan, simuliere
from ssn_zufall import gleichverteilt, strom_zustand
from ssn_zuordnung import Auswahl, Zahlen, kuerzen, laenge_fuer, leite_ab, ziehe_zahlen


@dataclass(frozen=True)
class Einstellung:
    anlage: str = "A1"
    zu_a1: str = "auftrag"
    zu_a2: str = "auftrag"
    voll: str = "abweisen"
    ziel: str = "bedienung"
    umfang: str = "eine"
    faktor: int = C.DEFAULT_FAKTOR
    nummer: int = C.DEFAULT_NUMMER
    gruppe: str = "eil"
    n: int = C.DEFAULT_N
    seed: int = C.DEFAULT_SEED

    @property
    def regel(self) -> str:
        return {"A1": self.zu_a1, "A2": self.zu_a2}.get(self.anlage, "station")

    @property
    def basis_regel(self) -> str:
        return "auftrag" if self.anlage in ("A1", "A2") else "station"

    @property
    def verhalten(self) -> str:
        return self.voll if self.anlage == "A5" else "abweisen"


def aus_preset(name: str) -> Einstellung:
    return Einstellung(**C.PRESETS[name])


def gruppen_fuer(anlage: str, regel: str, ziel: str) -> dict:
    """Code -> Beschriftung der wählbaren Gruppen in diesem Zusammenhang."""
    if ziel == "ankunft":
        return C.GRUPPEN_ANKUNFT[anlage]
    return C.GRUPPEN_BEDIENUNG[(anlage, regel)]


def normalisiere(e: Einstellung) -> Einstellung:
    """Wirkungslose Wahlen auf gültige Werte setzen: Ankünfte nur, wo erlaubt; die Gruppe muss zum Zusammenhang passen."""
    if e.ziel == "ankunft" and not C.ANLAGEN[e.anlage].ankunft_waehlbar:
        e = replace(e, ziel="bedienung")
    if gruppe_wirkt(e.anlage, e.regel, e.ziel, e.umfang):
        gueltig = gruppen_fuer(e.anlage, e.regel, e.ziel)
        if e.gruppe not in gueltig:
            e = replace(e, gruppe=next(iter(gueltig)))
    return e


def gruppe_wirkt(anlage: str, regel: str, ziel: str, umfang: str) -> bool:
    """Hat die Gruppenwahl eine Wirkung? Bei „Gruppe“ immer (auch mit nur einer), bei „eine Zahl“ nur als Stationswahl (A3, A4)."""
    return umfang == "gruppe" or (umfang == "eine" and anlage in C.STATIONSCODES)


# ---------------------------------------------------------------------- Was wird kürzer


_REIHEN_BEDIENUNG = {
    "eil": ("k0", 0, 1), "standard": ("k1", 0, 1), "ungerade": ("folge", 0, 2), "gerade": ("folge", 1, 2),
    "kran1": ("kran1", 0, 1), "kran2": ("kran2", 0, 1), "kai1": ("kai1", 0, 1), "kai2": ("kai2", 0, 1), "block": ("block", 0, 1),
    "gate": ("gate", 0, 1), "kran": ("kran", 0, 1),
}
_ALLE_BEDIENUNGSFOLGEN = {
    ("A1", "auftrag"): ("k0", "k1"), ("A1", "bedienung"): ("folge",), ("A2", "auftrag"): ("job",), ("A2", "kran"): ("kran1", "kran2"),
    ("A3", "station"): ("kai1", "kai2", "block"), ("A4", "station"): ("gate", "kran"), ("A5", "station"): ("station",),
}
_STATIONSNUMMER = {"kai1": 0, "kai2": 1, "block": 2, "gate": 0, "kran": 1}


def folgen_der_gruppe(anlage: str, regel: str, ziel: str, gruppe: str) -> tuple:
    """(Folge, Start, Schritt) der Zahlen, die zur Gruppe gehören."""
    if ziel == "ankunft":
        return ((("a1" if gruppe == "standard" else "a0"), 0, 1),)
    if gruppe == "alle":
        return ((_ALLE_BEDIENUNGSFOLGEN[(anlage, regel)][0], 0, 1),)
    return (_REIHEN_BEDIENUNG[gruppe],)


def alle_folgen(anlage: str, regel: str, ziel: str) -> tuple:
    if ziel == "ankunft":
        return tuple(f"a{q}" for q in range(len(C.ANLAGEN[anlage].abstand_min)))
    return _ALLE_BEDIENUNGSFOLGEN[(anlage, regel)]


def bearbeitung_nummer(e: Einstellung, basis: Lauf, nummer: int, station_code: str):
    """Die Bearbeitung „Nummer k“ des Ausgangslaufs und die tatsächlich benutzte Nummer.

    A1, A2: die Bearbeitung des k-ten angekommenen Auftrags. A3, A4: die k-te Bearbeitung der gewählten Station. A5: die k-te
    Bearbeitung (der k-te angenommene Lkw). Hat der Ausgangslauf weniger Bearbeitungen, gilt die letzte."""
    if e.anlage in ("A1", "A2"):
        for b in basis.bearbeitungen:
            if b.auftrag == nummer - 1:
                return b, nummer
        raise ValueError(f"Auftrag {nummer} wird im Ausgangslauf nicht bedient")
    station = _STATIONSNUMMER[station_code] if e.anlage in C.STATIONSCODES else 0
    eigene = [b for b in basis.bearbeitungen if b.station == station]
    benutzt = min(nummer, len(eigene))
    return eigene[benutzt - 1], benutzt


def platz_unter_regel(regel: str, b) -> tuple:
    """Folge und Platz der Zahl, die die Bearbeitung b des Ausgangslaufs unter der Zuordnung `regel` benutzt."""
    if regel == "bedienung":
        return ("folge", b.n)
    if regel == "kran":
        return (f"kran{b.station + 1}", b.m)
    return (b.strom, b.index)


def ankunftsplatz(plan: Plan, nummer: int) -> tuple:
    """Folge und Platz des Ankunftsabstands, der mit der Ankunft des Auftrags `nummer` (ab 1) endet."""
    for quelle, nummern in enumerate(plan.nummern):
        if nummer - 1 in nummern:
            return (f"a{quelle}", nummern.index(nummer - 1))
    raise ValueError(f"Auftrag {nummer} gibt es nicht")


def waehle_auswahl(e: Einstellung, basis: Lauf, plan: Plan | None) -> tuple:
    """(Auswahl, Bearbeitung des Ausgangslaufs bei „eine Bearbeitung“ sonst None, benutzte Nummer)."""
    if e.umfang == "alle":
        return Auswahl(einzeln=alle_folgen(e.anlage, e.regel, e.ziel)), None, None
    if e.umfang == "gruppe":
        return Auswahl(reihen=folgen_der_gruppe(e.anlage, e.regel, e.ziel, e.gruppe)), None, None
    if e.ziel == "ankunft":
        return Auswahl(stellen=(ankunftsplatz(plan, e.nummer),)), None, e.nummer
    b, benutzt = bearbeitung_nummer(e, basis, e.nummer, e.gruppe)
    return Auswahl(stellen=(platz_unter_regel(e.regel, b),)), b, benutzt


# ---------------------------------------------------------------------- Ein Paar


@dataclass
class Paar:
    einstellung: Einstellung
    plan: Plan | None
    plan_schnell: Plan | None
    basis: Lauf
    schnell: Lauf
    zahlen_basis: Zahlen          # unter der gewählten Zuordnung, ungekürzt
    zahlen_schnell: Zahlen
    zahlen_grund: Zahlen          # unter der Grundzuordnung (damit ist der Ausgangslauf gerechnet)
    auswahl: Auswahl
    ziel_bearbeitung: object      # bei „eine Bearbeitung“: Bearbeitung des Ausgangslaufs
    nummer: int | None


def halt_basis(e: Einstellung) -> Halt | None:
    return Halt(e.n, frozenset()) if e.anlage == "A3" else None


def basislauf(e: Einstellung, zahlen: Zahlen, protokoll: bool = False) -> tuple:
    """(Plan, Ausgangslauf mit der Grundzuordnung). A3 ist geschlossen: der Lauf endet nach n Abgängen am Blockkran."""
    quellen = len(C.ANLAGEN[e.anlage].abstand_min)
    plan = ankunftsplan([zahlen.werte[f"a{q}"] for q in range(quellen)], e.n) if quellen else None
    return plan, simuliere(e.anlage, e.basis_regel, zahlen, plan, halt=halt_basis(e), verhalten=e.verhalten, protokoll=protokoll)


def haltekriterium_schnell(e: Einstellung, basis: Lauf, plan: Plan | None) -> tuple:
    """(Plan, Halt) des verkürzten Laufs: Jeder n-te Abgang und jeder Auftrag des Ausgangslaufs muss vorkommen."""
    if e.anlage == "A3":
        return plan, Halt(len(basis.abgaenge), frozenset(basis.fertig), notfalls_nach=basis.abgaenge[-1])
    if e.anlage == "A5" and e.verhalten == "abweisen":
        return Plan((None,), plan.nummern), Halt(len(basis.abgaenge), frozenset(range(e.n)))
    return plan, None


def _rechne_paar(e: Einstellung, seed: int, laenge: int, protokoll: bool) -> Paar:
    grund = ziehe_zahlen(e.anlage, seed, laenge, mit_faktoren=e.umfang == "alle")
    plan, basis = basislauf(e, grund, protokoll)
    zahlen = leite_ab(basis, grund, e.regel, seed, laenge)
    auswahl, ziel_b, nummer = waehle_auswahl(e, basis, plan)
    neu = kuerzen(zahlen, auswahl, e.faktor)
    plan_schnell, halt = haltekriterium_schnell(e, basis, plan)
    schnell = simuliere(e.anlage, e.regel, neu, plan_schnell, halt=halt, verhalten=e.verhalten, protokoll=protokoll)
    return Paar(e, plan, plan_schnell, basis, schnell, zahlen, neu, grund, auswahl, ziel_b, nummer)


def rechne_paar(e: Einstellung, seed: int | None = None, protokoll: bool = False) -> Paar:
    """Ausgangslauf und verkürzter Lauf zum Zufalls-Seed (Standard: der der Einstellung)."""
    e = normalisiere(e)
    seed = e.seed if seed is None else seed
    laenge = laenge_fuer(e.n)
    while True:
        try:
            return _rechne_paar(e, seed, laenge, protokoll)
        except ZahlenErschoepft:
            laenge *= 2


# ---------------------------------------------------------------------- Vergleich


def spaeter_nter_abgang(basis: list, schnell: list) -> list:
    """[(n, Verspätung in Ticks)] aller n, deren n-ter Abgang im verkürzten Lauf später liegt. Der verkürzte Lauf muss jeden n-ten
    Abgang des Ausgangslaufs enthalten."""
    if len(schnell) < len(basis):
        raise ValueError("Der verkürzte Lauf hat weniger Abgänge als der Ausgangslauf")
    return [(n, s - b) for n, (b, s) in enumerate(zip(basis, schnell), start=1) if s > b]


def spaeter_auftrag(basis: dict, schnell: dict) -> dict:
    """{Auftrag: Verspätung} aller Aufträge, die in beiden Läufen fertig werden und im verkürzten später."""
    return {a: schnell[a] - t for a, t in basis.items() if a in schnell and schnell[a] > t}


def nie_fertig(basis: Lauf, schnell: Lauf) -> dict:
    """A3: Container des Ausgangslaufs, die der verkürzte Lauf bis zu seinem Ende nicht fertigstellt, obwohl dieses Ende hinter
    ihrer Fertigzeit im Ausgangslauf liegt. Rückgabe {Container: mindestens so viel später}."""
    return {a: schnell.ende - t for a, t in basis.fertig.items() if a not in schnell.fertig and schnell.ende > t}


def durchlaufsummen(lauf: Lauf, menge) -> tuple:
    """(Summe der Durchlaufzeiten, Zahl) der Aufträge aus `menge`, die im Lauf fertig werden."""
    fertig = [a for a in menge if a in lauf.fertig]
    return sum(lauf.fertig[a] - lauf.ankunft[a] for a in fertig), len(fertig)


def durchlauf_laenger(basis: tuple, schnell: tuple) -> bool:
    """Ist das Mittel im verkürzten Lauf größer? Ganzzahlig verglichen: s1/k1 > s0/k0."""
    s0, k0 = basis
    s1, k1 = schnell
    return s1 * k0 > s0 * k1


def vergleichsmenge(e: Einstellung, basis: Lauf, schnell: Lauf):
    """Die Aufträge, über die Durchlaufzeiten verglichen werden: die ersten n Aufträge; A3: die Container, die im Ausgangslauf und im
    verkürzten Lauf fertig werden (in der Regel alle des Ausgangslaufs)."""
    return basis.fertig.keys() & schnell.fertig.keys() if e.anlage == "A3" else range(e.n)


def _wahlen(lauf: Lauf) -> dict:
    return {(art, schluessel): (wert, zeit) for art, schluessel, wert, zeit in lauf.wahlen}


def erste_geaenderte_wahl(basis: Lauf, schnell: Lauf):
    """Die früheste Entscheidung (nach Zeit im verkürzten Lauf), die anders ausfällt als im Ausgangslauf, oder None.

    Entscheidungen: Reihenfolge (A1: welcher Auftrag ist die n-te Bedienung), Kran (A2: welcher Kran nimmt den Auftrag),
    Rückfahrtziel (A3: nach der k-ten Bearbeitung am Blockkran), Annahme (A5 „abweisen“: wird der Lkw angenommen).
    Rückgabe: (Art, Schlüssel, Wert im Ausgangslauf, Wert verkürzt, Zeit im Ausgangslauf, Zeit verkürzt)."""
    alt = _wahlen(basis)
    for art, schluessel, wert, zeit in schnell.wahlen:          # in zeitlicher Reihenfolge des verkürzten Laufs
        vorher = alt.get((art, schluessel))
        if vorher is not None and vorher[0] != wert:
            return (art, schluessel, vorher[0], wert, vorher[1], zeit)
    return None


@dataclass
class Vergleich:
    spaet_n: list                 # [(n, Verspätung)]
    spaet_auftrag: dict           # {Auftrag: Verspätung}; A3: nie fertige Container mit einer unteren Schranke
    nie: tuple                    # A3: diese Container werden im verkürzten Lauf nicht mehr fertig
    frueher_n: int                # Zahl der n-ten Abgänge, die früher liegen
    frueher_auftrag: int
    durchlauf_basis: tuple        # (Summe, Zahl)
    durchlauf_schnell: tuple
    neu_abgewiesen: tuple         # A5: im Ausgangslauf bedient, verkürzt abgewiesen
    neu_angenommen: tuple         # A5: im Ausgangslauf abgewiesen, verkürzt bedient
    wahl: tuple | None
    erster_spaeter: int | None    # Zeit (verkürzter Lauf) des frühesten späteren n-ten Abgangs

    @property
    def groesste_n(self) -> int:
        return max((d for _, d in self.spaet_n), default=0)

    @property
    def groesste_auftrag(self) -> int:
        return max(self.spaet_auftrag.values(), default=0)

    @property
    def durchlauf_laenger(self) -> bool:
        return durchlauf_laenger(self.durchlauf_basis, self.durchlauf_schnell)

    @property
    def durchlauf_mittel(self) -> tuple:
        """Mittlere Durchlaufzeit in Minuten (Ausgang, verkürzt)."""
        return tuple(s / k / C.TICKS_JE_MIN for s, k in (self.durchlauf_basis, self.durchlauf_schnell))

    @property
    def wahl_vor_verspaetung(self) -> bool:
        """Liegt vor dem ersten späteren n-ten Abgang eine geänderte Wahl? (Wahr, wenn es keinen späteren gibt.)"""
        if self.erster_spaeter is None:
            return True
        return self.wahl is not None and self.wahl[5] < self.erster_spaeter


def vergleiche(p: Paar) -> Vergleich:
    b, s, e = p.basis, p.schnell, p.einstellung
    spaet_n = spaeter_nter_abgang(b.abgaenge, s.abgaenge)
    menge = vergleichsmenge(e, b, s)
    fehlt = nie_fertig(b, s) if e.anlage == "A3" else {}
    return Vergleich(
        spaet_n=spaet_n,
        spaet_auftrag={**spaeter_auftrag(b.fertig, s.fertig), **fehlt},
        nie=tuple(sorted(fehlt)),
        frueher_n=sum(y < x for x, y in zip(b.abgaenge, s.abgaenge)),
        frueher_auftrag=sum(a in s.fertig and s.fertig[a] < t for a, t in b.fertig.items()),
        durchlauf_basis=durchlaufsummen(b, menge),
        durchlauf_schnell=durchlaufsummen(s, menge),
        neu_abgewiesen=tuple(sorted(a for a in s.abgewiesen if a in b.fertig)),
        neu_angenommen=tuple(sorted(a for a in b.abgewiesen if a in s.fertig)),
        wahl=erste_geaenderte_wahl(b, s),
        erster_spaeter=s.abgaenge[spaet_n[0][0] - 1] if spaet_n else None,
    )


def verkuerzt_etwas(p: Paar) -> bool:
    """Ist mindestens eine im verkürzten Lauf benutzte Zahl kleiner als ihr Gegenstück?"""
    return any(p.zahlen_schnell.werte[n] != p.zahlen_basis.werte[n] for n in p.zahlen_basis.werte)


def gekuerzte_balken(p: Paar) -> tuple:
    """(im Ausgangslauf, im verkürzten Lauf): die (Station, Auftrag), deren Zahl verkürzt wird bzw. verkürzt ist."""
    alt, neu = p.zahlen_basis.werte, p.zahlen_schnell.werte
    basis = set()
    for b in p.basis.bearbeitungen:
        strom, platz = platz_unter_regel(p.einstellung.regel, b)
        if neu[strom][platz] != alt[strom][platz]:
            basis.add((b.station, b.auftrag))
    schnell = {(b.station, b.auftrag) for b in p.schnell.bearbeitungen if neu[b.strom][b.index] != alt[b.strom][b.index]}
    return basis, schnell


def gekuerzte_ankuenfte(p: Paar) -> set:
    """Aufträge, deren Ankunftsabstand verkürzt ist."""
    if p.plan is None:
        return set()
    alt, neu = p.zahlen_basis.werte, p.zahlen_schnell.werte
    ergebnis = set()
    for quelle, nummern in enumerate(p.plan.nummern):
        folge = f"a{quelle}"
        ergebnis |= {nr for platz, nr in enumerate(nummern) if neu[folge][platz] != alt[folge][platz]}
    return ergebnis


def abzweigung(p: Paar, v) -> int:
    """Zeitpunkt, um den die Anzeige beginnt: die erste geänderte Wahl, sonst die erste verkürzte Bearbeitung oder Ankunft."""
    if v.wahl is not None:
        return v.wahl[5]
    balken, _ = gekuerzte_balken(p)
    zeiten = [b.start for b in p.basis.bearbeitungen if (b.station, b.auftrag) in balken]
    zeiten += [p.basis.ankunft[a] for a in gekuerzte_ankuenfte(p) if a in p.basis.ankunft]
    return min(zeiten, default=0)


# ---------------------------------------------------------------------- Häufigkeit über viele Paare


def wahl_je_paar(e: Einstellung, paar_seed: int) -> Einstellung:
    """Für ein Paar der Häufigkeit: Nummer (1 bis 40), Gruppe und Station neu losen, soweit sie wirken."""
    u = gleichverteilt(strom_zustand(paar_seed, C.ZWECK_WAHL), 2)
    neu = {}
    if e.umfang == "eine":
        neu["nummer"] = 1 + int(u[0] * C.NUMMER_MAX)
    if gruppe_wirkt(e.anlage, e.regel, e.ziel, e.umfang):
        codes = tuple(gruppen_fuer(e.anlage, e.regel, e.ziel))
        neu["gruppe"] = codes[int(u[1] * len(codes))]
    return replace(e, **neu)


@dataclass(frozen=True)
class Zelle:
    """Häufigkeiten über `paare` gepaarte Läufe einer Einstellung."""

    paare: int
    abgang: int                  # Paare mit mindestens einem späteren n-ten Abgang
    auftrag: int                 # Paare mit mindestens einem später fertigen Auftrag
    durchlauf: int               # Paare mit längerer mittlerer Durchlaufzeit
    abweichend: int              # Paare, deren verkürzter Lauf mindestens einen früheren n-ten Abgang hat
    ohne_wahl: int               # Paare mit späterem n-ten Abgang ohne geänderte Wahl davor
    mit_wahl: int                # Paare mit irgendeiner geänderten Wahl
    neu_abgewiesen: int          # Paare, in denen ein vorher bedienter Lkw abgewiesen wird
    verspaetung_abgang: tuple    # je betroffenem Paar die größte Verspätung eines n-ten Abgangs in Ticks, sortiert
    verspaetung_auftrag: tuple
    blockierungen: tuple         # je Paar die Blockierungen des Ausgangslaufs (nur A4 ungleich 0), sortiert

    def anteil(self, groesse: str) -> float:
        return 100.0 * getattr(self, groesse) / self.paare


def haeufigkeit(e: Einstellung, paare: int = C.PAARE, start: int = C.PAAR_SEED_START) -> Zelle:
    """`paare` Paare mit den festen Zufalls-Seeds start, start + 1, …; hängt nicht vom gewählten Zufalls-Seed ab."""
    e = normalisiere(e)
    zaehler = dict(abgang=0, auftrag=0, durchlauf=0, abweichend=0, ohne_wahl=0, mit_wahl=0, neu_abgewiesen=0)
    spaet_n, spaet_a, blockierungen = [], [], []
    for i in range(paare):
        seed = start + i
        p = rechne_paar(wahl_je_paar(e, seed), seed)
        v = vergleiche(p)
        zaehler["abgang"] += bool(v.spaet_n)
        zaehler["auftrag"] += bool(v.spaet_auftrag)
        zaehler["durchlauf"] += v.durchlauf_laenger
        zaehler["abweichend"] += v.frueher_n > 0
        zaehler["ohne_wahl"] += not v.wahl_vor_verspaetung
        zaehler["mit_wahl"] += v.wahl is not None
        zaehler["neu_abgewiesen"] += bool(v.neu_abgewiesen)
        if v.spaet_n:
            spaet_n.append(v.groesste_n)
        if v.spaet_auftrag:
            spaet_a.append(v.groesste_auftrag)
        blockierungen.append(p.basis.blockierungen)
    return Zelle(paare=paare, verspaetung_abgang=tuple(sorted(spaet_n)), verspaetung_auftrag=tuple(sorted(spaet_a)),
                 blockierungen=tuple(sorted(blockierungen)), **zaehler)


def haeufigkeit_schluessel(e: Einstellung) -> Einstellung:
    """Die Häufigkeit hängt weder am Zufalls-Seed noch an Nummer und Gruppe, wenn sie je Paar gelost werden."""
    e = normalisiere(e)
    neu = {"seed": 1}
    if e.umfang == "eine":
        neu["nummer"] = 1
    if gruppe_wirkt(e.anlage, e.regel, e.ziel, e.umfang):
        neu["gruppe"] = next(iter(gruppen_fuer(e.anlage, e.regel, e.ziel)))
    return replace(e, **neu)


def quantil(sortiert, q: float):
    """Quantil einer sortierten Folge (lineare Interpolation zwischen den Rängen)."""
    if not sortiert:
        return None
    x = q * (len(sortiert) - 1)
    i = int(x)
    j = min(i + 1, len(sortiert) - 1)
    return sortiert[i] + (sortiert[j] - sortiert[i]) * (x - i)


# ---------------------------------------------------------------------- Nachweise: wann kommt eine Größe nie vor?


@dataclass(frozen=True)
class Beweis:
    art: str                 # "Rekursion" (eigene Herleitung) oder "Satz" (mit (C) bzw. (M))
    grund: str
    voraussetzung: str


_B_N_TE = Beweis("Rekursion", "D_n = max(D_(n−1), A_(n)) + τ_n besteht nur aus Maximum, Summe und Sortieren (eigene Herleitung).",
                 "ein Kran ohne Leerlauf, kein Unterbrechen, die Zahl gehört zur n-ten Bedienung; gilt für jede Auswahlregel")
_B_N_TE_MITTEL = Beweis("Rekursion", "Kein n-ter Abgang später und dieselben Ankünfte: Die Summe der Durchlaufzeiten wird nicht größer.",
                        "wie oben, und die Ankünfte bleiben unverändert")
_B_KW = Beweis("Rekursion", "Nach Kiefer und Wolfowitz entsteht jeder Abgang aus Maximum, Summe und Sortieren; alle drei sind monoton.",
               "gleiche Kräne, eine Schlange der Reihe nach, kein Unterbrechen, die Zahl gehört zum Auftrag")
_B_KW_MITTEL = Beweis("Rekursion", "Kein Auftrag wird später fertig, und die Ankünfte sind dieselben.",
                      "wie oben, und die Ankünfte bleiben unverändert")
_B_TANDEM = Beweis("Rekursion", "Gate und Kran der Reihe nach: Jeder Abgang entsteht nur aus Maximum und Summe (eigene Herleitung). Dazu "
                                "erfüllt die Anlage laut Beispiel 3.6 bei Glasserman und Yao die Bedingung (C).",
                   "zwei Stationen der Reihe nach, Blockieren nach der Abfertigung, kein Unterbrechen, jede Zahl gehört zum Lkw")
_B_TANDEM_MITTEL = Beweis("Rekursion", "Kein Lkw wird später fertig, und die Ankünfte sind dieselben.",
                          "wie oben, und die Ankünfte bleiben unverändert")
_B_ABWEISEN = Beweis("Rekursion", "Der n-te angenommene Lkw rückt bei kürzeren Bearbeitungen höchstens nach vorn (eigener "
                                  "Induktionsbeweis). Die Bedingung (M) ist hier verletzt; der Beweis benutzt, dass die Ankünfte fest sind.",
                     "nur Bearbeitungszeiten werden kürzer, alle Ankunftszeiten bleiben, die Zahl gehört zur n-ten Bedienung")
_B_ANGEHALTEN = Beweis("Satz", "Die Bedingung (C) ist in allen 3 Zuständen geprüft, daraus folgt (M); nach dem Satz von Glasserman und "
                               "Yao kommt dann kein n-tes Ereignis später. Dasselbe ergibt die eigene Rekursion.",
                       "kein Unterbrechen, die Zahl gehört zum m-ten Stellen der jeweiligen Uhr; Aussage nur über Ereigniszeiten")
_B_ANGEHALTEN_AUFTRAG = Beweis("Satz", "Eine Station der Reihe nach ohne Verlust: Der n-te Abgang ist immer der des n-ten Lkw.",
                               "wie oben")


def beweis(anlage: str, regel: str, verhalten: str, ziel: str, groesse: str) -> Beweis | None:
    """Der Nachweis, dass `groesse` ("abgang", "auftrag", "durchlauf") in dieser Anlage nie vorkommt; None: hier keiner."""
    nur_bearbeitung = ziel == "bedienung"
    if anlage == "A1" and regel == "bedienung":
        if groesse == "abgang":
            return _B_N_TE
        return _B_N_TE_MITTEL if groesse == "durchlauf" and nur_bearbeitung else None
    if anlage == "A2" and regel == "auftrag":
        if groesse in ("abgang", "auftrag"):
            return _B_KW
        return _B_KW_MITTEL if nur_bearbeitung else None
    if anlage == "A4":
        if groesse in ("abgang", "auftrag"):
            return _B_TANDEM
        return _B_TANDEM_MITTEL if nur_bearbeitung else None
    if anlage == "A5" and verhalten == "abweisen":
        return _B_ABWEISEN if groesse == "abgang" and nur_bearbeitung else None
    if anlage == "A5" and verhalten == "anhalten":
        return {"abgang": _B_ANGEHALTEN, "auftrag": _B_ANGEHALTEN_AUFTRAG}.get(groesse)
    return None


def beweis_fuer(e: Einstellung, groesse: str) -> Beweis | None:
    return beweis(e.anlage, e.regel, e.verhalten, e.ziel, groesse)


# ---------------------------------------------------------------------- Formatierung


def zahl(x: float, stellen: int = 1, vorzeichen: bool = False) -> str:
    """Deutsche Schreibweise: Dezimalkomma, Tausender mit schmalem Leerzeichen; Minus als Minuszeichen."""
    text = f"{x:{'+' if vorzeichen else ''},.{stellen}f}"
    return text.replace(",", " ").replace(".", ",").replace("-", "−")


def prozent(x: float, stellen: int = 1) -> str:
    return f"{zahl(x, stellen)} %"


def minuten(ticks: float, stellen: int = 2) -> str:
    return f"{zahl(ticks / C.TICKS_JE_MIN, stellen)} min"


GROESSEN = {"abgang": "Ein n-ter Abgang kommt später", "auftrag": "Ein bestimmter Auftrag wird später fertig",
            "durchlauf": "Die mittlere Durchlaufzeit wird länger"}


def zustand(zaehlung: int, nachweis: Beweis | None) -> str:
    """Die drei Zustände einer Häufigkeit: "kommt vor", "nicht gesehen", "ausgeschlossen"; "widerspruch", falls trotz Nachweis."""
    if nachweis is not None:
        return "widerspruch" if zaehlung else "ausgeschlossen"
    return "kommt vor" if zaehlung else "nicht gesehen"


# ---------------------------------------------------------------------- Verdikte (reine Funktionen)


def verdict_haeufigkeit(groesse: str, zaehlung: int, paare: int, nachweis: Beweis | None) -> tuple:
    """Verdikt einer Größe über viele Paare: kommt vor (Anteil), nicht gesehen (kein Beweis) oder ausgeschlossen (mit Voraussetzung)."""
    name = GROESSEN[groesse]
    z = zustand(zaehlung, nachweis)
    if z == "widerspruch":
        return "error", (f"**{name}:** Widerspruch. In {zahl(zaehlung, 0)} von {zahl(paare, 0)} Paaren kommt es vor, obwohl ein Nachweis "
                         "das ausschließt. Das ist ein Fehler der App.")
    if z == "ausgeschlossen":
        art = "Satz" if nachweis.art == "Satz" else "Rekursion"
        return "success", (f"**{name}: ausgeschlossen** ({art}; Voraussetzung: {nachweis.voraussetzung}). {nachweis.grund} "
                           f"Passend dazu: 0 von {zahl(paare, 0)} Paaren.")
    if z == "kommt vor":
        wo = "1 Paar" if zaehlung == 1 else f"{zahl(zaehlung, 0)} Paaren"
        return "warning", f"**{name}: kommt vor**, in {prozent(100 * zaehlung / paare)} der Paare (in {wo} von {zahl(paare, 0)})."
    return "info", (f"**{name}: in {zahl(paare, 0)} Paaren nicht gesehen.** Das ist kein Beweis; einen Nachweis hat diese Demo für diese "
                    "Einstellung nicht.")


def verdict_paar(spaet_n: int, groesste_n: int, spaet_auftrag: int, groesste_auftrag: int, frueher_n: int, nachweis_abgang: Beweis | None,
                 wahl_vorhanden: bool, ziel: str, neu_abgewiesen: int = 0) -> tuple:
    """Verdikt des gezeigten Paars."""
    eingriff = "die kürzeren Bearbeitungszeiten" if ziel == "bedienung" else "die kürzeren Ankunftsabstände"
    if spaet_n and nachweis_abgang is not None:
        return "error", ("Widerspruch: Ein n-ter Abgang kommt später, obwohl ein Nachweis das ausschließt. Das ist ein Fehler der App.")
    if spaet_n:
        teil = "1 Abgang kommt" if spaet_n == 1 else f"{zahl(spaet_n, 0)} Abgänge kommen"
        warum = (" Vorher fällt eine Wahl anders aus (im Diagramm markiert)." if wahl_vorhanden else "")
        return "warning", (f"**Durch {eingriff} wird etwas später:** {teil} später als der Abgang mit derselben Nummer im Ausgangslauf, "
                           f"der späteste um {minuten(groesste_n)}.{warum}")
    if spaet_auftrag:
        teil = "1 Auftrag wird" if spaet_auftrag == 1 else f"{zahl(spaet_auftrag, 0)} Aufträge werden"
        return "warning", (f"**Kein n-ter Abgang kommt später, aber {teil} später fertig**, am meisten um {minuten(groesste_auftrag)}. "
                           "„Kein n-ter Abgang später“ heißt nicht „kein Lkw später“.")
    if neu_abgewiesen:
        teil = ("1 vorher bedienter Lkw wird abgewiesen" if neu_abgewiesen == 1
                else f"{zahl(neu_abgewiesen, 0)} vorher bediente Lkw werden abgewiesen")
        return "warning", (f"**Kein bedienter Lkw wird später und kein n-ter Abgang kommt später, aber {teil}.** Das ist ein einzelnes "
                           "Paar.")
    if frueher_n:
        teil = "1 Abgang kommt" if frueher_n == 1 else f"{zahl(frueher_n, 0)} Abgänge kommen"
        return "success", (f"**Nichts wird später:** kein n-ter Abgang und kein Auftrag; {teil} früher. Das ist ein einzelnes Paar.")
    return "info", "**In diesem Paar ändert sich kein Abgang und kein Fertigzeitpunkt.** Das ist ein einzelnes Paar."


def verdict_gegenprobe(gleich: bool, anzahl_abgaenge: int, weg: str) -> tuple:
    if gleich:
        return "success", (f"**Beide Rechenwege stimmen überein:** {zahl(anzahl_abgaenge, 0)} Abgänge, auf den Tick gleich "
                           f"(Ereignisliste und {weg}).")
    return "error", f"Widerspruch zwischen Ereignisliste und {weg}. Das ist ein Fehler der App."


def verdict_pruefer(zeuge_m, zeuge_c, c_ganz_vollstaendig: bool, c_ganz_zeuge, zustaende: int, laenge: int) -> tuple:
    """Verdikt des Prüfers für ein Modell: Verstoß (Nachweis), (C) im ganzen Raum (Beweis) oder nur „bis Länge L kein Verstoß“."""
    if zeuge_m is not None:
        return "warning", ("**(M) ist verletzt** (Nachweis: die beiden Folgen unten). Nach dem Satz 3.5 der Arbeit gibt es dann einen "
                           "Startzustand und Uhrzeiten, bei denen kürzere Uhrzeiten ein Ereignis später machen. Welche Uhr dafür kürzer werden "
                           "muss, sagt der Satz nicht.")
    if c_ganz_vollstaendig and c_ganz_zeuge is None:
        zz = "1 Zustand" if zustaende == 1 else f"{zahl(zustaende, 0)} Zuständen"
        return "success", (f"**(C) gilt im ganzen Zustandsraum** (in {zz} geprüft). Aus (C) folgt (M), und damit kommt nach dem "
                           "Satz kein n-tes Ereignis später, wenn Uhrzeiten kürzer werden.")
    zusatz = " (C) ist verletzt; (M) kann trotzdem gelten." if zeuge_c is not None else ""
    return "info", f"**Bis Länge {laenge} kein Verstoß gegen (M).** Das ist kein Beweis: Längere Ereignisfolgen sind nicht geprüft.{zusatz}"


def verdict_tabelle(zeilen: list, spalte: str, einheit: str) -> tuple:
    """Verdikt der Tabelle der 14 Modelle für eine Zielart („bedienung“ oder „ankunft“) und eine Zähleinheit („system“, „ereignis“)."""
    mit = [z for z in zeilen if z.get(spalte)]
    m_ja = [z for z in mit if not z["m_verletzt"]]
    m_nein = [z for z in mit if z["m_verletzt"]]
    kommt = [z for z in m_nein if max(z[spalte][einheit].values()) > 0]
    nie_ja = [z for z in m_ja if max(z[spalte][einheit].values()) == 0]
    falsch = [z for z in mit if (max(z[spalte][einheit].values()) > 0) != z["faustregel"]]
    was = "Bearbeitungszeiten" if spalte == "bedienung" else "Ankunftsabstände"
    ziel = "ein späterer n-ter Systemabgang" if einheit == "system" else "irgendein späteres n-tes Ereignis"
    art = "success" if len(nie_ja) == len(m_ja) else "error"
    return art, (f"**Nur {was} kürzer:** Ohne gefundenen Verstoß gegen (M) kam in {len(nie_ja)} von {len(m_ja)} Modellen nichts später. Mit Verstoß "
                 f"kam {ziel} in {len(kommt)} von {len(m_nein)} Modellen vor. Die Faustregel „Schaden möglich genau bei Blockieren, Verlust "
                 f"oder Vorrang“ liegt bei {len(falsch)} von {len(mit)} Modellen daneben.")


def verdict_mittel(zeilen: list) -> tuple:
    """Verdikt „Im Mittel“: kam der K-te Systemabgang bei jeder verkürzten Uhr im Mittel gesichert früher?"""
    werte = [(z, v) for z in zeilen for v in z["varianten"]]
    gesichert = [w for w in werte if w[1]["rel"] + w[1]["halbbreite"] < 0]
    z_knapp, knapp = max(werte, key=lambda w: w[1]["rel"])
    text = (f"**In {len(gesichert)} von {len(werte)} Vergleichen kam der K-te Systemabgang im Mittel früher** (95-%-Intervall ganz unter "
            f"null). Darin stehen G, H und J zweimal (G*, H*, J*: doppelte Zeiteinheit). Am knappsten: Modell {z_knapp['modell']}, {knapp['uhr']}, {zahl(knapp['rel'], 2, True)} ± "
            f"{zahl(knapp['halbbreite'], 2)} %. Das gilt für diese Modelle, Werte und Läufe; es ist kein Satz.")
    return ("success" if len(gesichert) == len(werte) else "warning"), text


def verdict_gleichstaende(zeilen: list) -> tuple:
    """Verdikt Gleichstände: Hängen die Ereigniszeiten an der Rangfolge, getrennt nach (M)."""
    ja = [z for z in zeilen if not z["m_verletzt"]]
    nein = [z for z in zeilen if z["m_verletzt"]]
    ja_gleich = sum(z["zeiten"] == 0 for z in ja)
    nein_verschieden = sum(z["zeiten"] > 0 for z in nein)
    zustand_trotzdem = [z for z in ja if z["zustaende"] > 0]
    art = "success" if ja_gleich == len(ja) else "error"
    return art, (f"**Ereigniszeiten:** Ohne gefundenen Verstoß gegen (M) hingen sie in {ja_gleich} von {len(ja)} Modellen in keinem der "
                 f"Zahlensätze an der Rangfolge, mit Verstoß in {nein_verschieden} von {len(nein)} Modellen. **Zustände** sind etwas anderes: "
                 f"Ohne Verstoß hing die Zustandsfolge trotzdem in {len(zustand_trotzdem)} von {len(ja)} Modellen an der Rangfolge.")


def verdict_wahlen(abgang: int, ohne_wahl: int, abweichend: int, paare: int) -> tuple:
    """Verdikt zur Probe „vor jedem späteren n-ten Abgang liegt eine geänderte Wahl“ und zum Nachweis, dass die Läufe abweichen."""
    abw = (f" In {zahl(abweichend, 0)} von {zahl(paare, 0)} Paaren kommt mindestens ein n-ter Abgang früher; die verkürzten Läufe weichen "
           "also wirklich ab.")
    if ohne_wahl:
        return "error", (f"Widerspruch: In {zahl(ohne_wahl, 0)} Paaren kommt ein n-ter Abgang später, ohne dass vorher eine Wahl anders "
                         "ausfiel. Das ist ein Fehler der App." + abw)
    if abgang == 0:
        return "info", "Kein Paar mit späterem n-ten Abgang." + abw
    wo = "dem 1 betroffenen Paar" if abgang == 1 else f"allen {zahl(abgang, 0)} betroffenen Paaren"
    return "info", f"Vor dem ersten späteren n-ten Abgang fiel in {wo} eine Wahl anders aus." + abw


def paare_medians(zelle: Zelle) -> dict:
    """Median der größten Verspätung in den betroffenen Paaren (Ticks), je Größe."""
    return {"abgang": median(zelle.verspaetung_abgang) if zelle.verspaetung_abgang else None,
            "auftrag": median(zelle.verspaetung_auftrag) if zelle.verspaetung_auftrag else None}


# ---------------------------------------------------------------------- Beschreibungen für die Anzeige


def kurzname(anlage: str, auftrag, klassen: dict | None = None) -> str:
    """Beschriftung eines Auftrags im Balken: A1 mit Klasse (E Eil, S Standard), A3 Kaikran-Nummer, sonst die Nummer."""
    if anlage == "A3":
        return f"{auftrag[0] + 1}-{auftrag[1] + 1}"
    if anlage == "A1":
        return f"{'E' if klassen[auftrag] == 0 else 'S'}{auftrag + 1}"
    return str(auftrag + 1)


def langname(anlage: str, auftrag, klassen: dict | None = None) -> str:
    if anlage == "A3":
        return f"Container {auftrag[1] + 1} von Kaikran {auftrag[0] + 1}"
    if anlage == "A1":
        return f"Auftrag {auftrag + 1} ({C.KLASSEN_A1[klassen[auftrag]]})"
    return f"{'Auftrag' if anlage == 'A2' else 'Lkw'} {auftrag + 1}"


def beschreibe_kuerzung(p: Paar, klassen: dict | None = None) -> str:
    """Ein Satz: Was wurde kürzer?"""
    e = p.einstellung
    if e.umfang == "alle":
        was = "jede Bearbeitungszeit" if e.ziel == "bedienung" else "jeder Ankunftsabstand (keine schnellere Maschine)"
        return f"{was} einzeln, je mit eigenem zufälligem Faktor zwischen 50 und 100 % (abgerundet)."
    if e.umfang == "gruppe":
        label = gruppen_fuer(e.anlage, e.regel, e.ziel)[e.gruppe]
        zusatz = "" if e.ziel == "bedienung" else " (keine schnellere Maschine)"
        return f"{label}{zusatz}: jede dieser Zahlen auf {e.faktor} % ihres Werts (abgerundet)."
    if e.ziel == "ankunft":
        folge, platz = ankunftsplatz(p.plan, e.nummer)
        alt, neu = p.zahlen_basis.werte[folge][platz], p.zahlen_schnell.werte[folge][platz]
        return (f"der Ankunftsabstand vor {langname(e.anlage, e.nummer - 1, klassen)} von {minuten(alt)} auf {minuten(neu)} "
                "(keine schnellere Maschine).")
    b = p.ziel_bearbeitung
    folge, platz = platz_unter_regel(e.regel, b)
    alt, neu = p.zahlen_basis.werte[folge][platz], p.zahlen_schnell.werte[folge][platz]
    wer = langname(e.anlage, b.auftrag, klassen)
    station = C.ANLAGEN[e.anlage].stationen[b.station]
    if e.regel == "bedienung":
        zahl_text = f"die Zahl der {platz + 1}. Bedienung (im Ausgangslauf die von {wer})"
    elif e.regel == "kran":
        zahl_text = f"die {platz + 1}. Zahl von Kran {b.station + 1} (im Ausgangslauf die von {wer})"
    elif e.anlage == "A3":
        zahl_text = f"die {b.m + 1}. Bearbeitung am {station}"
    elif e.anlage == "A4":
        zahl_text = f"die Bearbeitung von {wer} am {station}"
    else:
        zahl_text = f"die Bearbeitung von {wer}"
    return f"{zahl_text}, von {minuten(alt)} auf {minuten(neu)}."


def beschreibe_wahl(p: Paar, wahl, klassen: dict | None = None) -> str:
    """Ein Satz zur ersten geänderten Wahl."""
    anlage = p.einstellung.anlage
    if wahl is None:
        if anlage == "A4" or (anlage == "A5" and p.einstellung.verhalten == "anhalten"):
            return "Diese Anlage trifft keine Wahl: Reihenfolge und Weg liegen fest."
        return "Keine Wahl fällt anders aus als im Ausgangslauf."
    art, schluessel, alt, neu, t_alt, t_neu = wahl
    zeiten = f"(Ausgangslauf bei {minuten(t_alt)}, verkürzt bei {minuten(t_neu)})"
    if art == "reihenfolge":
        return (f"Als {schluessel + 1}. Bedienung nimmt der Kran im Ausgangslauf {langname(anlage, alt, klassen)}, im verkürzten Lauf "
                f"{langname(anlage, neu, klassen)} {zeiten}.")
    if art == "kran":
        return (f"{langname(anlage, schluessel)} geht im Ausgangslauf an Kran {alt + 1}, im verkürzten Lauf an Kran {neu + 1} {zeiten}.")
    if art == "rueckfahrt":
        return (f"Nach der {schluessel + 1}. Bearbeitung am Blockkran fährt das Fahrzeug im Ausgangslauf zu Kaikran {alt + 1}, im "
                f"verkürzten Lauf zu Kaikran {neu + 1} {zeiten}.")
    wort = {True: "angenommen", False: "abgewiesen"}
    return f"{langname(anlage, schluessel)} wird im Ausgangslauf {wort[alt]}, im verkürzten Lauf {wort[neu]} {zeiten}."


URTEIL_DER_ARBEIT = {
    "A": "Beispiel 3.6 zeigt (C) für diese Reihe von Stationen (dort mit beliebig vielen); das ist mehr, als eine Suche bis Länge L zeigt.",
    "B": "Beispiel 3.7: Geht die Ankunft bei voller Station verloren, ist (M) verletzt.",
    "C": "Beispiel 3.7: Wird die Zufahrt bei voller Station angehalten, gilt (C).",
    "D": "Beispiel 3.8: Ein Ring mit einem bevorrechtigten Auftrag erfüllt (M), aber nicht (C).",
}


EREIGNIS_ERKLAERUNG = {
    "A": "an Ankunft, b1 Ende an der ersten Station, b2 Ende an der zweiten.",
    "B": "an Ankunft, ab Bearbeitungsende.",
    "C": "an Ankunft, ab Bearbeitungsende.",
    "D": "s0, s1, s2 Bearbeitungsende an Station 0, 1, 2.",
    "E": "z1, z2 Ende an den Zubringern, f Ende an der Folgestation.",
    "F": "z1, z2 Ende an den Zubringern, f Ende an der Folgestation.",
    "G": "an_h, an_l Ankunft Eil bzw. Standard; ab_h, ab_l Bearbeitungsende einer Eil- bzw. Standardbedienung.",
    "H": "an_h, an_l Ankunft Eil bzw. Standard; ab Bearbeitungsende.",
    "I": "an Ankunft, s1, s2 Bearbeitungsende an Server 1 bzw. 2.",
    "J": "an_1, an_2 Ankunft Klasse 1 bzw. 2; ab_1, ab_2 Bearbeitungsende der jeweiligen Klasse.",
    "K": "bruecke Ende am Kaikran, block Ende am Blockkran.",
    "L": "br1, br2 Ende an den Kaikränen, block Ende am Blockkran.",
    "M": "v1, v2 Ende der Vorstufen, m Ende der Montage.",
    "N": "an Ankunft, k1 bis k4 Ende der Stufen 1 bis 4.",
}


def zustand_zum_zeitpunkt(lauf: Lauf, anlage: str, t: int, klassen: dict | None = None) -> list:
    """Zeilen (Ort, Belegung) nach dem letzten Ereignis bis zur Zeit t (aus dem Protokoll)."""
    eintrag = None
    for z in lauf.protokoll:
        if z[0] > t:
            break
        eintrag = z
    stationen = C.ANLAGEN[anlage].stationen
    if eintrag is None:
        return [("zuletzt", "noch kein Ereignis")]
    zeit, text, belegt, schlangen = eintrag

    def namen(auftraege):
        return ", ".join(kurzname(anlage, a, klassen) for a in auftraege) if auftraege else "leer"

    zeilen = [("zuletzt", f"{minuten(zeit)}: {text}")]
    for s, name in enumerate(stationen):
        zelle = "frei" if belegt[s] is None else kurzname(anlage, belegt[s], klassen)
        if anlage == "A4" and s == 0 and belegt[0] is not None:
            if any(b.station == 0 and b.auftrag == belegt[0] and b.ende <= zeit for b in lauf.bearbeitungen):
                zelle += " (fertig, blockiert)"
        zeilen.append((name, zelle))
    if anlage == "A1":
        zeilen += [("wartend, Eil", namen(schlangen[0])), ("wartend, Standard", namen(schlangen[1]))]
    elif anlage == "A3":
        zeilen += [("wartende Fahrzeuge am Kaikran 1 / 2", f"{schlangen[0]} / {schlangen[1]}"),
                   ("wartend am Blockkran", namen(schlangen[2]))]
    elif anlage == "A4":
        zeilen += [("wartend vor dem Gate", namen(schlangen[0])), ("wartend am Kran", namen(schlangen[1]))]
    else:
        zeilen.append(("wartend", namen(schlangen[0])))
    return zeilen


# ---------------------------------------------------------------------- Zweiter Rechenweg für das gezeigte Paar


def _ankunftszeiten(zahlen: Zahlen, folge: str, anzahl: int) -> list:
    t, zeiten = 0, []
    for d in zahlen.werte[folge][:anzahl]:
        t += d
        zeiten.append(t)
    return zeiten


def _uhrenmodell_umlauf(zahlen: Zahlen, abgaenge: int) -> list:
    modell = M.modell_zur_anlage("A3", "station", "abweisen")
    w = zahlen.werte
    zeiten, _, _ = M.Ablauf(modell).laufe({"br1": w["kai1"], "br2": w["kai2"], "block": w["block"]}, abgaenge=abgaenge,
                                          rang=("br1", "br2", "block"))
    return M.systemabgaenge(modell, zeiten)


def zweiter_rechenweg(e: Einstellung, regel: str, lauf: Lauf, zahlen: Zahlen, plan: Plan | None) -> tuple:
    """(Name des Rechenwegs, Abgänge auf diesem Weg, stimmt mit dem Lauf überein). `regel`: die Zuordnung, mit der der Lauf
    gerechnet ist. Verglichen werden die Abgangszeiten in ihrer Reihenfolge; wo die Rechnung je Auftrag arbeitet, jeder
    Fertigzeitpunkt."""
    w = zahlen.werte
    if e.anlage == "A1":
        ankunft = {}
        for q in (0, 1):
            for platz, t in enumerate(_ankunftszeiten(zahlen, f"a{q}", plan.anzahl[q])):
                ankunft[plan.nummern[q][platz]] = (t, q, platz)
        if regel == "bedienung":
            weg = R.n_te_bedienung([t for t, _, _ in ankunft.values()], w["folge"])
            return "Rekursion D_n = max(D_(n−1), A_(n)) + τ_n", weg, weg == lauf.abgaenge
        zeiten = [ankunft[a][0] for a in range(len(ankunft))]
        klassen = [ankunft[a][1] for a in range(len(ankunft))]
        fertig = R.auftragsweise_vorrang(zeiten, klassen, lambda a, n: w[f"k{klassen[a]}"][ankunft[a][2]])
        return ("auftragsweise Rechnung ohne Ereignisliste", sorted(fertig),
                fertig == [lauf.fertig[a] for a in range(len(fertig))] and sorted(fertig) == lauf.abgaenge)
    if e.anlage == "A3":
        weg = _uhrenmodell_umlauf(zahlen, len(lauf.abgaenge))
        return "zählendes Uhrenmodell ohne Containernummern", weg, weg == lauf.abgaenge
    if e.anlage == "A5":
        if e.verhalten == "anhalten":
            weg = R.angehalten(w["a0"], w["station"], e.n)
            return "Rekursion für die angehaltene Zufahrt", weg, weg == lauf.abgaenge
        anzahl_ankuenfte = e.n if plan.anzahl[0] is not None else len(w["a0"])
        weg, _ = R.abweisen(_ankunftszeiten(zahlen, "a0", anzahl_ankuenfte), w["station"], len(lauf.abgaenge))
        return "Rekursion für das Abweisen", weg, weg == lauf.abgaenge
    ankunft = _ankunftszeiten(zahlen, "a0", e.n)
    if e.anlage == "A4":
        weg, blockiert = R.tandem_blockierung(ankunft, w["gate"][:e.n], w["kran"][:e.n])
        return ("Tandemrekursion mit Blockieren", weg,
                weg == [lauf.fertig[a] for a in range(e.n)] == lauf.abgaenge and blockiert == lauf.blockierungen)
    if regel == "auftrag":
        weg, name = R.kiefer_wolfowitz(ankunft, w["job"][:e.n]), "Rekursion von Kiefer und Wolfowitz"
    else:
        weg = R.auftragsweise_zwei_kraene(ankunft, lambda a, k, m: w[f"kran{k + 1}"][m])
        name = "auftragsweise Rechnung ohne Ereignisliste"
    return name, sorted(weg), weg == [lauf.fertig[a] for a in range(e.n)] and sorted(weg) == lauf.abgaenge


def gegenprobe(p: Paar) -> list:
    """[(Lauf, Name des Rechenwegs, Abgänge der Ereignisliste, Abgänge des zweiten Wegs, gleich)] für beide Läufe des Paars."""
    ergebnis = []
    for titel, regel, lauf, zahlen, plan in (("Ausgangslauf", p.einstellung.basis_regel, p.basis, p.zahlen_grund, p.plan),
                                             ("verkürzter Lauf", p.einstellung.regel, p.schnell, p.zahlen_schnell, p.plan_schnell)):
        name, weg, gleich = zweiter_rechenweg(p.einstellung, regel, lauf, zahlen, plan)
        ergebnis.append((titel, name, lauf.abgaenge, weg, gleich))
    return ergebnis
