#!/usr/bin/env python3
"""Bascule d'ordre réel. Éteinte.

INTERRUPTEUR est False. Tant qu'il le reste, toute tentative lève
OrdreReelEteint et s'arrête là. Ce module n'a pas de clé, pas d'adresse
de courtier, et pas d'envoi.
"""

INTERRUPTEUR = False


class OrdreReelEteint(RuntimeError):
    """Rien n'a été envoyé."""


def tenter_ordre(demande: dict) -> None:
    """Refuse l'ordre tant que l'interrupteur n'est pas True.

    La demande n'est pas lue et n'est transmise nulle part.
    """
    del demande
    if INTERRUPTEUR is not True:
        raise OrdreReelEteint("interrupteur éteint : aucun ordre envoyé")
    raise OrdreReelEteint("aucun envoi n'existe dans ce module")


def main() -> None:
    if INTERRUPTEUR is not False:
        raise SystemExit("l'interrupteur ne doit pas être allumé")
    try:
        tenter_ordre({"symbole": "XAUUSD", "sens": "achat", "taille": 1, "stop": 0.0})
    except OrdreReelEteint as exc:
        print("REFUSE " + str(exc))
        return
    raise SystemExit("l'interrupteur n'a pas refusé l'ordre")


if __name__ == "__main__":
    main()
