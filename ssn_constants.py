"""Konstanten: die fünf Anlagen, Reglerwerte, Zufallsströme, Farben und Presets. Alle Anlagenwerte sind Annahmen."""

from dataclasses import dataclass

TICKS_JE_MIN = 60_000          # 1 Tick = 1 ms; gezogene Dauern werden aufgerundet


@dataclass(frozen=True)
class Anlage:
    kuerzel: str
    name: str
    stationen: tuple            # Namen der Stationen in Stationsnummer-Reihenfolge
    abstand_min: tuple          # mittlere Ankunftsabstände je Quelle in Minuten (leer: geschlossenes System)
    dauer_min: tuple            # mittlere Bearbeitungsdauern in Minuten (A1: je Klasse; sonst je Station bzw. eine gemeinsame)
    zuordnungen: tuple          # wählbare Zuordnungen der Zufallszahlen; die erste ist der Standard
    ankunft_waehlbar: bool      # dürfen hier Ankunftsabstände statt Bearbeitungen kürzer werden?


ANLAGEN = {
    "A1": Anlage("A1", "Ein Kran, Eil- und Standardaufträge", ("Kran",), (5.0, 5.0), (2.0, 2.0), ("auftrag", "bedienung"), True),
    "A2": Anlage("A2", "Zwei Kräne, eine Schlange", ("Kran 1", "Kran 2"), (1.25,), (2.0,), ("auftrag", "kran"), True),
    "A3": Anlage("A3", "Zwei Kaikräne, ein Blockkran, vier Fahrzeuge", ("Kaikran 1", "Kaikran 2", "Blockkran"), (),
                 (4.57, 4.57, 2.0), ("station",), False),
    "A4": Anlage("A4", "Gate vor dem Kran, am Kran zwei Plätze", ("Gate", "Kran"), (2.5,), (1.6, 2.0), ("station",), False),
    "A5": Anlage("A5", "Station mit zwei Plätzen", ("Station",), (2.5,), (2.0,), ("station",), True),
}
FAHRZEUGE_A3 = (2, 2)           # Start: je zwei Fahrzeuge an jedem Kaikran
PLAETZE_KRAN_A4 = 2             # am Kran, einschließlich des Auftrags in Arbeit
PLAETZE_A5 = 2                  # in der Station, einschließlich des Auftrags in Arbeit
KLASSEN_A1 = ("Eil", "Standard")

ZUORDNUNG_NAMEN = {
    "auftrag": "Zahl gehört zum Auftrag",
    "bedienung": "Zahl gehört zur n-ten Bedienung",
    "kran": "Zahl gehört zum Kran (seine m-te Bedienung)",
    "station": "Zahl gehört zur m-ten Bedienung der Station",
}
VERHALTEN_NAMEN = {"abweisen": "Voll: Lkw abweisen", "anhalten": "Voll: Zufahrt anhalten"}
ZIEL_NAMEN = {"bedienung": "Bearbeitungszeiten (schnellere Maschine)", "ankunft": "Ankunftsabstände (keine schnellere Maschine)"}
UMFANG_NAMEN = {"eine": "eine Zahl", "gruppe": "eine Gruppe von Zahlen", "alle": "alle Zahlen, jede einzeln zufällig"}

# Gruppen (Code -> Beschriftung) je Zusammenhang; dieselben Codes wählen bei A3 und A4 die Station für „eine Zahl“.
GRUPPEN_BEDIENUNG = {
    ("A1", "auftrag"): {"eil": "alle Eilaufträge", "standard": "alle Standardaufträge"},
    ("A1", "bedienung"): {"ungerade": "jede ungerade Bedienung (1., 3., 5. …)", "gerade": "jede gerade Bedienung (2., 4., 6. …)"},
    ("A2", "auftrag"): {"alle": "alle Bearbeitungen"},
    ("A2", "kran"): {"kran1": "Kran 1", "kran2": "Kran 2"},
    ("A3", "station"): {"kai1": "Kaikran 1", "kai2": "Kaikran 2", "block": "Blockkran"},
    ("A4", "station"): {"gate": "Gate", "kran": "Kran"},
    ("A5", "station"): {"alle": "alle Bearbeitungen"},
}
GRUPPEN_ANKUNFT = {
    "A1": {"eil": "Abstände der Eilaufträge", "standard": "Abstände der Standardaufträge"},
    "A2": {"alle": "alle Ankunftsabstände"},
    "A5": {"alle": "alle Ankunftsabstände"},
}
STATIONSCODES = {"A3": ("kai1", "kai2", "block"), "A4": ("gate", "kran")}
ALLE_GRUPPENCODES = ("eil", "standard", "ungerade", "gerade", "alle", "kran1", "kran2", "kai1", "kai2", "block", "gate", "kran")

