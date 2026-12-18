"""Ajoute une valeur décimale (ex. 0.1) à chaque pixel, sans arrondi.

Usage : python ajouter_decimal.py image.png [valeur] [sortie.npy]
Un PNG ne peut pas stocker 70.1 : le résultat est donc un tableau NumPy
(.npy) de forme (hauteur, largeur, 4) en décimaux, canaux R, G, B, A.
La valeur est ajoutée à R, G et B (pas de plafond à 255). A n'est pas modifié.

Relire le résultat :
    import numpy as np
    t = np.load("image.plus.npy"); print(t[300, 400])
Dépendances : pip install pillow numpy
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def ajouter_decimal(chemin_image, valeur, chemin_sortie):
    img = Image.open(chemin_image).convert("RGBA")
    tab = np.asarray(img, dtype=np.float64)
    tab[..., :3] += valeur
    np.save(chemin_sortie, tab)
    print(f"+{valeur} ajouté à R, G, B de chaque pixel, sans arrondi")
    print(f"Exemple pixel central : {tab[img.height // 2, img.width // 2]}")
    print(f"Fichier écrit : {chemin_sortie}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    entree = sys.argv[1]
    valeur = float(sys.argv[2]) if len(sys.argv) > 2 else 0.1
    sortie = (
        sys.argv[3]
        if len(sys.argv) > 3
        else str(Path(entree).with_name(Path(entree).stem + ".plus.npy"))
    )
    ajouter_decimal(entree, valeur, sortie)


if __name__ == "__main__":
    main()
