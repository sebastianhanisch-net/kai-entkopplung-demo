"""Szene der Draufsicht gegen das Protokoll: Der Test liest das Protokoll selbst noch einmal, einfacher als tk_szene, und vergleicht."""

import json
import random
import re

import pytest

import tk_anlage as an
import tk_sim
import tk_szene as ts

FAELLE = [(be, var, p, z, still) for be in an.BETRIEBE for var in an.VARIANTEN for p, z, still in ((4, 4, False), (12, 2, True))]


def _lauf(betrieb, variante, p, z, still, fz=5, nc=60):
    a = an.Anlage(betrieb=betrieb, variante=variante, plaetze_bruecke=p, fenster=p, plaetze_block=z, stillstand=still, n_fahrzeuge=3 * fz,
                  n_container=nc)
    r = tk_sim.laufe(a, 17, protokoll=True)
    assert not r.verklemmt
    return r


def _zeitpunkte(saetze, von, bis, n=150):
    """Zufällige Zeiten im Fenster, mindestens 0,15 s von jedem Ereignis entfernt (die Szene rundet auf 0,1 s)."""
    ereignisse = sorted({s[1] for s in saetze})
    rnd, aus = random.Random(5), []
    import bisect
    while len(aus) < n:
        t = rnd.randrange(von, bis)
        i = bisect.bisect_left(ereignisse, t)
        nah = [ereignisse[j] for j in (i - 1, i) if 0 <= j < len(ereignisse)]
        if all(abs(t - e) > 150 for e in nah):
            aus.append(t)
    return sorted(aus)


def _stand(kopf, saetze, t):
    """Zustand zur Zeit t, direkt aus den Sätzen."""
    nb, ny, nf = kopf["n_bruecken"], kopf["n_bloecke"], kopf["n_fahrzeuge"]
    fz = [("steht", nb + v % ny) for v in range(nf)]
    br = ["wartet" if kopf["betrieb"] == "laden" else "schiff"] * nb
    kran = [False] * ny
    plaetze_k = [set() for _ in range(nb)]
    plaetze_b = [set() for _ in range(ny)]
    fertig = [0] * nb
    for s in saetze:
        art, zeit, f = s[0], s[1], s[2:]
        if zeit > t:
            break
        if art == "fahrt":
            fz[f[0]] = ("fahrt", f[1], f[2], f[3])
        elif art == "ankunft":
            fz[f[0]] = ("steht", f[1])
        elif art == "schiff_a":
            br[f[0]] = "schiff"
            ende = zeit
        elif art == "warten_a":
            br[f[0]] = "wartet"
        elif art == "ueb_a":
            br[f[0]] = "uebergabe"
        elif art in ("ueb_e", "schiff_e"):
            br[f[0]] = "leer"
        elif art == "fertig":
            fertig[f[0]] += 1
        elif art == "kran_a":
            kran[f[0]] = True
        elif art == "kran_e":
            kran[f[0]] = False
        elif art == "spur_ein":
            plaetze_k[f[0]].add(("v", f[1]))
        elif art == "spur_aus":
            plaetze_k[f[0]].discard(("v", f[1]))
        elif art == "boden_ein":
            plaetze_k[f[0]].add(("c", f[1]))
        elif art == "boden_aus":
            plaetze_k[f[0]].discard(("c", f[1]))
        elif art in ("block_an", "vormerk"):
            plaetze_b[f[0]].add(("v", f[1]))
        elif art == "block_ab":
            plaetze_b[f[0]].discard(("v", f[1]))
        elif art == "platz_ein":
            plaetze_b[f[0]].add(("c", f[1], f[2]))
        elif art == "platz_aus":
            plaetze_b[f[0]].discard(("c", f[1], f[2]))
    return fz, br, kran, plaetze_k, plaetze_b, fertig


def _abschnitt(liste, t):
    return next((a for a in liste if a[0] <= t < a[1]), None)


