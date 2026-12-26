# Wie viele Fahrzeuge braucht eine Brücke? – Streamlit-Demo

**[→ Demo live ausprobieren](https://sebastianhanisch-kai-entkopplung-demo.streamlit.app/)**

Erstes Stück der Reihe zum Containerterminal. Am Kai bringen Fahrzeuge die Container zwischen den Containerbrücken und den Stapelkränen des Lagers
hin und her. Die Demo vergleicht drei Bauarten, die sich darin unterscheiden, **wo Kran und Fahrzeug sich gleichzeitig treffen müssen**, und misst,
wie viele Fahrzeuge je Brücke dafür nötig sind.

**Alle Anlagenwerte sind angenommen. Das Modell ist nicht validiert; nichts davon ist an einem Terminal gemessen.** Die Zahlen zeigen, wie sich
dieses Modell verhält.

## Warum dieses Problem

Eine Containerbrücke, die auf den Transport an Land wartet, schlägt in dieser Zeit nichts um. Mehr Fahrzeuge helfen, aber nur so lange, wie die
Brücke am Fahrzeugmangel hängt; danach bremsen andere Teile des Ablaufs, etwa das Warten auf den Stapelkran oder die Bereitstellung unter der Brücke. Die Demo zeigt, wie sich Fahrzeugzahl, Bauart,
Plätze und weitere Annahmen in diesem Modell auf den Umschlag auswirken und woraus ein Transport besteht (Zeitanteile, keine getrennten Ursachen).

## Modell

Drei Brücken, sechs Blöcke mit je einem Stapelkran, ein gemeinsamer Pool von Fahrzeugen („Fahrzeuge je Brücke“ mal drei). Je Lauf nur Löschen
(Schiff → Lager) oder nur Laden (Lager → Schiff). Jeder Container braucht die Brücke für eine zufällige Zeit auf der Schiffsseite und für eine
Übergabe an Land: beim Löschen in dieser Reihenfolge, beim Laden umgekehrt. Ereignisgesteuert, Zeit in ganzen Millisekunden.

| Bauart | an der Brücke | am Block |
|---|---|---|
| ATT (Terminal-Zugmaschine ohne eigenes Hubwerk); auch IGV/AGV ohne Hub | Brücke setzt direkt auf das wartende Fahrzeug oder nimmt von ihm | Stapelkran hebt direkt vom oder auf das wartende Fahrzeug |
| ATT mit Übergaberahmen; auch Lift-IGV/Lift-AGV | wie ATT | Fahrzeug stellt ab oder holt auf einem Rahmen; die Übergabe braucht Kran und Fahrzeug nicht gleichzeitig |
| Straddle Carrier | Brücke setzt auf den Boden ab oder nimmt von dort, das Fahrzeug hebt selbst | wie mit Übergaberahmen |

Warten kann auch mit Rahmen und beim Straddle entstehen, etwa wenn beim Löschen kein Platz am Block frei ist oder beim Laden der Container noch fehlt.

### IGVs und AGVs

Den Weg zwischen Brücke und Lager übernehmen in manchen Terminals fahrerlose **IGVs** (Intelligent Guided Vehicles). Im Terminal Nansha
(Guangzhou) etwa navigieren sie ohne Magnetmarken im Boden, per Satellit, Laser und visueller Navigation, und an beiden Enden werden sie von Kränen be- und entladen
([People's Daily, 2023](https://regional.chinadaily.com.cn/Qiushi/2023-02/24/c_861248.htm)). Navigation, Fahrspuren und Verkehr kommen in diesem Modell nicht vor. Ein IGV oder AGV ohne Hubwerk
entspricht hier deshalb dem **ATT**. Setzt ein fahrerloses Fahrzeug am Block selbst auf Ablagen ab und holt dort ab (Lift-AGV,
[PEMA 2018](https://www.pema.org/wp-content/uploads/2022/09/PEMA-IP15-ASC-Performance.pdf); ein IGV mit solchem Hubwerk ebenso), entspricht es dem **ATT mit Übergaberahmen**. Gerechnet wird dabei mit denselben
angenommenen Fahr- und Handhabungszeiten; was ein IGV davon unterscheidet, zeigt die Demo nicht.

Zwei Regeln, für alle Bauarten gleich: Ein freies Fahrzeug (das am längsten freie zuerst) geht zu der Brücke mit den wenigsten Containern unterwegs,
bei Gleichstand zu der mit der kürzeren Leerfahrt (beim Löschen zur Brücke, beim Laden zum Block ihres nächsten Containers) und dann zu der mit
der kleineren Nummer (F1). Ein Stapelkran nimmt von den Aufträgen, die er beginnen kann, den, der am
längsten wartet (K1). Beim Laden darf je Brücke höchstens so viele Container voraus bestellt sein, wie sie Plätze hat. Die wichtigsten Werte (Fahrzeiten, Brückenzeiten, Stapelkran) stehen im
Expander „📐 Modellbeschreibung (Skizze)“ der App und in `tk_anlage.py`.

**Gemessen** wird je Brücke an 500 Containern der Umschlag in Containern je Brückenstunde für die Container 101 bis 400. Die **Brückengrenze G** ist
derselbe Wert, wenn keine Brücke je warten müsste; sie folgt allein aus den gezogenen Brückenzeiten. Die **Mindestflotte** zu einer Schwelle ist die
kleinste Flotte je Brücke (2 bis 12), deren Mittel mindestens diesen Anteil von G erreicht; „knapp“ heißt, dass an ihr oder eine Stufe darunter
weniger als zwei Standardfehler Abstand zur Schwelle liegen.

## Befunde (gemessen im Modell)

Mittel über 100 Zufalls-Seeds (4000 bis 4099), 6 Blöcke, 4 Übergabeplätze je Block, ohne Brückenstillstände, soweit nichts anderes dasteht. Die
Standardfehler des Umschlags liegen höchstens bei 0,11 Containern je Brückenstunde. G = 40,04 (mit Stillständen 38,64).

**Umschlag nach Fahrzeugen je Brücke**

| Fall | Bauart | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 10 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|
| Löschen, 4 Plätze | ATT | 24,8 | 30,1 | 33,4 | 35,5 | 36,9 | 37,9 | 38,6 | 39,5 | 39,9 |
| | ATT mit Rahmen | 35,6 | 38,2 | 39,2 | 39,6 | 39,9 | 40,0 | 40,0 | 40,0 | 40,0 |
| | Straddle | 37,7 | 39,2 | 39,7 | 39,9 | 40,0 | 40,0 | 40,0 | 40,0 | 40,0 |
| Laden, 4 Plätze | ATT | 21,9 | 26,3 | 28,8 | 28,8 | 28,8 | 28,8 | 28,8 | 28,8 | 28,8 |
| | ATT mit Rahmen | 21,7 | 26,5 | 29,4 | 29,4 | 29,4 | 29,4 | 29,4 | 29,4 | 29,4 |
| | Straddle | 23,6 | 28,7 | 28,9 | 28,9 | 28,9 | 28,9 | 28,9 | 28,9 | 28,9 |
| Laden, 12 Plätze | ATT | 21,9 | 26,3 | 28,8 | 30,7 | 32,0 | 33,2 | 34,0 | 35,4 | 36,4 |
| | ATT mit Rahmen | 21,7 | 26,5 | 29,4 | 31,3 | 32,8 | 34,0 | 34,9 | 36,3 | 37,4 |
| | Straddle | 23,6 | 30,1 | 34,1 | 36,5 | 37,2 | 37,3 | 37,3 | 37,3 | 37,3 |

* **Löschen:** Das Straddle schafft mit 2 Fahrzeugen je Brücke (37,7) und das ATT mit Rahmen mit 3 (38,2) etwa so viel wie das ATT mit 7 (37,9); die Mittel weichen dabei um weniger als 0,3 Container je Brückenstunde ab.
* **Laden, 4 Plätze:** Ab 4 Fahrzeugen je Brücke ändert sich der Umschlag um höchstens 0,04 Container je Brückenstunde: Bei 4 Plätzen sind je Brücke
  höchstens 4 Container bestellt, weitere Fahrzeuge bleiben ohne Auftrag. Alle drei Bauarten liegen dann 10,6 bis 11,2 Container je Brückenstunde
  unter G.
* **Laden, 12 Plätze:** Das Straddle erreicht mit 5 Fahrzeugen (36,5), was das ATT mit 12 schafft (36,4). Mit 12 Fahrzeugen liegt das ATT mit Rahmen
  knapp vor dem Straddle (37,4 gegen 37,3). Für mehr als 4 Plätze je Brücke wurde keine passende Quelle gefunden; diese Werte sind ein Gedankenversuch.

**Mindestflotte beim Löschen** (4 Plätze) nach der Schwelle in Prozent von G (* = knapp):

| Bauart | 90 | 91 | 92 | 93 | 94 | 95 | 96 | 97 | 98 |
|---|---|---|---|---|---|---|---|---|---|
| ATT | 6 | 6 | 6* | 7 | 7 | 8* | 8 | 9 | 10* |
| ATT mit Rahmen | 3 | 3 | 3 | 3 | 3 | 3* | 4 | 4 | 5* |
| Straddle | 2 | 2 | 2 | 2 | 2* | 3 | 3 | 3 | 4* |

Mit Brückenstillständen sind es beim Löschen bei 95 % für jede der vier Platzzahlen 7, 3 und 2
(ATT, Rahmen, Straddle).

**Beim Laden** erreicht mit 6 Blöcken kein Mittelwert 95 % von G (4 bis 12 Plätze, mit und ohne Stillstände, 2 bis 12 Fahrzeuge), und bei 4 Plätzen
auch keine der acht Einzelabweichungen unten. Bei 12 Plätzen mit Stillständen liegen ATT mit Rahmen (94,8 %) und Straddle (94,6 %) allerdings knapp
darunter: Ein anderer Satz Container kann die Schwelle erreichen. Innerhalb der geprüften Werte (4 bis 12 Plätze, bis 12 Fahrzeuge je Brücke) kommt
man erst mit mehr Blöcken (je ein Stapelkran) **und** mehr Plätzen zugleich über die Schwelle (ohne Stillstände). Der höchste Mittelwert liegt mit 12 Blöcken
und 6 Plätzen bei 95,9 bis 96,5 % und mit 9 Blöcken und 8 Plätzen bei 96,9 bis 97,6 % von G, also nur wenig darüber; mit 9 Blöcken und 6 Plätzen bleibt er
darunter (92,2 bis 93,1 %). Mit 12 Blöcken und 8 oder 12 Plätzen sowie mit 9 Blöcken und 12 Plätzen sind es mindestens 99,1 %:

| Blöcke und Plätze | ATT | ATT mit Rahmen | Straddle |
|---|---|---|---|
| 9 Blöcke, 6 Plätze | über 12 | über 12 | über 12 |
| 9 Blöcke, 8 oder 12 Plätze | 7 (knapp) | 7 | 4 |
| 12 Blöcke, 6, 8 oder 12 Plätze | 6 | 6 | 4 |

**Wer wartet auf wen?**

* Löschen, 3 Fahrzeuge je Brücke: Ein Fahrzeugspiel des ATT dauert im Mittel 359 s, davon 219 s am Block (Warten und Übergabe); die Brücken warten
  25 % der Zeit. Mit Rahmen sind es 283 s (79 s am Block) und 5 %, mit dem Straddle 276 s (111 s am Block) und 2 %.
* Löschen mit dem ATT, 8 statt 3 Fahrzeuge je Brücke: Die Brücken warten noch 4 % der Zeit (statt 25 %). Ein Fahrzeugspiel dauert dann 746 s (statt 359 s), davon 518 s am Block
  (statt 219 s) und 136 s an der Brücke (statt 47 s).
* Laden, 6 Fahrzeuge, 4 Plätze: Bei allen drei Bauarten ist „Warten auf den Stapelkran“ der größte Teil eines Containertransports (187, 213 und
  209 s); die Brücken warten 28, 27 und 28 % der Zeit.
* Laden, 6 Fahrzeuge, 12 Plätze: Die Brücken warten 20 % (ATT), 18 % (Rahmen) und 7 % (Straddle) der Zeit; der Umschlag ist 32,0, 32,8 und 37,2.
  Beim Straddle sind je Brücke im Mittel 11,8 Container unterwegs, beim ATT 6,0: Abgestellte Container zählen mit, ohne ein Fahrzeug zu binden.

**Annahmen-Empfindlichkeit** (Löschen, 4 Plätze, Schwelle 95 %, je eine Annahme allein geändert)

| Bauart | Mindestflotte im Standard | über die acht Abweichungen | größte Verschiebung durch |
|---|---|---|---|
| ATT | 8 | 5 bis 8 | 9 oder 12 statt 6 Blöcke (jeder mit eigenem Stapelkran): 5 |
| ATT mit Rahmen | 3 | 3 bis 5 | 2 statt 4 Übergabeplätze je Block: 5 |
| Straddle | 3 | 2 bis 4 | keine um mehr als 1; nach oben nur 2 statt 4 Übergabeplätze je Block (4), vier andere ergeben 2 |

Die acht Abweichungen: 9 oder 12 Blöcke, 2 oder 6 Übergabeplätze, Aufnehmen/Absetzen 10 oder 40 s, Fahrzeit-Faktor 1,0 oder 1,5. Beim Löschen
sind Kombinationen nicht geprüft.

**Regler, die nicht immer wirken**

* Plätze je Brücke ändern beim Löschen mit dem ATT (mit oder ohne Rahmen) nichts. Beim Straddle sind es höchstens 0,7 Container je Brückenstunde.
* 2 oder 6 statt 4 Übergabeplätze je Block ändern beim Löschen mit dem ATT und beim Laden mit allen drei Bauarten den mittleren Umschlag um höchstens
  0,02 Container je Brückenstunde (6 Blöcke, 4 Plätze je Brücke). Beim Löschen mit Rahmen und Straddle wirken sie deutlich.
* Die Zeit zum Aufnehmen und Absetzen durch das Fahrzeug wirkt beim ATT nicht (es hebt nicht selbst).

## Zahl → Test

| Aussage | Test in `tests/test_claims.py` |
|---|---|
| G | `test_brueckengrenze` |
| Umschlagtabelle | `test_umschlagtabelle` (neun Zeilen) |
| Standardfehler | `test_standardfehler_bleiben_klein` |
| Straddle 2 und Rahmen 3 wie ATT 7 | `test_straddle_und_rahmen_mit_wenigen_fahrzeugen_wie_att_mit_sieben` |
| Laden, 4 Plätze, ab 4 Fahrzeugen | `test_laden_mit_vier_plaetzen_ab_vier_fahrzeugen_kein_zuwachs` |
| Laden, 12 Plätze, Straddle 5 wie ATT 12 | `test_laden_mit_zwoelf_plaetzen_straddle_mit_fuenf_wie_att_mit_zwoelf` |
| Mindestflotte nach Schwelle, knappe Zellen; bei 95 % mit Stillständen | `test_mindestflotte_ueber_die_schwellen`, `test_knappe_zellen_der_schwellentabelle`, `test_mindestflotten_bei_95_prozent` |
| Laden erreicht 95 % mit 6 Blöcken und bei den Einzelabweichungen nicht | `test_laden_erreicht_95_prozent_in_keiner_gemessenen_einstellung` |
| Laden, 12 Plätze mit Stillständen, knapp unter 95 % | `test_laden_mit_stillstaenden_und_zwoelf_plaetzen_knapp_unter_95` |
| Straddle 2 und Rahmen 3 weichen vom ATT 7 um weniger als 0,3 ab | `test_straddle_und_rahmen_weichen_vom_att_mit_sieben_um_weniger_als_0_3_ab` |
| Laden mit mehr Blöcken und Plätzen | `test_laden_mit_mehr_bloecken_und_plaetzen_zugleich`, `test_laden_mit_mehr_bloecken_und_plaetzen_nur_bei_beidem_deutlich_ueber_95` |
| Wer wartet auf wen | `test_loeschen_mit_drei_fahrzeugen_wer_wartet`, `test_loeschen_att_mit_acht_statt_drei_fahrzeugen`, `test_laden_mit_sechs_fahrzeugen_wer_wartet` |
| Annahmen-Empfindlichkeit | `test_mindestflotte_je_annahme` |
| Regler ohne Wirkung | `test_plaetze_je_bruecke_beim_loeschen_nur_beim_straddle`, `test_uebergabeplaetze_je_block_wirken_beim_loeschen_mit_rahmen_und_straddle`, `test_aufnehmen_und_absetzen_wirkt_beim_att_nicht` |
| Texte der Schnellstart-Knöpfe | `test_preset_hilfen` |
| Keine verklemmten Läufe | `test_keine_verklemmten_laeufe_in_der_vorrechnung` |
| Zweites Maß (Zeile in den Grenzen; Spanne im Grundraster und bei den Einzelabweichungen) | `tests/test_massprobe.py` gegen `massprobe.json` (`test_abstand_in_den_grundeinstellungen`, `test_abstand_bei_den_einzelabweichungen_groesser_als_im_grundraster`) |

Die Tests lesen die vorgerechneten Werte (`precomputed.json`); `tests/test_precomputed.py` rechnet eine Auswahl davon neu und vergleicht.

## Ehrliche Grenzen

| Was das Modell annimmt oder weglässt | Was daraus folgt |
|---|---|
| Keine Betriebsdaten: Zeiten, Wege und Häufigkeiten sind angenommen | Keine Aussage darüber, was ein bestimmtes Terminal leistet |
| Kein Verkehr: Fahrzeuge fahren durcheinander hindurch, nur ein pauschaler Zeitfaktor | Mit echten Behinderungen dürften mehr Fahrzeuge nötig sein; wie viele, ist nicht untersucht |
| Keine Landseite: keine Lkw oder Züge an denselben Stapelkränen | Mit Landverkehr wäre der Umschlag vermutlich niedriger |
| Ein Container je Fahrt, entweder Löschen oder Laden | Doppelhub und Doppelspiel fehlen |
| Zufällige Stellplätze, kein Stauplan, kein Umstapeln | Die Arbeit des Stapelkrans ist vereinfacht |
| Keine Ausfälle von Fahrzeugen oder Stapelkränen, kein Laden der Batterien | Reserven dafür fehlen in der Mindestflotte |
| Nur eine Regel je Fahrzeug und Kran | Eine bessere Zuteilung könnte mit weniger Fahrzeugen auskommen |
| Die Schwelle ist eine Setzung | Nah an der Schwelle kann die Mindestflotte um ein Fahrzeug kippen |
| Das Maß mittelt über die drei Brücken | Misst man stattdessen, bis die letzte Brücke fertig ist (Brückengrenze ebenso), liegt der Umschlag in den 528 vorgerechneten Grundeinstellungen (4 bis 12 Plätze, mit und ohne Stillstände) 0,5 bis 3,2 % niedriger, bei den acht Einzelabweichungen 0,5 bis 7,2 %; wo Bauarten mehr als 0,1 Container je Brückenstunde auseinanderliegen, bleibt ihre Reihenfolge dort gleich. Bei der Schwelle 95 % ändert sich die Mindestflotte in 13 von 114 vorgerechneten Kurven um ein Fahrzeug, jedes Mal an einer als „knapp“ geführten Stelle (ATT beim Löschen mit 4 Plätzen: 7 statt 8). Bei anderen Schwellen kann der Unterschied größer sein |
| Mehr als 4 Plätze je Brücke | Dafür wurde keine passende Quelle gefunden; die Werte sind ein Gedankenversuch |

Die Zeiten und Wege sind keiner Quelle entnommen, und die Ergebnisse sind nicht gegen eine Veröffentlichung nachgestellt.

## Verifikation

* **Handfälle und Grenzfälle** (`tests/test_kern_ablauf.py`): einzelne Container von Hand nachgerechnet; ohne Wege und Kranzeit trifft der Lauf in den geprüften Grenzfällen G exakt.
* **Protokollprüfer** (`tk_pruefer.py`): liest nur das Ablaufprotokoll (Kapazitäten, Ladefolge, Fahrzeiten); elf absichtlich verfälschte Protokolle (weggelassene, verschobene oder doppelte Sätze) fallen auf.
* **Zweiter Rechenweg** (`tests/test_oracle_kai_entkopplung.py`): eigener Zufallsgenerator und eigene Brückengrenze, Zeiten von Hand, Abläufe mit einer
  Brücke, einem Fahrzeug und einem Block per Rekursion (nur ATT: Löschen mit und ohne Kranzeit, Laden), Umschlag und Wartezeit allein aus den Fertigzeiten,
  Mindestflotte für alle 48 Kurven und neun Schwellen.
* **Zweite Umsetzung:** Vor der Übernahme wurde der Kern mit einer zweiten, nur nach der Kernbeschreibung gebauten Umsetzung verglichen (6 084 Läufe:
  Abläufe, Umschlag und G ohne Abweichung; Wartezeit und Zerlegung nicht verglichen). Diese Umsetzung liegt nicht in diesem Repo und wird von den Tests nicht wiederholt. Beide sind KI-gestützt entstanden;
  Übereinstimmung heißt, dass der Code tut, was die Beschreibung sagt, nicht dass die Beschreibung einen Betrieb trifft.
* **Little-Probe:** Transporte unterwegs geteilt durch die Dauer je Transport liegt in allen 528 Grundeinstellungen höchstens 2 % neben dem Umschlag.
* **Fester Ablauf:** Prüfsummen der Protokolle von 15 Läufen (`tests/test_protokoll_stand.py`).
* **Draufsicht:** Szene gegen das Protokoll geprüft (`tests/test_kern_szene.py`), das Zeichenskript mit Node (`tests/test_kern_draufsicht_node.py`,
  ohne Node übersprungen).
* **Oberfläche:** AppTest (Knöpfe, Regler, Auswahlen, Adresszeile), Presets, Layout, Verdikte als reine Funktionen.

## Dateistruktur

| Datei | Zweck |
|---|---|
| `app.py` | Streamlit-App |
| `kai_constants.py` | Regler, Annahmen, Presets, Farben |
| `kai_evaluation.py` | Einzellauf, Mittel, Mindestflotte, Verdikt-Texte |
| `kai_visualization.py` | Plotly-Abbildungen |
| `kai_presets.py` | Permalink, Schnellstart, Zufalls-Seed |
| `kai_pdf_export.py` | PDF-Bericht |
| `kai_layout.py` | Fester Kopf |
| `tk_zufall.py`, `tk_anlage.py` | Zufall (SplitMix64), Anlage, Geometrie, Containerdaten |
| `tk_sim.py`, `tk_regeln.py` | Ereignisschleife und Regeln |
| `tk_protokoll.py`, `tk_masse.py`, `tk_pruefer.py` | Ablaufprotokoll, Maße, Prüfer |
| `tk_szene.py`, `tk_draufsicht.html` | Draufsicht: Protokoll → Zeitleisten, Zeichnen im Browser |
| `modul_frisch.py` | Neu laden nach einem Update |
| `precomputed.json`, `generate_precomputed.py` | Vorgerechnete Kurven (1254 Einstellungen × 100 Zufalls-Seeds) |
| `massprobe.json`, `generate_massprobe.py` | Dieselben Einstellungen im zweiten Maß (bis die letzte Brücke fertig ist) |
| `tools/kern_abgleich.py` | Kopie des Kerns mit der Quelle vergleichen (nur dort, wo die Quelle liegt) |
| `tools/protokoll_pruefsummen.py` | Prüfsummen der Protokolle fester Läufe |
| `tests/` | siehe Verifikation |

Die `tk_`-Dateien und die `test_kern_*`-Tests sind unveränderte Kopien aus der gemeinsamen Quelle der Reihe (`tests/test_kern_kopie.py`).

## Bewusst nicht umgesetzt

Verkehr und Kollisionen der Fahrzeuge, die Landseite, Doppelspiel, Stauplan und Umstapeln, Ausfälle, Batterieladen und weitere Zuteilungsregeln. Jeder
dieser Punkte würde die Anlage so weit verändern, dass die Frage dieses Stücks (Bauart und Flotte) nicht mehr allein zu sehen wäre.

## Lokal ausführen

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

Die Kurven neu vorrechnen (dauert auf 8 Kernen eine Weile, nicht gemessen): `python generate_precomputed.py 8`.

## Tests ausführen

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

Gebaut mit Streamlit, Plotly, NumPy und fpdf2.

---

Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html).
