# Robot démo + garde-fou

Étape 2, après le oui papier sur `pausegain-1j`.

- `config.json` : stratégie suivie, `etat: en_marche`. **Pas de clé.**
- `garde_fou.py` : le **stop part avec l'ordre** ; taille et risque plafonnés ; live refusé.
- `ordre_reel.py` : interrupteur **éteint** ; toute tentative lève `OrdreReelEteint`.
- `demo.py` / `tourner.py` : cycle démo (garde-fou puis refus d'envoi). Battement fichier dans `labo/sorties/robot.json` (prix spot public si dispo, sinon close labo).
- `labo/papier/suivre.py` : bougies **1h fermées** (Pause + params pausegain-1j) → ligne papier si entrée/sortie ; juge historique 1j inchangé.
- Workflow `robot-demo.yml` : push main + auto-relance ; tient **~50 min**, bat **~chaque minute** ; collecte minutes ~toutes les **5 min** (jours clos + **jour UTC ouvert**) pour que le papier 1h avance. Secrets TL lecture hors dépôt.
- **Salle** : spot live ~**2 s** dans la page (sans commit). Aucun courtier, aucune clé.

Live réel verrouillé. Aucun ordre réel. La barre du juge n'est pas touchée.
