"""Reconstruit une image en SVG à partir de ses pixels.

Usage : python pixels_vers_svg.py image.png [sortie.svg]
Chaque pixel devient un carré coloré ; les pixels identiques consécutifs
sur une ligne sont fusionnés en un seul rectangle pour réduire la taille.
Dépendance : pip install pillow
"""
import sys
from pathlib import Path

from PIL import Image


def image_vers_svg(chemin_image, chemin_svg):
    img = Image.open(chemin_image).convert("RGBA")
    largeur, hauteur = img.size
    px = img.load()

    # Un groupe par couleur => un seul attribut fill par couleur.
    par_couleur = {}
    for y in range(hauteur):
        x = 0
        while x < largeur:
            r, g, b, a = px[x, y]
            debut = x
            while x < largeur and px[x, y] == (r, g, b, a):
                x += 1
            if a == 0:
                continue  # pixel totalement transparent : rien à dessiner
            par_couleur.setdefault((r, g, b, a), []).append((debut, y, x - debut))

    with open(chemin_svg, "w", encoding="utf-8") as f:
        f.write(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" '
            f'height="{hauteur}" viewBox="0 0 {largeur} {hauteur}" '
            f'shape-rendering="crispEdges">\n'
        )
        for (r, g, b, a), rects in par_couleur.items():
            opacite = "" if a == 255 else f' fill-opacity="{a / 255:.3f}"'
            f.write(f'<g fill="#{r:02x}{g:02x}{b:02x}"{opacite}>')
            f.write(
                "".join(
                    f'<rect x="{x}" y="{y}" width="{w}" height="1"/>'
                    for x, y, w in rects
                )
            )
            f.write("</g>\n")
        f.write("</svg>\n")

    nb_rects = sum(len(v) for v in par_couleur.values())
    print(f"{largeur} x {hauteur} = {largeur * hauteur:,} pixels".replace(",", " "))
    print(f"{len(par_couleur)} couleurs, {nb_rects} rectangles")
    print(f"SVG écrit : {chemin_svg}")


def main():
    if len(sys.argv) < 2:
        entree = input("Chemin de l'image : ").strip().strip('"')
    else:
        entree = sys.argv[1]
    sortie = sys.argv[2] if len(sys.argv) > 2 else str(Path(entree).with_suffix(".svg"))
    image_vers_svg(entree, sortie)


if __name__ == "__main__":
    main()
