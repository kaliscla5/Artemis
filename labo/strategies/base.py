"""Format commun des stratégies : ce qu'elles déclarent et ce qu'elles rendent au moteur."""

from dataclasses import dataclass

import pandas as pd

from labo.donnees.unites import UNITES

SORTIE = "sortie"


class StrategieSansStop(Exception):
    """Entrée sans stop, ou stop du mauvais côté, ou à distance nulle."""


@dataclass(frozen=True)
class Entree:
    sens: int  # +1 achat, -1 vente
    stop: float
    objectif: float | None = None


class Strategie:
    """Classe de base. `decider` ne reçoit que les bougies jusqu'à t inclus."""

    id: str
    description: str
    unite: str
    grille: dict[str, list]

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        unite = getattr(cls, "unite", None)
        if unite is not None and unite not in UNITES:
            raise ValueError(f"unité inconnue : {unite}")

    def decider(self, bougies: pd.DataFrame, params: dict, en_position: int) -> "Entree | str | None":
        raise NotImplementedError
