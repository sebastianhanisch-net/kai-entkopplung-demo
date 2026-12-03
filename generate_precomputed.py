"""Kurven vorrechnen: precomputed.json.

    python generate_precomputed.py [Zahl der Prozesse] [--nur-kombi]

Raster „grund“: 2 Betriebsarten × 3 Varianten × 4 Platzzahlen × Stillstände aus/an × 11 Flotten, je 100 Zufalls-Seeds, mit Zerlegung.
Raster „annahmen“: 8 Abweichungen vom Standard × 2 Betriebsarten × 3 Varianten × 11 Flotten (4 Plätze, ohne Stillstände), je 100 Zufalls-Seeds,
nur Umschlag und Brückengrenze.
Raster „kombi“: Laden mit 9 oder 12 Blöcken und 6, 8 oder 12 Plätzen × 3 Varianten × 11 Flotten (ohne Stillstände), je 100 Zufalls-Seeds,
nur Umschlag und Brückengrenze.
"""

import itertools
import json
import platform
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import kai_constants as C
import kai_evaluation as ev

STELLEN = 6


def rund(x):
    if isinstance(x, float):
        return round(x, STELLEN)
    if isinstance(x, dict):
        return {k: rund(v) for k, v in x.items()}
    return x


def grund_auftraege():
    for betrieb, variante, plaetze, still in itertools.product(C.BETRIEBE, C.VARIANTEN, C.PLAETZE, (False, True)):
        for fz in C.FLOTTEN:
            yield ("grund", ev.schluessel(betrieb, variante, plaetze, still), betrieb, variante, fz, plaetze, still, ev.Annahmen())


def annahme_auftraege():
    for name, (feld, wert, _) in C.ANNAHMEN.items():
        for betrieb, variante in itertools.product(C.BETRIEBE, C.VARIANTEN):
            for fz in C.FLOTTEN:
                yield ("annahmen", ev.annahme_schluessel(name, betrieb, variante), betrieb, variante, fz, C.DEFAULT_PLAETZE, False,
                       ev.Annahmen(**{feld: wert}))


def kombi_auftraege():
    for bloecke, plaetze, variante in itertools.product(C.KOMBI_BLOECKE, C.KOMBI_PLAETZE, C.VARIANTEN):
        for fz in C.FLOTTEN:
            yield ("kombi", ev.kombi_schluessel(bloecke, plaetze, variante), "laden", variante, fz, plaetze, False, ev.Annahmen(bloecke=bloecke))


def rechne(auftrag):
    raster, schluessel, betrieb, variante, fz, plaetze, still, annahmen = auftrag
    a = ev.anlage(betrieb, variante, fz, plaetze, still, annahmen)
    return raster, schluessel, fz, rund(ev.messe(a, C.MESS_SEEDS, ausfuehrlich=raster == "grund"))


def main(prozesse: int = 6, nur_kombi: bool = False):
    start = time.perf_counter()
    if nur_kombi:                                           # nur das dritte Raster ergänzen, die anderen bleiben
        auftraege = list(kombi_auftraege())
        aus = ev.lade_precomputed()
        aus["kombi"] = {}
    else:
        auftraege = list(grund_auftraege()) + list(annahme_auftraege()) + list(kombi_auftraege())
        aus = {"stand": {"seeds": [C.MESS_SEEDS[0], C.MESS_SEEDS[-1]], "n_container": C.N_CONTAINER, "vorlauf": C.VORLAUF,
                         "nachlauf": C.NACHLAUF, "python": platform.python_version()},
               "grund": {}, "annahmen": {}, "kombi": {}}
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        for i, (raster, schluessel, fz, werte) in enumerate(pool.map(rechne, auftraege, chunksize=1), 1):
            aus[raster].setdefault(schluessel, {})[str(fz)] = werte
            if i % 100 == 0:
                print("%d von %d Einstellungen, %.0f s" % (i, len(auftraege), time.perf_counter() - start), flush=True)
    ev.PRECOMPUTED.write_bytes((json.dumps(aus, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8"))
    verklemmt = sum(w["verklemmt"] for raster in ("grund", "annahmen", "kombi") for k in aus.get(raster, {}).values() for w in k.values())
    print("fertig: %d Einstellungen, %d Läufe, davon %d verklemmt, %.0f s"
          % (len(auftraege), len(auftraege) * len(C.MESS_SEEDS), verklemmt, time.perf_counter() - start))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6, "--nur-kombi" in sys.argv)
