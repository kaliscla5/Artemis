"""Découvre les familles de stratégies de ce dossier et en rend une instance par unité déclarée."""

import importlib
import pkgutil

import labo.strategies as paquet
from labo.strategies.base import Strategie

_HORS_FAMILLES = {"base", "catalogue"}


def _sous_classes(classe):
    for fille in classe.__subclasses__():
        yield fille
        yield from _sous_classes(fille)


def catalogue() -> list[Strategie]:
    for module in pkgutil.iter_modules(paquet.__path__):
        if module.name not in _HORS_FAMILLES:
            importlib.import_module(f"{paquet.__name__}.{module.name}")
    familles = {
        c for c in _sous_classes(Strategie)
        if c.unites and c.__module__.startswith(paquet.__name__ + ".")
    }
    return [
        famille(unite)
        for famille in sorted(familles, key=lambda c: c.__name__)
        for unite in famille.unites
    ]