# Zufallsströme: je Zweck eine eigene Nummer (unter 256, siehe ssn_zufall.strom_zustand). Eine neue Verwendung bekommt eine neue Nummer.
ZWECK_ANKUNFT = (1, 2)                  # Quelle 0 und 1
ZWECK_BEDIENUNG = (3, 4, 5)             # A1 je Klasse, A2 je Auftrag, sonst je Station
ZWECK_ERWEITERUNG_KRAN = (6, 7)         # A2 „zum Kran“: Zahlen eines Krans über seine Bedienungen im Ausgangslauf hinaus
ZWECK_WAHL = 8                          # 2 000 Paare: Nummer, Gruppe und Station je Paar
ZWECK_MODELL_WAHL = 9                   # 14 Modelle: welche Uhr, welcher Platz
ZWECK_MODELL = 20                       # 14 Modelle: Zweck 20 + Nummer der Ereignisart
ZWECK_GEMEINSAM = 40                    # Positivkontrolle: ein gemeinsamer Strom
ZWECK_FAKTOR = 100                      # Zweck + 100: Einzelfaktoren für „alle Zahlen, jede einzeln zufällig“

# Regler
FAKTOR_MIN, FAKTOR_MAX, FAKTOR_SCHRITT, DEFAULT_FAKTOR = 30, 95, 5, 30           # in Prozent der alten Dauer
FAKTOR_GRUPPE = 70
NUMMER_MIN, NUMMER_MAX, DEFAULT_NUMMER = 1, 40, 14
N_MIN, N_MAX, N_SCHRITT, DEFAULT_N = 50, 300, 10, 150
SEED_MIN, SEED_MAX, DEFAULT_SEED = 1, 9999, 4
EINZELFAKTOR_MIN, EINZELFAKTOR_SPANNE = 500_000, 500_000       # je Zahl gleichverteilt auf [0,5; 1) in Millionsteln

# Häufigkeit über viele Paare
PAARE = 2000
PAAR_SEED_START = 1_000_000             # feste Zufalls-Seeds der Paare, getrennt von den wählbaren 1 bis 9999
PRUEFTIEFE = {2: 16, 3: 14, 4: 11, 5: 10}          # Länge L der Ereignisfolgen je Zahl der Ereignisarten

# vorgerechnete Tabellen
TABELLE_EREIGNISSE = 300                # Länge des Ausgangslaufs in den 14 Modellen
MITTEL_PAARE = 4000
GLEICHSTAND_SAETZE = 200
GLEICHSTAND_EREIGNISSE = 200

COLOR_KLASSE = ("#e45756", "#4c78a8")   # Eil, Standard
COLOR_BALKEN = "#4c78a8"
COLOR_KAI = ("#4c78a8", "#f58518")
COLOR_GEKUERZT = "#2F6B65"
COLOR_WAHL = "#f2a900"
COLOR_SPAETER = "#d62728"
COLOR_FRUEHER = "#2F6B65"
COLOR_GLEICH = "rgba(140,140,140,0.6)"


