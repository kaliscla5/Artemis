"""Suit la stratégie confirmée sur les bougies **fermées** de l'unité papier live.

`pausegain-1j` est la stratégie jugée (1j). Pour le journal opérationnel, on applique
la même logique Pause et les mêmes paramètres sur des bougies **1h déjà fermées**
(rééchantillonnées depuis les minutes labo) — sans inventer d'OHLC, sans toucher
au juge historique. Une ligne seulement si `decider` demande entrée ou sortie.
Aucun ordre broker. Interrupteur réel inchangé.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

from labo.donnees.calendrier import charger_calendrier
from labo.donnees.stockage import lire
from labo.donnees.unites import reechantillonner
from labo.juge.registre import _ecrire_atomique
from labo.robot.garde_fou import DemandeOrdre, GardeFouRefuse, Limites, verifier
from labo.robot.ordre_reel import OrdreReelEteint, tenter_ordre
from labo.strategies.base import SORTIE, Entree
from labo.strategies.pause import Pause

RACINE = Path(__file__).resolve().parents[2]
JOURNAL = RACINE / "labo" / "papier" / "journal.json"
# Unité live du journal : heures fermées (Pause les lit). Le juge reste sur pausegain-1j.
UNITE_PAPIER = "1h"


def _lire(chemin: Path) -> dict | None:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def _iso(ts) -> str:
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert("UTC").isoformat()


def _bougies_fermees(racine: Path, maintenant: datetime, unite: str = UNITE_PAPIER) -> pd.DataFrame:
    """Bougies déjà fermées de l'unité demandée, depuis les minutes TradeLocker."""
    debut = maintenant - timedelta(days=45)
    minutes = lire(Path(racine) / "donnees", "tradelocker", debut, maintenant)
    if minutes.empty:
        return minutes
    return reechantillonner(minutes, unite, charger_calendrier())


def _ligne(
    *,
    evenement: str,
    bougie_t: str,
    sens: int | None,
    prix_ref: float | None,
    stop: float | None,
    garde: str,
    motif_ordre: str,
    maintenant: datetime,
    unite: str,
) -> dict:
    return {
        "evenement": evenement,
        "unite": unite,
        "bougie_t": bougie_t,
        "sens": sens,
        "prix_ref": prix_ref,
        "stop": stop,
        "mode": "papier",
        "garde_fou": garde,
        "ordre_reel": {"statut": "refusé", "motif": motif_ordre},
        "live": False,
        "horodatage": maintenant.astimezone(UTC).isoformat(),
    }


def _refuser_ordre(demande: DemandeOrdre) -> str:
    try:
        tenter_ordre({
            "symbole": demande.symbole,
            "sens": demande.sens,
            "stop": demande.stop,
            "onces": demande.onces,
            "live": False,
        })
    except OrdreReelEteint as exc:
        return str(exc)
    return "interrupteur non respecté"


