# Schadet „schneller“ nie? – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-schneller-schadet-demo.streamlit.app/)**

Teil der Linie „Ereignisdiskrete Simulation“ in der „Konzepte“-Reihe für die Website „Sebastian Hanisch – Operations Research und Machine Learning“ (nach „Gleichzeitige Ereignisse“). **Hilft eine schnellere Maschine auch in diesem Lauf?** Eine Bearbeitungszeit wird kürzer, alle anderen Zufallszahlen bleiben. Verglichen werden **gepaarte Läufe**: Kommt ein **n-ter Abgang** später, wird ein **bestimmter Lkw** später fertig?

Wie viel gemeinsame Zufallszahlen die Streuung einer geschätzten Differenz senken, ist eine andere Frage: [Gekoppelte Ziehungen](https://github.com/sebastian-hanisch/gekoppelte-ziehungen-demo) (dort die Synchronisationsfalle als Varianzfrage) und [Output-Analyse](https://github.com/sebastian-hanisch/output-analysis-demo) (dort der Test, dass das schnellere System Lkw für Lkw nie länger wartet, bei einer Spur der Reihe nach; das folgt aus der Rekursion mit Maximum und Summe). [M/M/c](https://github.com/sebastian-hanisch/mmc-queue-demo) prüft eine Ereignisliste gegen Kiefer-Wolfowitz; in [LPT-Scheduling](https://github.com/sebastian-hanisch/lpt-scheduling-demo) verliert eine im Mittel bessere Regel auf einer Instanz; beim [Braess-Paradox](https://github.com/sebastian-hanisch/poa-braess-demo) macht eine zusätzliche Straße durch Eigennutz alle langsamer; zum Vorrang in Warteschlangen siehe [Prioritäts-Warteschlangen](https://github.com/sebastian-hanisch/priority-queue-demo).

## Warum dieses Problem

Wer in einem Simulationsmodell eine Maschine beschleunigt, erwartet, dass nichts später wird. Im Mittel kam der betrachtete späte Systemabgang in allen hier geprüften Fällen früher. Im einzelnen Lauf kann ein Abgang trotzdem später kommen, und ob es möglich ist, hängt auch davon ab, **woran eine Zufallszahl hängt**. Für eine ganze Modellklasse gibt es dazu eine prüfbare Bedingung (M) von Glasserman und Yao (1992), die aber nur über Ereigniszeiten spricht.

## Modell

Kleiner Umschlaghof; **alle Werte sind Annahmen**, an keinem Betrieb gemessen. Fünf Anlagen: A1 ein Kran mit Eil- und Standardaufträgen (Vorrang ohne Unterbrechen), A2 zwei Kräne mit einer Schlange, A3 zwei Kaikräne, ein Blockkran und vier Fahrzeuge, A4 Gate vor einem Kran mit zwei Plätzen, A5 Station mit zwei Plätzen. **Woran eine Zahl hängen kann:** A1 am Auftrag oder an der n-ten Bedienung, A2 am Auftrag oder am Kran, sonst an der m-ten Bedienung der Station. A5 lässt sich auf „abweisen“ oder „Zufahrt anhalten“ stellen. Verkürzt werden Bearbeitungszeiten (schnellere Maschine) oder, nur in A1, A2 und A5 und so benannt, Ankunftsabstände (**keine** schnellere Maschine): eine Zahl (auf 30 %), eine Gruppe (Klasse, Kran oder Station; A1 „zur n-ten Bedienung“: jede ungerade oder jede gerade Bedienung; A2 „zum Auftrag“ und A5: alle Bearbeitungen; in den Messungen auf 70 %) oder jede Zahl einzeln (je Faktor zwischen 50 und 100 %).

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

## Methodik

* **Gepaarte Läufe:** Ausgangslauf und verkürzter Lauf mit denselben Zahlen. Beide Zuordnungen einer Anlage haben **denselben Ausgangslauf**: Gezogen wird je Auftrag; „zur n-ten Bedienung“ bzw. „zum Kran“ übernimmt die Zahlen in der Reihenfolge, in der sie im Ausgangslauf benutzt wurden (jede mit ihrem Einzelfaktor). Weil keine Auswahlregel eine Dauer vor dem Beginn kennt, ist das in Verteilung dasselbe System. Gegenprobe mit **eigenen** Strömen für die zweite Zuordnung gegen die Warteschlangenformeln (unten).
* **Drei Größen:** n-ter Systemabgang später; derselbe Auftrag später fertig; mittlere Durchlaufzeit länger (ganzzahlig verglichen; Mittel über die bedienten unter den ersten 150 Aufträgen, bei A3 über die Container, die in beiden Läufen fertig werden). Jeder n-te Abgang des Ausgangslaufs muss im verkürzten Lauf vorkommen.
* **Häufigkeit:** 2 000 Paare je Einstellung mit festen Zufalls-Seeds ab 1 000 000, 150 Aufträge; Auftragsnummer (1 bis 40), Gruppe und Station je Paar gelost. Drei Verdikte: „kommt vor (Anteil)“, „in 2 000 Paaren nicht gesehen (kein Beweis)“, „ausgeschlossen (Satz oder Rekursion, mit Voraussetzung)“.
* **Zweiter Rechenweg ohne Ereignisliste:** Rekursionen (n-te Bedienung, Kiefer-Wolfowitz, Tandem mit Blockieren, zwei Plätze abweisen und anhalten), auftragsweise Rechnung für A1 und A2, und das zählende Uhrenmodell für A3. Außer der von Kiefer und Wolfowitz sind es elementare eigene Herleitungen. Benutzt eine Rekursion nur Maximum, Summe und Sortieren mit festen Plätzen (n-te Bedienung, Kiefer-Wolfowitz, Tandem, angehaltene Zufahrt), folgt aus der Form die Monotonie. Beim Abweisen gilt sie nicht aus der Form, sondern nur für kürzere Bearbeitungen (eigener Induktionsbeweis).
* **Abweisen (A5) bei kürzeren Bearbeitungen:** Bedingung (M) ist verletzt, und trotzdem ist ein späterer n-ter Abgang ausgeschlossen: Bei festen Ankünften rückt der n-te angenommene Lkw höchstens nach vorn (Induktion, eigene Überlegung, Formeln im 📐-Expander).
* **Prüfer:** (M') über alle ausführbaren Ereignisfolgen bis Länge 10 bis 16 (je nach Zahl der Ereignisarten), (C) dazu im ganzen Zustandsraum, wo er höchstens 5 000 Zustände hat. Ein Verstoß ist ein Nachweis; „bis Länge L kein Verstoß“ ist keiner.
* **14 kleine Modelle** (zählende Uhrenmodelle, Beispiele 3.6 bis 3.8 der Arbeit und weitere), vorgerechnet (`generate_precomputed.py` → `precomputed_sweep.json`): je 2 000 Paare, Ausgangslauf 300 Ereignisse, verglichen bis zu seinem Ende; getrennt nach Bearbeitung und Ankunft. <!-- lint-ok: dezimalpunkt -->
* **Im Mittel:** 14 Modelle und vier Fassungen mit den Werten der Demo, die Dauern jeder Bearbeitungsuhr einzeln und aller zusammen auf 70 % verkürzt, mittlere Zeit bis zum K-ten Systemabgang, 4 000 Paare je Vergleich.
* **Zufall:** SplitMix64, je Zweck ein eigener Strom, ganze Millisekunden-Ticks. `ssn_rng.py` ist die unveränderte Vorlage (`decimal`); `ssn_zufall.py` rechnet dieselben Zahlen mit numpy, der Logarithmus nach fdlibm nur aus Grundrechenarten (höchstens 1 ulp Abweichung, `tests/test_zufall.py`). Verkürzt wird ganzzahlig (abgerundet, mindestens 1 Tick).
* **Nachmessung** (`tools/nachmessung.py` → `tools/nachmessung.json`): alle Häufigkeiten, die Formelvergleiche und die Rechenzeiten.

## Befunde (gemessen)

Soweit nichts anderes steht: 2 000 Paare, 150 Aufträge; die drei Zahlen stehen für **eine Zahl / eine Gruppe / alle Zahlen einzeln**.

| Frage | Befund | Test in `tests/test_claims.py` |
|---|---|---|
| A1, Zahl gehört zum Auftrag: Wird bei kürzerer Bearbeitung ein n-ter Abgang später? | Ja: in 18,9 / 77,5 / 65,7 % der Paare. Ein bestimmter Auftrag wird in 25,4 / 98,1 / 96,3 % später fertig, die mittlere Durchlaufzeit in 0,8 / 0,0 / 0,0 % länger. | `test_haeufigkeiten_a1` |
| A1, Zahl gehört zur n-ten Bedienung: dieselben Zahlen, andere Zuordnung | Kein späterer n-ter Abgang (0,0 %, ausgeschlossen durch die Rekursion). Trotzdem wird in 26,8 / 99,8 / 99,5 % der Paare ein Auftrag später fertig; Median der größten Verspätung in diesen Paaren 3,52 / 5,34 / 4,55 min. | `test_haeufigkeiten_a1` |
| A2, Zahl gehört zum Kran | n-ter Abgang später in 42,6 / 99,8 / 99,2 %, ein Auftrag in 57,9 / 100,0 / 99,8 %, Durchlaufzeit länger in 8,6 / 0,1 / 0,0 %. „Zum Kran“ ist bei gleichen Kränen eine Programmierweise. | `test_haeufigkeiten_a2` |
| A2, Zahl gehört zum Auftrag | Weder n-ter Abgang noch Auftrag noch Durchlaufzeit: 0,0 % in allen drei Arten (ausgeschlossen, Kiefer-Wolfowitz). Auch bei früheren Ankünften kommt kein n-ter Abgang und kein Auftrag später. Damit kehren sich A1 und A2 um: Am Vorrangkran ist die Bindung an den Auftrag die mit späteren Abgängen, bei zwei Kränen die ohne. Weil dort der Reihe nach begonnen wird, ist die Bindung an den Auftrag bei zwei Kränen zugleich die an die n-te begonnene Bedienung; diese ist in beiden Anlagen die ohne. | `test_haeufigkeiten_a2` |
| A3, Rückfahrt zum Kaikran mit weniger Fahrzeugen | n-ter Abgang später in 20,9 / 21,1 / 0,4 %, ein Container in 50,5 / 83,8 / 27,3 %, Durchlaufzeit länger in 9,3 / 0,3 / 0,0 %. | `test_haeufigkeiten_a3_a4` |
| A4, das Gate blockiert | Kein späterer Abgang und kein späterer Lkw in allen drei Arten (ausgeschlossen); dabei blockiert das Gate im Ausgangslauf im Median 52-mal, in jedem Paar mindestens 26-mal. Mit Blockieren ist die Anlage bei 0,4 Ankünften je Minute zu 96,8 % ausgelastet. | `test_haeufigkeiten_a3_a4`, `test_auslastung_a4` |
| A5, abweisen, nur Bearbeitung kürzer | Kein späterer n-ter Abgang (ausgeschlossen, obwohl (M) verletzt ist). Aber in 19,8 / 100,0 / 100,0 % wird ein Lkw später fertig, und in 22,6 / 100,0 / 100,0 % wird ein vorher bedienter Lkw abgewiesen. Die mittlere Durchlaufzeit der bedienten Lkw wird in 4,8 / 0,0 / 0,0 % länger. | `test_haeufigkeiten_a5` |
| A5, abweisen, **Ankunftsabstände** kürzer (keine schnellere Maschine) | n-ter Abgang später in 29,1 / 39,6 / 48,5 %. | `test_haeufigkeiten_a5` |
| A5, Zufahrt anhalten | Weder n-ter Abgang noch Lkw später, bei kürzerer Bearbeitung und bei kürzeren Ankünften (ausgeschlossen, (C) in 3 Zuständen). Die mittlere Durchlaufzeit wird bei kürzeren Ankünften dagegen in 70,8 / 100,0 / 100,0 % länger. | `test_haeufigkeiten_a5` |
| Ankunftsabstände in A1 (zum Auftrag) und A2 (zum Kran) | n-ter Abgang später in 91,3 / 72,4 / 53,0 % (A1) bzw. 17,5 / 5,9 / 7,3 % (A2). Das ist keine schnellere Maschine. | `test_ankuenfte_a1_a2` |
| Liegt vor jedem späteren n-ten Abgang eine geänderte Wahl? | In allen 42 Zellen zu je 2 000 Paaren: kein Paar mit späterem n-ten Abgang ohne vorher geänderte Wahl. Das folgt auch aus der Form: Bei gleichen Wahlen entsteht der n-te Abgang aus Maximum, Summe und Sortieren. Für einen einzelnen Container bei A3 gilt das nicht: Die Reihenfolge am Blockkran zählt nicht als Wahl und kann sich ändern. Umgekehrt schadet nicht jede geänderte Wahl (A2 zum Auftrag). | `test_jede_verspaetung_hat_eine_wahl` |
| 14 kleine Modelle, ohne gefundenen Verstoß gegen (M) (A, C, D, H, K, M) | Kein späteres n-tes Ereignis irgendeiner Art, bei Bearbeitung wie bei Ankunft (jede Zelle mit abweichenden verkürzten Läufen). Eine absichtlich falsche Zuordnung (ein gemeinsamer Strom) fiel in 5 von 6 dieser Modelle auf, in Modell C nie. In C ist sie auch gar nicht falsch: Die Uhren werden dort immer in derselben Folge gestellt, der gemeinsame Strom ist also eine feste Zuordnung je Uhr; die Kontrolle ist dort wirkungslos. | `test_modelle_mit_M`, `test_positivkontrolle` |
| 14 Modelle mit Verstoß, nur Bearbeitung kürzer | Ein n-ter Systemabgang kommt in 6 von 8 später (E 17,9 / 28,1 / 0,1 %, F 16,8 / 25,1 / 0,1 %, G 22,1 / 77,0 / 65,5 %, I 42,2 / 100,0 / 100,0 %, L 22,0 / 20,4 / 0,1 %, N 14,7 / 56,0 / 27,4 %). Bei B (Verlust) und J (streng der Reihe nach, Zeiten je Klasse) kommt gar nichts später: Dort braucht es eine frühere Ankunft (B 29,4 / 45,0 / 55,4 %, J 94,3 / 78,4 / 39,2 %). | `test_modelle_mit_verstoss` |
| Faustregel „Schaden möglich genau bei Blockieren, Verlust oder Vorrang“, nur Bearbeitung | Liegt bei 8 von 14 Modellen daneben (A, B, C, D, H, I, L, M). Modelle und Faustregel sind selbst gewählt. | `test_faustregel` |
| Im Mittel | In 46 von 46 verschiedenen Vergleichen (die Tabelle hat 53 Zeilen: In 53 von 53 Vergleichen kam der K-te Systemabgang früher; sieben davon wiederholen G, H und J in doppelter Zeiteinheit) kam der K-te Systemabgang mit der verkürzten Uhr früher (95-%-Intervall unter null); am knappsten Lu-Kumar, Stufe 3: −0,25 ± 0,21 %. Im Einzelpaar kam er trotzdem später, zum Beispiel in Modell I (Server 1 schneller) in 31,8 % der Paare. Kein Satz. | `test_im_mittel` |
| Gleichstände (Zeiten 1 bis 3, alle Rangfolgen, 200 Zahlensätze) | Ohne gefundenen Verstoß gegen (M) hingen die Ereigniszeiten in 6 von 6 Modellen nie an der Rangfolge, mit Verstoß in 8 von 8 (92,0 bis 100,0 % der Sätze). Die **Zustandsfolge** hing auch ohne Verstoß daran: D 98,0 %, H 92,0 % (beide ohne (C)). | `test_gleichstaende` |
| Sind beide Zuordnungen in Verteilung dasselbe System? | Lange Läufe (40 mal 60 000 Aufträge, ohne die ersten 5 000), zweite Zuordnung mit eigenen Strömen: A1 trifft Cobham (Eil 2,667 min, Standard 13,333 min) und A2 Erlang C (3,556 min) in allen Fällen innerhalb von 1,8 Standardfehlern. Verglichen sind nur mittlere Wartezeiten, nicht die Übernahme aus dem Ausgangslauf. | `test_formeln` |
| A3, Sonderfall | Bei 30 % für alle Bearbeitungen des Kaikrans 1 wird bei 101 von 400 Zufalls-Seeds ein Container des Ausgangslaufs bis zum Ende des verkürzten Laufs nicht fertig. Es sind immer Container von Kaikran 2; zu ihm gehen in diesen Läufen im Mittel nur 23,4 % statt 49,2 % der Rückfahrten. In den 3 mal 2 000 Paaren der Häufigkeit (eine Zahl auf 30 %, Gruppe auf 70 %, alle einzeln) kam das nicht vor. | `test_a3_sonderfall` |
| Rechenzeit | Einmal gemessen auf einem Entwicklungsrechner in vier Einstellungen: ein gezeigtes Paar im Mittel 1,2 ms, 2 000 Paare 2,2 s (A1, 150 Aufträge) bis 6,1 s (A4, alle einzeln, 300 Aufträge). Andere Einstellungen und Rechner geben andere Zahlen. | `test_rechenzeiten` |

## Vorab festgehaltene Erwartungen und was daraus wurde

Vor dem Bau standen Erwartungen aus Messungen mit einem anderen Zufallsgenerator fest; hier die Prüfung mit dem Generator der Demo.

| Erwartung | Ergebnis |
|---|---|
| Unter (M) kommt kein n-tes Ereignis später. | Bestätigt (6 Modelle, jede Spalte 0). |
| Ist (M) verletzt, gibt es eine Uhr, deren Verkürzung etwas später macht. | In den Paaren bei 8 von 8 Modellen gesehen (Ankunft und Bearbeitung zusammen). |
| Ist (M) verletzt, macht auch eine schnellere Maschine in Läufen etwas später. | **Widerlegt** (schon vor dem Bau; hier bestätigt): nur 6 von 8. |
| Es gibt einen Schaden im Mittel für das Gesamtsystem. | **Widerlegt** für diese Modelle, Werte und den K-ten Abgang. |
| Das Urteil zu (M) passt dazu, ob Ereigniszeiten an der Gleichstandsregel hängen. | In den 14 Modellen jedes Mal (14 von 14). |
| Die Bindung an den Auftrag ist immer die ohne spätere Abgänge. | **Widerlegt:** in A1 mit, in A2 ohne spätere Abgänge (dort fällt sie mit der Bindung an die n-te Bedienung zusammen). |
| „Kein n-ter Abgang später“ heißt „kein Lkw später“. | **Widerlegt:** A1 zur n-ten Bedienung bis 99,8 %, A5 abweisen bis 100,0 % der Paare. |
| Die vorab gemessenen Anteile für A1, A2 und A5 (42 Vergleiche) liegen höchstens 4 Punkte neben der früheren Messung. | Bestätigt: größter Abstand 2,3 Punkte in 42 Vergleichen. |
| Vor jedem späteren n-ten Abgang liegt eine geänderte Wahl. | Bestätigt, kein Gegenfall. |
| A1 zur n-ten Bedienung, kürzere Bearbeitungen: Die mittlere Durchlaufzeit wird in keinem Paar länger. | Bestätigt (0 von 6 000) und aus der Rekursion begründet. |
| A4: kein späterer Abgang, obwohl das Gate im Median mindestens 5-mal blockiert. | Bestätigt (Median 52). |
| A1 trifft die Formel von Cobham innerhalb von 3 Standardfehlern. | Bestätigt (höchstens 1,8). |

## Voreinstellungen

Die Kriterien standen vor der Suche fest (`tools/PRESET_SWEEP.md`), auch die Kopplungen (Presets 1 und 2 mit demselben Seed und derselben Nummer, 3 und 4 mit demselben Seed). Gewählt ist jeweils der kleinste Zufalls-Seed, der alles erfüllt (`tools/preset_suche.py`, Ausgabe in `tools/preset_suche.txt`). Bei „kommt vor“ liegt die größte Verspätung zwischen Median und 90. Perzentil der betroffenen Paare.

| Voreinstellung | Zufalls-Seed, Nummer | am gezeigten Seed |
|---|---|---|
| Ein Auftrag kürzer, ein Abgang später | 4, 14 | 2 spätere n-te Abgänge (größte 2,39 min), 4 spätere Aufträge |
| Gleiche Zahlen, andere Zuordnung | 4, 14 | kein späterer n-ter Abgang, 6 spätere Aufträge (größte 3,66 min) |
| Zwei Kräne: Zahl gehört zum Kran | 2, – | 30 spätere n-te Abgänge (größte 4,39 min) |
| Zwei Kräne: Zahl gehört zum Auftrag | 2, – | nichts später, 150 Abgänge früher |
| Kürzere Schlange wählt anders | 1, 13 (Kaikran 1) | 7 spätere n-te Abgänge (größte 4,85 min), erste geänderte Wahl: Rückfahrtziel |
| Voll: frühere Ankunft, späterer Abgang | 2, 39 | 34 spätere n-te Abgänge (größte 11,13 min); auf „Bearbeitung“ keiner |
| Das Gate blockiert, und trotzdem nie | 1, – | 44 Blockierungen, nichts später |


## Verifikation

* **Jede Regel einzeln** mit Mini-Instanzen von Hand (`tests/conftest.py`, `tests/test_simulation.py`, `tests/test_zuordnung.py`): Vorrangregel, Auswahlregeln, Zuordnung, Verkürzen, Blockieren, Abweisen und Anhalten, Rückfahrtwahl, ein nie fertiger Container. Jede Wahlregel wird einmal ersetzt und ändert dann mindestens eine Instanz.
* **Eigener Zulässigkeitsprüfer** (`ssn_zulaessig.py`, ein getrennter Rechenweg derselben Quelle, läuft auch in der App): Dauern, Zuordnung der Zahlen und Überlappung in allen Anlagen; Leerlauf in A1 und A2, Vorrang in A1, Reihenfolge in A2, Blockieren in A4, Plätze in A5. Die Rückfahrtregel in A3 prüft er nicht; Gegenprobe mit verfälschten Plänen.
* **Orakel** (`tests/test_oracle_schneller_schadet.py`): zählendes Uhrenmodell gegen den Simulator (700 Instanzen mit vielen Gleichständen, je der Ausgangslauf und Läufe mit kürzeren Bearbeitungen bzw. Ankünften), Rekursionen gegen den Simulator (je 250), auftragsweise Rechnung für A1 und A2 (je 500), „später“ gegen seine Definition über die Zahl der Abgänge bis zu jedem Zeitpunkt, ausgeschlossene Größen auf Instanzen mit vielen Gleichständen, Cobham, Erlang C, M/M/1/2 und der höchste Durchsatz von A4.
* **Prüfer** (`tests/test_pruefer.py`): die vier Urteile der Arbeit, jeder Zeuge ausführbar und verletzend, (M') gegen die direkte Aufzählung der Definition (M) bis Länge 8 für alle 14 Modelle.
* **Aussagen** (`tests/test_claims.py`): die Zahlen dieser README aus den beiden JSON-Dateien, dazu neu gerechnete Stichproben. Die vollen Messreihen rechnen nur `generate_precomputed.py` und `tools/nachmessung.py` neu; die Rechenzeiten werden nicht nachgerechnet.
* **Nicht unabhängig:** Simulator, Uhrenmodelle, Rekursionen, Prüfer und Zulässigkeitsprüfer stammen aus derselben Quelle. Ein gemeinsamer Denkfehler in den Annahmen wäre so nicht zu finden. Von außen kommen nur die vier Urteile der Arbeit, der Satz als Prüfbeziehung und die Lehrbuchformeln.
* Zahl der Tests: 490.

## Literatur

* Glasserman, P., Yao, D. D. (1992): Monotonicity in Generalized Semi-Markov Processes. *Mathematics of Operations Research* 17(1), 1–21. **Gelesen:** Einleitung, Abschnitte 2 und 3 mit den Beispielen 3.6 bis 3.8 sowie die Abschnitte 8 und 9, als Textauszug der Zeichenerkennung des gescannten Aufsatzes. Abschnitt 8 nennt für die Warteschlange mit einem Server, k Plätzen und Abweisen: Kürzere Bearbeitungen bei festen Ankünften verzögern kein Ereignis (für A5 hier selbst hergeleitet). Abschnitt 9: Bei mehreren gleichen Servern an einer unbegrenzten Warteschlange ist (M) mit einem Ereignis je Server verletzt; mit einem gemeinsamen Ereignis und mehreren Uhren, wobei die Zeit zum n-ten Auftrag gehört, gilt die erweiterte Bedingung (MX), und kürzere Bearbeitungen verzögern keinen Abgang. <!-- lint-ok: dezimalpunkt -->
* Kiefer, J., Wolfowitz, J. (1955): On the theory of queues with many servers. *Transactions of the American Mathematical Society* 78, 1–18. Die Rekursion ist hier nach Blanchet, Pei und Sigman, [arXiv:1512.07284](https://arxiv.org/abs/1512.07284), Abschnitt 2, Gleichung (1), übernommen (dort mit Restarbeiten, hier mit Zeitpunkten des Freiwerdens geschrieben).
* Erlang C: Zukerman, *Introduction to Queueing Theory and Stochastic Teletraffic Models*, [arXiv:1307.2968](https://arxiv.org/abs/1307.2968), Abschnitt 9.2. Vorrang ohne Unterbrechen: ebd., Abschnitt 16.7; als Ergebnis von Cobham (1954) zitiert bei Oz, Shneer und Ziedins, [arXiv:2003.14087](https://arxiv.org/abs/2003.14087), Gleichung (3).
* Das Lu-Kumar-Netz (zwei Stationen, vier Klassen, Weg 1→2→2→1) nach Zhao, Gurvich und Hasenbein, [arXiv:2303.17746](https://arxiv.org/abs/2303.17746), Abschnitt 3.3.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `.github/workflows/tests.yml` | CI: Push, Pull Request, wöchentlicher Canary |
| `.gitignore` | venv, Caches, Streamlit-Secrets |
| `.streamlit/config.toml` | Streamlit-Einstellungen (keine Nutzungsstatistik) |
| `app.py` | Streamlit-App |
| `generate_precomputed.py` | erzeugt `precomputed_sweep.json` |
| `modul_frisch.py` | Hilfsmodule nach einem Update neu laden |
| `precomputed_sweep.json` | 14 Modelle, im Mittel, Gleichstände |
| `requirements-dev.txt` | Laufzeit plus pytest |
| `requirements.txt` | Laufzeit-Bibliotheken (ungepinnt) |
| `ssn_constants.py` | Anlagen, Regler, Zufallsströme, Annahmentext, Presets |
| `ssn_evaluation.py` | gepaarte Läufe, Vergleichsgrößen, Häufigkeit, Nachweise, Verdikte, Beschreibungen, zweiter Rechenweg |
| `ssn_layout.py` | fester Kopf (Stylesheet) |
| `ssn_modelle.py` | 14 zählende Uhrenmodelle und ihr Ablauf |
| `ssn_presets.py` | Permalink, Presets, ausblendbare Regler |
| `ssn_pruefer.py` | (M'), (C), Unterbrechen, Zeugen |
| `ssn_rekursion.py` | Rekursionen ohne Ereignisliste und auftragsweise Rechnungen |
| `ssn_rng.py` | unveränderte SplitMix64-Vorlage |
| `ssn_simulation.py` | Simulator mit Auftragsnummern, jede Wahlregel eine Funktion |
| `ssn_visualization.py` | Plotly-Abbildungen (Achsen gesperrt) |
| `ssn_vorrechnen.py` | Rechnungen für die vorgerechneten Tabellen |
| `ssn_zufall.py` | SplitMix64 mit numpy, Ticks |
| `ssn_zulaessig.py` | unabhängiger Zulässigkeitsprüfer |
| `ssn_zuordnung.py` | Zuordnung der Zufallszahlen und Verkürzen |
| `tests/` | Mini-Instanzen, Orakel, Prüfer, Aussagen, Oberfläche |
| `tools/` | Preset-Kriterien und -Suche, Nachmessung |

## Bewusst nicht umgesetzt

* **Unterbrechen und Ausfälle:** außerhalb der Voraussetzungen des Satzes („Die unterbrochene Uhr“, „Einen Simulator prüfen“).
* **Andere Verteilungen als die exponentielle** in den fünf Anlagen.
* **Einzelne Ereignisarten im Mittel:** Gemessen ist nur der K-te Abgang des Gesamtsystems.
* **Netze mit Rückkehr und Stabilität:** Das Lu-Kumar-Netz kommt nur als eines der 14 Modelle vor; seine Stabilität wird nicht untersucht („Jede Station hat Luft, und das Netz läuft voll“).

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Gebaut und getestet unter Python 3.14; für die Streamlit Community Cloud ist Python 3.14 vorgesehen, die CI nutzt 3.12. <!-- lint-ok: dezimalpunkt -->

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly und NumPy.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html).
