"""Ganze Läufe: Handfälle mit einem Container, Grenzfälle mit bekannter Lösung, Schutzregel, kein Blick in die Zukunft."""

import copy
import dataclasses

import pytest

import tk_anlage as an
import tk_masse as tm
import tk_pruefer as pr
import tk_regeln as rg
import tk_sim

HIN = 33_600                      # Brücke 0 ↔ Block 0
GREIF_ATT, GREIF_BODEN, POS, UEB, FZ_OP = 34_864, 38_614, 10_000, 30_000, 20_000


def _ein_container(variante, betrieb):
    a = an.Anlage(n_fahrzeuge=1, variante=variante, betrieb=betrieb, n_bruecken=1, n_bloecke=1, n_container=1)
    d = an.zieh_daten(a, 11)
    r = tk_sim.laufe(a, 11, protokoll=True)
    assert not r.verklemmt
    assert pr.pruefe(r.kopf, r.saetze) == []
    return a, d, r


def _stapel(d):
    ziel = (d.bay[0][0], d.reihe[0][0])
    return ziel, an.greifzeit(an.stapelhoehe(d.lage[0][0]))


@pytest.mark.parametrize("variante", [an.ATT, an.RAHMEN])
def test_handfall_loeschen_att_und_rahmen(variante):
    _, d, r = _ein_container(variante, an.LOESCHEN)
    s = d.schiff_ms[0][0]
    fertig = max(s, HIN) + UEB
    assert r.fertig == [(fertig, 0, 0)]
    am_block = fertig + HIN
    if variante == an.ATT:
        bereit, teil1 = am_block, POS + GREIF_ATT                    # ATT bleibt unter dem Kran
    else:
        bereit, teil1 = am_block + FZ_OP, GREIF_BODEN                # erst auf den Rahmen absetzen
    ziel, greif = _stapel(d)
    assert r.eingelagert == [(bereit + teil1 + an.kran_fahrt((0, 0), ziel) + greif, 0, 0, 0)]


def test_handfall_loeschen_straddle():
    _, d, r = _ein_container(an.STRADDLE, an.LOESCHEN)
    fertig = d.schiff_ms[0][0] + UEB                                 # die Brücke setzt ohne Fahrzeug ab
    assert r.fertig == [(fertig, 0, 0)]
    abfahrt = max(fertig, HIN) + FZ_OP
    bereit = abfahrt + HIN + FZ_OP
    ziel, greif = _stapel(d)
    assert r.eingelagert == [(bereit + GREIF_BODEN + an.kran_fahrt((0, 0), ziel) + greif, 0, 0, 0)]


def test_handfall_laden_att():
    _, d, r = _ein_container(an.ATT, an.LADEN)
    ziel, greif = _stapel(d)
    an_zone = an.kran_fahrt((0, 0), ziel) + greif + an.kran_fahrt(ziel, (0, 0))
    abfahrt = an_zone + POS + GREIF_ATT
    assert r.fertig == [(abfahrt + HIN + UEB + d.schiff_ms[0][0], 0, 0)]


@pytest.mark.parametrize("variante", [an.RAHMEN, an.STRADDLE])
def test_handfall_laden_rahmen_und_straddle(variante):
    _, d, r = _ein_container(variante, an.LADEN)
    ziel, greif = _stapel(d)
    liegt = an.kran_fahrt((0, 0), ziel) + greif + an.kran_fahrt(ziel, (0, 0)) + GREIF_BODEN
    an_bruecke = liegt + FZ_OP + HIN
    absetzen = FZ_OP if variante == an.STRADDLE else 0               # Rahmen: die Brücke nimmt vom Fahrzeug
    assert r.fertig == [(an_bruecke + absetzen + UEB + d.schiff_ms[0][0], 0, 0)]


@pytest.mark.parametrize("betrieb", an.BETRIEBE)
def test_ohne_wege_und_kran_trifft_die_brueckengrenze_exakt(betrieb):
    a = an.Anlage(n_fahrzeuge=1, betrieb=betrieb, n_bruecken=1, n_bloecke=1, n_container=40,
                  kranzeit_null=True, fahrt_null=True)
    d = an.zieh_daten(a, 2)
    r = tk_sim.laufe(a, 2)
    summe, soll = 0, []
    for s in d.schiff_ms[0]:
        summe += s + UEB
        soll.append(summe)
    assert [t for t, _, _ in r.fertig] == soll
    assert tm.umschlag(r, 5, 5) == tm.brueckengrenze(a, d, 5, 5) is not None


