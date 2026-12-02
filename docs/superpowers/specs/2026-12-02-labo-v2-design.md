# Labo v2 de Kratos — conception

Date : 2 décembre 2026. Statut : chiffres de la barre fixés par Kalis ; conception à valider.

## 1. Intention

Kalis construit Kratos (anciennement Artémis, renommé pour ne pas se confondre avec un autre projet de Kalis), un système qui trade **l'or seul (XAUUSD)** de façon autonome.
À terme, des agents IA cherchent et testent des stratégies, un robot les exécute,
un agent IA supervise. Tout passe d'abord en papier (compte démo), puis en réel
seulement si les résultats papier tiennent, sur décision de Kalis.

L'architecture cible (« option B ») :

1. **Agents chercheurs (IA)** : proposent des stratégies sous forme de code.
2. **Juge (le labo)** : teste chaque stratégie avec une barre écrite d'avance.
3. **Robot exécutant (code, sans IA)** : applique les stratégies validées.
4. **Garde-fou** : entre le robot et le courtier, limites de taille et de perte, coupure.
5. **Agent superviseur (IA)** : lit les résultats, peut mettre en pause ou réduire, jamais augmenter le risque.
6. **Kalis** : décide du passage en réel.

Ordre de construction, chaque étape conçue puis construite avant la suivante :

| Étape | Contenu | IA ? |
|---|---|---|
| **1. Labo v2** (ce document) | Données XAUUSD, moteur, juge, tableau de bord honnête | non |
| 2. Robot + garde-fou | Exécution sur compte démo TradeLocker, serveur allumé en continu | non |
| 3. Suivi papier | Journal papier, critères de passage en réel écrits d'avance | non |
| 4. Agents chercheurs | L'IA propose des stratégies au juge | oui |
| 5. Agent superviseur | Rapports, pause, alertes | oui |

