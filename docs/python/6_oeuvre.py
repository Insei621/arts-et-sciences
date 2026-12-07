# 6. La feuille de l'œuvre, présentée comme au musée -> oeuvre_A3 (PDF + PNG)
#    A3 paysage, hanzi.png agrandi et centré (sans quadrillage), sans recadrage, et le
#    cartel (titre, auteur...) sur le côté droit, aligné sur le bas de l'image.
#
# Usage : python 6_oeuvre.py   (lancer 3_hanzi.py avant)
# Cartel : entree/cartel.txt (ou la zone « Cartel » de l'interface)
#   première ligne = titre, lignes suivantes = informations, ligne vide = espace
# Imprimer À 100 % (taille réelle), sans ajustement à la page.
from PIL import Image, ImageDraw, ImageFont
from parametres import HANZI, OEUVRE, DPI, police, lire_cartel

A3_MM = (420, 297)           # paysage
IMAGE_MAX_MM = (250, 257)    # largeur et hauteur maximales de l'image sur la feuille
ECART_MM = 12                # entre l'image et le cartel
BORD_MM = 12                 # marge à droite du cartel
TITRE_MM, TEXTE_MM = 9, 4    # hauteur des caractères
GRIS_TEXTE = 70              # informations en gris foncé, titre en noir

px = DPI / 25.4
P = lambda v: round(v * px)  # mm -> pixels


def latine(taille):
    """Garamond si présente (Windows), sinon la police chinoise (qui a aussi le latin)."""
    for chemin in ["C:/Windows/Fonts/GARA.TTF", "/mnt/c/Windows/Fonts/GARA.TTF"]:
        try:
            return ImageFont.truetype(chemin, taille)
        except OSError:
            pass
    return police(taille)


def morceaux(texte, f_latine, f_chinoise):
    """Découpe le texte en suites de même écriture : [(texte, police), ...]."""
    suite = []
    for c in texte:
        f = f_chinoise if ord(c) >= 0x2E80 else f_latine
        if suite and suite[-1][1] is f:
            suite[-1][0] += c
        else:
            suite.append([c, f])
    return suite


def longueur(texte, polices):
    return sum(f.getlength(t) for t, f in morceaux(texte, *polices))


def couper(texte, polices, place):
    """Retour à la ligne automatique (entre les mots) pour tenir dans la place."""
    lignes, courante = [], ""
    for mot in texte.split():
        essai = (courante + " " + mot).strip()
        if courante and longueur(essai, polices) > place:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    return lignes + [courante]


hanzi = Image.open(HANZI).convert("RGB")
# image tout en noir : la feuille reste en niveaux de gris (3 fois moins de mémoire)
r, v, b = hanzi.split()
if r.tobytes() == v.tobytes() == b.tobytes():
    hanzi = r
# agrandir en gardant les proportions, jusqu'à la largeur ou la hauteur maximale
echelle = min(P(IMAGE_MAX_MM[0]) / hanzi.width, P(IMAGE_MAX_MM[1]) / hanzi.height)
hanzi = hanzi.resize((round(hanzi.width * echelle), round(hanzi.height * echelle)), Image.LANCZOS)

feuille = Image.new(hanzi.mode, (P(A3_MM[0]), P(A3_MM[1])), "white")
x = (feuille.width - hanzi.width) // 2
y = (feuille.height - hanzi.height) // 2
feuille.paste(hanzi, (x, y))

# ---------- cartel ----------
tx = x + hanzi.width + P(ECART_MM)
place = feuille.width - tx - P(BORD_MM)
titre_polices = (latine(P(TITRE_MM)), police(P(TITRE_MM)))
texte_polices = (latine(P(TEXTE_MM)), police(P(TEXTE_MM)))

# lignes à écrire : (texte, polices, hauteur de ligne, gris)
bloc = []
for i, ligne in enumerate(lire_cartel().strip().splitlines()):
    titre = i == 0
    polices = titre_polices if titre else texte_polices
    hauteur = P((TITRE_MM if titre else TEXTE_MM) * 1.5)
    if not ligne.strip():
        bloc.append(("", polices, hauteur // 2, 0))
        continue
    for l in couper(ligne, polices, place):
        bloc.append((l, polices, hauteur, 0 if titre else GRIS_TEXTE))
    if titre:
        bloc.append(("", polices, P(2), 0))

d = ImageDraw.Draw(feuille)
ty = y + hanzi.height - sum(h for _, _, h, _ in bloc)  # bas du cartel = bas de l'image
for texte, polices, hauteur, gris in bloc:
    cx = tx
    for t, f in morceaux(texte, *polices):
        couleur = (gris,) * 3 if feuille.mode == "RGB" else gris
        d.text((cx, ty + hauteur * 0.75), t, font=f, fill=couleur, anchor="ls")
        cx += f.getlength(t)
    ty += hauteur

feuille.save(OEUVRE + ".pdf", resolution=DPI, quality=95)
feuille.save(OEUVRE + ".png", dpi=(DPI, DPI))
print(f"oeuvre_A3.pdf : image de {hanzi.width / px:.0f} x {hanzi.height / px:.0f} mm centrée, cartel à droite")
