"""Kleine Einheiten der Auswertung an Zahlen von Hand: Mittel, Standardfehler, Mindestflotte, Anlage aus Reglerwerten."""

import math

import pytest

import kai_constants as C
import kai_evaluation as ev
import kai_pdf_export as pdf
import kai_presets as P
import tk_anlage as an


def test_mittel_und_standardfehler():
    # 1, 2, 3, 4: Mittel 2,5; Stichprobenvarianz 5/3; Standardfehler sqrt(5/3/4)
    m, se = ev.mittel_fehler([1.0, 2.0, 3.0, 4.0])
    assert m == 2.5 and se == pytest.approx(math.sqrt(5 / 12))
    assert ev.mittel_fehler([7.0]) == (7.0, 0.0)


def test_mindestflotte_ist_die_erste_flotte_ueber_der_schwelle():
    # G = 40, 95 % = 38
    je = {2: (30.0, 0.1), 3: (37.0, 0.1), 4: (39.0, 0.1), 5: (37.5, 0.1)}
    assert ev.n_stern(je, 40.0, 0.95) == (4, False)


def test_knapp_an_der_flotte_selbst_oder_an_der_davor():
    assert ev.n_stern({2: (30.0, 0.1), 3: (38.1, 0.1)}, 40.0, 0.95) == (3, True)       # Abstand 0,1 < 2 · 0,1
    assert ev.n_stern({2: (37.9, 0.1), 3: (39.5, 0.1)}, 40.0, 0.95) == (3, True)       # die Flotte davor liegt knapp darunter
    assert ev.n_stern({2: (37.0, 0.1), 3: (39.5, 0.1)}, 40.0, 0.95) == (3, False)


def test_genau_auf_der_schwelle_zaehlt():
    assert ev.n_stern({2: (38.0, 0.0)}, 40.0, 0.95) == (2, False)


def test_ohne_erreichte_schwelle_zaehlt_die_groesste_flotte_fuer_knapp():
    assert ev.n_stern({2: (30.0, 0.1), 12: (37.0, 0.1)}, 40.0, 0.95) == (None, False)
    assert ev.n_stern({2: (30.0, 0.1), 12: (37.9, 0.1)}, 40.0, 0.95) == (None, True)
    assert ev.stern_text(None, False) == "über 12" and ev.stern_text(3, True) == "3 (knapp)"


def test_anlage_aus_reglerwerten():
    a = ev.anlage("laden", "STRADDLE", 4, 8, True, ev.Annahmen(bloecke=9, plaetze_block=2, aufsetzen_s=35, behinderung=1.3))
    assert (a.n_fahrzeuge, a.plaetze_bruecke, a.fenster, a.stillstand) == (12, 8, 8, True)
    assert (a.n_bloecke, a.plaetze_block, a.fz_aufnehmen_ms, a.fz_absetzen_ms, a.behinderung) == (9, 2, 35_000, 35_000, 1.3)
    assert a.n_container == 500
    std = ev.anlage("loeschen", "ATT", 3, 4, False)
    assert std == an.Anlage(n_fahrzeuge=9)                      # Standard der App = Standard des Kerns


def test_annahmen_nennen_nur_abweichungen():
    assert ev.Annahmen().standard and ev.Annahmen().abweichungen() == []
    x = ev.Annahmen(behinderung=1.5, bloecke=12)
    assert not x.standard and x.abweichungen() == ["12 Blöcke", "Fahrzeit-Faktor 1,5"]


def test_jede_vorgerechnete_abweichung_ist_im_reglerbereich():
    for name, (feld, wert, text) in C.ANNAHMEN.items():
        assert text and not ev.Annahmen(**{feld: wert}).standard, name
        assert P.begrenzt(feld, wert) == wert, name


@pytest.mark.parametrize("key,roh,soll", [
    ("fahrzeuge", 1, 2), ("fahrzeuge", 99, 12), ("schwelle", 80, 90), ("plaetze", 5, None), ("variante", "AGV", None),
    ("aufsetzen_s", 23, 25), ("aufsetzen_s", 1, 10), ("behinderung", 1.2345, 1.2), ("behinderung", float("nan"), None),
    ("behinderung", float("inf"), 1.5), ("seed", -3, 0),
])
def test_adresszeile_wird_begrenzt(key, roh, soll):
    assert P.begrenzt(key, roh) == soll


def test_einzellauf_und_mittel_stimmen_ueberein():
    a = ev.anlage("loeschen", "ATT", 3, 4, False)
    x, y = ev.einzellauf(a, 4000), ev.einzellauf(a, 4001)
    m = ev.messe(a, (4000, 4001))
    assert m["u"] == pytest.approx((x.umschlag + y.umschlag) / 2)
    assert m["g"] == pytest.approx((x.g + y.g) / 2)
    assert m["warten"] == pytest.approx((x.warten + y.warten) / 2)
    assert m["anteil"] == pytest.approx((x.anteil + y.anteil) / 2)
    assert m["teile"]["anfahrt"] == pytest.approx((x.zerlegung["teile"]["anfahrt"] + y.zerlegung["teile"]["anfahrt"]) / 2)
    kurz = ev.messe(a, (4000, 4001), ausfuehrlich=False)
    assert kurz["u"] == m["u"] and "teile" not in kurz and kurz["verklemmt"] == 0


def test_pdf_ist_ein_pdf_und_verkraftet_sonderzeichen():
    inhalt = pdf.bericht("Titel – mit Strich", [("Betrieb", "Löschen")], [("ATT", "→ 30,1 ≥ 2")], ["„Text“ … −1"])
    assert inhalt.startswith(b"%PDF") and len(inhalt) > 800
    assert pdf.pdf_text("a – b → „c“") == 'a - b -> "c"'
