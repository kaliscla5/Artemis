"""Famille « sweep » : balayage d'un order block H4, entrée sur l'unité de la stratégie.

L'order block haussier est la dernière bougie baissière H4 avant une impulsion haussière :
une bougie dont le corps tient au moins `impulsion` fois la moyenne des `corps_ref`
corps précédents. Miroir pour l'order block baissier.

Le H4 est recalculé depuis les bougies de l'unité (15 minutes ou 1 heure). Seules les
périodes H4 finies comptent. Un OB est mort si une clôture H4 ultérieure le traverse
du mauvais côté.

L'entrée se décide sur l'unité de la stratégie : mèche strictement au-delà de l'OB,
clôture revenue dans la zone [bas, haut]. Stop = extrémité de cette mèche.
Objectif = plus haut (achat) ou plus bas (vente) des `haut_ref` bougies H4 qui
précèdent la bougie d'impulsion, plafonné à `objectif_r_max` fois la distance
clôture–stop. Breakeven demandé au moteur dès `breakeven_r` fois ce risque.

État tenu sur l'instance. Un appel qui ne prolonge pas la série déjà vue recommence.
"""

import math

import pandas as pd

from labo.donnees.stockage import COLONNES
from labo.strategies.base import Entree, Strategie

PAS = {"15min": pd.Timedelta(minutes=15), "1h": pd.Timedelta(hours=1)}
H4 = pd.Timedelta(hours=4)


def _params(params: dict) -> tuple[float, int, float, float, int]:
    try:
        impulsion = params["impulsion"]
        corps_ref = params["corps_ref"]
        objectif_r_max = params["objectif_r_max"]
        breakeven_r = params["breakeven_r"]
        haut_ref = params["haut_ref"]
    except KeyError as exc:
        raise ValueError(f"paramètre manquant : {exc.args[0]}") from exc
    except TypeError as exc:
        raise ValueError("paramètres illisibles") from exc
    if isinstance(impulsion, bool) or not isinstance(impulsion, (int, float)) or not math.isfinite(impulsion) or impulsion <= 0:
        raise ValueError(f"impulsion non valable : {impulsion}")
    if type(corps_ref) is not int or corps_ref < 1:
        raise ValueError(f"corps_ref non valable : {corps_ref}")
    if (
        isinstance(objectif_r_max, bool)
        or not isinstance(objectif_r_max, (int, float))
        or not math.isfinite(objectif_r_max)
        or objectif_r_max <= 0
    ):
        raise ValueError(f"objectif_r_max non valable : {objectif_r_max}")
    if (
        isinstance(breakeven_r, bool)
        or not isinstance(breakeven_r, (int, float))
        or not math.isfinite(breakeven_r)
        or breakeven_r <= 0
    ):
        raise ValueError(f"breakeven_r non valable : {breakeven_r}")
    if type(haut_ref) is not int or haut_ref < 1:
        raise ValueError(f"haut_ref non valable : {haut_ref}")
    return float(impulsion), corps_ref, float(objectif_r_max), float(breakeven_r), haut_ref


def _h4(bougies: pd.DataFrame, unite: str) -> pd.DataFrame:
    """Agrège l'unité en H4 finis, mêmes colonnes que le stockage."""
    if bougies.empty:
        return bougies.iloc[0:0].copy()
    pas = PAS[unite]
    t = pd.to_datetime(bougies["t"], utc=True)
    debut = t.dt.floor("4h")
    fin = debut + H4
    fin_donnees = t.iloc[-1] + pas
    df = bougies.assign(_debut=debut.to_numpy(), _fin=fin.to_numpy())
    df = df[df["_fin"] <= fin_donnees]
    if df.empty:
        return bougies.iloc[0:0].copy()
    agrege = (
        df.groupby("_debut", sort=True)
        .agg({"o": "first", "h": "max", "l": "min", "c": "last", "bid_c": "last", "ask_c": "last"})
        .rename_axis("t")
        .reset_index()
    )
    return agrege[COLONNES]


