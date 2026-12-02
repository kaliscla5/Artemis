"""Fait tourner le robot en mode démo : garde-fou, stop avec l'ordre, aucun envoi réel.

`python -m labo.robot.tourner` — lit la config, vérifie l'interrupteur éteint, prépare
une demande avec stop, passe le garde-fou, refuse l'ordre réel, écrit un battement
dans labo/sorties/robot.json. N'invente pas de trade. Aucune clé.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from labo.juge.registre import _ecrire_atomique
from labo.robot.demo import charger_config, preparer_demande
from labo.robot.garde_fou import GardeFouRefuse, Limites, verifier
from labo.robot.ordre_reel import INTERRUPTEUR, OrdreReelEteint, tenter_ordre

RACINE = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).resolve().parent / "config.json"
SORTIE = RACINE / "labo" / "sorties" / "robot.json"
DONNEES = RACINE / "labo" / "sorties" / "donnees.json"


def _prix_ref(config: dict) -> tuple[float, float]:
    """Prix de référence et stop (1 % en dessous pour un achat démo). Aucun inventé si close absente."""
    donnees = json.loads(DONNEES.read_text(encoding="utf-8")) if DONNEES.exists() else {}
    cours = donnees.get("dernier_cours") or {}
    if cours.get("c") is None:
        raise SystemExit("pas de dernier cours TradeLocker : impossible de tourner sans prix labo")
    prix = float(cours["c"])
    stop = prix * 0.99
    return prix, stop


def _onces(config: dict, prix: float, stop: float) -> float:
    compte = float(config.get("compte_usd", 10_000))
    risque = float(config.get("risque_par_trade", 0.01))
    distance = abs(prix - stop)
    if distance <= 0:
        raise SystemExit("distance au stop nulle")
    return round((risque * compte) / distance, 4)


def tourner(maintenant: datetime | None = None) -> dict:
    if INTERRUPTEUR is not False:
        raise SystemExit("interrupteur d'ordre réel allumé : arrêt")
    config = charger_config(CONFIG)
    if config.get("ordre_reel") or config.get("live"):
        raise SystemExit("config live/ordre_reel allumée : arrêt")
    if config.get("mode") != "demo":
        raise SystemExit("mode ≠ demo : arrêt")

    prix, stop = _prix_ref(config)
    onces = _onces(config, prix, stop)
    limites = Limites(
        risque_max_par_trade=float(config.get("risque_par_trade", 0.01)),
        live_autorise=False,
    )
    demande = preparer_demande(config, prix, stop, onces)
    try:
        propre = verifier(demande, limites, compte=float(config.get("compte_usd", 10_000)))
    except GardeFouRefuse as exc:
        rapport = {
            "etat": "bloque_garde_fou",
            "motif": str(exc),
            "mode": "demo",
            "ordre_reel": False,
            "live": False,
            "strategie_id": config.get("strategie_id"),
            "params": config.get("params"),
            "horodatage": (maintenant or datetime.now(UTC)).astimezone(UTC).isoformat(),
        }
        _ecrire_atomique(SORTIE, json.dumps(rapport, ensure_ascii=False, indent=2) + "\n")
        return rapport

    try:
        tenter_ordre({
            "symbole": propre.symbole,
            "sens": propre.sens,
            "stop": propre.stop,
            "onces": propre.onces,
            "live": False,
        })
        motif_ordre = "envoyé"  # ne doit pas arriver
        statut_ordre = "erreur"
    except OrdreReelEteint as exc:
        motif_ordre = str(exc)
        statut_ordre = "refusé"

    config["etat"] = "en_marche"
    config["demarre_le"] = config.get("demarre_le") or datetime.now(UTC).date().isoformat()
    config["dernier_battement"] = (maintenant or datetime.now(UTC)).astimezone(UTC).isoformat()
    config["note"] = (
        "Robot démo en marche. Interrupteur réel éteint. Live verrouillé. "
        "Stop avec l'ordre. Aucune clé. Aucun envoi."
    )
    _ecrire_atomique(CONFIG, json.dumps(config, ensure_ascii=False, indent=2) + "\n")

    rapport = {
        "etat": "en_marche",
        "mode": "demo",
        "ordre_reel": False,
        "live": False,
        "interrupteur": False,
        "strategie_id": config.get("strategie_id"),
        "params": config.get("params"),
        "dernier_prix_labo": prix,
        "stop": propre.stop,
        "onces": propre.onces,
        "ordre": {"statut": statut_ordre, "motif": motif_ordre},
        "garde_fou": "ok",
        "horodatage": (maintenant or datetime.now(UTC)).astimezone(UTC).isoformat(),
        "texte": (
            "Démo en marche : demande avec stop validée par le garde-fou, "
            "ordre réel refusé (interrupteur éteint). Aucun courtier contacté."
        ),
    }
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    _ecrire_atomique(SORTIE, json.dumps(rapport, ensure_ascii=False, indent=2) + "\n")
    return rapport


def main() -> None:
    print(json.dumps(tourner(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
