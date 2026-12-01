#!/usr/bin/env python3
"""Cherche des setups papier sur les 502 séances déjà dans le labo.

La grille est écrite ici, avant la lecture des résultats. Le moteur
existant calcule. Le filtre décide. Aucun ordre n'est envoyé.
Si une ancre déjà jugée ne revient pas, le script s'arrête sans écrire.
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import moteur

ROOT = Path(__file__).resolve().parent
BOUGIES = ROOT / "bougies.json"
SORTIE = ROOT / "setups.json"
PARIS = ZoneInfo("Europe/Paris")
COUT = 2
# Barre déjà écrite dans agents/seuils.json. Le filtre la lit, il ne la choisit pas.
HASARD_MAX = 0.25

PAUSES = (3, 5, 8, 10, 15, 20)
AMPLITUDES = (40, 60, 90, 120, 180, 250, 300, 400)
TENUES = (3, 5, 8, 13)
FENETRES = (5, 10, 15, 20, 40, 60)

ANCRES = (
    ("pause", {"pause": 5, "amplitude": 90, "tenue": 8}, 297.00, 0.00),
    ("pause", {"pause": 5, "amplitude": 100, "tenue": 8}, 351.20, -175.90),
    ("pause", {"pause": 5, "amplitude": 300, "tenue": 8}, -117.00, 558.70),
    ("pause", {"pause": 10, "amplitude": 180, "tenue": 8}, 197.70, 195.60),
    ("pause", {"pause": 3, "amplitude": 60, "tenue": 5}, -201.00, 0.00),
    ("barre", {"fenetre": 15, "tenue": 8}, -345.40, -1989.30),
    ("barre", {"fenetre": 40, "tenue": 8}, -602.90, 313.70),
)


def abandon(message):
    print(message, file=sys.stderr)
    print("arrêt : aucun setup inventé", file=sys.stderr)
    raise SystemExit(1)


def grille():
    essais = []
    for pause in PAUSES:
        for amplitude in AMPLITUDES:
            for tenue in TENUES:
                essais.append({
                    "famille": "pause",
                    "params": {"pause": pause, "amplitude": amplitude, "tenue": tenue},
                })
    for fenetre in FENETRES:
        for tenue in TENUES:
            essais.append({
                "famille": "barre",
                "params": {"fenetre": fenetre, "tenue": tenue},
            })
    return essais


def identite(famille, params):
    if famille == "pause":
        return f"pause-{params['pause']}-{params['amplitude']}-{params['tenue']}"
    return f"barre-{params['fenetre']}-{params['tenue']}"


def jouer(famille, params, dans, hors):
    if famille == "pause":
        somme_is = moteur.pnl_pause(dans, params["pause"], params["amplitude"], params["tenue"], COUT)
        somme_oos = moteur.pnl_pause(hors, params["pause"], params["amplitude"], params["tenue"], COUT)
    elif famille == "barre":
        somme_is = moteur.pnl_barre(dans, params["fenetre"], params["tenue"], COUT)
        somme_oos = moteur.pnl_barre(hors, params["fenetre"], params["tenue"], COUT)
    else:
        abandon("famille inconnue")
    return float(somme_is), float(somme_oos)


def proche(valeur, attendu):
    return abs(valeur - attendu) < 0.02


def verifier_ancres(dans, hors):
    for famille, params, attendu_is, attendu_oos in ANCRES:
        somme_is, somme_oos = jouer(famille, params, dans, hors)
        if not proche(somme_is, attendu_is) or not proche(somme_oos, attendu_oos):
            abandon(
                f"ancre {identite(famille, params)} : "
                f"IS {somme_is} attendu {attendu_is}, OOS {somme_oos} attendu {attendu_oos}"
            )


def ligne(famille, params, somme_is, somme_oos):
    garde = somme_is > 0 and somme_oos > 0
    if somme_is <= 0:
        quotient = None
    else:
        quotient = moteur.centiemes(somme_oos, somme_is) / 100
    score = min(somme_is, somme_oos) if garde else None
    return {
        "id": identite(famille, params),
        "famille": famille,
        "params": params,
        "somme_is": round(somme_is, 2),
        "somme_oos": round(somme_oos, 2),
        "rapport_is_oos": quotient,
        "score": None if score is None else round(score, 2),
        "garde": garde,
        "ordre": False,
    }


def meilleur_score(cas):
    gardes = [c for c in cas if c["garde"]]
    if not gardes:
        return None
    return max(c["score"] for c in gardes)


def placebos(bars, essais, seuil):
    aussi_bons = 0
    for salt in range(1, moteur.PLACEBOS + 1):
        melange = moteur.placebo(bars, salt)
        dans, hors = moteur.moitie(melange)
        cas = [ligne(e["famille"], e["params"], *jouer(e["famille"], e["params"], dans, hors)) for e in essais]
        score = meilleur_score(cas)
        if score is not None and score >= seuil:
            aussi_bons += 1
    return aussi_bons


def main():
    if len(sys.argv) > 1:
        raise SystemExit("Pas d'argument. Pas d'ordre.")
    if moteur.PLACEBOS != 20:
        abandon("le nombre de placebos a changé")
    paquet = json.loads(BOUGIES.read_text(encoding="utf-8"))
    if paquet.get("proxy") != "GC=F" or paquet.get("ordre") is not False:
        abandon("série refusée")
    bars = paquet["bougies"]
    if len(bars) != 502:
        abandon("la série du labo n'a pas 502 séances")
    dans, hors = moteur.moitie(bars)
    verifier_ancres(dans, hors)
    essais = grille()
    cas = [ligne(e["famille"], e["params"], *jouer(e["famille"], e["params"], dans, hors)) for e in essais]
    gardes = [c for c in cas if c["garde"]]
    gardes.sort(key=lambda c: (c["score"], c["somme_oos"], c["id"]), reverse=True)
    for cas_garde in gardes:
        cas_garde["decision"] = "passe les deux moitiés"
    vu = gardes[0] if gardes else None
    if vu:
        hasard = placebos(bars, essais, vu["score"])
        part = hasard / moteur.PLACEBOS
    else:
        hasard = None
        part = None
    if vu and part <= HASARD_MAX:
        vu["decision"] = "retenu pour un suivi papier"
        verdict = "retenu"
        motif = "Le plus équilibré passe la barre d'argent et la barre de hasard."
        choisi = vu
    elif vu:
        vu["decision"] = "vu, non retenu"
        verdict = "aucun_suivi"
        motif = (
            f"{len(gardes)} setups passent les deux moitiés. "
            f"Le plus haut a une part de hasard {hasard}/{moteur.PLACEBOS}, "
            f"au-dessus de {str(HASARD_MAX).replace('.', ',')}. Le filtre ne le retient pas."
        )
        choisi = None
    else:
        verdict = "aucun_suivi"
        motif = "Aucun setup n'a les deux moitiés en gain. Le filtre n'a rien à retenir."
        choisi = None
    horodatage = datetime.now(PARIS).replace(microsecond=0).isoformat()
    rapport = {
        "role": "filtre",
        "fait": "decide",
        "serie": "GC=F",
        "seances": 502,
        "is_n": len(dans),
        "oos_n": len(hors),
        "cout_par_aller_retour": COUT,
        "horodatage": horodatage,
        "horodatage_bougies": paquet.get("horodatage"),
        "grille": {
            "pauses": list(PAUSES),
            "amplitudes": list(AMPLITUDES),
            "tenues": list(TENUES),
            "fenetres": list(FENETRES),
            "ecrite_avant_les_resultats": True,
        },
        "barre": "gardé seulement si la somme vue et la somme jamais vue sont toutes deux strictement positives après coûts",
        "classement": "parmi les gardés, le plus haut minimum des deux sommes",
        "essais": len(cas),
        "gardes_nombre": len(gardes),
        "jetes_nombre": len(cas) - len(gardes),
        "hasard_max": HASARD_MAX,
        "verdict": verdict,
        "motif": motif,
        "vu": vu,
        "choisi": choisi,
        "gardes": gardes,
        "placebos": moteur.PLACEBOS,
        "placebos_au_moins_aussi_bons": hasard,
        "part_de_hasard": part,
        "ordre": False,
        "interrupteur": False,
        "live": False,
        "avertissement": "Décision de papier. Le filtre ne parle à aucun courtier.",
    }
    SORTIE.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    nom = choisi["id"] if choisi else "aucun"
    print(
        f"essais {len(cas)} | gardés {len(gardes)} | verdict {verdict} | "
        f"vu {vu['id'] if vu else 'aucun'} | choisi {nom} | "
        f"hasard {hasard}/{moteur.PLACEBOS} | ordre false"
    )


if __name__ == "__main__":
    main()
