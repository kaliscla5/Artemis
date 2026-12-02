# Robot démo + garde-fou

Étape 2, après le oui papier sur `pausegain-1j`.

- `config.json` : stratégie suivie, `etat: en_marche`. **Pas de clé.**
- `garde_fou.py` : le **stop part avec l'ordre** ; taille et risque plafonnés ; live refusé.
- `ordre_reel.py` : interrupteur **éteint** ; toute tentative lève `OrdreReelEteint`.
- `demo.py` / `tourner.py` : cycle démo (garde-fou puis refus d'envoi). Battement dans `labo/sorties/robot.json`.
- Workflow `robot-demo.yml` : battement horaire, aucun secret requis pour tourner (prix labo déjà en dépôt).

Live réel verrouillé. Aucun ordre réel. La barre du juge n'est pas touchée.
