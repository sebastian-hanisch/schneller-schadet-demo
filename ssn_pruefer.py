"""Prüfer für die Bedingungen von Glasserman und Yao (1992) an kleinen Uhrenmodellen.

(M') ist laut der Arbeit gleichwertig zur Monotoniebedingung (M): Für ausführbare Ereignisfolgen s1, s2 mit den Zählvektoren N(s1), N(s2)
gilt  N(s1) = N(s2)  ⇒  nach beiden Folgen sind dieselben Ereignisse aktiv,  und
      N(s1) + e_a = N(s2)  ⇒  was nach s1 aktiv ist (außer a), ist auch nach s2 aktiv.
(C): Sind a und b zugleich aktiv, sind beide Reihenfolgen möglich und führen in denselben Zustand. Aus (C) folgt (M).

Ein gefundener Verstoß ist ein Nachweis. „Bis Länge L kein Verstoß“ ist kein Beweis; nur (C) in einem endlichen Zustandsraum, der ganz
durchsucht wurde, ist einer.
"""

from dataclasses import dataclass

from ssn_modelle import Modell


@dataclass(frozen=True)
class ZeugeM:
    art: str              # "gleich": gleiche Zählung, andere aktive Ereignisse; "mehr": ein Ereignis mehr schaltet eines ab
    folge1: tuple
    folge2: tuple
    zusatz: str | None = None        # art "mehr": die Ereignisart, die in folge2 einmal öfter vorkommt


@dataclass(frozen=True)
class ZeugeC:
    folge: tuple
    a: str
    b: str


def erreichbar(modell: Modell, laenge: int):
    """Je Länge bis `laenge`: Zählvektor -> {Zustand: erste Folge dorthin}; außerdem alle erreichten Zustände mit je einer Folge."""
    stelle = {e: i for i, e in enumerate(modell.ereignisse)}
    null = (0,) * len(modell.ereignisse)
    ebene = {(null, modell.start): ()}
    nach_zaehlung = {null: {modell.start: ()}}
    zustaende = {modell.start: ()}
    for _ in range(laenge):
        naechste = {}
        for (zaehlung, z), weg in ebene.items():
            for e in sorted(modell.aktiv(z)):
                z2 = modell.uebergang(z, e)
                neu = list(zaehlung)
                neu[stelle[e]] += 1
                schluessel = (tuple(neu), z2)
                if schluessel not in naechste:
                    naechste[schluessel] = weg + (e,)
                    nach_zaehlung.setdefault(schluessel[0], {}).setdefault(z2, weg + (e,))
                    zustaende.setdefault(z2, weg + (e,))
        ebene = naechste
    return nach_zaehlung, zustaende


def pruefe_gleiche_zaehlung(modell: Modell, nach_zaehlung: dict) -> ZeugeM | None:
    """Erster Teil von (M'): gleiche Zählung, gleiche aktive Ereignisse."""
    for gruppe in nach_zaehlung.values():
        eintraege = list(gruppe.items())
        erste = frozenset(modell.aktiv(eintraege[0][0]))
        for z, weg in eintraege[1:]:
            if frozenset(modell.aktiv(z)) != erste:
                return ZeugeM("gleich", eintraege[0][1], weg)
    return None


def pruefe_ein_ereignis_mehr(modell: Modell, nach_zaehlung: dict) -> ZeugeM | None:
    """Zweiter Teil von (M'): Ein zusätzliches Ereignis a schaltet nichts ab (außer vielleicht a selbst)."""
    for zaehlung, gruppe in nach_zaehlung.items():
        for i, a in enumerate(modell.ereignisse):
            mehr = list(zaehlung)
            mehr[i] += 1
            for z2, weg2 in nach_zaehlung.get(tuple(mehr), {}).items():
                for z1, weg1 in gruppe.items():
                    if not (set(modell.aktiv(z1)) - {a}) <= set(modell.aktiv(z2)):
                        return ZeugeM("mehr", weg1, weg2, a)
    return None


