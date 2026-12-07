# 3. cases.csv + hanzi_tries.csv + reglages.json -> hanzi.png
#    Le gris de chaque case est traité (traitement.py), puis la case reçoit le
#    caractère dont le seuil correspond à sa noirceur, dans la couleur choisie.
#
# Usage : python 3_hanzi.py            (couleur selon sortie/reglages.json)
#         python 3_hanzi.py vive       (force un mode : noir, moyenne, dominante, vive, palette)
# Lancer 1_tri.py et 2_cases.py avant. Pour tout régler : interface.py
import csv
import sys
from bisect import bisect_right
from collections import Counter
from PIL import Image, ImageDraw
from parametres import CSV, PHOTO, HANZI, DPI, case, police
from traitement import charger_reglages, traiter, MODES_COULEUR

reglages = charger_reglages()
for arg in sys.argv[1:]:
    if arg in MODES_COULEUR:
        reglages["couleur"] = arg
police = police()

# Caractères actifs, rangés par seuil croissant
with open(CSV, encoding="utf-8", newline="") as f:
    actifs = [l for l in csv.DictReader(f) if l.get("actif", "1") != "0"]
actifs.sort(key=lambda l: int(l["seuil"]))
caracteres = [l["caractere"] for l in actifs]
seuils = [int(l["seuil"]) for l in actifs]

# Grille traitée : noirceur et couleur de chaque case
cols, lignes, cases, noirceurs, couleurs = traiter(reglages)

# Même taille que photo.png
largeur, hauteur = Image.open(PHOTO).size
hanzi = Image.new("RGB", (largeur, hauteur), "white")
d = ImageDraw.Draw(hanzi)
x0, y0 = (largeur - cols * case) // 2, (hauteur - lignes * case) // 2

# Noirceur d'une case -> dernier caractère dont le seuil est <= noirceur
utilises = Counter()
for k, noirceur, couleur in zip(cases, noirceurs, couleurs):
    c = caracteres[max(bisect_right(seuils, noirceur) - 1, 0)]
    utilises[c] += 1
    x, y = int(k["col"]), int(k["ligne"])
    d.text((x0 + x * case + case / 2, y0 + y * case + case / 2), c, font=police,
           fill=couleur, anchor="mm")
hanzi.save(HANZI, dpi=(DPI, DPI))

# Pour aider au réglage : combien de fois chaque caractère a servi
print(f"hanzi.png, couleur : {reglages['couleur']}, "
      f"{len(utilises)} caractères utilisés sur {len(caracteres)} actifs")
print("les plus utilisés :", "  ".join(f"{c}{n}" for c, n in utilises.most_common(15)))
inutiles = [c for c in caracteres if c not in utilises]
if inutiles:
    print("jamais utilisés :", "".join(inutiles))
