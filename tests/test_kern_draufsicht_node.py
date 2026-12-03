"""Das Skript der Draufsicht mit Node prüfen (draufsicht_pruefen.js). Ohne Node wird übersprungen."""

import shutil
import subprocess
from pathlib import Path

import pytest

import tk_anlage as an
import tk_sim
import tk_szene as ts

NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="Node ist nicht installiert")
@pytest.mark.parametrize("betrieb,bloecke,p,z,still", [("loeschen", 6, 4, 4, False), ("laden", 12, 12, 1, True)])
def test_skript_der_draufsicht(tmp_path, betrieb, bloecke, p, z, still):
    felder = []
    for variante in an.VARIANTEN[:2] if betrieb == "loeschen" else an.VARIANTEN[1:]:
        a = an.Anlage(betrieb=betrieb, variante=variante, n_bloecke=bloecke, plaetze_bruecke=p, fenster=p, plaetze_block=z,
                      stillstand=still, n_fahrzeuge=18, n_container=60)
        r = tk_sim.laufe(a, 23, protokoll=True)
        assert not r.verklemmt
        felder.append((variante, ts.szene(r.kopf, r.saetze, vorlauf=10, dauer_s=600)))
    seite = tmp_path / "seite.html"
    seite.write_text(ts.seite(felder), encoding="utf-8")
    lauf = subprocess.run([NODE, str(Path(__file__).with_name("draufsicht_pruefen.js")), str(seite)], capture_output=True, text=True,
                          encoding="utf-8", timeout=120)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
