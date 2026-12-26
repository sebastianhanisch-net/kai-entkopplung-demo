"""Zahlen aus README und Preset-Hilfen gegen die vorgerechneten Werte (100 Zufalls-Seeds 4000 bis 4099); tests/test_precomputed.py rechnet
Stichproben daraus neu. Zahlen sind auf eine Stelle gerundet, wie sie in der README stehen."""

import pytest

import kai_constants as C
import kai_evaluation as ev

FZ = (2, 3, 4, 5, 6, 7, 8, 10, 12)


def _u(daten, betrieb, variante, plaetze, still=False):
    k = ev.kurve(daten, betrieb, variante, plaetze, still)
    return {fz: w["u"] for fz, w in k.items()}


def _zeile(daten, betrieb, variante, plaetze):
    u = _u(daten, betrieb, variante, plaetze)
    return [round(u[f], 1) for f in FZ]


def test_brueckengrenze(vorgerechnet):
    assert round(ev.kurve(vorgerechnet, "loeschen", "ATT", 4, False)[2]["g"], 2) == 40.04
    assert round(ev.kurve(vorgerechnet, "loeschen", "ATT", 4, True)[2]["g"], 2) == 38.64


@pytest.mark.parametrize("betrieb,variante,plaetze,werte", [
    ("loeschen", "ATT", 4, [24.8, 30.1, 33.4, 35.5, 36.9, 37.9, 38.6, 39.5, 39.9]),
    ("loeschen", "RAHMEN", 4, [35.6, 38.2, 39.2, 39.6, 39.9, 40.0, 40.0, 40.0, 40.0]),
    ("loeschen", "STRADDLE", 4, [37.7, 39.2, 39.7, 39.9, 40.0, 40.0, 40.0, 40.0, 40.0]),
    ("laden", "ATT", 4, [21.9, 26.3, 28.8, 28.8, 28.8, 28.8, 28.8, 28.8, 28.8]),
    ("laden", "RAHMEN", 4, [21.7, 26.5, 29.4, 29.4, 29.4, 29.4, 29.4, 29.4, 29.4]),
    ("laden", "STRADDLE", 4, [23.6, 28.7, 28.9, 28.9, 28.9, 28.9, 28.9, 28.9, 28.9]),
    ("laden", "ATT", 12, [21.9, 26.3, 28.8, 30.7, 32.0, 33.2, 34.0, 35.4, 36.4]),
    ("laden", "RAHMEN", 12, [21.7, 26.5, 29.4, 31.3, 32.8, 34.0, 34.9, 36.3, 37.4]),
    ("laden", "STRADDLE", 12, [23.6, 30.1, 34.1, 36.5, 37.2, 37.3, 37.3, 37.3, 37.3]),
])
def test_umschlagtabelle(vorgerechnet, betrieb, variante, plaetze, werte):
    assert _zeile(vorgerechnet, betrieb, variante, plaetze) == werte


def test_standardfehler_bleiben_klein(vorgerechnet):
    se = max(w["se"] for k in vorgerechnet["grund"].values() for w in k.values())
    assert se <= 0.11, se                                            # README: Standardfehler höchstens 0,11 Container je Brückenstunde


def test_preset_hilfen(vorgerechnet):
    g = ev.kurve(vorgerechnet, "loeschen", "ATT", 4, False)[3]["g"]
    assert round(100 * _u(vorgerechnet, "loeschen", "STRADDLE", 4)[3] / g) == 98
    assert round(100 * _u(vorgerechnet, "loeschen", "ATT", 4)[3] / g) == 75
    sechs = [_u(vorgerechnet, "laden", v, 4)[6] for v in C.VARIANTEN]
    assert (round(min(sechs), 1), round(max(sechs), 1)) == (28.8, 29.4)


def test_mindestflotten_bei_95_prozent(vorgerechnet):
    def stern(betrieb, variante, plaetze, still):
        return ev.stern_aus_kurve(ev.kurve(vorgerechnet, betrieb, variante, plaetze, still), 95)

    assert [stern("loeschen", v, 4, False) for v in ("ATT", "RAHMEN", "STRADDLE")] == [(8, True), (3, True), (3, False)]
    assert [stern("loeschen", v, p, True)[0] for p in C.PLAETZE for v in ("ATT", "RAHMEN", "STRADDLE")] == [7, 3, 2] * 4
    for p in C.PLAETZE:
        for still in (False, True):
            assert [stern("laden", v, p, still)[0] for v in C.VARIANTEN] == [None, None, None], (p, still)


