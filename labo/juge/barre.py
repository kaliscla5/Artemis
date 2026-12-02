"""Barre du juge : seuils et zones de données, écrits d'avance et versionnés (spec § 5.5).

Toute modification de la barre est une nouvelle version ; l'ancienne est archivée dans
`labo/juge/barres/v<N>.json` et n'est jamais réécrite.
"""

import json
from pathlib import Path

CHEMIN_BARRE = Path(__file__).with_name("barre.json")
DOSSIER_BARRES = Path(__file__).with_name("barres")


def charger_barre(chemin: Path | None = None) -> dict:
    """Barre en vigueur ; arrête le passage tant que les zones ne sont pas écrites.

    La version est archivée dans `barres/` (à côté du fichier) au premier chargement ; ensuite,
    toute différence avec l'archive de même version arrête le passage.
    """
    chemin = Path(chemin or CHEMIN_BARRE)
    barre = json.loads(chemin.read_text(encoding="utf-8"))
    if barre.get("zones") is None:
        raise SystemExit("barre non écrite : zones absentes")
    archive = chemin.parent / "barres" / f"v{barre['version']}.json"
    if not archive.exists():
        archiver(barre, archive.parent)
    elif json.loads(archive.read_text(encoding="utf-8")) != barre:
        raise SystemExit("barre modifiée sans nouvelle version")
    return barre


def archiver(barre: dict, dossier: Path | None = None) -> Path:
    """Écrit `v<N>.json` dans le dossier d'archive ; refuse d'écraser une version existante."""
    dossier = Path(dossier or DOSSIER_BARRES)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"v{barre['version']}.json"
    with chemin.open("x", encoding="utf-8") as f:
        f.write(json.dumps(barre, ensure_ascii=False, indent=2) + "\n")
    return chemin
