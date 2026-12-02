import importlib.util
import sys

import numpy as np
import pandas as pd
import pytest

from labo.donnees.stockage import COLONNES
from labo.juge import registre
from labo.juge.hasard import part_de_hasard, serie_de_controle
from labo.moteur.couts import Couts

COUTS = Couts({h: 0.0 for h in range(24)}, 0.0, 0.0, 0.0)
BARRE = {
    "version": 1,
    "compte": 10_000,
    "risque": 0.01,
    "perte_max_pct": 10,
    "trades_min": 5,
    "series_controle": 3,
    "source_recherche_validation": "tradelocker",
}

# Toute bougie a une mèche haute de 2 USD et pas de mèche basse ; les variations font ±0,5 USD.
# « Gagne » achète avec un objectif à +1 : touché dans la bougie d'entrée, sur toute série de contrôle.
# « Perd » vend avec un stop à +1 : touché dans la bougie d'entrée, sur toute série de contrôle.
SOURCE = '''
from labo.strategies.base import Entree, Strategie


class Gagne(Strategie):
    id = "gagne"
    description = "Stratégie de test."
    grille = {}

    def decider(self, bougies, params, en_position):
        if en_position:
            return None
        c = bougies["c"].iloc[-1]
        return Entree(+1, stop=c - 50, objectif=c + 1)


class Perd(Strategie):
    id = "perd"
    description = "Stratégie de test."
    grille = {}

    def decider(self, bougies, params, en_position):
        if en_position:
            return None
        return Entree(-1, stop=bougies["c"].iloc[-1] + 1)
'''


def _minutes(n, debut, graine, spread=True):
    rng = np.random.default_rng(graine)
    c = 2000 + np.cumsum(rng.choice([-0.5, 0.5], size=n))
    o = np.concatenate([[2000.0], c[:-1]])
    df = pd.DataFrame({
        "t": pd.date_range(debut, periods=n, freq="1min", tz="UTC"),
        "o": o,
        "h": np.maximum(o, c) + 2,
        "l": np.minimum(o, c),
        "c": c,
    })
    df["bid_c"] = df["c"] - 0.1 if spread else np.nan
    df["ask_c"] = df["c"] + 0.2 if spread else np.nan
    return df[COLONNES]


def _zones():
    return {
        "recherche": _minutes(150, "2025-01-07 10:00", 1),
        "validation": _minutes(150, "2025-03-04 10:00", 2),
    }


def test_serie_de_controle_reproductible():
    bougies = _minutes(200, "2025-01-07 10:00", 3)
    a = serie_de_controle(bougies, 7)
    pd.testing.assert_frame_equal(a, serie_de_controle(bougies, 7))
    assert not a["c"].equals(serie_de_controle(bougies, 8)["c"])
    assert list(a.columns) == COLONNES
    pd.testing.assert_series_equal(a["t"], bougies["t"])
    pd.testing.assert_series_equal(a.iloc[0], bougies.iloc[0], check_names=False)
    assert (a["o"].iloc[1:].to_numpy() == a["c"].iloc[:-1].to_numpy()).all()


def test_serie_de_controle_garde_la_volatilite():
    bougies = _minutes(500, "2025-01-07 10:00", 4)
    bougies.loc[10:20, ["bid_c", "ask_c"]] = np.nan
    controle = serie_de_controle(bougies, 11)

    var_avant, var_apres = bougies["c"].diff().iloc[1:], controle["c"].diff().iloc[1:]
    np.testing.assert_allclose(var_apres.abs(), var_avant.abs())
    assert np.sqrt((var_apres**2).mean()) == pytest.approx(np.sqrt((var_avant**2).mean()))
    assert (np.sign(var_apres) != np.sign(var_avant)).mean() == pytest.approx(0.5, abs=0.1)
    for df in (bougies, controle):
        df["haute"] = df["h"] - df[["o", "c"]].max(axis=1)
        df["basse"] = df[["o", "c"]].min(axis=1) - df["l"]
        df["spread"] = df["ask_c"] - df["bid_c"]
    np.testing.assert_allclose(controle["haute"], bougies["haute"], atol=1e-9)
    np.testing.assert_allclose(controle["basse"], bougies["basse"], atol=1e-9)
    np.testing.assert_allclose(controle["spread"], bougies["spread"], atol=1e-9)  # NaN au même endroit
    np.testing.assert_allclose(controle["bid_c"] - controle["c"], bougies["bid_c"] - bougies["c"], atol=1e-9)


def _registre(tmp_path, familles):
    fichier = tmp_path / "strategies_test_hasard.py"
    fichier.write_text(SOURCE, encoding="utf-8")
    nom = "strategies_test_hasard"
    spec = importlib.util.spec_from_file_location(nom, fichier)
    module = importlib.util.module_from_spec(spec)
    sys.modules[nom] = module
    spec.loader.exec_module(module)
    essais = [{"strategie": getattr(module, f)(u), "params": {}, "source": "tradelocker"} for f, u in familles]
    racine = tmp_path / "registre"
    return registre.enregistrer(essais, BARRE, racine / "v1.json"), racine


def test_part_de_hasard_compare_au_meilleur_de_tout_le_registre(tmp_path):
    # « Gagne » en 5 min : chaque série de contrôle est rééchantillonnée à l'unité de l'essai.
    entrees, racine = _registre(tmp_path, [("Perd", "1min"), ("Gagne", "5min")])
    zones = _zones()

    def part(score, essais):
        return part_de_hasard(score, essais, zones, COUTS, BARRE, racine=racine, processus=1)

    assert part(1.0, entrees) == (3, 3)  # le second essai fait mieux que 1 USD sur chaque série
    assert part(1.0, entrees[:1]) == (0, 3)  # le premier seul n'est jamais gardé
    assert part(1e9, entrees) == (0, 3)


def test_part_de_hasard_en_parallele_rend_le_meme_compte(tmp_path):
    entrees, racine = _registre(tmp_path, [("Gagne", "5min")])
    assert part_de_hasard(1.0, entrees, _zones(), COUTS, BARRE, racine=racine, processus=2) == (3, 3)
