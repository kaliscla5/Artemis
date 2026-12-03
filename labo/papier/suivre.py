"""Suit la stratégie confirmée sur les bougies journalières déjà fermées.

Écrit une ligne papier seulement si `decider` demande une entrée ou une sortie.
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
from labo.strategies.pausegain import Pausegain

RACINE = Path(__file__).resolve().parents[2]
JOURNAL = RACINE / "labo" / "papier" / "journal.json"
DONNEES = RACINE / "donnees"


def _lire(chemin: Path) -> dict | None:
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def _iso(ts) -> str:
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize("UTC")
    return t.tz_convert("UTC").isoformat()


def _bougies_1j(racine: Path, maintenant: datetime) -> pd.DataFrame:
    debut = maintenant - timedelta(days=120)
    minutes = lire(Path(racine) / "donnees", "tradelocker", debut, maintenant)
    if minutes.empty:
        return minutes
    return reechantillonner(minutes, "1j", charger_calendrier())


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
) -> dict:
    return {
        "evenement": evenement,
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


def suivre(
    racine: Path | None = None,
    maintenant: datetime | None = None,
    journal_chemin: Path | None = None,
) -> dict:
    """Avance le journal sur les bougies 1j fermées pas encore traitées."""
    root = Path(racine) if racine else RACINE
    chemin = Path(journal_chemin) if journal_chemin else root / "labo" / "papier" / "journal.json"
    journal = _lire(chemin)
    if not journal or journal.get("etat") != "ouvert":
        return {"etat": "ignore", "motif": "journal fermé ou absent"}
    if journal.get("ordre_reel") or journal.get("live"):
        raise SystemExit("journal live/ordre_reel allumé : arrêt")

    now = (maintenant or datetime.now(UTC)).astimezone(UTC)
    bougies = _bougies_1j(root, now)
    if bougies.empty:
        return {"etat": "sans_bougie", "lignes_ajoutees": 0}

    deja = journal.get("derniere_bougie_traitee")
    if not deja:
        # Premier passage : ancrage sur la dernière close, sans rejouer l'historique.
        ancre = _iso(bougies["t"].iloc[-1])
        journal["derniere_bougie_traitee"] = ancre
        journal["note"] = (
            "Journal ouvert. Ancré sur la dernière bougie 1j fermée ; les prochaines "
            "closes pourront écrire une ligne si la stratégie le demande. "
            "Mode papier. Live verrouillé. Aucun ordre réel."
        )
        chemin.parent.mkdir(parents=True, exist_ok=True)
        _ecrire_atomique(chemin, json.dumps(journal, ensure_ascii=False, indent=2) + "\n")
        return {
            "etat": "ancre",
            "derniere_bougie_traitee": ancre,
            "lignes_ajoutees": 0,
        }

    nouvelles = bougies[bougies["t"] > pd.Timestamp(deja)]
    if nouvelles.empty:
        return {
            "etat": "a_jour",
            "derniere_bougie_traitee": deja,
            "lignes_ajoutees": 0,
        }

    params = journal.get("params") or {"pause": 3, "amplitude": 1.6, "tenue": 5}
    strategie = Pausegain("1j")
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
                )
            )
            if garde == "ok":
                position = {
                    "sens": propre.sens,
                    "prix_entree": prix_ref,
                    "stop": float(propre.stop),
                    "bougie_entree": bougie_t,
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
    journal["note"] = (
        "Journal ouvert. Lignes écrites seulement sur bougie 1j fermée qui déclenche "
        "la stratégie. Mode papier. Live verrouillé. Aucun ordre réel."
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    _ecrire_atomique(chemin, json.dumps(journal, ensure_ascii=False, indent=2) + "\n")
    return {
        "etat": "mis_a_jour" if ajoutees else "a_jour",
        "lignes_ajoutees": ajoutees,
        "derniere_bougie_traitee": journal.get("derniere_bougie_traitee"),
        "position": position,
    }


def main() -> None:
    print(json.dumps(suivre(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
