# Passation du labo v2 de Kratos à Cursor

Date : 2 décembre 2026. Branche : `claude/epic-feynman-w44q0s` (pas encore fusionnée dans la branche principale).

## Où on en est

Le plan `docs/superpowers/plans/2026-12-02-labo-v2.md` compte 16 tâches. Conception de référence :
`docs/superpowers/specs/2026-12-02-labo-v2-design.md`.

| Tâche | État |
|---|---|
| 1 à 6, 8 à 15 | faites, chacune relue par un relecteur indépendant, corrigées, poussées. 131 tests verts (`pytest -q`). |
| 7 (historique long) | différée : ne se fait que si la sonde réelle dit `"verdict_historique_long": "necessaire"`. |
| 16 (mise en route réelle) | à faire par Kalis (secrets) puis Cursor, voir plus bas. |

Reste aussi : **une correction obligatoire**, la **relecture globale** de toute la branche, puis la fusion.

## Prompt à coller dans Cursor

```
Tu reprends le projet Kratos (labo de recherche papier sur l'or XAUUSD, compte démo TradeLocker, aucun ordre).
Branche de travail : claude/epic-feynman-w44q0s. Ne travaille que sur cette branche, ne touche pas à la branche principale.
Lis d'abord, en entier : docs/superpowers/specs/2026-12-02-labo-v2-design.md, docs/superpowers/plans/2026-12-02-labo-v2.md
et docs/superpowers/passation-cursor.md (ce fichier : décisions déjà prises, points ouverts).

Règles qui ne se discutent pas :
- Aucun ordre, même démo. Aucun identifiant dans un fichier versionné (secrets GitHub TL_EMAIL, TL_MOT_DE_PASSE, TL_SERVEUR).
- Ne jamais inventer une donnée ni un coût : une valeur inconnue arrête le calcul avec un message clair.
- Le dépôt est la seule référence : tout ce que tu produis est committé sur la branche.
- Commits en français, à l'impératif. `pytest -q` doit rester entièrement vert ; `node tests/page/verifier_page.js` aussi.
- Respecte les décisions listées dans la section « Décisions déjà prises » de passation-cursor.md.

Travail, dans l'ordre, un commit par point :
1. Correction obligatoire : dans labo/sorties/ecrire.py, `_strategies` compare `v["score"] > courant["score"]`
   alors que score vaut None pour un verdict « jetée » : TypeError dès qu'une même stratégie a un verdict jeté et un noté.
   Ignorer les scores None dans le choix du meilleur, et ajouter un test qui reproduit le cas.
2. Dans .github/workflows/donnees.yml, `git add donnees/ ...` échoue si le dossier donnees/ n'existe pas encore
   (premier passage sans aucun jour écrit) : utiliser `git add -A -- donnees labo/sorties`.
3. labo/moteur/execution.py : une sortie à la clôture d'une bougie est horodatée à l'ouverture de cette bougie,
   donc un passage de 17:00 New York à l'intérieur de la bougie de sortie peut ne pas être compté en frais de nuit
   (biais optimiste). Horodater ces sorties à la fin de la bougie et prélever le swap correspondant ; test.
4. README.md : ce que fait Kratos, l'arborescence (labo/donnees, labo/moteur, labo/strategies, labo/juge, labo/sorties,
   labo/decisions, ancien/), comment lancer la sonde, la collecte et le juge (workflows sonde.yml, donnees.yml, juge.yml),
   où mettre les secrets, la règle « le dépôt est la seule référence ».
5. Relecture globale de toute la branche (git diff depuis le commit f1e30b5) : cherche surtout tout ce qui rendrait le
   backtest plus optimiste que la réalité, tout moyen de contourner le juge (registre, coffre, verdicts, barre), et
   toute donnée inventée. Liste ce que tu trouves, corrige ce qui est grave, note le reste.
Rends compte à la fin : ce qui a été fait, les commandes de test lancées et leur sortie.
```

## Tâche 16, ce que Kalis doit faire (dans cet ordre)

1. Renommer le dépôt est déjà fait (`kaliscla5/kratos`).
2. Créer un compte démo TradeLocker, puis dans GitHub : dépôt → Settings → Secrets and variables → Actions →
   New repository secret, trois fois : `TL_EMAIL`, `TL_MOT_DE_PASSE`, `TL_SERVEUR` (le nom du serveur du courtier).
3. Fusionner la branche dans la branche principale quand la relecture globale est propre (les workflows ne tournent
   que depuis la branche principale).
4. Onglet Actions → « Sonde » → Run workflow. Lire `labo/sorties/sonde.json` :
   profondeur de l'historique, présence de bid/ask, spread par heure, heures sans bougie.
