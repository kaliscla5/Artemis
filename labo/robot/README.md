# Robot démo + garde-fou

Étape 2, après le oui papier sur `pausegain-1j`.

- `config.json` : stratégie suivie, `etat: en_marche`. **Pas de clé.**
- `garde_fou.py` : le **stop part avec l'ordre** ; taille et risque plafonnés ; live refusé.
- `ordre_reel.py` : interrupteur **éteint** ; toute tentative lève `OrdreReelEteint`.
- `demo.py` / `tourner.py` : cycle démo (garde-fou puis refus d'envoi). Battement fichier dans `labo/sorties/robot.json`.
- Workflow `robot-demo.yml` : battement horaire fichier, aucun secret.
- **Salle** : dès que `robot.json` dit `en_marche`, la page fait battre le robot démo ~toutes les 10 s avec le spot (prix, stop, garde-fou, ordre réel refusé). Aucun courtier, aucune clé.

Live réel verrouillé. Aucun ordre réel. La barre du juge n'est pas touchée.