def test_straddle_und_rahmen_mit_wenigen_fahrzeugen_wie_att_mit_sieben(vorgerechnet):
    assert round(_u(vorgerechnet, "loeschen", "STRADDLE", 4)[2], 1) == 37.7
    assert round(_u(vorgerechnet, "loeschen", "RAHMEN", 4)[3], 1) == 38.2
    assert round(_u(vorgerechnet, "loeschen", "ATT", 4)[7], 1) == 37.9


def test_laden_mit_vier_plaetzen_ab_vier_fahrzeugen_kein_zuwachs(vorgerechnet):
    for v in C.VARIANTEN:
        u = _u(vorgerechnet, "laden", v, 4)
        assert max(abs(u[f] - u[4]) for f in range(5, 13)) <= 0.04, v   # README: höchstens 0,04 Container je Brückenstunde
        k = ev.kurve(vorgerechnet, "laden", v, 4, False)
        assert all(round(k[f]["n_quer"], 2) == 4.0 for f in range(4, 13)), v   # README: höchstens 4 Container je Brücke bestellt
        assert all(10.6 <= round(k[f]["g"] - u[f], 1) <= 11.2 for f in range(4, 13)), v   # README: 10,6 bis 11,2 unter G


# ------------------------------------------------------------------ Wirkung und Nichtwirkung von Reglern (Hilfetexte)

def _groesster_abstand(a, b):
    return max(abs(a[f]["u"] - b[f]["u"]) for f in C.FLOTTEN)


def _annahme(daten, name, betrieb, variante):
    return ev.kurve_aus(daten["annahmen"][ev.annahme_schluessel(name, betrieb, variante)])


def test_plaetze_je_bruecke_beim_loeschen_nur_beim_straddle(vorgerechnet):
    for still in (False, True):
        basis = {v: ev.kurve(vorgerechnet, "loeschen", v, 4, still) for v in C.VARIANTEN}
        for v in ("ATT", "RAHMEN"):
            assert max(_groesster_abstand(basis[v], ev.kurve(vorgerechnet, "loeschen", v, p, still)) for p in C.PLAETZE) == 0.0, (v, still)
        straddle = max(_groesster_abstand(basis["STRADDLE"], ev.kurve(vorgerechnet, "loeschen", "STRADDLE", p, still)) for p in C.PLAETZE)
        assert 0.5 < straddle < 0.7, straddle                        # README: höchstens 0,7 Container je Brückenstunde


def test_uebergabeplaetze_je_block_wirken_beim_loeschen_mit_rahmen_und_straddle(vorgerechnet):
    for name in ("plaetze_block=2", "plaetze_block=6"):
        assert _groesster_abstand(_annahme(vorgerechnet, name, "loeschen", "ATT"), ev.kurve(vorgerechnet, "loeschen", "ATT", 4, False)) <= 0.02
        for v in C.VARIANTEN:
            assert _groesster_abstand(_annahme(vorgerechnet, name, "laden", v), ev.kurve(vorgerechnet, "laden", v, 4, False)) <= 0.02, (name, v)
        for v in ("RAHMEN", "STRADDLE"):
            assert _groesster_abstand(_annahme(vorgerechnet, name, "loeschen", v), ev.kurve(vorgerechnet, "loeschen", v, 4, False)) > 1.0, (name, v)


def test_aufnehmen_und_absetzen_wirkt_beim_att_nicht(vorgerechnet):
    for name in ("aufsetzen=10", "aufsetzen=40"):
        for betrieb in C.BETRIEBE:
            assert _groesster_abstand(_annahme(vorgerechnet, name, betrieb, "ATT"), ev.kurve(vorgerechnet, betrieb, "ATT", 4, False)) == 0.0


# ------------------------------------------------------------------ Wer wartet auf wen

