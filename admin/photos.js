/* Admin › Photos. Module autonome : window.viewPhotos(el) dessine l'onglet dans el (par défaut #view).
   Données : window.PP.admin (photos/store.js). Utilise les classes de l'admin (.card, .btn, .bar, .bd…). */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function plur(n, s, p) { return n + " " + (n > 1 ? (p || s + "s") : s); }
  var J = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."];
  function quand(iso) { var d = new Date(iso); return J[d.getDay()] + " " + d.getDate() + "/" + (d.getMonth() + 1) + " à " + d.getHours() + " h " + String(d.getMinutes()).padStart(2, "0"); }
  function jour(iso) { var d = new Date(iso); return d.getDate() + "/" + (d.getMonth() + 1); }
  function note(m, err) { if (typeof window.toast === "function") return window.toast(m, err); var t = $("#ptoast"); if (!t) { t = document.createElement("div"); t.id = "ptoast"; t.setAttribute("role", "status"); document.body.appendChild(t); } t.textContent = m; t.classList.add("on"); clearTimeout(note.h); note.h = setTimeout(function () { t.classList.remove("on"); }, 3200); }
  var IDX = /index\.html$/.test(location.pathname) ? "index.html" : "";
  function pageCourse(id) { return PP.ROOT + "photos/" + id + "/" + IDX; }

  /* dialogue de confirmation maison */
  function ask(titre, texte, oui, danger) {
    return new Promise(function (ok) {
      var d = $("#pdlg"); if (!d) { d = document.createElement("dialog"); d.id = "pdlg"; d.className = "pdlg"; document.body.appendChild(d); }
      d.innerHTML = "<h3>" + esc(titre) + "</h3><p>" + texte + '</p><div class="pact"><button class="btn ' + (danger ? "d" : "p") + '" data-y>' + esc(oui) + '</button><button class="btn" data-n>Annuler</button></div>';
      d.onclick = function (e) { var b = e.target.closest("button"); if (!b) return; d.close(); ok(b.hasAttribute("data-y")); };
      d.oncancel = function () { ok(false); };
      d.showModal(); $("[data-n]", d).focus();
    });
  }
  function zoom(src) { var d = $("#pzoom"); if (!d) { d = document.createElement("dialog"); d.id = "pzoom"; d.className = "pzoom"; document.body.appendChild(d); d.onclick = function () { d.close(); }; } d.innerHTML = '<img src="' + esc(src) + '" alt=""><span>Toucher pour fermer</span>'; d.showModal(); }

  var TAB = "attente", SEL = {}, COURSE = "", FPH = "", FDOS = "", EL = null;
  var ST = { nouveau: ["c", "première série à valider"], confiance: ["l", "publie directement"], invite: ["l", "invité · publie directement"], invitation: ["h", "invitation envoyée"], bloque: ["x", "bloqué"] };

  function render() {
    var v = EL;
    return PP.admin.resume().then(function (R) {
      var nb = $("#nbp"); if (nb) { nb.textContent = R.attente + R.sig; nb.hidden = !(R.attente + R.sig); }
      var tabs = [["attente", "À valider", R.attente], ["photos", "Photos", 0], ["photographes", "Photographes", 0], ["sig", "Signalements", R.sig]];
      var head = '<h2>Photos <span class="psum">' + plur(R.enLigne, "photo") + " en ligne · " + plur(R.photographes, "photographe") + '</span></h2><div class="ptabs" role="tablist">' +
        tabs.map(function (t) { return '<button role="tab" data-pt="' + t[0] + '" aria-selected="' + (TAB === t[0]) + '">' + t[1] + (t[2] ? '<span class="bd a">' + t[2] + "</span>" : "") + "</button>"; }).join("") + "</div>";
      var body = TAB === "attente" ? attente() : TAB === "photos" ? photos() : TAB === "photographes" ? photographes() : signalements();
      return body.then(function (h) {
        v.innerHTML = head + '<div id="pbody">' + h + "</div>";
        $$("[data-pt]", v).forEach(function (b) { b.onclick = function () { TAB = b.dataset.pt; SEL = {}; render(); }; });
        wire(v);
      });
    });
  }

  /* ---------- À valider ---------- */
  var ATT = [];
  function attente() {
    return PP.admin.attente().then(function (L) {
      ATT = L;
      if (!L.length) return '<div class="empty">Rien à valider. Les premières séries des nouveaux photographes arrivent ici.</div>';
      return L.map(function (s) {
        var nsel = s.photos.filter(function (p) { return SEL[p.id]; }).length, ph = s.photographe;
        return '<div class="card pser" data-s="' + s.id + '"><h3>' + esc(ph.nom) + " · " + plur(s.photos.length, "photo") + '</h3><div class="pmeta"><span>' + esc(s.course) + "</span><span>déposé " + quand(s.at) + "</span><span>" + esc(ph.mail) + "</span>" +
          (ph.ig ? "<span>Instagram " + esc(ph.ig) + "</span>" : "") + (ph.fb ? "<span>" + esc(ph.fb) + "</span>" : "") + (ph.site ? "<span>" + esc(ph.site) + "</span>" : "") + "<span>" + s.dos + " avec dossard</span></div>" +
          '<p class="phint">Première série de ce photographe. Coche les photos à ne pas publier (personne gênée, photo ratée, hors sujet…).</p><div class="pg">' +
          s.photos.map(function (p) { return '<label style="background-image:url(\'' + esc(p.thumb) + '\')"><input type="checkbox" data-ps="' + p.id + '"' + (SEL[p.id] ? " checked" : "") + ' aria-label="Ne pas publier cette photo">' + (p.t ? "<i>" + p.t + "</i>" : "") + '<button type="button" class="pz" data-z="' + esc(p.src) + '" aria-label="Agrandir">⤢</button></label>'; }).join("") +
          '</div><div class="pact"><button class="btn p" data-a="pub">Tout publier</button><button class="btn" data-a="pubsel"' + (nsel ? "" : " disabled") + ">Publier sans les " + (nsel ? nsel + " " : "") + "cochées</button><button class=\"btn d\" data-a=\"ref\">Refuser la série</button></div>" +
          '<p class="phint">Après une première série publiée, ce photographe publie directement (modifiable dans Photographes).</p></div>';
      }).join("");
    });
  }

  /* ---------- Photos ---------- */
  var CUR = [];
  function photos() {
    return PP.admin.coursesAvecPhotos().then(function (CS) {
      if (!CS.length) return '<div class="empty">Aucune photo en ligne pour l\'instant.</div>';
      if (!CS.some(function (c) { return c.id === COURSE; })) COURSE = CS.sort(function (a, b) { return a.date < b.date ? 1 : -1; })[0].id;
      return PP.admin.photos(COURSE).then(function (d) {
        var PH = {}; d.photographes.forEach(function (p) { PH[p.id] = p; });
        var phs = []; d.photos.forEach(function (p) { if (phs.indexOf(p.ph) < 0) phs.push(p.ph); }); if (phs.indexOf(FPH) < 0) FPH = "";
        CUR = d.photos.filter(function (p) { return (!FPH || p.ph === FPH) && (!FDOS || p.dos.indexOf(+FDOS) >= 0); });
        var nsel = Object.keys(SEL).length, mas = d.photos.filter(function (p) { return p.etat === "masquee"; }).length;
        return '<div class="bar"><select id="pcourse" aria-label="Course">' + CS.map(function (c) { return '<option value="' + esc(c.id) + '"' + (c.id === COURSE ? " selected" : "") + ">" + esc(c.nom) + " (" + c.total + ")</option>"; }).join("") + "</select>" +
          (phs.length > 1 ? '<select id="pph" aria-label="Photographe"><option value="">Tous les photographes</option>' + phs.map(function (i) { return '<option value="' + esc(i) + '"' + (i === FPH ? " selected" : "") + ">" + esc(PH[i].nom) + "</option>"; }).join("") + "</select>" : "") +
          '<input class="search" id="pdos" inputmode="numeric" placeholder="N° de dossard" value="' + esc(FDOS) + '"><button class="btn s" data-a="all">Tout sélectionner</button><a class="btn s" href="' + pageCourse(COURSE) + '" target="_blank" rel="noopener">Voir la page ↗</a></div>' +
          '<p class="phint">' + plur(CUR.length, "photo") + (mas ? " · " + mas + " masquée" + (mas > 1 ? "s" : "") + " (invisible" + (mas > 1 ? "s" : "") + " sur le site)" : "") + ". Touche une photo pour la sélectionner.</p>" +
          '<div class="pg">' + CUR.map(function (p) { return '<label class="' + (p.etat === "masquee" ? "hid" : "") + '" style="background-image:url(\'' + esc(p.thumb) + '\')" title="' + esc(PH[p.ph].nom) + '"><input type="checkbox" data-ps="' + p.id + '"' + (SEL[p.id] ? " checked" : "") + ">" + (p.etat === "masquee" ? "<em>masquée</em>" : "") + "<i>" + (p.t || "") + (p.dos.length ? " · " + p.dos.join(", ") : "") + '</i><button type="button" class="pz" data-z="' + esc(p.src) + '" aria-label="Agrandir">⤢</button></label>'; }).join("") + "</div>" +
          (nsel ? '<div class="selbar"><b>' + plur(nsel, "sélectionnée", "sélectionnées") + '</b><button class="btn" data-a="none">Annuler</button>' + (nsel === 1 ? '<button class="btn" data-a="dos">Dossards</button>' : "") + '<button class="btn" data-a="show">Réafficher</button><button class="btn" data-a="hide">Masquer</button><button class="btn d" data-a="del">Supprimer</button></div>' : "");
      });
    });
  }

  /* ---------- Photographes ---------- */
  function photographes() {
    return PP.admin.photographes().then(function (L) {
      L.sort(function (a, b) { var o = { nouveau: 0, invitation: 1 }; return (o[a.st] == null ? 2 : o[a.st]) - (o[b.st] == null ? 2 : o[b.st]) || b.n - a.n; });
      return '<div class="card"><h3>Inviter un photographe</h3><p class="phint">Tu lui envoies un lien personnel, valable 30 jours. Ses photos seront publiées sans validation.</p><form id="pinv" class="pinv"><input name="p" placeholder="Prénom" required autocomplete="off"><input name="n" placeholder="Nom" required autocomplete="off"><input name="m" type="email" placeholder="Mail (facultatif)" autocomplete="off"><button class="btn p">Créer le lien</button></form><div id="plink"></div></div>' +
        '<div class="list">' + L.map(function (p) {
          var st = ST[p.st] || ["", p.st], lien = p.inv && p.st === "invitation" ? '<span class="m">Lien valable jusqu\'au ' + jour(p.inv.exp) + (new Date(p.inv.exp) < new Date() ? " (expiré)" : "") + "</span>" : "";
          var acts = { nouveau: [["confiance", "Publier sans vérification"], ["bloque", "Bloquer"]], confiance: [["nouveau", "Revérifier ses séries"], ["bloque", "Bloquer"]], invite: [["nouveau", "Revérifier ses séries"], ["bloque", "Bloquer"]], invitation: [["annuler", "Annuler l'invitation"]], bloque: [["nouveau", "Débloquer"]] }[p.st] || [];
          if (p.st !== "invitation") acts = acts.concat([["supprimer", "Supprimer le compte"]]);
          return '<div class="row prow" data-pn="' + esc(p.nom) + '" data-pc="' + p.n + '"><span class="ph">' + esc(p.nom.split(" ").map(function (w) { return w[0]; }).join("").slice(0, 2)) + '</span><span class="t"><span class="n">' + esc(p.nom) + ' <span class="bd ' + st[0] + '">' + esc(st[1]) + '</span></span><span class="m">' + plur(p.n, "photo") + " en ligne" + (p.mail ? " · " + esc(p.mail) : "") + (p.ig ? " · " + esc(p.ig) : "") + "</span>" + lien + '</span><span class="pact">' +
            acts.map(function (a) { return '<button class="btn s' + (a[0] === "bloque" || a[0] === "supprimer" ? " d" : "") + '" data-st="' + a[0] + '" data-id="' + esc(p.id) + '">' + a[1] + "</button>"; }).join("") + "</span></div>";
        }).join("") + "</div>";
    });
  }

  /* ---------- Signalements ---------- */
  function signalements() {
    return PP.admin.signalements().then(function (L) {
      if (!L.length) return '<div class="empty">Aucun signalement en attente.</div>';
      return '<div class="list">' + L.map(function (g) {
        var p = g.photo, img = p ? '<img src="' + esc(p.thumb) + '" alt="" data-z="' + esc(p.src) + '">' : "";
        var meta = '<div class="pmeta"><span>' + esc(g.course) + "</span><span>" + quand(g.at) + "</span>" + (g.photographe ? "<span>© " + esc(g.photographe) + "</span>" : "") + (g.mail ? "<span>" + esc(g.mail) + "</span>" : "") + "</div>";
        var a = function (k, l, c) { return '<button class="btn' + (c ? " " + c : "") + '" data-g="' + g.id + '" data-act="' + k + '">' + l + "</button>"; };
        var body = g.k === "moi" ? "<b>« C'est moi » : dossard " + g.dos + "</b>" + meta + (p && p.dos.length ? '<p class="phint">Dossards déjà sur la photo : ' + p.dos.join(", ") + "</p>" : "") + '<div class="pact">' + a("ajouter", "Ajouter le dossard " + g.dos, "p") + a("ignorer", "Ignorer") + "</div>"
          : g.enfant ? '<b>Demande de retrait <span class="bd x">enfant</span></b>' + meta + '<p class="praison">« ' + esc(g.raison) + " »</p><p class=\"phint\">Photo masquée dès la demande, sans attendre.</p><div class=\"pact\">" + a("supprimer", "Supprimer la photo", "d") + a("masquer", "Laisser masquée") + a("remettre", "Remettre en ligne") + "</div>"
          : "<b>Demande de retrait</b>" + meta + '<p class="praison">« ' + esc(g.raison) + ' »</p><div class="pact">' + a("supprimer", "Supprimer la photo", "d") + a("masquer", "Masquer") + a("ignorer", "Ignorer") + "</div>";
        return '<div class="card psig' + (g.enfant ? " urg" : "") + '">' + img + "<div>" + body + "</div></div>";
      }).join("") + "</div>";
    });
  }

  /* ---------- actions ---------- */
  function wire(v) {
    $$("[data-z]", v).forEach(function (b) { b.onclick = function (e) { e.preventDefault(); e.stopPropagation(); zoom(b.dataset.z); }; });
    $$("[data-ps]", v).forEach(function (c) { c.onchange = function () { if (c.checked) SEL[c.dataset.ps] = 1; else delete SEL[c.dataset.ps]; render(); }; });
    var pc = $("#pcourse", v); if (pc) pc.onchange = function () { COURSE = pc.value; SEL = {}; render(); };
    var pp = $("#pph", v); if (pp) pp.onchange = function () { FPH = pp.value; SEL = {}; render(); };
    var pd = $("#pdos", v); if (pd) pd.onchange = function () { FDOS = pd.value.replace(/\D/g, ""); SEL = {}; render(); };
    $$("[data-a]", v).forEach(function (b) {
      b.onclick = function () {
        var a = b.dataset.a, card = b.closest("[data-s]"), s = card && ATT.filter(function (x) { return x.id === card.dataset.s; })[0], ids = Object.keys(SEL);
        if (a === "pub") PP.admin.publierSerie(s.id, []).then(function () { note(plur(s.photos.length, "photo") + " publiée" + (s.photos.length > 1 ? "s" : "")); SEL = {}; render(); });
        else if (a === "pubsel") { var ex = s.photos.filter(function (p) { return SEL[p.id]; }).map(function (p) { return p.id; });
          PP.admin.publierSerie(s.id, ex).then(function () { note((s.photos.length - ex.length) + " publiées, " + ex.length + " écartées et effacées"); SEL = {}; render(); }); }
        else if (a === "ref") ask("Refuser la série ?", "Les " + s.photos.length + " photos de " + esc(s.photographe.nom) + " seront effacées sans être publiées.", "Refuser et effacer", true).then(function (y) { if (y) PP.admin.refuserSerie(s.id).then(function () { note("Série refusée"); render(); }); });
        else if (a === "all") { CUR.forEach(function (p) { SEL[p.id] = 1; }); render(); }
        else if (a === "none") { SEL = {}; render(); }
        else if (a === "hide" || a === "show") PP.admin.masquer(ids, a === "hide").then(function () { note(plur(ids.length, "photo") + (a === "hide" ? " masquée" : " réaffichée") + (ids.length > 1 ? "s" : "")); SEL = {}; render(); });
        else if (a === "del") ask("Supprimer " + plur(ids.length, "photo") + " ?", "Elles seront effacées du site et du stockage, sans retour possible.", "Supprimer définitivement", true).then(function (y) { if (y) PP.admin.supprimer(ids).then(function () { note(plur(ids.length, "photo") + " supprimée" + (ids.length > 1 ? "s" : "")); SEL = {}; render(); }); });
        else if (a === "dos") { var p = CUR.filter(function (x) { return x.id === ids[0]; })[0], d = $("#pdlg") || document.body.appendChild(Object.assign(document.createElement("dialog"), { id: "pdlg", className: "pdlg" }));
          d.innerHTML = '<h3>Dossards sur la photo</h3><img src="' + esc(p.thumb) + '" alt="" style="width:100%;border-radius:10px"><p><input id="pdin" value="' + esc(p.dos.join(", ")) + '" inputmode="numeric" style="width:100%"></p><div class="pact"><button class="btn p" data-y>Enregistrer</button><button class="btn" data-n>Annuler</button></div>';
          d.onclick = function (e) { var t = e.target.closest("button"); if (!t) return; if (t.hasAttribute("data-y")) { var n = ($("#pdin", d).value.match(/\d+/g) || []).map(Number); PP.admin.dossards(p.id, n).then(function () { d.close(); note("Dossards enregistrés"); render(); }); } else d.close(); };
          d.oncancel = null; d.showModal(); $("#pdin", d).focus(); }
      };
    });
    var f = $("#pinv", v);
    if (f) f.onsubmit = function (e) {
      e.preventDefault(); if (!f.p.value.trim() || !f.n.value.trim()) { note("Indique le prénom et le nom", true); return; }
      PP.admin.inviter(f.p.value.trim(), f.n.value.trim(), f.m.value.trim()).then(function (r) {
        var demo = PP.demo ? PP.ROOT + "photos/depot/" + IDX + "?i=" + r.code : "";
        TAB = "photographes";
        render().then(function () {
          $("#plink").innerHTML = '<div class="plink"><input readonly value="' + esc(r.lien) + '" aria-label="Lien d\'invitation"><button class="btn p" id="pcopy">Copier</button></div><p class="phint">Valable jusqu\'au ' + jour(r.exp) + ". Envoie-le par message ou par mail." + (demo ? ' Aperçu : <a href="' + esc(demo) + '">ouvrir le lien comme le photographe</a>.' : "") + "</p>";
          $("#pcopy").onclick = function () { var i = $("#plink input"); i.select(); (navigator.clipboard ? navigator.clipboard.writeText(r.lien) : Promise.reject()).then(function () { note("Lien copié"); }, function () { note("Sélectionne le lien pour le copier"); }); };
        });
      });
    };
    $$("[data-st]", v).forEach(function (b) {
      b.onclick = function () {
        var st = b.dataset.st, id = b.dataset.id;
        var go = function () { return (st === "annuler" ? PP.admin.annulerInvitation(id) : PP.admin.statut(id, st)).then(function () { note(st === "bloque" ? "Photographe bloqué : il ne peut plus déposer" : st === "annuler" ? "Invitation annulée" : "Statut modifié"); render(); }); };
        if (st === "supprimer") {
          var row = b.closest(".prow"), nm = row.dataset.pn, n = +row.dataset.pc;
          return ask("Supprimer le compte de " + nm + " ?", "Son compte" + (n ? " et ses " + plur(n, "photo") + " en ligne" : "") + " seront effacés du site et du stockage, avec ses séries en attente, sans retour possible. S'il redépose plus tard, il repassera par la validation.", "Supprimer le compte", true)
            .then(function (y) { if (y) PP.admin.supprimerPhotographe(id).then(function (r) { note("Compte supprimé" + (r && r.photos ? ", " + plur(r.photos, "photo") + " effacée" + (r.photos > 1 ? "s" : "") : "")); render(); }, function (e) { note(e.message || "Erreur", true); }); });
        }
        if (st === "bloque") ask("Bloquer ce photographe ?", "Il ne pourra plus déposer de photos. Ses photos déjà en ligne restent : masque-les dans l'onglet Photos si besoin.", "Bloquer", true).then(function (y) { if (y) go(); }); else go();
      };
    });
    $$("[data-g]", v).forEach(function (b) {
      b.onclick = function () {
        var act = b.dataset.act, go = function () { return PP.admin.traiter(b.dataset.g, act).then(function () { note({ ajouter: "Dossard ajouté", ignorer: "Signalement classé", masquer: "Photo masquée", remettre: "Photo remise en ligne", supprimer: "Photo supprimée" }[act]); render(); }); };
        if (act === "supprimer") ask("Supprimer la photo ?", "Elle sera effacée du site et du stockage, sans retour possible.", "Supprimer", true).then(function (y) { if (y) go(); }); else go();
      };
    });
  }

  window.viewPhotos = function (el) { EL = el || $("#view"); return render(); };
})();
