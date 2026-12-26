"""Schadet „schneller“ nie? - interaktive Konzept-Demo
Sebastian Hanisch - Operations Research und Machine Learning

Teil der Linie „Ereignisdiskrete Simulation“: Eine Bearbeitungszeit wird kürzer, alle anderen Zufallszahlen bleiben. Kommt dann ein
n-ter Abgang oder ein bestimmter Auftrag später? Fünf kleine Anlagen mit angenommenen Werten, gepaarte Läufe, der Satz von
Glasserman und Yao (1992) mit einem Prüfer für seine Bedingungen. Aufbau nach DEMO-PLAYBOOK.md (§2).

Lauffähig mit: streamlit run app.py
"""
# ruff: noqa: E402  (die Hilfsimporte stehen absichtlich hinter dem ersten Aufruf von modul_frisch)

import json
from bisect import bisect_left
from pathlib import Path

import streamlit as st

import modul_frisch

modul_frisch.aktualisieren(__file__)      # vor den Hilfsimporten: nach einem Update neu laden, bevor einzelne Namen importiert werden

import ssn_constants as C
import ssn_evaluation as E
import ssn_modelle as M
import ssn_pruefer as P
import ssn_visualization as V
from ssn_layout import dunkles_design, kopf_css
from ssn_presets import (
    SETTING_SPECS,
    bounds,
    init_session_state_defaults,
    load_permalink_settings,
    merke,
    randomize_seed,
    seed_widget,
    sidebar_presets,
    sync_query_params,
    wert,
)
from ssn_zulaessig import klassen_aus_plan, pruefe_lauf

modul_frisch.aktualisieren(__file__)      # zweiter Aufruf: Stand der eben erst geladenen Hilfsmodule merken

st.set_page_config(page_title="Schadet „schneller“ nie? – Sebastian Hanisch", layout="wide")
zahl, prozent, minuten = E.zahl, E.prozent, E.minuten
GITHUB = "https://github.com/sebastian-hanisch/"


@st.cache_data(show_spinner=False)
def _vorgerechnet():
    return json.loads((Path(__file__).resolve().parent / "precomputed_sweep.json").read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False, max_entries=24)
def _paar(e):
    return E.rechne_paar(e, protokoll=True)


@st.cache_data(show_spinner=False, max_entries=16)
def _haeufigkeit(e):
    return E.haeufigkeit(e)


@st.cache_data(show_spinner=False, max_entries=24)
def _pruefen(kuerzel):
    m = M.MODELLE[kuerzel]
    tiefe = C.PRUEFTIEFE[len(m.ereignisse)]
    return tiefe, P.pruefe_M_strich(m, tiefe), P.pruefe_C(m, tiefe), P.pruefe_C_ganz(m)


def tabelle(kopf, zeilen):
    """Kleine Markdown-Tabelle."""
    text = "| " + " | ".join(kopf) + " |\n|" + "---|" * len(kopf) + "\n"
    return text + "".join("| " + " | ".join(z) + " |\n" for z in zeilen)


# Fester Kopf: nur der Titel bleibt beim Scrollen oben (Stylesheet in ssn_layout.py).
st.html(kopf_css(dunkles_design()))
with st.container(key="kopf"):
    st.title("⏩ Schadet „schneller“ nie?")
st.markdown(
    f"""
**Hilft eine schnellere Maschine auch in diesem Lauf?** Eine **Bearbeitungszeit** wird kürzer, **alle anderen Zufallszahlen bleiben**. Verglichen werden
**gepaarte Läufe**: Kommt ein **n-ter Abgang** später, wird ein **bestimmter Lkw** später fertig? Fünf kleine Anlagen eines Umschlaghofs mit
angenommenen Werten, Teil der Linie „Ereignisdiskrete Simulation“ (nach „Gleichzeitige Ereignisse“). Wie viel gemeinsame Zufallszahlen die Streuung
einer geschätzten Differenz senken, ist eine andere Frage: [Gekoppelte Ziehungen]({GITHUB}gekoppelte-ziehungen-demo) und
[Output-Analyse]({GITHUB}output-analysis-demo).

Weiter unten: **🚧 Wo die Annahmen enden**, der Ausklapper **⚠️ Annahmen, Grenzen und bekannte Probleme** und die **📐 Mathematische Formulierung**.
"""
)

# erklaerseite:einfach:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/schneller-schadet-erklaert.json, nicht von Hand ändern)
with st.expander("💬 In einfachen Worten"):
    st.markdown(
        """
Wird eine Arbeit beschleunigt, erwartet man, dass nichts später fertig wird. Im Durchschnitt kann das stimmen, im einzelnen Fall nicht unbedingt: Endet eine Arbeit früher, entscheidet der Kran früher, wen er als Nächsten nimmt, und ein Lkw, der kurz danach kommt, muss dann womöglich länger warten. Die Demo rechnet denselben Ablauf zweimal mit denselben Zufallszahlen, einmal mit kürzerer Arbeit, und vergleicht. „Keine Abfahrt später“ heißt dabei nicht „kein Lkw später“, und es kommt darauf an, ob eine gewürfelte Dauer am Lkw oder am Arbeitsschritt des Krans hängt. Alle Anlagenwerte sind angenommen; das Modell ist stark vereinfacht.

[Ausführlich und verständlich erklärt, mit Fachteil](https://sebastianhanisch.net/schneller-schadet-erklaert.html)
        """
    )
# erklaerseite:einfach:end