@pytest.mark.parametrize("variante,am_block,durchlauf,warten", [("ATT", 219, 359, 25), ("RAHMEN", 79, 283, 5), ("STRADDLE", 111, 276, 2)])
def test_loeschen_mit_drei_fahrzeugen_wer_wartet(vorgerechnet, variante, am_block, durchlauf, warten):
    w = ev.kurve(vorgerechnet, "loeschen", variante, 4, False)[3]
    assert (round(w["teile"]["am_block"]), round(w["durchlauf"]), round(100 * w["warten"])) == (am_block, durchlauf, warten)


def test_loeschen_att_mit_acht_statt_drei_fahrzeugen(vorgerechnet):
    k = ev.kurve(vorgerechnet, "loeschen", "ATT", 4, False)
    werte = [(round(k[f]["durchlauf"]), round(k[f]["teile"]["am_block"]), round(k[f]["teile"]["bruecke"]), round(100 * k[f]["warten"])) for f in (3, 8)]
    assert werte == [(359, 219, 47, 25), (746, 518, 136, 4)]


def test_laden_mit_sechs_fahrzeugen_wer_wartet(vorgerechnet):
    vier = {v: ev.kurve(vorgerechnet, "laden", v, 4, False)[6] for v in C.VARIANTEN}
    for v, w in vier.items():
        assert max(w["teile"], key=w["teile"].get) == "warten_kran", v
    assert [round(vier[v]["teile"]["warten_kran"]) for v in C.VARIANTEN] == [187, 213, 209]
    assert [round(100 * vier[v]["warten"]) for v in C.VARIANTEN] == [28, 27, 28]
    zwoelf = {v: ev.kurve(vorgerechnet, "laden", v, 12, False)[6] for v in C.VARIANTEN}
    assert [round(100 * zwoelf[v]["warten"]) for v in C.VARIANTEN] == [20, 18, 7]
    assert [round(zwoelf[v]["u"], 1) for v in C.VARIANTEN] == [32.0, 32.8, 37.2]
    assert round(zwoelf["STRADDLE"]["n_quer"], 1) == 11.8 and round(zwoelf["ATT"]["n_quer"], 1) == 6.0


# ------------------------------------------------------------------ Mindestflotte: Schwelle, Annahmen, Laden

def test_mindestflotte_ueber_die_schwellen(vorgerechnet):
    je = {v: [ev.stern_aus_kurve(ev.kurve(vorgerechnet, "loeschen", v, 4, False), s)[0] for s in range(90, 99)] for v in C.VARIANTEN}
    assert je["ATT"] == [6, 6, 6, 7, 7, 8, 8, 9, 10]
    assert je["RAHMEN"] == [3, 3, 3, 3, 3, 3, 4, 4, 5]
    assert je["STRADDLE"] == [2, 2, 2, 2, 2, 3, 3, 3, 4]


def test_knappe_zellen_der_schwellentabelle(vorgerechnet):
    knapp = {v: [s for s in range(90, 99) if ev.stern_aus_kurve(ev.kurve(vorgerechnet, "loeschen", v, 4, False), s)[1]] for v in C.VARIANTEN}
    assert knapp == {"ATT": [92, 95, 98], "RAHMEN": [95, 98], "STRADDLE": [94, 98]}


def test_laden_mit_stillstaenden_und_zwoelf_plaetzen_knapp_unter_95(vorgerechnet):
    for v, anteil in (("RAHMEN", 94.8), ("STRADDLE", 94.6)):
        k = ev.kurve(vorgerechnet, "laden", v, 12, True)
        assert round(max(w["anteil"] for w in k.values()), 1) == anteil and ev.stern_aus_kurve(k, 95) == (None, True), v


def test_mindestflotte_je_annahme(vorgerechnet):
    def sterne(v):
        return {name: ev.stern_aus_kurve(_annahme(vorgerechnet, name, "loeschen", v), 95)[0] for name in C.ANNAHMEN}

    att, rahmen, straddle = sterne("ATT"), sterne("RAHMEN"), sterne("STRADDLE")
    assert {n: s for n, s in att.items() if s != 8} == {"bloecke=9": 5, "bloecke=12": 5}
    assert (min(rahmen.values()), max(rahmen.values()), rahmen["plaetze_block=2"]) == (3, 5, 5)
    assert (min(straddle.values()), max(straddle.values()), straddle["plaetze_block=2"]) == (2, 4, 4)
    assert [n for n, s in straddle.items() if s > 3] == ["plaetze_block=2"] and sum(1 for s in straddle.values() if s == 2) == 4


