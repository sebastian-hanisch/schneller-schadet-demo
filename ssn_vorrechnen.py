"""Rechnungen für die vorgerechneten Tabellen: 14 Modelle (gepaarte Läufe), „im Mittel“ und Gleichstände.

Alle drei benutzen die zählenden Uhrenmodelle aus `ssn_modelle.py`. Der Aufruf, der die JSON-Datei erzeugt, steht in
`generate_precomputed.py`; die Tests rechnen daraus Stichproben nach.
"""

import itertools
import math
from statistics import mean, median, stdev

import ssn_constants as C
import ssn_modelle as M
from ssn_pruefer import pruefe_C, pruefe_C_ganz, pruefe_M_strich
from ssn_zufall import gleichverteilt, strom_zustand, ziehe_millionstel, ziehe_ticks
from ssn_zuordnung import kuerze_wert

ARTEN = ("eine", "uhr", "alle")          # eine Zahl (Faktor 30 %), eine Uhr (alle ihre Zahlen, 70 %), alle Zahlen einzeln (50 bis 100 %)
ZIELE = ("bedienung", "ankunft")


def gruppe_der_uhren(modell: M.Modell, ziel: str) -> tuple:
    return tuple(e for e in modell.ereignisse if M.ist_ankunft(e) == (ziel == "ankunft"))


def ziehe_omega(modell: M.Modell, seed: int, laenge: int) -> dict:
    return {e: ziehe_ticks(seed, C.ZWECK_MODELL + i, modell.mittel[i] * C.TICKS_JE_MIN, laenge)
            for i, e in enumerate(modell.ereignisse)}


def ziehe_faktoren(modell: M.Modell, seed: int, laenge: int) -> dict:
    return {e: ziehe_millionstel(seed, C.ZWECK_FAKTOR + C.ZWECK_MODELL + i, C.EINZELFAKTOR_MIN, C.EINZELFAKTOR_SPANNE, laenge)
            for i, e in enumerate(modell.ereignisse)}


def wahl_im_modell(seed: int, uhren: tuple) -> tuple:
    """Für „eine Zahl“ und „eine Uhr“: welche Uhr, welcher Platz (0 bis 39)."""
    u = gleichverteilt(strom_zustand(seed, C.ZWECK_MODELL_WAHL), 2)
    return uhren[int(u[0] * len(uhren))], int(u[1] * C.NUMMER_MAX)


def verkuerzt(omega: dict, faktoren: dict, uhren: tuple, art: str, uhr: str, platz: int) -> dict:
    neu = dict(omega)
    if art == "eine":
        liste = list(omega[uhr])
        liste[platz] = kuerze_wert(liste[platz], C.DEFAULT_FAKTOR, 100)
        neu[uhr] = liste
    elif art == "uhr":
        neu[uhr] = [kuerze_wert(v, C.FAKTOR_GRUPPE, 100) for v in omega[uhr]]
    else:
        for e in uhren:
            neu[e] = [kuerze_wert(v, f, 1_000_000) for v, f in zip(omega[e], faktoren[e])]
    return neu


def spaeter_bis_zum_ende(basis: list, schnell: list) -> bool:
    """Liegt irgendein k-tes Vorkommen später? `schnell` enthält alle Vorkommen bis zum Ende des Ausgangslaufs: Fehlt eines, ist es
    sicher später."""
    return len(schnell) < len(basis) or any(s > b for b, s in zip(basis, schnell))


def vergleiche_modell(modell: M.Modell, basis: dict, schnell: dict) -> tuple:
    """(ein n-ter Systemabgang später, irgendein n-tes Ereignis später)."""
    system = spaeter_bis_zum_ende(M.systemabgaenge(modell, basis), M.systemabgaenge(modell, schnell))
    ereignis = any(spaeter_bis_zum_ende(basis[e], schnell[e]) for e in modell.ereignisse)
    return system, ereignis


def _mit_laenge(rechne, laenge):
    while True:
        try:
            return rechne(laenge)
        except IndexError:
            laenge *= 2


def ein_modellpaar(ablauf: M.Ablauf, seed: int, ziele: tuple, ereignisse: int = C.TABELLE_EREIGNISSE) -> dict:
    """{(Ziel, Art): (Systemabgang später, Ereignis später, schneller Lauf weicht ab)} für ein Paar mit denselben Zahlen."""
    modell = ablauf.modell

    def rechne(laenge):
        omega = ziehe_omega(modell, seed, laenge)
        faktoren = ziehe_faktoren(modell, seed, laenge)
        basis, ende, _ = ablauf.laufe(omega, schritte=ereignisse)
        ergebnis = {}
        for ziel in ziele:
            uhren = gruppe_der_uhren(modell, ziel)
            uhr, platz = wahl_im_modell(seed, uhren)
            for art in ARTEN:
                schnell, _, _ = ablauf.laufe(verkuerzt(omega, faktoren, uhren, art, uhr, platz), bis_zeit=ende)
                system, ereignis = vergleiche_modell(modell, basis, schnell)
                ergebnis[(ziel, art)] = (system, ereignis, schnell != basis)
        return ergebnis

    return _mit_laenge(rechne, 2 * ereignisse + 100)


