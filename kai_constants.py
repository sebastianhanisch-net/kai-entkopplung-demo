"""Konstanten: Reglerwerte, vorgerechnetes Raster, Namen, Farben und Presets."""

import tk_anlage as an

# Betrieb und Varianten
BETRIEBE = an.BETRIEBE
VARIANTEN = an.VARIANTEN
BETRIEB_NAME = {an.LOESCHEN: "Löschen (Schiff → Lager)", an.LADEN: "Laden (Lager → Schiff)"}
BETRIEB_KURZ = {an.LOESCHEN: "Löschen", an.LADEN: "Laden"}
VARIANTE_NAME = {an.ATT: "ATT / IGV ohne Hub", an.RAHMEN: "ATT mit Rahmen / Lift-IGV", an.STRADDLE: "Straddle Carrier"}
VARIANTE_KURZ = {an.ATT: "ATT", an.RAHMEN: "Rahmen", an.STRADDLE: "Straddle"}

# Regler
FZ_MIN, FZ_MAX, DEFAULT_FZ = 2, 12, 3                 # Fahrzeuge je Brücke
FLOTTEN = tuple(range(FZ_MIN, FZ_MAX + 1))
PLAETZE = (4, 6, 8, 12)                                # Plätze je Brücke; beim Laden zugleich das Auftragsfenster
DEFAULT_PLAETZE = 4
SCHWELLE_MIN, SCHWELLE_MAX, DEFAULT_SCHWELLE = 90, 98, 95   # Prozent der Brückengrenze
SEED_MAX, DEFAULT_SEED = 999999, 201

# Weitere Annahmen (Standard und Reglerbereiche)
BLOECKE = (6, 9, 12)
DEFAULT_BLOECKE = 6
UEBERGABEPLAETZE_MIN, UEBERGABEPLAETZE_MAX, DEFAULT_UEBERGABEPLAETZE = 1, 6, 4
AUFSETZEN_MIN, AUFSETZEN_MAX, AUFSETZEN_SCHRITT, DEFAULT_AUFSETZEN = 10, 40, 5, 20     # Sekunden, Straddle und Rahmen
BEHINDERUNG_MIN, BEHINDERUNG_MAX, BEHINDERUNG_SCHRITT, DEFAULT_BEHINDERUNG = 1.0, 1.5, 0.1, 1.2

# Messung (KERN.md, Abschnitt 10): 500 Container je Brücke, gezählt werden die Nummern 100 bis 399
N_CONTAINER, VORLAUF, NACHLAUF = 500, 100, 100
MESS_SEEDS = tuple(range(4000, 4100))                  # vorgerechnete Kurven
EIGENE_SEEDS = tuple(range(4000, 4020))                # Kurven mit geänderten Annahmen, auf Knopfdruck

# Abweichungen vom Standard, für die vorgerechnet ist (Experiment „Annahmen-Empfindlichkeit“): Name → (Feld, Wert, Text)
ANNAHMEN = {
    "bloecke=9": ("bloecke", 9, "9 statt 6 Blöcke"),
    "bloecke=12": ("bloecke", 12, "12 statt 6 Blöcke"),
    "plaetze_block=2": ("plaetze_block", 2, "2 statt 4 Übergabeplätze je Block"),
    "plaetze_block=6": ("plaetze_block", 6, "6 statt 4 Übergabeplätze je Block"),
    "aufsetzen=10": ("aufsetzen_s", 10, "Aufnehmen/Absetzen 10 statt 20 s"),
    "aufsetzen=40": ("aufsetzen_s", 40, "Aufnehmen/Absetzen 40 statt 20 s"),
    "behinderung=1.0": ("behinderung", 1.0, "Fahrzeit-Faktor 1,0 statt 1,2"),
    "behinderung=1.5": ("behinderung", 1.5, "Fahrzeit-Faktor 1,5 statt 1,2"),
}

# Beim Laden zusätzlich zwei Annahmen zugleich: mehr Blöcke (je ein Stapelkran) und mehr Plätze je Brücke (ohne Stillstände)
KOMBI_BLOECKE = (9, 12)
KOMBI_PLAETZE = (6, 8, 12)

# Teile der Zerlegung (KERN.md; Reihenfolge wie im Ablauf)
TEIL_NAME = {
    "loeschen": {"anfahrt": "Leerfahrt zur Brücke", "bruecke": "an der Brücke (Warten und Übergabe)", "fahrt_block": "Fahrt zum Block",
                 "am_block": "am Block (Warten und Übergabe)"},
    "laden": {"anfahrt": "Leerfahrt zum Block", "warten_kran": "Warten auf den Stapelkran", "block": "Übergabe am Block",
              "rueckfahrt": "Fahrt zur Brücke", "bruecke": "an der Brücke (Warten und Übergabe)"},
}
TEIL_FARBE = {"anfahrt": "#9ecae9", "bruecke": "#f2a65a", "fahrt_block": "#4c78a8", "am_block": "#b279a2", "warten_kran": "#c44e52",
              "block": "#b279a2", "rueckfahrt": "#4c78a8"}

VARIANTE_FARBE = {an.ATT: "#c4652f", an.RAHMEN: "#6f52b5", an.STRADDLE: "#1f7a6d"}
FARBE_GRENZE = "#7f7f7f"

# Presets: Werte wie die Regler; fehlende Regler bedeuten Standard (Zahlen in den Hilfetexten: Mittel über 100 Zufalls-Seeds, tests/test_claims.py)
PRESETS = {
    "Löschen: ATT gegen Straddle": {"betrieb": "loeschen", "variante": "ATT", "vergleich": "STRADDLE", "fahrzeuge": 3, "plaetze": 4},
    "Löschen: ATT mit Rahmen": {"betrieb": "loeschen", "variante": "RAHMEN", "vergleich": "ATT", "fahrzeuge": 3, "plaetze": 4},
    "Laden mit 4 Plätzen": {"betrieb": "laden", "variante": "ATT", "vergleich": "STRADDLE", "fahrzeuge": 6, "plaetze": 4},
    "Laden mit 12 Plätzen": {"betrieb": "laden", "variante": "ATT", "vergleich": "STRADDLE", "fahrzeuge": 6, "plaetze": 12},
}
PRESET_HELP = {
    "Löschen: ATT gegen Straddle": "Drei Fahrzeuge je Brücke, vier Plätze. Im Mittel erreicht das Straddle 98 % der Brückengrenze, das ATT 75 %.",
    "Löschen: ATT mit Rahmen": "Dasselbe Fahrzeug einmal mit und einmal ohne Übergaberahmen am Block.",
    "Laden mit 4 Plätzen": "Sechs Fahrzeuge je Brücke, vier Plätze: Alle drei Bauarten liegen im Mittel zwischen 28,8 und 29,4 Containern je Brückenstunde.",
    "Laden mit 12 Plätzen": "Wie vorher, aber 12 Plätze je Brücke (dafür wurde keine passende Quelle gefunden, ein Gedankenversuch).",
}
