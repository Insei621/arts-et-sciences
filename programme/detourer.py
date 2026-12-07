# Détourage automatique du sujet avec rembg -> masque de l'image (entree/masques/)
#
# Usage (sous WSL) : ~/.venv-rembg/bin/python detourer.py [modele]
#   modele : u2net_human_seg  (personnes, par défaut)
#            isnet-general-use (sujet principal, quel qu'il soit)
# Le masque déjà présent est gardé en copie (<image>.ancien.png).
# Au premier usage, rembg télécharge le modèle (~170 Mo) dans ~/.u2net.
import os
import shutil
import sys
from PIL import Image
from rembg import new_session, remove
from parametres import PHOTO, case
from traitement import lire_cases, chemin_masque, enregistrer_masque

MODELES = ("u2net_human_seg", "isnet-general-use")
modele = sys.argv[1] if len(sys.argv) > 1 else MODELES[0]
if modele not in MODELES:
    sys.exit(f"modèle inconnu : {modele} (choix : {', '.join(MODELES)})")

cols, lignes, _ = lire_cases()
photo = Image.open(PHOTO).convert("RGB")
x0, y0 = (photo.width - cols * case) // 2, (photo.height - lignes * case) // 2
zone = photo.crop((x0, y0, x0 + cols * case, y0 + lignes * case))

# rembg travaille en basse définition : on lui donne une image réduite (plus rapide)
petite = zone.copy()
petite.thumbnail((1600, 1600))
alpha = remove(petite, session=new_session(modele), only_mask=True).convert("L")

# Une case appartient au sujet si elle est couverte à plus de 40 %
grille = alpha.resize((cols, lignes), Image.BOX)
masque = [v > 0.4 * 255 for v in grille.tobytes()]

ancien = chemin_masque()
if os.path.exists(ancien):
    shutil.copy(ancien, ancien[:-4] + ".ancien.png")
enregistrer_masque(masque, cols, lignes)
print(f"détourage ({modele}) : {sum(masque)} cases sur {cols * lignes} dans le sujet")
