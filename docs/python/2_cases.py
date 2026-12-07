# 2. Image -> grille de cases (une case = un futur caractère) -> cases.csv
#    Données brutes de chaque case ; le traitement (contraste, couleur...) est
#    fait ensuite par traitement.py, réglable dans l'interface.
#
# Usage : python 2_cases.py   (image choisie dans entree/image.txt)
# Produit dans sortie/ :
#   photo.png -> l'image de base à la taille finale 
#   gris.png  -> l'image en niveaux de gris (brute)
#   cases.csv -> col, ligne, gris (0 noir ... 255 blanc), et 3 couleurs #rrggbb :
#                moyenne, dominante, palette
import csv
import os
from PIL import Image, ImageOps
from parametres import image, CASES, PHOTO, GRIS, DPI, HAUTEUR_MAX_MM, px_mm, case, largeur, colonnes

COULEURS_PALETTE = 8    # nombre de couleurs du mode "palette"

# Image de base à la taille finale (hauteur tirée de ses proportions)
# exif_transpose : remet droites les photos de téléphone prises en portrait
originale = ImageOps.exif_transpose(Image.open(image())).convert("RGB")
hauteur = min(round(largeur * originale.height / originale.width),
              round(HAUTEUR_MAX_MM * px_mm))
photo = ImageOps.fit(originale, (largeur, hauteur))
photo.save(PHOTO, dpi=(DPI, DPI))

# Niveaux de gris bruts et couleur moyenne de chaque case
gris = photo.convert("L")
gris.save(GRIS, dpi=(DPI, DPI))
cols, lignes = largeur // case, hauteur // case  # cols = nombre de colonnes choisi
# (largeur // (largeur // n) peut dépasser n de quelques unités : on s'en tient à n)
cols = min(cols, colonnes())
x0, y0 = (largeur - cols * case) // 2, (hauteur - lignes * case) // 2
zone = (x0, y0, x0 + cols * case, y0 + lignes * case)
petit = gris.crop(zone).resize((cols, lignes), Image.BOX)
moyennes = photo.crop(zone).resize((cols, lignes), Image.BOX)

# Image entière réduite à quelques couleurs (mode "palette")
palette = photo.quantize(COULEURS_PALETTE).convert("RGB")


def hexa(rgb):
    return "#%02x%02x%02x" % rgb[:3]


def plus_frequente(bloc, n=None):
    """Couleur la plus fréquente du bloc (réduit d'abord à n couleurs si n)."""
    if n:
        bloc = bloc.quantize(n).convert("RGB")
    return max(bloc.getcolors(case * case))[1]


with open(CASES, "w", encoding="utf-8", newline="") as f:
    ecrivain = csv.writer(f)
    ecrivain.writerow(["col", "ligne", "gris", "moyenne", "dominante", "palette"])
    for y in range(lignes):
        for x in range(cols):
            boite = (x0 + x * case, y0 + y * case, x0 + (x + 1) * case, y0 + (y + 1) * case)
            ecrivain.writerow([x, y, petit.getpixel((x, y)),
                               hexa(moyennes.getpixel((x, y))),
                               hexa(plus_frequente(photo.crop(boite), 4)),
                               hexa(plus_frequente(palette.crop(boite)))])

print(f"{os.path.basename(image())} -> grille de {cols} x {lignes} cases "
      f"de {case / px_mm:.2f} mm ({case} px)")