Pourquoi l'étape 1 d'abord : le labo actuel a une bonne discipline (grille écrite avant les
résultats, moitié jamais vue, test du hasard sur le meilleur de toute la grille, refus
d'inventer, séance ouverte exclue) mais repose sur une base trop mince : 502 bougies
journalières du future GC=F chez Yahoo, deux familles de setups, 46 et 19 trades pour
le meilleur. Kalis veut trader **dans la journée**, **sur le XAUUSD de TradeLocker**.
Rien de l'ancien labo ne se transpose tel quel. On garde la philosophie, on refait les fondations.

## 2. Objectifs, non-objectifs, anti-objectifs

**Objectifs**

- Un historique XAUUSD minute long, fiable, qui grandit sans trou, tiré du compte démo TradeLocker de Kalis
  et complété par une source historique longue si TradeLocker ne remonte pas assez loin.
- Un moteur qui rejoue n'importe quelle stratégie écrite au format commun, sur plusieurs unités de temps,
  avec des coûts réalistes (spread, glissement, frais de détention de nuit).
- Un juge qui applique une barre écrite d'avance et refuse ce qui ne bat pas le hasard.
- Un tableau de bord (la page actuelle) où **chaque section lit un fichier produit par le système**.
  Aucun chiffre écrit à la main dans le HTML.
- Un format de stratégie que les agents IA (étape 4) pourront remplir sans toucher au moteur ni au juge.

**Non-objectifs (pour cette étape)**

- Aucun ordre, même démo. Le labo lit seulement. L'exécution est l'étape 2.
- Aucune IA dans le labo.
- Pas d'autre marché que l'or.
- Pas de boutons qui écrivent depuis la page (la page reste en lecture seule ; voir § 7).

**Anti-objectifs (ce qui serait un échec même si ça « marche »)**

- Un juge que l'on peut contourner : barre modifiée après avoir vu les résultats, données de la période
  « jamais vue » utilisées pendant la recherche, stratégie retouchée jusqu'à passer.
- Des données inventées ou complétées en silence (trou bouché, bougie ouverte prise pour close).
- Un backtest plus optimiste que la réalité : exécution au prix idéal, spread ignoré, stop et objectif
  touchés dans la même bougie comptés au mieux.
- Une page qui affiche des chiffres qui ne viennent pas d'un fichier du système.
- Des identifiants TradeLocker dans le dépôt, dans un fichier versionné ou dans une conversation.

## 3. Contraintes

- **Le dépôt GitHub `kaliscla5/Kratos` (aujourd'hui encore `kaliscla5/Artemis`, à renommer par Kalis) est la seule référence.** Ce qui n'y est pas n'existe pas
  pour le système (leçon : les dossiers `agents/`, `live/`, `demo-xauusd/` cités par la page vivaient
  seulement dans un agent cloud Cursor et sont perdus).
- Python 3.12, comme aujourd'hui.
- Calculs planifiés sur GitHub Actions (le labo est un travail par lots, pas du temps réel).
  Les tâches planifiées de GitHub ne sont pas ponctuelles (constaté : environ toutes les 2 h pour un
  réglage à 10 min) ; le labo ne doit pas en dépendre pour sa justesse.
- Page statique sur GitHub Pages (`index.html` à la racine), qui lit des fichiers JSON du dépôt.
- Identifiants TradeLocker (email, mot de passe, serveur) dans les **secrets GitHub** uniquement,
  pour un **compte démo**. URL démo : `https://demo.tradelocker.com`.
- Bibliothèque officielle `tradelocker` (PyPI) : `TLAPI(environment, username, password, server)`,
  `get_instrument_id_from_symbol_name`, `get_price_history(instrument_id, resolution, start_timestamp,
  end_timestamp, lookback_period)`. Profondeur d'historique, limites de requêtes et nature des prix
  (bid, ask ou milieu) **non vérifiées** : la doc officielle n'a pas pu être lue depuis cette session.
- Les textes de la page et des fichiers restent en français, dans le ton actuel (court, factuel).

## 4. Approches envisagées

1. **Moteur maison dans ce dépôt (retenue par Kalis).** Python, données en Parquet, stratégies en
   petits fichiers au format commun, juge maison. Tout est transparent, en particulier la simulation
   d'exécution, décisive en intraday. C'est aussi le format que les agents IA rempliront. Coût : plus
   de code au départ.
2. Bibliothèque de backtest existante (vectorbt, backtesting.py…). Plus rapide pour tester, mais
   hypothèses d'exécution propres à chaque bibliothèque, parfois cachées, et le juge reste à écrire.
   Peu de gain, perte de contrôle.
3. Backtest d'une plateforme (TradingView, courtier). Visuel, mais impossible à automatiser pour des
   agents et à soumettre à la discipline du juge. Écartée.

## 5. Conception

### 5.1 Arborescence

```
labo/
  donnees/        collecte, sonde, contrôles d'intégrité
  moteur/         simulation d'exécution, coûts
  juge/           découpage, barre, test du hasard, registre
  strategies/     une stratégie par fichier, format commun
  sorties/        JSON lus par la page (versionnés)
donnees/xauusd/   bougies minute, un fichier Parquet par mois et par source
ancien/           moteur.py, chercher.py, bougies.json, setups.json, collecte.json de l'ancien labo
```

L'ancien labo est déplacé dans `ancien/`, pas supprimé : il reste lisible, il ne tourne plus.
Son workflow de collecte toutes les 10 minutes est arrêté.

### 5.2 Données

**Étape 0, la sonde.** Avant tout le reste, un script se connecte au compte démo et mesure,
pour XAUUSD : jusqu'où remonte l'historique en 1 minute, 5 minutes, 1 heure, 1 jour ; combien de
bougies par requête ; ce que contiennent les prix (bid, ask, milieu ; un spread est-il disponible) ;
les horaires de cotation et de pause ; le comportement en cas de requêtes rapides. Il écrit
`labo/sorties/sonde.json`. La suite du chantier s'ajuste à ce résultat.

**Sources.**

- **TradeLocker démo** : source de référence pour les prix récents et pour tout ce qui sera tradé.
- **Historique long** (par exemple Dukascopy, XAUUSD, gratuit, plusieurs années, bid et ask) :
  utilisé seulement si la sonde montre que TradeLocker ne remonte pas assez loin pour tester de
  l'intraday sérieusement (repère : moins de 2 ans en 1 minute).
- Les deux sources sont stockées **séparément**, jamais fusionnées en silence. Sur la période où elles
  se recouvrent, un contrôle mesure l'écart de prix et de spread et l'écrit dans `donnees.json`.
  Le juge sait toujours sur quelle source il a jugé.

**Stockage.** Bougies 1 minute, horodatage UTC, colonnes au minimum ouverture, haut, bas, clôture,
et bid/ask ou spread si disponibles. Un fichier Parquet par mois et par source. Les unités plus
longues (5 min, 15 min, 1 h, 1 jour) sont recalculées à partir de la minute, jamais téléchargées
à part, pour rester cohérentes.

**Intégrité (refus d'inventer, comme aujourd'hui).**

- Une bougie encore ouverte n'entre jamais.
- Un trou pendant les heures de cotation est **signalé**, jamais bouché. Les fermetures normales
  (week-end, pause quotidienne) sont connues et ne comptent pas comme trous.
- Une bougie incohérente (haut sous bas, etc.) est écartée et listée.
- Si la source échoue, rien n'est réécrit ; le dernier état valide reste.
- Chaque passage écrit `labo/sorties/donnees.json` : période couverte par source, nombre de bougies,
  trous, écartées, dernière mise à jour.

**Mise à jour.** Un workflow GitHub Actions ajoute les bougies **une fois par jour, après la fin de
la journée de cotation**, en un fichier Parquet par jour, jamais réécrit ensuite (*choix de Claude* :
le labo n'a pas besoin de fraîcheur à l'heure, et réécrire un fichier mensuel chaque heure ferait
grossir le dépôt de centaines de Mo par mois ; un fichier par jour fait quelques dizaines de Ko).
L'historique long déjà clos peut être stocké par mois, écrit une seule fois. La justesse ne dépend
pas de la ponctualité : chaque passage reprend là où le dernier s'est arrêté. Le dernier cours
affiché sur la page peut venir d'une lecture plus fréquente, non versionnée dans les données.

### 5.3 Format d'une stratégie

Un fichier Python par stratégie dans `labo/strategies/`, qui déclare :

- un identifiant, une description en une phrase, l'unité de temps ;
- **la grille de paramètres, complète, écrite dans le fichier** ;
- une fonction qui, à partir des bougies **jusqu'à l'instant t inclus seulement**, rend une intention :
  entrer (sens), sortir, ou rien ; avec, si la stratégie en a, stop et objectif.

La stratégie ne calcule ni prix d'exécution ni coûts : c'est le moteur. Elle ne voit jamais le futur :
le moteur lui passe les données bougie par bougie, ou vérifie l'absence de regard vers l'avant si
l'implémentation est vectorisée.

Les deux familles de l'ancien labo (« pause » et « barre ») sont réécrites dans ce format comme
premières stratégies, sur XAUUSD, en unité journalière puis en intraday. Elles servent de test du
moteur, pas de promesse.

### 5.4 Moteur (simulation d'exécution)

Règles pessimistes par défaut, écrites et affichées :

- Décision à la clôture de la bougie t, exécution à **l'ouverture de t+1**, jamais au prix de t.
- Achat au prix ask, vente au bid. Sans bid/ask, prix milieu ± demi-spread modélisé
  (spread mesuré par la sonde, par heure de la journée si possible).
- Glissement supplémentaire fixe, paramétrable.
- Stop et objectif : si les deux sont touchés dans la même bougie, on compte **le stop**.
- Frais de détention de nuit pour les positions qui passent l'heure de bascule du courtier.
- Une position à la fois par stratégie dans cette étape.

Sortie pour chaque essai : la liste des trades (entrée, sortie, sens, prix, coûts, résultat), pas
seulement une somme. Les sommes sont recalculées à partir des trades.

### 5.5 Juge

Il reprend la barre de l'ancien labo et la renforce.

- **Identité d'un essai** (*choix de Claude*) : empreinte (hash) du contenu du fichier de stratégie
  + paramètres + source de données. Une stratégie retouchée, même d'un caractère, est un nouvel essai.
- **Registre écrit d'avance, généré automatiquement** (*choix de Claude*) : à partir des fichiers de
  stratégie, le système écrit la liste exacte des essais et la barre en vigueur dans
  `labo/sorties/registre/`, et la committe **avant** de calculer. Un passage dont les essais ne
  correspondent pas au registre committé est refusé. Le registre est cumulatif : il garde tous les
  essais jamais faits.
- **Déclenchement** (*choix de Claude*) : un passage du juge part quand un fichier de stratégie est
  ajouté ou modifié sur la branche principale, ou à la main. Pas après chaque mise à jour des données :
  les zones sont figées (ci-dessous), de nouvelles bougies ne changent pas un verdict.
- **Trois zones de données, à dates fixes** (*choix de Claude*) écrites dans la barre :
  recherche (la plus ancienne), validation, puis un **coffre** (la plus récente au moment où la barre
  est écrite). Les bougies arrivées après le coffre ne servent pas au juge ; elles serviront au suivi
  papier (étape 3) et à la prochaine version de la barre.
- **Barre versionnée** : changer les dates ou un seuil crée une nouvelle version de la barre, datée,
  avec son motif. Un verdict porte toujours la version de barre qui l'a produit et ne change plus.
- **Calcul** (*choix de Claude*, comme l'ancien labo) : chaque essai du registre est calculé en
  recherche et en validation. Gardé si les deux zones sont en gain après coûts, avec au moins le
  nombre minimum de trades (proposé : 30) dans chacune, et la perte maximale depuis un sommet sous
  le plafond. Classement des gardés par le plus haut **minimum** des deux zones (« le plus équilibré »).
- **Test du hasard** : au moins 100 séries de contrôle. Sur chaque série, on rejoue **tous les essais
  enregistrés sur cette version de barre** (pas seulement ceux du passage en cours) et on prend le
  meilleur score. Part de hasard = proportion de séries dont le meilleur fait au moins aussi bien que
  le setup jugé. Seuil repris de l'ancien labo : au plus 0,25. Comme le registre est cumulatif, plus on
  essaie de choses sur la même validation, plus la barre devient dure : c'est la réponse au fait que
  la validation est vue après chaque passage.
- **Coffre** : ouvert seulement pour un setup gardé qui passe le hasard, **une seule fois par identité**
  (enregistré dans le registre). Gain après coûts et nombre minimum de trades exigés.
- **Ancres** : quelques résultats de référence sur une tranche de données figée, revérifiés à chaque
  passage. Si une ancre ne revient pas, rien n'est écrit. Les ancres ne dépendent pas de la longueur
  totale de l'historique.
- **Verdicts** : jetée, gardée (recherche + validation), retenue (passe aussi le hasard),
  confirmée (passe aussi le coffre). « Confirmée » est le seul statut qui pourra, à l'étape 3, entrer
  en suivi papier.

**Source jugée** (*choix de Claude*) : si l'historique TradeLocker est trop court, recherche et
validation se font sur l'historique long, et **le coffre sur les données TradeLocker** (ce qui sera
réellement tradé). Les coûts appliqués partout sont ceux mesurés chez TradeLocker (spread de la sonde),
pas ceux de l'autre source, pour ne pas juger sur des conditions plus favorables que la réalité.

**Unités** : résultats en USD pour une taille de position de référence et en pourcentage d'un compte
de référence ; ces deux tailles et le plafond de perte sont fixés par Kalis (§ 7 bis) avant le
premier passage, sans quoi le juge refuse de tourner.

### 5.6 Sorties pour la page

Le labo écrit dans `labo/sorties/` un fichier par section. La page ne lit que ces fichiers.

| Section de la page | Fichier | Contenu |
|---|---|---|
| Aperçu | `apercu.json` | état général : dernière mise à jour, données couvertes, nombre de stratégies et de verdicts, interrupteur |
| Lab | `donnees.json`, `dernier_passage.json` | dernier cours clos, état des données, résumé du dernier passage du juge |
| Recherche | `recherche.json` | sources utilisées et leur état (TradeLocker, historique long, écarts mesurés) |
| Cartes | `cartes.json` | les idées de stratégies en une phrase, sans chiffre |
| Stratégies | `strategies.json` | chaque stratégie, sa grille, ses résultats par zone |
| Banque | `banque.json` | gardées, confirmées, jetées, avec le motif |
| Coûts | `couts.json` | spread, glissement, frais de nuit utilisés, d'où ils viennent |
| Machines | `machines.json` | ce qui tourne (workflows, dernier passage réussi, prochain prévu), courtier : démo, lecture seule |
| Papier et live | `papier.json` | « pas encore branché, étape 2 » |
| Décisions | `decisions.json` | décisions en attente de Kalis (voir § 7) |
| Agents | `agents.json` | « pas encore branché, étape 4 » |

Chaque fichier porte son horodatage. La page affiche cet horodatage et signale un fichier trop ancien.

### 5.7 Page

- Même design, même menu, même ton.
- Tout le contenu codé en dur est remplacé par la lecture des fichiers ci-dessus.
- Les mentions de `agents/`, `live/`, `demo-xauusd/`, de GC=F et de Yahoo disparaissent.
- Une section dont l'étape n'est pas construite affiche son état réel, sans chiffre inventé.
- Le chevauchement des tuiles en bas de la section Lab est corrigé ; la page reste lisible sur téléphone.
- Le texte ne prétend plus à une fraîcheur qu'il n'a pas : il affiche l'heure de la dernière donnée.

## 6. Ce qui disparaît de l'ancien labo

- Collecte Yahoo GC=F toutes les 10 minutes : arrêtée, fichiers déplacés dans `ancien/`.
- Les 502 séances, les 216 essais, les ancres actuelles : archivés, non portés.
- La recette 003 (pause 10 / 180 / tenue 8, choisie à la main sur GC=F journalier) : ses chiffres ne
  se transposent pas au XAUUSD de TradeLocker. Elle est réécrite comme stratégie de la famille
  « pause » et repasse devant le juge comme les autres. Son éventuel suivi papier relève de l'étape 3.

## 7. Décisions de Kalis

La page reste en lecture seule. Une décision (par exemple « suivre telle stratégie en papier ») est
inscrite dans `labo/decisions/` par un commit, fait par Kalis, Cursor ou Claude. La page affiche les
décisions en attente et celles prises. Des boutons qui écrivent depuis la page demanderaient une
authentification GitHub dans le navigateur ; c'est reporté à l'étape 3.

## 7 bis. Chiffres fixés par Kalis avant le premier passage

Ces chiffres font partie de la barre : ils sont écrits avant tout résultat.

Fixés par Kalis le 2 décembre 2026 :

- Taille du compte de référence : **10 000 USD**.
- Taille de position : **risque de 1 % du compte par trade**, soit la perte si le stop est touché
  (coûts compris). Conséquence (*choix de Claude*) : toute entrée doit déclarer un stop ; une
  stratégie sans stop est refusée par le moteur. Le compte de référence évolue avec les résultats
  (1 % du compte du moment).
- Perte maximale acceptable depuis un sommet : **10 % du compte**. Une stratégie qui la dépasse
  dans une zone est jetée.

Le glissement fixe est un *choix de Claude* : la valeur mesurée par la sonde (écart entre prix
demandé et prix obtenu n'étant mesurable qu'en exécution, on prend par défaut un demi-spread
médian en plus du spread), révisée à l'étape 2 avec les vraies exécutions démo.

## 8. Laissé au constructeur

- Bibliothèques (pandas ou polars, pyarrow), organisation interne des modules.
- Simulation bougie par bougie ou vectorisée, tant que l'absence de regard vers l'avant est vérifiée.
- Méthode exacte des séries de contrôle (inversion de signe des variations comme aujourd'hui, ou
  rééchantillonnage par blocs), à condition qu'elle garde la volatilité et casse la structure.
- Choix précis des dates de découpage, une fois la profondeur réelle connue.
- Tests automatiques du moteur sur des séries construites à la main dont le résultat est connu.

## 9. Ce qui reste ouvert après la sonde

- Profondeur réelle de l'historique TradeLocker et besoin, ou non, de l'historique long.
- Nature des prix TradeLocker (bid, ask, milieu) et disponibilité du spread historique.
- Limites de requêtes, qui fixent la vitesse de remplissage initial.