def ziele_des_modells(modell: M.Modell) -> tuple:
    return tuple(z for z in ZIELE if gruppe_der_uhren(modell, z))


def tabellenzeile(kuerzel: str, paare: int = C.PAARE) -> dict:
    """Eine Zeile der Tabelle der 14 Modelle: Urteile des Prüfers, Faustregel und Anteile in Prozent."""
    modell = M.MODELLE[kuerzel]
    tiefe = C.PRUEFTIEFE[len(modell.ereignisse)]
    ganz = pruefe_C_ganz(modell)
    zeile = {"modell": kuerzel, "name": modell.name, "tiefe": tiefe, "m_verletzt": pruefe_M_strich(modell, tiefe) is not None,
             "c_verletzt": pruefe_C(modell, tiefe) is not None or ganz.zeuge is not None,
             "c_bewiesen": ganz.vollstaendig and ganz.zeuge is None, "faustregel": M.faustregel(modell),
             "bedienung": None, "ankunft": None}
    ziele = ziele_des_modells(modell)
    zaehler = {(z, a): [0, 0, 0] for z in ziele for a in ARTEN}
    ablauf = M.Ablauf(modell)
    for i in range(paare):
        for schluessel, werte in ein_modellpaar(ablauf, C.PAAR_SEED_START + i, ziele).items():
            for k, w in enumerate(werte):
                zaehler[schluessel][k] += w
    for ziel in ziele:
        zeile[ziel] = {einheit: {a: 100.0 * zaehler[(ziel, a)][k] / paare for a in ARTEN}
                       for k, einheit in enumerate(("system", "ereignis"))}
        zeile[ziel]["abweichend"] = {a: 100.0 * zaehler[(ziel, a)][2] / paare for a in ARTEN}
    return zeile


# ---------------------------------------------------------------------- Positivkontrolle und gemischtes Verkürzen


def gemeinsamer_strom(kuerzel: str, paare: int = C.PAARE) -> dict:
    """Absichtlich falsche Zuordnung (Positivkontrolle): ein gemeinsamer Strom in der Reihenfolge, in der die Uhren gestellt werden.
    Verkürzt wird eine Zahl (30 %) oder jede einzeln. Anteil der Paare mit irgendeinem späteren n-ten Ereignis in Prozent."""
    modell = M.MODELLE[kuerzel]
    ablauf = M.Ablauf(modell)
    zaehler = {"eine": 0, "alle": 0}
    laenge = 4 * C.TABELLE_EREIGNISSE + 200
    for i in range(paare):
        seed = C.PAAR_SEED_START + i
        u = ziehe_ticks(seed, C.ZWECK_GEMEINSAM, C.TICKS_JE_MIN, laenge)
        f = ziehe_millionstel(seed, C.ZWECK_FAKTOR + C.ZWECK_GEMEINSAM, C.EINZELFAKTOR_MIN, C.EINZELFAKTOR_SPANNE, laenge)
        platz = int(gleichverteilt(strom_zustand(seed, C.ZWECK_MODELL_WAHL), 2)[1] * 60)
        kurz = list(u)
        kurz[platz] = kuerze_wert(kurz[platz], C.DEFAULT_FAKTOR, 100)
        basis, ende, _ = ablauf.laufe_gemeinsam(u, schritte=C.TABELLE_EREIGNISSE)
        for art, folge in (("eine", kurz), ("alle", [kuerze_wert(v, g, 1_000_000) for v, g in zip(u, f)])):
            schnell, _, _ = ablauf.laufe_gemeinsam(folge, bis_zeit=ende)
            zaehler[art] += vergleiche_modell(modell, basis, schnell)[1]
    return {a: 100.0 * z / paare for a, z in zaehler.items()}


# ---------------------------------------------------------------------- im Mittel


