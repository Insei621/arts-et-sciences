// Remplace le serveur local de interface.py : la page appelle toujours
// fetch("/etat"), fetch("/traiter"), etc., mais c'est Python (dans le worker)
// qui répond, directement dans le navigateur. Rien n'est envoyé sur Internet.
(() => {
  const worker = new Worker("worker.js");
  const fichiers = new Map();      // "sortie/photo.png" -> { blob, url }
  const attentes = new Map();      // id de requête -> résolution
  let prochain = 0, estPret = false, echec = null;
  let finPret;
  const pret = new Promise(res => { finPret = res; });

  // ---------- écran de chargement ----------
  const voile = document.createElement("div");
  voile.style.cssText = "position:fixed;inset:0;z-index:10;display:flex;flex-direction:column;gap:12px;"
    + "align-items:center;justify-content:center;background:#f6f5f2;color:#1f1d1a;font:16px system-ui,sans-serif;"
    + "text-align:center;padding:24px";
  voile.innerHTML = '<div style="font-size:48px">山水</div><div id="voile-texte">Chargement…</div>'
    + '<div style="color:#6b675f;font-size:13px">2026</div>';
  document.addEventListener("DOMContentLoaded", () => document.body.append(voile));
  const dire = t => { const e = document.getElementById("voile-texte"); if (e) e.textContent = t; };

  const types = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp",
                  bmp: "image/bmp", tif: "image/tiff", tiff: "image/tiff", pdf: "application/pdf",
                  csv: "text/csv", json: "application/json", txt: "text/plain" };

  function mettreAJour(liste, supprimes) {
    for (const f of liste || []) {
      const ancien = fichiers.get(f.chemin);
      if (ancien) URL.revokeObjectURL(ancien.url);
      const ext = f.chemin.split(".").pop().toLowerCase();
      const blob = new Blob([f.octets], { type: types[ext] || "application/octet-stream" });
      fichiers.set(f.chemin, { blob, url: URL.createObjectURL(blob) });
    }
    for (const c of supprimes || []) {
      const ancien = fichiers.get(c);
      if (ancien) URL.revokeObjectURL(ancien.url);
      fichiers.delete(c);
    }
  }

  function telecharger(nom, octets) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([octets], { type: "application/zip" }));
    a.download = nom;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }

  worker.onmessage = ({ data }) => {
    if (data.type === "progression") dire(data.texte);
    else if (data.type === "pret") {
      mettreAJour(data.fichiers);
      estPret = true; voile.remove(); finPret();
    } else if (data.type === "echec") {
      echec = data.texte;
      dire("Échec du chargement. Vérifie ta connexion Internet puis recharge la page.\n" + data.texte);
      voile.style.whiteSpace = "pre-wrap";
      finPret();
    } else if (data.type === "reponse") {
      mettreAJour(data.fichiers, data.supprimes);
      if (data.telechargement) telecharger(data.telechargement.nom, data.telechargement.octets);
      const rendre = attentes.get(data.id);
      attentes.delete(data.id);
      rendre(new Response(data.octets, { status: data.code, headers: { "Content-Type": data.contentType + "; charset=utf-8" } }));
    }
  };

  const fetchOrigine = window.fetch.bind(window);
  const route = url => String(url).split("?")[0];

  window.fetch = async (url, options = {}) => {
    const texte = String(url);
    if (/^[a-z]+:/i.test(texte)) return fetchOrigine(url, options);  // vraie requête réseau
    await pret;
    if (echec) throw new Error("Python n'a pas pu démarrer : " + echec);
    const methode = (options.method || "GET").toUpperCase();
    const chemin = decodeURIComponent(route(texte)).replace(/^\//, "");

    // fichiers générés (sortie/..., entree/...) : lus dans le cache
    if (/^(sortie|entree)\//.test(chemin)) {
      const f = fichiers.get(chemin);
      return f ? new Response(f.blob, { status: 200 }) : new Response("introuvable", { status: 404 });
    }

    let corps = options.body;
    if (corps instanceof Blob) corps = new Uint8Array(await corps.arrayBuffer());
    else corps = new TextEncoder().encode(corps || "");
    const id = ++prochain;
    return new Promise(res => {
      attentes.set(id, res);
      worker.postMessage({ id, methode, chemin: texte.startsWith("/") ? texte : "/" + texte, corps }, [corps.buffer]);
    });
  };

  // adresse utilisable dans <img src> / <a href> pour un fichier généré
  window.urlFichier = url => {
    const f = fichiers.get(decodeURIComponent(route(url)));
    return f ? f.url : url;
  };
})();
