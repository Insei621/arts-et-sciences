# Module de traitement : niveaux de gris et couleurs des cases
#
# Utilisé par 3_hanzi.py (image finale) et par interface.py (aperçu en direct).
# Les réglages sont enregistrés dans sortie/reglages.json.
#
# Traitement du gris, dans cet ordre :
#   1. égalisation      : répartit les gris pour utiliser toute la gamme (0 = non, 1 = totale)
#   2. écrêtage         : étire le contraste en ignorant x % des pixels les plus clairs/foncés
#   3. contraste local  : renforce les différences entre une zone et son voisinage
#   4. netteté          : renforce les contours fins
#   5. luminosité, contraste, gamma (gamma > 1 éclaircit les gris moyens)
#   6. inverser         : le clair devient foncé et inversement
#   7. masque du sujet (peint dans l'interface, entree/masques/<image>.png) :
#        atténuer le décor  : éclaircit tout ce qui est hors du masque
#        renforcer le sujet : assombrit ce qui est dans le masque
#
# Option "couleur seulement sur le sujet" : le décor reste en noir.
#
# Modes de couleur des caractères :
#   noir       : tout en noir
#   moyenne    : couleur moyenne de la case
#   dominante  : couleur la plus fréquente de la case
#   vive       : couleur moyenne plus saturée et assez foncée pour rester lisible
#   palette    : image réduite à quelques couleurs (effet affiche)
import colorsys
import csv
import json
import os
from PIL import Image, ImageFilter, ImageOps
from parametres import CASES, REGLAGES, MASQUES, image

DEFAUT = {
    "egalisation": 0.0,     # 0 ... 1
    "ecretage": 0.5,        # % (0 ... 10)
    "contraste_local": 0.0,  # 0 ... 3
    "nettete": 0.0,         # 0 ... 3
    "luminosite": 0,        # -100 ... 100
    "contraste": 1.0,       # 0.3 ... 3
    "gamma": 1.0,           # 0.3 ... 3
    "inverser": False,
    "attenuer_decor": 0.0,  # 0 ... 1 (1 = décor tout blanc)
    "renforcer_sujet": 0.0,  # 0 ... 1 (1 = sujet tout noir)
    "couleur_sujet_seul": False,
    "couleur": "noir",      # noir, moyenne, dominante, vive, palette
    "vivacite": 1.6,        # saturation du mode "vive" (1 = inchangée)
    "clarte_max": 0.5,      # mode "vive" : clarté max (0 noir ... 1 blanc)
    "colonnes": 160,        # découpage de l'image (changé via l'interface, relance 2_cases.py)
}
MODES_COULEUR = ("noir", "moyenne", "dominante", "vive", "palette")


def charger_reglages():
    r = dict(DEFAUT)
    try:
        with open(REGLAGES, encoding="utf-8") as f:
            r.update(json.load(f))
    except (OSError, ValueError):
        pass
    return r


def enregistrer_reglages(r):
    with open(REGLAGES, "w", encoding="utf-8") as f:
        json.dump({k: r.get(k, v) for k, v in DEFAUT.items()}, f, indent=2, ensure_ascii=False)


def lire_cases():
    """cases.csv -> (cols, lignes, liste de cases rangées ligne par ligne)."""
    with open(CASES, encoding="utf-8", newline="") as f:
        cases = list(csv.DictReader(f))
    if "gris" not in cases[0]:
        raise SystemExit("cases.csv est d'une ancienne version : relance python 2_cases.py")
    cols = max(int(k["col"]) for k in cases) + 1
    lignes = max(int(k["ligne"]) for k in cases) + 1
    cases.sort(key=lambda k: (int(k["ligne"]), int(k["col"])))
    return cols, lignes, cases


def chemin_masque(nom_image=None):
    return os.path.join(MASQUES, (nom_image or os.path.basename(image())) + ".png")


def charger_masque(cols, lignes, nom_image=None):
    """Masque du sujet : liste de booléens (une par case), ou None s'il n'y en a pas."""
    try:
        m = Image.open(chemin_masque(nom_image)).convert("L")
    except OSError:
        return None
    if m.size != (cols, lignes):  # grille changée depuis : on adapte le masque
        m = m.resize((cols, lignes), Image.NEAREST)
    return [v >= 128 for v in m.getdata()]


