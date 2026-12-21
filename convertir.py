"""Transforme en une commande des images ou des documents en SVG propres.

Usage : python convertir.py fichier_ou_dossier [...] [-o sortie] [-v verif]
Entrées : png, jpg, webp, bmp, gif, pdf, docx, pptx, xlsx, odt, odp, dossier.

Pour chaque image : agrandissement, réduction à une palette franche,
vectorisation, puis comparaison du rendu avec l'original. Le meilleur des
réglages essayés est gardé. Le dossier de sortie ne contient que les SVG.
Le dossier de vérification (par défaut <sortie>-verif) contient :
  <nom>.verif.png  original | rendu du SVG | différences (en rouge)
  rapport.csv      score, nombre de couleurs et poids de chaque SVG
Dépendances : pip install -r requirements.txt
"""
import argparse
import csv
import hashlib
import io
import itertools
import re
import shutil
import sys
import zipfile
from pathlib import Path

import numpy as np
import resvg_py
import vtracer
from PIL import Image

IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
BUREAUTIQUE = {".docx", ".pptx", ".xlsx", ".odt", ".odp"}
COTE_TRAVAIL = 2400  # grand côté visé avant traçage
# (distance de fusion des couleurs, part minimale d'une couleur)
REGLAGES = [(40, 0.004), (26, 0.0015), (14, 0.0005)]


# ---------- lecture des entrées ----------

def ouvrir(donnees):
    return Image.open(io.BytesIO(donnees)).convert("RGBA")


def images_de(chemin):
    """Produit (nom, image) pour une image ou un document."""
    ext = chemin.suffix.lower()
    if ext in IMAGES:
        yield chemin.stem, ouvrir(chemin.read_bytes())
    elif ext in BUREAUTIQUE:
        with zipfile.ZipFile(chemin) as z:
            medias = [n for n in z.namelist()
                      if Path(n).suffix.lower() in IMAGES
                      and ("media/" in n or n.startswith("Pictures/"))]
            for n in medias:
                yield f"{chemin.stem}.{Path(n).stem}", ouvrir(z.read(n))
    elif ext == ".pdf":
        import pymupdf
        with pymupdf.open(chemin) as doc:
            vus = set()
            for page in doc:
                for i, (xref, masque, *_) in enumerate(page.get_images(full=True), 1):
                    if xref in vus:
                        continue
                    vus.add(xref)
                    pix = pymupdf.Pixmap(doc, xref)
                    if pix.colorspace and pix.colorspace.n > 3:
                        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                    if masque:  # transparence stockée à part dans le PDF
                        pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, masque))
                    yield f"{chemin.stem}.p{page.number + 1}-{i}", ouvrir(pix.tobytes("png"))
    else:
        print(f"  ignoré (format non géré) : {chemin.name}")


def fichiers(entrees):
    for e in map(Path, entrees):
        if e.is_dir():
            yield from sorted(f for f in e.iterdir()
                              if f.suffix.lower() in IMAGES | BUREAUTIQUE | {".pdf"})
        elif e.exists():
            yield e
        else:
            print(f"  introuvable : {e}")


# ---------- traitement ----------

