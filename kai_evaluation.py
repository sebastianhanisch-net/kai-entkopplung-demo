"""Läufe auswerten: Einzellauf, Mittel über viele Zufalls-Seeds, Mindestflotte, vorgerechnete Werte und Verdikt-Texte.

Alles ohne Streamlit, damit App, Vorrechnen und Tests dieselben Funktionen benutzen.
"""

import json
import math
from dataclasses import dataclass, fields
from pathlib import Path

import kai_constants as C
import tk_anlage as an
import tk_masse as tm
import tk_sim

PRECOMPUTED = Path(__file__).resolve().parent / "precomputed.json"


@dataclass(frozen=True, kw_only=True)
class Annahmen:
    """Die Annahmen, die in der App verstellt werden können (alles Übrige steht fest in tk_anlage)."""

    bloecke: int = C.DEFAULT_BLOECKE
    plaetze_block: int = C.DEFAULT_UEBERGABEPLAETZE
    aufsetzen_s: int = C.DEFAULT_AUFSETZEN
    behinderung: float = C.DEFAULT_BEHINDERUNG

    @property
    def standard(self) -> bool:
        return self == Annahmen()

    def abweichungen(self) -> list:
        """Beschreibung je Annahme, die vom Standard abweicht."""
        namen = {"bloecke": "{} Blöcke", "plaetze_block": "{} Übergabeplätze je Block", "aufsetzen_s": "Aufnehmen/Absetzen {} s",
                 "behinderung": "Fahrzeit-Faktor {}"}
        return [namen[f.name].format(komma(getattr(self, f.name), 1) if f.name == "behinderung" else getattr(self, f.name))
                for f in fields(self) if getattr(self, f.name) != f.default]


def anlage(betrieb: str, variante: str, fahrzeuge: int, plaetze: int, stillstand: bool, annahmen: Annahmen = Annahmen(),
           n_container: int = C.N_CONTAINER) -> an.Anlage:
    """`fahrzeuge` zählt je Brücke; die Anlage bekommt die Summe über die drei Brücken als gemeinsamen Pool."""
    return an.Anlage(
        betrieb=betrieb, variante=variante, plaetze_bruecke=plaetze, fenster=plaetze, n_fahrzeuge=3 * fahrzeuge, stillstand=stillstand,
        n_container=n_container, n_bloecke=annahmen.bloecke, plaetze_block=annahmen.plaetze_block,
        fz_aufnehmen_ms=1000 * annahmen.aufsetzen_s, fz_absetzen_ms=1000 * annahmen.aufsetzen_s,
        behinderung=round(float(annahmen.behinderung), 2),
    )


# ------------------------------------------------------------------ Einzellauf

@dataclass
class Einzellauf:
    anlage: object
    seed: int
    verklemmt: bool
    umschlag: float | None
    g: float
    warten: float | None            # Anteil des Messfensters, den die Brücke auf die Übergabe wartet
    zerlegung: dict | None
    fertigzeiten: list              # je Brücke die Fertigzeiten in ms
    ideal: list                     # dieselben ohne jedes Warten
    kopf: dict
    saetze: list

    @property
    def anteil(self):
        """Umschlag in Prozent der Brückengrenze."""
        return None if self.umschlag is None else 100.0 * self.umschlag / self.g


def einzellauf(a: an.Anlage, seed: int) -> Einzellauf:
    daten = an.zieh_daten(a, seed)
    r = tk_sim.laufe(a, seed, protokoll=True)
    ideal = tm.ideale_zeiten(a, daten)
    umschlag = warten = zerlegung = None
    fertig = []
    if not r.verklemmt:
        umschlag = tm.umschlag(r, C.VORLAUF, C.NACHLAUF)
        warten = tm.brueckenwartezeit(r.kopf, r.saetze, C.VORLAUF, C.NACHLAUF)
        zerlegung = tm.zerlegung(r.kopf, r.saetze, C.VORLAUF, C.NACHLAUF)
        fertig = tm.zeiten_je_bruecke(r.fertig, a.n_bruecken)
    return Einzellauf(a, seed, r.verklemmt, umschlag, tm.brueckengrenze(a, daten, C.VORLAUF, C.NACHLAUF), warten, zerlegung, fertig, ideal,
                      r.kopf, r.saetze)


# ------------------------------------------------------------------ Mittel über viele Seeds

