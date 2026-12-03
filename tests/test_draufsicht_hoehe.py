"""Die Draufsicht meldet Streamlit ihre Höhe selbst, damit der Rahmen auch wieder kleiner wird.

Die Nachricht ist keine zugesicherte Schnittstelle von Streamlit. Dieser Test fällt auf, wenn eine neue Version sie nicht mehr kennt.
"""

from pathlib import Path

import streamlit

import tk_szene

NACHRICHT = "streamlit:iframe:setSize"


def test_draufsicht_sendet_die_nachricht_die_streamlit_versteht():
    assert NACHRICHT in tk_szene.VORLAGE.read_text(encoding="utf-8")
    dateien = list((Path(streamlit.__file__).parent / "static" / "static" / "js").glob("IFrame*.js"))
    assert dateien and any(NACHRICHT in d.read_text(encoding="utf-8") for d in dateien)
