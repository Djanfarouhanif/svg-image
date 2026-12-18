"""Ajoute une couleur (R,G,B) à chaque pixel d'une image.

Usage : python ajouter_valeur.py image.png [R,G,B] [sortie.png]
Exemples : 255,0,0  -> ajoute 255 au rouge (le pixel (70,25,68) devient (255,25,68))
           1         -> ajoute 1 aux trois canaux (1,1,1)
Chaque canal est plafonné à 255 (et à 0 si la valeur est négative).
Le canal alpha n'est pas modifié.
Dépendance : pip install pillow
"""
import sys
from pathlib import Path

from PIL import Image


def lire_valeur(texte):
    """'255,0,0' -> (255, 0, 0) ; '1' -> (1, 1, 1) ; '(255, 0, 0)' accepté."""
    parties = [int(x) for x in texte.strip("() ").replace(" ", "").split(",")]
    if len(parties) == 1:
        parties *= 3
    if len(parties) != 3:
        raise ValueError("Donnez 1 ou 3 valeurs, ex : 255,0,0")
    return tuple(parties)


def ajouter_valeur(chemin_image, valeur, chemin_sortie):
    img = Image.open(chemin_image).convert("RGBA")
    r, g, b, a = img.split()

    canaux = []
    for canal, v in zip((r, g, b), valeur):
        table = [min(255, max(0, i + v)) for i in range(256)]
        canaux.append(canal.point(table))
    r, g, b = canaux

    Image.merge("RGBA", (r, g, b, a)).save(chemin_sortie)
    print(f"{valeur} ajouté à chaque pixel ({img.width * img.height:,} pixels)"
          .replace(",", " "))
    print(f"Image écrite : {chemin_sortie}")


def main():
    if len(sys.argv) < 2:
        entree = input("Chemin de l'image : ").strip().strip('"')
    else:
        entree = sys.argv[1]
    valeur = lire_valeur(sys.argv[2]) if len(sys.argv) > 2 else (1, 1, 1)
    sortie = (
        sys.argv[3]
        if len(sys.argv) > 3
        else str(Path(entree).with_name(Path(entree).stem + ".plus.png"))
    )
    ajouter_valeur(entree, valeur, sortie)


if __name__ == "__main__":
    main()
