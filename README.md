# Kratos

Kratos est le labo de recherche papier sur l'or, instrument XAUUSD, lu sur un compte démo TradeLocker. Il ne passe aucun ordre, même en démo. Le juge teste des stratégies contre une barre écrite d'avance. La page à la racine affiche seulement des fichiers produits par le labo.

Le dépôt est la seule référence. Ce qui n'y est pas n'existe pas pour le système.

## Arborescence

- `labo/donnees` : sonde, collecte, calendrier, contrôles. Une bougie ouverte n'entre pas. Un trou est signalé, jamais bouché.
- `labo/moteur` : simulation d'exécution et coûts. Décision à la clôture, exécution à l'ouverture suivante. Achat au ask, vente au bid. Stop et objectif dans la même bougie : le stop.
- `labo/strategies` : une stratégie par fichier, grille écrite dans le fichier.
- `labo/juge` : barre, zones, registre, test du hasard, coffre, ancres.
- `labo/sorties` : JSON lus par la page.
- `labo/decisions` : décisions écrites par un commit, pas par la page.
- `donnees/xauusd/` : bougies minute, un fichier Parquet par jour et par source. Créé par la collecte.
- `ancien/` : l'ancien labo GC=F. Il ne tourne plus.

## Lancer

Les trois workflows sont dans `.github/workflows/`. Ils partagent le groupe `kratos` et ne tournent pas en même temps. Ils ne partent que depuis la branche principale, une fois la branche fusionnée.

- Sonde : `sonde.yml`, à la main (Run workflow). Commande : `python -m labo.donnees.sonde`. Écrit `labo/sorties/sonde.json`.
- Collecte : `donnees.yml`, chaque jour à 22:30 UTC, ou à la main. Commande : `python -m labo.donnees.collecter`.
- Juge : `juge.yml`, quand une stratégie ou la barre change sur la branche principale, ou à la main. Commande : `python -m labo.juge.passage`.

En local, les identifiants se lisent dans l'environnement. Sans eux, la sonde et la collecte s'arrêtent.

## Secrets

Uniquement dans GitHub : dépôt, Settings, Secrets and variables, Actions. Trois secrets, pour le compte démo :

- `TL_EMAIL`
- `TL_MOT_DE_PASSE`
- `TL_SERVEUR`

Jamais dans un fichier versionné, jamais dans une conversation.

## Tests

```bash
pytest -q
node tests/page/verifier_page.js
```
