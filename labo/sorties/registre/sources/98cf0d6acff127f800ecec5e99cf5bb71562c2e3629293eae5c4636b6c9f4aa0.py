"""Famille « pullback » : tendance 1h, retour 15 minutes sur l'EMA21, objectif 2R.

Tendance lue sur les heures **finies** agrégées depuis les 15 minutes :
achat seulement si clôture 1h > EMA200 et EMA50 > EMA200 ; vente l'inverse.

Entrée sur 15 minutes, une seule par jour UTC, dans 07:00–10:00 ou 12:30–15:30 UTC :
le prix touche l'EMA21, puis la clôture repasse de l'autre côté dans le sens de la
tendance. Stop = swing (5 bougies) ± 0,5 × ATR(14) ; si la distance au stop dépasse
2 × ATR, pas de trade. Objectif = 2R. Pas de stop mobile, pas de seconde sortie.

Grille d'un seul point, écrite avant le juge. Pas de calendrier d'annonces.
"""

import math

import pandas as pd

from labo.donnees.stockage import COLONNES
from labo.strategies.base import Entree, Strategie

PAS = pd.Timedelta(minutes=15)
HEURE = pd.Timedelta(hours=1)

# Fenêtres UTC : [début inclus, fin exclus) en minutes depuis minuit.
FENETRES = ((7 * 60, 10 * 60), (12 * 60 + 30, 15 * 60 + 30))


def _instant(t) -> pd.Timestamp:
    instant = pd.Timestamp(t)
    if instant.tzinfo is None:
        raise ValueError(f"bougie sans fuseau : {t}")
    return instant.tz_convert("UTC")


def _accumuler(moyenne: float | None, cours: float, longueur: int) -> float:
    """Moyenne exponentielle, même formule que pandas `ewm(span, adjust=False)`."""
    alpha = 2 / (longueur + 1)
    if moyenne is None:
        return cours
    return alpha * cours + (1 - alpha) * moyenne


