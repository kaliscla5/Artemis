"""Écrit un fichier JSON par section de la page, dans labo/sorties/ (spec § 5.6).

`python -m labo.sorties.ecrire` lit les sorties déjà produites (sonde, données, dernier passage),
la barre, les coûts, le catalogue et les décisions, puis écrit : apercu, recherche, cartes,
strategies, banque, couts, machines, papier, agents, decisions.

Un fichier source manquant donne une section « pas encore produit », jamais une erreur.
Chaque sortie porte « horodatage » (cette écriture), « etape » et, quand elle découle d'un
fichier, « source_horodatage » (l'horodatage de ce fichier) pour que la page montre l'âge des données.
"""

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from labo.juge.registre import _ecrire_atomique
from labo.moteur.couts import Couts
from labo.strategies.catalogue import catalogue

RACINE_DEPOT = Path(__file__).resolve().parents[2]
ABSENT = {"etat": "pas encore produit"}
VERDICTS = ("jetee", "gardee", "retenue", "confirmee")
PLURIELS = {"confirmee": "confirmees", "retenue": "retenues", "gardee": "gardees", "jetee": "jetees"}


def _lire(chemin: Path) -> dict | list | None:
    chemin = Path(chemin)
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else None


def _famille(strategie) -> str:
    return type(strategie).__name__.lower()


def _familles() -> dict[str, list]:
    """Famille -> instances du catalogue (une par unité)."""
    familles = defaultdict(list)
    for s in catalogue():
        familles[_famille(s)].append(s)
    return dict(familles)


def _apercu(donnees, passage, nb_strategies: int) -> dict:
    if donnees is None:
        resume = dict(ABSENT)
    else:
        sources = donnees.get("sources") or {}
        source = sources.get("tradelocker") or next(iter(sources.values()), {})
        resume = {
            "derniere_mise_a_jour": donnees.get("horodatage"),
            "dernier_cours": donnees.get("dernier_cours"),
            "periode": {"premier": source.get("premier"), "dernier": source.get("dernier")},
            "jours": source.get("jours"),
            "bougies": source.get("bougies"),
        }
    verdicts = None
    if passage is not None:
        verdicts = {k: sum(v["verdict"] == k for v in passage["verdicts"]) for k in VERDICTS}
    return {
        "donnees": resume,
        "source_horodatage": (donnees or {}).get("horodatage"),
        "strategies": nb_strategies,
        "verdicts": verdicts,
        "passage_horodatage": (passage or {}).get("horodatage"),
        "interrupteur": "éteint",
    }


def _recherche(sonde, donnees) -> dict:
    if sonde is None and donnees is None:
        return dict(ABSENT)
    sources = (donnees or {}).get("sources") or {}
    tl = sources.get("tradelocker")
    if tl is None:
        etat_tl = "pas encore produit"
    else:
        etat_tl = f"{tl.get('jours', 0)} jours stockés, {len(tl.get('trous', []))} trous signalés"
    if sonde is None:
        comparaison = dict(ABSENT)
        historique = dict(ABSENT)
    else:
        comparaison = {
            "bid_ask": sonde.get("bid_ask"),
            "plus_ancienne": sonde.get("plus_ancienne"),
            "spread_median_par_heure_utc": sonde.get("spread_median_par_heure_utc"),
            "heures_sans_bougie": sonde.get("heures_sans_bougie"),
            "erreurs_debit": sonde.get("erreurs_debit"),
        }
        long = sonde.get("verdict_historique_long")
        historique = {"etat": "utile" if long == "necessaire" else "inutile" if long == "inutile" else "inconnu"}
    return {
        "sources": {"tradelocker": {"etat": etat_tl}, "historique": historique},
        "comparaison": comparaison,
        "source_horodatage": (sonde or donnees).get("mesure_le" if sonde else "horodatage"),
    }


def _cartes(familles) -> dict:
    return {"cartes": [{"id": nom, "idee": type(s[0]).idee} for nom, s in familles.items()]}


def _strategies(familles, passage) -> dict:
    meilleurs: dict[str, dict] = {}
    for v in (passage or {}).get("verdicts", []):
        courant = meilleurs.get(v["strategie_id"])
        score = v.get("score")
        if courant is None:
            meilleurs[v["strategie_id"]] = v
        elif score is not None and (courant.get("score") is None or score > courant["score"]):
            meilleurs[v["strategie_id"]] = v
    sortie = []
    for nom, instances in familles.items():
        classe = type(instances[0])
        unites = {}
        for s in instances:
            v = meilleurs.get(s.id)
            unites[s.unite] = None if v is None else {
                k: v[k] for k in ("params", "verdict", "score", "recherche", "validation", "motif")
            }
        sortie.append({"id": nom, "description": classe.description, "unites": unites, "grille": classe.grille})
    return {"strategies": sortie, "source_horodatage": (passage or {}).get("horodatage")}


def _banque(passage) -> dict:
    if passage is None:
        return dict(ABSENT)
    sortie = {PLURIELS[k]: [] for k in VERDICTS}
    for v in passage["verdicts"]:
        sortie[PLURIELS[v["verdict"]]].append({
            "strategie_id": v["strategie_id"], "params": v["params"], "motif": v["motif"],
            "score": v["score"], "part_de_hasard": v.get("part_de_hasard"),
        })
    sortie["source_horodatage"] = passage.get("horodatage")
    return sortie


