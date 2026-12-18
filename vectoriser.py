"""Vectorise une image (contours lisses) en SVG avec vtracer.

Usage : python vectoriser.py image.png [sortie.svg]
Dépendance : pip install vtracer
"""
import sys
from pathlib import Path

import vtracer


def vectoriser(chemin_image, chemin_svg):
    config = vtracer.Config(
        mode="spline",          # "spline" (lisse), "polygon" ou "none"
        hierarchical="stacked", # "stacked" ou "cutout"
        filter_speckle=4,       # ignore les taches de moins de N pixels
        color_precision=6,      # précision des couleurs (1-8)
        layer_difference=16,    # écart minimum entre deux couches de couleur
        corner_threshold=60,    # angle à partir duquel un coin est conservé
        length_threshold=4.0,
        max_iterations=10,
        splice_threshold=45,
        path_precision=2,
    )
    config.convert_file(str(chemin_image), str(chemin_svg))
    taille = Path(chemin_svg).stat().st_size
    print(f"SVG vectorisé écrit : {chemin_svg} ({taille / 1024:.1f} Ko)")


def main():
    if len(sys.argv) < 2:
        entree = input("Chemin de l'image : ").strip().strip('"')
    else:
        entree = sys.argv[1]
    sortie = (
        sys.argv[2]
        if len(sys.argv) > 2
        else str(Path(entree).with_name(Path(entree).stem + ".vector.svg"))
    )
    vectoriser(entree, sortie)


if __name__ == "__main__":
    main()
