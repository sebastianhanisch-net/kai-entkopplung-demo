"""Die Ablaufprotokolle fester Läufe sind unverändert (tools/protokoll_pruefsummen.py). Schlägt der Test fehl, hat sich der Ablauf des Kerns
geändert: dann sind auch die vorgerechneten Kurven und alle Zahlen der README neu zu prüfen."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _werkzeug():
    spec = importlib.util.spec_from_file_location("protokoll_pruefsummen", ROOT / "tools" / "protokoll_pruefsummen.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_protokolle_sind_unveraendert():
    modul = _werkzeug()
    alt = json.loads((ROOT / "tests" / "protokoll_pruefsummen.json").read_text(encoding="utf-8"))
    assert len(alt) == 15
    assert modul.alle() == alt
