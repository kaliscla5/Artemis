# Relecture de la branche depuis f1e30b5

Date : 2 décembre 2026. Branche : `claude/epic-feynman-w44q0s`.

Cherché : backtest plus optimiste que la réalité, contournement du juge (registre, coffre, verdicts, barre), donnée inventée.

## Corrigé, c'était grave

- Sortie à la clôture datée de l'ouverture de la bougie : une bascule de 17:00 New York dans cette bougie n'était pas payée. Commit de l'étape 3.
- Un spread négatif ou infini était accepté. Un spread négatif améliore les prix d'exécution. `Couts.depuis_sonde` refuse maintenant ces valeurs.

## Noté, pas corrigé

Ces points étaient déjà dans la passation. Aucun ne fabrique un gain ni n'ouvre le coffre une deuxième fois.

- `lire()` choisit les fichiers du jour avec le fuseau du paramètre, puis filtre les lignes. Les lignes hors intervalle ne restent pas.
- Une cotation de spread nulle ou inversée est ignorée ; le modèle horaire, le plus large si l'heure manque, s'applique. Un spread infini de cotation est ignoré de la même façon que zéro (`ecart > 0` est faux pour l'infini en pratique numérique seulement s'il n'est pas fini : `inf > 0` est vrai, le demi-spread devient infini et la taille tombe vers zéro). Ce n'est pas un gain.
- Le côté de l'objectif n'est pas vérifié. Un objectif du mauvais côté se traduit par une sortie en perte, pas par un gain facile. Le stop reste prioritaire si les deux sont touchés.
- `mesurer` divise par le compte initial. La barre fixe 10 000 USD. Un compte nul planterait, il n'invente pas un pourcentage.
- Le test du hasard rejoue le registre de la version. Les tests ne prouvent pas la borne sur un registre déjà plein. Le code, lui, charge tout le registre.
- `verdicts.json`, `coffre.json` et `ancres.json` ne sont pas comparés au dernier commit avant d'écrire. Un passage qui échoue n'écrit pas les verdicts (ils sont écrits seulement à la fin). Le coffre reste une fois par identité.
- `juge.yml` fait `git add labo/sorties`, plus large que le seul fichier du passage.
- `apercu.strategies` compte les familles. Une décision mal formée arrête l'écriture.
- La page ne trace pas l'erreur d'une section dans la console. Le vérificateur couvre l'état « pas encore produit ».
- La collecte peut laisser un trou de jour vide dans `donnees.json` même s'il est comblé plus tard.
- La sonde part de 2001 et échoue si le serveur répond par une erreur plutôt que par zéro bougie.
- Pas de fsync avant le renommage des Parquet. Un index non unique est mal signalé.
