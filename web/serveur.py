# Version web : remplace le serveur local de interface.py.
#
# Dans le navigateur (Pyodide), moteur.js intercepte les fetch("/etat"),
# fetch("/traiter"), etc. de interface.html et les envoie ici : appel() fait
# exactement ce que faisait Gestionnaire.post() / do_GET() dans interface.py.
# Les scripts 1 à 5 sont lancés dans le même processus (pas de subprocess).
import contextlib
import io
import json
import os
import runpy
import sys
import traceback
import zipfile
from datetime import datetime
from urllib.parse import urlparse, parse_qs

APP = os.path.dirname(os.path.abspath(__file__))
os.chdir(APP)
if APP not in sys.path:
    sys.path.insert(0, APP)

from PIL import Image  # noqa: E402
import parametres as P  # noqa: E402
import traitement as T  # noqa: E402

REPONSE = os.path.join(APP, "reponse.bin")  # corps de la réponse, lu par worker.js


def lancer(script, *args):
    """Exécute un script du dossier dans ce processus ; renvoie (réussi, texte affiché)."""
    # chaque script est lancé "à part" : parametres et traitement sont rechargés
    # (case = taille_case() est figé à l'import)
    for nom in ("parametres", "traitement"):
        sys.modules.pop(nom, None)
    sys.argv = [script, *args]
    sortie = io.StringIO()
    reussi = True
    with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
        try:
            runpy.run_path(os.path.join(APP, script), run_name="__main__")
        except SystemExit as e:
            if e.code not in (None, 0):
                print(e.code)
                reussi = False
        except Exception:
            traceback.print_exc()
            reussi = False
    return reussi, sortie.getvalue().strip()


def choisir_image(nom):
    with open(P.CHOIX_IMAGE, "w", encoding="utf-8") as f:
        f.write(nom + "\n")
    return lancer("2_cases.py")


def zip_etapes():
    """sortie/etapes/ -> archive zip (le navigateur la télécharge)."""
    chemin = os.path.join(P.ETAPES, "etapes.json")
    if not os.path.exists(chemin):
        return None, "Aucune étape : génère d'abord les images."
    with open(chemin, encoding="utf-8") as f:
        nom = os.path.splitext(json.load(f)["image"])[0]
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_STORED) as z:
        for fichier in sorted(os.listdir(P.ETAPES)):
            z.write(os.path.join(P.ETAPES, fichier), fichier)
    return (f"{nom}_{datetime.now():%Y-%m-%d_%Hh%M}.zip", tampon.getvalue()), ""


def json_ou_texte(code, contenu):
    if isinstance(contenu, (dict, list)):
        return code, "application/json", json.dumps(contenu, ensure_ascii=False).encode("utf-8")
    return code, "text/plain", contenu.encode("utf-8")