with st.expander("So funktioniert der Vergleich", expanded=True):
    st.markdown(
        """
1. **Gepaarte Läufe:** Zuerst der Ausgangslauf. Dann derselbe Lauf mit denselben Zufallszahlen, nur ausgewählte Zahlen sind kürzer.
2. **Zwei verschiedene Fragen:** Der **n-te Abgang** ist der n-te Auftrag, der die Anlage verlässt, gleich welcher es ist. Ein **bestimmter Auftrag** ist
   immer derselbe Lkw bzw. Container. „Kein n-ter Abgang später“ heißt nicht „kein Lkw später“.
3. **Zuordnung der Zufallszahlen:** Beim Verkürzen wandert eine Zahl mit dem, woran sie hängt. Beide Zuordnungen haben hier **denselben Ausgangslauf**; erst der
   verkürzte Lauf unterscheidet sie.
4. **Nie später:** Für Modelle, in denen Zustände nur durch Ereignisse wechseln und nichts unterbrochen wird, gibt es nach Glasserman und Yao (1992) eine
   Bedingung **(M)**. In Worten: Was nach einer Ereignisfolge aussteht, steht auch nach jeder Folge aus, in der jedes Ereignis mindestens so oft vorkam, außer
   es kam dort schon öfter vor. Gilt (M) (bei eindeutigen Übergängen und gleich schnell laufenden Uhren), so macht eine kürzere Uhrzeit **kein n-tes Ereignis**
   später. Die einfacher prüfbare Bedingung **(C)** verlangt, dass zwei zugleich ausstehende Ereignisse in beiden Reihenfolgen in denselben Zustand führen;
   aus (C) folgt (M). Der Satz spricht **nur über Ereigniszeiten**.
"""
    )
    st.markdown("**Die fünf Anlagen** (alle Werte sind Annahmen, mittlere Zeiten in Minuten):")
    st.markdown(tabelle(("Kürzel", "Anlage", "Ankunftsabstand", "Bearbeitung", "Wahl, die sich ändern kann"), [
        ("A1", C.ANLAGEN["A1"].name, "je Klasse 5", "2", "welcher Auftrag als nächster (Eil vor Standard)"),
        ("A2", C.ANLAGEN["A2"].name, "1,25", "2", "welcher Kran"),
        ("A3", C.ANLAGEN["A3"].name, "keiner (geschlossen)", "Kaikran 4,57, Blockkran 2",
         "zu welchem Kaikran das Fahrzeug zurückfährt (außerdem kann sich die Reihenfolge am Blockkran ändern)"),
        ("A4", C.ANLAGEN["A4"].name, "2,5", "Gate 1,6, Kran 2", "keine"),
        ("A5", C.ANLAGEN["A5"].name, "2,5", "2", "Annahme oder Abweisung (nur „abweisen“)"),
    ]))
    st.markdown("**Woran eine Zufallszahl hängen kann** (nur A1 und A2 bieten eine Wahl):")
    st.markdown(tabelle(("Auswahl", "Welche Zahl bekommt eine beginnende Bearbeitung?", "Anlagen"), [
        (C.ZUORDNUNG_NAMEN["auftrag"], "die Zahl des Auftrags (A1: der k-te Auftrag einer Klasse bekommt die k-te Zahl der Klasse)", "A1, A2"),
        (C.ZUORDNUNG_NAMEN["bedienung"], "die n-te Zahl, gleich welcher Auftrag die n-te Bedienung ist; geht, weil beide Klassen dieselbe "
         "Verteilung haben", "A1"),
        (C.ZUORDNUNG_NAMEN["kran"], "die m-te Zahl dieses Krans; bei zwei gleichen Kränen eine Programmierweise, kein Merkmal der Anlage",
         "A2"),
        (C.ZUORDNUNG_NAMEN["station"], "die m-te Zahl der Station", "A3, A4, A5 (fest)"),
    ]))

st.caption("🔗 Die Adresszeile oben spiegelt Ihre aktuelle Konfiguration wider – einfach kopieren, um ein Szenario zu teilen.")

load_permalink_settings()
init_session_state_defaults()

with st.sidebar:
    sidebar_presets()  # Schnellstart oben, das aktive Preset ist hervorgehoben
    st.header("⚙️ Einstellungen")
    st.markdown("**Anlage**")
    anlage = st.selectbox("Anlage", list(C.ANLAGEN), format_func=lambda k: f"{k}: {C.ANLAGEN[k].name}", key="anlage_select")
    if anlage in ("A1", "A2"):
        schluessel = "zua1_radio" if anlage == "A1" else "zua2_radio"
        seed_widget(schluessel)
        st.radio("Woran hängt die Zufallszahl?", list(C.ANLAGEN[anlage].zuordnungen), format_func=C.ZUORDNUNG_NAMEN.get, key=schluessel)
        merke(schluessel)
        if anlage == "A2":
            st.caption("„Zum Kran“ ist bei zwei gleichen Kränen eine Programmierweise.")
    if anlage == "A5":
        seed_widget("voll_radio")
        st.radio("Wenn die Station voll ist", list(C.VERHALTEN_NAMEN), format_func=C.VERHALTEN_NAMEN.get, key="voll_radio")
        merke("voll_radio")

    st.markdown("**Was wird kürzer?**")
    if C.ANLAGEN[anlage].ankunft_waehlbar:
        seed_widget("ziel_radio")
        st.radio("Welche Zahlen", list(C.ZIEL_NAMEN), format_func=C.ZIEL_NAMEN.get, key="ziel_radio",
                 help="Die Frage nach der schnelleren Maschine betrifft nur die Bearbeitungszeiten. Frühere Ankünfte sind ein anderer Eingriff.")
        merke("ziel_radio")
    umfang = st.radio("Umfang", list(C.UMFANG_NAMEN), format_func=C.UMFANG_NAMEN.get, key="umfang_radio")
    regel = E.Einstellung(anlage, zu_a1=wert("zua1_radio"), zu_a2=wert("zua2_radio")).regel
    ziel = wert("ziel_radio") if C.ANLAGEN[anlage].ankunft_waehlbar else "bedienung"
    if E.gruppe_wirkt(anlage, regel, ziel, umfang):
        gruppen = E.gruppen_fuer(anlage, regel, ziel)
        seed_widget("gruppe_select", gruppen)
        st.selectbox("Welche Gruppe" if umfang == "gruppe" else "An welcher Station", list(gruppen),
                     format_func=lambda c, g=gruppen: g.get(c, c), key="gruppe_select")
        merke("gruppe_select")
    if umfang != "alle":
        seed_widget("faktor_slider")
        st.slider("Neue Dauer in % der alten", *bounds("faktor_slider"), step=C.FAKTOR_SCHRITT, key="faktor_slider",
                  help="Neuer Wert = dieser Anteil der alten Dauer, abgerundet, mindestens 1 ms.")
        merke("faktor_slider")
    if umfang == "eine":
        seed_widget("nummer_slider")
        st.slider("Nummer (Auftrag, Lkw oder Bearbeitung)", *bounds("nummer_slider"), key="nummer_slider",
                  help="A1, A2: die Bearbeitung des k-ten Auftrags. A3: die k-te Bearbeitung der gewählten Station. A4: Lkw k an der gewählten "
                       "Station. A5: die k-te Bedienung bzw. bei Ankünften der Abstand vor Lkw k. Hat der Ausgangslauf weniger, gilt die letzte.")
        merke("nummer_slider")

    st.markdown("**Lauf**")
    st.slider("Aufträge je Lauf", *bounds("n_slider"), step=C.N_SCHRITT, key="n_slider",
              help="A3: so viele Container verlassen den Blockkran. A5 „abweisen“: so viele Lkw kommen an.")
    st.number_input("Zufalls-Seed", *bounds("seed_input"), key="seed_input", step=1)
    st.button("🎲 Neue Zufallszahlen ziehen", width="stretch", on_click=randomize_seed)

