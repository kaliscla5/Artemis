"""Coffre : la zone la plus récente, ouverte une seule fois par identité d'essai (spec § 5.5).

Les ouvertures sont enregistrées dans `labo/sorties/registre/coffre.json` (liste de
`{"identite", "ouvert_le", "resultat"}`), écrites avant que le résultat ne soit rendu.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from labo.juge.registre import DOSSIER_REGISTRE, _ecrire_atomique
from labo.moteur.couts import Couts
from labo.moteur.execution import simuler
from labo.moteur.mesures import mesurer
from labo.strategies.base import Strategie

CHEMIN_COFFRE = DOSSIER_REGISTRE / "coffre.json"
MOTIF_DEJA_OUVERT = "coffre déjà ouvert pour cet essai"


def ouvertures(chemin: Path = CHEMIN_COFFRE) -> list[dict]:
    chemin = Path(chemin)
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else []


def _juger(bougies: pd.DataFrame, strategie: Strategie, params: dict, couts: Couts, barre: dict) -> dict:
    try:
        trades = simuler(bougies, strategie, params, couts, barre["compte"], barre["risque"])
    except Exception as erreur:  # noqa: BLE001 — une stratégie qui plante échoue au coffre
        return {"passe": False, "mesures": None,
                "motif": f"la stratégie a planté : {str(erreur) or type(erreur).__name__}"}
    mesures = mesurer(trades, barre["compte"])
    if mesures["trades"] < barre["trades_min"]:
        motif = f"moins de {barre['trades_min']} trades au coffre"
    elif mesures["resultat_usd"] <= 0:
        motif = "coffre en perte"
    else:
        motif = "coffre en gain"
    return {"passe": motif == "coffre en gain", "mesures": mesures, "motif": motif}


def ouvrir(
    identite: str,
    bougies: pd.DataFrame,
    strategie: Strategie,
    params: dict,
    couts: Couts,
    barre: dict,
    *,
    chemin: Path = CHEMIN_COFFRE,
) -> dict | None:
    """Juge l'essai sur le coffre (bougies à l'unité de la stratégie) ; None s'il a déjà été ouvert.

    Passe si le résultat après coûts est positif avec au moins `trades_min` trades.
    """
    chemin = Path(chemin)
    deja = ouvertures(chemin)
    if any(o["identite"] == identite for o in deja):
        return None
    resultat = _juger(bougies, strategie, params, couts, barre)
    deja.append({
        "identite": identite,
        "ouvert_le": datetime.now(UTC).isoformat(timespec="seconds"),
        "resultat": resultat,
    })
    _ecrire_atomique(chemin, json.dumps(deja, ensure_ascii=False, indent=2) + "\n")
    return resultat
