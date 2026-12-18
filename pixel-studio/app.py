"""Pixel Studio : serveur local.

Lancer :  python app.py   puis ouvrir http://127.0.0.1:5000
Dépendances : pip install -r requirements.txt
"""
import uuid
from collections import OrderedDict
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

import traitement as t

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024

MAX_VERSIONS = 12
VERSIONS = OrderedDict()  # id -> {"tab", "label", "nom"}


def resume(vid):
    v = VERSIONS[vid]
    h, w = v["tab"].shape[:2]
    return {"id": vid, "label": v["label"], "nom": v["nom"],
            "largeur": w, "hauteur": h, "pixels": w * h}


def ajouter_version(tab, label, nom):
    vid = uuid.uuid4().hex[:8]
    VERSIONS[vid] = {"tab": tab, "label": label, "nom": nom}
    while len(VERSIONS) > MAX_VERSIONS:
        VERSIONS.popitem(last=False)
    return vid


def version_ou_404(vid):
    v = VERSIONS.get(vid)
    if v is None:
        raise KeyError("Image introuvable (le serveur a peut-être redémarré) : rechargez-la.")
    return v


@app.errorhandler(Exception)
def erreur(e):
    code = 404 if isinstance(e, KeyError) else 400 if isinstance(e, (ValueError, OSError)) else 500
    message = e.args[0] if e.args else str(e)
    return jsonify(erreur=str(message)), code


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/api/upload")
def upload():
    f = request.files.get("fichier")
    if f is None:
        raise ValueError("Aucun fichier reçu")
    tab = t.charger(f.read())
    nom = Path(f.filename or "image").stem
    return jsonify(resume(ajouter_version(tab, "Original", nom)))


@app.get("/api/png/<vid>")
def png(vid):
    return Response(t.vers_png(version_ou_404(vid)["tab"]), mimetype="image/png")


@app.get("/api/pixel/<vid>")
def pixel(vid):
    tab = version_ou_404(vid)["tab"]
    x, y = request.args.get("x", type=int), request.args.get("y", type=int)
    if x is None or y is None or not (0 <= y < tab.shape[0] and 0 <= x < tab.shape[1]):
        raise ValueError("Coordonnées hors de l'image")
    r, g, b, a = tab[y, x].tolist()
    return jsonify(x=x, y=y, r=r, g=g, b=b, a=a)


@app.post("/api/ajouter")
def ajouter():
    d = request.get_json(force=True)
    v = version_ou_404(d["id"])
    rgb = [float(d.get(c, 0)) for c in ("r", "g", "b")]
    tab = t.ajouter(v["tab"], rgb, bool(d.get("plafond", True)))
    joli = ",".join(f"{c:g}" for c in rgb)
    label = f"{'+' if all(c >= 0 for c in rgb) else ''}({joli})"
    vid = ajouter_version(tab, label, v["nom"])
    return jsonify(resume(vid))


EXPORTS = {
    # kind: (suffixe, extension, mimetype)
    "png": ("", "png", "image/png"),
    "svg-pixels": (".pixels", "svg", "image/svg+xml"),
    "vectoriser": (".vector", "svg", "image/svg+xml"),
    "csv": ("", "csv", "text/csv"),
    "npy": ("", "npy", "application/octet-stream"),
}


@app.post("/api/export/<kind>")
def exporter(kind):
    if kind not in EXPORTS:
        raise ValueError("Export inconnu")
    d = request.get_json(force=True)
    v = version_ou_404(d["id"])
    tab = v["tab"]
    if kind == "png":
        contenu = t.vers_png(tab)
    elif kind == "svg-pixels":
        contenu = t.vers_svg_pixels(tab).encode("utf-8")
    elif kind == "vectoriser":
        contenu = t.vectoriser(tab, d.get("options", {})).encode("utf-8")
    elif kind == "csv":
        contenu = t.vers_csv(tab)
    else:
        contenu = t.vers_npy(tab)

    suffixe, ext, mime = EXPORTS[kind]
    base = v["nom"] + ("" if v["label"] == "Original" else ".modifie") + suffixe
    nom = f"{base}.{ext}"
    if d.get("zip"):
        contenu, mime, nom = t.zipper(nom, contenu), "application/zip", f"{base}.zip"
    rep = Response(contenu, mimetype=mime)
    rep.headers["X-Filename"] = nom
    rep.headers["Access-Control-Expose-Headers"] = "X-Filename"
    return rep


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