def test_loeschen_straddle_mit_sehr_vielen_fahrzeugen_wartet_keine_bruecke():
    a = an.Anlage(n_fahrzeuge=300, variante=an.STRADDLE, kranzeit_null=True)
    r = tk_sim.laufe(a, 3, protokoll=True)
    assert not [s for s in r.saetze if s[0] == "warten_a"]
    assert tm.umschlag(r) == tm.brueckengrenze(a, an.zieh_daten(a, 3)) is not None


@pytest.mark.parametrize("variante", an.VARIANTEN)
@pytest.mark.parametrize("betrieb", an.BETRIEBE)
def test_protokollpruefer_und_wiederholbarkeit(variante, betrieb):
    for p, n, still in ((1, 3, False), (4, 12, True), (12, 36, False)):
        a = an.Anlage(n_fahrzeuge=n, variante=variante, betrieb=betrieb, plaetze_bruecke=p, fenster=p, stillstand=still,
                      plaetze_block=2 if p == 1 else 4, n_container=40)
        r = tk_sim.laufe(a, 8, protokoll=True)
        assert not r.verklemmt, (p, n, still)
        assert pr.pruefe(r.kopf, r.saetze) == []
        r2 = tk_sim.laufe(a, 8)
        assert (r2.fertig, r2.zuteilungen, r2.kranstarts) == (r.fertig, r.zuteilungen, r.kranstarts)
        assert sorted((b, k) for _, b, k in r.fertig) == [(b, k) for b in range(3) for k in range(40)]


@pytest.mark.parametrize("variante", an.VARIANTEN)
@pytest.mark.parametrize("betrieb", an.BETRIEBE)
def test_little_passt(variante, betrieb):
    a = an.Anlage(n_fahrzeuge=18, variante=variante, betrieb=betrieb)
    r = tk_sim.laufe(a, 21, protokoll=True)
    z = tm.zerlegung(r.kopf, r.saetze)
    assert sum(z["teile"].values()) == pytest.approx(z["durchlauf"])
    assert all(x >= 0 for x in z["teile"].values())
    assert z["little"] == pytest.approx(tm.umschlag(r), rel=0.03)
    assert z["anzahl"] == pytest.approx(900, abs=40)


def test_ohne_schutzregel_kommt_ein_stillstand_vor_mit_ihr_keiner():
    ohne = an.Anlage(n_fahrzeuge=15, variante=an.STRADDLE, betrieb=an.LADEN, plaetze_bruecke=2, fenster=None, n_container=40)
    mit = ohne.mit(fenster=2)
    stillstaende = [tk_sim.laufe(ohne, s).verklemmt for s in range(10)]
    assert any(stillstaende)
    assert not any(tk_sim.laufe(mit, s).verklemmt for s in range(10))
    r = tk_sim.laufe(ohne, stillstaende.index(True))
    assert r.grund == "physisch"
    assert tm.umschlag(r, 5, 5) is None


def test_ohne_platzvormerkung_kommt_beim_att_ein_stillstand_vor():
    mit = an.Anlage(n_fahrzeuge=24, betrieb=an.LADEN, plaetze_block=1, n_bloecke=2, fenster=8, plaetze_bruecke=8, n_container=40)
    ohne = mit.mit(reservierung=False)
    assert any(tk_sim.laufe(ohne, s).verklemmt for s in range(20))
    assert not any(tk_sim.laufe(mit, s).verklemmt for s in range(20))


@pytest.mark.parametrize("variante", an.VARIANTEN)
@pytest.mark.parametrize("betrieb", an.BETRIEBE)
def test_regeln_sehen_keine_kuenftigen_dauern(variante, betrieb):
    a = an.Anlage(n_fahrzeuge=12, variante=variante, betrieb=betrieb, n_container=40)
    d = an.zieh_daten(a, 6)
    r = tk_sim.laufe(a, 6, protokoll=True, daten=d)
    grenze = r.ende // 3
    begonnen = {(s[2], s[3]) for s in r.saetze if s[0] == "schiff_a" and s[1] <= grenze}
    neu = [list(x) for x in d.schiff_ms]
    for b in range(3):
        for k in range(40):
            if (b, k) not in begonnen:
                neu[b][k] += 17_000 + 1_000 * ((b + k) % 5)
    d2 = dataclasses.replace(d, schiff_ms=tuple(tuple(x) for x in neu))
    r2 = tk_sim.laufe(a, 6, daten=d2)
    for name in ("zuteilungen", "kranstarts"):
        alt = [e for e in getattr(r, name) if e[0] <= grenze]
        assert alt and alt == [e for e in getattr(r2, name) if e[0] <= grenze]
    assert r.fertig != r2.fertig