def mittelwert_zeile(kuerzel: str, paare: int = C.MITTEL_PAARE) -> dict:
    """Die Dauern jeder Bearbeitungsuhr einzeln und aller zusammen auf 70 % verkürzt: Änderung der mittleren Zeit bis zum K-ten Systemabgang.

    K = 60 % des Medians der Abgänge in Läufen mit 300 Ereignissen (aus den ersten 200 Zahlensätzen). Jeder Lauf rechnet bis zum
    K-ten Abgang, also ist jeder Vergleich auswertbar."""
    modell = M.KRANWERTE.get(kuerzel) or M.MODELLE[kuerzel]
    ablauf = M.Ablauf(modell)
    laenge = 2 * C.TABELLE_EREIGNISSE + 100

    def abgaenge_in_300(seed):
        def rechne(n):
            zeiten, _, _ = ablauf.laufe(ziehe_omega(modell, seed, n), schritte=C.TABELLE_EREIGNISSE)
            return len(M.systemabgaenge(modell, zeiten))
        return _mit_laenge(rechne, laenge)

    k = max(1, int(0.6 * median(abgaenge_in_300(C.PAAR_SEED_START + i) for i in range(200))))
    bedienung = gruppe_der_uhren(modell, "bedienung")
    varianten = [(e,) for e in bedienung] + ([bedienung] if len(bedienung) > 1 else [])
    basis_zeiten, unterschiede = [], [[] for _ in varianten]
    for i in range(paare):
        def rechne(n, seed=C.PAAR_SEED_START + i):
            omega = ziehe_omega(modell, seed, n)

            def kte_zeit(w):
                zeiten, _, _ = ablauf.laufe(w, abgaenge=k)
                return M.systemabgaenge(modell, zeiten)[k - 1]

            basis = kte_zeit(omega)
            werte = []
            for schneller in varianten:
                w = dict(omega)
                for e in schneller:
                    w[e] = [kuerze_wert(v, C.FAKTOR_GRUPPE, 100) for v in omega[e]]
                werte.append(kte_zeit(w) - basis)
            return basis, werte

        basis, werte = _mit_laenge(rechne, laenge)
        basis_zeiten.append(basis)
        for liste, w in zip(unterschiede, werte):
            liste.append(w)
    mb = mean(basis_zeiten)
    return {"modell": kuerzel, "name": modell.name, "k": k, "paare": paare, "varianten": [
        {"uhr": " und ".join(s), "rel": 100.0 * mean(d) / mb, "halbbreite": 196.0 * stdev(d) / math.sqrt(len(d)) / mb,
         "paare_spaeter": 100.0 * sum(x > 0 for x in d) / len(d)} for s, d in zip(varianten, unterschiede)]}


# ---------------------------------------------------------------------- Gleichstände


def kleine_zeiten(modell: M.Modell, seed: int, laenge: int) -> dict:
    """Ganzzahlige Zeiten 1 bis 3 (viele Gleichstände)."""
    return {e: [1 + int(3 * u) for u in gleichverteilt(strom_zustand(seed, C.ZWECK_MODELL + i), laenge).tolist()]
            for i, e in enumerate(modell.ereignisse)}


def gleichstand_signaturen(ablauf: M.Ablauf, omega: dict, ereignisse: int) -> tuple:
    """Über alle Rangfolgen bei Gleichstand: (Menge der Ereigniszeiten, Menge der Zustandsfolgen), beide bis zur frühesten Endzeit.
    Zustandsfolge: je Zeitpunkt der Zustand nach dem letzten Ereignis dieses Zeitpunkts."""
    modell = ablauf.modell
    laeufe = [ablauf.laufe(omega, schritte=ereignisse, rang=rang, mit_zustaenden=True)
              for rang in itertools.permutations(modell.ereignisse)]
    schnitt = min(ende for _, ende, _ in laeufe)           # das Abschneiden am Ende zählt nicht mit
    zeiten = {tuple(tuple(t for t in z[e] if t < schnitt) for e in modell.ereignisse) for z, _, _ in laeufe}
    zustaende = set()
    for _, _, folge in laeufe:
        je_zeitpunkt = tuple(zz for i, (t, zz) in enumerate(folge)
                             if t < schnitt and (i + 1 == len(folge) or folge[i + 1][0] > t))
        zustaende.add(je_zeitpunkt)
    return zeiten, zustaende


def gleichstand_zeile(kuerzel: str, saetze: int = C.GLEICHSTAND_SAETZE, ereignisse: int = C.GLEICHSTAND_EREIGNISSE) -> dict:
    modell = M.MODELLE[kuerzel]
    ablauf = M.Ablauf(modell)
    verschieden = [0, 0]
    for i in range(saetze):
        omega = kleine_zeiten(modell, C.PAAR_SEED_START + i, ereignisse + 5)
        for k, menge in enumerate(gleichstand_signaturen(ablauf, omega, ereignisse)):
            verschieden[k] += len(menge) > 1
    tiefe = C.PRUEFTIEFE[len(modell.ereignisse)]
    return {"modell": kuerzel, "name": modell.name, "rangfolgen": math.factorial(len(modell.ereignisse)), "saetze": saetze,
            "m_verletzt": pruefe_M_strich(modell, tiefe) is not None, "c_verletzt": pruefe_C(modell, tiefe) is not None,
            "zeiten": 100.0 * verschieden[0] / saetze, "zustaende": 100.0 * verschieden[1] / saetze}
