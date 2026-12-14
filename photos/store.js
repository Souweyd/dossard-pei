/* Photos péi : couche de données.
   Toutes les pages (accueil photos, page course, dépôt, admin › Photos) passent par window.PP.
   Mode « aperçu » (seul mode écrit pour l'instant) : tout est gardé dans le navigateur (IndexedDB),
   à partir de photos/demo/seed.json. Rien ne part sur un serveur.
   Mode « en ligne » (étape 2) : mêmes fonctions, branchées sur le Worker dossardpei-api :
     POST /api/photos/depot            (métadonnées, puis une requête par photo vers R2)
     POST /api/photos/signal           (« C'est moi », « Retirer cette photo »)
     GET  /api/photos/invite?i=…       (vérifie un lien d'invitation)
     /admin/api/photos/*               (file d'attente, masquer, supprimer, photographes, signalements)
   Les pages publiques liront alors /photos/<course>/photos.json, généré par la synchro. */
(function () {
  "use strict";
  /* =================== mode en ligne (Worker dossardpei-api) =================== */
  var LIVE = !!document.querySelector('meta[name="pp-mode"][content="live"]');
  if (LIVE) {
    var ADM = "/admin/api/photos/";
    var getj = function (u) { return fetch(u, { credentials: "same-origin", cache: "no-store" }).then(function (r) { return r.json().then(function (j) { if (!r.ok) throw Object.assign(new Error(j.error || "Erreur " + r.status), { status: r.status }); return j; }); }); };
    var postj = function (u, b, admin) { return fetch(u, { method: "POST", credentials: "same-origin", headers: admin ? { "x-admin": "1", "content-type": "application/json" } : { "content-type": "application/json" }, body: JSON.stringify(b || {}) }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw Object.assign(new Error(j.error || "Erreur " + r.status), { status: r.status }); return j; }); }); };
    var embed = function (id) { var e = document.getElementById(id); try { return e ? JSON.parse(e.textContent) : null; } catch (x) { return null; } };
    var cle = function (v) { try { if (v) localStorage.setItem("pp-cle", v); return localStorage.getItem("pp-cle") || ""; } catch (x) { return ""; } };
    var JET = {};
    var L = {
      ROOT: "/", demo: false, ready: Promise.resolve(), persistant: true,
      toutesCourses: function () { return Promise.resolve(embed("pp-courses") || []); },
      accueil: function () { return getj("/api/photos/accueil"); },
      course: function (id) {
        var m = embed("pp-course") || { id: id };
        return getj("/api/photos/course/" + encodeURIComponent(id)).then(function (d) {
          return { id: id, nom: m.nom, date: m.date, commune: m.commune, poster: m.poster ? "/" + m.poster : "", posterLg: m.poster_lg ? "/" + m.poster_lg : "", photographes: d.photographes, photos: d.photos };
        });
      },
      invitation: function (code) { return getj("/api/photos/invite?i=" + encodeURIComponent(code)); },
      debut: function (who, course) {
        return postj("/api/photos/depot", { who: who, course: course, cle: cle() }).then(function (r) { if (r.cle) cle(r.cle); if (r.serie) JET[r.serie] = r.jeton; return r; });
      },
      envoyer: function (sid, it, onProgress) {
        return new Promise(function (ok, ko) {
          var fd = new FormData(); fd.append("jeton", JET[sid]);
          fd.append("meta", JSON.stringify({ t: it.t, dos: it.dos, w: it.w, h: it.h, exif: it.exif, name: it.name }));
          fd.append("big", it.blob, "photo.jpg"); fd.append("thumb", it.thumb, "vignette.jpg");
          var x = new XMLHttpRequest(); x.open("POST", "/api/photos/depot/" + sid);
          x.upload.onprogress = function (e) { if (e.lengthComputable && onProgress) onProgress(Math.round(100 * e.loaded / e.total)); };
          x.onload = function () { var j = {}; try { j = JSON.parse(x.responseText); } catch (e) { } if (x.status >= 200 && x.status < 300) ok(j.id); else ko(Object.assign(new Error(j.error || "Erreur " + x.status), { status: x.status })); };
          x.onerror = function () { ko(new Error("réseau")); }; x.send(fd);
        });
      },
      fin: function (sid) { return postj("/api/photos/depot/" + sid + "/fin", { jeton: JET[sid] }); },
      signaler: function (o) { return postj("/api/photos/signal", o); },
      mails: function () { return []; },
      remettreAZero: function () { return Promise.resolve(); },
      admin: {
        resume: function () { return getj(ADM + "resume"); },
        attente: function () { return getj(ADM + "attente"); },
        publierSerie: function (id, ex) { return postj(ADM + "publier", { serie: id, exclus: ex || [] }, 1); },
        refuserSerie: function (id) { return postj(ADM + "refuser", { serie: id }, 1); },
        coursesAvecPhotos: function () { return getj(ADM + "courses"); },
        photos: function (c) { return getj(ADM + "liste?course=" + encodeURIComponent(c)); },
        masquer: function (ids, oui) { return postj(ADM + "masquer", { ids: ids, oui: !!oui }, 1); },
        supprimer: function (ids) { return postj(ADM + "supprimer", { ids: ids }, 1); },
        dossards: function (id, dos) { return postj(ADM + "dossards", { id: id, dos: dos }, 1); },
        photographes: function () { return getj(ADM + "photographes"); },
        statut: function (id, st) { return postj(ADM + "statut", { id: id, st: st }, 1); },
        supprimerPhotographe: function (id) {
      return ready.then(function () { var ids = S.photos.filter(function (p) { return p.ph === id; }).map(function (p) { return p.id; });
        S.series = S.series.filter(function (x) { return x.ph !== id; }); S.photographes = S.photographes.filter(function (p) { return p.id !== id; });
        return effacer(ids).then(save).then(function () { return { ok: true, photos: ids.length }; }); });
    },
    annulerInvitation: function (id) { return postj(ADM + "annuler-invitation", { id: id }, 1); },
        supprimerPhotographe: function (id) { return postj(ADM + "supprimer-photographe", { id: id }, 1); },
        inviter: function (p, n, m) { return postj(ADM + "inviter", { prenom: p, nom: n, mail: m }, 1); },
        signalements: function () { return getj(ADM + "signalements"); },
        traiter: function (id, a) { return postj(ADM + "traiter", { id: id, action: a }, 1); }
      }
    };
    window.PP = L;
    return;
  }
  var me = document.currentScript && document.currentScript.src || "";
  var ROOT = me.replace(/photos\/store\.js.*$/, "") || "/";
  var DB = "photospei-apercu", VER = 1, KEY = "etat-v2";
  var S = null, db = null, urls = {}, persist = true;

  function idb() {
    return new Promise(function (ok, ko) {
      try {
        var r = indexedDB.open(DB, VER);
        r.onupgradeneeded = function () { var d = r.result; if (!d.objectStoreNames.contains("kv")) d.createObjectStore("kv"); if (!d.objectStoreNames.contains("img")) d.createObjectStore("img"); };
        r.onsuccess = function () { ok(r.result); }; r.onerror = function () { ko(r.error); };
      } catch (e) { ko(e); }
    });
  }
  function tx(store, mode, fn) {
    return new Promise(function (ok, ko) {
      if (!db) return ok(null);
      try { var t = db.transaction(store, mode), s = t.objectStore(store), res = fn(s); t.oncomplete = function () { ok(res && typeof IDBRequest !== "undefined" && res instanceof IDBRequest ? res.result : res); }; t.onerror = function () { ko(t.error); }; t.onabort = function () { ko(t.error); }; }
      catch (e) { ko(e); }
    });
  }
  function save() { if (!persist) return Promise.resolve(); return tx("kv", "readwrite", function (s) { s.put(JSON.stringify(S), KEY); }).catch(function () { }); }
  function seed() { return fetch(ROOT + "photos/demo/seed.json").then(function (r) { return r.json(); }); }

  var ready = idb().then(function (d) { db = d; return tx("kv", "readonly", function (s) { return s.get(KEY); }); })
    .catch(function () { persist = false; db = null; return null; })
    .then(function (v) { if (v) { S = JSON.parse(v); return; } return seed().then(function (d) { S = d; return save(); }); });

  /* ---------- outils ---------- */
  function uid(p) { return (p || "x") + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function now() { return new Date().toISOString(); }
  function C(id) { return S.courses.filter(function (c) { return c.id === id; })[0]; }
  function PHx(id) { return S.photographes.filter(function (p) { return p.id === id; })[0]; }
  function P(id) { return S.photos.filter(function (p) { return p.id === id; })[0]; }
  function nom(p) { return p ? (p.prenom + " " + p.nom).trim() : ""; }
  function pub(p) { return p && { id: p.id, nom: nom(p), ig: p.ig || "", fb: p.fb || "", site: p.site || "" }; }
  function src(p, big) {
    if (p.f) return ROOT + "photos/demo/" + p.f + (big ? "" : "_s") + ".webp";
    var k = p.id + (big ? "" : "_s"); return urls[k] || "";
  }
  function loadBlobs(list) {
    var need = []; list.forEach(function (p) { if (!p.f) { if (!urls[p.id + "_s"]) need.push(p.id + "_s"); if (!urls[p.id]) need.push(p.id); } });
    if (!need.length || !db) return Promise.resolve();
    return Promise.all(need.map(function (k) { return tx("img", "readonly", function (s) { return s.get(k); }).then(function (b) { if (b) urls[k] = URL.createObjectURL(b); }).catch(function () { }); }));
  }
  function view(p) { return { id: p.id, t: p.t, dos: p.dos.slice(), ph: p.ph, course: p.course, w: p.w, h: p.h, etat: p.etat, thumb: src(p), src: src(p, true) }; }
  var MAIL = []; // mails « envoyés » pendant l'aperçu (simulés)
  function mail(to, sujet) { MAIL.push({ to: to, sujet: sujet, at: now() }); try { document.dispatchEvent(new CustomEvent("pp-mail", { detail: { to: to, sujet: sujet } })); } catch (e) { } }

  /* ---------- public ---------- */
  function courses() {
    return S.courses.map(function (c) {
      var L = S.photos.filter(function (p) { return p.course === c.id && p.etat === "en_ligne"; });
      var phs = {}; L.forEach(function (p) { phs[p.ph] = 1; });
      return { id: c.id, nom: c.nom, date: c.date, commune: c.commune, n: L.length, np: Object.keys(phs).length, cover: L[Math.min(3, L.length - 1)], recent: L.slice(-3), poster: c.poster ? ROOT + c.poster : "" };
    });
  }
  var API = {
    ROOT: ROOT, demo: true,
    ready: ready,
    get persistant() { return persist; },
    toutesCourses: function () { return ready.then(function () { return S.courses.slice().sort(function (a, b) { return a.date < b.date ? 1 : -1; }); }); },
    accueil: function () {
      return ready.then(function () {
        var L = courses().filter(function (c) { return c.n; }).sort(function (a, b) { return a.date < b.date ? 1 : -1; });
        return loadBlobs([].concat.apply([], L.map(function (c) { return c.recent; }))).then(function () {
          var cnt = {}; S.photos.forEach(function (p) { if (p.etat !== "en_ligne") return; var o = cnt[p.ph] = cnt[p.ph] || { n: 0, c: {} }; o.n++; o.c[p.course] = 1; });
          return {
            courses: L.map(function (c) { return { id: c.id, nom: c.nom, date: c.date, commune: c.commune, n: c.n, np: c.np, poster: c.poster, cover: src(c.cover), minis: c.recent.map(function (p) { return src(p); }) }; }),
            photographes: S.photographes.filter(function (p) { return cnt[p.id]; }).map(function (p) { return Object.assign(pub(p), { n: cnt[p.id].n, courses: Object.keys(cnt[p.id].c).length }); }).sort(function (a, b) { return b.n - a.n; })
          };
        });
      });
    },
    course: function (id) {
      return ready.then(function () {
        var c = C(id); if (!c) return null;
        var L = S.photos.filter(function (p) { return p.course === id && p.etat === "en_ligne"; }).sort(function (a, b) { return a.t < b.t ? -1 : a.t > b.t ? 1 : 0; });
        return loadBlobs(L).then(function () {
          var phs = []; L.forEach(function (p) { if (phs.indexOf(p.ph) < 0) phs.push(p.ph); });
          return { id: c.id, nom: c.nom, date: c.date, commune: c.commune, poster: c.poster ? ROOT + c.poster : "", posterLg: c.poster_lg ? ROOT + c.poster_lg : "", photographes: phs.map(function (i) { return pub(PHx(i)); }), photos: L.map(view) };
        });
      });
    },
    /* lien d'invitation : renvoie {prenom, nom} ou {erreur} */
    invitation: function (code) {
      return ready.then(function () {
        var p = S.photographes.filter(function (x) { return x.inv && x.inv.code === code; })[0];
        if (!p) return { erreur: "inconnu" };
        if (new Date(p.inv.exp) < new Date()) return { erreur: "expire" };
        return { prenom: p.prenom, nom: p.nom, id: p.id };
      });
    },
    /* dépôt en trois temps, comme le fera le Worker (série, puis une requête par photo, puis clôture) :
       debut(who, course, n) -> {serie, statut:"attente"|"publiee"|"refuse"}
       envoyer(serie, item, onProgress) ; item = {blob, thumb, t, exif, dos, w, h, name}
       fin(serie) -> {statut, n} */
    debut: function (who, course, n) {
      return ready.then(function () {
        var m = (who.mail || "").trim().toLowerCase(), ph = null;
        if (who.inv) ph = S.photographes.filter(function (x) { return x.inv && x.inv.code === who.inv && new Date(x.inv.exp) > new Date(); })[0];
        if (!ph) ph = S.photographes.filter(function (x) { return x.mail && x.mail.toLowerCase() === m; })[0];
        if (ph && ph.st === "bloque") return { statut: "refuse" };
        if (!ph) { ph = { id: uid("p"), prenom: who.prenom, nom: who.nom, mail: m, st: "nouveau", depuis: now() }; S.photographes.push(ph); }
        ["prenom", "nom", "ig", "fb", "site"].forEach(function (k) { if (who[k]) ph[k] = who[k]; }); if (m) ph.mail = m;
        if (ph.st === "invitation") ph.st = "invite";
        var direct = ph.st === "confiance" || ph.st === "invite";
        var serie = { id: uid("s"), ph: ph.id, course: course, at: now(), statut: direct ? "publiee" : "envoi", n: 0, direct: direct };
        S.series.push(serie);
        return save().then(function () { return { serie: serie.id, statut: direct ? "publiee" : "attente" }; });
      });
    },
    envoyer: function (sid, it, onProgress) {
      var serie = S.series.filter(function (x) { return x.id === sid; })[0], id = uid("f");
      var rec = { id: id, course: serie.course, ph: serie.ph, serie: sid, t: it.t || "", dos: it.dos || [], w: it.w, h: it.h, etat: serie.direct ? "en_ligne" : "attente", exif: it.exif || null, nomFichier: it.name, at: now() };
      // envoi simulé : progression selon la taille (~ 2 Mo/s, comme une bonne 4G), puis écriture locale
      var dur = Math.max(150, Math.min(2500, it.blob.size / 2000)), t0 = performance.now();
      return new Promise(function (ok) {
        (function tick() { var p = Math.min(1, (performance.now() - t0) / dur); onProgress && onProgress(Math.round(p * 100)); if (p < 1) setTimeout(tick, 80); else ok(); })();
      }).then(function () {
        return tx("img", "readwrite", function (s) { s.put(it.blob, id); s.put(it.thumb, id + "_s"); }).catch(function () { });
      }).then(function () {
        urls[id] = URL.createObjectURL(it.blob); urls[id + "_s"] = URL.createObjectURL(it.thumb);
        S.photos.push(rec); serie.n++; return save();
      }).then(function () { return id; });
    },
    fin: function (sid) {
      var serie = S.series.filter(function (x) { return x.id === sid; })[0], ph = PHx(serie.ph);
      if (!serie.n) { S.series = S.series.filter(function (x) { return x !== serie; }); return save().then(function () { return { statut: "vide", n: 0 }; }); }
      if (!serie.direct) serie.statut = "attente";
      delete serie.direct;
      if (serie.statut === "attente") mail("admin", "Nouvelle série à valider : " + nom(ph) + " (" + serie.n + " photos)");
      mail(ph.mail, serie.statut === "publiee" ? "Tes photos sont en ligne" : "On a bien reçu tes photos");
      return save().then(function () { return { statut: serie.statut, n: serie.n, course: serie.course }; });
    },
    /* signalement : {k:"moi", photo, dos} ou {k:"retirer", photo, raison, enfant, mail} */
    signaler: function (o) {
      return ready.then(function () {
        var p = P(o.photo); if (!p) return { ok: false };
        var s = { id: uid("g"), k: o.k, photo: p.id, course: p.course, at: now(), etat: "ouvert" };
        if (o.k === "moi") s.dos = +o.dos;
        else { s.raison = o.raison; s.mail = o.mail || ""; s.enfant = !!o.enfant; if (s.enfant) { p.etat = "masquee"; s.auto = "masquée dès la demande"; } }
        S.sig.push(s);
        return save().then(function () { mail("admin", o.k === "moi" ? "« C'est moi » : dossard " + s.dos : "Demande de retrait" + (s.enfant ? " (enfant, photo déjà masquée)" : "")); return { ok: true, masquee: s.enfant }; });
      });
    },
    mails: function () { return MAIL.slice(); },
    remettreAZero: function () {
      return ready.then(seed).then(function (d) { S = d; Object.keys(urls).forEach(function (k) { URL.revokeObjectURL(urls[k]); }); urls = {}; return tx("img", "readwrite", function (s) { s.clear(); }).catch(function () { }); }).then(save);
    }
  };

  /* ---------- admin ---------- */
  function pubSerie(s, exclus) {
    S.photos.forEach(function (p) { if (p.serie === s.id) p.etat = exclus.indexOf(p.id) >= 0 ? "refusee" : "en_ligne"; });
    s.statut = "publiee"; var ph = PHx(s.ph); if (ph && ph.st === "nouveau") ph.st = "confiance";
  }
  function effacer(ids) {
    S.photos = S.photos.filter(function (p) { return ids.indexOf(p.id) < 0; });
    S.sig = S.sig.filter(function (g) { return ids.indexOf(g.photo) < 0; });
    ids.forEach(function (k) { [k, k + "_s"].forEach(function (x) { if (urls[x]) { URL.revokeObjectURL(urls[x]); delete urls[x]; } }); });
    return tx("img", "readwrite", function (s) { ids.forEach(function (k) { s.delete(k); s.delete(k + "_s"); }); }).catch(function () { });
  }
  API.admin = {
    resume: function () {
      return ready.then(function () {
        var phs = {}; S.photos.forEach(function (p) { if (p.etat === "en_ligne") phs[p.ph] = 1; });
        return { attente: S.series.filter(function (s) { return s.statut === "attente"; }).length, sig: S.sig.filter(function (g) { return g.etat === "ouvert"; }).length, enLigne: S.photos.filter(function (p) { return p.etat === "en_ligne"; }).length, photographes: Object.keys(phs).length };
      });
    },
    attente: function () {
      return ready.then(function () {
        var L = S.series.filter(function (s) { return s.statut === "attente"; });
        var ph = S.photos.filter(function (p) { return L.some(function (s) { return s.id === p.serie; }); });
        return loadBlobs(ph).then(function () {
          return L.map(function (s) { var x = PHx(s.ph), c = C(s.course), F = ph.filter(function (p) { return p.serie === s.id; });
            return { id: s.id, at: s.at, photographe: Object.assign(pub(x), { mail: x.mail }), course: c ? c.nom : s.course, courseId: s.course, photos: F.map(view), dos: F.filter(function (p) { return p.dos.length; }).length }; });
        });
      });
    },
    publierSerie: function (id, exclus) { exclus = exclus || []; return ready.then(function () { var s = S.series.filter(function (x) { return x.id === id; })[0]; pubSerie(s, exclus); var ph = PHx(s.ph); mail(ph.mail, "Tes photos sont en ligne" + (exclus.length ? " (" + exclus.length + " non retenues)" : "")); return effacer(exclus).then(save); }); },
    refuserSerie: function (id) {
      return ready.then(function () { var s = S.series.filter(function (x) { return x.id === id; })[0]; s.statut = "refusee"; var ids = S.photos.filter(function (p) { return p.serie === id; }).map(function (p) { return p.id; }); mail(PHx(s.ph).mail, "Tes photos n'ont pas été publiées"); return effacer(ids).then(save); });
    },
    coursesAvecPhotos: function () { return ready.then(function () { return courses().map(function (c) { c.total = S.photos.filter(function (p) { return p.course === c.id && (p.etat === "en_ligne" || p.etat === "masquee"); }).length; return c; }).filter(function (c) { return c.total; }); }); },
    photos: function (course) {
      return ready.then(function () { var L = S.photos.filter(function (p) { return p.course === course && (p.etat === "en_ligne" || p.etat === "masquee"); }).sort(function (a, b) { return a.t < b.t ? -1 : 1; });
        return loadBlobs(L).then(function () { return { photos: L.map(view), photographes: S.photographes.map(pub) }; }); });
    },
    masquer: function (ids, oui) { return ready.then(function () { S.photos.forEach(function (p) { if (ids.indexOf(p.id) >= 0) p.etat = oui ? "masquee" : "en_ligne"; }); return save(); }); },
    supprimer: function (ids) {
      return ready.then(function () { var phs = {}; S.photos.forEach(function (p) { if (ids.indexOf(p.id) >= 0) phs[p.ph] = (phs[p.ph] || 0) + 1; });
        Object.keys(phs).forEach(function (k) { mail(PHx(k).mail, phs[k] + " photo(s) retirée(s) du site"); }); return effacer(ids).then(save); });
    },
    dossards: function (id, dos) { return ready.then(function () { P(id).dos = dos; return save(); }); },
    photographes: function () {
      return ready.then(function () { return S.photographes.map(function (p) { var n = S.photos.filter(function (x) { return x.ph === p.id && x.etat === "en_ligne"; }).length;
        return Object.assign(pub(p), { prenom: p.prenom, nomFam: p.nom, mail: p.mail || "", st: p.st, n: n, inv: p.inv || null }); }); });
    },
    annulerInvitation: function (id) { return ready.then(function () { S.photographes = S.photographes.filter(function (p) { return !(p.id === id && p.st === "invitation"); }); return save(); }); },
    statut: function (id, st) { return ready.then(function () { PHx(id).st = st; return save(); }); },
    inviter: function (prenom, nomF, mailI) {
      return ready.then(function () {
        var code = Math.random().toString(36).slice(2, 8), exp = new Date(Date.now() + 30 * 864e5).toISOString();
        var p = { id: uid("p"), prenom: prenom, nom: nomF, mail: (mailI || "").toLowerCase(), st: "invitation", inv: { code: code, exp: exp }, depuis: now() };
        S.photographes.push(p);
        return save().then(function () { return { code: code, exp: exp, lien: "https://dossardpei.re/photos/depot/?i=" + code }; });
      });
    },
    signalements: function () {
      return ready.then(function () { var L = S.sig.filter(function (g) { return g.etat === "ouvert"; }).sort(function (a, b) { return a.enfant === b.enfant ? (a.at < b.at ? 1 : -1) : a.enfant ? -1 : 1; });
        var ph = L.map(function (g) { return P(g.photo); }).filter(Boolean);
        return loadBlobs(ph).then(function () { return L.map(function (g) { var p = P(g.photo), c = C(g.course); return Object.assign({}, g, { course: c ? c.nom : g.course, courseId: g.course, photo: p ? view(p) : null, photographe: p ? nom(PHx(p.ph)) : "" }); }); }); });
    },
    traiter: function (id, action) {
      return ready.then(function () {
        var g = S.sig.filter(function (x) { return x.id === id; })[0], p = P(g.photo); g.etat = "traite"; g.action = action;
        if (action === "ajouter" && p && p.dos.indexOf(g.dos) < 0) p.dos.push(g.dos);
        if (action === "masquer" && p) p.etat = "masquee";
        if (action === "remettre" && p) p.etat = "en_ligne";
        if (action === "supprimer" && p) { mail(PHx(p.ph).mail, "Une photo retirée à la demande d'une personne photographiée"); return effacer([p.id]).then(save); }
        return save();
      });
    }
  };
  window.PP = API;
})();
