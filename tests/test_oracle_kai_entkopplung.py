"""Orakel: Brückengrenze, Zeiten, Umschlag, Brückenwartezeit, Mindestflotte und zwei Abläufe auf einem zweiten Rechenweg.

Alles hier ist aus der Kernbeschreibung neu hingeschrieben (eigener Zufallsgenerator mit `math`, eigene Fahrformel, eigene Rekursion für den
Fall mit einer Brücke, einem Fahrzeug und einem Block); aus der Demo wird nur gelesen, was geprüft werden soll. Der Generator wird zuerst an
einem veröffentlichten Referenzwert von SplitMix64 geprüft, die Zeiten an Handrechnungen.
"""

import math

import pytest

import kai_constants as C
import kai_evaluation as ev
import tk_anlage as an
import tk_sim

M64 = (1 << 64) - 1


# ------------------------------------------------------------------ Orakel: Zufall

def _splitmix(zustand: int, n: int) -> list:
    aus = []
    for _ in range(n):
        zustand = (zustand + 0x9E3779B97F4A7C15) & M64
        z = zustand
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & M64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & M64
        aus.append(z ^ (z >> 31))
    return aus


def _gleich01(seed: int, zweck: int, bruecke: int, n: int) -> list:
    anfang = _splitmix((seed * 64 + zweck) * 16 + bruecke, 1)[0]
    return [(x >> 11) / 2.0 ** 53 for x in _splitmix(anfang, n)]


def _runde(s: float) -> int:
    return math.floor(s * 1000.0 + 0.5)


def _schiffsseiten(seed: int, bruecke: int, n: int, stillstand: bool = False) -> list:
    """Dauern in Millisekunden: 10 s fest plus Lognormalanteil (Mittel 50 s, Variationskoeffizient 0,4), selten ein Stillstand."""
    u = _gleich01(seed, 5, bruecke, 2 * n)
    s2 = math.log(1.0 + 0.4 ** 2)
    aus = []
    wann, lang = _gleich01(seed, 6, bruecke, n), _gleich01(seed, 7, bruecke, n)
    for i in range(n):
        normal = math.sqrt(-2.0 * math.log(max(u[2 * i], 1e-12))) * math.cos(2.0 * math.pi * u[2 * i + 1])
        dauer = 10.0 + 50.0 * math.exp(math.sqrt(s2) * normal - 0.5 * s2)
        if stillstand and wann[i] < 0.01:
            dauer += 330.0 * -math.log(1.0 - lang[i])
        aus.append(_runde(dauer))
    return aus


def test_orakel_generator_trifft_den_referenzwert():
    assert _splitmix(0, 1)[0] == 0xE220A8397B1DCDAF                 # veröffentlichter erster Wert zum Anfangszustand 0


@pytest.mark.parametrize("stillstand", [False, True])
def test_brueckengrenze_aus_selbst_gezogenen_dauern(stillstand):
    for seed in (0, 201, 4000, 4099, 999999):
        summe = 0.0
        for b in range(3):
            s = _schiffsseiten(seed, b, 500, stillstand)
            summe += 300 / (sum(d + 30_000 for d in s[100:400]) / 3_600_000)      # Container 100 … 399 ohne jedes Warten
        lauf = ev.einzellauf(ev.anlage("loeschen", "STRADDLE", 3, 4, stillstand), seed)
        assert lauf.g == pytest.approx(summe / 3, rel=1e-6), seed


# ------------------------------------------------------------------ Orakel: Zeiten von Hand

def _strecke(d: float, v: float, a: float) -> float:
    if d <= 0:
        return 0.0
    return d / v + v / a if d >= v * v / a else 2.0 * math.sqrt(d / a)


def _greif(h: float) -> int:
    d = 13.0 - h
    return _runde(_strecke(d, 1.2, 0.5) + 2.0 + _strecke(d, 0.6, 0.35))


def _kranfahrt(von, nach) -> int:
    return _runde(max(_strecke(abs(von[0] - nach[0]) * 6.5, 4.0, 0.4), _strecke(abs(von[1] - nach[1]) * 2.8, 1.0, 0.3)))


def test_fahr_und_greifzeiten_von_hand():
    t = an.fahrzeiten(3, 6, 1.2, False)
    assert t[0][3] == 33_600          # Brücke 0 (40|0) → Block 0 (20|60): 80 m, 80/4 + 4/0,5 = 28 s, mal 1,2
    assert t[0][1] == 33_600          # Brücke 0 → Brücke 1: ebenfalls 80 m
    assert t[3][4] == 21_600          # 40 m zwischen zwei Blöcken: 40/4 + 8 = 18 s, mal 1,2
    # unter 32 m wird das Höchsttempo nicht erreicht (kommt zwischen den Orten nicht vor): 20 m = 2·Wurzel(20/0,5)
    assert an.zeit_strecke(20, 4.0, 0.5) == pytest.approx(2 * math.sqrt(40))
    assert an.greifzeit(1.5) == _greif(1.5) == 34_864
    assert an.kran_fahrt((0, 0), (10, 3)) == _kranfahrt((0, 0), (10, 3))


# ------------------------------------------------------------------ Orakel: ein Fahrzeug, eine Brücke, ein Block