def test_lage_enthaelt_nur_sichtbares():
    gesehen = []

    class Spion(rg.Einfach):
        def fahrzeug(self, lage):
            gesehen.append(lage)
            return super().fahrzeug(lage)

    a = an.Anlage(n_fahrzeuge=6, betrieb=an.LADEN, n_container=5)
    tk_sim.laufe(a, 1, verfahren=Spion())
    felder = {f.name for f in dataclasses.fields(rg.Lage)}
    assert felder == {"zeit", "freie", "bruecken", "fahrzeiten"}
    assert gesehen and all(isinstance(x.freie, tuple) and isinstance(x.bruecken, tuple) for x in gesehen)


class _Falsch(rg.Einfach):
    def __init__(self, was):
        self.was = was

    def fahrzeug(self, lage):
        if self.was == "wartet":
            return None
        if self.was == "fahrzeug":
            return 99, 0
        return super().fahrzeug(lage)

    def kran(self, lage, block, waehlbar):
        return rg.Auftrag(0, 9, 9) if self.was == "kran" else super().kran(lage, block, waehlbar)


def test_unzulaessige_antworten_brechen_ab():
    a = an.Anlage(n_fahrzeuge=12, betrieb=an.LADEN, n_bloecke=1, n_container=10)
    with pytest.raises(tk_sim.UnzulaessigeEntscheidung):
        tk_sim.laufe(a, 1, verfahren=_Falsch("fahrzeug"))
    with pytest.raises(tk_sim.UnzulaessigeEntscheidung):
        tk_sim.laufe(a, 1, verfahren=_Falsch("kran"))


def test_ewiges_warten_wird_als_verfahren_gemeldet():
    r = tk_sim.laufe(an.Anlage(n_fahrzeuge=3, betrieb=an.LADEN, n_container=5), 1, verfahren=_Falsch("wartet"))
    assert r.verklemmt and r.grund == "verfahren"


def _protokoll(betrieb, variante):
    a = an.Anlage(n_fahrzeuge=12, variante=variante, betrieb=betrieb, n_container=20)
    r = tk_sim.laufe(a, 9, protokoll=True)
    assert pr.pruefe(r.kopf, r.saetze) == []
    return r.kopf, r.saetze


def _index(saetze, art, ab=0):
    return [i for i, s in enumerate(saetze) if s[0] == art][ab]


@pytest.mark.parametrize("betrieb,variante,art,wie", [
    (an.LADEN, an.STRADDLE, "fertig", "weg"),
    (an.LADEN, an.STRADDLE, "kran_e", "spaeter"),
    (an.LADEN, an.STRADDLE, "boden_aus", "weg"),
    (an.LADEN, an.ATT, "ankunft", "spaeter"),
    (an.LADEN, an.ATT, "block_ab", "weg"),
    (an.LADEN, an.ATT, "ueb_e", "spaeter"),
    (an.LOESCHEN, an.ATT, "spur_aus", "weg"),
    (an.LOESCHEN, an.ATT, "schiff_e", "spaeter"),
    (an.LOESCHEN, an.RAHMEN, "platz_aus", "weg"),
    (an.LOESCHEN, an.STRADDLE, "fz_e", "spaeter"),
    (an.LOESCHEN, an.STRADDLE, "zuteilung", "doppelt"),
])
def test_pruefer_findet_verfaelschungen(betrieb, variante, art, wie):
    kopf, saetze = _protokoll(betrieb, variante)
    falsch = copy.copy(saetze)
    i = _index(falsch, art, 3)
    if wie == "weg":
        del falsch[i]
    elif wie == "doppelt":
        falsch.insert(i, falsch[i])
    else:
        falsch[i] = (falsch[i][0], falsch[i][1] + 1) + falsch[i][2:]
    assert pr.pruefe(kopf, falsch)


@pytest.mark.parametrize("variante", an.VARIANTEN)
@pytest.mark.parametrize("betrieb", an.BETRIEBE)
def test_ein_laengerer_lauf_setzt_den_kuerzeren_fort(variante, betrieb):
    a = an.Anlage(n_fahrzeuge=12, variante=variante, betrieb=betrieb, n_container=100)
    kurz, lang = tk_sim.laufe(a, 4), tk_sim.laufe(a.mit(n_container=160), 4)
    erste = lambda r: sorted(x for x in r.fertig if x[2] < 70)
    assert erste(kurz) == erste(lang)
    assert len(erste(kurz)) == 3 * 70