5. Selon la sonde : corriger `labo/donnees/calendrier.json` ; remplir `labo/moteur/couts.json` si la sonde ne donne pas
   de spread (le moteur refuse de tourner sans) ; faire la tâche 7 si `verdict_historique_long` = `necessaire`.
6. Lancer « Collecte » une fois, vérifier `labo/sorties/donnees.json`.
7. Écrire les dates des zones dans `labo/juge/barre.json` (60 % recherche, 20 % validation, 20 % coffre, jours entiers),
   committer **avant** le premier passage du juge.
8. Lancer « Juge » ; vérifier que les ancres sont écrites et que chaque essai a un verdict motivé.

## Décisions déjà prises pendant la construction

Chaque ligne : la décision, pourquoi, ce que ça coûte si c'est faux.

- **Barre sans zones** : `labo/juge/barre.json` a `zones: null` ; le juge s'arrête (« barre non écrite ») tant qu'elles
  ne sont pas fixées. Pourquoi : la barre doit être écrite avant tout résultat. Si faux : un passage à relancer.
- **Copie des stratégies** : chaque stratégie enregistrée est copiée dans `labo/sorties/registre/sources/<sha256>.py`
  et le test du hasard rejoue ces copies (empreinte vérifiée). Pourquoi : une retouche ne doit pas affaiblir le test.
  Si faux : quelques petits fichiers en plus.
- **Contrôle des trous** : `controler(..., debut=...)` reçoit le début de la journée collectée, pour signaler un début
  de journée manquant ou une journée vide. Si faux : rien, c'est plus strict.
- **Tâche 7 différée** jusqu'à la sonde réelle. Si faux : la faire avant le premier passage réel.
- **Ouverture au-delà du stop** : le trade n'est pas annulé ; il entre et sort à l'ouverture (perte = frais aller-retour).
  Pourquoi : sauter les pires entrées rendrait le test optimiste. Si faux : quelques pertes en trop.
- **Spread** : l'historique TradeLocker n'a ni bid ni ask ; le moteur prend le plus large entre le spread connu avant
  et le spread typique de l'heure ; spread inconnu → refus de tourner. Si faux : backtest un peu pessimiste.
- **Identité d'un essai** = empreinte du fichier + classe + unité + paramètres + source (le plan oubliait l'unité :
  les versions 1 jour / 1 heure / 15 min partageaient une identité). Si faux : rien, c'est plus strict.
- **Barre modifiée sans changer de version** → refus (« barre modifiée sans nouvelle version »).
- **Verdicts définitifs** par (identité, version de barre) dans `labo/sorties/registre/verdicts.json` ; une nouvelle
  version de barre rejuge tout ; le coffre reste ouvert une seule fois par identité, et un résultat de coffre déjà
  obtenu est repris tel quel. Si faux : une nouvelle version de barre pour rejuger.
- **Ancres écrites avant le jugement** au premier passage (non committées si le passage échoue).
- **Un seul groupe de concurrence « kratos »** pour les trois workflows : ils ne tournent jamais en même temps.
  Si faux : un passage en attente peut être remplacé par un plus récent.
- **Signature des commits** : la ligne Co-Authored-By nomme le modèle qui a écrit le commit.

## Points mineurs notés, non bloquants

Ils sont à trier pendant la relecture globale ; aucun n'empêche la mise en route.

- Stockage : `lire()` normalise le début dans son fuseau plutôt qu'en UTC ; pas de fsync avant le renommage.
- Contrôles : un index non unique ou un doublon sur une bougie invalide sont mal gérés.
- Sonde : la recherche part de 2001 ; si le serveur répond par une erreur au lieu de « pas de données », la sonde échoue.
- Collecte : un trou d'un jour vide comblé plus tard reste listé dans `donnees.json`.
- Moteur : un spread de cotation infini passerait le contrôle ; le côté de l'objectif n'est pas vérifié.
- Mesures : compte initial nul → division par zéro.
- Hasard : les tests ne prouvent pas le maximum sur tout le registre ni la borne « au moins aussi bien » ; les bougies
  minute sont recopiées 100 fois vers les processus (lent).
- Juge : `verdicts.json`, `coffre.json`, `ancres.json` ne sont pas comparés au dernier commit ; `git add labo/sorties`
  large dans `juge.yml`.
- Sorties : `apercu.strategies` compte les familles, pas les unités ; une décision mal formée arrête l'écriture.
- Page : erreur d'une section non tracée dans la console ; le vérificateur ne teste que l'état « pas encore produit » ;
  la date « Données » du haut n'a pas d'avertissement d'ancienneté.
