"""Plotly-Abbildungen. Alle Achsen sind gesperrt, damit Touch-Scrollen nicht am Diagramm hängen bleibt."""

import plotly.graph_objects as go

import kai_constants as C


def _fest(fig, hoehe, x_titel, y_titel):
    fig.update_xaxes(title=x_titel, fixedrange=True)
    fig.update_yaxes(title=y_titel, fixedrange=True)
    fig.update_layout(height=hoehe, margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                      separators=", ")
    return fig


def verlauf(reihen: list):
    """Fertige Container über der Zeit. `reihen`: (Name, Farbe, Strich, Fertigzeiten je Brücke in ms)."""
    fig = go.Figure()
    for name, farbe, strich, je_bruecke in reihen:
        zeiten = sorted(t for zeiten in je_bruecke for t in zeiten)
        schritt = max(1, len(zeiten) // 300)
        auswahl = list(range(0, len(zeiten), schritt))
        if auswahl and auswahl[-1] != len(zeiten) - 1:
            auswahl.append(len(zeiten) - 1)
        fig.add_trace(go.Scatter(x=[zeiten[i] / 3_600_000 for i in auswahl], y=[i + 1 for i in auswahl], mode="lines", name=name,
                                 line=dict(color=farbe, dash=strich, width=2),
                                 hovertemplate="%{y} Container nach %{x:.2f} h<extra>" + name + "</extra>"))
    return _fest(fig, 330, "Stunden seit Beginn", "fertige Container (alle Brücken)")


def flottenkurven(kurven: dict, schwelle: int, gewaehlt: int):
    """Umschlag über der Flotte je Variante, dazu Brückengrenze und Schwelle. `kurven`: Variante → {Flotte: Werte}."""
    fig = go.Figure()
    g = None
    for variante, k in kurven.items():
        fz = [f for f in sorted(k) if "u" in k[f]]
        g = k[fz[0]]["g"]
        fig.add_trace(go.Scatter(x=fz, y=[k[f]["u"] for f in fz], mode="lines+markers", name=C.VARIANTE_NAME[variante],
                                 line=dict(color=C.VARIANTE_FARBE[variante], width=2),
                                 error_y=dict(type="data", array=[2 * k[f]["se"] for f in fz], thickness=1, width=3),
                                 hovertemplate="%{x} Fahrzeuge: %{y:.1f} Container je Brückenstunde<extra>%{fullData.name}</extra>"))
    fig.add_hline(y=g, line=dict(color=C.FARBE_GRENZE, width=1.5), annotation_text="Brückengrenze", annotation_position="top left")
    fig.add_hline(y=g * schwelle / 100, line=dict(color=C.FARBE_GRENZE, width=1.5, dash="dash"),
                  annotation_text="%d %%" % schwelle, annotation_position="bottom right")
    fig.add_vline(x=gewaehlt, line=dict(color=C.FARBE_GRENZE, width=1, dash="dot"))
    fig.update_xaxes(tickmode="array", tickvals=list(C.FLOTTEN))
    return _fest(fig, 420, "Fahrzeuge je Brücke", "Container je Brückenstunde")


def zerlegung(werte: dict, betrieb: str):
    """Gestapelte Balken: Teile eines Transports bzw. Fahrzeugspiels je Variante. `werte`: Variante → Ergebnis von `messe`."""
    fig = go.Figure()
    varianten = list(werte)
    for teil, name in C.TEIL_NAME[betrieb].items():
        fig.add_trace(go.Bar(y=[C.VARIANTE_KURZ[v] for v in varianten], x=[werte[v]["teile"][teil] for v in varianten], name=name,
                             orientation="h", marker_color=C.TEIL_FARBE[teil],
                             hovertemplate="%{x:.0f} s<extra>" + name + "</extra>"))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed")
    return _fest(fig, 320, "Sekunden je Transport (Mittel)", "")


def tiefe(reihen: dict, gewaehlt: int):
    """Umschlag über der Zahl der Plätze je Brücke. `reihen`: Variante → {Plätze: Umschlag}."""
    fig = go.Figure()
    for variante, r in reihen.items():
        fig.add_trace(go.Scatter(x=sorted(r), y=[r[p] for p in sorted(r)], mode="lines+markers", name=C.VARIANTE_NAME[variante],
                                 line=dict(color=C.VARIANTE_FARBE[variante], width=2),
                                 hovertemplate="%{x} Plätze: %{y:.1f}<extra>%{fullData.name}</extra>"))
    fig.add_vline(x=gewaehlt, line=dict(color=C.FARBE_GRENZE, width=1, dash="dot"))
    fig.update_xaxes(tickmode="array", tickvals=list(C.PLAETZE))
    return _fest(fig, 340, "Plätze je Brücke (beim Laden zugleich das Auftragsfenster)", "Container je Brückenstunde")


def empfindlich(zeilen: list):
    """Änderung des Umschlags gegen den Standard. `zeilen`: (Annahme-Text, {Variante: Differenz})."""
    fig = go.Figure()
    texte = [z[0] for z in zeilen]
    for variante in zeilen[0][1]:
        fig.add_trace(go.Bar(y=texte, x=[z[1][variante] for z in zeilen], name=C.VARIANTE_KURZ[variante], orientation="h",
                             marker_color=C.VARIANTE_FARBE[variante], hovertemplate="%{x:+.1f} Container je Brückenstunde<extra>%{y}</extra>"))
    fig.update_layout(barmode="group")
    fig.update_yaxes(autorange="reversed")
    return _fest(fig, 480, "Änderung des Umschlags gegen den Standard (Container je Brückenstunde)", "")
