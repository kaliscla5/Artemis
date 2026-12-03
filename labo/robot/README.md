# Robot démo + garde-fou

Étape 2, après le oui papier sur `pausegain-1j`.

- `config.json` : stratégie suivie, `etat: en_marche`. **Pas de clé.**
- `garde_fou.py` : le **stop part avec l'ordre** ; taille et risque plafonnés ; live refusé.
- `ordre_reel.py` : interrupteur **éteint** ; toute tentative lève `OrdreReelEteint`.
- `demo.py` / `tourner.py` : cycle démo (garde-fou puis refus d'envoi). Battement fichier dans `labo/sorties/robot.json` (prix spot public si dispo, sinon close labo).
- `labo/papier/suivre.py` : sur bougie **1j fermée**, si la stratégie demande entrée/sortie → ligne papier ; ordre réel toujours refusé.
- Workflow `robot-demo.yml` : job horaire qui **tient ~50 min** et bat **~chaque minute**, commit le battement. Aucun secret. `workflow_dispatch` possible à la main si besoin.
- **Salle** : dès que `robot.json` dit `en_marche`, la page fait aussi battre le robot démo ~chaque seconde avec le spot (prix, stop, garde-fou, ordre réel refusé). Aucun courtier, aucune clé.

Live réel verrouillé. Aucun ordre réel. La barre du juge n'est pas touchée.
