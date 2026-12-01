# Presets: Kriterien und Suche

Die Kriterien standen vor der Suche fest. Gesucht wird mit `tools/preset_suche.py`; die Reihenfolge der Suche ist immer: kleinster
Zufalls-Seed, dann (bei A3) Station in der Reihenfolge Kaikran 1, Kaikran 2, Blockkran, dann kleinste Auftragsnummer 1 bis 40.
Alle Presets haben 150 Aufträge je Lauf.

**Zusatzkriterium für „kommt vor“** (Presets 1, 2, 3, 5, 6): Die größte Verspätung des gezeigten Paars liegt zwischen dem Median und
dem 90. Perzentil der betroffenen Paare der Häufigkeit (2 000 Paare derselben Anlage, Zuordnung, Zielart, desselben Umfangs und
Faktors; Nummer, Gruppe und Station dort je Paar gelost). Das gezeigte Beispiel ist damit weder winzig noch ein Ausreißer.

**Kopplung, vor der Suche festgelegt:** Presets 1 und 2 zeigen denselben Zufalls-Seed und dieselbe Auftragsnummer, damit sich nur die
Zuordnung unterscheidet. Presets 3 und 4 zeigen denselben Zufalls-Seed (gleicher Ausgangslauf).

| Nr. | Preset | Einstellung | Kriterium am gezeigten Seed |
|---|---|---|---|
| 1 | Ein Auftrag kürzer, ein Abgang später | A1, zum Auftrag, eine Bearbeitung, 30 % | mindestens ein n-ter Abgang mindestens 1 min später; Zusatzkriterium auf den n-ten Abgang |
| 2 | Gleiche Zahlen, andere Zuordnung | A1, zur n-ten Bedienung, wie 1 | kein n-ter Abgang später und ein Auftrag mindestens 1 min später; Zusatzkriterium auf den Auftrag |
| 3 | Zwei Kräne: Zahl gehört zum Kran | A2, zum Kran, Kran 1, 70 % | mindestens ein n-ter Abgang später; Zusatzkriterium auf den n-ten Abgang |
| 4 | Zwei Kräne: Zahl gehört zum Auftrag | A2, zum Auftrag, alle Bearbeitungen, 70 % | weder n-ter Abgang noch Auftrag später, mindestens ein n-ter Abgang früher |
| 5 | Kürzere Schlange wählt anders | A3, eine Bearbeitung, 30 % | mindestens ein n-ter Abgang später, davor ein geändertes Rückfahrtziel; Zusatzkriterium auf den n-ten Abgang |
| 6 | Voll: frühere Ankunft, späterer Abgang | A5, abweisen, ein Ankunftsabstand, 30 % | mindestens ein n-ter Abgang später; auf „Bearbeitung“ umgeschaltet keiner; Zusatzkriterium auf den n-ten Abgang |
| 7 | Das Gate blockiert, und trotzdem nie | A4, alle Bearbeitungen einzeln | mindestens 5 Blockierungen im Ausgangslauf, kein n-ter Abgang und kein Lkw später |

## Ergebnis der Suche (Zufallsgenerator der Demo)

Die Ausgabe von `python tools/preset_suche.py` steht in `tools/preset_suche.txt`.