def mittel_fehler(werte):
    """(Mittel, Standardfehler des Mittels); bei einem Wert ist der Fehler 0."""
    n = len(werte)
    m = sum(werte) / n
    if n < 2:
        return m, 0.0
    return m, math.sqrt(sum((w - m) ** 2 for w in werte) / (n - 1) / n)


def messe(a: an.Anlage, seeds, ausfuehrlich: bool = True) -> dict:
    """Mittel über die Zufalls-Seeds. `ausfuehrlich`: mit Brückenwartezeit und Zerlegung (braucht das Protokoll, dauert länger)."""
    u, g, anteil, warten, zerlegt, verklemmt = [], [], [], [], [], 0
    for seed in seeds:
        daten = an.zieh_daten(a, seed)
        grenze = tm.brueckengrenze(a, daten, C.VORLAUF, C.NACHLAUF)
        g.append(grenze)
        r = tk_sim.laufe(a, seed, protokoll=ausfuehrlich)
        if r.verklemmt:
            verklemmt += 1
            continue
        x = tm.umschlag(r, C.VORLAUF, C.NACHLAUF)
        u.append(x)
        anteil.append(100.0 * x / grenze)
        if ausfuehrlich:
            warten.append(tm.brueckenwartezeit(r.kopf, r.saetze, C.VORLAUF, C.NACHLAUF))
            zerlegt.append(tm.zerlegung(r.kopf, r.saetze, C.VORLAUF, C.NACHLAUF))
    aus = {"seeds": len(g), "verklemmt": verklemmt, "g": sum(g) / len(g)}
    if u:
        aus["u"], aus["se"] = mittel_fehler(u)
        aus["anteil"], aus["anteil_se"] = mittel_fehler(anteil)
    if zerlegt:
        aus["warten"] = sum(warten) / len(warten)
        for name in ("durchlauf", "n_quer", "little"):
            aus[name] = sum(z[name] for z in zerlegt) / len(zerlegt)
        aus["teile"] = {k: sum(z["teile"][k] for z in zerlegt) / len(zerlegt) for k in zerlegt[0]["teile"]}
    return aus


def n_stern(je_flotte: dict, g: float, schwelle: float):
    """(kleinste Flotte mit Mittel ≥ schwelle·G oder None, grenzwertig).

    `je_flotte`: Flotte → (Mittel, Standardfehler); `schwelle` als Anteil (0,95). Grenzwertig: Der Wert an N* oder an der Flotte davor liegt
    weniger als zwei Standardfehler von der Schwelle entfernt; ohne N* gilt das für die größte Flotte."""
    ziel = schwelle * g
    for fz in sorted(je_flotte):
        m, se = je_flotte[fz]
        if m >= ziel:
            knapp = m - ziel < 2 * se
            if fz - 1 in je_flotte:
                m0, se0 = je_flotte[fz - 1]
                knapp = knapp or ziel - m0 < 2 * se0
            return fz, knapp
    m, se = je_flotte[max(je_flotte)]
    return None, ziel - m < 2 * se


# ------------------------------------------------------------------ vorgerechnete Werte

def schluessel(betrieb: str, variante: str, plaetze: int, stillstand: bool) -> str:
    return "%s|%s|%d|%d" % (betrieb, variante, plaetze, int(stillstand))


def annahme_schluessel(annahme: str, betrieb: str, variante: str) -> str:
    return "%s|%s|%s" % (annahme, betrieb, variante)


def kombi_schluessel(bloecke: int, plaetze: int, variante: str) -> str:
    return "%d|%d|%s" % (bloecke, plaetze, variante)


def lade_precomputed(pfad: Path = PRECOMPUTED) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8"))


def kurve_aus(eintraege: dict) -> dict:
    """JSON-Schlüssel (Zeichenketten) → Flotte als Zahl."""
    return {int(k): v for k, v in eintraege.items()}


def kurve(daten: dict, betrieb: str, variante: str, plaetze: int, stillstand: bool) -> dict:
    return kurve_aus(daten["grund"][schluessel(betrieb, variante, plaetze, stillstand)])


