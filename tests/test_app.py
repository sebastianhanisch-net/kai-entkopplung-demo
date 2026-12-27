"""End-to-end Smoke-Test via Streamlits offiziellem AppTest-Framework: laedt app.py mit den
Standardeinstellungen, klickt jeden Preset-Button und faehrt jeden Slider an seine Grenzen und prueft, dass
kein Python-Fehler auftritt - insbesondere `streamlit.errors.StreamlitDuplicateElementId` (mehrere
st.plotly_chart-Aufrufe ohne eindeutiges key= koennen zufaellig identischen Inhalt rendern und kollidieren)
und `StreamlitAPIException` bei Slidern mit berechneten Grenzen (min == max)."""

import os

from streamlit.testing.v1 import AppTest

APP_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
TIMEOUT = int(os.environ.get("APPTEST_TIMEOUT", "300"))  # unter Last (parallele Läufe) reichen 180 s nicht immer; Umgebungsvariable zum Anpassen
AUTOPLAY_MARKER = "\u25b6"  # Auto-Play-Buttons (Animation mit sleep) im Smoke-Test auslassen


def _fresh_app() -> AppTest:
    at = AppTest.from_file(APP_PATH)
    at.run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    return at


def test_app_loads_without_exception():
    _fresh_app()


def test_every_button_click_does_not_raise():
    labels = [b.label for b in _fresh_app().button]
    assert labels, "keine Buttons gefunden"
    for index, label in enumerate(labels):
        if AUTOPLAY_MARKER in label:
            continue
        at = _fresh_app()
        at.button[index].click().run(timeout=TIMEOUT)
        assert not at.exception, (label, [str(e) for e in at.exception])


def test_every_slider_at_its_min_and_max_does_not_raise():
    labels = [s.label for s in _fresh_app().slider]
    assert labels, "keine Slider gefunden"
    for index, label in enumerate(labels):
        for edge in ("min", "max"):
            at = _fresh_app()
            slider = at.slider[index]
            value = slider.min if edge == "min" else slider.max
            if isinstance(slider.value, int):
                value = int(value)
            slider.set_value(value).run(timeout=TIMEOUT)
            assert not at.exception, (label, edge, [str(e) for e in at.exception])


def test_gleiche_vergleichsbauart_zeigt_nur_ein_feld():
    at = _fresh_app()
    assert len([m for m in at.metric if m.label == "Umschlag je Brückenstunde"]) == 2
    at.sidebar.selectbox(key="vergleich").set_value("ATT").run(timeout=TIMEOUT)
    assert not at.exception
    assert len([m for m in at.metric if m.label == "Umschlag je Brückenstunde"]) == 1


def test_jede_auswahl_und_der_stillstandsschalter():
    for key, werte in (("betrieb", ("laden",)), ("variante", ("RAHMEN", "STRADDLE")), ("vergleich", ("RAHMEN",))):
        for wert in werte:
            at = _fresh_app()
            art = at.sidebar.radio if key == "betrieb" else at.sidebar.selectbox
            art(key=key).set_value(wert).run(timeout=TIMEOUT)
            assert not at.exception, (key, wert, [str(e) for e in at.exception])
    at = _fresh_app()
    at.sidebar.toggle(key="stillstand").set_value(True).run(timeout=TIMEOUT)
    at.sidebar.select_slider(key="plaetze").set_value(12).run(timeout=TIMEOUT)
    assert not at.exception


def test_verstellte_annahmen_rechnen_erst_auf_knopfdruck():
    at = _fresh_app()
    at.sidebar.select_slider(key="bloecke").set_value(9).run(timeout=TIMEOUT)
    assert not at.exception
    knopf = [b for b in at.button if b.label == "Kurven für diese Annahmen rechnen"]
    assert len(knopf) == 1
    assert any("nur für die Standardannahmen vorgerechnet" in i.value for i in at.info)
    assert not any("Mindestflotte für 95 % |" in m.value for m in at.markdown)
    knopf[0].click().run(timeout=TIMEOUT)
    assert not at.exception, [str(e) for e in at.exception]
    assert any("Mindestflotte für 95 % |" in m.value for m in at.markdown)


def test_draufsicht_nennt_je_bauart_den_eigenen_beginn():
    at = _fresh_app()
    texte = [c.value for c in at.caption if "Container fertig hat" in c.value]
    assert len(texte) == 1 and texte[0].count(" nach ") == 2 and "gleich schnell abgespielt" in texte[0]
    at.sidebar.selectbox(key="vergleich").set_value(at.sidebar.selectbox(key="variante").value).run(timeout=TIMEOUT)
    texte = [c.value for c in at.caption if "Container fertig hat" in c.value]
    assert len(texte) == 1 and texte[0].count(" nach ") == 1 and "abgespielt" not in texte[0]


def test_igv_ist_den_bauarten_zugeordnet():
    at = _fresh_app()
    namen = at.sidebar.selectbox(key="variante").options
    assert namen == ["ATT / IGV ohne Hub", "ATT mit Rahmen / Lift-IGV", "Straddle Carrier"]
    assert any("**Und IGVs?**" in m.value and "zeigt die Demo nicht" in m.value for m in at.markdown)


def test_kombinationen_nur_beim_laden():
    at = _fresh_app()
    assert not any("Zwei Annahmen zugleich" in m.value for m in at.markdown)
    at.sidebar.radio(key="betrieb").set_value("laden").run(timeout=TIMEOUT)
    assert not at.exception
    assert any("Zwei Annahmen zugleich" in m.value for m in at.markdown)
    assert any("| 9 Blöcke, 8 Plätze | 7 (knapp) | 7 | 4 |" in m.value for m in at.markdown)
    assert any("In 5 von 6 geprüften Kombinationen" in i.value for i in at.info)


def test_adresszeile_setzt_die_regler_und_wird_begrenzt():
    at = AppTest.from_file(APP_PATH)
    for k, v in {"betrieb": "laden", "variante": "RAHMEN", "fz": "99", "p": "12", "still": "1", "seed": "7", "bloecke": "7"}.items():
        at.query_params[k] = v
    at.run(timeout=TIMEOUT)
    assert not at.exception
    assert at.sidebar.radio(key="betrieb").value == "laden"
    assert at.sidebar.selectbox(key="variante").value == "RAHMEN"
    assert at.sidebar.slider(key="fahrzeuge").value == 12                # auf den Bereich begrenzt
    assert at.sidebar.select_slider(key="plaetze").value == 12
    assert at.sidebar.toggle(key="stillstand").value is True
    assert at.sidebar.number_input(key="seed").value == 7
    assert at.sidebar.select_slider(key="bloecke").value == 6            # 7 ist keine Auswahl: Standard


def test_lesehilfe_steht_nur_einmal():
    """Die Lesehilfe (Einleitungssatz und Symboltabelle) kommt aus dem erzeugten Block; im Formelteil steht sie nicht noch einmal."""
    at = _fresh_app()
    formeln = next(e for e in at.expander if e.label == "📐 Mathematische Formulierung")
    assert sum(m.value.count("**Lesehilfe.**") for m in at.markdown) == 1
    assert sum(m.value.count("| Symbol | Bedeutung |") for m in formeln.markdown) == 1
