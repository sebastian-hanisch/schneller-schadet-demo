"""AppTest: Standard, jedes Preset mit seinem Abnahmekriterium und Verdikt, jeder Button, jeder Regler an beiden Enden bzw. mit jeder
Auswahl, die Ecken aller Regler (mit dem schlimmsten Fall am Reglermaximum), die Reiter-Elemente und der Permalink."""

import json
import os
from dataclasses import replace
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ssn_constants as C
import ssn_evaluation as E
import ssn_modelle as M

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))  # unter Last (parallele Läufe) reichen 180 s nicht immer
MINUTE = 60_000
NAMEN = list(C.PRESETS)


def ohne_fehler(at, wo=""):
    assert not at.exception, (wo, [str(e) for e in at.exception])
    fehler = [x.value for x in at.error]
    assert not fehler, (wo, fehler)


def frisch(**params) -> AppTest:
    at = AppTest.from_file(APP_PATH, default_timeout=TIMEOUT)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    ohne_fehler(at, params)
    return at


def texte(at, art) -> str:
    return "\n".join(x.value for x in getattr(at, art))


def paare_rechnen(at):
    at.button(key="paare_button").click().run()
    ohne_fehler(at, "Paare")
    return at


def test_app_laedt_mit_den_standardwerten():
    at = frisch()
    assert at.title[0].value.endswith("Schadet „schneller“ nie?")
    assert [m.label for m in at.metric] == ["Spätere n-te Abgänge", "Später fertige Aufträge", "Mittlere Durchlaufzeit, verkürzt"]
    assert len(at.get("plotly_chart")) == 2
    assert "Die Rechnung läuft über 2 000 gepaarte Läufe" in " ".join(c.value for c in at.caption)


def test_beide_gantt_achsen_sind_ausdruecklich_kategorien():
    """Ohne die Angabe blieb der Ausgangslauf im Browser leer: Die ersten Spuren der oberen Achse sind Legendeneinträge mit y = None."""
    layout = json.loads(frisch().get("plotly_chart")[0].proto.spec)["layout"]
    assert layout["yaxis"]["type"] == "category" and layout["yaxis2"]["type"] == "category"


# ---------------------------------------------------------------- Presets: Kriterium am gezeigten Seed (hier unabhängig ausgeschrieben)


def kriterium(name, p, v):
    """Die Abnahmekriterien aus tools/PRESET_SWEEP.md ohne die Perzentilbänder (die prüft test_claims.py)."""
    nr = NAMEN.index(name) + 1
    if nr == 1:
        return v.groesste_n >= MINUTE
    if nr == 2:
        return not v.spaet_n and v.groesste_auftrag >= MINUTE
    if nr == 3:
        return bool(v.spaet_n)
    if nr == 4:
        return not v.spaet_n and not v.spaet_auftrag and v.frueher_n > 0
    if nr == 5:
        return bool(v.spaet_n) and v.wahl[0] == "rueckfahrt" and v.wahl[5] < p.schnell.abgaenge[v.spaet_n[0][0] - 1]
    if nr == 6:
        andere = E.vergleiche(E.rechne_paar(replace(p.einstellung, ziel="bedienung")))
        return bool(v.spaet_n) and not andere.spaet_n
    return p.basis.blockierungen >= 5 and not v.spaet_n and not v.spaet_auftrag


ERWARTUNG = {
    NAMEN[0]: ("warning", "etwas später", {"abgang": "kommt vor", "auftrag": "kommt vor"}),
    NAMEN[1]: ("warning", "heißt nicht „kein Lkw später“", {"abgang": "ausgeschlossen", "auftrag": "kommt vor",
                                                            "durchlauf": "ausgeschlossen"}),
    NAMEN[2]: ("warning", "etwas später", {"abgang": "kommt vor", "auftrag": "kommt vor"}),
    NAMEN[3]: ("success", "Nichts wird später", {"abgang": "ausgeschlossen", "auftrag": "ausgeschlossen",
                                                 "durchlauf": "ausgeschlossen"}),
    NAMEN[4]: ("warning", "etwas später", {"abgang": "kommt vor", "auftrag": "kommt vor"}),
    NAMEN[5]: ("warning", "Durch die kürzeren Ankunftsabstände wird etwas später", {"abgang": "kommt vor", "auftrag": "kommt vor"}),
    NAMEN[6]: ("success", "Nichts wird später", {"abgang": "ausgeschlossen", "auftrag": "ausgeschlossen",
                                                 "durchlauf": "ausgeschlossen"}),
}


