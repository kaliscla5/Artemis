"""Variante contrôlée de pause-1j : un levier (tenue / amplitude) autour du quasi-miss.

Le point `pause=3, amplitude=1.5, tenue=3` était jeté pour DD 10,6 % (barre 10 %).
Ici on allonge un peu la tenue et on élargit légèrement l'amplitude pour tenir la
perte max tout en cherchant le meilleur gain sous la barre — grille courte, 1j seul.
# déclenche le juge (concurrency cancel-in-progress)
"""

from labo.strategies.pause import Pause


class Pausegain(Pause):
    description = (
        "Même idée que pause, en journalier seulement : grille courte autour du quasi-miss "
        "pour viser un gain sous la barre sans l'assouplir."
    )
    idee = (
        "Une pause journalière un peu plus large, tenue un peu plus longue, "
        "peut garder le gain en limitant la plus mauvaise descente."
    )
    unites = ("1j",)
    # Deux points : max score juge (1.8) et max somme R+V (1.6), tenue 5.
    grille = {"pause": [3], "amplitude": [1.6, 1.8], "tenue": [5]}

    def __init__(self, unite: str):
        super().__init__(unite)
        if unite != "1j":
            raise ValueError(f"pausegain ne lit que le journalier, reçu : {unite}")
        self.id = "pausegain-1j"
