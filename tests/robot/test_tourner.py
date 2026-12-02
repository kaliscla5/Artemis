import json
from datetime import UTC, datetime
from pathlib import Path

from labo.robot.ordre_reel import INTERRUPTEUR
from labo.robot.tourner import tourner


def test_interrupteur_reste_eteint():
    assert INTERRUPTEUR is False


def test_tourner_ecrit_battement_sans_ordre(tmp_path, monkeypatch):
    monkeypatch.setattr("labo.robot.tourner.RACINE", tmp_path)
    monkeypatch.setattr("labo.robot.tourner.SORTIE", tmp_path / "labo" / "sorties" / "robot.json")
    monkeypatch.setattr("labo.robot.tourner.DONNEES", tmp_path / "labo" / "sorties" / "donnees.json")
    monkeypatch.setattr("labo.robot.tourner.CONFIG", tmp_path / "labo" / "robot" / "config.json")

    (tmp_path / "labo" / "sorties").mkdir(parents=True)
    (tmp_path / "labo" / "robot").mkdir(parents=True)
    (tmp_path / "labo" / "sorties" / "donnees.json").write_text(json.dumps({
        "dernier_cours": {"t": "2026-12-01T23:59:00+00:00", "c": 3600.0},
    }), encoding="utf-8")
    (tmp_path / "labo" / "robot" / "config.json").write_text(json.dumps({
        "mode": "demo",
        "symbole": "XAUUSD",
        "strategie_id": "pausegain-1j",
        "params": {"pause": 3, "amplitude": 1.6, "tenue": 5},
        "compte_usd": 10000,
        "risque_par_trade": 0.01,
        "live": False,
        "ordre_reel": False,
    }), encoding="utf-8")

    rapport = tourner(datetime(2026, 12, 2, 21, 0, tzinfo=UTC))
    assert rapport["etat"] == "en_marche"
    assert rapport["ordre_reel"] is False
    assert rapport["live"] is False
    assert rapport["ordre"]["statut"] == "refusé"
    assert rapport["stop"] < rapport["dernier_prix_labo"]
    assert "interrupteur éteint" in rapport["ordre"]["motif"]
    config = json.loads((tmp_path / "labo" / "robot" / "config.json").read_text(encoding="utf-8"))
    assert config["etat"] == "en_marche"
    assert Path(tmp_path / "labo" / "sorties" / "robot.json").exists()
