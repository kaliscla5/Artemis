# Robot démo + garde-fou

Étape 2, après le oui papier sur `pausegain-1j`.

- `config.json` : stratégie suivie, `etat: en_marche`. **Pas de clé.**
- `garde_fou.py` : le **stop part avec l'ordre** ; taille et risque plafonnés ; live refusé.
- `ordre_reel.py` : interrupteur **éteint** ; toute tentative lève `OrdreReelEteint`.
- `demo.py` / `tourner.py` : cycle démo (garde-fou puis refus d'envoi). Battement fichier dans `labo/sorties/robot.json` (prix spot public si dispo, sinon close labo).
- `labo/papier/suivre.py` : sur bougie **1j fermée**, si la stratégie demande entrée/sortie → ligne papier ; ordre réel toujours refusé.
- Workflow `robot-demo.yml` : démarre au **push sur main** (câblage robot), tient **~50 min**, bat **~chaque minute**, puis **se relance tout seul** via l’API (pas de clic Run). Schedule horaire en filet. Aucun secret.
- **Salle** : la page bat toute seule ~toutes les **2 s** avec le spot public (prix, stop, garde-fou, ordre réel refusé) — **sans attendre un commit** ni `robot.json`. Aucun courtier, aucune clé.

Live réel verrouillé. Aucun ordre réel. La barre du juge n'est pas touchée.
