# Réglages communs à tous les scripts
import os
import sys
from PIL import ImageFont

# ---------- dossiers et fichiers ----------
if getattr(sys, "frozen", False):
    # Programme compilé (hanzi.exe) : entree/ et sortie/ à côté de l'exécutable,
    # scripts et interface.html dans le dossier temporaire de PyInstaller
    DOSSIER = os.path.dirname(sys.executable)
    RESSOURCES = sys._MEIPASS
else:
    DOSSIER = RESSOURCES = os.path.dirname(os.path.abspath(__file__))
ENTREE = os.path.join(DOSSIER, "entree")     # images de base + poème
SORTIE = os.path.join(DOSSIER, "sortie")     # tout ce qui est généré
ETAPES = os.path.join(SORTIE, "etapes")       # une image par étape de la transformation
for d in (ENTREE, SORTIE):
    os.makedirs(d, exist_ok=True)

POEME = os.path.join(ENTREE, "poeme.txt")    # lignes commençant par # ignorées
MASQUES = os.path.join(ENTREE, "masques")    # un masque du sujet par image (<image>.png)
CHOIX_IMAGE = os.path.join(ENTREE, "image.txt")  # nom de l'image utilisée
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")

CSV = os.path.join(SORTIE, "hanzi_tries.csv")    # caractères triés + seuils
CASES = os.path.join(SORTIE, "cases.csv")        # noirceur + couleur de chaque case
PHOTO = os.path.join(SORTIE, "photo.png")        # image de base à la taille finale
GRIS = os.path.join(SORTIE, "gris.png")
HANZI = os.path.join(SORTIE, "hanzi.png")
GRILLE_REMPLIE = os.path.join(SORTIE, "grille_remplie_A3")  # .pdf + .png (4_grilles.py)
GRILLE_VIDE = os.path.join(SORTIE, "grille_vide_A3")

REGLAGES = os.path.join(SORTIE, "reglages.json")  # traitement de l'image + couleur

OEUVRE = os.path.join(SORTIE, "oeuvre_A3")    # .pdf + .png (6_oeuvre.py)
CARTEL = os.path.join(ENTREE, "cartel.txt")  # titre, auteur... de la feuille de l'œuvre
CARTEL_DEFAUT = "Sans titre\nAuteur, année\nTechnique\n"

# Python qui contient rembg (détourage automatique), installé à part sous WSL
# pour ne pas toucher au Python du système
PYTHON_REMBG = os.path.expanduser("~/.venv-rembg/bin/python")

# ---------- tailles ----------
DPI = 508                    # 508 dpi -> 1 mm = 20 pixels pile (petits caractères nets)
LARGEUR_MM = 200             # largeur de l'image finale (photo et hanzi)
HAUTEUR_MAX_MM = 250         # hauteur max (sinon recadrage en haut/bas)
COLONNES_DEFAUT = 160        # découpage : nombre de cases (caractères) sur la largeur
COLONNES_MIN, COLONNES_MAX = 8, 400

px_mm = DPI / 25.4
largeur = round(LARGEUR_MM * px_mm)  # largeur de chaque image (photo et hanzi)


def colonnes():
    """Nombre de colonnes choisi dans l'interface (clé "colonnes" de reglages.json).
    Lu à chaque appel : l'interface le change sans redémarrer."""
    try:
        import json
        with open(REGLAGES, encoding="utf-8") as f:
            n = int(json.load(f).get("colonnes", COLONNES_DEFAUT))
    except (OSError, ValueError, TypeError, AttributeError):
        n = COLONNES_DEFAUT
    return min(max(n, COLONNES_MIN), COLONNES_MAX)


def taille_case():
    """Côté d'une case en pixels (moins de colonnes = cases plus grandes)."""
    return largeur // colonnes()


case = taille_case()         # figé au lancement de chaque script (lancés à part)
CASE_MM = case / px_mm       # 160 colonnes -> 25 px = 1,25 mm


def images():
    """Images disponibles dans entree/."""
    return sorted(f for f in os.listdir(ENTREE) if f.lower().endswith(EXTENSIONS))


def image():
    """Chemin de l'image choisie (entree/image.txt), sinon la première trouvée."""
    dispo = images()
    if not dispo:
        raise SystemExit("Aucune image dans entree/")
    try:
        with open(CHOIX_IMAGE, encoding="utf-8") as f:
            nom = f.read().strip()
    except OSError:
        nom = ""
    return os.path.join(ENTREE, nom if nom in dispo else dispo[0])


def lire_cartel():
    try:
        with open(CARTEL, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return CARTEL_DEFAUT


def police(taille=case):
    """Police chinoise : chemin Windows, puis le même vu depuis WSL (Linux),
    puis la police Noto Sans SC fournie avec la version web (polices/)."""
    for chemin in ["C:/Windows/Fonts/simhei.ttf", "/mnt/c/Windows/Fonts/simhei.ttf",
                   os.path.join(RESSOURCES, "polices", "NotoSansSC.ttf")]:
        try:
            return ImageFont.truetype(chemin, taille)
        except OSError:
            pass
    raise SystemExit("Police chinoise introuvable : modifie police() dans parametres.py")
