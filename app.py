"""Wie viele Fahrzeuge braucht eine Brücke? - Entkopplung am Kai, interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Ereignisdiskretes Modell der Seeseite eines Containerterminals (Brücken, Fahrzeuge, Stapelkräne). Alle Anlagenwerte sind Annahmen;
das Modell ist nicht validiert. Kern: tk_*.py (Kopie aus der gemeinsamen Quelle der Reihe), Seite und Auswertung: kai_*.py.

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden

import kai_constants as C
import kai_evaluation as ev
import kai_visualization as vis
from kai_layout import dunkles_design, kopf_css
from kai_pdf_export import bericht
from kai_presets import (
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    randomize_seed,
    sidebar_presets,
    sync_query_params,
)
import tk_szene

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

komma = ev.komma

st.set_page_config(page_title="Entkopplung am Kai – Sebastian Hanisch", layout="wide")


@st.cache_resource(show_spinner=False)
def _vorgerechnet():
    return ev.lade_precomputed()


@st.cache_data(show_spinner=False, max_entries=24)
def _lauf(betrieb, variante, fahrzeuge, plaetze, stillstand, annahmen, seed):
    """Ein Lauf, auf das eingedampft, was die Seite braucht (das Protokoll selbst wäre zu groß für den Zwischenspeicher)."""
    r = ev.einzellauf(ev.anlage(betrieb, variante, fahrzeuge, plaetze, stillstand, ev.Annahmen(**dict(annahmen))), seed)
    r.szene = None if r.verklemmt else tk_szene.szene(r.kopf, r.saetze)
    r.kopf, r.saetze = None, None
    return r


@st.cache_data(show_spinner=False, max_entries=24)
def _eigene_kurve(betrieb, variante, plaetze, stillstand, annahmen, _fortschritt=None):
    return ev.eigene_kurve(betrieb, variante, plaetze, stillstand, ev.Annahmen(**dict(annahmen)), fortschritt=_fortschritt)


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in kai_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("🏗️ Wie viele Fahrzeuge braucht eine Brücke?")
st.markdown(
    """
Am Kai eines Containerterminals bringen **Fahrzeuge** die Container zwischen den **Containerbrücken** und den **Stapelkränen** des Lagers hin und her.
Kommt dieser Transport nicht nach, wartet die Brücke. Die Demo vergleicht drei Bauarten, die sich darin unterscheiden, **wo Kran und Fahrzeug sich
gleichzeitig treffen müssen**, und misst, wie viele Fahrzeuge je Brücke dafür nötig sind. Alle Anlagenwerte sind **angenommen**; nichts davon ist an
einem Terminal gemessen oder geprüft. Erstes Stück der Reihe zum Containerterminal.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/fahrzeuge-am-kai-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Am Kai bringen Fahrzeuge die Container zwischen dem Schiffskran und dem Lagerkran hin und her. Müssen Kran und Fahrzeug bei der Übergabe gleichzeitig da sein, wartet oft einer auf den anderen. Ein Zwischenplatz, etwa ein Gestell am Lager, hilft dagegen: Der eine stellt ab, der andere holt später ab. Die Demo vergleicht drei Bauarten von Fahrzeugen und zählt, wie viele je Schiffskran nötig sind. Beim Entladen spart der Zwischenplatz Fahrzeuge. Beim Beladen bringt er wenig, solange jeder Kran nur wenige Container vorab bestellen darf. Die Anlage ist erfunden, alle Werte sind angenommen.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/fahrzeuge-am-kai-erklaert.html)
        """
    )
# erklaerseite:einfach:end

with st.expander("So funktioniert die Anlage", expanded=True):
    st.markdown(
        """
Drei Brücken arbeiten ein Schiff ab, je Betriebsart nur **Löschen** (Schiff → Lager) oder nur **Laden** (Lager → Schiff). Eine Brücke braucht für jeden
Container eine Zeit auf der **Schiffsseite** (zufällig, die Brücke ist dabei beschäftigt) und eine **Übergabe** an Land: beim Löschen in dieser
Reihenfolge, beim Laden umgekehrt. Das Lager besteht aus Blöcken mit je einem **Stapelkran**; jeder Container hat einen zufällig gezogenen Platz.

