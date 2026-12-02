#!/usr/bin/env python3
"""Moteur papier du démo Gold/USD.

Lit les bougies inventées de ce dossier et deux specs déjà écrites.
Rejoue une grille fixe. Coûts inclus. Écrit un rapport.
Pas de réseau, pas de clé, pas d'ordre, pas de bougie réelle.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AGENTS = ROOT.parent / "agents"
BOUGIES = ROOT / "bougies.json"
RAPPORT = ROOT / "rapport.json"

GRILLE_PAUSE = (
    {"pause": 3, "amplitude": 4, "tenue": 8},
    {"pause": 3, "amplitude": 8, "tenue": 8},
    {"pause": 5, "amplitude": 4, "tenue": 8},
    {"pause": 5, "amplitude": 8, "tenue": 8},
    {"pause": 8, "amplitude": 8, "tenue": 8},
    {"pause": 8, "amplitude": 12, "tenue": 8},
)
GRILLE_BARRE = (
    {"fenetre": 5, "tenue": 8},
    {"fenetre": 10, "tenue": 8},
    {"fenetre": 20, "tenue": 8},
)
PLACEBOS = 20


def lire(path):
    return json.loads(path.read_text(encoding="utf-8"))


def ecrire(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def lcg(seed):
    x = seed & 0x7FFFFFFF
    while True:
        x = (1103515245 * x + 12345) & 0x7FFFFFFF
        yield x


def construire_serie():
    """Série inventée, une seule fois sur disque. Le moteur ne la régénère pas."""
    rng = lcg(20261201)
    prix = 2340
    bougies = []
    for n in range(160):
        cycle = n % 16
        if cycle < 4:
            o = prix
            c = prix if cycle < 3 else prix + 1
            h = max(o, c) + 1
            l = min(o, c) - 1
        elif cycle < 8:
            o = prix
            c = o + 3
            h = c + 1
            l = o - 1
        elif cycle < 12:
            o = prix
            c = o - 4
            h = o + 1
            l = c - 1
        else:
            o = prix
            pas = (next(rng) % 5) - 2
            c = o + pas
            h = max(o, c) + 1
            l = min(o, c) - 1
        if n >= 80 and cycle >= 4:
            c = c + (1 if n % 2 == 0 else -1)
            h = max(h, o, c)
            l = min(l, o, c)
        bougies.append({"t": n, "o": o, "h": h, "l": l, "c": c})
        prix = c
    ecrire(BOUGIES, {
        "symbole": "XAUUSD",
        "etiquette": "démo",
        "avertissement": "Série inventée pour un papier. Pas un historique Gold/USD, pas le démo d'un courtier.",
        "unite": "point démo",
        "bougies": bougies,
    })


def cout_de(spec):
    couts = spec["couts"]
    if couts.get("a_fournir") is not False:
        raise SystemExit(spec["id_spec"] + " : coûts non remplis")
    frais = int(str(couts["frais"]).split()[0])
    glissement = int(str(couts["glissement"]).split()[0])
    if frais < 0 or glissement < 0:
        raise SystemExit("coût négatif")
    return frais + glissement


def pnl_pause(bars, pause, amplitude, tenue, cout):
    total = 0
    i = pause - 1
    n = len(bars)
    while i < n - 1:
        fenetre = bars[i - pause + 1:i + 1]
        haut = max(b["h"] for b in fenetre)
        bas = min(b["l"] for b in fenetre)
        if haut - bas > amplitude:
            i += 1
            continue
        sens = fenetre[-1]["c"] - fenetre[0]["o"]
        if sens == 0:
            i += 1
            continue
        direction = 1 if sens > 0 else -1
        entree_i = i + 1
        entree = bars[entree_i]["o"]
        dernier = min(n - 1, entree_i + tenue - 1)
        sortie_i = dernier
        for j in range(entree_i, dernier + 1):
            cloture = bars[j]["c"]
            if direction == 1 and cloture < entree:
                sortie_i = j
                break
            if direction == -1 and cloture > entree:
                sortie_i = j
                break
        total += direction * (bars[sortie_i]["c"] - entree) - cout
        i = sortie_i + 1
    return total


def pnl_barre(bars, fenetre, tenue, cout):
    total = 0
    i = fenetre
    n = len(bars)
    while i < n:
        passe = bars[i - fenetre:i]
        haut = max(b["h"] for b in passe)
        bas = min(b["l"] for b in passe)
        milieu = (haut + bas) / 2
        cloture = passe[-1]["c"]
        if not (bas < cloture < haut) or cloture == milieu:
            i += 1
            continue
        direction = 1 if cloture < milieu else -1
        entree = bars[i]["o"]
        dernier = min(n - 1, i + tenue - 1)
        sortie_i = dernier
        for j in range(i, dernier + 1):
            if bars[j]["c"] < bas or bars[j]["c"] > haut:
                sortie_i = j
                break
        total += direction * (bars[sortie_i]["c"] - entree) - cout
        i = sortie_i + 1
    return total


def essais_de(bars, specs):
    pause = next(s for s in specs if s["id_spec"] == "spec-001")
    barre = next(s for s in specs if s["id_spec"] == "spec-002")
    cout_pause = cout_de(pause)
    cout_barre = cout_de(barre)
    essais = []
    for params in GRILLE_PAUSE:
        essais.append({
            "id_spec": "spec-001",
            "params": params,
            "pnl": pnl_pause(bars, params["pause"], params["amplitude"], params["tenue"], cout_pause),
        })
    for params in GRILLE_BARRE:
        essais.append({
            "id_spec": "spec-002",
            "params": params,
            "pnl": pnl_barre(bars, params["fenetre"], params["tenue"], cout_barre),
        })
    return essais


def moitie(bars):
    if len(bars) % 2 != 0:
        raise SystemExit("la série démo doit être paire")
    milieu = len(bars) // 2
    return bars[:milieu], bars[milieu:]


def placebo(bars, salt):
    rng = lcg(salt)
    sortie = [dict(bars[0])]
    precedent = bars[0]["c"]
    for i in range(1, len(bars)):
        delta = bars[i]["c"] - bars[i - 1]["c"]
        if (next(rng) >> 16) & 1:
            delta = -delta
        o = precedent
        c = precedent + delta
        marge_haut = bars[i]["h"] - max(bars[i]["o"], bars[i]["c"])
        marge_bas = min(bars[i]["o"], bars[i]["c"]) - bars[i]["l"]
        sortie.append({
            "t": i,
            "o": o,
            "h": max(o, c) + marge_haut,
            "l": min(o, c) - marge_bas,
            "c": c,
        })
        precedent = c
    return sortie


def centiemes(num, den):
    if den == 0:
        return None
    if num == 0:
        return 0
    signe = 1 if (num > 0) == (den > 0) else -1
    q, r = divmod(abs(num) * 100, abs(den))
    if r * 2 >= abs(den):
        q += 1
    return signe * q


def somme_oos(bars, specs):
    _, oos = moitie(bars)
    return sum(e["pnl"] for e in essais_de(oos, specs))


def rapport(bars, specs, seuils):
    dans, hors = moitie(bars)
    is_runs = essais_de(dans, specs)
    oos_runs = essais_de(hors, specs)
    if len(is_runs) != len(oos_runs):
        raise SystemExit("grilles différentes")

    lignes = []
    for gauche, droite in zip(is_runs, oos_runs):
        if gauche["id_spec"] != droite["id_spec"] or gauche["params"] != droite["params"]:
            raise SystemExit("essai dépareillé")
        lignes.append({
            "id_spec": gauche["id_spec"],
            "params": gauche["params"],
            "pnl_is": gauche["pnl"],
            "pnl_oos": droite["pnl"],
            "passe": droite["pnl"] > 0,
        })

    somme_is = sum(l["pnl_is"] for l in lignes)
    somme_oos = sum(l["pnl_oos"] for l in lignes)
    passes = sum(1 for l in lignes if l["passe"])
    positifs = [l for l in lignes if l["pnl_is"] > 0]
    tombes = sum(1 for l in positifs if l["pnl_oos"] <= 0)

    aussi_bons = 0
    reel = somme_oos
    for salt in range(1, PLACEBOS + 1):
        if somme_oos_placebo(bars, specs, salt) >= reel:
            aussi_bons += 1

    return {
        "symbole": "XAUUSD",
        "etiquette": "démo",
        "origine": "bougies inventées relues par le moteur, papier, aucun réseau",
        "strategies": ["spec-001", "spec-002"],
        "regles_jouet": {
            "spec-001": "Pause si l'amplitude tient dans le seuil. Entrée à l'ouverture suivante, dans le sens de la pause. Sortie si la clôture repasse l'entrée, sinon à la fin de la tenue.",
            "spec-002": "La note ne donne pas de sortie. Jouet : entrer vers le milieu de la fenêtre déjà vue, sortir si la clôture quitte cette fenêtre."
        },
        "barre_oos": "pnl hors échantillon après coûts > 0",
        "seuil_lu": {
            "passe_la_barre_oos_min": seuils["passe_la_barre_oos_min"],
            "risque_de_surapprentissage_max": seuils["risque_de_surapprentissage_max"],
        },
        "runs": len(lignes),
        "passe_la_barre_oos": passes,
        "somme_is": somme_is,
        "somme_oos": somme_oos,
        "rapport_is_oos": None if somme_is <= 0 else centiemes(somme_oos, somme_is) / 100,
        "part_de_hasard": centiemes(aussi_bons, PLACEBOS) / 100,
        "placebos": PLACEBOS,
        "placebos_au_moins_aussi_bons": aussi_bons,
        "risque_de_surapprentissage": None if not positifs else centiemes(tombes, len(positifs)) / 100,
        "lecture": "Le quotient IS vers OOS divise les deux sommes après coûts. S'il est positif alors que les deux sommes sont négatives, les deux fenêtres sont en perte. La part de hasard compte les placebos au moins aussi hauts que le réel.",
        "is_positifs": len(positifs),
        "is_positifs_qui_tombent_oos": tombes,
        "essais": lignes,
        "ordre": False,
        "live": False,
    }


def somme_oos_placebo(bars, specs, salt):
    return somme_oos(placebo(bars, salt), specs)


def main():
    import sys
    if len(sys.argv) > 1:
        raise SystemExit("Ce moteur n'accepte aucun argument. Pas d'ordre.")
    paquet = lire(BOUGIES)
    if paquet.get("etiquette") != "démo" or paquet.get("symbole") != "XAUUSD":
        raise SystemExit("série refusée")
    specs = [
        lire(AGENTS / "entrees" / "spec-001-pour-gardien.json"),
        lire(AGENTS / "entrees" / "spec-002-pour-gardien.json"),
    ]
    seuils = lire(AGENTS / "seuils.json")
    data = rapport(paquet["bougies"], specs, seuils)
    ecrire(RAPPORT, data)
    print(
        f"runs {data['runs']} | passent {data['passe_la_barre_oos']} | "
        f"IS {data['somme_is']} OOS {data['somme_oos']} | "
        f"hasard {data['placebos_au_moins_aussi_bons']}/{data['placebos']} | "
        f"surapprentissage {data['is_positifs_qui_tombent_oos']}/{data['is_positifs']}"
    )


if __name__ == "__main__":
    main()