def pruefe_M_strich(modell: Modell, laenge: int) -> ZeugeM | None:
    """(M') über alle ausführbaren Folgen bis zur Länge `laenge`. None: bis dahin kein Verstoß."""
    nach_zaehlung, _ = erreichbar(modell, laenge)
    return pruefe_gleiche_zaehlung(modell, nach_zaehlung) or pruefe_ein_ereignis_mehr(modell, nach_zaehlung)


def vertauschbar(modell: Modell, z, a, b) -> bool:
    """(C) in einem Zustand für ein Paar aktiver Ereignisse."""
    za, zb = modell.uebergang(z, a), modell.uebergang(z, b)
    return b in modell.aktiv(za) and a in modell.aktiv(zb) and modell.uebergang(za, b) == modell.uebergang(zb, a)


def _pruefe_C_auf(modell: Modell, zustaende: dict) -> ZeugeC | None:
    for z, weg in zustaende.items():
        aktiv = sorted(modell.aktiv(z))
        for i, a in enumerate(aktiv):
            for b in aktiv[i + 1:]:
                if not vertauschbar(modell, z, a, b):
                    return ZeugeC(weg, a, b)
    return None


def pruefe_C(modell: Modell, laenge: int) -> ZeugeC | None:
    """(C) in allen Zuständen, die mit höchstens `laenge` Ereignissen erreicht werden."""
    return _pruefe_C_auf(modell, erreichbar(modell, laenge)[1])


@dataclass(frozen=True)
class CGanz:
    vollstaendig: bool            # True: der ganze erreichbare Zustandsraum wurde durchsucht
    zustaende: int
    zeuge: ZeugeC | None


def pruefe_C_ganz(modell: Modell, grenze: int = 5000) -> CGanz:
    """(C) auf dem ganzen erreichbaren Zustandsraum, falls er höchstens `grenze` Zustände hat. Ein Zeuge ist auch sonst ein Nachweis."""
    gesehen = {modell.start: ()}
    stapel = [modell.start]
    while stapel and len(gesehen) <= grenze:
        z = stapel.pop()
        for e in sorted(modell.aktiv(z)):
            z2 = modell.uebergang(z, e)
            if z2 not in gesehen:
                gesehen[z2] = gesehen[z] + (e,)
                stapel.append(z2)
    return CGanz(not stapel, len(gesehen), _pruefe_C_auf(modell, gesehen))


def ohne_unterbrechen(modell: Modell, laenge: int) -> bool:
    """Bleibt nach jedem Ereignis jedes andere aktive Ereignis aktiv? (alle Zustände bis `laenge` Ereignisse)"""
    for z in erreichbar(modell, laenge)[1]:
        for e in modell.aktiv(z):
            if not (set(modell.aktiv(z)) - {e}) <= set(modell.aktiv(modell.uebergang(z, e))):
                return False
    return True


def spiele_ab(modell: Modell, folge: tuple) -> list:
    """Die Folge Schritt für Schritt: je Schritt (Ereignis oder None am Start, Zustand, aktive Ereignisse). Fehler, wenn nicht ausführbar."""
    z = modell.start
    schritte = [(None, z, tuple(sorted(modell.aktiv(z))))]
    for e in folge:
        if e not in modell.aktiv(z):
            raise ValueError(f"{e} ist im Zustand {z} nicht aktiv")
        z = modell.uebergang(z, e)
        schritte.append((e, z, tuple(sorted(modell.aktiv(z)))))
    return schritte


def verletzte_eigenschaft(modell: Modell, zeuge: ZeugeM) -> tuple:
    """Ereignisse, die nach folge1 aktiv sind, nach folge2 aber nicht, obwohl (M') das verlangt (bei "gleich": in beide Richtungen)."""
    e1 = set(spiele_ab(modell, zeuge.folge1)[-1][2])
    e2 = set(spiele_ab(modell, zeuge.folge2)[-1][2])
    if zeuge.art == "gleich":
        return tuple(sorted(e1 ^ e2))
    return tuple(sorted((e1 - {zeuge.zusatz}) - e2))
