"""Permalink (Begrenzen und Einrasten), Presets und Zufalls-Seed-Button.

Viele Regler gelten nur für einzelne Anlagen und sind sonst ausgeblendet (`KEPT`): Ein Wert, den ein nicht gezeichneter Regler im
Session State hätte, geht verloren oder wird falsch angezeigt. Permalink und Presets legen ihn deshalb nur in `KEPT` ab; `seed_widget`
holt ihn unmittelbar vor dem Zeichnen zurück.
"""

import random
from dataclasses import dataclass

import streamlit as st

import ssn_constants as C
from ssn_evaluation import Einstellung, gruppe_wirkt, normalisiere


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: object = None
    hi: object = None
    options: tuple = ()          # feste Auswahl: andere Werte werden verworfen
    schritt: int | None = None   # Zahlen rasten auf lo + k * schritt ein


def _auswahl(url_param, optionen, default):
    optionen = tuple(optionen)
    return SettingSpec(url_param, str, default, optionen[0], optionen[-1], optionen)


SETTING_SPECS = {
    "anlage_select": _auswahl("anlage", C.ANLAGEN, "A1"),
    "zua1_radio": _auswahl("zuA1", C.ANLAGEN["A1"].zuordnungen, "auftrag"),
    "zua2_radio": _auswahl("zuA2", C.ANLAGEN["A2"].zuordnungen, "auftrag"),
    "voll_radio": _auswahl("voll", C.VERHALTEN_NAMEN, "abweisen"),
    "ziel_radio": _auswahl("ziel", C.ZIEL_NAMEN, "bedienung"),
    "umfang_radio": _auswahl("umfang", C.UMFANG_NAMEN, "eine"),
    "gruppe_select": _auswahl("gruppe", C.ALLE_GRUPPENCODES, "eil"),
    "faktor_slider": SettingSpec("faktor", int, C.DEFAULT_FAKTOR, C.FAKTOR_MIN, C.FAKTOR_MAX, schritt=C.FAKTOR_SCHRITT),
    "nummer_slider": SettingSpec("nummer", int, C.DEFAULT_NUMMER, C.NUMMER_MIN, C.NUMMER_MAX),
    "n_slider": SettingSpec("n", int, C.DEFAULT_N, C.N_MIN, C.N_MAX, schritt=C.N_SCHRITT),
    "seed_input": SettingSpec("seed", int, C.DEFAULT_SEED, C.SEED_MIN, C.SEED_MAX),
}
PRESET_KEYS = {"anlage": "anlage_select", "zu_a1": "zua1_radio", "zu_a2": "zua2_radio", "voll": "voll_radio", "ziel": "ziel_radio",
               "umfang": "umfang_radio", "gruppe": "gruppe_select", "faktor": "faktor_slider", "nummer": "nummer_slider",
               "n": "n_slider", "seed": "seed_input"}
FELD = {state_key: feld for feld, state_key in PRESET_KEYS.items()}
# Regler, die je nach Anlage oder Umfang ausgeblendet sind
KEPT = {k: f"_kept_{k}" for k in ("zua1_radio", "zua2_radio", "voll_radio", "ziel_radio", "gruppe_select", "faktor_slider",
                                  "nummer_slider")}


def init_session_state_defaults():
    """Standardwerte nur für Regler, die in jedem Lauf gezeichnet werden."""
    for state_key, spec in SETTING_SPECS.items():
        if state_key not in KEPT and state_key not in st.session_state:
            st.session_state[state_key] = spec.default


def seed_widget(state_key, gueltig=None):
    """Vor dem Zeichnen eines ausblendbaren Reglers: fehlt sein Zustand, kommt der zuletzt gewählte (oder der Standard-)Wert. Mit
    `gueltig` (wählbare Werte in diesem Zusammenhang) wird ein unpassender Wert durch den ersten gültigen ersetzt."""
    if state_key not in st.session_state:
        st.session_state[state_key] = st.session_state.get(KEPT[state_key], SETTING_SPECS[state_key].default)
    if gueltig is not None and st.session_state[state_key] not in gueltig:
        st.session_state[state_key] = next(iter(gueltig))


