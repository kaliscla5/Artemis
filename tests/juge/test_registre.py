import importlib.util
import json
import sys

import pytest

from labo.juge import registre

SOURCE_STRATEGIE = '''
from labo.strategies.base import Entree, Strategie


class Essai(Strategie):
    description = "Stratégie de test."
    grille = {{}}

    def __init__(self, unite):
        super().__init__(unite)
        self.id = f"essai-{{unite}}"

    def decider(self, bougies, params, en_position):
        return {retour}


class Autre(Essai):
    pass
'''

BARRE = {"version": 3}


def _module(chemin, nom, retour="None"):
    chemin.write_text(SOURCE_STRATEGIE.format(retour=retour), encoding="utf-8")
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    sys.modules[nom] = module
    spec.loader.exec_module(module)
    return module


def _charger(chemin, nom, retour="None"):
    return _module(chemin, nom, retour).Essai("1h")


def test_identite_change_si_le_fichier_change(tmp_path):
    fichier = tmp_path / "essai_strategie.py"
    a = _charger(fichier, "essai_identite_a")
    id_a = registre.identite(a, {"x": 1, "y": 2}, "tradelocker")
    assert len(id_a) == 64
    assert registre.identite(a, {"y": 2, "x": 1}, "tradelocker") == id_a
    assert registre.identite(a, {"x": 2, "y": 2}, "tradelocker") != id_a
    assert registre.identite(a, {"x": 1, "y": 2}, "historique-long") != id_a

    b = _charger(fichier, "essai_identite_b", retour="None ")  # un caractère de plus
    assert registre.identite(b, {"x": 1, "y": 2}, "tradelocker") != id_a


def test_registre_cumulatif_ne_supprime_jamais(tmp_path):
    a = _charger(tmp_path / "strat_a.py", "essai_registre_a")
    chemin = tmp_path / "registre" / "v3.json"
    e1 = {"strategie": a, "params": {"x": 1}, "source": "tradelocker"}
    e2 = {"strategie": a, "params": {"x": 2}, "source": "tradelocker"}
    e3 = {"strategie": a, "params": {"x": 3}, "source": "tradelocker"}

    premier = registre.enregistrer([e1, e2], BARRE, chemin)
    assert [p["params"] for p in premier] == [{"x": 1}, {"x": 2}]
    second = registre.enregistrer([e3], BARRE, chemin)
    assert [p["params"] for p in second] == [{"x": 3}]
    troisieme = registre.enregistrer([e1, e1], BARRE, chemin)
    assert troisieme == [premier[0]]

    contenu = json.loads(chemin.read_text(encoding="utf-8"))
    assert [c["params"] for c in contenu] == [{"x": 1}, {"x": 2}, {"x": 3}]
    entree = contenu[0]
    assert entree["identite"] == registre.identite(a, {"x": 1}, "tradelocker")
    assert entree["strategie_id"] == "essai-1h"
    assert entree["famille"] == "Essai"
    assert entree["unite"] == "1h"
    assert entree["source"] == "tradelocker"
    assert entree["enregistre_le"]
    copie = chemin.parent / entree["module_source"]
    assert copie.read_bytes() == (tmp_path / "strat_a.py").read_bytes()

    # La copie survit à la retouche du fichier d'origine et rejoue l'ancienne version.
    _charger(tmp_path / "strat_a.py", "essai_registre_a2", retour="'sortie'")
    rejouee = registre.charger_strategie(entree, chemin.parent)
    assert rejouee.id == "essai-1h"
    assert rejouee.decider(None, {}, 0) is None


def test_registre_refuse_une_autre_version_de_barre(tmp_path):
    a = _charger(tmp_path / "strat_v.py", "essai_registre_v")
    with pytest.raises(ValueError):
        registre.enregistrer([{"strategie": a, "params": {}, "source": "tl"}], BARRE, tmp_path / "v1.json")


def test_essai_hors_registre_refuse(tmp_path):
    a = _charger(tmp_path / "strat_h.py", "essai_registre_h")
    chemin = tmp_path / "v3.json"
    connu = {"strategie": a, "params": {"x": 1}, "source": "tradelocker"}
    inconnu = {"strategie": a, "params": {"x": 9}, "source": "tradelocker"}
    registre.enregistrer([connu], BARRE, chemin)
    registre.verifier([connu], chemin)
    with pytest.raises(SystemExit, match="essais hors registre"):
        registre.verifier([connu, inconnu], chemin)
    with pytest.raises(SystemExit, match="essais hors registre"):
        registre.verifier([connu], tmp_path / "absent.json")


def test_identite_distingue_unite_et_classe(tmp_path):
    module = _module(tmp_path / "strat_u.py", "essai_registre_u")
    p, s = {"x": 1}, "tradelocker"
    assert registre.identite(module.Essai("1h"), p, s) != registre.identite(module.Essai("15min"), p, s)
    assert registre.identite(module.Essai("1h"), p, s) != registre.identite(module.Autre("1h"), p, s)

    chemin = tmp_path / "v3.json"
    essais = [{"strategie": module.Essai(u), "params": p, "source": s} for u in ("1j", "1h", "15min")]
    entrees = registre.enregistrer(essais, BARRE, chemin)
    assert [e["unite"] for e in entrees] == ["1j", "1h", "15min"]
    assert len(json.loads(chemin.read_text(encoding="utf-8"))) == 3
    assert len({e["module_source"] for e in entrees}) == 1
    registre.verifier(essais, chemin)


def test_copie_alteree_refusee(tmp_path):
    a = _charger(tmp_path / "strat_c.py", "essai_registre_c")
    chemin = tmp_path / "v3.json"
    (entree,) = registre.enregistrer([{"strategie": a, "params": {}, "source": "tl"}], BARRE, chemin)
    copie = tmp_path / entree["module_source"]
    copie.write_text(copie.read_text(encoding="utf-8") + "\n# retouche\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="copie de stratégie altérée"):
        registre.charger_strategie(entree, tmp_path)
