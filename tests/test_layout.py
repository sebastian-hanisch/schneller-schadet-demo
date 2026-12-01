"""Layout (DEMO-PLAYBOOK §2): fester Kopf, Schnellstart oben in der Seitenleiste, aktives Preset hervorgehoben.

Die Hervorhebung ist zustandslos (`aktives_preset` vergleicht die wirksamen Felder mit jedem Preset). Viele Regler sind je nach
Anlage ausgeblendet; für sie wird zuerst ein Preset geladen, in dem sie sichtbar sind."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ssn_constants as C
import ssn_evaluation as E
import ssn_presets as P

APP = str(Path(__file__).resolve().parent.parent / "app.py")
REGLER_ARTEN = ("slider", "number_input", "select_slider", "selectbox", "radio", "toggle", "checkbox", "text_input")
# Preset, in dem der Regler sichtbar ist
SICHTBAR_IN = {"zua2_radio": "Zwei Kräne: Zahl gehört zum Kran", "voll_radio": "Voll: frühere Ankunft, späterer Abgang",
               "gruppe_select": "Kürzere Schlange wählt anders"}


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    return at


def _typen(at) -> dict:
    """Button-Typ je Preset-Name (die Preset-Buttons der Seitenleiste)."""
    return {b.label: b.proto.type for b in at.sidebar.button if b.label in C.PRESETS}


def _regler(at, key):
    for art in REGLER_ARTEN:
        try:
            return getattr(at.sidebar, art)(key=key)
        except KeyError:
            continue
    raise AssertionError(f"Regler {key} steht nicht in der Seitenleiste")


def _anderer_wert(regler, spec):
    if spec.options:
        optionen = [o for o in spec.options if o != regler.value]
        if spec is P.SETTING_SPECS["gruppe_select"]:
            optionen = [o for o in ("kai2", "block") if o != regler.value]
        return optionen[0]
    return spec.hi if regler.value != spec.hi else spec.lo


def test_presets_stehen_in_der_seitenleiste_und_nicht_im_hauptbereich():
    at = _app()
    assert [b.label for b in at.sidebar.button][: len(C.PRESETS)] == list(C.PRESETS)  # die ersten Buttons der Seitenleiste
    assert not [b for b in at.main.button if b.label in C.PRESETS]


def test_titel_steht_im_festen_kopf():
    at = _app()
    assert "st-key-kopf" in " ".join(h.proto.body for h in at.get("html"))  # das Stylesheet setzt an der Klasse des Containers an
    assert at.title[0].value.endswith("Schadet „schneller“ nie?")


def test_beim_start_ist_genau_das_standard_preset_hervorgehoben():
    typen = _typen(_app())
    assert [name for name, typ in typen.items() if typ == "primary"] == [next(iter(C.PRESETS))]


def test_jedes_preset_ist_nach_dem_klick_hervorgehoben_und_bleibt_es():
    at = _app()
    for name in list(C.PRESETS)[1:] + list(C.PRESETS)[:1]:
        at.sidebar.button(key=f"preset_{name}").click().run()
        assert not at.exception, name
        assert [n for n, typ in _typen(at).items() if typ == "primary"] == [name]
        at.run()
        assert [n for n, typ in _typen(at).items() if typ == "primary"] == [name]


def test_jeder_regler_der_seitenleiste_steht_in_setting_specs():
    at = _app()
    schluessel = set()
    for name in C.PRESETS:
        at.sidebar.button(key=f"preset_{name}").click().run()
        schluessel |= {w.key for art in REGLER_ARTEN for w in getattr(at.sidebar, art) if w.key}
    assert schluessel == set(P.SETTING_SPECS), "jeder Regler muss in SETTING_SPECS stehen und in einem Preset sichtbar sein"


@pytest.mark.parametrize("state_key", list(P.SETTING_SPECS))
def test_jede_aenderung_eines_reglers_hebt_die_hervorhebung_auf(state_key):
    at = _app()
    name = SICHTBAR_IN.get(state_key, next(iter(C.PRESETS)))
    at.sidebar.button(key=f"preset_{name}").click().run()
    regler = _regler(at, state_key)
    regler.set_value(_anderer_wert(regler, P.SETTING_SPECS[state_key])).run()
    assert not at.exception
    markiert = [n for n, typ in _typen(at).items() if typ == "primary"]
    assert name not in markiert
    # Ergibt die Änderung genau ein anderes Preset (nur die Zuordnung unterscheidet die ersten beiden), ist dieses markiert, sonst keines.
    jetzt = E.Einstellung(**{P.FELD[k]: (at.session_state[k] if k in at.session_state else at.session_state[P.KEPT[k]])
                             for k in P.SETTING_SPECS if k in at.session_state or P.KEPT.get(k) in at.session_state})
    passend = [n for n, p in C.PRESETS.items()
               if P.wirksame_felder(E.Einstellung(**p)) == P.wirksame_felder(jetzt)
               and all(getattr(jetzt, f) == p[f] for f in P.wirksame_felder(jetzt))]
    assert markiert == passend
    # erneutes Anklicken markiert wieder
    at.sidebar.button(key=f"preset_{name}").click().run()
    assert _typen(at)[name] == "primary"


def test_die_ersten_zwei_presets_unterscheiden_sich_nur_in_der_zuordnung():
    at = _app()
    at.sidebar.radio(key="zua1_radio").set_value("bedienung").run()
    assert [n for n, typ in _typen(at).items() if typ == "primary"] == [list(C.PRESETS)[1]]