sync_query_params({k: wert(k) for k in SETTING_SPECS})

einstellung = E.normalisiere(E.Einstellung(
    anlage=anlage, zu_a1=wert("zua1_radio"), zu_a2=wert("zua2_radio"), voll=wert("voll_radio"), ziel=wert("ziel_radio"), umfang=umfang,
    faktor=int(wert("faktor_slider")), nummer=int(wert("nummer_slider")), gruppe=wert("gruppe_select"), n=int(wert("n_slider")),
    seed=int(wert("seed_input"))))
anlage_daten = C.ANLAGEN[anlage]
signatur = "_".join(str(x) for x in vars(einstellung).values())

with st.spinner("Ausgangslauf und verkürzter Lauf werden gerechnet …"):
    paar = _paar(einstellung)
v = E.vergleiche(paar)
klassen = klassen_aus_plan(paar.plan) if anlage == "A1" else None

verletzt = (pruefe_lauf(paar.basis, anlage, einstellung.basis_regel, paar.zahlen_grund, klassen, einstellung.verhalten)
            + pruefe_lauf(paar.schnell, anlage, einstellung.regel, paar.zahlen_schnell, klassen, einstellung.verhalten))
if verletzt:
    st.error("Ein Plan verletzt eine Regel der Anlage: " + "; ".join(sorted(set(verletzt))) + ". Die Zahlen unten sind nicht verlässlich.")

# --- Hauptansicht --------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🔁 Derselbe Zufall, kürzere Zeiten")
zuordnung_text = f"{C.ZUORDNUNG_NAMEN[einstellung.regel]}. " if anlage in ("A1", "A2") else (
    f"{C.VERHALTEN_NAMEN[einstellung.verhalten]}. " if anlage == "A5" else "")
st.caption(f"{anlage}: {anlage_daten.name}. {zuordnung_text}{einstellung.n} Aufträge je Lauf, Zufalls-Seed {einstellung.seed}.")
if einstellung.ziel == "ankunft":
    st.warning("Hier werden **Ankunftsabstände** kürzer. Das ist **keine schnellere Maschine**: Die Aufträge kommen früher.")
st.markdown(f"**Kürzer wird:** {E.beschreibe_kuerzung(paar, klassen)}")
if einstellung.umfang == "eine" and paar.nummer is not None and paar.nummer != einstellung.nummer:
    st.caption(f"Die Station hat im Ausgangslauf nur {paar.nummer} Bearbeitungen; es gilt die letzte.")

m1, m2, m3 = st.columns(3)
m1.metric("Spätere n-te Abgänge", zahl(len(v.spaet_n), 0),
          delta=f"größte {minuten(v.groesste_n)}" if v.spaet_n else "keiner", delta_color="off")
m2.metric("Später fertige Aufträge", zahl(len(v.spaet_auftrag), 0),
          delta=f"größte {minuten(v.groesste_auftrag)}" if v.spaet_auftrag else "keiner", delta_color="off")
vorher, nachher = v.durchlauf_mittel
differenz = nachher - vorher
# Delta immer als „verkürzt minus Ausgangslauf“; Vorzeichen mit ASCII-Minus, damit Streamlit die Farbe richtig setzt.
m3.metric("Mittlere Durchlaufzeit, verkürzt", f"{zahl(nachher, 2)} min",
          delta=f"{differenz:+.2f}".replace(".", ",") + " min gegen Ausgangslauf",
          delta_color="off" if round(differenz, 2) == 0 else "inverse",
          help="Mittel über die bedienten unter den Aufträgen des Ausgangslaufs (bei A5 „abweisen“ kann sich in den beiden Läufen die Menge "
               "der bedienten unterscheiden; A3: Container, die in beiden Läufen fertig werden).")
art, text = E.verdict_paar(len(v.spaet_n), v.groesste_n, len(v.spaet_auftrag), v.groesste_auftrag, v.frueher_n,
                           E.beweis_fuer(einstellung, "abgang"), v.wahl is not None, einstellung.ziel, len(v.neu_abgewiesen))
getattr(st, art)(text)
zusatz = []
if anlage == "A5" and einstellung.verhalten == "abweisen":
    zusatz.append(f"Abgewiesen: Ausgangslauf {len(paar.basis.abgewiesen)}; im verkürzten Lauf werden {len(v.neu_abgewiesen)} vorher bediente "
                  f"Lkw abgewiesen und {len(v.neu_angenommen)} vorher abgewiesene bedient. Ein abgewiesener Lkw zählt nicht als „später fertig“.")
if anlage == "A5" and einstellung.verhalten == "anhalten":
    zusatz.append(f"Zufahrt angehalten: {paar.basis.anhalten}-mal im Ausgangslauf, {paar.schnell.anhalten}-mal verkürzt.")
if anlage == "A4":
    zusatz.append(f"Blockierungen des Gates: {paar.basis.blockierungen} im Ausgangslauf, {paar.schnell.blockierungen} verkürzt.")
if v.nie:
    zusatz.append(f"Container des Ausgangslaufs, die der verkürzte Lauf bis zu seinem Ende nicht fertigstellt: {len(v.nie)}. Er endet dann "
                  "erst nach doppelt so vielen Abgängen. Sie zählen als später fertig; ihre Verspätung ist nur eine untere Schranke.")
zusatz.append(f"Gleichstände (zwei Ereignisse zum selben Tick): {paar.basis.gleichstaende} im Ausgangslauf, {paar.schnell.gleichstaende} "
              "verkürzt.")
st.caption(" ".join(zusatz))

# --- Ausschnitt um die Abzweigung ---------------------------------------------------------------------------------------------------------

st.markdown("### Um die Abzweigung, Schritt für Schritt")
st.markdown(f"**Erste geänderte Wahl:** {E.beschreibe_wahl(paar, v.wahl, klassen)}")
ereignisse = sorted({z[0] for z in paar.basis.protokoll} | {z[0] for z in paar.schnell.protokoll})
mitte = min(bisect_left(ereignisse, E.abzweigung(paar, v)), len(ereignisse) - 1)
unten, oben = max(0, mitte - 30), min(len(ereignisse) - 1, mitte + 60)
if oben > unten:
    schritt = st.slider("Schritt um die Abzweigung (Zeitpunkte beider Läufe)", unten + 1, oben + 1, mitte + 1, key=f"schritt_{signatur}")
else:
    schritt = unten + 1