@pytest.mark.parametrize("betrieb,variante,p,z,still", FAELLE)
def test_szene_zeigt_den_stand_des_protokolls(betrieb, variante, p, z, still):
    r = _lauf(betrieb, variante, p, z, still)
    sz = ts.szene(r.kopf, r.saetze, dauer_s=900, vorlauf=10)
    von = ts.fensterbeginn(r.saetze, 3, 10)
    assert sz["dauer"] == pytest.approx(900, abs=0.11)
    for t in _zeitpunkte(r.saetze, von + 200, von + 899_000):
        x = (t - von) / 1000
        fz, br, kran, pk, pb, fertig = _stand(r.kopf, r.saetze, t)
        for v, soll in enumerate(fz):
            ist = _abschnitt(sz["fz"][v], x)
            assert ist is not None, (v, x)
            if soll[0] == "fahrt":
                assert ist[2:6] == [1, soll[1], soll[2], int(soll[3])], (v, x, ist, soll)
            else:
                assert ist[2] == 0 and ist[3] == soll[1], (v, x, ist, soll)
        for b, soll in enumerate(br):
            ist = _abschnitt(sz["bruecke"][b], x)
            if soll == "leer":
                continue
            namen = {0: "schiff", 1: "uebergabe", 2: "wartet", 3: "schiff"}       # Stillstand gehört zur Schiffsseite
            assert ist is not None and namen[ist[2]] == soll, (b, x, ist, soll)
        for j, arbeitet in enumerate(kran):
            ist = _abschnitt(sz["asc"][j], x)
            if ist is None:                                                   # Phasen der Länge 0 am selben Zehntel
                continue
            assert (ist[2] >= 2) == arbeitet, (j, x, ist, arbeitet)
        for orte, gruppen in ((pk, sz["plaetze_k"]), (pb, sz["plaetze_b"])):
            for soll, gruppe in zip(orte, gruppen):
                assert sum(_abschnitt(platz, x) is not None for platz in gruppe) == len(soll), (x, soll)
        assert [sum(1 for f in zeiten if f <= x) for zeiten in sz["fertig"]] == [
            n - sum(1 for s in r.saetze if s[0] == "fertig" and s[2] == b and s[1] <= von) for b, n in enumerate(fertig)]


@pytest.mark.parametrize("betrieb,variante,p,z,still", FAELLE)
def test_szene_ist_lueckenlos_und_die_kraene_springen_nicht(betrieb, variante, p, z, still):
    r = _lauf(betrieb, variante, p, z, still)
    sz = ts.szene(r.kopf, r.saetze, dauer_s=900, vorlauf=10)
    for liste in sz["fz"] + sz["asc"]:
        ende = 0
        for a in liste:
            assert a[0] == pytest.approx(ende, abs=0.101) and a[1] > a[0]
            ende = a[1]
        assert ende == pytest.approx(sz["dauer"], abs=0.101)
    for liste in sz["asc"]:
        for vorher, nachher in zip(liste, liste[1:]):
            assert (nachher[3], nachher[4]) == pytest.approx((vorher[5], vorher[6]), abs=0.6)
    for gruppe in sz["plaetze_k"] + sz["plaetze_b"]:
        for platz in gruppe:
            assert all(y[0] >= x[1] - 1e-9 for x, y in zip(platz, platz[1:]))


def test_stillstand_erscheint_als_eigene_phase():
    r = _lauf("loeschen", "ATT", 4, 4, True, nc=400)
    mit = next(s for s in r.saetze if s[0] == "schiff_e" and s[4] > 5000)
    ende, bruecke, dauer = mit[1], mit[2], mit[4]
    sz = ts.szene(r.kopf, r.saetze, von=ende - dauer - 1000, dauer_s=int(dauer / 1000) + 10)
    phasen = [a for a in sz["bruecke"][bruecke] if a[2] == 3]
    assert phasen and phasen[0][1] - phasen[0][0] == pytest.approx(dauer / 1000, abs=0.11)


def test_seite_ist_in_sich_abgeschlossen_und_kein_text_beendet_den_datenblock():
    r = _lauf("laden", "STRADDLE", 4, 4, False)
    sz = ts.szene(r.kopf, r.saetze, vorlauf=10, dauer_s=60)
    html = ts.seite([("a</script><b>", sz)], dunkel=True)
    block = re.search(r'<script id="daten" type="application/json">(.*?)</script>', html, re.S).group(1)
    daten = json.loads(block)
    assert daten["dunkel"] is True and daten["felder"][0]["titel"] == "a</script><b>" and daten["felder"][0]["szene"] == sz
    assert "http://" not in html and "https://" not in html and "fetch(" not in html
    assert "__DATEN__" not in html
