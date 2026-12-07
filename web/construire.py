# Assemble le site web (dossier docs/) à partir de :
#   programme/  : les scripts Python et interface.html (source unique)
#   web/        : serveur.py, worker.js, moteur.js, polices/, defaut/
#
# Usage : python web/construire.py
# Puis : git add docs && git commit && git push  (GitHub Pages publie docs/)
# Pour tester en local : python -m http.server 8080 --directory docs
import json
import os
import re
import shutil

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAMME = os.path.join(RACINE, "programme")
WEB = os.path.join(RACINE, "web")
DOCS = os.path.join(RACINE, "docs")
PY = os.path.join(DOCS, "python")

SCRIPTS = ["parametres.py", "traitement.py", "1_tri.py", "2_cases.py", "3_hanzi.py", "5_etapes.py", "6_oeuvre.py"]

shutil.rmtree(DOCS, ignore_errors=True)
os.makedirs(os.path.join(PY, "polices"))
os.makedirs(os.path.join(PY, "defaut"))

fichiers = []
for nom in SCRIPTS:
    shutil.copy(os.path.join(PROGRAMME, nom), PY)
    fichiers.append(nom)
shutil.copy(os.path.join(WEB, "serveur.py"), PY)
fichiers.append("serveur.py")
shutil.copy(os.path.join(WEB, "polices", "NotoSansSC.ttf"), os.path.join(PY, "polices"))
fichiers.append("polices/NotoSansSC.ttf")
defaut = sorted(os.listdir(os.path.join(WEB, "defaut")))
for nom in defaut:
    shutil.copy(os.path.join(WEB, "defaut", nom), os.path.join(PY, "defaut"))
with open(os.path.join(PY, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump({"fichiers": fichiers, "defaut": defaut}, f)

for nom in ("worker.js", "moteur.js"):
    shutil.copy(os.path.join(WEB, nom), DOCS)
open(os.path.join(DOCS, ".nojekyll"), "w").close()  # GitHub Pages : servir les fichiers tels quels

# ---------- interface.html -> index.html (version web, "v2") ----------
# La version web ne garde que ce qui est présenté : pas de masque du sujet (3b),
# pas de grilles à recopier. Le programme Windows, lui, garde tout.
with open(os.path.join(PROGRAMME, "interface.html"), encoding="utf-8") as f:
    html = f.read()


def remplacer(ancien, nouveau, regex=False):
    global html
    resultat = re.sub(ancien, nouveau, html, flags=re.S) if regex else html.replace(ancien, nouveau)
    if resultat == html:
        raise SystemExit(f"construire.py : rien à remplacer pour {ancien[:50]!r} (interface.html a changé ?)")
    html = resultat


# 1. charger moteur.js avant le script de la page
remplacer("<script>", '<script src="moteur.js"></script>\n<script>')
# 2. images et liens : adresses des fichiers générés dans le navigateur
remplacer('const frais = url => url + "?t=" + Date.now();',
          'const frais = url => window.urlFichier ? window.urlFichier(url) : url + "?t=" + Date.now();')
# 3. police d'aperçu : Noto Sans SC si SimHei est absente
remplacer('const POLICE = \'SimHei, "Microsoft YaHei", sans-serif\';',
          'const POLICE = \'SimHei, "Microsoft YaHei", "Noto Sans SC", "PingFang SC", "Noto Sans CJK SC", sans-serif\';')
# 4. étape 3b (masque du sujet, détourage) : masquée, pas supprimée, car le
#    script de la page s'attend à trouver ses éléments
remplacer(r'<section>(\s*<h2><b>3b</b>)', r'<section style="display:none">\g<1>', regex=True)
# grilles A3 : ni liens ni mention
remplacer(r'\n\s*\+ `<a href="\$\{frais\("sortie/grille_remplie_A3\.pdf"\)\}"[^\n]*\n\s*\+ `<a href="\$\{frais\("sortie/grille_vide_A3\.pdf"\)\}"[^\n]*?</a>`;',
          ";", regex=True)
remplacer("de l\'œuvre, des grilles A3 et des étapes", "de l\'œuvre et des étapes")
# 5. enregistrement des étapes : téléchargement d'un zip, pas de fenêtre de dossier
remplacer("Choisis le dossier dans la fenêtre qui vient de s'ouvrir (elle peut être derrière le navigateur)…",
          "Préparation du fichier zip…")
remplacer("Ouvre la page avec hanzi.exe ou « python interface.py » (pas en double-cliquant le fichier).",
          "Recharge la page ; si ça continue, essaie un autre navigateur (Chrome, Firefox, Safari récents).")

with open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8", newline="\n") as f:
    f.write(html)

taille = sum(os.path.getsize(os.path.join(d, n)) for d, _, ns in os.walk(DOCS) for n in ns)
print(f"docs/ construit : {taille / 1e6:.1f} Mo")
