# Interface web locale : choisir l'image, écrire le poème, régler les seuils,
# générer hanzi.png, les grilles et les images de chaque étape.
#
# Usage : python interface.py   (ou hanzi.exe, version compilée)
# Puis ouvrir http://localhost:8000 dans le navigateur (Ctrl+C pour arrêter).
#
# Le serveur sert les fichiers du dossier et lance les scripts 1 à 4 à la
# demande de la page :
#   image choisie / ajoutée -> 2_cases.py
#   nombre de colonnes      -> enregistré dans reglages.json, puis 2_cases.py
#   poème modifié           -> 1_tri.py
#   réglage du traitement   -> traitement.py (aperçu en direct, rien n'est écrit)
#   "Générer"               -> 3_hanzi.py, 4_grilles.py, 6_oeuvre.py puis 5_etapes.py
#   "Enregistrer les étapes" -> copie sortie/etapes/ dans un dossier choisi
#
# Compilation en un seul exécutable : voir compiler.bat
import json
import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from PIL import Image
from parametres import (DOSSIER, RESSOURCES, ETAPES, ENTREE, POEME, CHOIX_IMAGE, EXTENSIONS, CSV, CASES, PHOTO,
                        PYTHON_REMBG, COLONNES_MIN, COLONNES_MAX, taille_case, CARTEL, lire_cartel,
                        colonnes, largeur, images, image)
from traitement import (DEFAUT, charger_reglages, enregistrer_reglages, traiter, lire_cases,
                        charger_masque, enregistrer_masque)
# Modules dont se servent les scripts 1 à 5 : importés ici pour que PyInstaller
# les mette dans l'exécutable (il ne lit pas les scripts lancés à part)
import bisect, collections, colorsys, csv, runpy  # noqa: E401,F401
from PIL import ImageDraw, ImageFilter, ImageFont, ImageOps, PdfImagePlugin  # noqa: F401

PORT = 8000
COMPILE = getattr(sys, "frozen", False)

# Version compilée : "hanzi.exe --script 3_hanzi.py" exécute un des scripts
# embarqués (c'est ainsi que l'interface les lance, chacun dans son processus)
if len(sys.argv) > 2 and sys.argv[1] == "--script":
    sys.argv = sys.argv[2:]
    sys.stdout.reconfigure(encoding="utf-8")  # l'exe ignore PYTHONIOENCODING
    sys.stderr.reconfigure(encoding="utf-8")
    runpy.run_path(os.path.join(RESSOURCES, sys.argv[0]), run_name="__main__")
    sys.exit()


