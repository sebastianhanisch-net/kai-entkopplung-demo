"""Vorgerechnete Werte: vollständig, in sich stimmig, und eine Auswahl wird neu gerechnet."""

import itertools
import math

import pytest

import kai_constants as C
import kai_evaluation as ev

GRUND = [ev.schluessel(*k) for k in itertools.product(C.BETRIEBE, C.VARIANTEN, C.PLAETZE, (False, True))]
ANNAHMEN = [ev.annahme_schluessel(*k) for k in itertools.product(C.ANNAHMEN, C.BETRIEBE, C.VARIANTEN)]
FLOTTEN = {str(f) for f in C.FLOTTEN}


def test_raster_ist_vollstaendig_und_ohne_verklemmte_laeufe(vorgerechnet):
    assert set(vorgerechnet["grund"]) == set(GRUND) and len(GRUND) == 48
    assert set(vorgerechnet["annahmen"]) == set(ANNAHMEN) and len(ANNAHMEN) == 48
    assert set(vorgerechnet["kombi"]) == {ev.kombi_schluessel(*k) for k in itertools.product(C.KOMBI_BLOECKE, C.KOMBI_PLAETZE, C.VARIANTEN)}
    assert len(vorgerechnet["kombi"]) == 18
    for raster in ("grund", "annahmen", "kombi"):
        for name, k in vorgerechnet[raster].items():
            assert set(k) == FLOTTEN, name
            for w in k.values():
                assert w["seeds"] == 100 and w["verklemmt"] == 0 and 0 < w["u"] and w["se"] >= 0, name
    stand = vorgerechnet["stand"]
    assert (stand["seeds"], stand["n_container"], stand["vorlauf"], stand["nachlauf"]) == ([4000, 4099], 500, 100, 100)


def test_werte_sind_in_sich_stimmig(vorgerechnet):
    for name, k in vorgerechnet["grund"].items():
        for fz, w in k.items():
            assert 0 <= w["warten"] < 1, (name, fz)
            assert sum(w["teile"].values()) == pytest.approx(w["durchlauf"], abs=1e-3), (name, fz)
            assert w["little"] == pytest.approx(w["u"], rel=0.02), (name, fz)          # Little getrennt gerechnet
            assert w["u"] <= w["g"] * 1.02, (name, fz)


def test_brueckengrenze_haengt_nur_am_stillstand(vorgerechnet):
    werte = {}
    for name, k in vorgerechnet["grund"].items():
        werte.setdefault(name.rsplit("|", 1)[1], set()).update(w["g"] for w in k.values())
    assert len(werte["0"]) == 1 and len(werte["1"]) == 1
    for k in vorgerechnet["annahmen"].values():
        assert {w["g"] for w in k.values()} == werte["0"]


def _gleich(neu, alt):
    assert set(neu) == set(alt)
    for name, x in neu.items():
        if isinstance(x, dict):
            _gleich(x, alt[name])
        else:
            assert math.isclose(x, alt[name], abs_tol=2e-6, rel_tol=1e-9), (name, x, alt[name])


@pytest.mark.parametrize("betrieb,variante,fz,plaetze,still", [
    ("loeschen", "ATT", 3, 4, False), ("laden", "STRADDLE", 6, 12, False), ("loeschen", "RAHMEN", 2, 8, True),
])
def test_stichprobe_neu_gerechnet(vorgerechnet, betrieb, variante, fz, plaetze, still):
    neu = ev.messe(ev.anlage(betrieb, variante, fz, plaetze, still), C.MESS_SEEDS)
    _gleich(neu, vorgerechnet["grund"][ev.schluessel(betrieb, variante, plaetze, still)][str(fz)])


@pytest.mark.parametrize("name,betrieb,variante,fz", [("bloecke=12", "loeschen", "ATT", 4), ("aufsetzen=40", "laden", "STRADDLE", 6)])
def test_stichprobe_annahmen_neu_gerechnet(vorgerechnet, name, betrieb, variante, fz):
    feld, wert, _ = C.ANNAHMEN[name]
    a = ev.anlage(betrieb, variante, fz, C.DEFAULT_PLAETZE, False, ev.Annahmen(**{feld: wert}))
    _gleich(ev.messe(a, C.MESS_SEEDS, ausfuehrlich=False), vorgerechnet["annahmen"][ev.annahme_schluessel(name, betrieb, variante)][str(fz)])


def test_stichprobe_kombi_neu_gerechnet(vorgerechnet):
    a = ev.anlage("laden", "STRADDLE", 4, 8, False, ev.Annahmen(bloecke=9))
    _gleich(ev.messe(a, C.MESS_SEEDS, ausfuehrlich=False), vorgerechnet["kombi"][ev.kombi_schluessel(9, 8, "STRADDLE")]["4"])


def test_eigene_kurve_nutzt_ihre_seeds():
    gesehen = []
    k = ev.eigene_kurve("loeschen", "ATT", 4, False, ev.Annahmen(bloecke=9), seeds=(4000, 4001), flotten=(2, 3), fortschritt=gesehen.append)
    assert gesehen == [1, 2] and set(k) == {2, 3} and all(w["seeds"] == 2 and "teile" not in w for w in k.values())
