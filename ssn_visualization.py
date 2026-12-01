"""Plotly-Abbildungen. Alle Achsen sind gesperrt (fixedrange), damit Touch-Geräte beim Scrollen nicht am Diagramm hängen bleiben.
Die Legende steht über dem Diagramm."""

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import ssn_constants as C
from ssn_evaluation import kurzname, langname

MIN = float(C.TICKS_JE_MIN)


def lock_axes(fig):
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    return fig


def _legende_oben(fig, hoehe, unten=50):
    oben = 100
    # Abstand der Legende in Pixeln über der Zeichenfläche: Darunter liegt noch der Titel des oberen Teilbilds.
    fig.update_layout(height=hoehe, margin=dict(l=10, r=10, t=oben, b=unten), plot_bgcolor="rgba(0,0,0,0)", separators=", ",
                      legend=dict(orientation="h", x=0, y=1 + 30 / (hoehe - oben - unten), yanchor="bottom"))
    return lock_axes(fig)


def _farbe(anlage, auftrag, klassen):
    if anlage == "A1":
        return C.COLOR_KLASSE[klassen[auftrag]]
    if anlage == "A3":
        return C.COLOR_KAI[auftrag[0]]
    return C.COLOR_BALKEN


def _balken(fig, zeile, lauf, anlage, klassen, fenster, markiert, spaete_auftraege, stationen):
    """Bearbeitungen eines Laufs im Zeitfenster. `markiert`: Menge (Station, Auftrag) mit verkürzter Zahl."""
    lo, hi = fenster
    eigene = [b for b in lauf.bearbeitungen if b.ende >= lo and b.start <= hi]
    if not eigene:
        return
    rand_farbe, rand_breite = [], []
    for b in eigene:
        if (b.station, b.auftrag) in markiert:
            rand_farbe.append(C.COLOR_GEKUERZT)
            rand_breite.append(4)
        elif b.auftrag in spaete_auftraege:
            rand_farbe.append(C.COLOR_SPAETER)
            rand_breite.append(2.5)
        else:
            rand_farbe.append("rgba(255,255,255,0.9)")
            rand_breite.append(1)
    fig.add_trace(go.Bar(
        y=[stationen[b.station] for b in eigene], x=[(b.ende - b.start) / MIN for b in eigene], base=[b.start / MIN for b in eigene],
        orientation="h", width=0.7, showlegend=False,
        marker=dict(color=[_farbe(anlage, b.auftrag, klassen) for b in eigene], line=dict(color=rand_farbe, width=rand_breite)),
        text=[kurzname(anlage, b.auftrag, klassen) for b in eigene], textposition="inside", insidetextanchor="middle",
        textangle=0, textfont=dict(color="white", size=11), constraintext="inside",
        customdata=[[langname(anlage, b.auftrag, klassen), b.start / MIN, b.ende / MIN, (b.ende - b.start) / MIN] for b in eigene],
        hovertemplate="%{customdata[0]}<br>Beginn %{customdata[1]:.2f} min, Ende %{customdata[2]:.2f} min<br>"
                      "Dauer %{customdata[3]:.2f} min<extra></extra>"), row=zeile, col=1)


def _ankuenfte(fig, zeile, lauf, anlage, klassen, fenster, gekuerzt):
    lo, hi = fenster
    da = [(t, a) for a, t in lauf.ankunft.items() if lo <= t <= hi]
    abgewiesen = set(lauf.abgewiesen)
    for auswahl, symbol, farbe, groesse in (
            ([x for x in da if x[1] not in abgewiesen and x[1] not in gekuerzt], "line-ns-open", "#555555", 11),
            ([x for x in da if x[1] in gekuerzt], "diamond", C.COLOR_GEKUERZT, 12),
            ([x for x in da if x[1] in abgewiesen], "x", C.COLOR_SPAETER, 11)):
        if auswahl:
            fig.add_trace(go.Scatter(
                x=[t / MIN for t, _ in auswahl], y=["Ankünfte"] * len(auswahl), mode="markers", showlegend=False,
                marker=dict(symbol=symbol, size=groesse, color=farbe, line=dict(color=farbe, width=2)),
                customdata=[[langname(anlage, a, klassen), "abgewiesen" if a in abgewiesen else "Ankunft"] for _, a in auswahl],
                hovertemplate="%{customdata[0]}: %{customdata[1]} bei %{x:.2f} min<extra></extra>"), row=zeile, col=1)