def eigene_kurve(betrieb: str, variante: str, plaetze: int, stillstand: bool, annahmen: Annahmen, seeds=C.EIGENE_SEEDS,
                 flotten=C.FLOTTEN, fortschritt=None) -> dict:
    """Kurve für verstellte Annahmen (ohne Zerlegung). `fortschritt(i)` wird nach jeder Flotte gerufen."""
    aus = {}
    for i, fz in enumerate(flotten):
        aus[fz] = messe(anlage(betrieb, variante, fz, plaetze, stillstand, annahmen), seeds, ausfuehrlich=False)
        if fortschritt is not None:
            fortschritt(i + 1)
    return aus


def stern_aus_kurve(k: dict, schwelle_prozent: int):
    """N* einer Kurve; die Grenze ist das Mittel von G über dieselben Seeds."""
    je = {fz: (w["u"], w["se"]) for fz, w in k.items() if "u" in w}
    if not je:
        return None, False
    g = next(iter(k.values()))["g"]
    return n_stern(je, g, schwelle_prozent / 100.0)


def stern_text(n, knapp: bool) -> str:
    return ("%d" % n if n is not None else "über %d" % C.FZ_MAX) + (" (knapp)" if knapp else "")


# ------------------------------------------------------------------ Darstellung von Zahlen

def komma(x: float, stellen: int = 1) -> str:
    return ("%.*f" % (stellen, x)).replace(".", ",")


# ------------------------------------------------------------------ Verdikte (reine Funktionen: (Art, Text))

def verdict_einzel(erster: str, a: Einzellauf, zweiter: str | None = None, b: Einzellauf | None = None):
    """Satz zu dem einen Lauf der Seite."""
    if a.verklemmt or (b is not None and b.verklemmt):
        return "error", "Mindestens ein Lauf ist verklemmt: Es geschieht nichts mehr, obwohl noch Container offen sind. Bitte mehr Plätze wählen."
    if b is None:
        return "info", "In diesem einen Lauf erreicht %s %s %% der Brückengrenze. Ein Lauf ist kein Mittel; die Mittel stehen weiter unten." % (
            erster, komma(a.anteil))
    diff = a.umschlag - b.umschlag
    if abs(diff) < 0.05:
        kern = "liegen %s und %s gleichauf" % (erster, zweiter)
    else:
        vorn, hinten = (erster, zweiter) if diff > 0 else (zweiter, erster)
        kern = "schafft %s %s Container je Brückenstunde mehr als %s" % (vorn, komma(abs(diff)), hinten)
    return "info", "In diesem einen Lauf %s (dieselben Container, dieselben Dauern der Brücke). Ein Lauf ist kein Mittel; die Mittel stehen weiter unten." % kern


def knapp_satz(sterne) -> str:
    """Erklärung zu „knapp“, falls eine der Angaben (N*, knapp) so markiert ist; sonst leer."""
    markiert = [n for n, knapp in sterne if knapp]
    if not markiert:
        return ""
    zusatz = " (wo die Schwelle nicht erreicht ist: sie doch erreichen)" if None in markiert else ""
    return " „Knapp“ heißt: Der Abstand zur Schwelle ist kleiner als zwei Standardfehler; ein anderer Satz Container könnte ein Fahrzeug mehr oder weniger ergeben%s." % zusatz


def verdict_flotte(kurven: dict, schwelle: int, betrieb: str, namen: dict):
    """Mindestflotte je Variante bei der gewählten Schwelle. `kurven`: Variante → Kurve."""
    sterne = {v: stern_aus_kurve(k, schwelle) for v, k in kurven.items()}
    teile = []
    for v, (n, knapp) in sterne.items():
        if n is None:
            beste = max(w["anteil"] for w in kurven[v].values() if "anteil" in w)
            teile.append("%s: mit bis zu %d Fahrzeugen nicht erreicht (höchster Mittelwert %s %%%s)"
                         % (namen[v], C.FZ_MAX, komma(beste), ", knapp an der Schwelle" if knapp else ""))
        else:
            teile.append("%s: %d Fahrzeuge%s" % (namen[v], n, " (knapp an der Schwelle)" if knapp else ""))
    kopf = "Mindestflotte je Brücke für %d %% der Brückengrenze beim %s, nach den Mittelwerten – " % (schwelle, C.BETRIEB_KURZ[betrieb])
    if any(n is None for n, _ in sterne.values()):
        art = "warning"
    elif any(knapp for _, knapp in sterne.values()):
        art = "info"
    else:
        art = "success"
    return art, kopf + "; ".join(teile) + "." + knapp_satz(sterne.values())