def _params(params: dict) -> tuple[int, int, int, int, int, float, float, float]:
    try:
        ema_lente = params["ema_lente"]
        ema_rapide = params["ema_rapide"]
        ema_pullback = params["ema_pullback"]
        atr_n = params["atr"]
        swing = params["swing"]
        buffer_atr = params["buffer_atr"]
        cap_atr = params["cap_atr"]
        objectif_r = params["objectif_r"]
    except KeyError as exc:
        raise ValueError(f"paramètre manquant : {exc.args[0]}") from exc
    except TypeError as exc:
        raise ValueError("paramètres illisibles") from exc
    for nom, val in (("ema_lente", ema_lente), ("ema_rapide", ema_rapide),
                     ("ema_pullback", ema_pullback), ("atr", atr_n), ("swing", swing)):
        if type(val) is not int or val < 1:
            raise ValueError(f"{nom} non valable : {val}")
    if ema_rapide >= ema_lente:
        raise ValueError("ema_rapide doit être < ema_lente")
    for nom, val in (("buffer_atr", buffer_atr), ("cap_atr", cap_atr), ("objectif_r", objectif_r)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val <= 0:
            raise ValueError(f"{nom} non valable : {val}")
    return (
        ema_lente, ema_rapide, ema_pullback, atr_n, swing,
        float(buffer_atr), float(cap_atr), float(objectif_r),
    )


def _dans_fenetre(instant: pd.Timestamp) -> bool:
    minutes = instant.hour * 60 + instant.minute
    return any(debut <= minutes < fin for debut, fin in FENETRES)


def _h1(bougies: pd.DataFrame) -> pd.DataFrame:
    """Agrège les 15 minutes en heures finies."""
    if bougies.empty:
        return bougies.iloc[0:0].copy()
    t = pd.to_datetime(bougies["t"], utc=True)
    debut = t.dt.floor("1h")
    fin = debut + HEURE
    fin_donnees = t.iloc[-1] + PAS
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


class Pullback(Strategie):
    description = (
        "Pullback 15 minutes sur l'EMA21 dans le sens de la tendance 1h (EMA50/200), "
        "fenêtres Londres ou New York UTC, stop ATR, objectif 2R, une entrée par jour."
    )
    idee = (
        "Quand la tendance horaire est claire, un retour quinze minutes sur la moyenne "
        "rapide offre souvent une reprise dans le même sens."
    )
    unites = ("15min",)
    # Grille d'un seul point — écrite avant le juge, ne touche pas à la barre.
    grille = {
        "ema_lente": [200],
        "ema_rapide": [50],
        "ema_pullback": [21],
        "atr": [14],
        "swing": [5],
        "buffer_atr": [0.5],
        "cap_atr": [2.0],
        "objectif_r": [2.0],
    }

    def __init__(self, unite: str):
        super().__init__(unite)
        if unite != "15min":
            raise ValueError(f"pullback ne lit que les bougies de 15 minutes, reçu : {unite}")
        self.id = "pullback-15min"
        self._raz()

    def _raz(self) -> None:
        self._precedent: pd.Timestamp | None = None
        self._n = 0
        self._ema21: float | None = None
        self._trs: list[float] = []
        self._prev_c: float | None = None
        self._h1_n = 0
        self._ema50: float | None = None
        self._ema200: float | None = None
        self._h1_c: float | None = None
        self._jour_pris = None

    def _avancer_15m(self, o: float, h: float, l: float, c: float, ema_pullback: int, atr_n: int) -> float | None:
        self._ema21 = _accumuler(self._ema21, c, ema_pullback)
        tr = h - l
        if self._prev_c is not None:
            tr = max(tr, abs(h - self._prev_c), abs(l - self._prev_c))
        self._prev_c = c
        self._trs.append(float(tr))
        if len(self._trs) > atr_n:
            self._trs = self._trs[-atr_n:]
        if len(self._trs) < atr_n:
            return None
        return sum(self._trs) / atr_n

    def _rejouer_h1(self, bougies: pd.DataFrame, ema_lente: int, ema_rapide: int) -> None:
        h1 = _h1(bougies)
        if len(h1) == self._h1_n:
            return
        # La série a changé de longueur d'heures : on recalcule depuis le début
        # seulement si on a sauté des heures (reprise / non préfixe).
        if len(h1) < self._h1_n:
            self._ema50 = None
            self._ema200 = None
            self._h1_n = 0
            self._h1_c = None
        for i in range(self._h1_n, len(h1)):
            c = float(h1["c"].iloc[i])
            self._ema50 = _accumuler(self._ema50, c, ema_rapide)
            self._ema200 = _accumuler(self._ema200, c, ema_lente)
            self._h1_c = c
        self._h1_n = len(h1)

    def _tendance(self) -> int:
        if None in (self._ema50, self._ema200, self._h1_c):
            return 0
        if self._h1_c > self._ema200 and self._ema50 > self._ema200:
            return 1
        if self._h1_c < self._ema200 and self._ema50 < self._ema200:
            return -1
        return 0

    def decider(self, bougies: pd.DataFrame, params: dict, en_position: int):
        (
            ema_lente, ema_rapide, ema_pullback, atr_n, swing,
            buffer_atr, cap_atr, objectif_r,
        ) = _params(params)
        if not isinstance(bougies, pd.DataFrame) or not {"t", "o", "h", "l", "c"} <= set(bougies.columns):
            raise ValueError("bougies illisibles")
        if bougies.empty:
            return None

        t = _instant(bougies["t"].iloc[-1])
        if self._precedent is not None:
            attendu = self._precedent + PAS
            if t != attendu:
                # Série non prolongée : tout recommencer.
                self._raz()
        # Avancer barre par barre uniquement sur le préfixe croissant du moteur.
        if self._n == 0 or t == (self._precedent + PAS if self._precedent is not None else t):
            if self._n == 0 and len(bougies) > 1:
                # Premier appel avec déjà une histoire : rejouer le préfixe.
                self._raz()
                for i in range(len(bougies) - 1):
                    row = bougies.iloc[i]
                    self._avancer_15m(
                        float(row["o"]), float(row["h"]), float(row["l"]), float(row["c"]),
                        ema_pullback, atr_n,
                    )
                    self._n += 1
                    self._precedent = _instant(row["t"])
                self._rejouer_h1(bougies.iloc[:-1], ema_lente, ema_rapide)

        row = bougies.iloc[-1]
        o, h, l, c = float(row["o"]), float(row["h"]), float(row["l"]), float(row["c"])
        atr = self._avancer_15m(o, h, l, c, ema_pullback, atr_n)
        self._n += 1
        self._precedent = t
        self._rejouer_h1(bougies, ema_lente, ema_rapide)

        if en_position != 0:
            return None  # stop / objectif gérés par le moteur ; pas de 2ᵉ sortie

        if atr is None or self._ema21 is None:
            return None
        tendance = self._tendance()
        if tendance == 0:
            return None
        if not _dans_fenetre(t):
            return None
        jour = t.floor("1D")
        if self._jour_pris == jour:
            return None

        ema21 = self._ema21
        if tendance == 1:
            if not (l <= ema21 and c > ema21):
                return None
        else:
            if not (h >= ema21 and c < ema21):
                return None

        fenetre = bougies.iloc[-min(swing, len(bougies)) :]
        if tendance == 1:
            swing_prix = float(fenetre["l"].min())
            stop = swing_prix - buffer_atr * atr
        else:
            swing_prix = float(fenetre["h"].max())
            stop = swing_prix + buffer_atr * atr

        distance = abs(c - stop)
        if distance <= 0 or not math.isfinite(distance):
            return None
        if distance > cap_atr * atr:
            return None
        if tendance * (c - stop) <= 0:
            return None

        objectif = c + tendance * objectif_r * distance
        self._jour_pris = jour
        return Entree(tendance, stop, objectif)