def palette(img, fusion, part_min, tous=False):
    """Couleurs franches de l'image, en ignorant les pixels d'anticrénelage."""
    a = np.asarray(img, dtype=np.int16)
    rgb, opaque = a[..., :3], a[..., 3] > 200
    ecart = np.zeros(opaque.shape, dtype=np.int16)
    for axe in (0, 1):
        for sens in (1, -1):
            ecart = np.maximum(ecart, np.abs(rgb - np.roll(rgb, sens, axe)).max(axis=2))
    plats = rgb[opaque & (ecart < 12)]
    if tous:  # petites images : les détails colorés n'ont aucune zone unie
        plats = rgb[opaque]
    if len(plats) < 50:
        plats = rgb[a[..., 3] > 0]
    if not len(plats):
        raise ValueError("image entièrement transparente")

    # regroupement par pas de 8, puis fusion des teintes proches
    _, inverse, nombres = np.unique(plats // 8, axis=0, return_inverse=True, return_counts=True)
    moyennes = np.stack([np.bincount(inverse.ravel(), plats[:, c]) for c in range(3)], 1)
    moyennes /= nombres[:, None]
    gardees = []
    for i in np.argsort(-nombres):
        couleur, part = moyennes[i], nombres[i] / len(plats)
        distance = min((np.linalg.norm(couleur - g) for g in gardees), default=999)
        # un petit détail très différent des autres couleurs est conservé
        if distance > fusion and (part >= part_min or (distance > 90 and part >= part_min / 8)):
            gardees.append(couleur)
        if len(gardees) == 48:
            break
    return np.rint(gardees or [moyennes[np.argmax(nombres)]]).astype(np.int32)


def preparer(img, couleurs):
    """Agrandit l'image puis ramène chaque pixel à la palette (bords nets)."""
    facteur = max(1.0, min(8.0, COTE_TRAVAIL / max(img.size)))
    taille = (round(img.width * facteur), round(img.height * facteur))
    a = np.array(img.resize(taille, Image.LANCZOS))
    plat = a[..., :3].reshape(-1, 3).astype(np.int32)
    indices = np.empty(len(plat), dtype=np.uint8)
    for d in range(0, len(plat), 200_000):
        bloc = plat[d:d + 200_000]
        distances = ((bloc[:, None, :] - couleurs[None, :, :]) ** 2).sum(axis=2)
        indices[d:d + 200_000] = distances.argmin(axis=1)
    out = np.zeros_like(a)
    visible = a[..., 3] >= 128
    out[..., :3][visible] = couleurs[indices.reshape(visible.shape)][visible]
    out[..., 3][visible] = 255
    return Image.fromarray(out, "RGBA")


def tracer(prete, taille_origine):
    tampon = io.BytesIO()
    prete.save(tampon, "PNG")
    config = vtracer.Config(
        mode="spline", hierarchical="stacked", filter_speckle=8, color_precision=8,
        layer_difference=1, corner_threshold=60, length_threshold=4.0,
        splice_threshold=45, path_precision=1,
    )
    svg = config.convert_bytes(tampon.getvalue(), "png")
    # taille d'affichage = celle de l'original, coordonnées dans le viewBox
    w, h = taille_origine
    return re.sub(
        r'(<svg\b[^>]*?)\swidth="\d+"\s+height="\d+"',
        rf'\1 width="{w}" height="{h}" viewBox="0 0 {prete.width} {prete.height}"',
        svg, count=1)


def sur_blanc_et_gris(img):
    """Aplatit sur deux fonds pour que les zones blanches et la transparence comptent."""
    rendus = []
    for fond in ((255, 255, 255, 255), (90, 90, 90, 255)):
        base = Image.new("RGBA", img.size, fond)
        base.alpha_composite(img)
        rendus.append(np.asarray(base.convert("RGB"), dtype=np.int16))
    return np.stack(rendus)


def comparer(img, svg):
    """(score sur 100, rendu, carte des différences)."""
    rendu = ouvrir(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=img.width, height=img.height)))
    if rendu.size != img.size:
        rendu = rendu.resize(img.size, Image.LANCZOS)
    ecart = np.abs(sur_blanc_et_gris(img) - sur_blanc_et_gris(rendu)).max(axis=(0, 3))
    faux = ecart > 40
    visibles = max(1, int((np.asarray(img)[..., 3] > 0).sum()))
    score = max(0.0, 100 * (1 - faux.sum() / visibles))
    carte = np.array(img.convert("L").convert("RGB"))
    carte = (carte // 3 + 170).astype(np.uint8)
    carte[faux] = (220, 0, 0)
    return score, rendu, Image.fromarray(carte)


def planche(img, rendu, carte, chemin):
    w, h = img.size
    out = Image.new("RGB", (w * 3 + 20, h), (90, 90, 90))
    out.paste(img, (0, 0), img)
    out.paste(rendu, (w + 10, 0), rendu)
    out.paste(carte, (2 * w + 20, 0))
    out.thumbnail((2400, 2400))
    out.save(chemin)


def convertir(img):
    essais = []
    deja = set()
    for (fusion, part_min), tous in itertools.product(REGLAGES, (False, True)):
        couleurs = palette(img, fusion, part_min, tous)
        cle = couleurs.tobytes()
        if cle in deja:
            continue
        deja.add(cle)
        svg = tracer(preparer(img, couleurs), img.size)
        score, rendu, carte = comparer(img, svg)
        essais.append((score, len(couleurs), svg, rendu, carte))
    # le plus simple parmi ceux qui sont à moins d'un demi-point du meilleur
    meilleur = max(e[0] for e in essais)
    return min((e for e in essais if e[0] >= meilleur - 0.5), key=lambda e: len(e[2]))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("entrees", nargs="+")
    p.add_argument("-o", "--sortie", default="sortie")
    p.add_argument("-v", "--verif", help="dossier des .verif.png et du rapport")
    args = p.parse_args()

    dossier = Path(args.sortie)
    dossier.mkdir(parents=True, exist_ok=True)
    verif = Path(args.verif or f"{args.sortie.rstrip('/' + chr(92))}-verif")
    verif.mkdir(parents=True, exist_ok=True)
    lignes, faits, noms, erreurs = [], {}, set(), 0
    for f in fichiers(args.entrees):
        try:
            for nom, img in images_de(f):
                empreinte = hashlib.sha1(img.tobytes() + str(img.size).encode()).digest()
                if min(img.size) < 16:
                    print(f"  ignoré (trop petit) : {nom}")
                    continue
                base, n = nom, 2
                while nom.lower() in noms:
                    nom, n = f"{base}-{n}", n + 1
                noms.add(nom.lower())

                # même image sous un autre nom : on réutilise le calcul
                if empreinte not in faits:
                    faits[empreinte] = convertir(img)
                score, nb, svg, rendu, carte = faits[empreinte]
                cible = dossier / f"{nom}.svg"
                cible.write_text(svg, encoding="utf-8")
                planche(img, rendu, carte, verif / f"{nom}.verif.png")
                ko = cible.stat().st_size / 1024
                avis = "ok" if score >= 97 else "à vérifier"
                lignes.append((nom, f"{img.width}x{img.height}", nb, f"{score:.1f}", f"{ko:.0f}", avis))
                print(f"  {nom} : score {score:.1f}, {nb} couleurs, {ko:.0f} Ko, {avis}")
        except Exception as e:  # un fichier abîmé ne doit pas arrêter le lot
            erreurs += 1
            print(f"  ÉCHEC {f.name} : {e}")

    # les SVG déjà présents dans un dossier sont repris tels quels
    # (ils remplacent la version tracée d'une image de même nom)
    repris = set()
    for d in map(Path, args.entrees):
        if d.is_dir() and d.resolve() != dossier.resolve():
            for f in d.glob("*.svg"):
                shutil.copyfile(f, dossier / f.name)
                repris.add(f.stem.lower())
    lignes = [l for l in lignes if l[0].lower() not in repris]
    if repris:
        print(f"{len(repris)} SVG d'origine repris tels quels")

    with open(verif / "rapport.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["nom", "pixels", "couleurs", "score", "ko", "avis"])
        w.writerows(lignes)
    print(f"{len(lignes)} SVG dans {dossier.resolve()}, {erreurs} échec(s)")
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
