"""Zweites Maß für alle vorgerechneten Einstellungen: massprobe.json.

    python generate_massprobe.py [Zahl der Prozesse]

Die Seite misst je Brücke die Container 101 bis 400 und mittelt über die drei Brücken. Hier wird zum Vergleich gemessen, bis die letzte Brücke
fertig ist: Container je Brücke geteilt durch diese Zeit; die Brückengrenze ebenso ohne Warten. Raster und Zufalls-Seeds wie in
generate_precomputed.py.
"""

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import generate_precomputed as gp
import kai_constants as C
import kai_evaluation as ev
import tk_anlage as an
import tk_masse as tm
import tk_sim

MASSPROBE = Path(__file__).resolve().parent / "massprobe.json"


def bis_zur_letzten(je_bruecke) -> float:
    """Container je Brückenstunde, bis die letzte Brücke fertig ist. `je_bruecke`: je Brücke die Fertigzeiten in ms."""
    return len(je_bruecke[0]) / (max(zeiten[-1] for zeiten in je_bruecke) / tm.STUNDE_MS)


def messe(a: an.Anlage, seeds) -> dict:
    u, g = [], []
    for seed in seeds:
        g.append(bis_zur_letzten(tm.ideale_zeiten(a, an.zieh_daten(a, seed))))
        r = tk_sim.laufe(a, seed)
        if not r.verklemmt:
            u.append(bis_zur_letzten(tm.zeiten_je_bruecke(r.fertig, a.n_bruecken)))
    aus = {"g": sum(g) / len(g)}
    if u:
        aus["u"], aus["se"] = ev.mittel_fehler(u)
    return aus


def rechne(auftrag):
    raster, schluessel, betrieb, variante, fz, plaetze, still, annahmen = auftrag
    a = ev.anlage(betrieb, variante, fz, plaetze, still, annahmen)
    return raster, schluessel, fz, gp.rund(messe(a, C.MESS_SEEDS))


def lade(pfad: Path = MASSPROBE) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8"))


def main(prozesse: int = 6):
    start = time.perf_counter()
    auftraege = list(gp.grund_auftraege()) + list(gp.annahme_auftraege()) + list(gp.kombi_auftraege())
    aus = {"grund": {}, "annahmen": {}, "kombi": {}}
    with ProcessPoolExecutor(max_workers=prozesse) as pool:
        for i, (raster, schluessel, fz, werte) in enumerate(pool.map(rechne, auftraege, chunksize=1), 1):
            aus[raster].setdefault(schluessel, {})[str(fz)] = werte
            if i % 100 == 0:
                print("%d von %d Einstellungen, %.0f s" % (i, len(auftraege), time.perf_counter() - start), flush=True)
    MASSPROBE.write_bytes((json.dumps(aus, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8"))
    print("fertig: %d Einstellungen, %.0f s" % (len(auftraege), time.perf_counter() - start))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
