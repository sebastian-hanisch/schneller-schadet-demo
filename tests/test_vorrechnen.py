"""Einheiten des Vorrechnens an kleinen Beispielen von Hand, und die Positivkontrolle."""

import ssn_modelle as M
import ssn_vorrechnen as V


def test_spaeter_bis_zum_ende_zaehlt_fehlende_vorkommen():
    assert not V.spaeter_bis_zum_ende([3, 5], [2, 5, 7])
    assert V.spaeter_bis_zum_ende([3, 5], [4, 5])
    assert V.spaeter_bis_zum_ende([3, 5], [2])          # das zweite Vorkommen kommt erst nach dem Ende des Ausgangslaufs
    assert not V.spaeter_bis_zum_ende([], [])


def test_verkuerzt_eine_uhr_alle():
    omega = {"x": [10] * 4, "y": [100] * 4}
    faktoren = {"x": [500_000] * 4, "y": [900_000] * 4}
    assert V.verkuerzt(omega, faktoren, ("x", "y"), "eine", "x", 2)["x"] == [10, 10, 3, 10]
    assert V.verkuerzt(omega, faktoren, ("x", "y"), "uhr", "y", 0) == {"x": [10] * 4, "y": [70] * 4}
    alle = V.verkuerzt(omega, faktoren, ("x",), "alle", "x", 0)
    assert alle == {"x": [5] * 4, "y": [100] * 4}


def test_uhrenmodell_von_hand_zwei_plaetze():
    """Verlieren: Ankünfte 1, 2, 3 (die dritte geht verloren), Dauern 4: Abgänge 5 und 9."""
    ablauf = M.Ablauf(M.MODELLE["B"])
    zeiten, ende, _ = ablauf.laufe({"an": [1, 1, 1, 100], "ab": [4, 4, 4]}, bis_zeit=9, rang=("ab", "an"))
    assert zeiten == {"an": [1, 2, 3], "ab": [5, 9]} and ende == 9


def test_uhrenmodell_rang_entscheidet_gleichstand():
    """Zwei Plätze: Ankunft und Ende bei 5. Ende zuerst: angenommen (zwei weitere Abgänge); Ankunft zuerst: verloren."""
    omega = {"an": [1, 1, 3, 100], "ab": [4, 4, 4, 4]}
    ende_zuerst = M.Ablauf(M.MODELLE["B"]).laufe(omega, bis_zeit=60, rang=("ab", "an"))[0]
    ankunft_zuerst = M.Ablauf(M.MODELLE["B"]).laufe(omega, bis_zeit=60, rang=("an", "ab"))[0]
    assert ende_zuerst["ab"] == [5, 9, 13] and ankunft_zuerst["ab"] == [5, 9]


def test_gleichstand_signaturen_von_hand():
    omega = {"an": [1, 1, 3, 20] + [100] * 5, "ab": [4] * 8}          # bei 5 stehen Ankunft und Ende zugleich an
    zeiten, zustaende = V.gleichstand_signaturen(M.Ablauf(M.MODELLE["B"]), omega, 7)
    assert len(zeiten) == 2 and len(zustaende) == 2
    glatt = {"bruecke": [1] * 50, "block": [1] * 50}
    zeiten, zustaende = V.gleichstand_signaturen(M.Ablauf(M.MODELLE["K"]), glatt, 20)
    assert len(zeiten) == 1 and len(zustaende) == 1


def test_gemeinsamer_strom_ist_eine_andere_zuordnung():
    """Im Modell mit eigener Uhr je Ereignisart hängt die Zahl an der Art; im gemeinsamen Strom an der Reihenfolge des Stellens."""
    ablauf = M.Ablauf(M.MODELLE["B"])
    zeiten, _, _ = ablauf.laufe_gemeinsam([60000] * 10, schritte=4)
    assert zeiten["an"][0] == 60000 and zeiten["ab"][0] == 120000
    for kuerzel, werte in (("K", V.gemeinsamer_strom("K", paare=200)), ("C", V.gemeinsamer_strom("C", paare=200))):
        assert (max(werte.values()) > 0) is (kuerzel == "K"), (kuerzel, werte)


def test_ein_modellpaar_zaehlt_je_ziel_und_art():
    ergebnis = V.ein_modellpaar(M.Ablauf(M.MODELLE["B"]), 1_000_007, ("bedienung", "ankunft"), ereignisse=60)
    assert set(ergebnis) == {(z, a) for z in ("bedienung", "ankunft") for a in V.ARTEN}
    for (ziel, _), (system, ereignis, abweichend) in ergebnis.items():
        assert abweichend and system <= ereignis
        if ziel == "bedienung":
            assert not system and not ereignis


def test_kleine_zeiten_sind_eins_bis_drei():
    omega = V.kleine_zeiten(M.MODELLE["N"], 5, 500)
    assert all(set(v) == {1, 2, 3} for v in omega.values())
