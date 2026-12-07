# 5. Chaque étape de la transformation image -> hanzi, une image par étape
#    -> sortie/etapes/  (vidé à chaque lancement)
#
# Usage : python 5_etapes.py   (lancer 1, 2 et 3 avant)
# Les étapes de traitement réellement appliquées (selon reglages.json) sont
# agrandies à la taille de la photo (une case = un carré) pour rester alignées.
# planche.png rassemble toutes les étapes en petit, côte à côte.
import json
import os
import shutil
from PIL import Image, ImageDraw, ImageFont, ImageOps
from parametres import ETAPES, PHOTO, GRIS, HANZI, DPI, case, image
from traitement import charger_reglages, charger_masque, traiter

NOMS = {  # nom de l'étape -> légende
    "cases": "échantillonnage (gris moyen de chaque case)",
    "egalisation": "égalisation",
    "ecretage": "écrêtage du contraste",
    "contraste_local": "contraste local",
    "nettete": "netteté",
    "luminosite_contraste_gamma": "luminosité, contraste, gamma",
    "inversion": "inversion",
    "masque_du_sujet": "masque du sujet appliqué",
}

reglages = charger_reglages()
etapes_grille = []
cols, lignes, cases, noirceurs, couleurs = traiter(reglages, etapes=etapes_grille)

photo = Image.open(PHOTO).convert("RGB")
largeur, hauteur = photo.size
x0, y0 = (largeur - cols * case) // 2, (hauteur - lignes * case) // 2


def agrandir(petite, fond="white"):
    """Image cols x lignes -> image de la taille de la photo, cases bien carrées."""
    fond = Image.new(petite.mode, (largeur, hauteur), fond)
    fond.paste(petite.resize((cols * case, lignes * case), Image.NEAREST), (x0, y0))
    return fond


# Liste des étapes : (nom de fichier, légende, image)
liste = []
originale = ImageOps.exif_transpose(Image.open(image())).convert("RGB")
liste.append(("image_originale", os.path.basename(image()), originale))
liste.append(("photo_recadree", "recadrée à la taille finale", photo))
liste.append(("niveaux_de_gris", "niveaux de gris", Image.open(GRIS).convert("L")))

masque = charger_masque(cols, lignes)
for nom, petite in etapes_grille:
    if nom == "masque_du_sujet" and masque:
        # montrer d'abord le masque peint sur la photo
        m = Image.new("L", (cols, lignes))
        m.putdata([255 if v else 0 for v in masque])
        voile = Image.new("RGB", (largeur, hauteur), (178, 58, 42))
        liste.append(("masque_peint", "masque du sujet",
                      Image.composite(Image.blend(photo, voile, 0.55), photo,
                                      agrandir(m, 0))))
    liste.append((nom, NOMS.get(nom, nom), agrandir(petite)))

if reglages["couleur"] != "noir":
    c = Image.new("RGB", (cols, lignes))
    c.putdata([tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in couleurs])
    liste.append(("couleurs", f"couleur des caractères ({reglages['couleur']})", agrandir(c)))

liste.append(("hanzi", "quantification (caractères)", Image.open(HANZI).convert("RGB")))

# Enregistrement : 01_image_originale.png, 02_photo_recadree.png...
if os.path.isdir(ETAPES):
    shutil.rmtree(ETAPES)
os.makedirs(ETAPES)
fichiers = []
for i, (nom, legende, im) in enumerate(liste, 1):
    fichier = f"{i:02d}_{nom}.png"
    im.save(os.path.join(ETAPES, fichier), dpi=(DPI, DPI))
    fichiers.append({"fichier": fichier, "legende": legende})

# Planche : toutes les étapes en petit, avec leur légende
VIGNETTE = 600
h_vign = round(VIGNETTE * hauteur / largeur)
par_ligne = 4
n_lignes = -(-len(liste) // par_ligne)
try:
    texte = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 22)
except OSError:
    texte = ImageFont.load_default(size=22)
planche = Image.new("RGB", (par_ligne * (VIGNETTE + 30) + 30, n_lignes * (h_vign + 70) + 30), "white")
d = ImageDraw.Draw(planche)
for i, (nom, legende, im) in enumerate(liste):
    x = 30 + (i % par_ligne) * (VIGNETTE + 30)
    y = 30 + (i // par_ligne) * (h_vign + 70)
    v = im.convert("RGB")
    v.thumbnail((VIGNETTE, h_vign), Image.LANCZOS)
    planche.paste(v, (x + (VIGNETTE - v.width) // 2, y))
    d.text((x, y + h_vign + 8), f"{i + 1}. {legende}", font=texte, fill="black")
planche.save(os.path.join(ETAPES, "planche.png"))
fichiers.append({"fichier": "planche.png", "legende": "toutes les étapes"})

with open(os.path.join(ETAPES, "etapes.json"), "w", encoding="utf-8") as f:
    json.dump({"image": os.path.basename(image()), "reglages": reglages, "etapes": fichiers},
              f, indent=2, ensure_ascii=False)
print(f"{len(liste)} étapes -> sortie/etapes/ (+ planche.png)")
