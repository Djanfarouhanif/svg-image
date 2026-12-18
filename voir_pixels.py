"""Affiche la valeur (R, G, B, A) des pixels d'une image.

Usage :
  python voir_pixels.py image.png                  -> les 10x10 premiers pixels
  python voir_pixels.py image.png x y              -> un seul pixel
  python voir_pixels.py image.png x y largeur haut -> une zone
  python voir_pixels.py image.png --csv [sortie.csv] -> tous les pixels dans un fichier
Dépendance : pip install pillow
"""
import csv
import sys
from pathlib import Path

from PIL import Image


def afficher_zone(px, x0, y0, w, h, largeur, hauteur):
    x1, y1 = min(x0 + w, largeur), min(y0 + h, hauteur)
    for y in range(y0, y1):
        for x in range(x0, x1):
            print(f"({x:>4},{y:>4}) -> {px[x, y]}")


def exporter_csv(img, chemin):
    px = img.load()
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["x", "y", "r", "g", "b", "a"])
        for y in range(img.height):
            for x in range(img.width):
                w.writerow((x, y, *px[x, y]))
    print(f"{img.width * img.height:,} pixels écrits dans {chemin}".replace(",", " "))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    img = Image.open(sys.argv[1]).convert("RGBA")
    args = sys.argv[2:]
    print(f"Image : {img.width} x {img.height}")

    if args and args[0] == "--csv":
        sortie = args[1] if len(args) > 1 else str(Path(sys.argv[1]).with_suffix(".csv"))
        exporter_csv(img, sortie)
        return

    nombres = [int(a) for a in args]
    x, y = (nombres + [0, 0])[:2]
    w, h = (nombres[2:4] + [1, 1])[:2] if len(nombres) >= 2 else (10, 10)
    afficher_zone(img.load(), x, y, w, h, img.width, img.height)


if __name__ == "__main__":
    main()
