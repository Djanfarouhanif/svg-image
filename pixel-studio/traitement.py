"""Traitements d'image de Pixel Studio.

Une image est un tableau NumPy float64 de forme (hauteur, largeur, 4) : R, G, B, A.
Les valeurs peuvent être décimales (70.1) et dépasser 255 si on le demande.
"""
import csv
import io
import zipfile

import numpy as np
import vtracer
from PIL import Image

MAX_PIXELS = 25_000_000


def charger(data: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(data))
    if img.width * img.height > MAX_PIXELS:
        raise ValueError(f"Image trop grande (max {MAX_PIXELS:,} pixels)".replace(",", " "))
    return np.array(img.convert("RGBA"), dtype=np.float64)


def vers_png(tab: np.ndarray) -> bytes:
    arr = np.clip(np.rint(tab), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr, "RGBA").save(buf, "PNG")
    return buf.getvalue()


def ajouter(tab: np.ndarray, rgb, plafond=True) -> np.ndarray:
    """Ajoute (R, G, B) à chaque pixel. L'alpha n'est pas modifié."""
    out = tab.copy()
    out[..., :3] += np.array(rgb, dtype=np.float64)
    if plafond:
        out[..., :3] = np.clip(out[..., :3], 0, 255)
    return out


def _nombre(v) -> str:
    return f"{v:.6g}"


def _couleur_css(r, g, b) -> str:
    if all(v == int(v) and 0 <= v <= 255 for v in (r, g, b)):
        return f"#{int(r):02x}{int(g):02x}{int(b):02x}"
    return f"rgb({_nombre(r)},{_nombre(g)},{_nombre(b)})"


def vers_svg_pixels(tab: np.ndarray) -> str:
    """SVG pixel par pixel : un rectangle par suite de pixels identiques sur une ligne."""
    hauteur, largeur = tab.shape[:2]
    par_couleur = {}
    for y in range(hauteur):
        ligne = tab[y]
        change = np.any(ligne[1:] != ligne[:-1], axis=1)
        debuts = np.concatenate(([0], np.nonzero(change)[0] + 1))
        fins = np.concatenate((debuts[1:], [largeur]))
        for d, f in zip(debuts.tolist(), fins.tolist()):
            r, g, b, a = ligne[d].tolist()
            if a <= 0:
                continue
            par_couleur.setdefault((r, g, b, a), []).append((d, y, f - d))

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" height="{hauteur}" '
        f'viewBox="0 0 {largeur} {hauteur}" shape-rendering="crispEdges">'
    ]
    for (r, g, b, a), rects in par_couleur.items():
        opacite = "" if a >= 255 else f' fill-opacity="{a / 255:.3f}"'
        out.append(f'<g fill="{_couleur_css(r, g, b)}"{opacite}>')
        out.append("".join(f'<rect x="{x}" y="{y}" width="{w}" height="1"/>' for x, y, w in rects))
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out)


MODES = {"spline", "polygon", "none"}
HIERARCHIES = {"stacked", "cutout"}


def vectoriser(tab: np.ndarray, options: dict) -> str:
    """Vectorisation (contours lisses) avec vtracer."""
    mode = options.get("mode", "spline")
    hierarchie = options.get("hierarchical", "stacked")
    if mode not in MODES or hierarchie not in HIERARCHIES:
        raise ValueError("Option vtracer invalide")
    config = vtracer.Config(
        mode=mode,
        hierarchical=hierarchie,
        filter_speckle=int(options.get("filter_speckle", 4)),
        color_precision=int(options.get("color_precision", 6)),
        layer_difference=int(options.get("layer_difference", 16)),
        corner_threshold=int(options.get("corner_threshold", 60)),
        path_precision=int(options.get("path_precision", 2)),
    )
    return config.convert_bytes(vers_png(tab), "png")


def vers_csv(tab: np.ndarray) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["x", "y", "r", "g", "b", "a"])
    hauteur, largeur = tab.shape[:2]
    for y in range(hauteur):
        for x in range(largeur):
            r, g, b, a = tab[y, x].tolist()
            w.writerow((x, y, _nombre(r), _nombre(g), _nombre(b), _nombre(a)))
    return buf.getvalue().encode("utf-8")


def vers_npy(tab: np.ndarray) -> bytes:
    buf = io.BytesIO()
    np.save(buf, tab)
    return buf.getvalue()


def zipper(nom_fichier: str, contenu: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nom_fichier, contenu)
    return buf.getvalue()