def _abgaenge(fig, zeile, zeiten, vergleich, fenster):
    """Abgänge mit ihrer Nummer n. `vergleich`: die Abgänge des anderen Laufs (None: Ausgangslauf, alle neutral)."""
    lo, hi = fenster
    gruppen = {"gleich": [], "spaeter": [], "frueher": []}
    for n, t in enumerate(zeiten, start=1):
        if not lo <= t <= hi:
            continue
        art = "gleich"
        if vergleich is not None and n <= len(vergleich):
            art = "spaeter" if t > vergleich[n - 1] else "frueher" if t < vergleich[n - 1] else "gleich"
        gruppen[art].append((n, t))
    for art, farbe, symbol in (("gleich", C.COLOR_GLEICH, "circle"), ("frueher", C.COLOR_FRUEHER, "triangle-left"),
                               ("spaeter", C.COLOR_SPAETER, "triangle-right")):
        if gruppen[art]:
            fig.add_trace(go.Scatter(
                x=[t / MIN for _, t in gruppen[art]], y=["Abgänge"] * len(gruppen[art]), mode="markers", showlegend=False,
                marker=dict(symbol=symbol, size=11, color=farbe), customdata=[n for n, _ in gruppen[art]],
                hovertemplate="%{customdata}. Abgang bei %{x:.2f} min<extra></extra>"), row=zeile, col=1)


def _legendeneintrag(fig, name, farbe, symbol="square", offen=False):
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=name,
                             marker=dict(symbol=symbol + ("-open" if offen else ""), size=11, color=farbe,
                                         line=dict(color=farbe, width=2))), row=1, col=1)


def build_paar(paar, vergleich, klassen, fenster: tuple, zeiger: int, gekuerzt_basis: set, gekuerzt_schnell: set,
               gekuerzte_ankuenfte: set):
    """Zwei Gantt-Streifen auf einer Zeitachse: oben der Ausgangslauf, unten der verkürzte. `fenster` und `zeiger` in Ticks.
    `gekuerzt_basis` / `gekuerzt_schnell`: (Station, Auftrag) der Balken, deren Zahl verkürzt wird bzw. wurde."""
    anlage = paar.einstellung.anlage
    stationen = C.ANLAGEN[anlage].stationen
    reihen = (["Ankünfte"] if anlage != "A3" else []) + list(stationen) + ["Abgänge"]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.11,
                        subplot_titles=("Ausgangslauf", "Verkürzter Lauf"))
    if anlage == "A1":
        _legendeneintrag(fig, "Eilauftrag (E)", C.COLOR_KLASSE[0])
        _legendeneintrag(fig, "Standardauftrag (S)", C.COLOR_KLASSE[1])
    if anlage == "A3":
        _legendeneintrag(fig, "Container von Kaikran 1", C.COLOR_KAI[0])
        _legendeneintrag(fig, "Container von Kaikran 2", C.COLOR_KAI[1])
    _legendeneintrag(fig, "verkürzte Zahl", C.COLOR_GEKUERZT, offen=True)
    _legendeneintrag(fig, "Auftrag wird später fertig", C.COLOR_SPAETER, offen=True)
    _legendeneintrag(fig, "n-ter Abgang später", C.COLOR_SPAETER, "triangle-right")
    _legendeneintrag(fig, "n-ter Abgang früher", C.COLOR_FRUEHER, "triangle-left")
    _legendeneintrag(fig, "erste geänderte Wahl", C.COLOR_WAHL, "line-ns", offen=True)
    spaet = set(vergleich.spaet_auftrag)
    _balken(fig, 1, paar.basis, anlage, klassen, fenster, gekuerzt_basis, set(), stationen)
    _balken(fig, 2, paar.schnell, anlage, klassen, fenster, gekuerzt_schnell, spaet, stationen)
    if anlage != "A3":
        _ankuenfte(fig, 1, paar.basis, anlage, klassen, fenster, gekuerzte_ankuenfte)
        _ankuenfte(fig, 2, paar.schnell, anlage, klassen, fenster, gekuerzte_ankuenfte)
    _abgaenge(fig, 1, paar.basis.abgaenge, None, fenster)
    _abgaenge(fig, 2, paar.schnell.abgaenge, paar.basis.abgaenge, fenster)
    if vergleich.wahl is not None:
        for zeile, t in ((1, vergleich.wahl[4]), (2, vergleich.wahl[5])):
            if fenster[0] <= t <= fenster[1]:
                fig.add_vline(x=t / MIN, line=dict(color=C.COLOR_WAHL, width=3), row=zeile, col=1)
    if fenster[0] <= zeiger <= fenster[1]:
        fig.add_vline(x=zeiger / MIN, line=dict(color="rgba(90,90,90,0.8)", width=1.5, dash="dot"))
    for zeile in (1, 2):
        # type="category" ausdrücklich: Die Legendeneinträge sind die ersten Spuren in Zeile 1 und haben y = None. Ohne die Angabe hält
        # Plotly diese Achse im Browser für eine Zahlenachse, und der Ausgangslauf bleibt leer (im AppTest unsichtbar).
        fig.update_yaxes(type="category", categoryorder="array", categoryarray=reihen[::-1], range=[-0.5, len(reihen) - 0.5],
                         row=zeile, col=1)
    fig.update_xaxes(range=[fenster[0] / MIN, fenster[1] / MIN])
    fig.update_xaxes(title_text="Zeit in Minuten", row=2, col=1)
    fig.update_layout(barmode="overlay")
    return _legende_oben(fig, 190 + 2 * 38 * len(reihen))