def verdict_warten(werte: dict, betrieb: str, namen: dict):
    """Größter Teil je Variante und Anteil der Brücken-Wartezeit. `werte`: Variante → Ergebnis von `messe`."""
    saetze = []
    for v, w in werte.items():
        teil = max(w["teile"], key=w["teile"].get)
        saetze.append("%s: größter Teil „%s“ (%d von %d s), Brücken warten %d %% der Zeit" % (
            namen[v], C.TEIL_NAME[betrieb][teil], round(w["teile"][teil]), round(w["durchlauf"]), round(100 * w["warten"])))
    return "info", "; ".join(saetze) + "."


def verdict_tiefe(reihen: dict, namen: dict):
    """Wirkung von mehr Plätzen je Brücke. `reihen`: Variante → {Plätze: Umschlag}."""
    teile, groesster = [], 0.0
    for v, r in reihen.items():
        wenig, viel = min(r), max(r)
        diff = r[viel] - r[wenig]
        groesster = max(groesster, abs(diff))
        teile.append("%s %s%s" % (namen[v], "+" if diff >= 0.05 else ("−" if diff <= -0.05 else "±"), komma(abs(diff))))
    wenig, viel = min(next(iter(reihen.values()))), max(next(iter(reihen.values())))
    text = "Von %d auf %d Plätze je Brücke ändert sich der mittlere Umschlag (Container je Brückenstunde) so: %s." % (wenig, viel, ", ".join(teile))
    if groesster < 0.5:
        return "info", text + " Bei dieser Einstellung bringt eine tiefere Bereitstellung also höchstens Bruchteile eines Containers."
    return "success", text


def verdict_empfindlich(spannen: dict, namen: dict, schwelle: int):
    """`spannen`: Variante → (N* im Standard, kleinstes N*, größtes N* über die Abweichungen); None = über FZ_MAX."""
    def zahl(n):
        return "über %d" % C.FZ_MAX if n is None else "%d" % n

    teile, bewegt = [], False
    for v, (std, lo, hi) in spannen.items():
        bewegt = bewegt or not (lo == hi == std)
        teile.append("%s im Standard %s, je nach Annahme %s" % (namen[v], zahl(std), zahl(lo) if lo == hi else "%s bis %s" % (zahl(lo), zahl(hi))))
    text = "Mindestflotte für %d %%: %s." % (schwelle, "; ".join(teile))
    if all(n is None for werte in spannen.values() for n in werte):
        return "info", ("Bei 4 Plätzen wird die Schwelle von %d %% bis %d Fahrzeuge je Brücke weder im Standard noch mit einer der geprüften "
                        "Einzelabweichungen erreicht. "
                        "Die Mindestflotte sagt hier also nichts darüber, wie stark die Annahmen wirken; das zeigen die Balken darüber." % (schwelle, C.FZ_MAX))
    if bewegt:
        return "warning", text + " Die Zahl hängt also an Annahmen, die hier nur angenommen sind."
    return "success", text + " Keine der geprüften Abweichungen verschiebt sie."


def verdict_kombi(sterne: dict, schwelle: int):
    """Laden mit mehr Blöcken und mehr Plätzen zugleich. `sterne`: (Blöcke, Plätze) → {Variante: (N* oder None, knapp)}."""
    erreicht = sum(1 for je in sterne.values() if any(n is not None for n, _ in je.values()))
    return "info", ("Beim Laden zählen zwei Annahmen zugleich: In %d von %d geprüften Kombinationen aus mehr Blöcken (je ein Stapelkran) und mehr "
                    "Plätzen je Brücke erreicht mindestens eine Bauart %d %% der Brückengrenze." % (erreicht, len(sterne), schwelle)
                    + knapp_satz(x for je in sterne.values() for x in je.values()))


def kombi_tabelle(sterne: dict, namen: dict) -> str:
    """Mindestflotte je Kombination als Markdown-Tabelle."""
    arten = list(next(iter(sterne.values())))
    zeilen = ["| Blöcke, Plätze je Brücke | %s |" % " | ".join(namen[v] for v in arten), "|---|" + "---|" * len(arten)]
    for (bloecke, plaetze), je in sterne.items():
        zeilen.append("| %d Blöcke, %d Plätze | %s |" % (bloecke, plaetze, " | ".join(stern_text(*je[v]) for v in arten)))
    return "\n".join(zeilen)