def enregistrer_masque(masque, cols, lignes, nom_image=None):
    """Enregistre le masque en PNG (blanc = sujet) ; un masque vide est supprimé."""
    chemin = chemin_masque(nom_image)
    if not any(masque):
        if os.path.exists(chemin):
            os.remove(chemin)
        return
    os.makedirs(MASQUES, exist_ok=True)
    m = Image.new("L", (cols, lignes))
    m.putdata([255 if v else 0 for v in masque])
    m.save(chemin)


def appliquer_masque(noirceurs, masque, r):
    if not masque or not any(masque):
        return noirceurs
    att, ren = float(r["attenuer_decor"]), float(r["renforcer_sujet"])
    return [round(n + (255 - n) * ren) if sujet else round(n * (1 - att))
            for n, sujet in zip(noirceurs, masque)]


def traiter_gris(cols, lignes, cases, r, etapes=None):
    """Applique le traitement et renvoie la noirceur de chaque case (0 blanc ... 255 noir).
    etapes : liste à laquelle ajouter (nom, image) après chaque étape appliquée."""
    noter = (lambda nom, im: etapes.append((nom, im.copy()))) if etapes is not None else (lambda *a: None)
    im = Image.new("L", (cols, lignes))
    im.putdata([int(k["gris"]) for k in cases])
    noter("cases", im)

    if r["egalisation"] > 0:
        im = Image.blend(im, ImageOps.equalize(im), min(float(r["egalisation"]), 1))
        noter("egalisation", im)
    im = ImageOps.autocontrast(im, cutoff=float(r["ecretage"]))
    noter("ecretage", im)
    if r["contraste_local"] > 0:
        im = im.filter(ImageFilter.UnsharpMask(radius=6, percent=int(r["contraste_local"] * 100), threshold=0))
        noter("contraste_local", im)
    if r["nettete"] > 0:
        im = im.filter(ImageFilter.UnsharpMask(radius=1, percent=int(r["nettete"] * 100), threshold=0))
        noter("nettete", im)

    lum, cont, gam = float(r["luminosite"]) / 255, float(r["contraste"]), float(r["gamma"])

    def courbe(v):
        v = (v / 255 - 0.5) * cont + 0.5 + lum
        v = min(max(v, 0), 1) ** (1 / gam)
        return round(v * 255)

    if (lum, cont, gam) != (0, 1, 1):
        im = im.point([courbe(v) for v in range(256)])
        noter("luminosite_contraste_gamma", im)
    if r["inverser"]:
        im = ImageOps.invert(im)
        noter("inversion", im)
    return [255 - v for v in im.getdata()]


def vive(hexa, vivacite, clarte_max):
    rgb = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    h, l, s = colorsys.rgb_to_hls(*rgb)
    s = min(s * vivacite, 1)
    l = min(l, clarte_max)
    r, g, b = (round(c * 255) for c in colorsys.hls_to_rgb(h, l, s))
    return f"#{r:02x}{g:02x}{b:02x}"


def couleurs(cases, r, masque=None):
    mode = r["couleur"]
    if mode == "noir" or mode not in MODES_COULEUR:
        return ["#000000"] * len(cases)
    if mode == "vive":
        liste = [vive(k["moyenne"], float(r["vivacite"]), float(r["clarte_max"])) for k in cases]
    else:
        liste = [k[mode] for k in cases]
    if r["couleur_sujet_seul"] and masque and any(masque):
        liste = [c if sujet else "#000000" for c, sujet in zip(liste, masque)]
    return liste


def traiter(r=None, masque=None, etapes=None):
    """Tout en un : renvoie cols, lignes, cases, noirceurs, couleurs.
    masque : liste de booléens fournie par l'aperçu, sinon le masque enregistré.
    etapes : liste à remplir avec (nom, image cols x lignes) de chaque étape."""
    r = r or charger_reglages()
    cols, lignes, cases = lire_cases()
    if masque is None or len(masque) != cols * lignes:
        masque = charger_masque(cols, lignes)
    avant = traiter_gris(cols, lignes, cases, r, etapes)
    noirceurs = appliquer_masque(avant, masque, r)
    if etapes is not None and noirceurs != avant:
        im = Image.new("L", (cols, lignes))
        im.putdata([255 - n for n in noirceurs])
        etapes.append(("masque_du_sujet", im))
    return cols, lignes, cases, noirceurs, couleurs(cases, r, masque)