def build_differenzen(paar, vergleich):
    """Über den ganzen Lauf: (oben) n-ter Abgang verkürzt minus n-ter Abgang vorher, (unten) Fertigzeit je Auftrag verkürzt minus
    vorher. Über der Nulllinie heißt später."""
    n_diff = [(s - b) / MIN for b, s in zip(paar.basis.abgaenge, paar.schnell.abgaenge)]
    auftraege = sorted((a for a in paar.basis.fertig if a in paar.schnell.fertig), key=lambda a: (paar.basis.fertig[a], str(a)))
    a_diff = [(paar.schnell.fertig[a] - paar.basis.fertig[a]) / MIN for a in auftraege]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=False, vertical_spacing=0.2,
                        subplot_titles=("Der n-te Abgang, Verschiebung in Minuten",
                                        "Derselbe Auftrag, Verschiebung seiner Fertigzeit in Minuten"))

    def farbe(werte):
        return [C.COLOR_SPAETER if v > 0 else C.COLOR_FRUEHER if v < 0 else C.COLOR_GLEICH for v in werte]

    fig.add_trace(go.Bar(x=list(range(1, len(n_diff) + 1)), y=n_diff, marker_color=farbe(n_diff), showlegend=False,
                         hovertemplate="%{x}. Abgang: %{y:+.2f} min<extra></extra>"), row=1, col=1)
    fig.add_trace(go.Bar(x=list(range(1, len(a_diff) + 1)), y=a_diff, marker_color=farbe(a_diff), showlegend=False,
                         hovertemplate="Auftrag an Stelle %{x} (Reihenfolge der Fertigzeiten vorher): %{y:+.2f} min<extra></extra>"),
                  row=2, col=1)
    for name, f in (("später", C.COLOR_SPAETER), ("früher", C.COLOR_FRUEHER)):
        _legendeneintrag(fig, name, f)
    fig.update_xaxes(title_text="Nummer n des Abgangs", row=1, col=1)
    fig.update_xaxes(title_text="Aufträge in der Reihenfolge, in der sie im Ausgangslauf fertig wurden", row=2, col=1)
    fig.add_hline(y=0, line=dict(color="rgba(90,90,90,0.7)", width=1))
    return _legende_oben(fig, 520)