@pytest.mark.parametrize("name", NAMEN)
def test_preset_erfuellt_kriterium_und_zeigt_die_passenden_verdikte(name):
    e = E.aus_preset(name)
    p = E.rechne_paar(e)
    assert kriterium(name, p, E.vergleiche(p))
    at = frisch()
    at.sidebar.button(key=f"preset_{name}").click().run()
    ohne_fehler(at, name)
    art, wort, groessen = ERWARTUNG[name]
    assert wort in texte(at, art), (name, texte(at, art))
    paare_rechnen(at)
    alle = [x.value for art_ in ("success", "warning", "info") for x in getattr(at, art_)]
    for groesse, zustand in groessen.items():
        treffer = [t for t in alle if t.startswith(f"**{E.GROESSEN[groesse]}")]
        assert len(treffer) == 1 and zustand in treffer[0], (name, groesse, treffer)
    # beide Rechenwege der Gegenprobe stimmen überein, und die Wahlprobe findet keinen Gegenfall
    assert sum("Beide Rechenwege stimmen überein" in t for t in alle) == 2
    assert not any("Widerspruch" in t for t in alle)


def test_umschalten_auf_bearbeitung_im_ankunfts_preset_meldet_keinen_spaeteren_abgang():
    at = frisch()
    at.sidebar.button(key=f"preset_{NAMEN[5]}").click().run()
    at.sidebar.radio(key="ziel_radio").set_value("bedienung").run()
    ohne_fehler(at)
    assert next(m for m in at.metric if m.label == "Spätere n-te Abgänge").value == "0"
    assert "keine schnellere Maschine" not in texte(at, "warning")
    paare_rechnen(at)
    assert any("Ein n-ter Abgang kommt später: ausgeschlossen" in t.value for t in at.success)


def test_haeufigkeit_bleibt_beim_wechsel_des_seeds_stehen():
    at = frisch()
    paare_rechnen(at)
    vorher = [x.value for x in at.warning if "in 379 Paaren" in x.value]
    at.sidebar.number_input(key="seed_input").set_value(77).run()
    ohne_fehler(at)
    assert [x.value for x in at.warning if "in 379 Paaren" in x.value] == vorher != []
    at.sidebar.slider(key="faktor_slider").set_value(50).run()      # andere Einstellung: Ergebnis verschwindet
    assert not [x for x in at.warning if "in 379 Paaren" in x.value]


# ---------------------------------------------------------------- Regler


def test_jeder_button_ohne_fehler():
    labels = [b.label for b in frisch().button]
    assert len(labels) == len(C.PRESETS) + 2
    at = frisch()
    for label in labels:
        next(b for b in at.button if b.label == label).click().run()
        ohne_fehler(at, label)


ZUSTAENDE = [{}, {"anlage": "A2", "zuA2": "kran", "umfang": "gruppe"}, {"anlage": "A3"},
             {"anlage": "A5", "ziel": "ankunft", "voll": "anhalten"}]


@pytest.mark.parametrize("params", ZUSTAENDE, ids=lambda p: "-".join(p.values()) or "standard")
def test_jede_auswahl_und_jeder_regler_an_beiden_enden(params):
    at = frisch(**params)
    for art in ("selectbox", "radio"):
        for schluessel in [w.key for w in getattr(at.sidebar, art)]:
            if schluessel == "anlage_select" and params:
                continue                       # den Wechsel der Anlage prüft der Lauf mit den Standardwerten
            try:
                widget = getattr(at.sidebar, art)(key=schluessel)
            except KeyError:
                continue                       # durch eine vorherige Auswahl ausgeblendet
            optionen = widget.options
            for index in range(len(optionen)):
                try:
                    widget = getattr(at.sidebar, art)(key=schluessel)
                except KeyError:
                    break
                widget.set_value(spec_wert(schluessel, index, widget)).run()
                ohne_fehler(at, (params, schluessel, index))
    at = frisch(**params)
    for schluessel in [s.key for s in at.sidebar.slider]:
        for rand in ("min", "max"):
            s = at.sidebar.slider(key=schluessel)
            s.set_value(int(getattr(s, rand))).run()
            ohne_fehler(at, (params, schluessel, rand))


def spec_wert(schluessel, index, widget):
    """Der Wert (nicht die Beschriftung) der Auswahl Nummer `index`."""
    from ssn_presets import SETTING_SPECS
    if schluessel == "gruppe_select":
        for gruppen in list(C.GRUPPEN_BEDIENUNG.values()) + list(C.GRUPPEN_ANKUNFT.values()):
            if list(gruppen.values()) == list(widget.options):
                return list(gruppen)[index]
        raise AssertionError(widget.options)
    return SETTING_SPECS[schluessel].options[index]


def test_schritt_und_zeugenregler_an_beiden_enden():
    for params in ({}, {"anlage": "A3"}, {"anlage": "A5", "ziel": "ankunft"}):
        at = frisch(**params)
        for praefix in ("schritt_", "zeuge_"):
            for rand in ("min", "max"):
                s = next((x for x in at.main.slider if x.key.startswith(praefix)), None)
                if s is None:
                    assert praefix == "zeuge_"
                    break
                s.set_value(int(getattr(s, rand))).run()
                ohne_fehler(at, (params, praefix, rand))