def _ancrer(journal: dict, chemin: Path, bougies: pd.DataFrame, unite: str) -> dict:
    ancre = _iso(bougies["t"].iloc[-1])
    journal["unite_papier"] = unite
    journal["derniere_bougie_traitee"] = ancre
    journal["note"] = (
        f"Journal ouvert. Suivi live sur bougies {unite} fermées (Pause, params pausegain-1j). "
        "Ancré sur la dernière close ; les prochaines heures fermées peuvent écrire une ligne. "
        "Juge historique 1j inchangé. Mode papier. Live verrouillé. Aucun ordre réel."
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    _ecrire_atomique(chemin, json.dumps(journal, ensure_ascii=False, indent=2) + "\n")
    return {
        "etat": "ancre",
        "unite": unite,
        "derniere_bougie_traitee": ancre,
        "lignes_ajoutees": 0,
    }


def suivre(
    racine: Path | None = None,
    maintenant: datetime | None = None,
    journal_chemin: Path | None = None,
) -> dict:
    """Avance le journal sur les bougies 1h fermées pas encore traitées."""
    root = Path(racine) if racine else RACINE
    chemin = Path(journal_chemin) if journal_chemin else root / "labo" / "papier" / "journal.json"
    journal = _lire(chemin)
    if not journal or journal.get("etat") != "ouvert":
        return {"etat": "ignore", "motif": "journal fermé ou absent"}
    if journal.get("ordre_reel") or journal.get("live"):
        raise SystemExit("journal live/ordre_reel allumé : arrêt")

    now = (maintenant or datetime.now(UTC)).astimezone(UTC)
    unite = UNITE_PAPIER
    bougies = _bougies_fermees(root, now, unite)
    if bougies.empty:
        return {"etat": "sans_bougie", "unite": unite, "lignes_ajoutees": 0}

    # Migration depuis l'ancien ancrage 1j : pas de backfill, on repart de la dernière 1h.
    if journal.get("unite_papier") != unite:
        return _ancrer(journal, chemin, bougies, unite)

    deja = journal.get("derniere_bougie_traitee")
    if not deja:
        return _ancrer(journal, chemin, bougies, unite)

    nouvelles = bougies[bougies["t"] > pd.Timestamp(deja)]
    if nouvelles.empty:
        derniere_dispo = _iso(bougies["t"].iloc[-1])
        return {
            "etat": "a_jour",
            "unite": unite,
            "derniere_bougie_traitee": deja,
            "derniere_bougie_dispo": derniere_dispo,
            "lignes_ajoutees": 0,
            "motif": (
                "pas de nouvelle heure fermée dans les minutes labo "
                f"(ancre {deja}, dernière dispo {derniere_dispo})"
            ),
        }

    params = journal.get("params") or {"pause": 3, "amplitude": 1.6, "tenue": 5}
    # Même logique Pause / params que pausegain-1j, sur l'unité live 1h (bougies fermées).
    strategie = Pause(unite)
    position = journal.get("position")
    if position:
        strategie._suivi = {
            "entree": float(position["prix_entree"]),
            "tenues": int(position.get("tenues", 0)),
        }
    lignes = list(journal.get("lignes") or [])
    ajoutees = 0
    compte = float(journal.get("compte_usd", 10_000))
    risque = float(journal.get("risque_par_trade", 0.01))
    limites = Limites(risque_max_par_trade=risque, live_autorise=False)

    for _, bougie in nouvelles.iterrows():
        jusqua = bougies[bougies["t"] <= bougie["t"]]
        en_position = int(position["sens"]) if position else 0
        decision = strategie.decider(jusqua, params, en_position)
        bougie_t = _iso(bougie["t"])

        if isinstance(decision, Entree):
            prix_ref = float(bougie["c"])
            distance = abs(prix_ref - float(decision.stop))
            onces = round((risque * compte) / distance, 4) if distance > 0 else 0.0
            demande = DemandeOrdre(
                symbole="XAUUSD",
                sens=decision.sens,
                prix_ref=prix_ref,
                stop=float(decision.stop),
                onces=onces,
                live=False,
            )
            try:
                propre = verifier(demande, limites, compte=compte)
                garde = "ok"
                motif = _refuser_ordre(propre)
            except GardeFouRefuse as exc:
                garde = "refusé"
                motif = str(exc)
                propre = demande
            lignes.append(
                _ligne(
                    evenement="entree",
                    bougie_t=bougie_t,
                    sens=propre.sens,
                    prix_ref=prix_ref,
                    stop=float(propre.stop),
                    garde=garde,
                    motif_ordre=motif,
                    maintenant=now,
                    unite=unite,
                )
            )
            if garde == "ok":
                position = {
                    "sens": propre.sens,
                    "prix_entree": prix_ref,
                    "stop": float(propre.stop),
                    "bougie_entree": bougie_t,
                    "unite": unite,
                    "tenues": 0,
                }
                strategie._suivi = {"entree": prix_ref, "tenues": 0}
            ajoutees += 1
        elif decision == SORTIE and position:
            lignes.append(
                _ligne(
                    evenement="sortie",
                    bougie_t=bougie_t,
                    sens=int(position["sens"]),
                    prix_ref=float(bougie["c"]),
                    stop=float(position.get("stop") or bougie["c"]),
                    garde="ok",
                    motif_ordre="interrupteur éteint : aucun ordre envoyé",
                    maintenant=now,
                    unite=unite,
                )
            )
            position = None
            strategie._suivi = None
            ajoutees += 1
        elif position and strategie._suivi:
            position = dict(position)
            position["tenues"] = int(strategie._suivi.get("tenues", 0))

        journal["derniere_bougie_traitee"] = bougie_t

    journal["lignes"] = lignes
    journal["position"] = position
    journal["unite_papier"] = unite
    journal["note"] = (
        f"Journal ouvert. Lignes sur bougies {unite} fermées (Pause / params pausegain-1j). "
        "Juge historique 1j inchangé. Mode papier. Live verrouillé. Aucun ordre réel."
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    _ecrire_atomique(chemin, json.dumps(journal, ensure_ascii=False, indent=2) + "\n")
    return {
        "etat": "mis_a_jour" if ajoutees else "a_jour",
        "unite": unite,
        "lignes_ajoutees": ajoutees,
        "derniere_bougie_traitee": journal.get("derniere_bougie_traitee"),
        "position": position,
    }


def main() -> None:
    print(json.dumps(suivre(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
