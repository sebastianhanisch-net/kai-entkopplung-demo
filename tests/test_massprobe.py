"""Die Zeile „Das Maß mittelt über die drei Brücken“ (App und README): jede Angabe gegen massprobe.json, Auswahl neu gerechnet."""

import math

import pytest

import generate_massprobe as gm
import kai_constants as C
import kai_evaluation as ev

V = C.VARIANTEN
RASTER = ("grund", "annahmen", "kombi")


@pytest.fixture(scope="module")
def zweites():
    return gm.lade()


def _kurven(daten):
    return {(r, name): ev.kurve_aus(k) for r in RASTER for name, k in daten[r].items()}


def test_mass_von_hand():
    # Zwei Brücken mit je drei Containern; die zweite ist nach 1,5 h fertig: 3 Container je 1,5 h.
    assert gm.bis_zur_letzten([[100_000, 200_000, 3_600_000], [100_000, 200_000, 5_400_000]]) == pytest.approx(2.0)


def test_raster_wie_vorgerechnet(vorgerechnet, zweites):
    for r in RASTER:
        assert set(zweites[r]) == set(vorgerechnet[r])
        for name, k in zweites[r].items():
            assert set(k) == set(vorgerechnet[r][name]) and all("u" in w for w in k.values()), name


def test_abstand_in_den_grundeinstellungen(vorgerechnet, zweites):
    unter = [100 * (1 - w["u"] / vorgerechnet["grund"][name][fz]["u"]) for name, k in zweites["grund"].items() for fz, w in k.items()]
    assert len(unter) == 528                                          # README: 528 vorgerechnete Grundeinstellungen
    assert (round(min(unter), 1), round(max(unter), 1)) == (0.5, 3.2)


def test_abstand_bei_den_einzelabweichungen_groesser_als_im_grundraster(vorgerechnet, zweites):
    # README und App: Die Spanne 0,5 bis 3,2 % gilt für das Grundraster; bei den acht Einzelabweichungen reicht sie bis 7,2 %.
    unter = [100 * (1 - w["u"] / vorgerechnet["annahmen"][name][fz]["u"]) for name, k in zweites["annahmen"].items() for fz, w in k.items()]
    assert len(unter) == 8 * 2 * 3 * 11
    assert (round(min(unter), 1), round(max(unter), 1)) == (0.5, 7.2)
    grund = [100 * (1 - w["u"] / vorgerechnet["grund"][name][fz]["u"]) for name, k in zweites["grund"].items() for fz, w in k.items()]
    assert max(unter) > max(grund)


def test_reihenfolge_der_bauarten_bleibt(vorgerechnet, zweites):
    vergleiche = 0
    for betrieb in C.BETRIEBE:
        for p in C.PLAETZE:
            for still in (False, True):
                alt = {v: ev.kurve(vorgerechnet, betrieb, v, p, still) for v in V}
                neu = {v: ev.kurve(zweites, betrieb, v, p, still) for v in V}
                for fz in C.FLOTTEN:
                    for i, x in enumerate(V):
                        for y in V[i + 1:]:
                            d = alt[x][fz]["u"] - alt[y][fz]["u"]
                            if abs(d) > 0.1:
                                vergleiche += 1
                                assert d * (neu[x][fz]["u"] - neu[y][fz]["u"]) > 0, (betrieb, p, still, fz, x, y)
    assert vergleiche > 400


def test_mindestflotte_bei_95_prozent(vorgerechnet, zweites):
    alt, neu = _kurven(vorgerechnet), _kurven(zweites)
    assert len(alt) == 114
    anders = []
    for schluessel in alt:
        n0, knapp = ev.stern_aus_kurve(alt[schluessel], 95)
        n1, _ = ev.stern_aus_kurve(neu[schluessel], 95)
        if n0 != n1:
            anders.append((schluessel, n0, n1, knapp))
    assert len(anders) == 13
    assert all(n0 is not None and n1 is not None and abs(n0 - n1) == 1 and knapp for _, n0, n1, knapp in anders), anders
    assert (ev.stern_aus_kurve(ev.kurve(vorgerechnet, "loeschen", "ATT", 4, False), 95)[0],
            ev.stern_aus_kurve(ev.kurve(zweites, "loeschen", "ATT", 4, False), 95)[0]) == (8, 7)


def test_bei_anderen_schwellen_auch_mehr_als_ein_fahrzeug(vorgerechnet, zweites):
    alt, neu = _kurven(vorgerechnet), _kurven(zweites)

    def zahl(n):
        return C.FZ_MAX + 1 if n is None else n

    weit = [s for k in alt for s in range(90, 99)
            if abs(zahl(ev.stern_aus_kurve(alt[k], s)[0]) - zahl(ev.stern_aus_kurve(neu[k], s)[0])) > 1]
    assert weit


@pytest.mark.parametrize("betrieb,variante,fz,plaetze,still", [("loeschen", "ATT", 7, 4, False), ("laden", "STRADDLE", 6, 12, True)])
def test_stichprobe_neu_gerechnet(zweites, betrieb, variante, fz, plaetze, still):
    neu = gm.gp.rund(gm.messe(ev.anlage(betrieb, variante, fz, plaetze, still), C.MESS_SEEDS))
    alt = zweites["grund"][ev.schluessel(betrieb, variante, plaetze, still)][str(fz)]
    for name in ("u", "se", "g"):
        assert math.isclose(neu[name], alt[name], abs_tol=2e-6, rel_tol=1e-9), (name, neu[name], alt[name])