def _eine_kette_loeschen(daten, n: int, kran: bool):
    """Fertigzeiten beim Löschen mit ATT: Fahrzeug wartet am Block, bis der Stapelkran den Container aufgenommen hat."""
    fahrt = 33_600                    # Brücke 0 ↔ Block 0
    kran_frei, kran_pos, am_kai, f, fertig = 0, (0, 0), fahrt, 0, []
    for k in range(n):
        beginn = max(f + daten.schiff_ms[0][k], am_kai)      # Brücke und Fahrzeug müssen beide da sein
        f = beginn + 30_000
        fertig.append(f)
        am_block = f + fahrt
        bay, reihe, lage = daten.bay[0][k], daten.reihe[0][k], daten.lage[0][k]
        if kran:
            start = max(am_block, kran_frei)
            fahrzeug_frei = start + _kranfahrt(kran_pos, (0, 0)) + 10_000 + _greif(1.5)
            kran_frei = fahrzeug_frei + _kranfahrt((0, 0), (bay, reihe)) + _greif((lage - 1) * 2.6)
            kran_pos = (bay, reihe)
        else:
            fahrzeug_frei = am_block
        am_kai = fahrzeug_frei + fahrt
    return fertig


def _eine_kette_laden(daten, n: int):
    """Fertigzeiten beim Laden mit ATT: Container fertig am Ende der Schiffsseite nach der Übergabe."""
    fahrt = 33_600
    frei, bruecke_wartet_ab, ort_am_block, fertig = 0, 0, True, []
    for k in range(n):
        bay, reihe, lage = daten.bay[0][k], daten.reihe[0][k], daten.lage[0][k]
        kran_da = frei + _kranfahrt((0, 0), (bay, reihe)) + _greif((lage - 1) * 2.6) + _kranfahrt((bay, reihe), (0, 0))
        fahrzeug_da = frei + (0 if ort_am_block else fahrt)  # zu Beginn steht das Fahrzeug schon am Block
        abfahrt = max(kran_da, fahrzeug_da) + 10_000 + _greif(1.5)
        beginn = max(abfahrt + fahrt, bruecke_wartet_ab)
        ende = beginn + 30_000
        fertig.append(ende + daten.schiff_ms[0][k])
        frei, bruecke_wartet_ab, ort_am_block = ende, fertig[-1], False
    return fertig


def _kern_fertigzeiten(betrieb: str, seed: int, n: int, kranzeit_null: bool = False):
    a = an.Anlage(betrieb=betrieb, variante="ATT", n_fahrzeuge=1, n_bruecken=1, n_bloecke=1, n_container=n, kranzeit_null=kranzeit_null)
    r = tk_sim.laufe(a, seed, protokoll=True)
    assert not r.verklemmt
    return [t for t, _, _ in r.fertig], an.zieh_daten(a, seed)


@pytest.mark.parametrize("kran", [False, True])
def test_eine_kette_beim_loeschen(kran):
    for seed in range(25):
        kern, daten = _kern_fertigzeiten("loeschen", seed, 40, kranzeit_null=not kran)
        assert kern == _eine_kette_loeschen(daten, 40, kran), seed


def test_eine_kette_beim_laden():
    for seed in range(25):
        kern, daten = _kern_fertigzeiten("laden", seed, 40)
        assert kern == _eine_kette_laden(daten, 40), seed


# ------------------------------------------------------------------ Orakel: Kennzahlen aus den Fertigzeiten allein

@pytest.mark.parametrize("betrieb,variante,fz,plaetze,still", [
    ("loeschen", "ATT", 3, 4, False), ("loeschen", "STRADDLE", 2, 4, True), ("loeschen", "RAHMEN", 6, 8, False),
    ("laden", "ATT", 6, 4, False), ("laden", "STRADDLE", 5, 12, True), ("laden", "RAHMEN", 3, 6, False),
])
def test_umschlag_und_wartezeit_aus_den_fertigzeiten(betrieb, variante, fz, plaetze, still):
    """Die Brücke wartet vor jeder Übergabe; wie lange, folgt aus zwei Fertigzeiten, der Schiffsseite und den 30 s Übergabe."""
    r = ev.einzellauf(ev.anlage(betrieb, variante, fz, plaetze, still), 4000)
    umschlag, anteil = [], []
    for b, zeiten in enumerate(r.fertigzeiten):
        s = _schiffsseiten(4000, b, 500, still)
        fenster = zeiten[399] - zeiten[99]
        umschlag.append(300 / (fenster / 3_600_000))
        warten = [zeiten[k] - s[k] - 30_000 - zeiten[k - 1] for k in range(100, 400)]
        assert min(warten) >= -1                                      # Rundung auf Millisekunden
        anteil.append(sum(warten) / fenster)
    assert r.umschlag == pytest.approx(sum(umschlag) / 3, rel=1e-12)
    assert r.warten == pytest.approx(sum(anteil) / 3, abs=2e-5)


# ------------------------------------------------------------------ Orakel: Mindestflotte

def test_mindestflotte_auf_zweitem_weg_fuer_alle_vorgerechneten_kurven(vorgerechnet):
    geprueft = 0
    for name, roh in vorgerechnet["grund"].items():
        kurve = {int(k): v for k, v in roh.items()}
        g = sum(w["g"] for w in kurve.values()) / len(kurve)
        for prozent in range(C.SCHWELLE_MIN, C.SCHWELLE_MAX + 1):
            ziel = g * prozent / 100
            erreicht = sorted(f for f, w in kurve.items() if w["u"] >= ziel)
            n = erreicht[0] if erreicht else None
            nah = [n, n - 1] if n else [max(kurve)]
            knapp = any(f in kurve and abs(kurve[f]["u"] - ziel) < 2 * kurve[f]["se"] for f in nah)
            assert ev.stern_aus_kurve(kurve, prozent) == (n, knapp), (name, prozent)
            geprueft += 1
    assert geprueft == 48 * 9
