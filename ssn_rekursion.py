"""Zweiter Rechenweg ohne Ereignisliste: Rekursionen (Maximum, Summe, Sortieren; beim Abweisen dazu eine Auswahl der Ankunft) und zwei auftragsweise Rechnungen.

Die Herleitungen sind eigene, elementare Überlegungen zu diesen kleinen Modellen. Alle Zeiten in ganzen Ticks, also exakt.
Schon aus der Form folgt: Eine Rekursion nur aus Maximum, Summe und Sortieren mit festen Plätzen ist monoton (beim Abweisen gilt das nicht). Wird irgendeine Eingabe kleiner, wird
kein Ergebnis größer. Das ist der Nachweis für „kommt nie später“, wo eine solche Rekursion das System vollständig beschreibt.
"""


def n_te_bedienung(ankunftszeiten, folge) -> list:
    """Ein Server ohne Leerlauf, ohne Unterbrechen, **beliebige** Auswahlregel; die Dauer gehört zur n-ten Bedienung.

    D_n = max(D_(n-1), A_(n)) + tau_n,  A_(n) die n-kleinste Ankunftszeit. Warum: Wird der Server nach der (n-1)-ten Bedienung frei
    und sind schon n Aufträge da, wartet noch einer, und die n-te Bedienung beginnt sofort; sonst beginnt sie mit der n-ten Ankunft.
    Wer bedient wird, kommt nicht vor. Ergebnis: Zeitpunkt des n-ten Abgangs."""
    ergebnis, d = [], 0
    for a, tau in zip(sorted(ankunftszeiten), folge):
        d = max(d, a) + tau
        ergebnis.append(d)
    return ergebnis


def kiefer_wolfowitz(ankunftszeiten, dauern, server: int = 2) -> list:
    """Eine Schlange, gleiche Server, der Reihe nach; die Dauer gehört zum Auftrag. Ergebnis: Abgang je Auftrag.

    Auftrag j beginnt bei max(Ankunft j, frühestes Freiwerden); dieser Server ist dann bis Beginn + Dauer belegt. Nur die sortierte
    Liste der Freiwerdezeiten zählt, nicht welcher Server welche hat."""
    frei = [0] * server
    ergebnis = []
    for a, s in zip(ankunftszeiten, dauern):
        frei.sort()
        ende = max(a, frei[0]) + s
        frei[0] = ende
        ergebnis.append(ende)
    return ergebnis


def tandem_blockierung(ankunftszeiten, gate, kran, plaetze: int = 2):
    """Gate vor Kran, am Kran `plaetze` Plätze (mit dem in Arbeit), Blockieren nach der Abfertigung, beide der Reihe nach.

    Für Auftrag j:  Beginn am Gate   max(A_j, L_(j-1))               L: Verlassen des Gates
                    Ende am Gate     C_j = Beginn + g_j
                    Verlassen        L_j = max(C_j, D_(j-plaetze))   erst wenn am Kran ein Platz frei ist
                    Abgang am Kran   D_j = max(L_j, D_(j-1)) + k_j
    Der Index j - plaetze folgt aus der Reihenfolge: Beim Weiterrücken von j sind höchstens noch die Aufträge vor j am Kran; ein Platz
    ist frei, sobald der Auftrag j - plaetze abgegangen ist. Rückgabe: (Abgang je Auftrag, Zahl der Blockierungen)."""
    abgang, verlassen, blockiert = [], 0, 0
    for j, (a, g, k) in enumerate(zip(ankunftszeiten, gate, kran)):
        gate_ende = max(a, verlassen) + g
        platz_ab = abgang[j - plaetze] if j >= plaetze else 0
        if j >= plaetze and platz_ab >= gate_ende:
            blockiert += 1           # bei Gleichstand endet das Gate zuerst (kleinere Stationsnummer) und blockiert für null Ticks
        verlassen = max(gate_ende, platz_ab)
        abgang.append(max(verlassen, abgang[j - 1] if j else 0) + k)
    return abgang, blockiert