zeiger = ereignisse[schritt - 1]
anfang = ereignisse[max(0, schritt - 1 - 9)]
ende = ereignisse[min(len(ereignisse) - 1, schritt - 1 + 17)]
rand = max(C.TICKS_JE_MIN // 4, (ende - anfang) // 40)
fenster = (max(0, anfang - rand), ende + rand)
st.plotly_chart(V.build_paar(paar, v, klassen, fenster, zeiger, *E.gekuerzte_balken(paar), E.gekuerzte_ankuenfte(paar)),
                width="stretch", key="gantt_chart")
st.caption("Grün umrandet: Bearbeitung mit verkürzter Zahl (grüne Raute: verkürzter Ankunftsabstand). Rot umrandet: Auftrag, der später fertig wird. "
           "Dreiecke in der Zeile „Abgänge“: der n-te Abgang liegt später (rot, nach rechts) oder früher (grün, nach links) als der n-te im "
           "Ausgangslauf; Zeiger auf einen Punkt zeigt n. Rotes Kreuz: abgewiesen. Gepunktete Linie: Zeitpunkt des Schritts.")
st.markdown(f"**Zustand bei {minuten(zeiger)}** (nach allen Ereignissen bis dahin):")
spalte_basis, spalte_schnell = st.columns(2)
for spalte, titel, lauf in ((spalte_basis, "Ausgangslauf", paar.basis), (spalte_schnell, "Verkürzter Lauf", paar.schnell)):
    with spalte:
        st.markdown(f"*{titel}*")
        st.dataframe([{"Ort": ort, "Belegung": inhalt} for ort, inhalt in E.zustand_zum_zeitpunkt(lauf, anlage, zeiger, klassen)],
                     hide_index=True, width="stretch")

st.markdown("### Über den ganzen Lauf")
st.plotly_chart(V.build_differenzen(paar, v), width="stretch", key="differenz_chart")
st.caption("Über der Nulllinie liegt „später“. Oben wird der n-te Abgang mit dem n-ten verglichen, unten derselbe Auftrag mit sich selbst; Aufträge, "
           "die nur in einem Lauf fertig werden, fehlen unten.")

st.markdown("---")

# --- Kernabschnitt ------------------------------------------------------------------------------------------------------------------------

st.markdown("## ❓ Wie oft, und wann nie?")
vor = _vorgerechnet()
mittel_art, mittel_text = E.verdict_mittel(vor["mittel"])
st.markdown(
    f"""
**Die kurze Antwort hat vier Teile.**
1. **Im Mittel** kam in 15 verschiedenen Modellfällen (die Tabelle hat {len(vor["mittel"])} Zeilen; G*, H* und J* wiederholen G, H und J in doppelter
   Zeiteinheit) der betrachtete späte Systemabgang früher, wenn die Dauern von Bearbeitungsuhren auf 70 % verkürzt wurden
   (Reiter „Im Mittel“; kein Satz).
2. **Im einzelnen Lauf** kann ein Abgang später kommen. In diesen fünf Anlagen geht jedem späteren **n-ten Abgang** eine **geänderte Wahl** voraus: Bei gleichen Wahlen
   entsteht er aus Maximum, Summe und Sortieren der Zahlen. Bei den zwei Kaikränen kann ein einzelner Container trotzdem später werden, weil er am
   Blockkran den Platz wechselt. Nicht jede geänderte Wahl macht etwas später.
3. **Es hängt daran, woran die Zufallszahl hängt.** Am Kran mit Vorrang (A1) ist „zum Auftrag“ die Fassung mit späteren Abgängen und „zur n-ten Bedienung“
   die ohne. Bei zwei Kränen (A2) ist es die Bindung an den Auftrag, die ohne spätere Abgänge auskommt (dort zugleich die an die n-te Bedienung, weil
   der Reihe nach begonnen wird).
4. **„Nie später“ gilt für den n-ten Abgang, nicht von selbst für einen bestimmten Lkw.** In A1 „zur n-ten Bedienung“ und, bei kürzeren Bearbeitungen, in
   A5 „abweisen“ ist ein späterer n-ter Abgang ausgeschlossen, und trotzdem kann ein einzelner Auftrag später fertig werden.
"""
)
st.markdown("**Was diese Demo für die gewählte Einstellung ausschließen kann:**")
ausschluss = []
for groesse, name in E.GROESSEN.items():
    b = E.beweis_fuer(einstellung, groesse)
    ausschluss.append((name, "kein Nachweis in dieser Demo" if b is None else f"ausgeschlossen ({'Satz' if b.art == 'Satz' else 'Rekursion'})",
                       "–" if b is None else b.voraussetzung))
st.markdown(tabelle(("Frage", "Nachweis", "Voraussetzung"), ausschluss))

paar_schluessel = E.haeufigkeit_schluessel(einstellung)
if st.button(f"🔁 {zahl(C.PAARE, 0)} Paare rechnen", key="paare_button", type="primary"):
    st.session_state["paare_fuer"] = paar_schluessel
if st.session_state.get("paare_fuer") == paar_schluessel:
    with st.spinner(f"{zahl(C.PAARE, 0)} Paare werden gerechnet (einige Sekunden) …"):
        zelle = _haeufigkeit(paar_schluessel)
    for groesse in E.GROESSEN:
        art, text = E.verdict_haeufigkeit(groesse, getattr(zelle, groesse), zelle.paare, E.beweis_fuer(einstellung, groesse))
        getattr(st, art)(text)
    mediane = E.paare_medians(zelle)
    st.dataframe([{
        "Frage": E.GROESSEN[g], "Paare mit Befund": zahl(getattr(zelle, g), 0), "Anteil": prozent(zelle.anteil(g)),
        "Median der größten Verspätung (betroffene Paare)": "–" if mediane.get(g) is None else minuten(mediane[g]),
    } for g in E.GROESSEN], hide_index=True, width="stretch")
    art, text = E.verdict_wahlen(zelle.abgang, zelle.ohne_wahl, zelle.abweichend, zelle.paare)
    getattr(st, art)(text)
    rest = []
    if anlage == "A5" and einstellung.verhalten == "abweisen":
        rest.append(f"In {prozent(zelle.anteil('neu_abgewiesen'))} der Paare wird ein vorher bedienter Lkw abgewiesen.")
    if anlage == "A4":
        rest.append(f"Blockierungen des Gates je Ausgangslauf: im Median {zahl(E.quantil(zelle.blockierungen, 0.5), 0)}, "
                    f"mindestens {zahl(zelle.blockierungen[0], 0)}.")
    lose = [x for x, wirkt in (("die Nummer (1 bis 40)", einstellung.umfang == "eine"),
                               ("die Gruppe bzw. Station", E.gruppe_wirkt(anlage, einstellung.regel, einstellung.ziel, einstellung.umfang))) if wirkt]
    rest.append(f"Die Paare haben feste Zufalls-Seeds ab {zahl(C.PAAR_SEED_START, 0)}, unabhängig vom Zufalls-Seed oben"
                + (f"; je Paar neu gelost werden {' und '.join(lose)}." if lose else "."))
    st.caption(" ".join(rest))
else:
    st.caption(f"Die Rechnung läuft über {zahl(C.PAARE, 0)} gepaarte Läufe der gewählten Anlage, Zuordnung und Art der Verkürzung und dauert "
               "einige Sekunden.")

st.markdown("---")

# --- Reiter -------------------------------------------------------------------------------------------------------------------------------

st.markdown("## 🔬 Wann nie? Prüfer, kleine Modelle, Mittelwerte")
reiter_pruefer, reiter_modelle, reiter_mittel, reiter_gleich, reiter_weg = st.tabs(
    ["🔎 Prüfer (M) und (C)", "🗂️ 14 kleine Modelle", "📊 Im Mittel", "⚖️ Gleichstände", "✅ Zweiter Rechenweg"])

with reiter_pruefer:
    modell_anlage = M.modell_zur_anlage(anlage, einstellung.regel, einstellung.verhalten)
    if modell_anlage is None:
        st.info("Für zwei Kräne mit „Zahl gehört zum Auftrag“ gibt es hier kein Uhrenmodell: Zwei Bedienungen laufen zugleich, und ihre Zahlen "
                "hängen an der Auftragsnummer, nicht an einer festen Uhr. Der Nachweis ist hier die Rekursion von Kiefer und Wolfowitz. "
                "Vorgewählt ist das Modell der anderen Zuordnung („zum Kran“).")
    vorwahl = "I" if modell_anlage is None else modell_anlage.kuerzel.rstrip("*")
    kuerzel = st.selectbox("Modell prüfen", list(M.MODELLE), index=list(M.MODELLE).index(vorwahl),
                           format_func=lambda k: f"{k}: {M.MODELLE[k].name}", key=f"pruef_{anlage}_{vorwahl}")
    if modell_anlage is not None and kuerzel == vorwahl:
        st.caption("Dieses Uhrenmodell beschreibt die gewählte Anlage (es zählt nur und kennt keine Auftragsnummern).")
    else:
        st.caption("Dieses Modell ist **nicht** die gewählte Anlage mit ihrer Zuordnung.")
    modell = M.MODELLE[kuerzel]
    tiefe, zeuge_m, zeuge_c, c_ganz = _pruefen(kuerzel)
    art, text = E.verdict_pruefer(zeuge_m, zeuge_c, c_ganz.vollstaendig, c_ganz.zeuge, c_ganz.zustaende, tiefe)
    getattr(st, art)(text)
    if kuerzel in E.URTEIL_DER_ARBEIT:
        st.markdown(f"**In der Arbeit:** {E.URTEIL_DER_ARBEIT[kuerzel]}")
    st.caption(f"Geprüft: (M') über alle ausführbaren Ereignisfolgen bis Länge {tiefe}; (M') ist laut Arbeit gleichwertig zu (M). Ereignisarten: "
               f"{E.EREIGNIS_ERKLAERUNG[kuerzel]}")
    if zeuge_c is not None:
        st.markdown(f"**(C) ist verletzt:** Nach der Folge „{' '.join(zeuge_c.folge) or '(leer)'}“ führen „{zeuge_c.a} {zeuge_c.b}“ und "
                    f"„{zeuge_c.b} {zeuge_c.a}“ nicht in denselben Zustand (oder eines schaltet das andere ab).")
    if zeuge_m is not None:
        st.markdown("**Zeuge gegen (M), zwei Ereignisfolgen zum Abspielen:**")
        laenge = max(len(zeuge_m.folge1), len(zeuge_m.folge2))
        stelle = st.slider("Ereignisse abgespielt", 0, laenge, laenge, key=f"zeuge_{kuerzel}")
        links, rechts = st.columns(2)
        for spalte, nr, folge in ((links, 1, zeuge_m.folge1), (rechts, 2, zeuge_m.folge2)):
            schritte = P.spiele_ab(modell, folge)
            k = min(stelle, len(folge))
            with spalte:
                gezeigt = " ".join(f"**{x}**" if i < k else x for i, x in enumerate(folge)) or "(leer)"
                st.markdown(f"Folge {nr}: {gezeigt}")
                st.markdown(f"Zustand: `{schritte[k][1]}`  \nAktive Ereignisse: {', '.join(schritte[k][2]) or 'keine'}")
        fehlend = ", ".join(P.verletzte_eigenschaft(modell, zeuge_m))
        if zeuge_m.art == "gleich":
            st.markdown(f"Beide Folgen enthalten jedes Ereignis gleich oft, aber am Ende sind verschiedene Ereignisse aktiv: Unterschied bei "
                        f"**{fehlend}**.")
        else:
            st.markdown(f"Folge 2 enthält ein „{zeuge_m.zusatz}“ mehr als Folge 1. Trotzdem ist **{fehlend}** nach Folge 1 aktiv, nach "
                        "Folge 2 aber nicht.")

with reiter_modelle:
    einheit = st.radio("Zähleinheit", ["system", "ereignis"], horizontal=True, key="einheit_radio",
                       format_func={"system": "ein n-ter Systemabgang später", "ereignis": "irgendein n-tes Ereignis später"}.get)
    zeilen = []
    for z in vor["tabelle"]:
        zeile = {"Modell": z["modell"], "Beschreibung": z["name"],
                 "(M)": "Verstoß" if z["m_verletzt"] else f"kein Verstoß bis L={z['tiefe']}",
                 "(C)": "bewiesen" if z["c_bewiesen"] else ("Verstoß" if z["c_verletzt"] else f"kein Verstoß bis L={z['tiefe']}"),
                 "Faustregel": "Schaden möglich" if z["faustregel"] else "kein Schaden"}
        for ziel_k, kurz in (("bedienung", "Bedienung"), ("ankunft", "Ankunft")):
            for art_k, art_name in (("eine", "eine Zahl"), ("uhr", "eine Uhr"), ("alle", "alle")):
                zeile[f"{kurz}: {art_name}"] = None if z[ziel_k] is None else z[ziel_k][einheit][art_k]
        zeilen.append(zeile)
    spalten = {name: st.column_config.NumberColumn(format="%.1f %%") for name in zeilen[0] if ":" in name}
    st.dataframe(zeilen, hide_index=True, width="stretch", column_config=spalten, height=35 * len(zeilen) + 40)
    for ziel_k in ("bedienung", "ankunft"):
        art, text = E.verdict_tabelle(vor["tabelle"], ziel_k, einheit)
        getattr(st, art)(text)
    meta = vor["meta"]
    kontrolle = vor["positivkontrolle"]
    gefunden = [k for k, w in kontrolle.items() if max(w.values()) > 0]
    nie = [k for k in kontrolle if k not in gefunden]
    st.caption(f"Anteil von {zahl(meta['paare'], 0)} Paaren; Ausgangslauf {meta['ereignisse']} Ereignisse, verglichen wird bis zu seinem Ende. "
               "„Eine Zahl“: eine Uhr und einer ihrer ersten 40 Plätze gelost, auf 30 %. „Eine Uhr“: alle Zahlen einer gelosten Uhr auf 70 %. "
               "„Alle“: jede Zahl der Zielart einzeln auf 50 bis 100 %. Leere Felder: das Modell hat keine Ankünfte. Gegenprobe mit "
               "absichtlich falscher Zuordnung (ein gemeinsamer Strom in der Reihenfolge, in der die Uhren gestellt werden) in den Modellen "
               f"ohne Verstoß: aufgefallen in {len(gefunden)} von {len(kontrolle)}"
               + (f", nicht in Modell {', '.join(nie)}. In C ist diese Zuordnung gar nicht falsch (die Uhren werden dort immer in derselben Folge "
                  "gestellt)." if nie else ".")
               + " Das Lu-Kumar-Netz (N) ist hier nur eines der Modelle; warum ein solches Netz voll laufen kann, ist die Frage von „Jede Station "
                 "hat Luft, und das Netz läuft voll“.")

with reiter_mittel:
    st.dataframe([{
        "Modell": z["modell"], "Beschreibung": z["name"], "K": z["k"], "verkürzte Uhr (auf 70 %)": w["uhr"],
        "Änderung in %": w["rel"], "± (95 %)": w["halbbreite"], "Paare mit späterem K-tem Abgang": w["paare_spaeter"],
    } for z in vor["mittel"] for w in z["varianten"]], hide_index=True, width="stretch", column_config={
        "Änderung in %": st.column_config.NumberColumn(format="%.2f"), "± (95 %)": st.column_config.NumberColumn(format="%.2f"),
        "Paare mit späterem K-tem Abgang": st.column_config.NumberColumn(format="%.1f %%")})
    getattr(st, mittel_art)(mittel_text)
    st.caption(f"Mittlere Zeit bis zum K-ten Abgang des Gesamtsystems, relativ zum Ausgangslauf, {zahl(vor['meta']['mittel_paare'], 0)} Paare "
               "je Zeile; K = 60 % des Medians der Abgangszahl in 300 Ereignissen (200 Zahlensätze). G*, H*, I*, J*: dieselben Modelle mit den Werten der Demo "
               "(Bearbeitung 2 min, Auslastung 80 %). G*, H* und J* sind G, H und J in doppelter Zeiteinheit und liefern dieselben Zahlen; nur I* hat eine "
               "andere Auslastung. Die letzte Spalte zeigt: Auch wo das Mittel früher liegt, kann der K-te Abgang in "
               "einzelnen Paaren später kommen. Über einzelne Ereignisarten sagt die Tabelle nichts.")

with reiter_gleich:
    gl = vor["gleichstaende"]
    st.dataframe([{
        "Modell": z["modell"], "Beschreibung": z["name"], "Rangfolgen": z["rangfolgen"],
        "(M)": "Verstoß" if z["m_verletzt"] else "kein Verstoß", "(C)": "Verstoß" if z["c_verletzt"] else "kein Verstoß",
        "Zahlensätze mit verschiedenen Ereigniszeiten": z["zeiten"], "mit verschiedener Zustandsfolge": z["zustaende"],
    } for z in gl], hide_index=True, width="stretch", column_config={
        "Zahlensätze mit verschiedenen Ereigniszeiten": st.column_config.NumberColumn(format="%.1f %%"),
        "mit verschiedener Zustandsfolge": st.column_config.NumberColumn(format="%.1f %%")})
    art, text = E.verdict_gleichstaende(gl)
    getattr(st, art)(text)
    st.caption(f"Ganzzahlige Zeiten 1 bis 3, also sehr viele Gleichstände; {gl[0]['saetze']} Zahlensätze je Modell, "
               f"{vor['meta']['gleichstand_ereignisse']} Ereignisse, jede Rangfolge der Ereignisarten, verglichen bis zur frühesten Endzeit. "
               "Zustandsfolge: je Zeitpunkt der Zustand nach dessen letztem Ereignis. Was in einem Simulator an der Reihenfolge zum selben "
               "Zeitpunkt hängt, ist die Frage von „Gleichzeitige Ereignisse“.")

with reiter_weg:
    st.markdown("**Dasselbe Paar auf einem zweiten Weg gerechnet**, ohne die Ereignisliste des Simulators:")
    proben = E.gegenprobe(paar)
    for titel, weg, abgaenge, zweiter, gleich in proben:
        art, text = E.verdict_gegenprobe(gleich, len(abgaenge), weg)
        st.markdown(f"*{titel}*")
        getattr(st, art)(text)
    st.dataframe([{
        "n": n + 1,
        "Ausgangslauf, Ereignisliste": minuten(proben[0][2][n]), "Ausgangslauf, zweiter Weg": minuten(proben[0][3][n]),
        "verkürzt, Ereignisliste": minuten(proben[1][2][n]), "verkürzt, zweiter Weg": minuten(proben[1][3][n]),
    } for n in range(min(10, len(proben[0][2]), len(proben[0][3]), len(proben[1][2]), len(proben[1][3])))],
        hide_index=True, width="stretch")
    st.caption("Die ersten zehn Abgänge; verglichen sind alle. Alle Rechenwege stammen aus derselben Quelle: Ein gemeinsamer Denkfehler in den "
               "Annahmen wäre so nicht zu finden.")

st.markdown("---")

# --- Grenzen -------------------------------------------------------------------------------------------------------------------------------

st.subheader("🚧 Wo die Annahmen enden")
st.markdown(
    f"""
| Annahme | Was außerhalb gilt |
|---|---|
| Nichts wird unterbrochen | Der Satz setzt voraus, dass eine gestellte Uhr abläuft. Was mit einem unterbrochenen Auftrag geschieht, ist die Frage von „Die unterbrochene Uhr“. |
| Keine Ausfälle | Ob „kürzer schadet nie“ als Prüfbeziehung für eine Anlage mit Ausfällen taugt, ist damit nicht gesagt; das gehört zu „Einen Simulator prüfen“. |
| Aussagen über Ereigniszeiten | Über Wartezeiten, Schlangenlängen oder Zustände sagt der Satz nichts. |
| Kleine Anlagen, exponentielle Zeiten, höchstens 300 Aufträge | Wie oft etwas später kommt, ist hier gemessen; für andere Verteilungen und Anlagen folgt daraus nichts. |
| Netze mit Rückkehr | Ob ein Netz stabil bleibt, ist eine andere Frage („Jede Station hat Luft, und das Netz läuft voll“). |

**Verwandt, andere Frage:** Die [M/M/c-Demo]({GITHUB}mmc-queue-demo) prüft ihre Ereignisliste gegen Kiefer-Wolfowitz. In
[Output-Analyse]({GITHUB}output-analysis-demo) wartet das schnellere System bei gemeinsamen Zufallszahlen Lkw für Lkw nie länger (eine Spur, der Reihe
nach): Das folgt aus der Rekursion mit Maximum und Summe; hier geht es darum, wann das nicht mehr gilt. In
[LPT-Scheduling]({GITHUB}lpt-scheduling-demo) verliert eine im Mittel bessere Regel auf einer Instanz. Beim
[Braess-Paradox]({GITHUB}poa-braess-demo) kann eine zusätzliche Straße durch Eigennutz alle langsamer machen. Zum Vorrang in Warteschlangen:
[Prioritäts-Warteschlangen]({GITHUB}priority-queue-demo).
"""
)

with st.expander("⚠️ Annahmen, Grenzen und bekannte Probleme"):
    st.markdown(C.ANNAHMEN_MARKDOWN)

with st.expander("📐 Mathematische Formulierung"):
    # erklaerseite:lesehilfe:start (erzeugt von tools/set_demo_explainer.py (Website-Repo) aus tools/content/explainers/schneller-schadet-erklaert.json, nicht von Hand ändern)
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind ein Uhrenmodell und die Zahlen $\omega$; die verkürzten Zahlen $\omega'$ sind einzeln höchstens so groß. Gesucht ist, ob ein Ereignis oder ein Auftrag mit $\omega'$ später kommt.

| Symbol | Bedeutung |
|---|---|
| $s_0$, $E(s)$ | Startzustand; Menge der Uhren, die im Zustand $s$ laufen |
| $\sigma$, $\varphi(s,\sigma)$ | Folge von Ereignissen; Zustand nach dieser Folge ab $s$ |
| $N(\sigma)$, $N_\alpha(\sigma)$ | wie oft jede Ereignisart bzw. die Art $\alpha$ in $\sigma$ vorkommt |
| $\omega_\alpha(n)$, $T_\alpha(n)$ | Dauer beim $n$-ten Stellen der Uhr $\alpha$; Zeitpunkt ihres $n$-ten Ablaufs |
| $D_n$ | Zeitpunkt des $n$-ten Abgangs |
| $A_{(n)}$, $\tau_n$ | $n$-kleinste Ankunftszeit; Dauer der $n$-ten Bedienung |

[Schritt für Schritt erklärt, mit Herleitung und Literatur](https://sebastianhanisch.net/schneller-schadet-erklaert.html#fachleute)
        """
    )
    # erklaerseite:lesehilfe:end
    st.markdown(
        r"""
**Lesehilfe.** Gegeben sind ein Uhrenmodell (Zustände, Ereignisarten, aktive Uhren, eindeutiger Übergang $\varphi$) und die Zahlen $\omega$; die verkürzten
Zahlen $\omega'$ sind komponentenweise höchstens so groß. Gesucht ist, ob ein Ereignis mit $\omega'$ später kommt.

| Symbol | Bedeutung |
|---|---|
| $s_0$, $E(s)$ | Startzustand; Menge der im Zustand $s$ laufenden Uhren |
| $\sigma$ | ausführbare Folge von Ereignissen ab $s_0$ |
| $\varphi(s,\sigma)$ | Zustand nach der Folge $\sigma$ ab $s$ |
| $N(\sigma)$, $N_\alpha(\sigma)$ | Zählvektor der Folge; wie oft die Ereignisart $\alpha$ in $\sigma$ vorkommt |
| $\omega_\alpha(n)$ | Dauer beim $n$-ten Stellen der Uhr $\alpha$ |
| $T_\alpha(n)$ | Zeitpunkt des $n$-ten Vorkommens von $\alpha$ |
| $A_{(n)}$ | $n$-kleinste Ankunftszeit |
| $D_n$ | Zeitpunkt des $n$-ten Abgangs (bei Kiefer-Wolfowitz und beim Tandem: Abgang des $n$-ten Auftrags) |
| $\tau_n$ | Dauer der $n$-ten Bedienung |

**Bedingung (C)**, vertauschbar:
"""
    )
    st.markdown(r"$$\{\alpha,\beta\}\subseteq E(s)\;\Rightarrow\;\varphi(s,\alpha\beta)=\varphi(s,\beta\alpha)\quad(\text{beide Folgen ausführbar})$$")
    st.markdown(r"**Bedingung (M)** für alle ausführbaren Folgen $\sigma_1, \sigma_2$:")
    st.markdown(r"$$N(\sigma_1)\le N(\sigma_2)\;\Rightarrow\;E(\varphi(s_0,\sigma_1))\setminus\{\alpha: N_\alpha(\sigma_1)<N_\alpha(\sigma_2)\}"
                r"\subseteq E(\varphi(s_0,\sigma_2))$$")
    st.markdown("**Gleichwertige Fassung (M')**, die der Prüfer durchsucht; erster Teil:")
    st.markdown(r"$$N(\sigma_1)=N(\sigma_2)\;\Rightarrow\;E(\varphi(s_0,\sigma_1))=E(\varphi(s_0,\sigma_2))$$")
    st.markdown("zweiter Teil ($e_i$: ein zusätzliches Vorkommen von $\\alpha_i$):")
    st.markdown(r"$$N(\sigma_1)+e_i=N(\sigma_2)\;\Rightarrow\;E(\varphi(s_0,\sigma_1))\setminus\{\alpha_i\}\subseteq E(\varphi(s_0,\sigma_2))$$")
    st.markdown(
        """
Laut Proposition 3.1 folgt (M) aus (C), (M) und (M') sind gleichwertig, und aus (M) folgt, dass nichts unterbrochen wird. **Lemma 3.4** (für Modelle mit
eindeutigem Übergang und Uhrgeschwindigkeit 1): Unter (M) gilt
""",  # lint-ok: dezimalpunkt (Nummern der Sätze und Beispiele der Arbeit)
    )
    st.markdown(r"$$\omega'\le\omega\;\Rightarrow\;T_\alpha(n;\omega')\le T_\alpha(n;\omega)\quad\text{für alle }\alpha, n$$")
    st.markdown(
        """
**Satz 3.5** ist die Umkehrung: Ist (M) verletzt, lassen sich Uhrzeiten und ein Startzustand wählen, bei denen kürzere Zahlen die Ereigniszeiten nicht
mehr alle früher machen. Welche Uhr dafür kürzer werden muss, sagt er nicht. Beispiel 3.6 (Reihe mit Blockieren, hier A4) erfüllt (C); in Beispiel 3.7
(volle Station, hier A5) erfüllt die angehaltene Zufahrt (C), das Verlieren der Ankunft verletzt (M).

**Rekursionen** (die von Kiefer und Wolfowitz aus der Literatur, die anderen elementare eigene Herleitungen zu diesen Anlagen). Ein Kran ohne Leerlauf, Zahl gehört zur n-ten Bedienung, jede Auswahlregel:
"""
    )
    st.markdown(r"$$D_n=\max\left(D_{n-1},\,A_{(n)}\right)+\tau_n$$")
    st.markdown(
        r"Zwei gleiche Kräne, Zahl gehört zum Auftrag (Kiefer-Wolfowitz; $f_{(1)}$: frühestes Freiwerden), $s_j$ die Dauer des Auftrags $j$:")
    st.markdown(r"$$D_j=\max\left(A_j,\,f_{(1)}\right)+s_j$$")
    st.markdown("Gate vor Kran mit zwei Plätzen ($L_j$: Lkw $j$ verlässt das Gate, $g_j$, $k_j$: Dauern am Gate und am Kran):")
    st.markdown(r"$$L_j=\max\left(\max(A_j,L_{j-1})+g_j,\;D_{j-2}\right)$$")
    st.markdown(r"$$D_j=\max\left(L_j,\,D_{j-1}\right)+k_j$$")
    st.markdown("Zwei Plätze, abweisen ($i(n)$: Nummer der $n$-ten angenommenen Ankunft, $T_i$: Zeit der $i$-ten Ankunft):")
    st.markdown(r"$$i(n)=\min\{i>i(n-1):\;T_i\ge D_{n-2}\}$$")
    st.markdown(r"$$D_n=\max\left(D_{n-1},\,T_{i(n)}\right)+\tau_n$$")
    st.markdown(
        r"""
Bei **festen** Ankünften ist mit kleineren $\tau$ jede Menge $\{i>i(n-1): T_i\ge D_{n-2}\}$ mindestens so groß, also $i(n)$ nie größer und $D_n$ nie
später (Induktion). Werden Ankunftszeiten $T_i$ kleiner, kann eine Ankunft aus der Menge fallen: Dann gilt der Schluss nicht mehr.
Zwei Plätze, angehaltene Zufahrt ($a_j$: $j$-ter Ankunftsabstand, $s_j$: Dauer):
"""
    )
    st.markdown(r"$$A_j=\max\left(A_{j-1},\,D_{j-2}\right)+a_j,\qquad D_j=\max\left(D_{j-1},\,A_j\right)+s_j$$")
    st.markdown(
        """
**Warum vor jedem späteren n-ten Abgang eine geänderte Wahl liegt:** Mit denselben Wahlen (gleiche Reihenfolge am Vorrangkran, gleicher Kran, gleiches
Rückfahrtziel, gleiche Annahme) entsteht jeder n-te Abgang aus Maximum, Summe und Sortieren derselben Zahlen, und keines davon wird mit kleineren
Zahlen größer. Für einen bestimmten Container bei zwei Kaikränen gilt das nicht: Die Reihenfolge am Blockkran zählt hier nicht als Wahl und kann sich
ändern.

**Literatur.**
* Glasserman, P., Yao, D. D. (1992): Monotonicity in Generalized Semi-Markov Processes. *Mathematics of Operations Research* 17(1), 1–21.
  **Gelesen:** Einleitung, Abschnitte 2 und 3 mit den Beispielen 3.6 bis 3.8 sowie die Abschnitte 8 und 9, als Textauszug der Zeichenerkennung des
  gescannten Aufsatzes. Abschnitt 8 nennt für die Warteschlange mit einem Server, k Plätzen und Abweisen: Kürzere Bearbeitungen bei festen Ankünften
  verzögern kein Ereignis (für A5 hier selbst hergeleitet). Abschnitt 9: Bei mehreren gleichen Servern an einer unbegrenzten Warteschlange
  ist (M) mit einem Ereignis je Server verletzt; mit einem gemeinsamen Ereignis und mehreren Uhren, wobei die Zeit zum n-ten Auftrag gehört, gilt die
  erweiterte Bedingung (MX), und kürzere Bearbeitungen verzögern keinen Abgang.
* Kiefer, J., Wolfowitz, J. (1955): On the theory of queues with many servers. *Transactions of the American Mathematical Society* 78, 1–18.
  Die Rekursion ist hier nach Blanchet, Pei und Sigman, [arXiv:1512.07284](https://arxiv.org/abs/1512.07284), Abschnitt 2, Gleichung (1), übernommen
  (dort mit Restarbeiten, hier mit Zeitpunkten des Freiwerdens geschrieben).
* Erlang C: Zukerman, *Introduction to Queueing Theory and Stochastic Teletraffic Models*, [arXiv:1307.2968](https://arxiv.org/abs/1307.2968),
  Abschnitt 9.2. Vorrang ohne Unterbrechen: ebd., Abschnitt 16.7; als Ergebnis von Cobham (1954) zitiert bei Oz, Shneer und Ziedins,
  [arXiv:2003.14087](https://arxiv.org/abs/2003.14087), Gleichung (3).
* Das Lu-Kumar-Netz (zwei Stationen, vier Klassen, Weg 1→2→2→1) nach Zhao, Gurvich und Hasenbein,
  [arXiv:2303.17746](https://arxiv.org/abs/2303.17746), Abschnitt 3.3.
""",  # lint-ok: dezimalpunkt (Nummern der Beispiele der Arbeit)
    )

st.markdown("---")
st.caption(
    "Diese Demo ist Teil des Portfolios von [Sebastian Hanisch](https://sebastianhanisch.net) – "
    "Operations Research und Machine Learning ([Über mich](https://sebastianhanisch.net/ueber-mich.html)). "
    "Mehr zur Reihe: [Ereignisdiskrete Simulation: Uhr, Stau, Prüfung](https://sebastianhanisch.net/konzepte-ereignissimulation.html)."
)
