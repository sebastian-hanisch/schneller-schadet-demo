"""Presets: Vollständigkeit, gültige Werte, Standard-Preset = Standardeinstellung, Kopplungen und Permalink-Werte."""

import pytest

import ssn_constants as C
import ssn_evaluation as E
import ssn_presets as P


def test_every_preset_has_help_and_all_keys():
    assert set(C.PRESETS) == set(C.PRESET_HELP) and len(C.PRESETS) == 7
    for name, preset in C.PRESETS.items():
        assert set(preset) == set(P.PRESET_KEYS), name
        assert C.PRESET_HELP[name]


def test_preset_values_are_inside_the_slider_bounds():
    for name, preset in C.PRESETS.items():
        for key, state_key in P.PRESET_KEYS.items():
            spec = P.SETTING_SPECS[state_key]
            if spec.options:
                assert preset[key] in spec.options, (name, key)
            else:
                assert spec.lo <= preset[key] <= spec.hi, (name, key)
                if spec.schritt:
                    assert (preset[key] - spec.lo) % spec.schritt == 0, (name, key)


def test_presets_sind_schon_normalisiert():
    for name, preset in C.PRESETS.items():
        e = E.Einstellung(**preset)
        assert E.normalisiere(e) == e, name


def test_default_preset_equals_the_default_settings():
    erstes = next(iter(C.PRESETS.values()))
    assert E.Einstellung(**erstes) == E.Einstellung()
    for key, state_key in P.PRESET_KEYS.items():
        assert erstes[key] == P.SETTING_SPECS[state_key].default, key


def test_setting_specs_cover_every_preset_key():
    assert set(P.PRESET_KEYS.values()) == set(P.SETTING_SPECS)
    assert set(P.KEPT) < set(P.SETTING_SPECS)


def test_die_kopplungen_der_presets():
    namen = list(C.PRESETS)
    eins, zwei, drei, vier = (C.PRESETS[n] for n in namen[:4])
    assert {k for k in eins if eins[k] != zwei[k]} == {"zu_a1"}
    assert drei["seed"] == vier["seed"]
    assert all(p["n"] == 150 for p in C.PRESETS.values())


@pytest.mark.parametrize("text,erwartet", [("30", 30), ("32", 30), ("33", 35), ("1000", 95), ("-5", 30), ("x", None), ("3.5", None)])
def test_permalink_zahlen_werden_begrenzt_und_eingerastet(text, erwartet):
    assert P.lies_wert(P.SETTING_SPECS["faktor_slider"], text) == erwartet


@pytest.mark.parametrize("key,text,erwartet", [("anlage_select", "A3", "A3"), ("anlage_select", "A9", None),
                                               ("n_slider", "157", 160), ("n_slider", "0", 50), ("seed_input", "123456", 9999),
                                               ("zua1_radio", "kran", None), ("zua2_radio", "kran", "kran")])
def test_permalink_auswahl(key, text, erwartet):
    assert P.lies_wert(P.SETTING_SPECS[key], text) == erwartet


def test_wirksame_felder_je_preset():
    felder = {n: P.wirksame_felder(E.Einstellung(**p)) for n, p in C.PRESETS.items()}
    assert felder["Ein Auftrag kürzer, ein Abgang später"] == ("anlage", "umfang", "n", "seed", "zu_a1", "ziel", "faktor", "nummer")
    assert felder["Kürzere Schlange wählt anders"] == ("anlage", "umfang", "n", "seed", "faktor", "nummer", "gruppe")
    assert felder["Das Gate blockiert, und trotzdem nie"] == ("anlage", "umfang", "n", "seed")