def merke(state_key):
    """Nach dem Zeichnen: den Wert behalten, damit er das Ausblenden überlebt."""
    st.session_state[KEPT[state_key]] = st.session_state[state_key]


def wert(state_key):
    """Der geltende Wert eines Reglers, auch wenn er gerade ausgeblendet ist."""
    spec = SETTING_SPECS[state_key]
    if state_key in st.session_state:
        return st.session_state[state_key]
    if state_key in KEPT:
        return st.session_state.get(KEPT[state_key], spec.default)
    return spec.default


def bounds(state_key):
    spec = SETTING_SPECS[state_key]
    return spec.lo, spec.hi


def lies_wert(spec: SettingSpec, text: str):
    """Ein Wert aus der Adresszeile: begrenzt bzw. eingerastet, oder None, wenn er unbrauchbar ist."""
    try:
        value = spec.caster(text)
    except (ValueError, TypeError, OverflowError):
        return None
    if spec.options:
        return value if value in spec.options else None
    value = min(spec.hi, max(spec.lo, value))
    if spec.schritt:
        value = spec.lo + round((value - spec.lo) / spec.schritt) * spec.schritt
    return value


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for state_key, spec in SETTING_SPECS.items():
        if spec.url_param in qp:
            value = lies_wert(spec, qp[spec.url_param])
            if value is not None:
                st.session_state[KEPT.get(state_key, state_key)] = value
    st.session_state["permalink_loaded"] = True


def sync_query_params(values):
    """`values`: {state_key: aktueller Wert}; die Adresszeile spiegelt die Konfiguration."""
    try:
        for state_key, value in values.items():
            st.query_params[SETTING_SPECS[state_key].url_param] = str(value)
    except Exception:
        pass


def apply_preset(name):
    for key, state_key in PRESET_KEYS.items():
        if state_key in KEPT:
            st.session_state[KEPT[state_key]] = C.PRESETS[name][key]
            st.session_state.pop(state_key, None)          # der Regler nimmt den Wert aus KEPT, sobald er gezeichnet wird
        else:
            st.session_state[state_key] = C.PRESETS[name][key]


def wirksame_felder(e: Einstellung) -> tuple:
    """Die Felder, die bei dieser Einstellung eine Wirkung haben (die übrigen Regler sind ausgeblendet)."""
    felder = ["anlage", "umfang", "n", "seed"]
    felder += {"A1": ["zu_a1"], "A2": ["zu_a2"], "A5": ["voll"]}.get(e.anlage, [])
    if C.ANLAGEN[e.anlage].ankunft_waehlbar:
        felder.append("ziel")
    if e.umfang != "alle":
        felder.append("faktor")
    if e.umfang == "eine":
        felder.append("nummer")
    ziel = e.ziel if C.ANLAGEN[e.anlage].ankunft_waehlbar else "bedienung"
    if gruppe_wirkt(e.anlage, e.regel, ziel, e.umfang):
        felder.append("gruppe")
    return tuple(felder)


def aktives_preset():
    """Name des Presets, dessen wirksame Werte GENAU den aktuellen Einstellungen entsprechen, sonst None.

    Normalisiert, weil die Seitenleiste die Hervorhebung zeichnet, bevor ein unpassender Wert (etwa eine Gruppe nach einem Wechsel
    der Zuordnung) weiter unten ersetzt wird."""
    jetzt = normalisiere(Einstellung(**{FELD[k]: wert(k) for k in SETTING_SPECS}))
    for name, preset in C.PRESETS.items():
        p = Einstellung(**preset)
        felder = wirksame_felder(p)
        if wirksame_felder(jetzt) == felder and all(getattr(jetzt, f) == getattr(p, f) for f in felder):
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben (`type="primary"`)."""
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden:")
    aktiv = aktives_preset()
    for name in C.PRESETS:
        st.button(
            name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
            type="primary" if aktiv == name else "secondary",
        )


def randomize_seed():
    st.session_state["seed_input"] = random.randint(C.SEED_MIN, C.SEED_MAX)
