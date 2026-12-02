import pytest

from labo.robot.demo import cycle_demo
from labo.robot.garde_fou import DemandeOrdre, GardeFouRefuse, Limites, verifier
from labo.robot.ordre_reel import INTERRUPTEUR, OrdreReelEteint, tenter_ordre


def test_interrupteur_eteint():
    assert INTERRUPTEUR is False
    with pytest.raises(OrdreReelEteint, match="interrupteur éteint"):
        tenter_ordre({"symbole": "XAUUSD", "stop": 1.0})


def test_stop_obligatoire():
    with pytest.raises(GardeFouRefuse, match="stop"):
        verifier(DemandeOrdre("XAUUSD", 1, 2650.0, float("nan"), 0.1))


def test_stop_mauvais_cote():
    with pytest.raises(GardeFouRefuse, match="mauvais côté"):
        verifier(DemandeOrdre("XAUUSD", 1, 2650.0, 2660.0, 0.1))


def test_live_refuse():
    with pytest.raises(GardeFouRefuse, match="live"):
        verifier(DemandeOrdre("XAUUSD", 1, 2650.0, 2640.0, 0.1, live=True), Limites())


def test_demande_propre_passe():
    d = verifier(DemandeOrdre("XAUUSD", 1, 2650.0, 2640.0, 0.1))
    assert d.stop == 2640.0


def test_cycle_demo_refuse_ordre_reel():
    r = cycle_demo()
    assert r["statut"] == "refusé"
    assert r["live"] is False
    assert r["ordre_reel"] is False
    assert r["stop"] == 2640.0
    assert r["strategie_id"] == "pausegain-1j"
