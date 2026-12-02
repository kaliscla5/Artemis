# Décisions de Kalis

Une décision par fichier JSON, dans ce dossier. Elle s'inscrit par un commit (Kalis, Cursor ou Claude) ; la page est en lecture seule.

```json
{
  "id": "suivi-papier",
  "question": "La question posée, en une phrase.",
  "statut": "en_attente",
  "reponse": null,
  "date": "2026-12-02"
}
```

- `statut` : `en_attente` (pas encore tranchée) ou `prise`.
- `reponse` : `null` tant que la décision est en attente, puis le texte de la réponse.
- `date` : jour de la question, puis de la réponse une fois prise.

`python -m labo.sorties.ecrire` les regroupe dans `labo/sorties/decisions.json`.