def lancer(*commande, python=None):
    """Lance un script du dossier et renvoie (réussi, texte affiché)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if python:
        cmd = [python, *commande]
    elif COMPILE:
        cmd = [sys.executable, "--script", *commande]
    else:
        cmd = [sys.executable, *commande]
    r = subprocess.run(cmd, cwd=DOSSIER, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def choisir_dossier():
    """Fenêtre Windows de choix de dossier ; renvoie le chemin ou "" si annulé."""
    import tkinter
    from tkinter import filedialog
    racine = tkinter.Tk()
    racine.withdraw()
    racine.attributes("-topmost", True)  # devant le navigateur
    try:
        return filedialog.askdirectory(parent=racine, initialdir=DOSSIER,
                                       title="Où enregistrer les étapes ?")
    finally:
        racine.destroy()


def sauver_etapes():
    """Copie sortie/etapes/ dans <dossier choisi>/<image>_<date>/."""
    if not os.path.exists(os.path.join(ETAPES, "etapes.json")):
        return 400, "Aucune étape : génère d'abord les images."
    choix = choisir_dossier()
    if not choix:
        return 200, "Enregistrement annulé."
    with open(os.path.join(ETAPES, "etapes.json"), encoding="utf-8") as f:
        nom = os.path.splitext(json.load(f)["image"])[0]
    cible = os.path.join(choix, f"{nom}_{datetime.now():%Y-%m-%d_%Hh%M}")
    shutil.copytree(ETAPES, cible, dirs_exist_ok=True)
    if platform.system() == "Windows":
        os.startfile(cible)  # ouvrir le dossier dans l'explorateur
    return 200, f"Étapes enregistrées dans {cible}"


def choisir_image(nom):
    with open(CHOIX_IMAGE, "w", encoding="utf-8") as f:
        f.write(nom + "\n")
    return lancer("2_cases.py")


class Gestionnaire(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # toujours la dernière version
        super().end_headers()

    def log_message(self, *args):
        pass  # pas de journal à chaque requête

    def repondre(self, code, contenu):
        if isinstance(contenu, (dict, list)):
            corps, type_ = json.dumps(contenu, ensure_ascii=False), "application/json"
        else:
            corps, type_ = contenu, "text/plain"
        corps = corps.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{type_}; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def resultat(self, reussi_texte):
        reussi, texte = reussi_texte
        self.repondre(200 if reussi else 500, texte)

    def lire_corps(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def do_GET(self):
        if self.path in ("/", "/interface.html"):
            # servie depuis les ressources (dossier temporaire dans l'exécutable)
            with open(os.path.join(RESSOURCES, "interface.html"), encoding="utf-8") as f:
                corps = f.read().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            return self.wfile.write(corps)
        if self.path == "/etapes":
            try:
                with open(os.path.join(ETAPES, "etapes.json"), encoding="utf-8") as f:
                    return self.repondre(200, json.load(f))
            except OSError:
                return self.repondre(404, "pas encore d'étapes")
        if self.path == "/etat":
            with open(POEME, encoding="utf-8") as f:
                poeme = f.read()
            return self.repondre(200, {"images": images(),
                                       "image": os.path.basename(image()),
                                       "poeme": poeme,
                                       "cartel": lire_cartel(),
                                       "reglages": charger_reglages(),
                                       "defaut": DEFAUT})
        if self.path == "/masque":
            cols, lignes, _ = lire_cases()
            m = charger_masque(cols, lignes) or [False] * (cols * lignes)
            return self.repondre(200, {"cols": cols, "lignes": lignes,
                                       "masque": [1 if v else 0 for v in m]})
        super().do_GET()

    def do_POST(self):
        try:
            self.post()
        except (Exception, SystemExit) as e:  # renvoyer l'erreur à la page
            self.repondre(500, f"{type(e).__name__} : {e}")

    def post(self):
        url = urlparse(self.path)
        options = parse_qs(url.query)
        nom = os.path.basename(options.get("nom", [""])[0])

        if url.path == "/poeme":
            with open(POEME, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.lire_corps().decode("utf-8"))
            return self.resultat(lancer("1_tri.py"))

        if url.path == "/choisir":
            if nom not in images():
                return self.repondre(404, f"{nom} n'est pas dans entree/")
            return self.resultat(choisir_image(nom))

        if url.path == "/image":
            if not nom.lower().endswith(EXTENSIONS):
                return self.repondre(400, "format d'image non pris en charge")
            base, ext = os.path.splitext(nom)
            k = 2
            while os.path.exists(os.path.join(ENTREE, nom)):  # ne jamais écraser
                nom = f"{base} ({k}){ext}"
                k += 1
            with open(os.path.join(ENTREE, nom), "wb") as f:
                f.write(self.lire_corps())
            reussi, texte = choisir_image(nom)
            return self.repondre(200 if reussi else 500, f"{nom} ajoutée dans entree/\n{texte}")

        if url.path == "/traiter":
            # aperçu : applique les réglages (et le masque en cours) sans les enregistrer
            donnees = json.loads(self.lire_corps() or b"{}")
            r = dict(DEFAUT, **donnees.get("reglages", {}))
            masque = donnees.get("masque")
            masque = [bool(v) for v in masque] if masque else None
            cols, lignes, _, noirceurs, couleurs = traiter(r, masque)
            largeur, hauteur = Image.open(PHOTO).size
            case = taille_case()
            return self.repondre(200, {"cols": cols, "lignes": lignes, "case": case,
                                       "x0": (largeur - cols * case) // 2,
                                       "y0": (hauteur - lignes * case) // 2,
                                       "noirceur": noirceurs, "couleur": couleurs})

        if url.path == "/detourer":
            if not os.path.exists(PYTHON_REMBG):
                return self.repondre(500, f"rembg n'est pas installé ({PYTHON_REMBG} introuvable). "
                                          "Le détourage automatique ne marche que sous WSL.")
            modele = options.get("modele", ["u2net_human_seg"])[0]
            return self.resultat(lancer("detourer.py", modele, python=PYTHON_REMBG))

        if url.path == "/masque":
            # masque du sujet peint dans la page : enregistré tout de suite
            cols, lignes, _ = lire_cases()
            masque = [bool(v) for v in json.loads(self.lire_corps())["masque"]]
            if len(masque) != cols * lignes:
                return self.repondre(400, "masque de mauvaise taille")
            enregistrer_masque(masque, cols, lignes)
            return self.repondre(200, f"masque enregistré ({sum(masque)} cases)")

        if url.path == "/enregistrer":
            # seuils (CSV) + réglages de traitement (JSON)
            donnees = json.loads(self.lire_corps())
            with open(CSV, "w", encoding="utf-8", newline="") as f:
                f.write(donnees["csv"])
            if "cartel" in donnees:
                with open(CARTEL, "w", encoding="utf-8", newline="\n") as f:
                    f.write(donnees["cartel"])
            # le découpage ne change que via /grille (il faut relancer 2_cases.py)
            enregistrer_reglages({**DEFAUT, **donnees["reglages"], "colonnes": colonnes()})
            return self.repondre(200, "seuils et réglages enregistrés")

        if url.path == "/grille":
            # nouveau découpage : nombre de cases sur la largeur
            n = int(options.get("colonnes", [colonnes()])[0])
            n = min(max(n, COLONNES_MIN), COLONNES_MAX)
            enregistrer_reglages(dict(charger_reglages(), colonnes=n))
            return self.resultat(lancer("2_cases.py"))

        if url.path == "/generer":
            reussi, texte = lancer("3_hanzi.py")
            if reussi:
                for script in ("4_grilles.py", "6_oeuvre.py", "5_etapes.py"):
                    reussi, texte2 = lancer(script)
                    texte += "\n" + texte2
                    if not reussi:
                        break
            return self.repondre(200 if reussi else 500, texte)

        if url.path == "/sauver_etapes":
            return self.repondre(*sauver_etapes())

        self.repondre(404, f"adresse inconnue : {url.path} (relance interface.py si tu viens de le modifier)")


def cases_a_jour():
    """cases.csv existe, est au format actuel et correspond aux tailles de parametres.py."""
    try:
        with open(CASES, encoding="utf-8") as f:
            if "gris" not in f.readline().split(","):
                return False
            ligne = None
            for ligne in f:
                pass
        # dernière ligne : col max + 1 = nombre de colonnes actuel
        return (Image.open(PHOTO).width == largeur
                and int(ligne.split(",")[0]) + 1 == min(largeur // taille_case(), colonnes()))
    except (OSError, ValueError, AttributeError):
        return False


def quitter(message=""):
    print(message)
    if COMPILE:  # garder la fenêtre ouverte pour pouvoir lire le message
        input("Appuie sur Entrée pour fermer.")
    sys.exit(1)


if not os.path.exists(POEME):
    with open(POEME, "w", encoding="utf-8") as f:
        f.write("# Écris ici le poème (les lignes qui commencent par # sont ignorées)" + chr(10) + "山水" + chr(10))
if not images():
    quitter(f"Aucune image : mets une photo dans {ENTREE} puis relance.")

# Préparer ce qui manque avant d'ouvrir la page
for pret, fichier, script in ((os.path.exists(CSV), CSV, "1_tri.py"),
                              (cases_a_jour(), CASES, "2_cases.py")):
    if not pret:
        print(f"{os.path.basename(fichier)} absent ou ancien : lancement de {script}")
        reussi, texte = lancer(script)
        print(texte)
        if not reussi:
            quitter()

adresse = f"http://localhost:{PORT}"
try:
    serveur = ThreadingHTTPServer(("127.0.0.1", PORT), partial(Gestionnaire, directory=DOSSIER))
except OSError:  # port déjà pris : l'interface tourne sûrement déjà
    webbrowser.open(adresse)
    quitter(f"Le port {PORT} est déjà utilisé : l'interface est sans doute déjà ouverte ({adresse}).")
print(f"Ouvre {adresse}  (Ctrl+C pour arrêter)")
try:
    if "microsoft" in platform.uname().release.lower():
        # Sous WSL : ouvrir le navigateur Windows, pas un Firefox Linux
        # (dont le sélecteur de fichiers ne voit pas bien les dossiers Windows)
        subprocess.run(["explorer.exe", adresse], cwd="/mnt/c", check=False)
    else:
        webbrowser.open(adresse)
except Exception:
    pass
try:
    serveur.serve_forever()
except KeyboardInterrupt:
    print("\narrêté")