def abweisen(ankunftszeiten, folge, anzahl: int | None = None):
    """Station mit zwei Plätzen, volle Station weist ab; die Dauer gehört zur n-ten Bedienung. Ergebnis: (Abgänge, angenommene Ankünfte).

    Der n-te angenommene Lkw ist die erste Ankunft nach dem (n-1)-ten angenommenen, die nicht vor D_(n-2) liegt (dann ist höchstens
    noch ein Lkw da), und D_n = max(D_(n-1), A_(n)) + tau_n. `anzahl`: nach so vielen Annahmen aufhören (sonst alle Ankünfte).

    Monotonie bei **unveränderten Ankünften**: Sind alle D kleiner oder gleich und ist der (n-1)-te angenommene nicht später, dann steht
    für den n-ten mindestens dieselbe Menge von Ankünften zur Wahl, also ist auch er nicht später. Werden Ankunftszeiten kleiner, gilt
    das nicht mehr: Eine frühere Ankunft kann vor D_(n-2) rutschen und abgewiesen werden."""
    abgang, angenommen = [], []
    j = 0
    while anzahl is None or len(abgang) < anzahl:
        frei_ab = abgang[-2] if len(abgang) >= 2 else 0
        while j < len(ankunftszeiten) and ankunftszeiten[j] < frei_ab:
            j += 1
        if j >= len(ankunftszeiten):
            break
        tau = folge[len(abgang)]
        abgang.append(max(abgang[-1] if abgang else 0, ankunftszeiten[j]) + tau)
        angenommen.append(j)
        j += 1
    return abgang, angenommen


def angehalten(abstaende, dauern, n: int) -> list:
    """Station mit zwei Plätzen, volle Station hält die Zufahrt an (dann läuft keine Ankunftsuhr). Ergebnis: Abgang je Lkw.

    A_1 = a_1,  D_j = max(D_(j-1), A_j) + s_j,  A_(j+1) = max(A_j, D_(j-1)) + a_(j+1): Nach der Ankunft j ist die Station genau dann
    voll, wenn j-1 noch da ist; dann beginnt der nächste Ankunftsabstand erst bei D_(j-1)."""
    abgang = []
    ankunft = 0
    vorletzter, letzter = 0, 0
    for j in range(n):
        ankunft = max(ankunft, vorletzter) + abstaende[j]
        neu = max(letzter, ankunft) + dauern[j]
        abgang.append(neu)
        vorletzter, letzter = letzter, neu
    return abgang


# ---------------------------------------------------------------------- auftragsweise Rechnungen (eine Schleife über Bedienungen)


def auftragsweise_vorrang(ankunft: list, klasse: list, dauer) -> list:
    """Ein Kran, Klasse 0 (Eil) vor Klasse 1, ohne Unterbrechen, je Klasse der Reihe nach. `ankunft`, `klasse`: je Auftrag.

    dauer(auftrag, n) liefert die Dauer (je nach Zuordnung). Sichtbar ist bei der Wahl nach einem Bearbeitungsende nur, wer **vor**
    diesem Zeitpunkt angekommen ist: Das Ende wird zuerst behandelt und sofort neu belegt (Vorrangregel). Ergebnis: Abgang je Auftrag."""
    offen = sorted(range(len(ankunft)), key=lambda j: (ankunft[j], klasse[j], j))
    fertig = [0] * len(ankunft)
    frei = 0
    for n in range(len(ankunft)):
        wartend = []
        for j in offen:
            if ankunft[j] >= frei:
                break
            wartend.append(j)
        if wartend:
            auftrag = min(wartend, key=lambda j: (klasse[j], ankunft[j], j))
            beginn = frei
        else:
            auftrag = offen[0]
            beginn = max(frei, ankunft[auftrag])
        offen.remove(auftrag)
        frei = beginn + dauer(auftrag, n)
        fertig[auftrag] = frei
    return fertig


def auftragsweise_zwei_kraene(ankunft: list, dauer) -> list:
    """Eine Schlange, zwei Kräne; jeder Auftrag in Ankunftsfolge an den freien Kran mit der kleinsten Nummer.

    dauer(auftrag, kran, m) liefert die Dauer; m zählt die Bedienungen dieses Krans. Ergebnis: Abgang je Auftrag."""
    frei, benutzt = [0, 0], [0, 0]
    beginn = 0
    fertig = []
    for j, a in enumerate(ankunft):
        beginn = max(a, min(frei), beginn)
        kran = min(k for k in (0, 1) if frei[k] <= beginn)
        frei[kran] = beginn + dauer(j, kran, benutzt[kran])
        benutzt[kran] += 1
        fertig.append(frei[kran])
    return fertig
