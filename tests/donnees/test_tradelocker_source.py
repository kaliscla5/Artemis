from datetime import datetime, timezone

import pandas as pd
import pytest

from labo.donnees.stockage import COLONNES
from labo.donnees.tradelocker_source import SourceTradeLocker, client_depuis_environnement
from tests.donnees.faux_client import FauxClient

UTC = timezone.utc


def test_bougies_converties_aux_colonnes_communes():
    source = SourceTradeLocker(FauxClient())
    df = source.bougies(datetime(2025, 1, 6, 10, 0, tzinfo=UTC), datetime(2025, 1, 6, 10, 5, tzinfo=UTC))
    assert list(df.columns) == COLONNES
    assert str(df["t"].dtype) == "datetime64[ns, UTC]"
    assert list(df["t"]) == list(pd.date_range("2025-01-06 10:00", periods=5, freq="min", tz="UTC"))
    premiere = df.iloc[0]
    attendu_o = 2000.0 + (pd.Timestamp("2025-01-06 10:00", tz="UTC").value // 60_000_000_000) % 7
    assert premiere["o"] == attendu_o
    assert premiere["h"] == premiere["o"] + 1 and premiere["l"] == premiere["o"] - 1 and premiere["c"] == premiere["o"] + 0.5
    # La bibliothèque ne rend ni bid ni ask : colonnes vides, jamais inventées.
    assert df["bid_c"].isna().all() and df["ask_c"].isna().all()


def test_periode_longue_decoupee_en_plusieurs_requetes():
    client = FauxClient(max_lignes=100)
    source = SourceTradeLocker(client)
    debut = datetime(2025, 1, 6, 0, 0, tzinfo=UTC)
    fin = datetime(2025, 1, 6, 5, 0, tzinfo=UTC)  # 300 minutes
    df = source.bougies(debut, fin)
    assert len(client.requetes) == 3
    assert all((fin_ms - debut_ms) // 60_000 <= 100 for _, debut_ms, fin_ms in client.requetes)
    assert len(df) == 300 and df["t"].is_unique and df["t"].is_monotonic_increasing
    assert df["t"].iloc[0] == pd.Timestamp(debut) and df["t"].iloc[-1] == pd.Timestamp("2025-01-06 04:59", tz="UTC")


def test_bougie_encore_ouverte_exclue(monkeypatch):
    import labo.donnees.tradelocker_source as module

    monkeypatch.setattr(module, "_maintenant", lambda: pd.Timestamp("2025-01-06 10:03:30", tz="UTC"))
    df = SourceTradeLocker(FauxClient()).bougies(datetime(2025, 1, 6, 10, 0, tzinfo=UTC), datetime(2025, 1, 6, 11, 0, tzinfo=UTC))
    assert df["t"].iloc[-1] == pd.Timestamp("2025-01-06 10:02", tz="UTC")


@pytest.mark.parametrize("absente", ["TL_EMAIL", "TL_MOT_DE_PASSE", "TL_SERVEUR"])
def test_identifiants_absents_arret_clair(monkeypatch, absente):
    for nom in ("TL_EMAIL", "TL_MOT_DE_PASSE", "TL_SERVEUR"):
        monkeypatch.setenv(nom, "x")
    monkeypatch.delenv(absente)
    with pytest.raises(SystemExit, match="identifiants TradeLocker absents"):
        client_depuis_environnement()