def route(methode, chemin, corps):
    """Renvoie (code, type, octets, extra) comme l'aurait fait interface.py."""
    url = urlparse(chemin)
    options = parse_qs(url.query)
    nom = os.path.basename(options.get("nom", [""])[0])
    images = P.images
    resultat = lambda ok_texte: json_ou_texte(200 if ok_texte[0] else 500, ok_texte[1])  # noqa: E731

    if methode == "GET":
        if url.path == "/etapes":
            try:
                with open(os.path.join(P.ETAPES, "etapes.json"), encoding="utf-8") as f:
                    return json_ou_texte(200, json.load(f))
            except OSError:
                return json_ou_texte(404, "pas encore d'étapes")
        if url.path == "/etat":
            with open(P.POEME, encoding="utf-8") as f:
                poeme = f.read()
            return json_ou_texte(200, {"images": images(), "image": os.path.basename(P.image()),
                                       "poeme": poeme, "cartel": P.lire_cartel(), "reglages": T.charger_reglages(),
                                       "defaut": T.DEFAUT})
        if url.path == "/masque":
            cols, lignes, _ = T.lire_cases()
            m = T.charger_masque(cols, lignes) or [False] * (cols * lignes)
            return json_ou_texte(200, {"cols": cols, "lignes": lignes,
                                       "masque": [1 if v else 0 for v in m]})
        return json_ou_texte(404, f"adresse inconnue : {url.path}")

    if url.path == "/poeme":
        with open(P.POEME, "w", encoding="utf-8", newline="\n") as f:
            f.write(corps.decode("utf-8"))
        return resultat(lancer("1_tri.py"))

    if url.path == "/choisir":
        if nom not in images():
            return json_ou_texte(404, f"{nom} n'est pas dans entree/")
        return resultat(choisir_image(nom))

    if url.path == "/image":
        if not nom.lower().endswith(P.EXTENSIONS):
            return json_ou_texte(400, "format d'image non pris en charge")
        base, ext = os.path.splitext(nom)
        k = 2
        while os.path.exists(os.path.join(P.ENTREE, nom)):  # ne jamais écraser
            nom = f"{base} ({k}){ext}"
            k += 1
        with open(os.path.join(P.ENTREE, nom), "wb") as f:
            f.write(corps)
        reussi, texte = choisir_image(nom)
        return json_ou_texte(200 if reussi else 500, f"{nom} ajoutée\n{texte}")

    if url.path == "/traiter":
        # aperçu : applique les réglages (et le masque en cours) sans les enregistrer
        donnees = json.loads(corps or b"{}")
        r = dict(T.DEFAUT, **donnees.get("reglages", {}))
        masque = donnees.get("masque")
        masque = [bool(v) for v in masque] if masque else None
        cols, lignes, _, noirceurs, couleurs = T.traiter(r, masque)
        largeur, hauteur = Image.open(P.PHOTO).size
        case = P.taille_case()
        return json_ou_texte(200, {"cols": cols, "lignes": lignes, "case": case,
                                   "x0": (largeur - cols * case) // 2,
                                   "y0": (hauteur - lignes * case) // 2,
                                   "noirceur": noirceurs, "couleur": couleurs})

    if url.path == "/detourer":
        return json_ou_texte(500, "Le détourage automatique n'existe pas dans la version web : "
                                  "utilise la version Windows.")

    if url.path == "/masque":
        cols, lignes, _ = T.lire_cases()
        masque = [bool(v) for v in json.loads(corps)["masque"]]
        if len(masque) != cols * lignes:
            return json_ou_texte(400, "masque de mauvaise taille")
        T.enregistrer_masque(masque, cols, lignes)
        return json_ou_texte(200, f"masque enregistré ({sum(masque)} cases)")

    if url.path == "/enregistrer":
        donnees = json.loads(corps)
        with open(P.CSV, "w", encoding="utf-8", newline="") as f:
            f.write(donnees["csv"])
        if "cartel" in donnees:
            with open(P.CARTEL, "w", encoding="utf-8", newline="\n") as f:
                f.write(donnees["cartel"])
        T.enregistrer_reglages({**T.DEFAUT, **donnees["reglages"], "colonnes": P.colonnes()})
        return json_ou_texte(200, "seuils et réglages enregistrés")

    if url.path == "/grille":
        n = int(options.get("colonnes", [P.colonnes()])[0])
        n = min(max(n, P.COLONNES_MIN), P.COLONNES_MAX)
        T.enregistrer_reglages(dict(T.charger_reglages(), colonnes=n))
        return resultat(lancer("2_cases.py"))

    if url.path == "/generer":
        reussi, texte = lancer("3_hanzi.py")
        if reussi:
            for script in ("6_oeuvre.py", "5_etapes.py"):
                reussi, texte2 = lancer(script)
                texte += "\n" + texte2
                if not reussi:
                    break
        return json_ou_texte(200 if reussi else 500, texte)

    if url.path == "/sauver_etapes":
        fichier, erreur = zip_etapes()
        if not fichier:
            return json_ou_texte(400, erreur)
        code, type_, _ = json_ou_texte(200, "Étapes téléchargées dans un fichier zip.")
        return code, type_, _, {"telecharger": fichier[0], "contenu": fichier[1]}

    return json_ou_texte(404, f"adresse inconnue : {url.path}")


def demarrer():
    """Comme le début de interface.py : prépare hanzi_tries.csv et cases.csv."""
    if not os.path.exists(P.POEME):
        with open(P.POEME, "w", encoding="utf-8") as f:
            f.write("# Écris ici le poème\n山水\n")
    textes = []
    for fichier, script in ((P.CSV, "1_tri.py"), (P.CASES, "2_cases.py")):
        if not os.path.exists(fichier):
            reussi, texte = lancer(script)
            textes.append(texte)
            if not reussi:
                raise RuntimeError(texte)
    return "\n".join(textes)


def appel(methode, chemin, corps):
    """Point d'entrée pour worker.js. Écrit le corps de la réponse dans reponse.bin
    et renvoie un JSON {code, type, extra}."""
    if corps is not None and not isinstance(corps, (bytes, bytearray)):
        corps = corps.to_bytes()  # Uint8Array venu de JavaScript
    try:
        code, type_, octets, *reste = route(methode, chemin, bytes(corps or b""))
    except (Exception, SystemExit) as e:
        code, type_, octets = json_ou_texte(500, f"{type(e).__name__} : {e}")
        reste = []
    extra = reste[0] if reste else {}
    if "contenu" in extra:
        with open(REPONSE + ".zip", "wb") as f:
            f.write(extra.pop("contenu"))
    with open(REPONSE, "wb") as f:
        f.write(octets)
    return json.dumps({"code": code, "type": type_, "extra": extra})
