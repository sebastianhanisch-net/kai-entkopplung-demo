"""Permalink (begrenzen), Presets (Schnellstart in der Seitenleiste) und Zufalls-Seed-Knopf."""

import random
from dataclasses import dataclass

import streamlit as st

import kai_constants as C


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: float | None = None
    hi: float | None = None
    optionen: tuple | None = None


def _ja(text) -> bool:
    return str(text).lower() in ("1", "true", "ja")


SETTING_SPECS = {
    "betrieb": SettingSpec("betrieb", str, "loeschen", optionen=C.BETRIEBE),
    "variante": SettingSpec("variante", str, "ATT", optionen=C.VARIANTEN),
    "vergleich": SettingSpec("vergleich", str, "STRADDLE", optionen=C.VARIANTEN),
    "fahrzeuge": SettingSpec("fz", int, C.DEFAULT_FZ, C.FZ_MIN, C.FZ_MAX),
    "plaetze": SettingSpec("p", int, C.DEFAULT_PLAETZE, optionen=C.PLAETZE),
    "stillstand": SettingSpec("still", _ja, False),
    "schwelle": SettingSpec("schwelle", int, C.DEFAULT_SCHWELLE, C.SCHWELLE_MIN, C.SCHWELLE_MAX),
    "bloecke": SettingSpec("bloecke", int, C.DEFAULT_BLOECKE, optionen=C.BLOECKE),
    "plaetze_block": SettingSpec("z", int, C.DEFAULT_UEBERGABEPLAETZE, C.UEBERGABEPLAETZE_MIN, C.UEBERGABEPLAETZE_MAX),
    "aufsetzen_s": SettingSpec("auf", int, C.DEFAULT_AUFSETZEN, C.AUFSETZEN_MIN, C.AUFSETZEN_MAX),
    "behinderung": SettingSpec("beh", float, C.DEFAULT_BEHINDERUNG, C.BEHINDERUNG_MIN, C.BEHINDERUNG_MAX),
    "seed": SettingSpec("seed", int, C.DEFAULT_SEED, 0, C.SEED_MAX),
}


def bounds(key):
    spec = SETTING_SPECS[key]
    return spec.lo, spec.hi


def begrenzt(key, wert):
    """Wert auf den zulässigen Bereich bringen; None, wenn er nicht zu retten ist."""
    spec = SETTING_SPECS[key]
    if spec.optionen is not None:
        return wert if wert in spec.optionen else None
    if spec.lo is not None:
        if wert != wert:                                    # NaN aus der Adresszeile
            return None
        wert = min(spec.hi, max(spec.lo, wert))
    if key == "aufsetzen_s":                                # Reglerschritte einhalten
        wert = int(round(wert / C.AUFSETZEN_SCHRITT)) * C.AUFSETZEN_SCHRITT
    if key == "behinderung":
        wert = round(wert, 1)
    return wert


def init_session_state_defaults():
    for key, spec in SETTING_SPECS.items():
        if key not in st.session_state:
            st.session_state[key] = spec.default


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen, auf die Reglergrenzen begrenzt."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for key, spec in SETTING_SPECS.items():
        if spec.url_param not in qp:
            continue
        try:
            wert = begrenzt(key, spec.caster(qp[spec.url_param]))
        except (ValueError, TypeError, OverflowError):
            continue
        if wert is not None:
            st.session_state[key] = wert
    st.session_state["permalink_loaded"] = True


def sync_query_params(values):
    """`values`: {Schlüssel: aktueller Wert}; die Adresszeile spiegelt die Konfiguration."""
    try:
        for key, value in values.items():
            st.query_params[SETTING_SPECS[key].url_param] = ("1" if value else "0") if isinstance(value, bool) else str(value)
    except Exception:
        pass


def preset_werte(name) -> dict:
    """Alle Regler eines Presets; was es nicht nennt, steht auf Standard (der Zufalls-Seed eingeschlossen)."""
    return {key: C.PRESETS[name].get(key, spec.default) for key, spec in SETTING_SPECS.items()}


def apply_preset(name):
    for key, wert in preset_werte(name).items():
        st.session_state[key] = wert


def aktives_preset():
    """Name des Presets, dessen Werte genau den aktuellen Einstellungen entsprechen, sonst None."""
    for name in C.PRESETS:
        if all(st.session_state.get(key, SETTING_SPECS[key].default) == wert for key, wert in preset_werte(name).items()):
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben."""
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden:")
    aktiv = aktives_preset()
    for name in C.PRESETS:
        st.button(name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
                  type="primary" if aktiv == name else "secondary")


def randomize_seed():
    st.session_state["seed"] = random.randint(0, C.SEED_MAX)