def _obs(h4: pd.DataFrame, impulsion: float, corps_ref: int, haut_ref: int) -> list[dict]:
    """Order blocks encore valides à la fin de la série H4."""
    if len(h4) <= corps_ref:
        return []
    o = h4["o"].to_numpy(dtype=float)
    h = h4["h"].to_numpy(dtype=float)
    l = h4["l"].to_numpy(dtype=float)
    c = h4["c"].to_numpy(dtype=float)
    t = h4["t"].to_numpy()
    corps = abs(c - o)
    valides: list[dict] = []
    for j in range(corps_ref, len(h4)):
        moy = float(corps[j - corps_ref : j].mean())
        if not math.isfinite(moy) or moy <= 0 or corps[j] < impulsion * moy:
            continue
        if c[j] > o[j]:
            sens, cherche = 1, -1
        elif c[j] < o[j]:
            sens, cherche = -1, 1
        else:
            continue
        k = None
        for i in range(j - 1, -1, -1):
            signe = 1 if c[i] > o[i] else -1 if c[i] < o[i] else 0
            if signe == cherche:
                k = i
                break
        if k is None:
            continue
        debut_ref = max(0, j - haut_ref)
        if debut_ref >= j:
            continue
        cible = float(h[debut_ref:j].max()) if sens == 1 else float(l[debut_ref:j].min())
        mort = False
        for i in range(j + 1, len(h4)):
            if sens == 1 and c[i] < l[k]:
                mort = True
                break
            if sens == -1 and c[i] > h[k]:
                mort = True
                break
        if mort:
            continue
        valides.append({
            "sens": sens,
            "haut": float(h[k]),
            "bas": float(l[k]),
            "fin_impulsion": pd.Timestamp(t[j]) + H4,
            "cible": cible,
        })
    return valides


class Sweep(Strategie):
    description = (
        "Balayage d'un order block H4 : mèche hors zone puis clôture dedans, "
        "sur quinze minutes ou une heure. Stop à la mèche, objectif l'ancien "
        "extrême H4 plafonné, breakeven une fois le trade parti."
    )
    idee = (
        "Un order block de quatre heures balayé puis repris donne souvent le début du vrai mouvement, "
        "avec un stop serré sous la mèche et une cible sur l'ancien extrême."
    )
    unites = ("15min", "1h")
    grille = {
        "impulsion": [1.5],
        "corps_ref": [20],
        "objectif_r_max": [2.0],
        "breakeven_r": [1.0],
        "haut_ref": [20],
    }

    def __init__(self, unite: str):
        super().__init__(unite)
        if unite not in PAS:
            raise ValueError(f"sweep ne lit que 15min ou 1h, reçu : {unite}")
        self.id = f"sweep-{unite}"
        self._precedent: pd.Timestamp | None = None
        self._pris: set[tuple] = set()

    def decider(self, bougies: pd.DataFrame, params: dict, en_position: int):
        impulsion, corps_ref, objectif_r_max, breakeven_r, haut_ref = _params(params)
        if en_position != 0:
            return None
        if not isinstance(bougies, pd.DataFrame) or not {"t", "o", "h", "l", "c"} <= set(bougies.columns):
            raise ValueError("bougies illisibles")
        if bougies.empty:
            return None
        derniere = bougies.iloc[-1]
        instant = pd.Timestamp(derniere["t"])
        if instant.tzinfo is None:
            raise ValueError(f"bougie sans fuseau : {derniere['t']}")
        instant = instant.tz_convert("UTC")
        # Reprise depuis zéro si la série ne prolonge pas l'appel précédent.
        if self._precedent is not None and len(bougies) >= 2:
            avant = pd.Timestamp(bougies["t"].iloc[-2]).tz_convert("UTC")
            if avant != self._precedent:
                self._pris = set()
        elif self._precedent is not None and len(bougies) < 2:
            self._pris = set()
        self._precedent = instant

        h4 = _h4(bougies, self.unite)
        obs = _obs(h4, impulsion, corps_ref, haut_ref)
        if not obs:
            return None
        o, h, l, c = (float(derniere[k]) for k in ("o", "h", "l", "c"))
        if any(pd.isna(x) for x in (o, h, l, c)):
            return None

        # Plus récent d'abord.
        for ob in reversed(obs):
            if instant < ob["fin_impulsion"]:
                continue
            cle = (ob["sens"], ob["haut"], ob["bas"], ob["fin_impulsion"].value)
            if cle in self._pris:
                continue
            if ob["sens"] == 1:
                if not (l < ob["bas"] and ob["bas"] <= c <= ob["haut"]):
                    continue
                stop = l
                distance = c - stop
                if distance <= 0:
                    continue
                cible = min(ob["cible"], c + objectif_r_max * distance)
                if cible <= c:
                    continue
                self._pris.add(cle)
                return Entree(1, stop, cible, breakeven_r)
            if not (h > ob["haut"] and ob["bas"] <= c <= ob["haut"]):
                continue
            stop = h
            distance = stop - c
            if distance <= 0:
                continue
            cible = max(ob["cible"], c - objectif_r_max * distance)
            if cible >= c:
                continue
            self._pris.add(cle)
            return Entree(-1, stop, cible, breakeven_r)
        return None

# Relance du juge après annulation du run #8.
