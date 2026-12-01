#!/usr/bin/env python3
"""Collecte publique GC=F et l'écrit pour le labo.

Yahoo Finance, lecture seule. Pas de clé, pas de courtier, pas d'ordre.
Si la source échoue, le fichier n'est pas réécrit.
"""

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/GC=F"
    "?interval=1d&range=10d&includePrePost=false"
)
SORTIE = Path(__file__).resolve().parent / "collecte.json"
PARIS = ZoneInfo("Europe/Paris")
NY = ZoneInfo("America/New_York")


def abandon(message):
    print(message, file=sys.stderr)
    print("arrêt : aucune collecte inventée", file=sys.stderr)
    raise SystemExit(1)


def yahoo():
    requete = urllib.request.Request(
        URL,
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            statut = reponse.status
            brut = reponse.read()
    except urllib.error.URLError as exc:
        abandon("réseau ou source indisponible : " + str(exc.reason))
    if statut != 200 or not brut:
        abandon("réponse vide ou refusée, statut " + str(statut))
    try:
        charge = json.loads(brut)
        if charge["chart"].get("error"):
            abandon("Yahoo a renvoyé une erreur")
        resultat = charge["chart"]["result"][0]
        meta = resultat["meta"]
        temps = resultat["timestamp"]
        cours = resultat["indicators"]["quote"][0]
    except (KeyError, IndexError, json.JSONDecodeError, TypeError) as exc:
        abandon("réponse illisible : " + str(exc))
    if meta.get("symbol") != "GC=F" or not temps:
        abandon("symbole ou série refusé")
    return statut, meta, temps, cours


def barre(t, o, h, l, c):
    quand = datetime.fromtimestamp(t, tz=NY)
    o, h, l, c = (round(float(x), 2) for x in (o, h, l, c))
    if h < l or h < max(o, c) or l > min(o, c):
        return None
    return {
        "t": quand.astimezone(PARIS).isoformat(),
        "o": o,
        "h": h,
        "l": l,
        "c": c,
        "jour_new_york": quand.date().isoformat(),
    }


def main():
    if len(sys.argv) > 1:
        raise SystemExit("Pas d'argument. Lecture seule.")
    horodatage = datetime.now(PARIS).replace(microsecond=0)
    statut, meta, temps, cours = yahoo()
    aujourd_hui = horodatage.astimezone(NY).date()
    closes = []
    en_cours = None
    for i, t in enumerate(temps):
        o, h, l, c = (cours["open"][i], cours["high"][i], cours["low"][i], cours["close"][i])
        if None in (o, h, l, c):
            continue
        ligne = barre(t, o, h, l, c)
        if ligne is None:
            continue
        jour = datetime.fromisoformat(ligne["jour_new_york"]).date()
        if jour > aujourd_hui:
            continue
        if jour == aujourd_hui:
            en_cours = dict(ligne)
            en_cours["motif"] = "séance du jour encore ouverte, non close"
            continue
        closes.append({k: ligne[k] for k in ("t", "o", "h", "l", "c", "jour_new_york")})
    if not closes and en_cours is None:
        abandon("aucune séance lisible")
    paquet = {
        "source": "Yahoo Finance",
        "proxy": "GC=F",
        "contrat_affiche": meta.get("shortName"),
        "etiquette": "future or COMEX, pas le spot XAUUSD",
        "bourse": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "devise": meta.get("currency"),
        "unite": "USD par once",
        "intervalle": meta.get("dataGranularity") or "1d",
        "horodatage": horodatage.isoformat(),
        "statut_http": statut,
        "dernieres_closes": closes[-5:],
        "seance_en_cours": en_cours,
        "lecture_seule": True,
        "ordre": False,
        "interrupteur": False,
        "avertissement": "Collecte réelle GC=F, renvoyée au labo. Pas un ordre.",
    }
    SORTIE.write_text(json.dumps(paquet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cours_affiche = en_cours["c"] if en_cours else closes[-1]["c"]
    print(
        f"GC=F | {paquet['horodatage']} | cours {cours_affiche} | "
        f"closes {len(paquet['dernieres_closes'])} | ordre false"
    )


if __name__ == "__main__":
    main()
