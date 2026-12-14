/* Photos péi : pages publiques (accueil, page course, dépôt). Données : window.PP (photos/store.js). */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)); };
  var MO = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
  function dfr(d) { var p = d.split("-"); return (+p[2]) + " " + MO[+p[1] - 1] + " " + p[0]; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function hh(t) { return t ? t.replace(":", " h ") : ""; }
  function plur(n, s, p) { return n + " " + (n > 1 ? (p || s + "s") : s); }
  var IDX = /index\.html$/.test(location.pathname) ? "index.html" : "";
  function L(path) { return PP.ROOT + path + (path.slice(-1) === "/" ? IDX : ""); }
  function url(u) { u = String(u || "").trim(); if (!u) return ""; if (/^@?[\w.]+$/.test(u) && u.indexOf(".") < 0) return "https://www.instagram.com/" + u.replace("@", "") + "/"; if (!/^https?:\/\//.test(u)) u = "https://" + u; return /^https?:\/\/[^\s"<>]+$/.test(u) ? u : ""; }
  var IG = '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4.2" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
  var FB = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M13.5 21v-7.5H16l.4-3h-2.9V8.6c0-.9.3-1.5 1.5-1.5h1.5V4.4c-.3 0-1.2-.1-2.2-.1-2.2 0-3.7 1.3-3.7 3.8v2.4H8v3h2.6V21z"/></svg>';
  var WEB = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/></svg>';
  function socs(p) {
    var h = "", a = function (u, l, i) { u = url(u); if (u) h += '<a href="' + esc(u) + '" target="_blank" rel="noopener" aria-label="' + l + " de " + esc(p.nom) + '">' + i + "</a>"; };
    a(p.ig, "Instagram", IG); a(p.fb, "Facebook", FB); a(p.site, "Site", WEB); return '<span class="socs">' + h + "</span>";
  }
  function ini(n) { return String(n).split(" ").filter(Boolean).map(function (w) { return w[0]; }).join("").slice(0, 2).toUpperCase(); }
  var page = document.body.dataset.page;
  var noKb = function () { var a = document.activeElement; if (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)) a.blur(); };
  window.addEventListener("pageshow", noKb); setTimeout(noKb, 0); setTimeout(noKb, 400);

  /* ---------- petit dialogue maison (window.confirm n'existe pas partout) ---------- */
  function dlg(html, wire) {
    var f = $("#dform"), box = $("#formbox"); box.innerHTML = html;
    box.onclick = function (e) { if (e.target.closest("[data-c]")) { e.preventDefault(); f.close(); } };
    if (wire) wire(box, function () { f.close(); });
    if (!f.open) f.showModal();
    var x = box.querySelector("input,select,button:not([data-c])"); if (x) x.focus();
  }

  /* ---------- bandeau « aperçu » ---------- */
  var demo = $(".demo");
  if (demo && PP.demo) {
    demo.innerHTML = 'Aperçu : images de démonstration, rien ne quitte ton navigateur. <a href="' + L("photos/admin-apercu/") + '">Admin › Photos</a> · <button type="button" id="reset">Remettre à zéro</button>';
    $("#reset").onclick = function () {
      dlg('<h2>Remettre l\'aperçu à zéro ?</h2><p>Les photos que tu as déposées pendant l\'essai et tes actions dans l\'admin seront effacées de ce navigateur.</p><p class="acts2"><button class="btn" data-ok>Remettre à zéro</button> <button class="btn ghost" data-c>Annuler</button></p>',
        function (b, close) { $("[data-ok]", b).onclick = function () { PP.remettreAZero().then(function () { close(); location.reload(); }); }; });
    };
    PP.ready.then(function () { if (!PP.persistant) demo.insertAdjacentHTML("beforeend", "<br><small>Ce navigateur ne garde pas les données : l'essai repart à zéro à chaque page.</small>"); });
  }
  var toastT;
  function toast(m) { var t = $("#ptoast"); if (!t) { t = document.createElement("div"); t.id = "ptoast"; t.setAttribute("role", "status"); document.body.appendChild(t); } t.textContent = m; t.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(function () { t.classList.remove("on"); }, 3200); }
  
  /* =============== accueil =============== */
  if (page === "hub") PP.accueil().then(function (d) {
    /* saison : l'accueil ne montre que la saison en cours ; les saisons passées sont sur /photos/?saison=AAAA */
    var now = new Date(), cur = String(now.getFullYear()), want = (new URLSearchParams(location.search).get("saison") || "").replace(/\D/g, "") || cur;
    var years = {}; d.courses.forEach(function (c) { years[c.date.slice(0, 4)] = 1; });
    d.courses = d.courses.filter(function (c) { return c.date.slice(0, 4) === want; });
    $("#ctitle").textContent = want === cur ? "Saison " + cur + " en photos" : "Saison " + want + " (archives)";
    var past = Object.keys(years).filter(function (y) { return y !== want && y !== cur && y < cur; }).sort().reverse();
    var sz = $("#saisons"), lk = [];
    if (want !== cur) lk.push('<a href="' + L("photos/") + '">‹ Saison ' + cur + "</a>");
    if (past.length) lk.push("Saisons précédentes : " + past.map(function (y) { return '<a href="' + L("photos/") + "?saison=" + y + '">' + y + " ›</a>"; }).join(" · "));
    if (lk.length) { sz.innerHTML = lk.join(" · "); sz.hidden = false; }
    function draw(q) {
      q = (q || "").toLowerCase();
      var L2 = d.courses.filter(function (c) { return !q || (c.nom + " " + c.commune).toLowerCase().indexOf(q) >= 0; });
      $("#clist").innerHTML = L2.map(function (c) {
        var d = new Date(c.date + "T12:00:00"), j = ["dim.", "lun.", "mar.", "mer.", "jeu.", "ven.", "sam."][d.getDay()];
        return '<a class="lcd2" href="' + L("photos/" + c.id + "/") + '"><span class="lpost2">' + (c.poster ? '<img src="' + esc(c.poster) + '" data-fb="' + esc(c.cover) + '" alt="Affiche : ' + esc(c.nom) + '" loading="lazy">' : '<img src="' + esc(c.cover) + '" alt="" loading="lazy">') +
          '<span class="ldt2"><small>' + j + '</small><b>' + d.getDate() + '</b></span><span class="nb2" aria-label="' + plur(c.n, "photo") + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.6"/></svg>' + c.n + '</span></span><span class="lbody2"><span class="lnm2">' + esc(c.nom) + '</span><span class="lmt2">' + esc(c.commune) + " · " + dfr(c.date) + '</span><span class="lst2">' + plur(c.np, "photographe") + "</span></span></a>";
      }).join("") || '<p class="empty">' + (q ? "Aucune course ne correspond." : "Aucune photo publiée pour le moment.") + "</p>";
    }
    draw(); $("#q").addEventListener("input", function (e) { draw(e.target.value); });
    $("#clist").addEventListener("error", function (e) { var i = e.target; if (i.tagName === "IMG" && i.dataset.fb && i.src.indexOf(i.dataset.fb) < 0) { i.src = i.dataset.fb; i.alt = ""; i.parentNode.classList.remove("aff"); } }, true);
    var phs = $("#phlist").closest(".grp"); if (phs) phs.hidden = !d.photographes.length;
    if (!d.courses.length) { var sb = $("#q") && $("#q").closest(".hfind"); if (sb) sb.hidden = true; }
    $("#phlist").innerHTML = d.photographes.map(function (p) { return '<div class="ph"><span class="av">' + esc(ini(p.nom)) + "</span><span><b>" + esc(p.nom) + "</b><small>" + plur(p.n, "photo") + " · " + plur(p.courses, "course") + "</small></span>" + socs(p) + "</div>"; }).join("");
  });

  /* =============== page course =============== */
  if (page === "course") {
    var cid = document.body.dataset.course, D = null, PH = {}, sel = "", bib = "", cur = [], at = 0, lb = $("#dlb"), chips = $("#phchips");
    var load = function () { return PP.course(cid).then(function (d) { D = d; PH = {}; d.photographes.forEach(function (p) { PH[p.id] = p; }); }); };
    var drawChips = function () {
      if (D.photographes.length < 2) { chips.innerHTML = ""; chips.hidden = true; return; }
      chips.hidden = false;
      chips.innerHTML = '<button type="button" class="' + (sel ? "" : "on") + '" data-ph="">Tous</button>' + D.photographes.map(function (p) {
        return '<button type="button" class="' + (sel === p.id ? "on" : "") + '" data-ph="' + esc(p.id) + '">' + esc(p.nom) + " <b>" + D.photos.filter(function (x) { return x.ph === p.id; }).length + "</b></button>";
      }).join("");
    };
    chips.onclick = function (e) { var b = e.target.closest("button"); if (!b) return; sel = b.dataset.ph; drawChips(); draw(); };
    var draw = function () {
      $("#cstats").textContent = D.photos.length ? plur(D.photos.length, "photo") + " · " + plur(D.photographes.length, "photographe") : "";
      cur = D.photos.filter(function (p) { return (!sel || p.ph === sel) && (!bib || p.dos.indexOf(+bib) >= 0); });
      var info = $("#bibinfo");
      if (!D.photos.length) {
        info.textContent = "";
        $("#plist").innerHTML = '<div class="nophoto"><h2>Pas encore de photos pour cette course</h2><p>Tu as pris des photos ce jour-là ? Dépose-les : elles seront affichées avec ton nom et tes réseaux.</p><a class="btn" href="' + L("photos/depot/") + "?c=" + encodeURIComponent(cid) + '">Déposer mes photos</a></div>';
        return;
      }
      if (bib) {
        info.innerHTML = (cur.length ? "<b>" + plur(cur.length, "photo") + "</b> avec le dossard <b>" + esc(bib) + "</b>." : "Aucune photo trouvée pour le dossard <b>" + esc(bib) + "</b> pour l'instant.") +
          ' Les numéros sont lus par ordinateur, il peut en manquer : <button type="button" id="all">voir toutes les photos</button>' + (sel ? "" : " autour de ton heure de passage") + ".";
        $("#all").onclick = function () { $("#bib").value = ""; bib = ""; draw(); };
      } else info.textContent = "";
      var g = {}; cur.forEach(function (p, i) { var h = (p.t || "--").slice(0, 2); (g[h] = g[h] || []).push(i); });
      $("#plist").innerHTML = Object.keys(g).sort().map(function (h) {
        return '<section class="hgrp"><h2>' + (h === "--" ? "Heure inconnue" : (+h) + " h") + "<small>" + plur(g[h].length, "photo") + '</small></h2><div class="thumbs">' + g[h].map(function (i) {
          var p = cur[i]; return '<button type="button" class="th' + (bib ? " hit" : "") + '" data-i="' + i + '" style="background-image:url(\'' + esc(p.thumb) + '\')" aria-label="Photo de ' + esc((PH[p.ph] || {}).nom) + (p.t ? ", " + p.t : "") + '">' + (p.t ? "<i>" + hh(p.t) + "</i>" : "") + "</button>";
        }).join("") + "</div></section>";
      }).join("");
    };
    var open = function (i) {
      if (!cur.length) return; at = (i + cur.length) % cur.length; var p = cur[at], ph = PH[p.ph] || { nom: "" };
      lb.innerHTML = '<div class="lbin"><div class="lbt"><span>' + (at + 1) + " / " + cur.length + (p.t ? " · " + hh(p.t) : "") + '</span><button class="ib" data-x aria-label="Fermer">×</button></div><div class="lbimg"><img src="' + esc(p.src) + '" alt="Photo de ' + esc(ph.nom) + '"><button class="ib nav prev" data-p aria-label="Précédente">‹</button><button class="ib nav next" data-n aria-label="Suivante">›</button></div>' +
        '<div class="lbb"><div class="cred"><span class="av">' + esc(ini(ph.nom)) + "</span><span><b>© " + esc(ph.nom) + "</b><small>Photo publiée avec son accord</small></span>" + socs(ph) + '</div><div class="dos">Dossards : ' + (p.dos.length ? p.dos.map(function (n) { return "<span>" + n + "</span>"; }).join("") : "aucun lu") +
        '</div><div class="acts"><button data-me>C\'est moi</button>' + (D.photographes.length > 1 ? '<button data-ph="' + esc(p.ph) + '">Ses autres photos</button>' : "") + '<button class="rm" data-rm>Retirer cette photo</button></div></div></div>';
      if (!lb.open) lb.showModal();
    };
    lb.onclick = function (e) {
      var t = e.target.closest("button"); if (!t) return;
      if (t.hasAttribute("data-x")) lb.close(); else if (!cur.length || !lb.querySelector(".lbb")) return; else if (t.hasAttribute("data-p")) open(at - 1); else if (t.hasAttribute("data-n")) open(at + 1);
      else if (t.hasAttribute("data-me")) moi(); else if (t.hasAttribute("data-rm")) retirer();
      else if (t.dataset.ph) { lb.close(); sel = t.dataset.ph; bib = ""; $("#bib").value = ""; drawChips(); draw(); }
    };
    var x0 = null;
    lb.addEventListener("touchstart", function (e) { if (e.target.closest(".lbimg")) x0 = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener("touchend", function (e) { if (x0 == null) return; var dx = e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > 50) open(at + (dx < 0 ? 1 : -1)); });
    document.addEventListener("keydown", function (e) { if (!lb.open || $("#dform").open) return; if (e.key === "ArrowLeft") open(at - 1); if (e.key === "ArrowRight") open(at + 1); });
    var moi = function () {
      var p = cur[at];
      dlg('<h2>C\'est toi sur cette photo ?</h2><p>Donne ton numéro de dossard : on l\'ajoute à la photo, et elle sortira quand tu le cherches.</p><form id="fme" novalidate><label>N° de dossard<input name="dos" inputmode="numeric" pattern="[0-9]*" maxlength="5" required></label><p class="ferr" hidden>Indique ton numéro de dossard (des chiffres).</p><p class="acts2"><button class="btn">Envoyer</button> <button type="button" class="btn ghost" data-c>Annuler</button></p></form>',
        function (b, close) {
          $("#fme", b).onsubmit = function (e) {
            e.preventDefault(); var v = this.dos.value.replace(/\D/g, ""); if (!v) { $(".ferr", b).hidden = false; this.dos.focus(); return; }
            PP.signaler({ k: "moi", photo: p.id, dos: v }).then(function () { b.innerHTML = '<h2>Merci !</h2><p>Le dossard <b>' + esc(v) + '</b> sera ajouté à la photo après vérification, en général dans la journée.</p><p class="acts2"><button class="btn" data-c>Fermer</button></p>'; });
          };
        });
    };
    var retirer = function () {
      var p = cur[at];
      dlg('<h2>Retirer cette photo</h2><form id="frm" novalidate><fieldset class="radios"><legend>Pourquoi ?</legend>' +
        [["moi", "C'est moi et je ne veux pas qu'elle soit en ligne"], ["enfant", "Mon enfant est sur la photo"], ["autre", "Autre raison"]].map(function (r, i) { return '<label><input type="radio" name="r" value="' + r[0] + '"' + (i ? "" : " checked") + "> " + r[1] + "</label>"; }).join("") +
        '</fieldset><p class="rinfo" id="rinfo">La photo est retirée dès qu\'on a vérifié ta demande, en général dans la journée.</p><label id="rautre" hidden>Précise <textarea name="txt" rows="2"></textarea></label><label>Ton adresse mail <small>(facultatif, pour te répondre)</small><input type="email" name="mail" autocomplete="email"></label><p class="ferr" hidden>Cette adresse mail ne semble pas complète.</p><p class="acts2"><button class="btn">Envoyer la demande</button> <button type="button" class="btn ghost" data-c>Annuler</button></p></form>',
        function (b) {
          var f = $("#frm", b);
          f.onchange = function () { var r = f.r.value; $("#rinfo", b).textContent = r === "enfant" ? "La photo est masquée tout de suite, dès l'envoi de ta demande. On vérifie ensuite." : "La photo est retirée dès qu'on a vérifié ta demande, en général dans la journée."; $("#rautre", b).hidden = r !== "autre"; };
          f.onsubmit = function (e) {
            e.preventDefault(); var m = f.mail.value.trim(); if (m && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m)) { $(".ferr", b).hidden = false; f.mail.focus(); return; }
            var r = f.r.value, raison = r === "moi" ? "C'est moi et je ne veux pas qu'elle soit en ligne" : r === "enfant" ? "Mon enfant est sur la photo" : "Autre : " + f.txt.value.trim();
            PP.signaler({ k: "retirer", photo: p.id, raison: raison, enfant: r === "enfant", mail: m }).then(function (res) {
              if (res.masquee) { b.innerHTML = "<h2>C'est fait</h2><p>La photo n'est plus visible sur le site. On vérifie ensuite la demande.</p><p class=\"acts2\"><button class=\"btn\" data-c>Fermer</button></p>"; lb.close(); load().then(function () { drawChips(); draw(); }); }
              else b.innerHTML = "<h2>Demande envoyée</h2><p>On la traite en général dans la journée" + (m ? " et on peut te répondre à " + esc(m) : "") + ".</p><p class=\"acts2\"><button class=\"btn\" data-c>Fermer</button></p>";
            });
          };
        });
    };
    $("#bib").addEventListener("input", function (e) { bib = e.target.value.replace(/\D/g, ""); draw(); });
    var cp = $("#cposter");
    var poster = function () {
      if (!D.poster) return; cp.hidden = false; cp.innerHTML = '<img src="' + esc(D.poster) + '" alt="Affiche : ' + esc(D.nom) + '">';
      cp.querySelector("img").addEventListener("error", function () { cp.hidden = true; });
      cp.onclick = function () { lb.innerHTML = '<div class="lbin"><div class="lbt"><span>Affiche · ' + esc(D.nom) + '</span><button class="ib" data-x aria-label="Fermer">×</button></div><div class="lbimg"><img src="' + esc(D.posterLg || D.poster) + '" alt="Affiche : ' + esc(D.nom) + '"></div><div></div></div>'; lb.showModal(); };
    };
    load().then(function () { poster(); drawChips(); draw(); var m = /^#lb(\d+)$/.exec(location.hash); if (m) open(+m[1]); });
    $("#plist").onclick = function (e) { var b = e.target.closest(".th"); if (b) open(+b.dataset.i); };
  }

  /* =============== dépôt =============== */
  if (page === "depot") {
    var q = new URLSearchParams(location.search), F = $("#depot"), items = [], inv = q.get("i") || "", MAXN = 300, busy = false;
    try { var mem = JSON.parse(localStorage.getItem("pp-photographe") || "null"); if (mem) ["prenom", "nom", "mail", "ig", "fb", "site"].forEach(function (k) { if (mem[k] && F[k]) F[k].value = mem[k]; }); } catch (e) { }
    PP.toutesCourses().then(function (L2) {
      var today = new Date(), iso = today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0") + "-" + String(today.getDate()).padStart(2, "0");
      var want = q.get("c") || "";
      F.course.innerHTML = '<option value="">Choisis la course</option>' + L2.filter(function (c) { var lim = new Date(today.getTime() - 30 * 864e5), lisoo = lim.getFullYear() + "-" + String(lim.getMonth() + 1).padStart(2, "0") + "-" + String(lim.getDate()).padStart(2, "0"); return c.date <= iso && (c.date.slice(0, 4) === iso.slice(0, 4) || c.date >= lisoo); }).map(function (c) { return '<option value="' + esc(c.id) + '"' + (c.id === want ? " selected" : "") + ">" + esc(c.nom) + " · " + c.date.slice(8, 10) + "/" + c.date.slice(5, 7) + "</option>"; }).join("");
    });
    if (inv) PP.invitation(inv).then(function (r) {
      var iv = $("#invite"); iv.hidden = false;
      if (r.erreur) { iv.className = "invite bad"; iv.innerHTML = r.erreur === "expire" ? "<b>Ce lien d'invitation a expiré.</b> Tu peux quand même déposer tes photos : la première série sera vérifiée avant la mise en ligne." : "<b>Ce lien d'invitation n'est pas reconnu.</b> Tu peux quand même déposer tes photos : la première série sera vérifiée avant la mise en ligne."; inv = ""; return; }
      iv.innerHTML = "<b>Bonjour " + esc(r.prenom) + " !</b> Ce lien t'a été envoyé par Dossard Péi : tes photos seront publiées directement, sans attente.";
      if (F.prenom.value !== r.prenom || F.nom.value !== r.nom) ["mail", "ig", "fb", "site"].forEach(function (k) { F[k].value = ""; });
      F.prenom.value = r.prenom; F.nom.value = r.nom;
      $("#premiere").textContent = "Avec ton lien d'invitation, tes photos sont publiées directement.";
    });

    /* EXIF : heure de prise de vue et position, lues dans le fichier (JPEG) */
    var exif = function (file) {
      return file.slice(0, 196608).arrayBuffer().then(function (buf) {
        var v = new DataView(buf); if (v.getUint16(0) !== 0xFFD8) return null; var o = 2;
        while (o + 4 < v.byteLength) {
          var mk = v.getUint16(o), ln = v.getUint16(o + 2);
          if (mk === 0xFFE1 && v.getUint32(o + 4) === 0x45786966) return tiff(v, o + 10);
          if ((mk & 0xFF00) !== 0xFF00) break; o += 2 + ln;
        }
        return null;
      }).catch(function () { return null; });
    };
    function tiff(v, b) {
      var le = v.getUint16(b) === 0x4949, u16 = function (o) { return v.getUint16(b + o, le); }, u32 = function (o) { return v.getUint32(b + o, le); };
      var ifd = function (o) { var r = {}, n = u16(o); for (var i = 0; i < n; i++) { var e = o + 2 + i * 12; r[u16(e)] = { t: u16(e + 2), n: u32(e + 4), o: e + 8 }; } return r; };
      var str = function (e) { var off = e.n > 4 ? u32(e.o) : e.o, s = ""; for (var i = 0; i < e.n - 1; i++) s += String.fromCharCode(v.getUint8(b + off + i)); return s; };
      var rat = function (e) { var off = u32(e.o), a = []; for (var i = 0; i < e.n; i++) a.push(u32(off + i * 8) / (u32(off + i * 8 + 4) || 1)); return a; };
      try {
        var r = {}, i0 = ifd(u32(4)), dt = "";
        if (i0[0x8769]) { var ex = ifd(u32(i0[0x8769].o)); if (ex[0x9003]) dt = str(ex[0x9003]); }
        if (!dt && i0[0x0132]) dt = str(i0[0x0132]);
        var m = /^(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d)/.exec(dt); if (m) { r.date = m[1] + "-" + m[2] + "-" + m[3]; r.t = m[4] + ":" + m[5]; }
        if (i0[0x8825]) { var g = ifd(u32(i0[0x8825].o)); if (g[2] && g[4]) { var la = rat(g[2]), lo = rat(g[4]), dd = function (a) { return a[0] + a[1] / 60 + a[2] / 3600; };
          var cl = function (k) { return g[k] ? String.fromCharCode(v.getUint8(b + g[k].o)) : ""; }; r.gps = [+(dd(la) * (cl(1) === "S" ? -1 : 1)).toFixed(5), +(dd(lo) * (cl(3) === "W" ? -1 : 1)).toFixed(5)]; } }
        return r;
      } catch (e) { return null; }
    }
    var decode = function (file) {
      if (window.createImageBitmap) return createImageBitmap(file, { imageOrientation: "from-image" }).catch(function () { return img(file); });
      return img(file);
    };
    function img(file) { return new Promise(function (ok, ko) { var i = new Image(), u = URL.createObjectURL(file); i.onload = function () { ok(i); }; i.onerror = function () { URL.revokeObjectURL(u); ko(new Error("format")); }; i.src = u; }); }
    var toBlob = function (c, q2) { return new Promise(function (ok) { c.toBlob(ok, "image/jpeg", q2); }); };
    function scale(bm, max, mark) {
      var w = bm.width, h = bm.height, k = Math.min(1, max / Math.max(w, h)), c = document.createElement("canvas");
      c.width = Math.round(w * k); c.height = Math.round(h * k); var x = c.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(bm, 0, 0, c.width, c.height);
      if (mark) { var fs = Math.max(14, Math.round(Math.max(c.width, c.height) * 0.017)); x.font = "600 " + fs + "px -apple-system,Segoe UI,Roboto,Arial,sans-serif"; x.textAlign = "right"; x.textBaseline = "bottom";
        x.shadowColor = "rgba(0,0,0,.55)"; x.shadowBlur = fs * 0.4; x.fillStyle = "rgba(255,255,255,.88)"; x.fillText("© " + mark, c.width - fs, c.height - fs * 0.8); }
      return c;
    }
    var fl = $("#flist");
    fl.addEventListener("error", function (e) { if (e.target.tagName === "IMG") e.target.classList.add("noprev"); }, true);
    function row(it) {
      return '<li data-k="' + it.k + '" class="' + (it.err ? "err" : "") + '"><img src="' + esc(it.prev) + '" alt=""><div class="fm"><div class="fn"><b>' + esc(it.name) + "</b><span class=\"st\">" + esc(it.err || it.st) + "</span></div><progress max=\"100\" value=\"" + (it.v || 0) + "\"></progress>" +
        (it.err ? "" : '<input placeholder="N° de dossard (facultatif), ex. 154, 87" inputmode="numeric" aria-label="Numéros de dossard sur ' + esc(it.name) + '" value="' + esc(it.dosTxt || "") + '">') + '</div><button type="button" class="rmf" aria-label="Retirer ' + esc(it.name) + '">×</button></li>';
    }
    function count() {
      var ok = items.filter(function (i) { return !i.err; }).length, mb = items.reduce(function (a, i) { return a + (i.err ? 0 : i.file.size); }, 0) / 1048576;
      $("#fcount").textContent = items.length ? plur(ok, "photo") + " prête" + (ok > 1 ? "s" : "") + " (" + mb.toFixed(0) + " Mo sur ton appareil, environ " + Math.max(1, Math.round(ok * 0.45)) + " Mo à envoyer)" + (items.length - ok ? " · " + plur(items.length - ok, "fichier") + " non lu" + (items.length - ok > 1 ? "s" : "") : "") : "";
    }
    var kseq = 0;
    function addFiles(list) {
      if (busy) return;
      var arr = [].slice.call(list), skip = 0;
      arr.forEach(function (file) {
        if (items.some(function (i) { return i.name === file.name && i.file.size === file.size; })) { skip++; return; }
        if (items.length >= MAXN) { skip++; return; }
        var it = { k: ++kseq, file: file, name: file.name, st: "prête", prev: URL.createObjectURL(file) };
        if (!/^image\//.test(file.type) && !/\.(jpe?g|png|heic|heif|webp)$/i.test(file.name)) it.err = "pas une image";
        items.push(it); fl.insertAdjacentHTML("beforeend", row(it));
        if (!it.err) exif(file).then(function (x) { it.exif = x; if (x && x.t) { it.st = "prise à " + hh(x.t); var s = fl.querySelector('[data-k="' + it.k + '"] .st'); if (s) s.textContent = it.st; } });
      });
      if (skip) toast(items.length >= MAXN ? "300 photos au plus par envoi : fais un deuxième envoi pour les suivantes." : plur(skip, "photo") + " déjà dans la liste");
      count(); $("#ferr-ph").hidden = true;
    }
    $("#files").addEventListener("change", function (e) { addFiles(e.target.files); e.target.value = ""; });
    var drop = $("#drop");
    ["dragenter", "dragover"].forEach(function (t) { drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.add("over"); }); });
    ["dragleave", "drop"].forEach(function (t) { drop.addEventListener(t, function (e) { e.preventDefault(); drop.classList.remove("over"); if (t === "drop") addFiles(e.dataTransfer.files); }); });
    fl.addEventListener("click", function (e) { var b = e.target.closest(".rmf"); if (!b || busy) return; var li = b.closest("li"), k = +li.dataset.k; items = items.filter(function (i) { return i.k !== k; }); li.remove(); count(); });
    fl.addEventListener("input", function (e) { var li = e.target.closest("li"); if (!li) return; var it = items.filter(function (i) { return i.k === +li.dataset.k; })[0]; if (it) it.dosTxt = e.target.value; });
    var setRow = function (it, st, v) { var li = fl.querySelector('[data-k="' + it.k + '"]'); if (!li) return; if (st != null) li.classList.toggle("going", /…/.test(st)); if (st != null) li.classList.toggle("done", /✓/.test(st)); if (st != null) li.querySelector(".st").textContent = st; if (v != null) li.querySelector("progress").value = v; };

    F.addEventListener("submit", function (e) {
      e.preventDefault(); if (busy) return;
      $$(".ferr", F).forEach(function (x) { x.hidden = true; }); $$("[aria-invalid]", F).forEach(function (x) { x.removeAttribute("aria-invalid"); });
      var bad = [], need = function (el, ok, id) { if (!ok) { bad.push(el); el.setAttribute("aria-invalid", "true"); if (id) $(id).hidden = false; } };
      need(F.prenom, F.prenom.value.trim(), "#ferr-nom"); need(F.nom, F.nom.value.trim(), "#ferr-nom");
      need(F.mail, /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(F.mail.value.trim()), "#ferr-mail");
      need(F.course, F.course.value, "#ferr-course");
      var good = items.filter(function (i) { return !i.err; }); need($("#files"), good.length, "#ferr-ph");
      need(F.c1, F.c1.checked, "#ferr-cond"); need(F.c2, F.c2.checked, "#ferr-cond");
      if (bad.length) { var b0 = bad[0]; (b0.id === "files" ? $("#drop") : b0).scrollIntoView({ block: "center", behavior: "smooth" }); try { b0.focus({ preventScroll: true }); } catch (x) { } return; }
      var who = { prenom: F.prenom.value.trim(), nom: F.nom.value.trim(), mail: F.mail.value.trim(), ig: F.ig.value.trim(), fb: F.fb.value.trim(), site: F.site.value.trim(), inv: inv };
      try { localStorage.setItem("pp-photographe", JSON.stringify(who)); } catch (x) { }
      busy = true; F.classList.add("busy"); var btn = $("#send"); btn.disabled = true; btn.innerHTML = '<span class="spin" aria-hidden="true"></span>Envoi en cours…';
      var done = 0, failed = 0, mark = F.wm.checked ? who.prenom + " " + who.nom : "";
      var bar = $("#gprog"); bar.hidden = false;
      var gp = function () { bar.querySelector("span").textContent = done + " / " + good.length + " photos envoyées" + (failed ? " · " + failed + " en échec" : ""); bar.querySelector("progress").value = Math.round(100 * (done + failed) / good.length); };
      gp(); window.addEventListener("beforeunload", warn);
      PP.debut(who, F.course.value, good.length).then(function (s) {
        if (s.statut === "refuse") throw new Error("refuse");
        var i = 0;
        var next = function () {
          if (i >= good.length) return PP.fin(s.serie);
          var it = good[i++]; setRow(it, "réduction…", 0);
          return decode(it.file).then(function (bm) {
            var big = scale(bm, 2000, mark), sm = scale(bm, 600, ""); var w = big.width, h = big.height; if (bm.close) bm.close();
            return Promise.all([toBlob(big, 0.86), toBlob(sm, 0.78)]).then(function (bl) {
              setRow(it, "envoi… " + Math.round(bl[0].size / 1024) + " Ko", 0);
              var dos = (it.dosTxt || "").match(/\d+/g) || [];
              return PP.envoyer(s.serie, { blob: bl[0], thumb: bl[1], w: w, h: h, t: it.exif && it.exif.t || "", exif: it.exif || null, dos: dos.map(Number), name: it.name }, function (pct) { setRow(it, null, pct); });
            });
          }).then(function () { done++; setRow(it, "envoyée ✓", 100); gp(); }, function () { failed++; setRow(it, "non envoyée : format non lu, essaie en JPEG", 0); gp(); }).then(next);
        };
        return next().then(function (r) { r.direct = s.statut === "publiee"; return r; });
      }).then(function (r) {
        window.removeEventListener("beforeunload", warn); busy = false;
        var ok = $("#ok"), c = F.course.options[F.course.selectedIndex].text.replace(/ · .*$/, "");
        F.hidden = true; ok.hidden = false;
        ok.innerHTML = r.statut === "vide" ? "<h2>Aucune photo n'a pu être envoyée</h2><p>Les fichiers n'ont pas pu être lus. Essaie avec des photos en JPEG.</p><p><a class=\"btn\" href=\"" + L("photos/depot/") + "\">Recommencer</a></p>"
          : r.statut === "publiee" ? "<h2>Merci " + esc(who.prenom) + ", " + (r.n > 1 ? "tes " + r.n + " photos sont en ligne" : "ta photo est en ligne") + "</h2><p>Elles sont sur la page de <b>" + esc(c) + "</b>, avec ton nom et tes liens. Les numéros de dossard sont lus dans l'heure." + (failed ? " " + plur(failed, "fichier") + " n'a pas pu être lu." : "") + "</p><p class=\"acts2\"><a class=\"btn\" href=\"" + L("photos/" + r.course + "/") + "\">Voir la page de la course</a> <a class=\"btn ghost\" href=\"" + L("photos/depot/") + (inv ? "?i=" + encodeURIComponent(inv) : "") + "\">Déposer une autre course</a></p>"
          : "<h2>Merci " + esc(who.prenom) + ", on a bien reçu " + (r.n > 1 ? "tes " + r.n + " photos" : "ta photo") + "</h2><p>C'est ta première série : on la regarde avant la mise en ligne, en général dans la journée. Elle apparaîtra ensuite sur la page de la course. Tes prochaines séries depuis cet appareil seront publiées directement.</p><p class=\"acts2\"><a class=\"btn ghost\" href=\"" + L("photos/depot/") + "\">Déposer une autre course</a></p>";
        ok.scrollIntoView({ block: "start", behavior: "smooth" });
      }).catch(function (err) {
        window.removeEventListener("beforeunload", warn); busy = false; F.classList.remove("busy"); btn.disabled = false; btn.textContent = "Envoyer mes photos";
        toast(err && err.message === "refuse" ? "Ton compte ne peut plus déposer de photos. Écris-nous à contact@dossardpei.re." : "L'envoi s'est arrêté. Vérifie ta connexion et réessaie.");
      });
    });
    function warn(e) { e.preventDefault(); e.returnValue = ""; }
  }
})();
