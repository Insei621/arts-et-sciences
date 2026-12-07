# 4. Grilles à recopier à la main : deux feuilles A3 paysage (PDF + PNG)
#    grille_remplie_A3 -> le quadrillage avec les caractères de hanzi.png (en noir)
#    grille_vide_A3    -> le même quadrillage, vide
#
# Usage : python 4_grilles.py   (mêmes caractères que 3_hanzi.py, lancer 1 et 2 avant)
# Imprimer À 100 % (taille réelle), sans ajustement à la page.
# Repères : trait épais toutes les 10 colonnes et toutes les 10 lignes, numérotés
# (colonnes en haut et en bas, lignes à gauche et à droite).
import csv
import os
from bisect import bisect_right
from PIL import Image, ImageDraw, ImageFont
from parametres import CSV, GRILLE_REMPLIE, GRILLE_VIDE, image, police
from traitement import charger_reglages, traiter

DPI_GRILLE = 600             # impression nette des petits caractères
A3_MM = (420, 297)           # paysage
CASE_MAX_MM = 1.8            # taille max d'une case (réduite si la grille ne tient pas)
REPERE = 10                  # trait épais et numéro toutes les 10 cases

px = DPI_GRILLE / 25.4
P = lambda v: round(v * px)  # mm -> pixels

# Caractères actifs, rangés par seuil croissant (comme 3_hanzi.py)
with open(CSV, encoding="utf-8", newline="") as f:
    actifs = [l for l in csv.DictReader(f) if l.get("actif", "1") != "0"]
actifs.sort(key=lambda l: int(l["seuil"]))
caracteres = [l["caractere"] for l in actifs]
seuils = [int(l["seuil"]) for l in actifs]
cols, lignes, cases, noirceurs, _ = traiter(charger_reglages())

# Place : grille à gauche, cartouche de 60 mm à droite
cell = min(CASE_MAX_MM, (A3_MM[0] - 16 - 8 - 60) / cols, (A3_MM[1] - 16) / lignes)
gw, gh = cols * cell, lignes * cell
gx, gy = 16, (A3_MM[1] - gh) / 2


def latine(taille):
    for chemin in ["C:/Windows/Fonts/arial.ttf", "/mnt/c/Windows/Fonts/arial.ttf"]:
        try:
            return ImageFont.truetype(chemin, taille)
        except OSError:
            pass
    return ImageFont.load_default(size=taille)


f_car, f_leg = police(P(cell * 0.82)), police(P(5))
f_num, f_txt, f_tit = latine(P(1.6)), latine(P(2.6)), latine(P(4))
titre = os.path.splitext(os.path.basename(image()))[0]


def feuille(rempli):
    im = Image.new("L", (P(A3_MM[0]), P(A3_MM[1])), 255)
    d = ImageDraw.Draw(im)
    fin, gros = max(1, P(0.08)), P(0.3)
    for i in range(cols + 1):
        x, epais = P(gx + i * cell), i % REPERE == 0
        d.line([(x, P(gy)), (x, P(gy + gh))], fill=0, width=gros if epais else fin)
    for j in range(lignes + 1):
        y, epais = P(gy + j * cell), j % REPERE == 0
        d.line([(P(gx), y), (P(gx + gw), y)], fill=0, width=gros if epais else fin)

    # numéros de colonne (haut et bas) et de ligne (gauche et droite)
    for i in range(0, cols + 1, REPERE):
        x = P(gx + i * cell)
        d.text((x, P(gy - 1.5)), str(i), font=f_num, fill=0, anchor="mm")
        d.text((x, P(gy + gh + 1.5)), str(i), font=f_num, fill=0, anchor="mm")
    for j in range(0, lignes + 1, REPERE):
        d.text((P(gx - 1), P(gy + j * cell)), str(j), font=f_num, fill=0, anchor="rm")
        d.text((P(gx + gw + 1), P(gy + j * cell)), str(j), font=f_num, fill=0, anchor="lm")

    if rempli:
        for k, noirceur in zip(cases, noirceurs):
            c = caracteres[max(bisect_right(seuils, noirceur) - 1, 0)]
            if not c.strip():  # espace (y compris l'espace chinois) : case vide
                continue
            x, y = int(k["col"]), int(k["ligne"])
            d.text((P(gx + (x + 0.5) * cell), P(gy + (y + 0.5) * cell)), c,
                   font=f_car, fill=0, anchor="mm")

    # cartouche
    tx = gx + gw + 12
    lignes_txt = ["grille remplie" if rempli else "grille vide",
                  f"{cols} x {lignes} cases de {cell:.2f} mm",
                  f"repères toutes les {REPERE} cases",
                  "imprimer à 100 %"]
    d.text((P(tx), P(gy + 4)), titre, font=f_tit, fill=0)
    for i, t in enumerate(lignes_txt):
        d.text((P(tx), P(gy + 11 + 5 * i)), t, font=f_txt, fill=0)
    if rempli:
        y = gy + 11 + 5 * len(lignes_txt) + 6
        d.text((P(tx), P(y)), "clair -> foncé :", font=f_txt, fill=0)
        for i, c in enumerate(caracteres):
            vide = not c.strip()
            d.text((P(tx + 2), P(y + 8 + i * 7)), "(vide)" if vide else c,
                   font=f_txt if vide else f_leg, fill=0, anchor="lm")
    return im.point(lambda v: 255 if v > 160 else 0).convert("1")


for rempli, base in [(True, GRILLE_REMPLIE), (False, GRILLE_VIDE)]:
    im = feuille(rempli)
    im.save(base + ".pdf", resolution=DPI_GRILLE)
    im.save(base + ".png", dpi=(DPI_GRILLE, DPI_GRILLE))
print(f"grilles A3 : {cols} x {lignes} cases de {cell:.2f} mm "
      f"-> {os.path.basename(GRILLE_REMPLIE)}.pdf, {os.path.basename(GRILLE_VIDE)}.pdf")
