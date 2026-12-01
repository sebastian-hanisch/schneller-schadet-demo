"""Ausblendbare Regler (KEPT): Permalink und Preset legen ihren Wert nur in KEPT ab, nie im Zustand des Reglers - sonst zeigt der
Regler später den Mindestwert, während die App mit dem gesetzten Wert rechnet (nur im echten Browser sichtbar, AppTest sieht es
nicht; der Zustand ist hier die prüfbare Invariante)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ssn_constants as C
import ssn_presets as P

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _load():
    import streamlit as st

    import ssn_presets as P
    P.load_permalink_settings()
    st.session_state["stale"] = sorted(k for k in P.KEPT if k in st.session_state)
    st.session_state["kept"] = sorted(v for v in P.KEPT.values() if v in st.session_state)


def _preset(name):
    import streamlit as st

    import ssn_presets as P
    P.apply_preset(name)
    st.session_state["stale"] = sorted(k for k in P.KEPT if k in st.session_state)
    st.session_state["kept"] = sorted(v for v in P.KEPT.values() if v in st.session_state)
    for key in P.KEPT:
        P.seed_widget(key)
    st.session_state["seeded"] = [st.session_state[k] == st.session_state[v] for k, v in P.KEPT.items()]


def test_permalink_writes_only_kept_for_hidden_widgets():
    at = AppTest.from_function(_load)
    for state_key, spec in P.SETTING_SPECS.items():
        if state_key in P.KEPT:
            at.query_params[spec.url_param] = str(spec.default)
    at.run()
    assert not at.exception
    assert at.session_state["stale"] == []
    assert at.session_state["kept"] == sorted(P.KEPT.values())


@pytest.mark.parametrize("name", list(C.PRESETS))
def test_preset_writes_only_kept_for_hidden_widgets_and_seed_widget_restores_them(name):
    at = AppTest.from_function(_preset, args=(name,))
    at.run()
    assert not at.exception
    assert at.session_state["stale"] == []
    assert at.session_state["kept"] == sorted(P.KEPT.values())
    assert all(at.session_state["seeded"])


def _ungueltig():
    import streamlit as st

    import ssn_presets as P
    st.session_state[P.KEPT["gruppe_select"]] = "eil"
    P.seed_widget("gruppe_select", {"kai1": "", "kai2": ""})
    st.session_state["ergebnis"] = st.session_state["gruppe_select"]


def test_unpassende_gruppe_wird_vor_dem_zeichnen_ersetzt():
    at = AppTest.from_function(_ungueltig)
    at.run()
    assert at.session_state["ergebnis"] == "kai1"


def test_ausgeblendete_werte_ueberleben_den_wechsel_der_anlage():
    """Faktor und Gruppe bleiben, wenn der Umfang sie ausblendet und wieder einblendet."""
    at = AppTest.from_file(APP, default_timeout=180)
    at.run()
    at.sidebar.slider(key="faktor_slider").set_value(55).run()
    at.sidebar.radio(key="umfang_radio").set_value("alle").run()
    assert not at.exception and "faktor_slider" not in [s.key for s in at.sidebar.slider]
    at.sidebar.radio(key="umfang_radio").set_value("eine").run()
    assert at.sidebar.slider(key="faktor_slider").value == 55
    at.sidebar.selectbox(key="anlage_select").set_value("A3").run()
    at.sidebar.selectbox(key="gruppe_select").set_value("block").run()
    at.sidebar.selectbox(key="anlage_select").set_value("A1").run()
    at.sidebar.selectbox(key="anlage_select").set_value("A3").run()
    assert not at.exception and at.sidebar.selectbox(key="gruppe_select").value == "block"
    assert at.sidebar.slider(key="faktor_slider").value == 55
