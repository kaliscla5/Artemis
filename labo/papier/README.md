# Journal papier

Ouvert seulement après un **oui** de Kalis dans `labo/decisions/` (écran Décisions).

- `journal.json` : stratégie suivie, paramètres, lignes de trades.
- `suivre.py` : lit les bougies 1j **déjà fermées** ; n'écrit une ligne que si `pausegain-1j` demande une entrée ou une sortie. Ordre réel refusé.
- Mode **papier** uniquement. `live` et `ordre_reel` restent `false`.
- Aucune clé, aucun courtier réel. La page lit ce fichier via `labo/sorties/papier.json`.
