"""Écrit un tableau .npy (valeurs décimales) en SVG, en gardant les décimales.

Usage : python npy_vers_svg.py image.plus.npy [sortie.svg]
Chaque couleur est écrite en rgb(70.1,25.1,68.1). Les pixels identiques
consécutifs d'une ligne sont fusionnés en un rectangle.
Dépendance : pip install numpy
"""
import sys
from pathlib import Path

import numpy as np


def fmt(v):
    return f"{v:.6g}"


def npy_vers_svg(chemin_npy, chemin_svg):
    tab = np.load(chemin_npy)
    hauteur, largeur = tab.shape[:2]

    par_couleur = {}
    for y in range(hauteur):
        ligne = tab[y]
        # indices où la valeur change d'un pixel au suivant
        change = np.any(ligne[1:] != ligne[:-1], axis=1)
        debuts = np.concatenate(([0], np.nonzero(change)[0] + 1))
        fins = np.concatenate((debuts[1:], [largeur]))
        for d, f in zip(debuts, fins):
            r, g, b, a = ligne[d]
            if a == 0:
                continue
            par_couleur.setdefault((r, g, b, a), []).append((int(d), y, int(f - d)))

    with open(chemin_svg, "w", encoding="utf-8") as fh:
        fh.write(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" '
            f'height="{hauteur}" viewBox="0 0 {largeur} {hauteur}" '
            f'shape-rendering="crispEdges">\n'
        )
        for (r, g, b, a), rects in par_couleur.items():
            opacite = "" if a == 255 else f' fill-opacity="{a / 255:.3f}"'
            fh.write(f'<g fill="rgb({fmt(r)},{fmt(g)},{fmt(b)})"{opacite}>')
            fh.write("".join(
                f'<rect x="{x}" y="{y}" width="{w}" height="1"/>' for x, y, w in rects
            ))
            fh.write("</g>\n")
        fh.write("</svg>\n")

    print(f"{len(par_couleur)} couleurs, SVG écrit : {chemin_svg}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    entree = sys.argv[1]
    sortie = sys.argv[2] if len(sys.argv) > 2 else str(Path(entree).with_suffix(".svg"))
    npy_vers_svg(entree, sortie)


if __name__ == "__main__":
    main()