# Derselbe Text steht in der App und in der README (tests/test_claims.py vergleicht).
ANNAHMEN_MARKDOWN = """\
**Annahmen** (alle Anlagenwerte sind angenommen, an keinem Betrieb gemessen):
* A1: ein Kran, Eil- und Standardaufträge, je Klasse im Mittel alle 5 min ein Auftrag, Bearbeitung im Mittel 2 min (Auslastung 80 %). Eil vor Standard ohne Unterbrechen, je Klasse der Reihe nach.
* A2: zwei gleiche Kräne, eine Schlange, im Mittel alle 1,25 min ein Auftrag, Bearbeitung 2 min (80 %). Sind beide frei, nimmt der Kran mit der kleineren Nummer.
* A3: zwei Kaikräne (je 4,57 min), ein Blockkran (2 min), vier Fahrzeuge, zu Beginn je zwei an jedem Kaikran. Nach dem Blockkran fährt das Fahrzeug zum Kaikran mit weniger Fahrzeugen (wartend plus in Arbeit), bei Gleichstand zu Kaikran 1. Das System ist geschlossen; eine vorgegebene Auslastung gibt es nicht. Fahrzeiten stecken in den Stationszeiten.
* A4: Gate (1,6 min) vor dem Kran (2 min), im Mittel alle 2,5 min ein Lkw; am Kran zwei Plätze einschließlich des Lkw in Arbeit, sonst blockiert das Gate. Mit Blockieren schafft die Anlage höchstens 0,413 Lkw je Minute; bei 0,4 Ankünften je Minute ist sie also zu 96,8 % ausgelastet.
* A5: Station mit zwei Plätzen einschließlich des Lkw in Arbeit, im Mittel alle 2,5 min ein Lkw, Bearbeitung 2 min. Voll: abweisen oder die Zufahrt anhalten (dann läuft keine Ankunftsuhr; ein neuer Abstand beginnt, sobald ein Platz frei wird). Mit exponentiellen Abständen verhält sich die Zahl der Lkw in der Station in beiden Fällen wie dieselbe Markov-Kette; verschieden ist, welche Zahl wohin gehört.
* Ankunftsabstände und Bearbeitungsdauern sind exponentiell. Keine Ausfälle, kein Unterbrechen, keine Rüstzeiten; Warteschlangen unbegrenzt außer in A4 und A5. Start mit leerer Anlage (A3: wie oben).
* **Zeit:** ganze Ticks, 1 Tick = 1 ms; gezogene Dauern werden aufgerundet, mindestens 1 Tick.
* **Vorrangregel:** das Ereignis mit der kleinsten (Zeit, Rang, laufende Nummer); Rang 0 ist ein Bearbeitungsende (laufende Nummer: Nummer der Station), Rang 1 eine Ankunft (laufende Nummer: Nummer der Quelle, Eil vor Standard). Jedes Ereignis wird einzeln behandelt, danach wird sofort neu belegt: Ein Eilauftrag, der zum selben Tick ankommt, zu dem der Kran fertig wird, kommt für diese Wahl zu spät.
* **Verkürzen:** neuer Wert = Faktor mal alte Dauer, abgerundet, mindestens 1 Tick (ganzzahlig gerechnet, daher monoton). Der verkürzte Lauf rechnet so lange, bis jeder n-te Abgang des Ausgangslaufs auch in ihm vorkommt (A3 und A5 „abweisen“: notfalls über die Aufträge des Ausgangslaufs hinaus).
* **Zufall:** SplitMix64 mit je einem Strom je Zweck; die i-te Zahl eines Stroms hat immer denselben Platz.

**Grenzen:**
* Der Satz von Glasserman und Yao (1992) gilt nur für Ereigniszeiten. Voraussetzungen: kein Unterbrechen, eindeutiger Übergang, Uhrgeschwindigkeit 1, die n-te Zahl gehört zum n-ten Stellen der Uhr.
* „Bis Länge L kein Verstoß“ ist kein Beweis.
* Die Häufigkeiten gelten für diese fünf Anlagen mit ihren Werten, exponentiellen Zeiten und 150 Aufträgen je Lauf; die App rechnet auch 50 bis 300, die Anteile ändern sich dann.
* „Im Mittel früher“ ist an 15 verschiedenen Modellfällen (18 Modellfällen in der Tabelle, drei davon Wiederholungen in doppelter Zeiteinheit) und einem späten Systemabgang gemessen; es ist kein Satz.

**Bekannte Probleme und Unsicherheiten:**
* Für „zur n-ten Bedienung“ (A1) und „zum Kran“ (A2) werden die Zahlen aus dem Ausgangslauf übernommen, damit beide Zuordnungen denselben Ausgangslauf haben; braucht ein Kran mehr Zahlen, kommen sie aus einem eigenen Zusatzstrom. In Verteilung ist das dasselbe System, weil keine Auswahlregel eine Dauer vor dem Beginn kennt.
* „Zum Kran“ ist bei zwei gleichen Kränen eine Programmierweise, kein Merkmal der Anlage. „Zur n-ten Bedienung“ geht in A1 nur, weil beide Klassen dieselbe Verteilung haben.
* A3: Wird Kaikran 1 viel schneller, kann Kaikran 2 deutlich weniger Fahrzeuge zurückbekommen (Gleichstand geht an Kaikran 1). Container, die der verkürzte Lauf bis zu seinem Ende nicht fertigstellt, zählen als später; ihre Verspätung ist dann nur eine untere Schranke. Der Lauf endet in diesem Fall erst nach doppelt so vielen Abgängen.
* Ein „bestimmter Auftrag“ ist in A3 der m-te Container eines Kaikrans; die Fahrzeuge werden nicht unterschieden.
"""


