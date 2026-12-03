"""Ereignisschleife des Terminalmodells (KERN.md, Abschnitte 4 bis 10).

Je Ereignisart ein Handler, je Art sofortiger Übergänge eine Funktion, dazu die beiden Entscheidungsschritte.
"""

import heapq
from dataclasses import dataclass, field

import tk_anlage as an
import tk_protokoll as pk
import tk_regeln as rg

KLASSE_BRUECKE, KLASSE_FAHRZEUG, KLASSE_KRAN = 0, 1, 2

# Brückenzustände
SCHIFF, WARTET, UEBERGABE, FERTIG = "schiff", "wartet", "uebergabe", "fertig"
# Fahrzeugzustände
FREI = "frei"
ZUR_BRUECKE_LEER = "zur_bruecke_leer"      # Löschen
AN_BRUECKE = "an_bruecke"                  # Löschen: angestellt, in der Spur oder unter der Brücke
AUFNEHMEN_BRUECKE = "aufnehmen_bruecke"    # Löschen Straddle
ZUM_BLOCK_VOLL = "zum_block_voll"          # Löschen
AM_BLOCK = "am_block"                      # Löschen: angestellt oder auf dem Platz
ABSETZEN_BLOCK = "absetzen_block"          # Löschen Rahmen/Straddle
ZUM_BLOCK_LEER = "zum_block_leer"          # Laden
WARTET_BLOCK = "wartet_block"              # Laden: auf Platz, Kran oder Container
AUFNEHMEN_BLOCK = "aufnehmen_block"        # Laden Rahmen/Straddle
ZUR_BRUECKE_VOLL = "zur_bruecke_voll"      # Laden
LIEFERT = "liefert"                        # Laden: angestellt oder in der Spur
ABSETZEN_BRUECKE = "absetzen_bruecke"      # Laden Straddle


class UnzulaessigeEntscheidung(Exception):
    pass


@dataclass
class Bruecke:
    nr: int
    zustand: str
    container: int = 0
    warten_vermerkt: bool = False
    fahrzeug: int | None = None                      # in der laufenden Übergabe
    spuren: list = field(default_factory=list)       # Fahrzeugnummern
    angestellt: list = field(default_factory=list)   # (Ankunft, Fahrzeug) vor Spur bzw. Bodenplatz
    darunter: list = field(default_factory=list)     # Löschen Straddle: (Ankunft, Fahrzeug)
    boden: dict = field(default_factory=dict)        # Container → "belegt" | "liegt" | "wird_geholt"
    aufnahmen: int = 0                               # Löschen Straddle: begonnene Aufnahmen
    zugeteilt: int = 0
    uebernommen: int = 0
    erledigt: int = 0


@dataclass
class Fahrzeug:
    nr: int
    ort: int
    zustand: str = FREI
    frei_seit: int = 0
    ankunft: int = 0
    ziel: int | None = None
    bruecke: int | None = None
    container: int | None = None


@dataclass
class Block:
    nr: int
    belegt: int = 0
    vorgemerkt: set = field(default_factory=set)     # Fahrzeugnummern
    auf_platz: set = field(default_factory=set)      # Fahrzeugnummern (ATT)
    angestellt: list = field(default_factory=list)   # (Ankunft, Fahrzeug)
    liegt: set = field(default_factory=set)          # (Brücke, Container)
    wartet_auf: dict = field(default_factory=dict)   # (Brücke, Container) → Fahrzeug
    offen: dict = field(default_factory=dict)        # rg.Auftrag → Fahrzeug
    auftrag: object = None                           # laufender rg.Auftrag
    auftrag_fz: int | None = None
    kran_wartet: bool = False                        # Laden ATT: Kran steht mit Container und wartet aufs Fahrzeug
    position: tuple = (0, 0)


@dataclass
class Ergebnis:
    anlage: object
    seed: int
    fertig: list
    zuteilungen: list
    kranstarts: list
    eingelagert: list
    ende: int
    verklemmt: bool
    grund: str | None                                # "physisch" | "verfahren" | None
    kopf: dict | None
    saetze: list | None


