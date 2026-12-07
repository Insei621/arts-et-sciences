// Worker : fait tourner Python (Pyodide) hors du fil principal pour que la page
// reste fluide pendant les calculs. Reçoit les requêtes de moteur.js.
importScripts("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");

const APP = "/app-v2";
let py = null, serveur = null, persistant = false;
const vus = new Map();   // chemin -> "taille:date" : détecte les fichiers créés ou modifiés

function dire(texte) { postMessage({ type: "progression", texte }); }

async function telecharger(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + " : " + r.status);
  return new Uint8Array(await r.arrayBuffer());
}

function ecrire(chemin, octets) {
  const dossier = chemin.slice(0, chemin.lastIndexOf("/"));
  py.FS.mkdirTree(dossier);
  py.FS.writeFile(chemin, octets);
}

function synchroniser(depuisStockage) {
  return new Promise(res => py.FS.syncfs(depuisStockage, () => res()));
}

async function init() {
  dire("Chargement de Python (une dizaine de secondes, plus la première fois)…");
  py = await loadPyodide();
  dire("Chargement de la bibliothèque d'images…");
  await py.loadPackage("pillow");

  dire("Chargement du programme…");
  const liste = await (await fetch("python/manifest.json")).json();
  for (const nom of liste.fichiers) ecrire(`${APP}/${nom}`, await telecharger("python/" + nom));
  py.FS.mkdirTree(`${APP}/entree`);
  py.FS.mkdirTree(`${APP}/sortie`);

  // entree/ (images, poème, masques) est gardé dans le navigateur d'une visite à l'autre
  try {
    py.FS.mount(py.FS.filesystems.IDBFS, {}, `${APP}/entree`);
    await synchroniser(true);
    persistant = true;
  } catch (e) { persistant = false; }
  const dejaLa = py.FS.readdir(`${APP}/entree`).some(n => /\.(jpe?g|png|webp|bmp|tiff?)$/i.test(n));
  if (!dejaLa) {
    for (const nom of liste.defaut) ecrire(`${APP}/entree/${nom}`, await telecharger("python/defaut/" + nom));
    if (persistant) await synchroniser(false);
  }

  py.runPython(`import sys; sys.path.insert(0, "${APP}")`);
  serveur = py.pyimport("serveur");
  dire("Préparation de l'image et du poème…");
  serveur.demarrer();
}

function parcourir(dossier, sortie) {
  for (const nom of py.FS.readdir(dossier)) {
    if (nom === "." || nom === "..") continue;
    const chemin = dossier + "/" + nom;
    const st = py.FS.stat(chemin);
    if (py.FS.isDir(st.mode)) parcourir(chemin, sortie);
    else sortie.push([chemin, st]);
  }
}

// Fichiers de entree/ et sortie/ créés, modifiés ou supprimés depuis la dernière requête
function changements() {
  const trouves = [];
  parcourir(`${APP}/entree`, trouves);
  parcourir(`${APP}/sortie`, trouves);
  const fichiers = [], presents = new Set();
  for (const [chemin, st] of trouves) {
    const rel = chemin.slice(APP.length + 1);
    presents.add(rel);
    const signature = st.size + ":" + st.mtime.getTime();
    if (vus.get(rel) !== signature) {
      vus.set(rel, signature);
      fichiers.push({ chemin: rel, octets: py.FS.readFile(chemin) });
    }
  }
  const supprimes = [...vus.keys()].filter(c => !presents.has(c));
  supprimes.forEach(c => vus.delete(c));
  return { fichiers, supprimes };
}

async function traiter({ methode, chemin, corps }) {
  const meta = JSON.parse(serveur.appel(methode, chemin, corps));
  const octets = py.FS.readFile(`${APP}/reponse.bin`);
  let telechargement = null;
  if (meta.extra && meta.extra.telecharger) {
    telechargement = { nom: meta.extra.telecharger, octets: py.FS.readFile(`${APP}/reponse.bin.zip`) };
  }
  const { fichiers, supprimes } = changements();
  if (persistant && methode !== "GET" && !chemin.startsWith("/traiter")) await synchroniser(false);
  const transferts = [octets.buffer, ...fichiers.map(f => f.octets.buffer)];
  if (telechargement) transferts.push(telechargement.octets.buffer);
  return [{ code: meta.code, contentType: meta.type, octets, fichiers, supprimes, telechargement }, transferts];
}

const prete = init().then(() => {
  const { fichiers } = changements();
  postMessage({ type: "pret", fichiers }, fichiers.map(f => f.octets.buffer));
}).catch(e => postMessage({ type: "echec", texte: String(e && e.stack || e) }));

onmessage = async ({ data }) => {
  await prete;
  if (!serveur) return;
  try {
    const [reponse, transferts] = await traiter(data);
    postMessage({ type: "reponse", id: data.id, ...reponse }, transferts);
  } catch (e) {
    postMessage({ type: "reponse", id: data.id, code: 500, contentType: "text/plain",
                  octets: new TextEncoder().encode(String(e)), fichiers: [], supprimes: [] });
  }
};