def _preset(anlage, seed=DEFAULT_SEED, nummer=DEFAULT_NUMMER, ziel="bedienung", umfang="eine", faktor=DEFAULT_FAKTOR,
            gruppe="eil", zu_a1="auftrag", zu_a2="auftrag", voll="abweisen", n=DEFAULT_N):
    return {"anlage": anlage, "zu_a1": zu_a1, "zu_a2": zu_a2, "voll": voll, "ziel": ziel, "umfang": umfang, "faktor": faktor,
            "nummer": nummer, "gruppe": gruppe, "n": n, "seed": seed}


# Zufalls-Seed, Auftragsnummer und (bei A3) Station nach der Regel in tools/PRESET_SWEEP.md gesucht (tools/preset_suche.py).
PRESETS = {
    "Ein Auftrag kürzer, ein Abgang später": _preset("A1", seed=4, nummer=14),
    "Gleiche Zahlen, andere Zuordnung": _preset("A1", seed=4, nummer=14, zu_a1="bedienung"),
    "Zwei Kräne: Zahl gehört zum Kran": _preset("A2", seed=2, umfang="gruppe", faktor=FAKTOR_GRUPPE, gruppe="kran1", zu_a2="kran"),
    "Zwei Kräne: Zahl gehört zum Auftrag": _preset("A2", seed=2, umfang="gruppe", faktor=FAKTOR_GRUPPE, gruppe="alle"),
    "Kürzere Schlange wählt anders": _preset("A3", seed=1, nummer=13, gruppe="kai1"),
    "Voll: frühere Ankunft, späterer Abgang": _preset("A5", seed=2, nummer=39, ziel="ankunft"),
    "Das Gate blockiert, und trotzdem nie": _preset("A4", seed=1, umfang="alle"),
}
PRESET_HELP = {
    "Ein Auftrag kürzer, ein Abgang später": "Ein Kran mit Vorrang: Eine Bearbeitung wird kürzer, und ein späterer Abgang kommt später als vorher.",
    "Gleiche Zahlen, andere Zuordnung": "Derselbe Ausgangslauf, dieselbe Bearbeitung kürzer, aber die Zahl gehört zur n-ten Bedienung: kein Abgang "
                                        "kommt später, einzelne Lkw schon.",
    "Zwei Kräne: Zahl gehört zum Kran": "Kran 1 wird schneller, und jede Zahl gehört zur m-ten Bedienung ihres Krans.",
    "Zwei Kräne: Zahl gehört zum Auftrag": "Alle Bearbeitungen werden kürzer und jede Zahl bleibt bei ihrem Auftrag: nichts kommt später.",
    "Kürzere Schlange wählt anders": "Rückfahrt zum Kaikran mit weniger Fahrzeugen: Eine kürzere Bearbeitung ändert ein Rückfahrtziel.",
    "Voll: frühere Ankunft, späterer Abgang": "Ein Ankunftsabstand wird kürzer (keine schnellere Maschine). Zum Vergleich auf Bearbeitungszeiten "
                                              "umschalten.",
    "Das Gate blockiert, und trotzdem nie": "Alle Bearbeitungen werden jede für sich kürzer. Das Gate blockiert mehrfach, kein Abgang kommt später.",
}
