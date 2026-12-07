# 1. Tri des caractères du poème par densité d'encre -> hanzi_tries.csv
#
# Usage : python 1_tri.py
#
# Colonnes réglables ensuite (à la main ou avec interface.py) :
#   seuil : noirceur (0 = blanc ... 255 = noir) à partir de laquelle le
#           caractère est utilisé, jusqu'au seuil du caractère suivant
#   actif : 1 = utilisé, 0 = ignoré
# Attention : relancer ce script écrase tes réglages.
import csv
from PIL import Image, ImageDraw
from parametres import POEME, CSV, case, police

# Écartés : espaces et retours à la ligne, plus la virgule et les guillemets
# droits (,") qui casseraient le CSV. La ponctuation chinoise (。，、！？…) est
# gardée : ce sont de bons caractères très clairs.
ECARTES = " \t\r\n　,\""
police = police()

# Lire le poème (les lignes qui commencent par # sont ignorées : titre,
# auteur, notes...) et garder chaque caractère différent une seule fois,
# dans l'ordre d'apparition
with open(POEME, encoding="utf-8") as f:
    texte = "".join(l for l in f if not l.lstrip().startswith("#"))
caracteres = list(dict.fromkeys(c for c in texte if c not in ECARTES))
caracteres.insert(0, "　")  # espace = le blanc du papier (zones les plus claires)


def densite(c):
    """Proportion d'encre d'un caractère dessiné dans une case (0 blanc, 1 noir)."""
    im = Image.new("L", (case, case), 255)
    ImageDraw.Draw(im).text((case / 2, case / 2), c, font=police, fill=0, anchor="mm")
    return 1 - sum(im.histogram()[v] * v for v in range(256)) / (255 * case * case)


# Trier du plus clair au plus foncé
dens = {c: densite(c) for c in caracteres}
tries = sorted(caracteres, key=dens.get)

# Seuil par défaut de chaque caractère = noirceur (0 blanc ... 255 noir) à
# partir de laquelle on l'utilise. Chaque caractère "vise" la noirceur
# proportionnelle à sa densité ; la frontière entre deux voisins est au milieu.
dmax = dens[tries[-1]]
vise = [dens[c] / dmax * 255 for c in tries]
seuils = [0] + [round((vise[k - 1] + vise[k]) / 2) for k in range(1, len(tries))]

with open(CSV, "w", encoding="utf-8", newline="") as f:
    ecrivain = csv.writer(f)
    ecrivain.writerow(["rang", "caractere", "densite", "seuil", "actif"])
    for rang, c in enumerate(tries):
        ecrivain.writerow([rang, c, f"{dens[c]:.4f}", seuils[rang], 1])

print("".join(tries))
print(f"{len(tries)} caractères triés -> sortie/hanzi_tries.csv")
