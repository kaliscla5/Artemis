# Journal papier

Ouvert seulement après un **oui** de Kalis dans `labo/decisions/` (écran Décisions).

- `journal.json` : stratégie suivie (`pausegain-1j`), paramètres, lignes de trades.
- `suivre.py` : lit les bougies **1h déjà fermées** (minutes labo rééchantillonnées) ; applique la logique **Pause** avec les params confirmés ; n'écrit une ligne que sur entrée/sortie. Ordre réel refusé.
- Les minutes du **jour UTC en cours** sont rafraîchies par `collecter_jour_ouvert` (sinon le papier reste coincé jusqu'à minuit UTC).
- Le **juge historique** reste sur `pausegain-1j` (unité 1j) — non modifié.
- Mode **papier** uniquement. `live` et `ordre_reel` restent `false`.
- Aucune clé dans le dépôt. La page lit ce fichier via `labo/sorties/papier.json`.