def _couts(racine: Path, sonde) -> dict:
    chemin = racine / "labo" / "moteur" / "couts.json"
    fichier = _lire(chemin)
    if fichier is None:
        return dict(ABSENT)
    sonde = sonde or {}
    origine_spread = "sonde" if (sonde.get("spread_median_par_heure") or sonde.get("spread_median_par_heure_utc")) else "couts.json"
    horodatage = sonde.get("mesure_le")
    try:
        couts = Couts.depuis_sonde(sonde, chemin)
    except ValueError as erreur:
        return {
            "etat": "incomplet", "erreur": str(erreur),
            "valeurs": {k: fichier.get(k) for k in ("spread_par_heure", "glissement", "swap_long", "swap_court")},
            "source_horodatage": horodatage,
        }

    def origine_swap(champ):
        return "sonde" if sonde.get(champ) is not None else "couts.json"

    return {
        "etat": "complet",
        "spread_par_heure": {"valeurs": {f"{h:02d}": v for h, v in sorted(couts.spread_par_heure.items())},
                             "origine": origine_spread},
        "glissement": {"valeur": couts.glissement,
                       "origine": "couts.json" if fichier.get("glissement") is not None else "calculé : moitié du spread médian"},
        "swap_long": {"valeur": couts.swap_long, "origine": origine_swap("swap_long")},
        "swap_court": {"valeur": couts.swap_court, "origine": origine_swap("swap_court")},
        "source_horodatage": horodatage,
    }


def _machines(sonde, donnees, passage) -> dict:
    def succes(h):
        return {"dernier_succes": h}

    return {
        "workflows": {
            "donnees": succes((donnees or {}).get("horodatage")),
            "juge": succes((passage or {}).get("horodatage")),
            "sonde": succes((sonde or {}).get("mesure_le")),
        },
        "courtier": "TradeLocker démo, lecture seule",
        "robot": "pas encore branché, étape 2",
    }


def _decisions(racine: Path) -> dict:
    toutes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((racine / "labo" / "decisions").glob("*.json"))]
    return {
        "en_attente": [d for d in toutes if d["statut"] == "en_attente"],
        "prises": [d for d in toutes if d["statut"] == "prise"],
    }


# Ordre figé (contrat § utilité point 4) : les agents de recherche viennent en dernier.
ETAPES_AGENTS = [
    {
        "id": 1,
        "nom": "labo_utile",
        "fait": (
            "Mémoire du juge : motifs, proximité, itération, critère "
            "idées / proches / mortes / prochaine hypothèse."
        ),
    },
    {
        "id": 2,
        "nom": "robot_demo",
        "fait": "Robot démo et garde-fous — pas encore branché.",
    },
    {
        "id": 3,
        "nom": "journal_papier",
        "fait": "Journal papier des trades suivis — pas encore branché.",
    },
    {
        "id": 4,
        "nom": "agents_recherche",
        "fait": (
            "Agents qui lisent le contrat + verdicts et proposent une seule "
            "nouvelle hypothèse — pas encore branché."
        ),
    },
]


def _agents(passage) -> dict:
    """Section agents : étapes documentées, agents éteints tant que le labo utile suffit."""
    labo = (passage or {}).get("labo_utile")
    prochaines = (passage or {}).get("prochaines") or []
    return {
        "etat": "pas encore branché",
        "prerequis": (
            "labo utile (mémoire + itération) → robot démo → journal papier → agents"
        ),
        "contrat": "labo/strategies/CONTRAT.md",
        "etapes": ETAPES_AGENTS,
        "labo_utile": labo,
        "prochaines": prochaines,
        "source_horodatage": (passage or {}).get("horodatage"),
    }


def ecrire_tout(racine_depot: Path = RACINE_DEPOT, maintenant: datetime | None = None) -> list[Path]:
    racine = Path(racine_depot)
    horodatage = (maintenant or datetime.now(UTC)).astimezone(UTC).isoformat()
    sorties = racine / "labo" / "sorties"
    sonde = _lire(sorties / "sonde.json")
    donnees = _lire(sorties / "donnees.json")
    passage = _lire(sorties / "dernier_passage.json")
    familles = _familles()

    sections = {
        "apercu": (1, _apercu(donnees, passage, len(familles))),
        "recherche": (1, _recherche(sonde, donnees)),
        "cartes": (1, _cartes(familles)),
        "strategies": (1, _strategies(familles, passage)),
        "banque": (1, _banque(passage)),
        "couts": (1, _couts(racine, sonde)),
        "machines": (1, _machines(sonde, donnees, passage)),
        "papier": (2, {"etat": "pas encore branché"}),
        "agents": (4, _agents(passage)),
        "decisions": (1, _decisions(racine)),
    }
    chemins = []
    for nom, (etape, contenu) in sections.items():
        contenu = {"horodatage": horodatage, "etape": etape, **contenu}
        chemin = sorties / f"{nom}.json"
        _ecrire_atomique(chemin, json.dumps(contenu, ensure_ascii=False, indent=2) + "\n")
        chemins.append(chemin)
    return chemins


if __name__ == "__main__":
    for c in ecrire_tout():
        print(f"écrit : {c}")
