# Hanzi — transformer une image en poème de caractères chinois

Une image est découpée en cases ; chaque case reçoit le caractère du poème dont
la densité d'encre correspond à sa luminosité (dans l'esprit de *Computer Nude*,
Harmon & Knowlton, 1967).

## Utiliser l'interface (aucune installation)

**Ouvre le site : https://insei621.github.io/arts-et-sciences/** (ou scanne `qr.png`).

Ça marche dans le navigateur d'un téléphone ou d'un ordinateur. Tout est calculé
sur ton appareil : tes images ne sont envoyées nulle part. Le premier chargement
prend une trentaine de secondes (Python est téléchargé), les suivants sont plus rapides.

1. Garde le paysage proposé ou ajoute ta propre image, écris ton poème.
2. Règle le traitement et écris le cartel.
3. Clique sur **Générer** : tu obtiens `hanzi.png`, la feuille A3 de l'œuvre et chaque étape.
   **Enregistrer les étapes** télécharge un fichier zip.

La version web n'a ni masque du sujet ni grilles à recopier. Sur un vieux
téléphone, la génération (images de 4000 px) peut être lente ou échouer — préfère un ordinateur.

## Contenu du dépôt

| Dossier | Rôle |
|---|---|
| `programme/` | Le programme (Python) et l'interface `interface.html`, version Windows (`compiler.bat` → `hanzi.exe`) |
| `web/` | Adaptation pour le navigateur : Python tourne dans la page grâce à Pyodide |
| `docs/` | Le site publié (généré, ne pas modifier à la main) |
| `presentation/` | La présentation, en PDF |

## Pour les développeurs

Les scripts de `programme/` restent la source unique. Après toute modification :

```
python web/construire.py     # régénère docs/
git add -A && git commit && git push
```

Test local : `python -m http.server 8080 --directory docs`, puis http://localhost:8080.
Le site est publié par GitHub Pages (Settings → Pages → branche `main`, dossier `/docs`).

Police des caractères dans la version web : Noto Sans SC (licence SIL OFL 1.1).