class Lauf:
    def __init__(self, anlage: an.Anlage, seed: int, verfahren=None, protokoll: bool = False, daten=None):
        self.a = anlage
        self.seed = seed
        self.d = daten if daten is not None else an.zieh_daten(anlage, seed)
        self.verfahren = verfahren if verfahren is not None else rg.Einfach()
        self.dt = an.fahrzeiten(anlage.n_bruecken, anlage.n_bloecke, anlage.behinderung, anlage.fahrt_null)
        self.t = 0
        self.heap = []
        self.geplant = set()
        self.bruecken = [Bruecke(b, WARTET if anlage.laden else SCHIFF) for b in range(anlage.n_bruecken)]
        self.fahrzeuge = [Fahrzeug(v, anlage.n_bruecken + v % anlage.n_bloecke) for v in range(anlage.n_fahrzeuge)]
        self.bloecke = [Block(j) for j in range(anlage.n_bloecke)]
        self.freie = set(range(anlage.n_fahrzeuge))
        self.fertig, self.zuteilungen, self.kranstarts, self.eingelagert = [], [], [], []
        self.kopf = pk.kopf(anlage, self.d) if protokoll else None
        self.saetze = [] if protokoll else None

    # ------------------------------------------------------------------ Hilfen
    def _satz(self, art, *felder):
        if self.saetze is not None:
            self.saetze.append((art, self.t) + felder)

    def _ereignis(self, dauer, klasse, nr, art):
        if (klasse, nr) in self.geplant:
            raise AssertionError("Gerät %d/%d hat schon ein ausstehendes Ereignis" % (klasse, nr))
        self.geplant.add((klasse, nr))
        heapq.heappush(self.heap, (self.t + dauer, klasse, nr, art))

    def _zone(self, block):
        return self.a.n_bruecken + block

    def _fahre(self, fz, ziel, zustand, beladen):
        fz.zustand = zustand
        fz.ziel = ziel
        self._satz("fahrt", fz.nr, fz.ort, ziel, beladen)
        self._ereignis(self.dt[fz.ort][ziel], KLASSE_FAHRZEUG, fz.nr, "ankunft")

    def _werde_frei(self, fz):
        fz.zustand = FREI
        fz.frei_seit = self.t
        fz.ziel = fz.bruecke = fz.container = None
        self.freie.add(fz.nr)
        self._satz("frei", fz.nr)

    def _fz_op(self, fz, zustand, was, dauer):
        fz.zustand = zustand
        self._satz("fz_a", fz.nr, fz.ort, fz.bruecke, fz.container, was)
        self._ereignis(dauer, KLASSE_FAHRZEUG, fz.nr, "op_ende")

    # ------------------------------------------------------------------ Brücke
    def _schiff_beginnt(self, br, k):
        br.zustand = SCHIFF
        br.container = k
        self._satz("schiff_a", br.nr, k)
        self._ereignis(self.d.schiff_ms[br.nr][k], KLASSE_BRUECKE, br.nr, "schiff_ende")

    def _bruecke_wartet_ab_jetzt(self, br, k):
        br.zustand = WARTET
        br.container = k
        br.warten_vermerkt = False

    def _container_fertig(self, br, k):
        self.fertig.append((self.t, br.nr, k))
        self._satz("fertig", br.nr, k)

    def _naechstes_loeschspiel(self, br):
        if br.container + 1 < self.a.n_container:
            self._schiff_beginnt(br, br.container + 1)
        else:
            br.zustand = FERTIG

    def _uebergabe_beginnt(self, br, fz):
        br.zustand = UEBERGABE
        self._satz("ueb_a", br.nr, br.container, None if fz is None else fz.nr)
        br.fahrzeug = None if fz is None else fz.nr
        self._ereignis(self.a.uebergabe_ms, KLASSE_BRUECKE, br.nr, "uebergabe_ende")

    def _schiff_ende(self, br):
        k = br.container
        self._satz("schiff_e", br.nr, k, self.d.stillstand_ms[br.nr][k])
        if not self.a.laden:
            self._bruecke_wartet_ab_jetzt(br, k)
            return
        self._container_fertig(br, k)
        if k + 1 < self.a.n_container:
            self._bruecke_wartet_ab_jetzt(br, k + 1)
        else:
            br.zustand = FERTIG

    def _uebergabe_ende(self, br):
        a, k = self.a, br.container
        v, br.fahrzeug = br.fahrzeug, None
        self._satz("ueb_e", br.nr, k, v)
        if a.bruecke_wie_att:
            fz = self.fahrzeuge[v]
            br.spuren.remove(v)
            self._satz("spur_aus", br.nr, v)
            br.erledigt += 1
            if a.laden:
                br.uebernommen += 1
                self._werde_frei(fz)
                self._schiff_beginnt(br, k)
            else:
                self._container_fertig(br, k)
                self._fahre(fz, self._zone(self.d.block[br.nr][k]), ZUM_BLOCK_VOLL, True)
                self._naechstes_loeschspiel(br)
        elif a.laden:
            del br.boden[k]
            self._satz("boden_aus", br.nr, k)
            br.erledigt += 1
            br.uebernommen += 1
            self._schiff_beginnt(br, k)
        else:
            br.boden[k] = "liegt"
            self._container_fertig(br, k)
            self._naechstes_loeschspiel(br)

    # ------------------------------------------------------------------ Fahrzeug
    def _ankunft(self, fz):
        fz.ort = fz.ziel
        fz.ankunft = self.t
        self._satz("ankunft", fz.nr, fz.ort)
        a = self.a
        if fz.zustand == ZUR_BRUECKE_LEER:
            fz.zustand = AN_BRUECKE
            br = self.bruecken[fz.ort]
            (br.angestellt if a.bruecke_wie_att else br.darunter).append((self.t, fz.nr))
        elif fz.zustand == ZUM_BLOCK_VOLL:
            fz.zustand = AM_BLOCK
            self.bloecke[fz.ort - a.n_bruecken].angestellt.append((self.t, fz.nr))
        elif fz.zustand == ZUM_BLOCK_LEER:
            fz.zustand = WARTET_BLOCK
            block = self.bloecke[fz.ort - a.n_bruecken]
            if not a.block_wie_att:
                block.wartet_auf[(fz.bruecke, fz.container)] = fz.nr
            elif fz.nr in block.vorgemerkt:
                block.vorgemerkt.remove(fz.nr)
                self._att_auf_platz_laden(block, fz)
            else:
                block.angestellt.append((self.t, fz.nr))
        elif fz.zustand == ZUR_BRUECKE_VOLL:
            fz.zustand = LIEFERT
            self.bruecken[fz.ort].angestellt.append((self.t, fz.nr))
        else:
            raise AssertionError("Ankunft im Zustand %s" % fz.zustand)

    def _op_ende(self, fz):
        a = self.a
        was = "absetzen" if fz.zustand in (ABSETZEN_BLOCK, ABSETZEN_BRUECKE) else "aufnehmen"
        self._satz("fz_e", fz.nr, fz.ort, fz.bruecke, fz.container, was)
        if fz.zustand == AUFNEHMEN_BRUECKE:
            br = self.bruecken[fz.ort]
            del br.boden[fz.container]
            self._satz("boden_aus", br.nr, fz.container)
            br.erledigt += 1
            self._fahre(fz, self._zone(self.d.block[br.nr][fz.container]), ZUM_BLOCK_VOLL, True)
        elif fz.zustand == ABSETZEN_BLOCK:
            block = self.bloecke[fz.ort - a.n_bruecken]
            block.offen[rg.Auftrag(self.t, fz.bruecke, fz.container)] = fz.nr
            self._werde_frei(fz)
        elif fz.zustand == AUFNEHMEN_BLOCK:
            block = self.bloecke[fz.ort - a.n_bruecken]
            block.belegt -= 1
            self._satz("platz_aus", block.nr, fz.bruecke, fz.container)
            self._fahre(fz, fz.bruecke, ZUR_BRUECKE_VOLL, True)
        elif fz.zustand == ABSETZEN_BRUECKE:
            self.bruecken[fz.ort].boden[fz.container] = "liegt"
            self._werde_frei(fz)
        else:
            raise AssertionError("Ende eines Vorgangs im Zustand %s" % fz.zustand)

    # ------------------------------------------------------------------ Stapelkran
    def _stapelort(self, b, k):
        return self.d.bay[b][k], self.d.reihe[b][k]

    def _greifen_zone(self):
        return an.greifzeit(an.HOEHE_ATT if self.a.block_wie_att else an.HOEHE_BODEN)

    def dauer_teil1(self, block, b, k) -> int:
        """Löschen: bis an der Zone aufgenommen. Laden: bis mit dem Container an der Zone."""
        a = self.a
        if a.kranzeit_null:
            return 0
        if a.laden:
            ziel = self._stapelort(b, k)
            return (an.kran_fahrt(block.position, ziel) + an.greifzeit(an.stapelhoehe(self.d.lage[b][k]))
                    + an.kran_fahrt(ziel, (0, 0)))
        pos = a.positionieren_ms if a.block_wie_att else 0
        return an.kran_fahrt(block.position, (0, 0)) + pos + self._greifen_zone()

    def dauer_teil2(self, b, k) -> int:
        """Löschen: von der Zone zum Stellplatz und absetzen. Laden: Absetzen an der Zone."""
        a = self.a
        if a.kranzeit_null:
            return 0
        if a.laden:
            return (a.positionieren_ms if a.block_wie_att else 0) + self._greifen_zone()
        return an.kran_fahrt((0, 0), self._stapelort(b, k)) + an.greifzeit(an.stapelhoehe(self.d.lage[b][k]))

    def _kran_beginnt(self, block, auftrag):
        fz = block.offen.pop(auftrag)
        block.auftrag, block.auftrag_fz = auftrag, fz
        b, k = auftrag.bruecke, auftrag.container
        self.kranstarts.append((self.t, block.nr, b, k))
        self._satz("kran_a", block.nr, b, k, block.position[0], block.position[1])
        if self.a.laden and self.a.block_wie_att and self.a.reservierung and fz not in block.auf_platz:
            block.vorgemerkt.add(fz)
            self._satz("vormerk", block.nr, fz)
        self._ereignis(self.dauer_teil1(block, b, k), KLASSE_KRAN, block.nr, "kran_teil1")

    def _kran_setzt(self, block):
        block.kran_wartet = False
        auftrag = block.auftrag
        self._satz("kran_setz", block.nr, auftrag.bruecke, auftrag.container)
        self._ereignis(self.dauer_teil2(auftrag.bruecke, auftrag.container), KLASSE_KRAN, block.nr, "kran_ende")

    def _kran_teil1_ende(self, block):
        a = self.a
        b, k, v = block.auftrag.bruecke, block.auftrag.container, block.auftrag_fz
        if not a.laden:
            self._satz("kran_auf", block.nr, b, k)
            block.belegt -= 1
            if a.block_wie_att:
                block.auf_platz.remove(v)
                self._satz("block_ab", block.nr, v)
                self._werde_frei(self.fahrzeuge[v])
            else:
                self._satz("platz_aus", block.nr, b, k)
            self._ereignis(self.dauer_teil2(b, k), KLASSE_KRAN, block.nr, "kran_ende")
            return
        self._satz("kran_zone", block.nr, b, k)
        if a.block_wie_att:
            if v in block.auf_platz:
                self._kran_setzt(block)
            else:
                block.kran_wartet = True
        else:
            block.belegt += 1
            self._satz("platz_ein", block.nr, b, k)
            self._kran_setzt(block)

    def _kran_ende(self, block):
        a = self.a
        b, k, v = block.auftrag.bruecke, block.auftrag.container, block.auftrag_fz
        self._satz("kran_e", block.nr, b, k)
        block.auftrag = block.auftrag_fz = None
        if not a.laden:
            block.position = self._stapelort(b, k)
            self.eingelagert.append((self.t, block.nr, b, k))
            return
        block.position = (0, 0)
        if a.block_wie_att:
            block.auf_platz.remove(v)
            block.belegt -= 1
            self._satz("block_ab", block.nr, v)
            self._fahre(self.fahrzeuge[v], b, ZUR_BRUECKE_VOLL, True)
        else:
            block.liegt.add((b, k))

    def _att_auf_platz_laden(self, block, fz):
        block.belegt += 1
        block.auf_platz.add(fz.nr)
        self._satz("block_an", block.nr, fz.nr)
        if block.kran_wartet and block.auftrag_fz == fz.nr:
            self._kran_setzt(block)

    # ------------------------------------------------------------------ sofortige Übergänge
    def _platz_frei(self, block) -> bool:
        return self.a.plaetze_block - block.belegt - len(block.vorgemerkt) > 0

    def _uebergang_block(self, block) -> bool:
        """Angestellte bekommen freie Übergabeplätze; wartende Fahrzeuge nehmen liegende Container auf."""
        a, geaendert = self.a, False
        while block.angestellt and self._platz_frei(block):
            eintrag = min(block.angestellt)
            block.angestellt.remove(eintrag)
            fz = self.fahrzeuge[eintrag[1]]
            geaendert = True
            if a.laden:
                self._att_auf_platz_laden(block, fz)
                continue
            block.belegt += 1
            if a.block_wie_att:
                block.auf_platz.add(fz.nr)
                self._satz("block_an", block.nr, fz.nr)
                block.offen[rg.Auftrag(self.t, fz.bruecke, fz.container)] = fz.nr
            else:
                self._satz("platz_ein", block.nr, fz.bruecke, fz.container)
                self._fz_op(fz, ABSETZEN_BLOCK, "absetzen", a.fz_absetzen_ms)
        for cont in sorted(block.liegt):
            v = block.wartet_auf.get(cont)
            if v is None:
                continue
            block.liegt.remove(cont)
            del block.wartet_auf[cont]
            self._fz_op(self.fahrzeuge[v], AUFNEHMEN_BLOCK, "aufnehmen", a.fz_aufnehmen_ms)
            geaendert = True
        return geaendert

    def _uebergang_einlass(self, br) -> bool:
        """Angestellte fahren in freie Spuren bzw. beginnen, auf freien Bodenplätzen abzusetzen."""
        a, geaendert = self.a, False
        while br.angestellt:
            belegt = len(br.spuren) if a.bruecke_wie_att else len(br.boden)
            if belegt >= a.plaetze_bruecke:
                break
            eintrag = min(br.angestellt)
            br.angestellt.remove(eintrag)
            fz = self.fahrzeuge[eintrag[1]]
            geaendert = True
            if a.bruecke_wie_att:
                br.spuren.append(fz.nr)
                self._satz("spur_ein", br.nr, fz.nr)
            else:
                br.boden[fz.container] = "belegt"
                self._satz("boden_ein", br.nr, fz.container)
                self._fz_op(fz, ABSETZEN_BRUECKE, "absetzen", a.fz_absetzen_ms)
        return geaendert

    def _uebergang_bruecke(self, br) -> bool:
        """Eine wartende Brücke beginnt die Übergabe, wenn es geht."""
        a = self.a
        if br.zustand != WARTET:
            return False
        k = br.container
        if a.bruecke_wie_att and a.laden:
            for v in br.spuren:
                fz = self.fahrzeuge[v]
                if fz.bruecke == br.nr and fz.container == k:
                    self._uebergabe_beginnt(br, fz)
                    return True
        elif a.bruecke_wie_att:
            wartend = [(self.fahrzeuge[v].ankunft, v) for v in br.spuren]
            if wartend:
                fz = self.fahrzeuge[min(wartend)[1]]
                fz.container = k
                self._uebergabe_beginnt(br, fz)
                return True
        elif a.laden:
            if br.boden.get(k) == "liegt":
                br.boden[k] = "wird_geholt"
                self._uebergabe_beginnt(br, None)
                return True
        elif len(br.boden) < a.plaetze_bruecke:
            br.boden[k] = "belegt"
            self._satz("boden_ein", br.nr, k)
            self._uebergabe_beginnt(br, None)
            return True
        return False

    def _uebergang_aufnahme(self, br) -> bool:
        """Löschen Straddle: wartende Fahrzeuge nehmen die nächsten liegenden Container in ihrer Folge auf."""
        geaendert = False
        while br.darunter and br.boden.get(br.aufnahmen) == "liegt":
            eintrag = min(br.darunter)
            br.darunter.remove(eintrag)
            fz = self.fahrzeuge[eintrag[1]]
            fz.container = br.aufnahmen
            br.boden[br.aufnahmen] = "wird_geholt"
            br.aufnahmen += 1
            self._fz_op(fz, AUFNEHMEN_BRUECKE, "aufnehmen", self.a.fz_aufnehmen_ms)
            geaendert = True
        return geaendert

    def _uebergaenge(self):
        geaendert = True
        while geaendert:
            geaendert = False
            for block in self.bloecke:
                geaendert |= self._uebergang_block(block)
            for br in self.bruecken:
                geaendert |= self._uebergang_einlass(br)
            for br in self.bruecken:
                geaendert |= self._uebergang_bruecke(br)
            if not self.a.bruecke_wie_att and not self.a.laden:
                for br in self.bruecken:
                    geaendert |= self._uebergang_aufnahme(br)

    # ------------------------------------------------------------------ Entscheidungen
    def zulaessig(self, br) -> bool:
        a = self.a
        if br.zugeteilt >= a.n_container:
            return False
        if a.laden and a.fenster is not None:
            return br.zugeteilt < br.uebernommen + a.fenster
        return True

    def waehlbar(self, block) -> tuple:
        """Aufträge, die der Kran dieses Blocks jetzt beginnen darf, sortiert."""
        a = self.a
        offen = sorted(block.offen)
        if not a.laden:
            return tuple(offen)
        if not a.block_wie_att:
            return tuple(offen) if a.plaetze_block - block.belegt > 0 else ()
        if not a.reservierung or self._platz_frei(block):
            return tuple(offen)
        return tuple(x for x in offen if block.offen[x] in block.auf_platz)

    def lage(self) -> rg.Lage:
        a = self.a
        freie = tuple(rg.FreiesFahrzeug(v, self.fahrzeuge[v].frei_seit, self.fahrzeuge[v].ort) for v in sorted(self.freie))
        bruecken = []
        for br in self.bruecken:
            ok = self.zulaessig(br)
            ziel = None
            if ok:
                ziel = self._zone(self.d.block[br.nr][br.zugeteilt]) if a.laden else br.nr
            bruecken.append(rg.BrueckenLage(br.nr, br.zugeteilt - br.erledigt, ok, ziel))
        return rg.Lage(self.t, freie, tuple(bruecken), self.dt)

    def zuteilen(self, v: int, b: int):
        if v not in self.freie or not self.zulaessig(self.bruecken[b]):
            raise UnzulaessigeEntscheidung("Zuteilung Fahrzeug %d an Brücke %d bei t=%d" % (v, b, self.t))
        br, fz = self.bruecken[b], self.fahrzeuge[v]
        k = br.zugeteilt
        br.zugeteilt += 1
        self.freie.remove(v)
        fz.bruecke = b
        self.zuteilungen.append((self.t, v, b))
        if self.a.laden:
            fz.container = k
            j = self.d.block[b][k]
            self._satz("zuteilung", v, b, k)
            self.bloecke[j].offen[rg.Auftrag(self.t, b, k)] = v
            self._fahre(fz, self._zone(j), ZUM_BLOCK_LEER, False)
        else:
            fz.container = None
            self._satz("zuteilung", v, b, None)
            self._fahre(fz, b, ZUR_BRUECKE_LEER, False)

    def _kran_schritt(self) -> bool:
        """Höchstens ein Kran beginnt: der mit der kleinsten Blocknummer, der beginnen kann und will."""
        for block in self.bloecke:
            if block.auftrag is not None or not block.offen:
                continue
            wahl = self.waehlbar(block)
            if not wahl:
                continue
            auftrag = wahl[0] if len(wahl) == 1 else self.verfahren.kran(self.lage(), block.nr, wahl)
            if auftrag is None:
                continue
            if auftrag not in wahl:
                raise UnzulaessigeEntscheidung("Kran %d: Auftrag %r nicht wählbar" % (block.nr, auftrag))
            self._kran_beginnt(block, auftrag)
            return True
        return False

    def _zuteil_schritt(self) -> bool:
        if not self.freie or not any(self.zulaessig(br) for br in self.bruecken):
            return False
        wahl = self.verfahren.fahrzeug(self.lage())
        if wahl is None:
            return False
        self.zuteilen(*wahl)
        return True

    # ------------------------------------------------------------------ Ablauf
    _HANDLER = {
        (KLASSE_BRUECKE, "schiff_ende"): "_schiff_ende",
        (KLASSE_BRUECKE, "uebergabe_ende"): "_uebergabe_ende",
        (KLASSE_FAHRZEUG, "ankunft"): "_ankunft",
        (KLASSE_FAHRZEUG, "op_ende"): "_op_ende",
        (KLASSE_KRAN, "kran_teil1"): "_kran_teil1_ende",
        (KLASSE_KRAN, "kran_ende"): "_kran_ende",
    }

    def _faellige(self) -> bool:
        """Alle zum Zeitpunkt t fälligen Ereignisse abarbeiten. Wahr, wenn mindestens eines da war."""
        da = False
        while self.heap and self.heap[0][0] == self.t:
            _, klasse, nr, art = heapq.heappop(self.heap)
            self.geplant.remove((klasse, nr))
            geraet = (self.bruecken, self.fahrzeuge, self.bloecke)[klasse][nr]
            getattr(self, self._HANDLER[(klasse, art)])(geraet)
            da = True
        return da

    def _vermerke_wartende(self):
        if self.saetze is None:
            return
        grund = "container" if self.a.laden else ("fahrzeug" if self.a.bruecke_wie_att else "platz")
        for br in self.bruecken:
            if br.zustand == WARTET and not br.warten_vermerkt:
                br.warten_vermerkt = True
                self._satz("warten_a", br.nr, br.container, grund)

    def _zeitpunkt(self):
        self._faellige()
        while True:
            self._uebergaenge()
            if self._faellige() or self._kran_schritt() or self._zuteil_schritt():
                continue
            break
        self._vermerke_wartende()

    def _alles_getan(self) -> bool:
        gesamt = self.a.n_bruecken * self.a.n_container
        return len(self.fertig) == gesamt and (self.a.laden or len(self.eingelagert) == gesamt)

    def _grund(self) -> str:
        """Warum nichts mehr geschieht: Gäbe es noch eine zulässige Entscheidung, wartet das Verfahren."""
        zuteilbar = self.freie and any(self.zulaessig(br) for br in self.bruecken)
        kran = any(b.auftrag is None and self.waehlbar(b) for b in self.bloecke)
        return "verfahren" if zuteilbar or kran else "physisch"

    def laufe(self) -> Ergebnis:
        self.verfahren.start(self.a)
        if not self.a.laden:
            for br in self.bruecken:
                self._schiff_beginnt(br, 0)
        self._zeitpunkt()
        while self.heap:
            self.t = self.heap[0][0]
            self._zeitpunkt()
        verklemmt = not self._alles_getan()
        return Ergebnis(self.a, self.seed, self.fertig, self.zuteilungen, self.kranstarts, self.eingelagert, self.t,
                        verklemmt, self._grund() if verklemmt else None, self.kopf, self.saetze)


def laufe(anlage: an.Anlage, seed: int, verfahren=None, protokoll: bool = False, daten=None) -> Ergebnis:
    return Lauf(anlage, seed, verfahren, protokoll, daten).laufe()
