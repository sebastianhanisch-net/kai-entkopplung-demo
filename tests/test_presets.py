"""Presets: Namen und Hilfetexte vollständig, Werte innerhalb der Reglergrenzen, das erste Preset ist die Startansicht."""

import kai_constants as C
import kai_presets as P


def test_every_preset_has_help():
    assert set(C.PRESETS) == set(C.PRESET_HELP)
    assert all(C.PRESET_HELP.values())


def test_preset_values_are_valid():
    for name, preset in C.PRESETS.items():
        assert set(preset) <= set(P.SETTING_SPECS), name
        for key, wert in preset.items():
            assert P.begrenzt(key, wert) == wert, (name, key)


def test_default_preset_equals_the_default_settings():
    erstes = next(iter(C.PRESETS))
    assert P.preset_werte(erstes) == {key: spec.default for key, spec in P.SETTING_SPECS.items()}


def test_presets_are_all_different():
    werte = [tuple(sorted(P.preset_werte(name).items())) for name in C.PRESETS]
    assert len(set(werte)) == len(werte)
