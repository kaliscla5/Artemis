import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from labo.papier.suivre import suivre
from labo.strategies.base import Entree


def _journal_ouvert(tmp_path: Path) -> Path:
    chemin = tmp_path / "labo" / "papier" / "journal.json"
    chemin.parent.mkdir(parents=True)
    chemin.write_text(json.dumps({
        "etat": "ouvert",
        "strategie_id": "pausegain-1j",
        "params": {"pause": 3, "amplitude": 1.6, "tenue": 5},
        "mode": "papier",
        "live": False,
        "ordre_reel": False,
        "lignes": [],
    }), encoding="utf-8")
    return chemin


def test_suivre_ignore_si_journal_ferme(tmp_path):
    chemin = tmp_path / "labo" / "papier" / "journal.json"
    chemin.parent.mkdir(parents=True)
    chemin.write_text(json.dumps({"etat": "fermé", "lignes": []}), encoding="utf-8")
    out = suivre(racine=tmp_path, journal_chemin=chemin)
    assert out["etat"] == "ignore"


def test_suivre_ancre_sans_backfill(tmp_path, monkeypatch):
    chemin = _journal_ouvert(tmp_path)
    t0 = pd.Timestamp("2026-11-01", tz="UTC")
    bougies = pd.DataFrame({
        "t": [t0 + pd.Timedelta(days=i) for i in range(5)],
        "o": [100.0] * 5,
        "h": [101.0] * 5,
        "l": [99.0] * 5,
        "c": [100.5] * 5,
        "bid_c": [100.4] * 5,
        "ask_c": [100.6] * 5,
    })
    monkeypatch.setattr("labo.papier.suivre._bougies_1j", lambda racine, maintenant: bougies)
    out = suivre(racine=tmp_path, maintenant=datetime(2026, 12, 2, tzinfo=UTC), journal_chemin=chemin)
    assert out["etat"] == "ancre"
    assert out["lignes_ajoutees"] == 0
    journal = json.loads(chemin.read_text(encoding="utf-8"))
    assert journal["lignes"] == []
    assert journal["derniere_bougie_traitee"].startswith("2026-11-05")


def test_suivre_ecrit_entree_papier_sans_ordre(tmp_path, monkeypatch):
    chemin = _journal_ouvert(tmp_path)
    journal = json.loads(chemin.read_text(encoding="utf-8"))
    journal["derniere_bougie_traitee"] = "2026-11-28T00:00:00+00:00"
    chemin.write_text(json.dumps(journal), encoding="utf-8")

    t0 = pd.Timestamp("2026-11-01", tz="UTC")
    bougies = pd.DataFrame({
        "t": [t0 + pd.Timedelta(days=i) for i in range(30)],
        "o": [100.0] * 30,
        "h": [101.0] * 30,
        "l": [99.0] * 30,
        "c": [100.5] * 30,
        "bid_c": [100.4] * 30,
        "ask_c": [100.6] * 30,
    })
    monkeypatch.setattr("labo.papier.suivre._bougies_1j", lambda racine, maintenant: bougies)
    monkeypatch.setattr(
        "labo.strategies.pausegain.Pausegain.decider",
        lambda self, bougies, params, en_position: Entree(1, 90.0) if en_position == 0 else None,
    )

    out = suivre(
        racine=tmp_path,
        maintenant=datetime(2026, 12, 2, tzinfo=UTC),
        journal_chemin=chemin,
    )
    assert out["lignes_ajoutees"] >= 1
    journal = json.loads(chemin.read_text(encoding="utf-8"))
    assert journal["lignes"]
    premiere = journal["lignes"][0]
    assert premiere["evenement"] == "entree"
    assert premiere["ordre_reel"]["statut"] == "refusé"
    assert "interrupteur" in premiere["ordre_reel"]["motif"]
    assert journal["live"] is False
    assert journal["ordre_reel"] is False
