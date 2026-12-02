"""Ancres : quelques essais mesurés une fois sur une tranche figée, revérifiés à chaque passage (spec § 5.5).

Chaque ancre garde tout ce qu'il faut pour être remesurée à l'identique, sans dépendre de la longueur
de l'historique ni des fichiers de stratégie actuels : la copie de stratégie du registre, les
paramètres, la source et les dates de la tranche, le compte, le risque et les coûts utilisés.
Si une ancre ne revient pas, le passage s'arrête avant d'écrire quoi que ce soit.
"""

import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from labo.donnees.stockage import lire
from labo.donnees.unites import reechantillonner
from labo.juge.registre import _ecrire_atomique, charger_strategie
from labo.moteur.couts import Couts
from labo.moteur.execution import simuler
from labo.moteur.mesures import mesurer

CHEMIN_ANCRES = Path(__file__).with_name("ancres.json")
CHOIX = (("pause-1j", 2), ("barre-1j", 1))  # (stratégie, nombre de premiers points de sa grille)
DUREE_TRANCHE = pd.DateOffset(months=6)
TOLERANCE_USD = 0.01


def charger(chemin: Path = CHEMIN_ANCRES) -> dict:
    chemin = Path(chemin)
    if not chemin.exists():
        return {"ecrites": False, "ancres": []}
    return json.loads(chemin.read_text(encoding="utf-8"))


def _mesurer(ancre: dict, racine_donnees: Path, racine_registre: Path, cal: dict) -> dict:
    debut, fin = (pd.Timestamp(ancre[k], tz="UTC") for k in ("debut", "fin"))
    bougies = reechantillonner(lire(racine_donnees, ancre["source"], debut, fin), ancre["unite"], cal)
    couts = dict(ancre["couts"])
    couts["spread_par_heure"] = {int(h): v for h, v in couts["spread_par_heure"].items()}
    strategie = charger_strategie(ancre, racine_registre)
    trades = simuler(bougies, strategie, ancre["params"], Couts(**couts), ancre["compte"], ancre["risque"])
    m = mesurer(trades, ancre["compte"])
    return {"resultat_usd": m["resultat_usd"], "trades": m["trades"]}


def ecrire(
    entrees: list[dict],
    barre: dict,
    couts: Couts,
    racine_donnees: Path,
    racine_registre: Path,
    cal: dict,
    chemin: Path = CHEMIN_ANCRES,
) -> dict:
    """Choisit les ancres parmi les entrées du registre (dans l'ordre des essais), les mesure, les écrit."""
    debut_recherche, fin_recherche = (pd.Timestamp(d, tz="UTC") for d in barre["zones"]["recherche"])
    fin = min(debut_recherche + DUREE_TRANCHE, fin_recherche)
    choisies = []
    for strategie_id, nombre in CHOIX:
        candidates = [e for e in entrees if e["strategie_id"] == strategie_id][:nombre]
        if len(candidates) < nombre:
            raise SystemExit(f"ancres impossibles : {strategie_id} absente des essais")
        choisies += candidates
    ancres = []
    for entree in choisies:
        ancre = {
            **{k: entree[k] for k in ("identite", "strategie_id", "famille", "module_source", "unite", "params")},
            "source": barre["source_recherche_validation"],
            "debut": debut_recherche.isoformat(),
            "fin": fin.isoformat(),
            "compte": barre["compte"],
            "risque": barre["risque"],
            "couts": asdict(couts),
        }
        ancre.update(_mesurer(ancre, racine_donnees, racine_registre, cal))
        ancres.append(ancre)
    contenu = {"ecrites": True, "ancres": ancres}
    _ecrire_atomique(Path(chemin), json.dumps(contenu, ensure_ascii=False, indent=2) + "\n")
    return contenu


def _usd(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def verifier(contenu: dict, racine_donnees: Path, racine_registre: Path, cal: dict) -> None:
    """Arrête le passage si une ancre ne revient pas (écart > 0,01 USD ou nombre de trades différent)."""
    for ancre in contenu["ancres"]:
        m = _mesurer(ancre, racine_donnees, racine_registre, cal)
        if m["trades"] != ancre["trades"] or abs(m["resultat_usd"] - ancre["resultat_usd"]) > TOLERANCE_USD:
            raise SystemExit(
                f"ancre {ancre['strategie_id']} {json.dumps(ancre['params'])} ne revient pas : "
                f"{_usd(m['resultat_usd'])} USD et {m['trades']} trades "
                f"au lieu de {_usd(ancre['resultat_usd'])} USD et {ancre['trades']} trades"
            )
