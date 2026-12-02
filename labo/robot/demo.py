"""Robot démo : prépare une demande avec stop, passe le garde-fou, refuse le live.

N'écrit pas d'ordre chez un courtier. Sert à brancher le journal papier plus tard.
"""

from __future__ import annotations

import json
from pathlib import Path

from labo.robot.garde_fou import DemandeOrdre, GardeFouRefuse, Limites, verifier
from labo.robot.ordre_reel import OrdreReelEteint, tenter_ordre

RACINE = Path(__file__).resolve().parent
CONFIG = RACINE / "config.json"


def charger_config(chemin: Path | None = None) -> dict:
    return json.loads(Path(chemin or CONFIG).read_text(encoding="utf-8"))


def preparer_demande(config: dict, prix_ref: float, stop: float, onces: float) -> DemandeOrdre:
    """Construit une demande XAUUSD. Le stop est toujours fourni."""
    return DemandeOrdre(
        symbole=config.get("symbole", "XAUUSD"),
        sens=1,
        prix_ref=prix_ref,
        stop=stop,
        onces=onces,
        live=bool(config.get("live")),
    )


def cycle_demo(prix_ref: float = 2650.0, stop: float = 2640.0, onces: float = 0.1) -> dict:
    """Un tour à sec : garde-fou puis refus d'ordre réel."""
    config = charger_config()
    limites = Limites(
        risque_max_par_trade=float(config.get("risque_par_trade", 0.01)),
        live_autorise=False,
    )
    demande = preparer_demande(config, prix_ref, stop, onces)
    propre = verifier(demande, limites, compte=float(config.get("compte_usd", 10_000)))
    try:
        tenter_ordre({
            "symbole": propre.symbole,
            "sens": propre.sens,
            "stop": propre.stop,
            "onces": propre.onces,
            "live": propre.live,
        })
        statut = "envoyé"  # ne doit jamais arriver tant que l'interrupteur est éteint
    except OrdreReelEteint as exc:
        statut = "refusé"
        motif = str(exc)
    else:
        motif = "interrupteur non respecté"
    return {
        "statut": statut,
        "motif": motif,
        "strategie_id": config.get("strategie_id"),
        "params": config.get("params"),
        "stop": propre.stop,
        "live": False,
        "ordre_reel": False,
    }


def main() -> None:
    try:
        rapport = cycle_demo()
    except GardeFouRefuse as exc:
        print("GARDE_FOU " + str(exc))
        raise SystemExit(1) from exc
    print(json.dumps(rapport, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
