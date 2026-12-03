"""Prüfsummen der Ablaufprotokolle fester Läufe: der Stand, den spätere Stücke der Reihe mit abgeschaltetem Zusatz wieder treffen müssen.

    python tools/protokoll_pruefsummen.py             vergleicht mit tests/protokoll_pruefsummen.json
    python tools/protokoll_pruefsummen.py --schreiben schreibt die Datei neu (nur, wenn sich der Ablauf absichtlich geändert hat)
"""

import hashlib
import itertools
import json
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DEMO))

import tk_anlage as an  # noqa: E402
import tk_sim  # noqa: E402

DATEI = DEMO / "tests" / "protokoll_pruefsummen.json"


def faelle():
    """Name → (Anlage, Seed): jede Betriebsart und Bauart ohne und mit Stillständen, dazu tiefe Bereitstellung beim Laden."""
    aus = {}
    for betrieb, variante, still in itertools.product(an.BETRIEBE, an.VARIANTEN, (False, True)):
        aus["%s|%s|still=%d" % (betrieb, variante, still)] = (an.Anlage(betrieb=betrieb, variante=variante, stillstand=still, n_fahrzeuge=9), 201)
    for variante in an.VARIANTEN:
        aus["laden|%s|p=12" % variante] = (an.Anlage(betrieb="laden", variante=variante, n_fahrzeuge=18, plaetze_bruecke=12, fenster=12), 4000)
    return aus


def pruefsumme(a, seed: int) -> str:
    r = tk_sim.laufe(a, seed, protokoll=True)
    text = json.dumps({"verklemmt": r.verklemmt, "saetze": r.saetze}, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def alle() -> dict:
    return {name: pruefsumme(a, seed) for name, (a, seed) in faelle().items()}


if __name__ == "__main__":
    neu = alle()
    if "--schreiben" in sys.argv[1:]:
        DATEI.write_bytes((json.dumps(neu, indent=1, sort_keys=True) + "\n").encode("utf-8"))
        print("geschrieben: %d Prüfsummen" % len(neu))
    else:
        alt = json.loads(DATEI.read_text(encoding="utf-8"))
        anders = sorted(name for name in set(neu) | set(alt) if neu.get(name) != alt.get(name))
        print("gleich: %d von %d%s" % (len(neu) - len(anders), len(neu), (", abweichend: " + ", ".join(anders)) if anders else ""))
        sys.exit(1 if anders else 0)
