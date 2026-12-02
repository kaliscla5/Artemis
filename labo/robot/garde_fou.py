"""Garde-fou entre le robot et tout envoi : stop obligatoire, limites, live fermé.

Le stop part avec l'ordre. Sans stop (ou stop du mauvais côté / à distance nulle),
la demande est refusée. Aucune clé, aucun courtier dans ce module.
"""

from __future__ import annotations

from dataclasses import dataclass


class GardeFouRefuse(ValueError):
    """La demande n'a pas passé le garde-fou."""


@dataclass(frozen=True)
class Limites:
    """Limites écrites avant tout ordre. Pas de secret dedans."""

    risque_max_par_trade: float = 0.01  # 1 % du compte
    perte_max_compte_pct: float = 0.10  # 10 % depuis un sommet
    onces_max: float = 50.0
    live_autorise: bool = False


@dataclass(frozen=True)
class DemandeOrdre:
    """Ce que le robot voudrait envoyer. Le stop est obligatoire."""

    symbole: str
    sens: int  # +1 achat, -1 vente
    prix_ref: float
    stop: float
    onces: float
    objectif: float | None = None
    live: bool = False


def verifier(demande: DemandeOrdre, limites: Limites | None = None, compte: float = 10_000.0) -> DemandeOrdre:
    """Valide une demande. Lève GardeFouRefuse sinon. Ne contacte personne."""
    lim = limites or Limites()
    if demande.symbole != "XAUUSD":
        raise GardeFouRefuse(f"symbole refusé : {demande.symbole}")
    if demande.sens not in (1, -1):
        raise GardeFouRefuse(f"sens invalide : {demande.sens}")
    if demande.stop is None or not _fini(demande.stop):
        raise GardeFouRefuse("stop obligatoire : le stop part avec l'ordre")
    if not _fini(demande.prix_ref) or demande.prix_ref <= 0:
        raise GardeFouRefuse("prix de référence invalide")
    distance = demande.sens * (demande.prix_ref - demande.stop)
    if distance <= 0:
        raise GardeFouRefuse("stop du mauvais côté ou à distance nulle")
    if not _fini(demande.onces) or demande.onces <= 0:
        raise GardeFouRefuse("taille invalide")
    if demande.onces > lim.onces_max:
        raise GardeFouRefuse(f"taille {demande.onces} > plafond {lim.onces_max} onces")
    perte_si_stop = distance * demande.onces
    if compte > 0 and perte_si_stop > lim.risque_max_par_trade * compte * 1.001:
        raise GardeFouRefuse(
            f"risque {perte_si_stop:.2f} USD > {lim.risque_max_par_trade * 100:.0f} % du compte"
        )
    if demande.live and not lim.live_autorise:
        raise GardeFouRefuse("live verrouillé : aucun ordre réel")
    if demande.objectif is not None:
        gain = demande.sens * (demande.objectif - demande.prix_ref)
        if gain <= 0:
            raise GardeFouRefuse("objectif du mauvais côté")
    return demande


def _fini(x: float) -> bool:
    return x == x and abs(x) != float("inf")
