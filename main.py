"""Affiche le nombre de pixels d'une image.

Usage : python main.py chemin/vers/image.png
Dépendance : pip install pillow
(Les fichiers .svg sont lus via leurs attributs width/height/viewBox.)
"""
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image


def dimensions_svg(chemin):
    racine = ET.parse(chemin).getroot()

    def valeur(attr):
        m = re.match(r"\s*([\d.]+)", racine.get(attr, ""))
        return float(m.group(1)) if m else None

    largeur, hauteur = valeur("width"), valeur("height")
    if largeur is None or hauteur is None:
        vb = racine.get("viewBox")
        if not vb:
            raise ValueError("SVG sans width/height ni viewBox")
        _, _, largeur, hauteur = map(float, re.split(r"[\s,]+", vb.strip()))
    return int(largeur), int(hauteur)


def dimensions(chemin):
    if chemin.lower().endswith(".svg"):
        return dimensions_svg(chemin)
    with Image.open(chemin) as img:
        return img.size


def main():
    if len(sys.argv) < 2:
        chemin = input("Chemin de l'image : ").strip().strip('"')
    else:
        chemin = sys.argv[1]

    largeur, hauteur = dimensions(chemin)
    print(f"Dimensions : {largeur} x {hauteur}")
    print(f"Nombre de pixels : {largeur * hauteur:,}".replace(",", " "))


if __name__ == "__main__":
    main()