def test_modelle_im_pruefer_und_beide_zaehleinheiten():
    """Je ein Modell pro Urteil: (C) bewiesen, Verstoß „gleich“, nur bis Länge L, Verstoß mit vielen Ereignisarten."""
    at = frisch()
    assert set("BCDJN") <= set(M.MODELLE)
    for kuerzel in "BCDJN":
        next(s for s in at.main.selectbox if s.key.startswith("pruef_")).set_value(kuerzel).run()
        ohne_fehler(at, kuerzel)
    at.radio(key="einheit_radio").set_value("ereignis").run()
    ohne_fehler(at)
    assert "irgendein späteres n-tes Ereignis" in texte(at, "success")


def test_pruefer_ohne_uhrenmodell_bei_zwei_kraenen_zum_auftrag():
    at = frisch(anlage="A2")
    assert "gibt es hier kein Uhrenmodell" in texte(at, "info")
    assert next(s for s in at.main.selectbox if s.key.startswith("pruef_")).value == "I"
    assert "**nicht** die gewählte Anlage" in " ".join(c.value for c in at.caption)


@pytest.mark.parametrize("params", [
    pytest.param({"anlage": "A1", "zuA1": "auftrag", "umfang": "eine", "faktor": "30", "nummer": "1", "n": "50", "seed": "1"},
                 id="alle-minima"),
    pytest.param({"anlage": "A5", "voll": "anhalten", "ziel": "ankunft", "umfang": "alle", "faktor": "95", "nummer": "40", "n": "300",
                  "seed": "9999"}, id="alle-maxima"),
    pytest.param({"anlage": "A3", "umfang": "gruppe", "gruppe": "kai1", "faktor": "30", "n": "300", "seed": "9999"},
                 id="schlimmster-fall-umlauf"),
    pytest.param({"anlage": "A4", "umfang": "alle", "n": "300"}, id="schlimmster-fall-gate"),
    pytest.param({"anlage": "A3", "umfang": "eine", "nummer": "40", "n": "50", "gruppe": "kai2"}, id="nummer-ueber-den-bearbeitungen"),
])
def test_ecken_aller_regler(params):
    at = frisch(**params)
    if params.get("seed") != "1":
        paare_rechnen(at)
    if params.get("nummer") == "40" and params.get("anlage") == "A3":
        assert "es gilt die letzte" in " ".join(c.value for c in at.caption)


def test_a3_nie_fertige_container_werden_ausgewiesen():
    """Kaikran 1 auf 30 %: Bei Seed 3 geht Kaikran 2 teilweise leer aus."""
    e = E.Einstellung("A3", umfang="gruppe", gruppe="kai1", faktor=30)
    seed = next(s for s in range(1, 200) if E.vergleiche(E.rechne_paar(replace(e, seed=s))).nie)
    at = frisch(anlage="A3", umfang="gruppe", gruppe="kai1", faktor="30", seed=str(seed))
    assert "nicht fertigstellt" in " ".join(c.value for c in at.caption) and "untere Schranke" in " ".join(c.value for c in at.caption)


def test_permalink_wird_uebernommen_begrenzt_und_gespiegelt():
    at = frisch(anlage="A2", zuA2="kran", umfang="gruppe", gruppe="kran2", faktor="52", n="157", seed="7")
    assert at.sidebar.selectbox(key="anlage_select").value == "A2"
    assert at.sidebar.radio(key="zua2_radio").value == "kran"
    assert at.sidebar.selectbox(key="gruppe_select").value == "kran2"
    assert at.sidebar.slider(key="faktor_slider").value == 50 and at.sidebar.slider(key="n_slider").value == 160
    assert at.sidebar.number_input(key="seed_input").value == 7
    assert at.query_params["gruppe"] in ("kran2", ["kran2"]) and at.query_params["faktor"] in ("50", ["50"])
    kaputt = frisch(anlage="Z9", faktor="x", n="abc", seed="-3", gruppe="quatsch")
    assert kaputt.sidebar.selectbox(key="anlage_select").value == "A1"
    assert kaputt.sidebar.number_input(key="seed_input").value == 1


def test_neue_zufallszahlen_aendern_den_seed():
    at = frisch()
    vorher = next(m for m in at.metric if m.label == "Mittlere Durchlaufzeit, verkürzt").value
    next(b for b in at.sidebar.button if b.label.startswith("🎲")).click().run()
    ohne_fehler(at)
    assert at.sidebar.number_input(key="seed_input").value != C.DEFAULT_SEED or \
        next(m for m in at.metric if m.label == "Mittlere Durchlaufzeit, verkürzt").value == vorher


def test_ausklapper_in_der_vorgesehenen_reihenfolge():
    labels = [e.label for e in frisch().expander]
    wichtig = ["So funktioniert der Vergleich", "⚠️ Annahmen, Grenzen und bekannte Probleme", "📐 Mathematische Formulierung"]
    assert [x for x in labels if x in wichtig] == wichtig and labels[-1] == wichtig[-1]


def test_reiter():
    at = frisch()
    assert [t.label for t in at.tabs] == ["🔎 Prüfer (M) und (C)", "🗂️ 14 kleine Modelle", "📊 Im Mittel", "⚖️ Gleichstände",
                                          "✅ Zweiter Rechenweg"]