| Bauart | an der Brücke | am Block |
|---|---|---|
| **ATT** (Terminal-Zugmaschine ohne eigenes Hubwerk); auch IGV/AGV ohne Hub | Brücke setzt direkt auf das wartende Fahrzeug oder nimmt von ihm | Stapelkran hebt direkt vom oder auf das wartende Fahrzeug |
| **ATT mit Übergaberahmen**; auch Lift-IGV/Lift-AGV | wie ATT | Fahrzeug stellt den Container auf einem Rahmen ab oder holt ihn dort; die Übergabe braucht Kran und Fahrzeug nicht gleichzeitig |
| **Straddle Carrier** | Brücke setzt auf den Boden ab (oder nimmt von dort), das Fahrzeug hebt selbst | wie mit Übergaberahmen |

Warten kann auch mit Rahmen und beim Straddle entstehen, etwa wenn beim Löschen kein Platz am Block frei ist oder beim Laden der Container noch fehlt.

**Und IGVs?** Den Weg zwischen Brücke und Lager übernehmen in manchen Terminals fahrerlose **IGVs** (Intelligent Guided Vehicles). Im Terminal Nansha
(Guangzhou) etwa navigieren sie ohne Magnetmarken im Boden, per Satellit, Laser und visueller Navigation, und an beiden Enden werden sie von Kränen be- und entladen
([People's Daily, 2023](https://regional.chinadaily.com.cn/Qiushi/2023-02/24/c_861248.htm)). Navigation, Fahrspuren und Verkehr kommen in diesem Modell nicht vor. Ein IGV oder AGV ohne Hubwerk
entspricht hier deshalb dem **ATT**. Setzt ein fahrerloses Fahrzeug am Block selbst auf Ablagen ab und holt dort ab (Lift-AGV,
[PEMA 2018](https://www.pema.org/wp-content/uploads/2022/09/PEMA-IP15-ASC-Performance.pdf); ein IGV mit solchem Hubwerk ebenso), entspricht es dem **ATT mit Übergaberahmen**. Gerechnet wird dabei mit denselben
angenommenen Fahr- und Handhabungszeiten; was ein IGV davon unterscheidet, zeigt die Demo nicht.

**Zwei Regeln, für alle Bauarten gleich:** Ein freies Fahrzeug (das am längsten freie zuerst) geht zu der Brücke mit den wenigsten Containern unterwegs,
bei Gleichstand zu der mit der kürzeren
Leerfahrt (beim Löschen zur Brücke, beim Laden zum Block ihres nächsten Containers; Regel F1). Ein Stapelkran nimmt von den Aufträgen, die er beginnen kann, den, der am längsten wartet (Regel K1). Beim Laden
darf eine Brücke höchstens so viele Container voraus bestellt haben, wie sie Plätze hat. Die Fahrzeuge bilden **einen gemeinsamen Pool**; „Fahrzeuge je Brücke“
mal drei ist seine Größe.

**Gemessen** wird der **Umschlag** in Containern je Brückenstunde, im eingeschwungenen Betrieb (je Brücke 500 Container, gezählt die Nummern 101 bis 400).
Die **Brückengrenze** ist derselbe Wert, wenn keine Brücke je auf etwas warten müsste.
        """
    )

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Anlage")
    betrieb = st.radio("Betrieb", C.BETRIEBE, key="betrieb", format_func=C.BETRIEB_NAME.get)
    variante = st.selectbox("Bauart", C.VARIANTEN, key="variante", format_func=C.VARIANTE_NAME.get)
    vergleich = st.selectbox("Zum Vergleich daneben", C.VARIANTEN, key="vergleich", format_func=C.VARIANTE_NAME.get,
                             help="Bekommt dieselben Container und dieselben Zeiten der Brücke. Gleiche Wahl wie oben: nur ein Feld.")
    fahrzeuge = st.slider("Fahrzeuge je Brücke", *bounds("fahrzeuge"), key="fahrzeuge",
                          help="Der Pool aller Fahrzeuge ist dreimal so groß; jedes Fahrzeug kann jede Brücke bedienen.")
    plaetze = st.select_slider("Plätze je Brücke", C.PLAETZE, key="plaetze",
                               help="Spuren (ATT) bzw. Bodenplätze (Straddle). Beim Laden darf eine Brücke höchstens so viele Container voraus "
                                    "bestellt haben. Beim Löschen wirkt der Wert nur beim Straddle: Beim ATT, mit oder ohne Rahmen, ändert er nichts. "
                                    "Für mehr als 4 Plätze wurde keine passende Quelle gefunden: ein Gedankenversuch.")
    stillstand = st.toggle("Brückenstillstände", key="stillstand",
                           help="Bei 1 % der Container steht die Brücke zusätzlich, im Mittel 330 s (Häufigkeit und Dauer angenommen).")
    schwelle = st.slider("Schwelle für die Mindestflotte (%)", *bounds("schwelle"), key="schwelle",
                         help="Wie nah an der Brückengrenze soll der mittlere Umschlag sein? Die Schwelle ist eine Setzung, keine Norm.")
    with st.expander("Weitere Annahmen"):
        bloecke = st.select_slider("Stapelblöcke", C.BLOECKE, key="bloecke",
                                   help="Jeder Block hat einen Stapelkran: Mehr Blöcke heißt auch mehr Kräne. Zusätzliche Blöcke liegen rechts neben den "
                                        "vorhandenen; die Wege werden dadurch im Mittel länger.")
        plaetze_block = st.slider("Übergabeplätze je Block", *bounds("plaetze_block"), key="plaetze_block",
                                  help="Spürbar beim Löschen mit Rahmen und Straddle. Beim Löschen mit dem ATT und beim Laden ändern 2 oder 6 statt "
                                       "4 Plätze den mittleren Umschlag um höchstens 0,02 Container je Brückenstunde (gemessen mit 6 Blöcken und 4 Plätzen je Brücke).")
        aufsetzen_s = st.slider("Aufnehmen/Absetzen durch das Fahrzeug (s)", *bounds("aufsetzen_s"), key="aufsetzen_s",
                                step=C.AUFSETZEN_SCHRITT, help="Wirkt beim Straddle (an Brücke und Block) und beim Übergaberahmen (am Block).")
        behinderung = st.slider("Faktor auf die Fahrzeiten", *bounds("behinderung"), key="behinderung", step=C.BEHINDERUNG_SCHRITT,
                                format="%.1f", help="Pauschaler Aufschlag; Fahrzeuge behindern sich im Modell nicht wirklich.")
    st.markdown("**Containerliste dieses Laufs**")
    seed = st.number_input("Zufalls-Seed", *bounds("seed"), key="seed", step=1)
    st.button("🎲 Neue Containerlisten erzeugen", width="stretch", on_click=randomize_seed)
    st.caption("Ändert nur den einen Lauf (Draufsicht, Kennzahlen, Verlauf). Die Kurven weiter unten beruhen auf festen Zufalls-Seeds.")

sync_query_params({"betrieb": betrieb, "variante": variante, "vergleich": vergleich, "fahrzeuge": int(fahrzeuge), "plaetze": int(plaetze),
                   "stillstand": bool(stillstand), "schwelle": int(schwelle), "bloecke": int(bloecke), "plaetze_block": int(plaetze_block),
                   "aufsetzen_s": int(aufsetzen_s), "behinderung": round(float(behinderung), 1), "seed": int(seed)})

annahmen = ev.Annahmen(bloecke=int(bloecke), plaetze_block=int(plaetze_block), aufsetzen_s=int(aufsetzen_s),
                       behinderung=round(float(behinderung), 1))
annahmen_schluessel = (("bloecke", annahmen.bloecke), ("plaetze_block", annahmen.plaetze_block), ("aufsetzen_s", annahmen.aufsetzen_s),
                       ("behinderung", annahmen.behinderung))
zwei = vergleich != variante
gezeigt = [variante, vergleich] if zwei else [variante]

with st.spinner("Lauf wird gerechnet …"):
    laeufe = {v: _lauf(betrieb, v, int(fahrzeuge), int(plaetze), bool(stillstand), annahmen_schluessel, int(seed)) for v in gezeigt}

# --- Draufsicht ----------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🗺️ Draufsicht")
sichtbar = [v for v in gezeigt if laeufe[v].szene]
felder = [("%s, %d Fahrzeuge je Brücke" % (C.VARIANTE_NAME[v], fahrzeuge), laeufe[v].szene) for v in sichtbar]
if felder:
    beginn = ", ".join("%s nach %s h" % (C.VARIANTE_KURZ[v], komma(laeufe[v].szene["von_s"] / 3600, 1)) for v in sichtbar)
    st.caption("30 Minuten ab dem Zeitpunkt, an dem jede Brücke %d Container fertig hat (%s Betrieb)%s. "
               "Die Draufsicht rechnet nichts, sie spielt das Protokoll des Laufs ab. Die Zähler in den Feldern gelten nur für diesen Ausschnitt; "
               "die Kennzahlen darunter gelten für den ganzen gemessenen Teil."
               % (C.VORLAUF, beginn, "; beide Felder werden gleich schnell abgespielt" if len(felder) == 2 else ""))
    st.iframe(tk_szene.seite(felder, dunkles_design()), height="content")
else:
    st.warning("Keine Draufsicht: Der Lauf ist verklemmt.")

# --- Ergebnis dieses Laufs -------------------------------------------------------------------------------------------------------------------

st.markdown("## 🎯 Ergebnis dieses Laufs")
a, b = laeufe[variante], laeufe[vergleich] if zwei else None
zeit_name = "Spielzeit je Fahrzeug" if betrieb == "loeschen" else "Zeit je Containertransport"
spalten = st.columns(len(gezeigt))
for spalte, v in zip(spalten, gezeigt):
    r = laeufe[v]
    ref = b if (zwei and v == variante) else None
    with spalte:
        st.markdown("**%s**" % C.VARIANTE_NAME[v])
        if r.verklemmt:
            st.error("Verklemmt.")
            continue
        m1, m2 = st.columns(2)
        m3, m4 = st.columns(2)
        mit_ref = ref is not None and not ref.verklemmt
        m1.metric("Umschlag je Brückenstunde", komma(r.umschlag),
                  delta=("%+.1f" % (r.umschlag - ref.umschlag)).replace(".", ",") if mit_ref else None)
        m2.metric("Anteil der Brückengrenze", "%s %%" % komma(r.anteil), help="Brückengrenze dieses Laufs: %s Container je Brückenstunde." % komma(r.g))
        m3.metric("Brücken warten", "%s %%" % komma(100 * r.warten),
                  delta=("%+.1f Punkte" % (100 * (r.warten - ref.warten))).replace(".", ",") if mit_ref else None, delta_color="inverse")
        m4.metric(zeit_name, "%d s" % round(r.zerlegung["durchlauf"]),
                  delta="%+d s" % round(r.zerlegung["durchlauf"] - ref.zerlegung["durchlauf"]) if mit_ref else None, delta_color="inverse")

if zwei:
    st.caption("Veränderungen in der linken Spalte: gegen die Vergleichsbauart rechts.")
art_einzel, text_einzel = ev.verdict_einzel(C.VARIANTE_KURZ[variante], a, C.VARIANTE_KURZ[vergleich] if zwei else None, b)
getattr(st, art_einzel)(text_einzel)

st.markdown("### Verlauf")
reihen = [(C.VARIANTE_NAME[v], C.VARIANTE_FARBE[v], "solid", laeufe[v].fertigzeiten) for v in gezeigt if not laeufe[v].verklemmt]
reihen.append(("Brücke ohne Warten", C.FARBE_GRENZE, "dash", a.ideal))
st.plotly_chart(vis.verlauf(reihen), width="stretch", key="verlauf")
st.caption("Fertige Container aller drei Brücken über den ganzen Lauf. Der Abstand zur gestrichelten Linie ist das, was durch Warten verloren geht.")

kennzahlen = []
for v in gezeigt:
    r = laeufe[v]
    kennzahlen.append((C.VARIANTE_NAME[v], "verklemmt" if r.verklemmt else
                       "%s Container je Brückenstunde (%s %% der Grenze), Brücken warten %s %%, %s %d s"
                       % (komma(r.umschlag), komma(r.anteil), komma(100 * r.warten), zeit_name, round(r.zerlegung["durchlauf"]))))
einstellungen = [("Betrieb", C.BETRIEB_KURZ[betrieb]), ("Fahrzeuge je Brücke", int(fahrzeuge)), ("Plätze je Brücke", int(plaetze)),
                 ("Brückenstillstände", "an" if stillstand else "aus"), ("Weitere Annahmen", ", ".join(annahmen.abweichungen()) or "Standard"),
                 ("Zufalls-Seed", int(seed))]
st.download_button("📄 Bericht als PDF", data=bericht("Entkopplung am Kai", einstellungen, kennzahlen, [text_einzel]),
                   file_name="entkopplung_am_kai.pdf", mime="application/pdf", on_click="ignore")

st.markdown("---")

# --- Experiment 1: Flotte ------------------------------------------------------------------------------------------------------------------

daten = _vorgerechnet()
st.subheader("🔬 Wie viele Fahrzeuge?")
if annahmen.standard:
    st.caption("Mittel über %d feste Zufalls-Seeds je Punkt (vorgerechnet); die Fehlerbalken reichen zwei Standardfehler nach oben und unten. "
               "%s, %d Plätze je Brücke, Stillstände %s." % (len(C.MESS_SEEDS), C.BETRIEB_KURZ[betrieb], plaetze, "an" if stillstand else "aus"))
    kurven = {v: ev.kurve(daten, betrieb, v, int(plaetze), bool(stillstand)) for v in C.VARIANTEN}
else:
    st.caption("Für verstellte Annahmen (%s) ist nichts vorgerechnet. Auf Knopfdruck rechnet die App die gezeigten Bauarten mit nur %d Zufalls-Seeds "
               "je Punkt (gröber als sonst); das kann ein bis zwei Minuten dauern." % (", ".join(annahmen.abweichungen()), len(C.EIGENE_SEEDS)))
    kennung = (betrieb, tuple(gezeigt), int(plaetze), bool(stillstand), annahmen_schluessel)
    if st.button("Kurven für diese Annahmen rechnen"):
        st.session_state["eigene_kurven"] = kennung
    kurven = None
    if st.session_state.get("eigene_kurven") == kennung:
        balken = st.progress(0.0, text="Kurven werden gerechnet …")
        kurven = {}
        for i, v in enumerate(gezeigt):
            def fortschritt(n, i=i):
                balken.progress((i * len(C.FLOTTEN) + n) / (len(gezeigt) * len(C.FLOTTEN)), text="Kurven werden gerechnet …")

            kurven[v] = _eigene_kurve(betrieb, v, int(plaetze), bool(stillstand), annahmen_schluessel, _fortschritt=fortschritt)
        balken.empty()

if kurven is not None:
    st.plotly_chart(vis.flottenkurven(kurven, int(schwelle), int(fahrzeuge)), width="stretch", key="flotte")
    zeilen = ["| Bauart | Mindestflotte für %d %% | Umschlag bei %d Fahrzeugen je Brücke |" % (schwelle, fahrzeuge), "|---|---|---|"]
    for v, k in kurven.items():
        n, knapp = ev.stern_aus_kurve(k, int(schwelle))
        w = k[int(fahrzeuge)]
        zeilen.append("| %s | %s | %s |" % (C.VARIANTE_NAME[v], ev.stern_text(n, knapp),
                                            "%s ± %s" % (komma(w["u"]), komma(2 * w["se"])) if "u" in w else "verklemmt"))
    st.markdown("\n".join(zeilen))
    art, text = ev.verdict_flotte(kurven, int(schwelle), betrieb, C.VARIANTE_KURZ)
    getattr(st, art)(text)

st.markdown("---")

# --- Experiment 2: Zerlegung ---------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Wer wartet auf wen?")
if not annahmen.standard:
    st.info("Dieses und die beiden folgenden Experimente sind nur für die Standardannahmen vorgerechnet; die verstellten Annahmen wirken hier nicht.")
werte = {v: ev.kurve(daten, betrieb, v, int(plaetze), bool(stillstand))[int(fahrzeuge)] for v in C.VARIANTEN}
st.caption("%s, %d Fahrzeuge je Brücke, %d Plätze, Mittel über %d Zufalls-Seeds. %s"
           % (C.BETRIEB_KURZ[betrieb], fahrzeuge, plaetze, len(C.MESS_SEEDS),
              "Ein Fahrzeugspiel: von der Zuteilung bis das Fahrzeug wieder frei ist." if betrieb == "loeschen"
              else "Ein Containertransport: von der Zuteilung bis zum Ende der Übergabe an der Brücke."))
st.plotly_chart(vis.zerlegung(werte, betrieb), width="stretch", key="zerlegung")
zeilen = ["| Bauart | Brücken warten | Transporte gleichzeitig unterwegs | Dauer je Transport | Umschlag nach Little | gemessener Umschlag |",
          "|---|---|---|---|---|---|"]
for v, w in werte.items():
    zeilen.append("| %s | %s %% | %s | %d s | %s | %s |" % (C.VARIANTE_NAME[v], komma(100 * w["warten"]), komma(w["n_quer"], 2),
                                                          round(w["durchlauf"]), komma(w["little"]), komma(w["u"])))
st.markdown("\n".join(zeilen))
st.caption("Little: Umschlag = Transporte gleichzeitig unterwegs je Brücke geteilt durch die Dauer je Transport. Die beiden letzten Spalten werden "
           "getrennt berechnet; dass sie nahe beieinander liegen, ist eine Probe auf Rechenfehler.")
art, text = ev.verdict_warten(werte, betrieb, C.VARIANTE_KURZ)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 3: Tiefe -------------------------------------------------------------------------------------------------------------------

st.subheader("🔬 Tiefe der Bereitstellung")
st.caption("%s, %d Fahrzeuge je Brücke: Was bringen mehr Plätze unter der Brücke? Beim Laden dürfen damit auch mehr Container gleichzeitig unterwegs "
           "sein. Für mehr als 4 Plätze wurde keine passende Quelle gefunden." % (C.BETRIEB_KURZ[betrieb], fahrzeuge))
tiefen = {v: {p: ev.kurve(daten, betrieb, v, p, bool(stillstand))[int(fahrzeuge)]["u"] for p in C.PLAETZE} for v in C.VARIANTEN}
st.plotly_chart(vis.tiefe(tiefen, int(plaetze)), width="stretch", key="tiefe")
art, text = ev.verdict_tiefe(tiefen, C.VARIANTE_KURZ)
getattr(st, art)(text)

st.markdown("---")

# --- Experiment 4: Empfindlichkeit ----------------------------------------------------------------------------------------------------------

st.subheader("🔬 Annahmen-Empfindlichkeit")
st.caption("%s mit 4 Plätzen und ohne Stillstände (die Regler dafür wirken hier nicht), %d Fahrzeuge je Brücke: Wie ändert sich der Umschlag, wenn "
           "eine Annahme allein abweicht? Die Balken zeigen die Änderung gegen den Standard in Containern je Brückenstunde." % (C.BETRIEB_KURZ[betrieb], fahrzeuge))
standard = {v: ev.kurve(daten, betrieb, v, C.DEFAULT_PLAETZE, False) for v in C.VARIANTEN}
abweichend = {name: {v: ev.kurve_aus(daten["annahmen"][ev.annahme_schluessel(name, betrieb, v)]) for v in C.VARIANTEN} for name in C.ANNAHMEN}
st.plotly_chart(vis.empfindlich([(C.ANNAHMEN[name][2], {v: k[v][int(fahrzeuge)]["u"] - standard[v][int(fahrzeuge)]["u"] for v in C.VARIANTEN})
                                 for name, k in abweichend.items()]), width="stretch", key="empfindlich")
spannen = {}
for v in C.VARIANTEN:
    std = ev.stern_aus_kurve(standard[v], int(schwelle))[0]
    alle = [std] + [ev.stern_aus_kurve(k[v], int(schwelle))[0] for k in abweichend.values()]
    rang = sorted(alle, key=lambda n: C.FZ_MAX + 1 if n is None else n)
    spannen[v] = (std, rang[0], rang[-1])
art, text = ev.verdict_empfindlich(spannen, C.VARIANTE_KURZ, int(schwelle))
getattr(st, art)(text)
st.caption("Die Balken ändern je eine Annahme allein. Die Brückengrenze bleibt dabei gleich.")
if betrieb == "laden":
    kombi = {(bl, p): {v: ev.stern_aus_kurve(ev.kurve_aus(daten["kombi"][ev.kombi_schluessel(bl, p, v)]), int(schwelle)) for v in C.VARIANTEN}
             for bl in C.KOMBI_BLOECKE for p in C.KOMBI_PLAETZE}
    st.markdown("**Zwei Annahmen zugleich** (Mindestflotte je Brücke für %d %%, ohne Stillstände, 100 Zufalls-Seeds)" % schwelle)
    st.markdown(ev.kombi_tabelle(kombi, C.VARIANTE_KURZ))
    art, text = ev.verdict_kombi(kombi, int(schwelle))
    getattr(st, art)(text)

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    """
| Was das Modell annimmt oder weglässt | Was daraus folgt |
|---|---|
| **Keine Betriebsdaten:** Zeiten, Wege und Häufigkeiten sind angenommen | Die Zahlen zeigen, wie sich dieses Modell verhält, nicht was ein bestimmtes Terminal leistet. |
| **Kein Verkehr:** Fahrzeuge fahren durcheinander hindurch; nur ein pauschaler Zeitfaktor | Mit echten Behinderungen dürften mehr Fahrzeuge nötig sein; wie viele, ist nicht untersucht. |
| **Keine Landseite:** keine Lkw oder Züge, die dieselben Stapelkräne brauchen | Mit Landverkehr an denselben Kränen wäre der Umschlag vermutlich niedriger. |
| **Ein Container je Fahrt**, entweder Löschen oder Laden | Doppelhub und Doppelspiel fehlen. |
| **Zufällige Stellplätze**, kein Stauplan, kein Umstapeln | Die Arbeit des Stapelkrans ist vereinfacht. |
| **Keine Ausfälle** von Fahrzeugen oder Stapelkränen, kein Laden der Batterien | Reserven dafür sind in der Mindestflotte nicht enthalten. |
| **Nur eine Regel** je Fahrzeug und Kran (F1, K1) | Eine bessere Zuteilung könnte mit weniger Fahrzeugen auskommen. |
| **Die Schwelle ist eine Setzung** | Nah an der Schwelle kann die Mindestflotte um ein Fahrzeug kippen; deshalb die ganze Kurve. |
| **Das Maß mittelt über die drei Brücken** | Misst man stattdessen, bis die letzte Brücke fertig ist, liegt der Umschlag in den 528 vorgerechneten Grundeinstellungen (4 bis 12 Plätze, mit und ohne Stillstände) 0,5 bis 3,2 % niedriger, bei den acht Einzelabweichungen 0,5 bis 7,2 %; wo Bauarten mehr als 0,1 Container je Brückenstunde auseinanderliegen, bleibt ihre Reihenfolge dort gleich. Bei der Schwelle 95 % ändert sich die Mindestflotte in 13 von 114 vorgerechneten Kurven um ein Fahrzeug, jedes Mal an einer als „knapp“ geführten Stelle (ATT beim Löschen mit 4 Plätzen: 7 statt 8). Bei anderen Schwellen kann der Unterschied größer sein. |
| **Mehr als 4 Plätze je Brücke** | Dafür wurde keine passende Quelle gefunden; die Werte sind ein Gedankenversuch. |
"""
)

st.markdown("---")

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/fahrzeuge-am-kai-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind Containerbrücken, Lagerblöcke mit je einem Stapelkran, ein gemeinsamer Pool von Fahrzeugen und je Brücke eine Folge von Containern mit zufälliger Zeit auf der Schiffsseite. Gesucht ist die kleinste Zahl an Fahrzeugen je Brücke, mit der der mittlere Umschlag einen gewählten Anteil der Brückengrenze erreicht.

| Symbol | Bedeutung |
|---|---|
| $t(d)$ | Fahrzeit eines Fahrzeugs über den Abstand $d$ |
| $d$ | Weg entlang des Kais plus Weg quer dazu |
| $v$, $a$ | Höchsttempo und Beschleunigung der Fahrzeuge |
| $f$ | pauschaler Faktor auf die Fahrzeit |
| $T_{b,k}$ | Zeitpunkt, zu dem Brücke $b$ ihren $k$-ten Container fertig hat |
| $U$ | Umschlag in Containern je Brückenstunde |
| $G$ | Brückengrenze: derselbe Wert, wenn keine Brücke je warten müsste |
| $s$ | Schwelle für die Mindestflotte als Anteil von $G$ |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/fahrzeuge-am-kai-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        r"""
Dies ist eine Skizze; sie nennt die wesentlichen Werte, nicht jede Ablaufregel. Zeit läuft ereignisgesteuert in ganzen Millisekunden.

**Fahrzeit** zwischen zwei Orten: Abstand $d$ (Weg entlang des Kais plus Weg quer dazu), Höchsttempo $v = 4$ m/s, Beschleunigung $a = 0{,}5$ m/s², Faktor $f$ (Standard 1,2):

$$t(d) = f \cdot \begin{cases} d/v + v/a & \text{für } d \ge v^2/a \\ 2\sqrt{d/a} & \text{sonst} \end{cases}$$

Die Brücken stehen bei 40, 120 und 200 m am Kai, die Übergabezonen der Blöcke 60 m dahinter im Abstand von 40 m.

**Brücke:** Schiffsseite = 10 s fester Teil plus logarithmisch normalverteilter Teil (Mittel 50 s, Variationskoeffizient 0,4). Die Übergabe dauert 30 s und folgt beim Löschen auf die Schiffsseite, beim Laden geht sie ihr voraus.
Stillstände (zuschaltbar): bei 1 % der Container zusätzlich eine exponentialverteilte Zeit mit Mittel 330 s.

**Block:** 40 Bays zu 6,5 m, 10 Reihen, 4 Lagen; jeder Container hat einen gleichverteilt gezogenen Block und Stellplatz. Der Stapelkran fährt längs des Blocks
(4 m/s, 0,4 m/s²) und quer dazu (1 m/s, 0,3 m/s²) gleichzeitig, dazu Heben und Senken. Fahrzeug: 20 s zum Aufnehmen oder Absetzen (Straddle, Rahmen).
Beim ATT positioniert sich der Kran 10 s lang am Fahrzeug.

**Maß:** Mit $T_{b,k}$ als Zeitpunkt, zu dem Brücke $b$ ihren $k$-ten Container fertig hat, ist der Umschlag je Brückenstunde

$$U = \frac{1}{3} \sum_{b=1}^{3} \frac{300}{(T_{b,400} - T_{b,100}) / 3600\,\text{s}}$$

Die **Brückengrenze** $G$ ist derselbe Ausdruck mit $T_{b,k} = \sum_{i \le k} (\text{Schiffsseite}_{b,i} + 30\,\text{s})$.
Die **Mindestflotte** zur Schwelle $s$ ist die kleinste Flotte je Brücke (2 bis 12), deren Mittel von $U$ über die Zufalls-Seeds mindestens $s \cdot G$
beträgt; „knapp“ heißt, dass an ihr oder eine Stufe darunter weniger als zwei Standardfehler Abstand zur Schwelle liegen.

**Zufall:** SplitMix64 mit eigenen Funktionen für Logarithmus, Exponentialfunktion und Kosinus, damit Läufe auf jeder Plattform gleich sein sollen.
Containerdaten und Brückenzeiten hängen nicht von Bauart, Flotte oder Plätzen ab: Vergleiche zwischen diesen laufen mit denselben Containern.
        """
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zu den Demos: [Interaktive Demos](https://sebastianhanisch.net/demos.html)."
)
