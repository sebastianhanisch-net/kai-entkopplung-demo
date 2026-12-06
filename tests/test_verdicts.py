"""Verdikte als reine Funktionen an handgesetzten Werten: Art, Zahlen im Text, Zweige."""

import types

import kai_evaluation as ev

NAMEN = {"ATT": "ATT", "STRADDLE": "Straddle", "RAHMEN": "Rahmen"}


def _lauf(umschlag, g=40.0, verklemmt=False):
    return types.SimpleNamespace(umschlag=umschlag, g=g, verklemmt=verklemmt, anteil=None if umschlag is None else 100 * umschlag / g)


def test_einzellauf_nennt_vorsprung_und_dass_ein_lauf_kein_mittel_ist():
    art, text = ev.verdict_einzel("ATT", _lauf(30.0), "Straddle", _lauf(39.2))
    assert art == "info" and "Straddle 9,2 Container je Brückenstunde mehr als ATT" in text and "Ein Lauf ist kein Mittel" in text
    assert "ATT 9,2 Container je Brückenstunde mehr als Straddle" in ev.verdict_einzel("ATT", _lauf(39.2), "Straddle", _lauf(30.0))[1]
    assert "gleichauf" in ev.verdict_einzel("ATT", _lauf(30.0), "Straddle", _lauf(30.04))[1]
    assert "75,0 %" in ev.verdict_einzel("ATT", _lauf(30.0))[1]


def test_einzellauf_meldet_verklemmen():
    assert ev.verdict_einzel("ATT", _lauf(None, verklemmt=True))[0] == "error"
    assert ev.verdict_einzel("ATT", _lauf(30.0), "Straddle", _lauf(None, verklemmt=True))[0] == "error"


def _kurve(werte, se=0.1, g=40.0):
    return {fz: {"u": u, "se": se, "g": g, "anteil": 100 * u / g} for fz, u in werte.items()}


def test_flotte_nennt_zahlen_und_art():
    art, text = ev.verdict_flotte({"ATT": _kurve({2: 30.0, 3: 39.0}), "STRADDLE": _kurve({2: 39.0, 3: 40.0})}, 95, "loeschen", NAMEN)
    assert art == "success" and "ATT: 3 Fahrzeuge" in text and "Straddle: 2 Fahrzeuge" in text and "knapp" not in text
    art, text = ev.verdict_flotte({"ATT": _kurve({2: 30.0, 3: 38.1})}, 95, "loeschen", NAMEN)
    assert art == "info" and "3 Fahrzeuge (knapp an der Schwelle)" in text and "„Knapp“ heißt" in text
    art, text = ev.verdict_flotte({"ATT": _kurve({2: 28.0, 12: 29.0})}, 95, "laden", NAMEN)
    assert art == "warning" and "mit bis zu 12 Fahrzeugen nicht erreicht (höchster Mittelwert 72,5 %)" in text and "beim Laden" in text


def test_warten_nennt_den_groessten_teil():
    werte = {"ATT": {"teile": {"anfahrt": 20.0, "warten_kran": 200.0, "block": 50.0, "rueckfahrt": 30.0, "bruecke": 100.0},
                     "durchlauf": 400.0, "warten": 0.28}}
    art, text = ev.verdict_warten(werte, "laden", NAMEN)
    assert art == "info" and "„Warten auf den Stapelkran“ (200 von 400 s)" in text and "warten 28 %" in text


def test_tiefe_unterscheidet_wirkung_und_keine():
    art, text = ev.verdict_tiefe({"ATT": {4: 28.8, 12: 36.4}, "STRADDLE": {4: 28.9, 12: 37.3}}, NAMEN)
    assert art == "success" and "ATT +7,6" in text and "Straddle +8,4" in text and "Von 4 auf 12 Plätze" in text
    art, text = ev.verdict_tiefe({"ATT": {4: 30.0, 12: 30.2}, "STRADDLE": {4: 39.2, 12: 39.1}}, NAMEN)
    assert art == "info" and "ATT +0,2" in text and "Straddle −0,1" in text and "Bruchteile" in text


def test_empfindlich_zeigt_die_spanne():
    art, text = ev.verdict_empfindlich({"ATT": (8, 6, None), "STRADDLE": (3, 3, 3)}, NAMEN, 95)
    assert art == "warning" and "ATT im Standard 8, je nach Annahme 6 bis über 12" in text and "Straddle im Standard 3, je nach Annahme 3" in text
    assert "hier nur angenommen" in text and "niemand" not in text
    art, text = ev.verdict_empfindlich({"ATT": (8, 8, 8)}, NAMEN, 95)
    assert art == "success" and "Keine der geprüften Abweichungen" in text


def test_flotte_nennt_knapp_auch_wenn_die_schwelle_nicht_erreicht_ist():
    k = _kurve({2: 30.0, 12: 37.9})
    k[12]["se"] = 0.2
    text = ev.verdict_flotte({"ATT": k}, 95, "laden", NAMEN)[1]
    assert "höchster Mittelwert 94,8 %, knapp an der Schwelle" in text and "sie doch erreichen" in text


def test_kombi_zaehlt_die_kombinationen_und_die_tabelle_nennt_die_flotten():
    sterne = {(9, 6): {"ATT": (None, False), "STRADDLE": (None, False)}, (9, 8): {"ATT": (7, True), "STRADDLE": (None, False)}}
    art, text = ev.verdict_kombi(sterne, 95)
    assert art == "info" and "In 1 von 2 geprüften Kombinationen" in text and "95 %" in text and "„Knapp“ heißt" in text
    tabelle = ev.kombi_tabelle(sterne, NAMEN).split("\n")
    assert tabelle[0] == "| Blöcke, Plätze je Brücke | ATT | Straddle |" and tabelle[1] == "|---|---|---|"
    assert tabelle[2] == "| 9 Blöcke, 6 Plätze | über 12 | über 12 |" and tabelle[3] == "| 9 Blöcke, 8 Plätze | 7 (knapp) | über 12 |"


def test_empfindlich_behauptet_keine_robustheit_wenn_die_schwelle_nie_erreicht_wird():
    art, text = ev.verdict_empfindlich({"ATT": (None, None, None), "STRADDLE": (None, None, None)}, NAMEN, 95)
    assert art == "info" and "weder im Standard noch mit einer der geprüften Einzelabweichungen" in text and "Keine der geprüften" not in text
    art, text = ev.verdict_empfindlich({"ATT": (None, 12, None), "STRADDLE": (None, None, None)}, NAMEN, 95)
    assert art == "warning"