def test_laden_erreicht_95_prozent_in_keiner_gemessenen_einstellung(vorgerechnet):
    anteile = [w["u"] / w["g"] * 100 for name, k in vorgerechnet["grund"].items() if name.startswith("laden") for w in k.values()]
    anteile += [w["u"] / w["g"] * 100 for name, k in vorgerechnet["annahmen"].items() if "|laden|" in name for w in k.values()]
    assert len(anteile) == (24 + 24) * 11 and max(anteile) < 95.0, max(anteile)


def test_straddle_und_rahmen_weichen_vom_att_mit_sieben_um_weniger_als_0_3_ab(vorgerechnet):
    att = _u(vorgerechnet, "loeschen", "ATT", 4)[7]
    abstaende = [_u(vorgerechnet, "loeschen", "STRADDLE", 4)[2] - att, _u(vorgerechnet, "loeschen", "RAHMEN", 4)[3] - att]
    assert all(0.0 < abs(d) < 0.3 for d in abstaende), abstaende       # README: etwa so viel, Mittel weichen um weniger als 0,3 ab


def test_laden_mit_zwoelf_plaetzen_straddle_mit_fuenf_wie_att_mit_zwoelf(vorgerechnet):
    assert round(_u(vorgerechnet, "laden", "STRADDLE", 12)[5], 1) == 36.5
    assert round(_u(vorgerechnet, "laden", "ATT", 12)[12], 1) == 36.4
    assert _u(vorgerechnet, "laden", "RAHMEN", 12)[12] > _u(vorgerechnet, "laden", "STRADDLE", 12)[12]


def test_keine_verklemmten_laeufe_in_der_vorrechnung(vorgerechnet):
    zellen = [w for r in ("grund", "annahmen", "kombi") for k in vorgerechnet[r].values() for w in k.values()]
    assert len(zellen) == 1254 and sum(w["seeds"] for w in zellen) == 125_400 and sum(w["verklemmt"] for w in zellen) == 0


def test_laden_mit_mehr_bloecken_und_plaetzen_zugleich(vorgerechnet):
    def sterne(bloecke, plaetze):
        return [ev.stern_aus_kurve(ev.kurve_aus(vorgerechnet["kombi"][ev.kombi_schluessel(bloecke, plaetze, v)]), 95) for v in C.VARIANTEN]

    assert [n for n, _ in sterne(9, 6)] == [None, None, None]
    assert sterne(9, 8) == [(7, True), (7, False), (4, False)]
    assert sterne(9, 12) == [(7, True), (7, False), (4, False)]
    for plaetze in C.KOMBI_PLAETZE:
        assert [n for n, _ in sterne(12, plaetze)] == [6, 6, 4], plaetze


def test_laden_mit_mehr_bloecken_und_plaetzen_nur_bei_beidem_deutlich_ueber_95(vorgerechnet):
    # README: „deutlich darüber“ gilt nur dort, wo beides groß ist; 12 Blöcke/6 Plätze und 9 Blöcke/8 Plätze liegen nur wenig über der Schwelle.
    def hoechster_anteil(bloecke, plaetze):
        je = [max(w["anteil"] for w in ev.kurve_aus(vorgerechnet["kombi"][ev.kombi_schluessel(bloecke, plaetze, v)]).values()) for v in C.VARIANTEN]
        return round(min(je), 1), round(max(je), 1)

    assert hoechster_anteil(9, 6) == (92.2, 93.1)                 # Schwelle nicht erreicht
    assert hoechster_anteil(12, 6) == (95.9, 96.5)                # knapp darüber
    assert hoechster_anteil(9, 8) == (96.9, 97.6)                 # wenig darüber
    assert min(hoechster_anteil(b, p)[0] for b, p in ((12, 8), (12, 12), (9, 12))) == 99.1
    # Mehr Blöcke allein (4 Plätze) oder mehr Plätze allein (6 Blöcke) kommen nicht über 95 %: siehe test_laden_erreicht_95_prozent_...
