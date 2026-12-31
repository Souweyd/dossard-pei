/* Clubs péi (dossardpei.re/clubs/). La liste et la fiche du club demandé sont déjà écrites dans la page (tools/gen_clubs.py) :
   ce script les filtre, dessine la carte, ouvre les fiches et envoie les formulaires. Même dessin et mêmes gestes que l'accueil. */
(() => {
  "use strict";
  const WEB3_KEY = "2b5c040f-3abd-4227-b2db-786027df41b1";
  const TY = { "Athlé + trail": "mix", "Trail": "trail", "Trail + rando": "rando", "Multisport": "multi", "Athlétisme": "athle" }, TYPES = Object.keys(TY);
  // le centre de chaque commune (carte et « Près de moi »)
  const CO = { "Saint-Denis": [-20.88, 55.45], "Sainte-Marie": [-20.90, 55.53], "Sainte-Suzanne": [-20.91, 55.60], "Saint-André": [-20.96, 55.65], "Bras-Panon": [-21.00, 55.68], "Saint-Benoît": [-21.03, 55.71], "La Plaine-des-Palmistes": [-21.13, 55.63], "Salazie": [-21.03, 55.54], "Saint-Paul": [-21.01, 55.27], "Le Port": [-20.94, 55.30], "La Possession": [-20.93, 55.34], "Saint-Leu": [-21.17, 55.29], "Les Trois-Bassins": [-21.10, 55.31], "Les Avirons": [-21.24, 55.34], "L'Étang-Salé": [-21.27, 55.37], "Saint-Louis": [-21.29, 55.42], "Saint-Pierre": [-21.33, 55.48], "Le Tampon": [-21.24, 55.55], "Entre-Deux": [-21.23, 55.47], "Petite-Île": [-21.35, 55.56], "Saint-Joseph": [-21.37, 55.62], "Saint-Philippe": [-21.36, 55.77], "Sainte-Rose": [-21.13, 55.79], "Cilaos": [-21.13, 55.47] };
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const fold = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/œ/g, "oe").replace(/[-'’_.+()/]/g, " ").replace(/\bste\b/g, "sainte").replace(/\bst\b/g, "saint").replace(/\s+/g, " ").trim();
  const base = c => Object.keys(CO).find(k => c.startsWith(k)) || c.replace(/\s*\(.*$/, "");
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches, tel = () => matchMedia("(max-width: 760px)").matches;
  const pl = n => n + (n > 1 ? " clubs" : " club"), doux = () => reduced() ? "auto" : "smooth";
  const CROIX = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m7 7 10 10M17 7 7 17"/></svg>';
  let DATA = [], COURSES = {}, L = [], st = { q: "", sect: "", type: "", commune: "", ffa: "", jeunes: false, near: null }, view = "liste";

  /* ---------- recherche : chaque mot tapé doit se trouver dans le nom, la commune, le type ou les courses du club ; si rien ne sort, avec une faute de frappe ---------- */
  const STOP = new Set(["de", "des", "du", "d", "la", "le", "les", "l", "a", "au", "aux", "et", "en", "sur", "club", "clubs", "pei", "974", "reunion"]);
  const son = x => x.replace(/ph/g, "f").replace(/qu|k/g, "c").replace(/y/g, "i").replace(/(.)\1/g, "$1");
  function presque(a, b) { a = son(a); b = son(b); if (a === b) return true; const n = a.length, m = b.length, max = n > 7 ? 2 : 1; if (Math.abs(n - m) > max) return false;
    let p2 = [], p = Array.from({ length: m + 1 }, (_, j) => j);
    for (let i = 1; i <= n; i++) { const c = [i]; for (let j = 1; j <= m; j++) { const x = a[i - 1] === b[j - 1] ? 0 : 1; c[j] = Math.min(p[j] + 1, c[j - 1] + 1, p[j - 1] + x); if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) c[j] = Math.min(c[j], p2[j - 2] + 1); } p2 = p; p = c; }
    return p[m] <= max; }
  function chercheur() {
    const q = fold(st.q); if (!q) return () => true;
    let mots = q.split(" ").filter(w => !STOP.has(w)); if (!mots.length) mots = q.split(" ");
    const phrase = r => r.h.includes(q), tous = r => mots.every(w => r.h.includes(w.length > 4 && /s$/.test(w) ? w.slice(0, -1) : w));
    const flou = r => mots.every(w => r.h.includes(w) || (w.length > 3 && r.h.split(" ").some(x => x.length > 3 && presque(w, x))));
    return [phrase, tous].find(f => L.some(f)) || flou;
  }

  /* ---------- liste : écrite dans la page, on montre ou on cache ---------- */
  const km = (a, b) => { const R = 6371, r = Math.PI / 180, x = Math.sin((b[0] - a[0]) * r / 2) ** 2 + Math.cos(a[0] * r) * Math.cos(b[0] * r) * Math.sin((b[1] - a[1]) * r / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); };
  const garde = r => { const c = r.c; return (!st.sect || c.secteur === st.sect) && (!st.type || c.type === st.type) && (!st.commune || r.com === st.commune) && (st.ffa === "" || String(+c.ffa) === st.ffa) && (!st.jeunes || !!(c.jeunes && c.jeunes.length)); };
  let vus = [], PROCHES = null;
  function render() {
    const f = chercheur(); vus = L.filter(r => garde(r) && f(r)); const S = new Set(vus);
    L.forEach(r => { r.el.hidden = !S.has(r); });
    const plat = !!st.near || vus.length < 20;   // peu de résultats, ou du plus près au plus loin : une seule liste, sans les lettres
    if (plat) {
      if (!PROCHES) { PROCHES = document.createElement("section"); PROCHES.className = "lt"; PROCHES.innerHTML = '<div class="rwl"></div>'; $("#list").prepend(PROCHES); }
      const d = r => CO[r.com] ? km(st.near, CO[r.com]) : 999;
      (st.near ? L.slice().sort((a, b) => d(a) - d(b) || a.i - b.i) : L).forEach(r => { let s = $(".crd", r.el); if (!st.near) s?.remove(); else { if (!s) { s = document.createElement("span"); s.className = "crd"; r.el.append(s); } s.textContent = d(r) < 1 ? "moins d'1 km" : Math.round(d(r)) + " km"; } PROCHES.firstChild.append(r.el); });
    } else if (PROCHES) { L.forEach(r => { $(".crd", r.el)?.remove(); r.g.append(r.el); }); PROCHES.remove(); PROCHES = null; }
    $$("#list > .lt").forEach(g => { g.hidden = !$(".crw:not([hidden])", g); });
    const az = $(".az"), let1 = $$("#list > .lt[id]:not([hidden])"); $$(".az a").forEach(a => { const id = "lettre-" + a.textContent; if (let1.some(g => g.id === id)) { a.href = "#" + id; a.removeAttribute("role"); a.removeAttribute("aria-disabled"); } else { a.removeAttribute("href"); a.setAttribute("role", "link"); a.setAttribute("aria-disabled", "true"); } }); az.hidden = plat;   // tout l'alphabet, en gris les lettres sans club
    // liste vide
    let v = $("#vide"); if (!vus.length && !v) { v = document.createElement("div"); v.id = "vide"; v.className = "empty"; $("#list").append(v); }
    if (v) { if (vus.length) v.remove(); else v.innerHTML = `<p>${st.q ? `Aucun club pour « ${esc(st.q.trim())} »${nbF() ? " avec ces filtres" : ""}.` : "Aucun club avec ces filtres."}</p><button type="button" class="reset" data-ote="tout">Voir tous les clubs</button>`; }
    $("#ctit").textContent = pl(vus.length); $("#cinfo").textContent = st.near ? "les plus proches d'abord" : "";
    // filtres posés
    const C = [["type", st.type], ["commune", st.commune], ["ffa", { 1: "Affiliés FFA", 0: "Non affiliés" }[st.ffa]], ["jeunes", st.jeunes && "Section jeunes"]].filter(x => x[1]), n = C.length;
    const act = $("#f-act"); act.hidden = !n || !vus.length; act.innerHTML = C.map(([k, t]) => `<button type="button" data-ote="${k}">${esc(t)}${CROIX}<span class="vh">, retirer ce filtre</span></button>`).join("") + (n > 1 ? '<button type="button" class="fclear" data-ote="filtres">Tout effacer</button>' : "");
    [["#f-count", n], ["#h-fcount", n]].forEach(([s, x]) => { $(s).hidden = !x; $(s).textContent = x; });
    $("#near").classList.toggle("on", !!st.near); $("#near").setAttribute("aria-pressed", String(!!st.near)); $$("#qchips [data-s]").forEach(b => { const on = b.dataset.s === st.sect; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); });
    document.body.classList.toggle("filtering", !!(n || st.q.trim() || st.sect || st.near));
    $("#fshow").textContent = vus.length ? "Voir " + pl(vus.length) : "Aucun club"; $("#fclear").hidden = !n;
    [["#q", "#qx"], ["#h-q", "#h-qc"]].forEach(([i, b]) => { if ($(i).value !== st.q) $(i).value = st.q; $(b).hidden = !st.q; });
    azSpy(); if (COMMUNES || $("#mbase").firstChild) dessine();
  }
  const nbF = () => +!!st.type + +!!st.commune + +(st.ffa !== "") + +st.jeunes;
  function ote(k) { if (k === "tout") Object.assign(st, { q: "", sect: "", near: null }); if (k === "tout" || k === "filtres") Object.assign(st, { type: "", commune: "", ffa: "", jeunes: false }); else st[k] = k === "jeunes" ? false : ""; render(); }
  // la lettre en cours s'allume dans l'index, qui défile pour la garder au milieu. Tout en bas de la page, une lettre touchée ne peut pas monter plus haut : elle reste allumée
  let visee = ""; ["wheel", "touchmove", "keydown"].forEach(t => addEventListener(t, () => { visee = ""; }, { passive: true }));
  function azSpy() {
    const bar = $(".az"); if (!bar || bar.hidden) return; const G = $$("#list > .lt[id]:not([hidden])"), top = bar.getBoundingClientRect().bottom + 8; let g = G[0];
    for (const x of G) { if (x.getBoundingClientRect().top <= top) g = x; else break; }
    if (visee && scrollY + innerHeight >= document.documentElement.scrollHeight - 4) g = G.find(x => x.id === visee) || g;
    const a = g && $$("a", bar).find(x => x.hash === "#" + g.id); if (!a || a.hasAttribute("aria-current")) return;
    $$("a[aria-current]", bar).forEach(x => x.removeAttribute("aria-current")); a.setAttribute("aria-current", "true");
    if (bar.scrollWidth > bar.clientWidth) { const b = bar.getBoundingClientRect(), c = a.getBoundingClientRect(); bar.scrollLeft += c.left - b.left - (b.width - c.width) / 2; }
  }
  const versListe = (mode = "auto") => { const y = $(".cth").getBoundingClientRect().top + scrollY - 66; scrollTo({ top: Math.max(0, y), behavior: mode }); };

  /* ---------- fenêtres ---------- */
  const DLG = { dclub: "dlg", dform: "dlg", dfilters: "fsheet" };
  function verrou() { const on = !!$("dialog[open]") || full(), h = document.documentElement; if (on && !h.classList.contains("noscroll")) document.body.style.paddingInlineEnd = innerWidth > h.clientWidth ? `calc(max(var(--mg), env(safe-area-inset-right, 0px)) + ${innerWidth - h.clientWidth}px)` : ""; h.classList.toggle("noscroll", on); if (!on) document.body.style.paddingInlineEnd = ""; }
  function ouvre(d, anime = true) { d.fin?.(); if (d.open && d.matches(":modal")) return; d.classList.remove("out"); if (d.open) d.close(); d.classList.add(DLG[d.id]); if (anime && DLG[d.id] === "dlg") { d.classList.add("enter"); setTimeout(() => d.classList.remove("enter"), 400); } d.showModal(); verrou(); }
  function ferme(d) { if (!d.open || d.fin || d.classList.contains("out")) return; const de = d.id === "dclub" ? CARTE : null; if (de) CARTE = null; const fin = () => { d.fin = null; d.getAnimations({ subtree: true }).forEach(a => a.cancel()); d.classList.remove("out", "pre", "morph", DLG[d.id]); d.close(); verrou(); }; if (reduced()) return fin(); if (de && versLaCarte(d, de, fin)) return; d.classList.add("out"); setTimeout(fin, 180); }
  // la carte touchée monte et devient la fiche, puis y retourne : mêmes mesures et mêmes durées que pour les courses (versCarte, morphFrom et morphBack de l'accueil)
  let CARTE = null;
  const versCarte = (p, r) => { const n = p.getBoundingClientRect(), k = Math.max(.4, Math.min(1, r.width / n.width)); return `translate(${Math.round(r.left - n.left - n.width * (1 - k) / 2)}px, ${Math.round(r.top - n.top - n.height * (1 - k) / 2)}px) scale(${k.toFixed(3)})`; };
  const visible = e => { const r = e && e.isConnected && e.getBoundingClientRect(); return r && r.width && r.bottom > 0 && r.top < innerHeight ? r : null; };
  function depuisLaCarte(d, el, r) { const p = d.firstElementChild; CARTE = el; d.classList.add("morph"); p.animate([{ transform: versCarte(p, r) }, { transform: "none" }], { duration: 260, easing: "cubic-bezier(.2,.8,.2,1)" }); }
  function versLaCarte(d, el, fin) { const p = d.firstElementChild, r = visible(el); if (!r) return false; d.fin = fin;
    p.animate([{ transform: "none" }, { transform: versCarte(p, r) }], { duration: 220, easing: "cubic-bezier(.4,0,.2,1)", fill: "forwards" });
    p.animate([{ opacity: 1 }, { opacity: 1, offset: .65 }, { opacity: 0 }], { duration: 220, fill: "forwards" }).onfinish = () => d.fin?.();
    d.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 220, fill: "forwards", pseudoElement: "::before" }); setTimeout(() => { if (d.fin === fin) fin(); }, 500); return true; }
  // sur téléphone, on ferme aussi en tirant la fenêtre vers le bas
  function glisse(d) { let y0 = null, dy = 0; const pn = () => d.firstElementChild;
    d.addEventListener("touchstart", e => { y0 = tel() && e.touches.length === 1 && pn().scrollTop <= 0 && !e.target.closest("input, select, textarea") ? e.touches[0].clientY : null; dy = 0; }, { passive: true });
    d.addEventListener("touchmove", e => { if (y0 == null) return; dy = e.touches[0].clientY - y0; if (dy > 0 && pn().scrollTop <= 0) { e.preventDefault(); pn().style.transition = "none"; pn().style.transform = `translateY(${dy}px)`; } }, { passive: false });
    d.addEventListener("touchend", () => { if (y0 == null) return; const p = pn(); y0 = null; p.style.transition = ""; if (dy > 110) { p.style.transform = "translateY(100%)"; CARTE = null; quitte(d); setTimeout(() => { p.style.transform = ""; }, 260); } else p.style.transform = ""; }); }
  const quitte = d => { if (!d.open || d.fin || d.classList.contains("out")) return; if (d.id === "dclub") return fermeClub(); ferme(d); rend(d.id); };
  // le retour du téléphone ferme aussi les filtres, le formulaire et la carte : chacun prend une étape quand on l'ouvre (history.state.p) et la rend quand on le ferme
  const etapes = () => (history.state && history.state.p) || [], rend = n => { if (etapes().at(-1) === n) history.back(); };
  function etape(n) { if (etapes().includes(n)) return; history.scrollRestoration = "manual"; history.pushState({ ...(history.state || {}), p: [...etapes(), n] }, ""); }

  /* ---------- fiche d'un club ; même dessin que fiche_html() dans tools/gen_clubs.py ---------- */
  const PIC = {
    tel: '<path d="M6.6 3.5h2.6l1.5 4-2 1.3a11 11 0 0 0 6.5 6.5l1.3-2 4 1.5v2.6a2 2 0 0 1-2 2A16.5 16.5 0 0 1 4.6 5.5a2 2 0 0 1 2-2z"/>', mail: '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="m3.5 7 8.5 6.5L20.5 7"/>',
    iti: '<path d="M12 21.5s7-6 7-11.7a7 7 0 1 0-14 0c0 5.7 7 11.7 7 11.7z"/><circle cx="12" cy="9.8" r="2.5"/>', web: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3z"/>', shr: '<path d="M12 15V3M7 8l5-5 5 5M5 13v7h14v-7"/>' };
  const RES = { fb: "Facebook", ig: "Instagram", strava: "Strava", wa: "WhatsApp" }, JEUNES = { u7: "moins de 7 ans", u11: "7 à 10 ans", u15: "11 à 14 ans" };
  const pic = k => `<svg viewBox="0 0 24 24" aria-hidden="true">${PIC[k]}</svg>`, telLien = t => "tel:+262" + t.replace(/\D/g, "").replace(/^0/, ""), hote = u => u.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "");
  const bloc = a => String(a || "").split(", ").map((x, i, p) => { const t = esc(x) + (i < p.length - 1 ? "," : ""); return i ? `<span>${t}</span>` : t; }).join(" ");   // l'adresse se coupe après une virgule
  const sigle = n => (n.match(/^[A-Z]{2,5}(?=\s|$)/) || [n.replace(/['’]/g, " ").trim().split(/\s+/).slice(0, 2).map(w => w[0]).join("").toUpperCase()])[0];
  const logo = (c, cl, vite) => { const u = "/clubs/logos/" + esc(c.logo); if (c.logo) return `<span class="${cl}">${vite ? `<img src="${u}.webp" width="160" height="160" alt="" decoding="async">` : `<img src="${u}_s.webp" srcset="${u}_s.webp 104w, ${u}.webp 160w" sizes="50px" width="50" height="50" alt="" loading="lazy" decoding="async">`}</span>`; const t = sigle(c.nom); return `<span class="${cl} ini${t.length > 2 ? " s" : ""}${t.length > 3 ? " l" : ""}" aria-hidden="true">${esc(t)}</span>`; };
  const course = ([sl, nom, jour, num, mois, com, k1, k2, etat, cl, disc]) => `<a class="fmt autre" href="/course/${esc(sl)}/" style="--dc:var(--c-${disc});--on:${disc === "relais" ? "var(--on-sun)" : "#fff"}"><div class="fmt-k"><small>${jour}</small><b${/^\d+$/.test(num) ? "" : ' class="l"'}>${num}</b>${mois}</div><div class="fmt-b"><h4>${esc(nom)}</h4><p class="fmt-i"><span class="nw">${esc(com)}</span>${k2 ? `, <span class="nw">${k1 === k2 ? "" : `<b>${k1}</b> à `}<b>${k2}</b> km</span>` : ""}</p>${etat ? `<p class="fmt-e ${cl}">${esc(etat)}</p>` : ""}</div></a>`;
  function fiche(c, H) {
    const [r, autres] = COURSES[c.id] || [[], c.courses], tels = String(c.tel || "").split("/").map(t => t.trim()).filter(Boolean), X = ' target="_blank" rel="noopener"';
    const dest = c.adresse ? c.adresse + ", La Réunion" : c.entrainement ? c.entrainement + ", " + c.commune.replace(/\s*\(.*$/, "") + ", La Réunion" : "", e = encodeURIComponent(dest);
    const b = (k, href, t, x = "") => `<a class="abtn ab-${k}" href="${esc(href)}"${x}>${pic(k)}<span>${t}</span></a>`;
    const row = (tels[0] ? b("tel", telLien(tels[0]), "Appeler") : "") + (c.mail ? b("mail", "mailto:" + c.mail, "E-mail") : "")
      + (dest ? `<details class="agd"><summary class="abtn ab-iti">${pic("iti")}<span>Itinéraire</span></summary><div class="agm"><a href="https://www.google.com/maps/dir/?api=1&amp;destination=${esc(e)}"${X}>Google Maps</a><a href="https://waze.com/ul?q=${esc(e)}&amp;navigate=yes"${X}>Waze</a></div></details>` : "")
      + (c.site ? b("web", c.site, "Site", X) : "") + `<button type="button" class="abtn ab-shr" data-share="${esc(c.id)}">${pic("shr")}<span>Partager</span></button>`;
    const T = [["Téléphone", tels.map(t => `<a href="${telLien(t)}">${esc(t)}</a>`).join("")], ["E-mail", c.mail && `<a href="mailto:${esc(c.mail)}">${esc(c.mail)}</a>`], [c.site && c.siteLabel || "Site", c.site && `<a href="${esc(c.site)}"${X}>${esc(hote(c.site))}</a>`],
      ["Réseaux", c.reseaux.map(x => `<a href="${esc(x.url)}"${X}>${RES[x.t] || "Site"}</a>`).join("")], ["Adresse", bloc(c.adresse)], ["Entraînement", esc(c.entrainement)], ["Section jeunes", c.jeunes && c.jeunes.length ? c.jeunes.filter(k => JEUNES[k]).map((k, i) => `<span>${i ? JEUNES[k] : JEUNES[k][0].toUpperCase() + JEUNES[k].slice(1)}</span>`).join(", ") + " <small>(annuaire FFA)</small>" : ""]];
    if (!r.length) T.push(["Courses organisées", autres.map(esc).join(", ")]);
    const dl = T.map(([a, v]) => `<div><dt>${esc(a)}</dt><dd>${v || '<i class="no" aria-label="non renseigné">–</i>'}</dd></div>`).join("");
    const crs = r.length ? `<section><h3>${r.length + autres.length < 2 ? "Course organisée" : "Courses organisées"}</h3><div class="epcs">${r.map(course).join("")}</div>${autres.length ? `<p class="caussi">Aussi : ${autres.map(esc).join(", ")}</p>` : ""}</section>` : "";
    return `<div class="dlg-panel fi wide club ty-${TY[c.type] || "mix"}" id="club" data-id="${esc(c.id)}" tabindex="-1" autofocus><div class="dlg-bar" aria-hidden="true"><span${c.nom.length > 18 ? ' class="l"' : ""}>${esc(c.nom)}</span></div>`
      + `<button type="button" class="dlg-x" data-close aria-label="Fermer">×</button><div class="dcols"><div class="dcl"><header class="fh ch">${logo(c, "cl2", 1)}<div class="fh-t"><${H} class="fh-n" id="club-n">${esc(c.nom)}</${H}>`
      + `${c.complet ? `<p class="fh-l">${esc(c.complet)}</p>` : ""}<p class="fh-l">${esc(c.type)}, ${esc(c.commune)}${c.ffa ? "<br>Affilié FFA" : ""}</p></div></header><div class="arow">${row}</div>`
      + `<div class="links"><button type="button" class="clk" data-maj="${esc(c.id)}">Mettre à jour la fiche</button></div></div><div class="dcr"><div class="detail"><section><h3>Coordonnées</h3><dl class="cco">${dl}</dl></section>${crs}</div></div></div></div>`;
  }
  const T0 = document.title, ID0 = idPage(), TL = "Clubs péi : les clubs de course et de trail de La Réunion";
  function idPage() { return (location.pathname.match(/^\/clubs\/([a-z0-9-]+)\/?$/) || [])[1] || ""; }
  const club = id => DATA.find(c => c.id === id);
  let compte = "";
  function ouvreClub(id, el) {
    const c = club(id), d = $("#dclub"); if (!c) return false;
    const deja = $("#club", d)?.dataset.id === id; if (!deja) d.innerHTML = fiche(c, id === ID0 ? "h1" : "h2");
    if (/iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1)) $$(".agm", d).forEach(m => { if (m.children.length < 3) m.insertAdjacentHTML("afterbegin", `<a href="https://maps.apple.com/?daddr=${m.firstChild.href.split("destination=")[1]}" target="_blank" rel="noopener">Plans (Apple)</a>`); });
    const pn = $("#club", d), h = $(".fh-n", pn), maj = () => { const k = Math.max(0, Math.min(1, (pn.scrollTop - Math.max(10, h.offsetTop + h.offsetHeight - 60)) / 40)); pn.style.setProperty("--tp", k.toFixed(3)); pn.classList.toggle("stuck", k > 0); };
    if (!pn.dataset.pret) { pn.dataset.pret = 1; pn.addEventListener("scroll", maj, { passive: true }); }
    const r = !reduced() && !d.open && pn.animate ? visible(el) : null; if (!d.open) CARTE = null;
    ouvre(d, !r && !d.classList.contains("pre")); pn.scrollTop = 0; maj(); if (r) depuisLaCarte(d, el, r);
    document.title = id === ID0 ? T0 : c.nom + " – Clubs péi – Dossard Péi";
    if (compte !== id) { compte = id; window.goatcounter?.count?.({ path: "/clubs/" + c.id, title: c.nom, event: false, referrer: "interne" }); }
    return true;
  }
  // fermer revient à la liste sans laisser de trace dans l'historique : « retour » ne rouvre pas la fiche
  function fermeClub() { const d = $("#dclub"); if (!d.open) return; ferme(d); compte = ""; document.title = TL; if (!idPage()) return; if (history.state && history.state.club) history.back(); else history.replaceState(null, "", "/clubs/"); }
  function route() { const id = idPage(); if (id && club(id)) ouvreClub(id); else if ($("#dclub").open) { ferme($("#dclub")); compte = ""; document.title = TL; } }
  function ancre() { const id = decodeURIComponent(location.hash.slice(1)); if (club(id)) { history.replaceState(null, "", "/clubs/" + id + "/"); route(); } }   // anciens liens /clubs/#<id>
  function partage(id) { const c = club(id), url = "https://dossardpei.re/clubs/" + id + "/"; if (navigator.share) return navigator.share({ title: c.nom + " – Clubs péi", text: `${c.nom}, ${c.type}, ${c.commune}`, url }).catch(() => {}); navigator.clipboard?.writeText(url).then(() => toast("Lien copié"), () => toast(url)); }
  function toast(t) { const e = document.createElement("div"); e.className = "toast"; e.setAttribute("role", "status"); e.textContent = t; ($("dialog[open]") || document.body).append(e); setTimeout(() => e.remove(), 2600); }

  /* ---------- filtres ---------- */
  function filtres() {
    $("#ftype").innerHTML = TYPES.map(t => `<button type="button" class="ty-${TY[t]}" data-k="type" data-v="${esc(t)}" aria-pressed="${st.type === t}"><i></i>${t}</button>`).join("");
    $("#fffa").innerHTML = [["1", "Affiliés"], ["0", "Non affiliés"]].map(([v, t]) => `<button type="button" data-k="ffa" data-v="${v}" aria-pressed="${st.ffa === v}">${t}</button>`).join("");
    render(); $("#fcommune").value = st.commune; $("#fcommune").classList.toggle("set", !!st.commune); $("#fjeunes").checked = st.jeunes;
  }
  function communes() { const n = {}, S = {}; L.forEach(r => { n[r.com] = (n[r.com] || 0) + 1; (S[r.c.secteur] = S[r.c.secteur] || new Set()).add(r.com); });
    ["Nord", "Est", "Ouest", "Sud"].forEach(s => { if (!S[s]) return; const g = document.createElement("optgroup"); g.label = s; [...S[s]].sort((a, b) => a.localeCompare(b, "fr")).forEach(k => g.append(new Option(`${k} (${n[k]})`, k))); $("#fcommune").append(g); }); }

  /* ---------- formulaires (mêmes champs et même envoi qu'avant) ---------- */
  function formulaire(mode, id) {
    const c = club(id), P = {};
    if (mode === "maj" && c) { const u = t => (c.reseaux.find(r => r.t === t) || {}).url || "", autre = c.reseaux.find(r => r.t !== "fb" && r.t !== "ig"), q = c.commune.match(/\((.*)\)/);
      Object.assign(P, { "Nom complet": c.complet || c.nom, "Nom usuel": c.nom, "Type": c.type, "FFA": c.ffa ? "Oui" : "Non", "Courses organisées": c.courses.join(", "), "Commune": base(c.commune), "Quartier": q ? q[1] : "", "Adresse": c.adresse, "Entraînement": c.entrainement, "E-mail club": c.mail, "Téléphone club": c.tel, "Site": c.site, "Facebook": u("fb"), "Instagram": u("ig"), "Autre réseau": autre ? autre.url : "" }); }
    const v = n => P[n] == null ? "" : P[n], lab = (n, t, champ, aide, req) => `<label class="cff"><span>${t}${req ? " *" : ""}</span>${champ}${aide ? `<small>${aide}</small>` : ""}</label>`;
    const f = (n, t, ty = "text", ph = "", req = 0, aide = "") => lab(n, t, `<input name="${n}" type="${ty}" placeholder="${esc(ph)}"${req ? " required" : ""} value="${esc(v(n))}" data-init="${esc(v(n))}">`, aide, req);
    const s = (n, t, o, req = 0) => lab(n, t, `<select name="${n}"${req ? " required" : ""} data-init="${esc(v(n))}"><option value="">Choisir…</option>${o.map(x => `<option${v(n) === x ? " selected" : ""}>${esc(x)}</option>`).join("")}</select>`, "", req);
    const z = (n, t, ph = "") => lab(n, t, `<textarea name="${n}" rows="2" placeholder="${esc(ph)}" data-init=""></textarea>`), deux = (a, b) => `<div class="two">${a}${b}</div>`;
    $("#formbox").innerHTML = `<button type="button" class="dlg-x" data-close aria-label="Fermer">×</button><form id="theform" novalidate><h2 id="formtitle">${mode === "maj" ? "Mettre à jour la fiche" : "Ajouter un club"}</h2>
      <p>${mode === "maj" ? "La fiche actuelle est déjà remplie : change ce qui doit l'être et ajoute ce qui manque (horaires d'entraînement, logo…)." : "Remplis ce que tu connais. Seuls les champs avec * sont obligatoires."}</p>
      <h3>Le club</h3>${f("Nom complet", "Nom complet du club", "text", "Ex. : Athlétique Club Péi", 1)}${f("Nom usuel", "Nom usuel ou sigle", "text", "Ex. : AC Péi")}${deux(s("Type", "Type de club", TYPES, 1), s("FFA", "Affilié à la FFA ?", ["Oui", "Non", "Je ne sais pas"]))}${f("Courses organisées", "Courses organisées par le club", "text", "Ex. : Trail des Goyaviers", 0, "Sépare-les par une virgule.")}
      <h3>Où le trouver</h3>${deux(s("Commune", "Commune", Object.keys(CO).sort((a, b) => a.localeCompare(b, "fr")), 1), f("Quartier", "Quartier ou lieu-dit", "text", "Ex. : La Chaloupe"))}${f("Adresse", "Adresse du club", "text", "Ex. : 12 rue du Port, 97460")}${f("Entraînement", "Lieu d'entraînement", "text", "Ex. : Stade Lambrakis")}${mode === "maj" ? z("Horaires", "Jours et horaires d'entraînement", "Ex. : mardi et jeudi 18 h, dimanche 7 h en sortie trail") : ""}
      <h3>Le contacter</h3>${deux(f("E-mail club", "E-mail du club", "email", "club@exemple.re"), f("Téléphone club", "Téléphone du club", "tel", "0692 00 00 00"))}${f("Site", "Site internet", "url", "https://")}${deux(f("Facebook", "Page Facebook", "url", "https://facebook.com/…"), f("Instagram", "Instagram", "url", "https://instagram.com/…"))}${f("Autre réseau", "Autre réseau (Strava, WhatsApp, TikTok…)", "url", "https://")}
      <h3>Son logo</h3>${lab("LogoFichier", "Une image", '<input name="LogoFichier" id="LogoFichier" type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml">', "PNG, JPG, WebP ou SVG, de préférence sur fond transparent.")}${f("Logo", "Ou un lien vers le logo", "url", "https://…")}
      <h3>Toi</h3>${mode === "maj" ? z("Message", "Autre chose à nous dire ?") : ""}${deux(s("Expéditeur", "Tu es…", ["Membre ou dirigeant du club", "Coureur, ami du club", "Autre"]), f("email", "Ton e-mail (pour te répondre)", "email", "prenom@exemple.re"))}
      <input type="checkbox" name="botcheck" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true"><p class="err" id="ferr" role="alert" hidden></p><button type="submit" class="cta">Envoyer</button></form>`;
    const d = $("#dform"); d.dataset.mode = mode; d.dataset.club = c ? c.id : ""; ouvre(d); $("#formbox").scrollTop = 0;
  }
  // logo : réduit dans la page (800 px au plus, WebP si le navigateur sait le faire, sinon PNG), pour un envoi léger
  const reduit = file => new Promise((ok, ko) => { const img = new Image(), rd = new FileReader();   // lu en data: (la politique du site refuse les adresses blob:)
    img.onload = () => { const out = max => { const w = img.naturalWidth || 800, h = img.naturalHeight || 800, k = Math.min(1, max / Math.max(w, h)), cv = document.createElement("canvas"); cv.width = Math.max(1, Math.round(w * k)); cv.height = Math.max(1, Math.round(h * k)); cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height);
        const u = cv.toDataURL("image/webp", .9); return u.startsWith("data:image/webp") ? u : cv.toDataURL("image/png"); };
      let u = out(800); if (u.length > 650000) u = out(480); if (u.length > 650000) u = out(300); u.length > 860000 ? ko(new Error("logo")) : ok(u); };
    img.onerror = rd.onerror = () => ko(new Error("logo")); rd.onload = () => { img.src = rd.result; }; rd.readAsDataURL(file); });
  async function envoie(ev) {
    ev.preventDefault(); const form = ev.target, d = $("#dform"), err = $("#ferr"), btn = $("[type=submit]", form), rate = h => { err.hidden = false; err.innerHTML = h; };
    if (!form.checkValidity()) { rate("Il manque un champ obligatoire, ou un e-mail ou un lien est mal écrit."); form.reportValidity(); return; }
    const fd = new FormData(form), o = {}; if (fd.get("botcheck")) return; fd.forEach((v, k) => { if (v !== "" && k !== "LogoFichier") o[k] = v; });
    const file = $("#LogoFichier").files[0]; if (file && !/^image\/(png|jpeg|webp|svg\+xml)$/.test(file.type)) return rate("Le logo doit être une image PNG, JPG, WebP ou SVG."); if (file) o["Logo (fichier)"] = file.name;
    const maj = d.dataset.mode === "maj"; o.access_key = WEB3_KEY;
    if (maj) { const ch = $$("[data-init]", form).filter(x => (x.value || "") !== x.dataset.init).map(x => x.name); if (file) ch.push("Logo (fichier)"); o["Champs modifiés"] = ch.join(", ") || "aucun"; }
    o.subject = maj ? "Clubs péi : mise à jour par le club – " + (o["Nom usuel"] || d.dataset.club) : "Clubs péi : nouveau club – " + (o["Nom complet"] || ""); o.from_name = "Clubs péi (dossardpei.re/clubs)"; if (d.dataset.club) o.Fiche = "https://dossardpei.re/clubs/" + d.dataset.club + "/";
    const champs = {}; Object.keys(o).forEach(k => { if (!["access_key", "subject", "from_name", "email", "Message", "Fiche"].includes(k)) champs[k] = String(o[k]); });
    const mien = { type: maj ? "club-maj" : "club-ajout", sujet: o.subject, club: o["Nom complet"] || o["Nom usuel"] || d.dataset.club || "", page: o.Fiche || "", email: o.email || "", message: o.Message || "", champs };
    const ecris = 'écris-nous à <a href="mailto:contact@dossardpei.re">contact@dossardpei.re</a>.', poste = async (u, corps, sig) => { const r = await fetch(u, { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(corps), signal: sig }), j = await r.json().catch(() => ({})); return r.ok ? j : Promise.reject(new Error()); };
    err.hidden = true; btn.disabled = true; btn.textContent = "Envoi…";
    try {
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 20000);
      // 1. l'espace privé du site ; 2. s'il ne répond pas, l'envoi par e-mail. Le logo ne passe que par le premier : sans lui, on le dit au lieu de le perdre
      try { if (file) mien.logo = await reduit(file); const j = await poste("/api/form", mien, ctl.signal); if (!j.ok) throw new Error(); }
      catch (x) { if (file) throw x; const j = await poste("https://api.web3forms.com/submit", o); if (j.success === false) throw new Error(); } finally { clearTimeout(t); }
      form.innerHTML = '<h2 id="formtitle">Merci !</h2><p>C\'est bien reçu. On vérifie, puis la fiche est mise en ligne sous quelques jours.</p><button type="button" class="cta" data-close>Fermer</button>'; $("#formbox").scrollTop = 0;
    } catch (x) { btn.disabled = false; btn.textContent = "Envoyer"; rate((file ? "L'envoi avec le logo n'a pas marché. Réessaie, ou " : "L'envoi n'a pas marché. Réessaie, ou ") + ecris); }
  }

  /* ---------- carte : la photo aérienne de l'accueil, un rond par commune ---------- */
  const MW = 1100, MH = 1013, svg = $("#map"), P = ([la, lo]) => [(lo - 55.205) / .64 * MW, (-20.855 - la) / .55 * MH];
  const PHT = { 1: "33", 2: "ffff", 3: "3f7f7ffffffffefc", 4: "07f80ffe1ffe1ffe3fff3fff7ffffffffffefffefffefffefffcfff0ffe07f80" };   // les carreaux qui existent (voir l'accueil)
  let COMMUNES = null, choisie = "", vb = [0, 0, MW, MH], anim = 0, poses = {};
  const full = () => document.body.classList.contains("mapfull"), G = (cl, p) => { const g = document.createElementNS("http://www.w3.org/2000/svg", "g"); if (cl) g.setAttribute("class", cl); p.append(g); return g; };
  const ech = () => { const r = svg.getBoundingClientRect(); return Math.min(r.width / vb[2], r.height / vb[3]) || .3; };
  function photo() {
    const b = $("#mbase"), r = svg.getBoundingClientRect(), k = ech(), w = r.width / k, h = r.height / k, x0 = vb[0] + (vb[2] - w) / 2, y0 = vb[1] + (vb[3] - h) / 2, d = k * (vb[2] >= MW ? 1 : Math.min(devicePixelRatio || 1, 2)), N = d > 4.1 ? 4 : d > 2.05 ? 3 : d > 1.02 ? 2 : 1;
    if (!b.firstChild) [1, 2, 3, 4].forEach(() => G("", b)); [2, 3, 4].forEach(n => b.children[n - 1].setAttribute("visibility", n <= N ? "visible" : "hidden"));
    for (const n of N > 1 ? [1, N] : [1]) { const m = 2 ** n, c = Math.ceil(m / 4), tw = MW / m, th = MH / m, q = (v, t) => Math.max(0, Math.min(m - 1, Math.floor(v / t)));
      for (let i = q(y0, th); i <= q(y0 + h, th); i++) for (let j = q(x0, tw); j <= q(x0 + w, tw); j++) { const u = `/tiles/p${n}_${i}_${j}.webp`; if (poses[u] || !(parseInt(PHT[n].substr(i * c, c), 16) >> j & 1)) continue;
        const im = poses[u] = document.createElementNS("http://www.w3.org/2000/svg", "image"); Object.entries({ href: u, x: j * tw, y: i * th, width: tw * 514 / 512, height: th * 474 / 472, preserveAspectRatio: "none" }).forEach(a => im.setAttribute(...a)); b.children[n - 1].append(im);
        if (n === 1) im.addEventListener("error", () => { if (!$("#secours")) b.insertAdjacentHTML("afterbegin", `<g id="secours"><image href="/ocean_sm.webp" width="${MW}" height="${MH}" preserveAspectRatio="none"/><image href="/relief_sm.webp" width="${MW}" height="${MH}" preserveAspectRatio="none"/></g>`); im.remove(); }); } } }
  // un rond par commune, avec les règles de la carte de l'accueil : les ronds qui se touchent n'en font qu'un (« Le Port, La Possession »),
  // un nom ne couvre ni un rond, ni un autre nom, ni un bouton ; la commune choisie passe d'abord, puis les plus gros ronds
  const parCommune = () => { const m = {}; vus.forEach(r => (m[r.com] = m[r.com] || []).push(r)); return m; };
  const LG = {}; let pinceau; const larg = t => { if (!LG[t]) { pinceau = pinceau || document.createElement("canvas").getContext("2d"); pinceau.font = `600 100px ${getComputedStyle(document.body).fontFamily}`; LG[t] = pinceau.measureText(t).width / 100; } return LG[t]; };
  let GR = [];
  function ronds() {
    const c = svg.getBoundingClientRect(), s = 1 / ech(), w = c.width * s, h = c.height * s, X = vb[0] + (vb[2] - w) / 2, Y = vb[1] + (vb[3] - h) / 2, m = parCommune(), E = 4 * s, H = 7 * s, t = 1.5 * s, on = g => g.n.includes(choisie), f = v => +v.toFixed(2);
    const ray = g => (g.l.length > 9 ? 15 : g.l.length > 1 ? 13 : 11) * s; GR = Object.keys(m).filter(k => CO[k]).map(k => ({ n: [k], l: m[k], p: P(CO[k]), pts: [P(CO[k])] }));
    for (let i = 0; i < GR.length; i++) for (let j = i + 1; j < GR.length; j++) { const a = GR[i], b = GR[j], na = a.l.length, nb = b.l.length; if (Math.hypot(a.p[0] - b.p[0], a.p[1] - b.p[1]) >= ray(a) + ray(b) + 2 * s) continue;
      GR[i] = { n: a.n.concat(b.n), l: a.l.concat(b.l), p: a.p.map((v, q) => (v * na + b.p[q] * nb) / (na + nb)), pts: a.pts.concat(b.pts) }; GR.splice(j, 1); i = -1; break; }
    const pris = $$("#mapbox :is(.mapattr, .toolbtn, .mpop), .tabbar").map(e => e.getBoundingClientRect()).filter(r => r.width && r.top < c.bottom && r.bottom > c.top).map(r => [X + (r.left - c.left - 4) * s, Y + (r.top - c.top - 3) * s, X + (r.right - c.left + 4) * s, Y + (r.bottom - c.top + 3) * s]);
    GR.forEach(g => { const r = g.r = ray(g); pris.push([g.p[0] - r, g.p[1] - r, g.p[0] + r, g.p[1] + r]); });
    const libre = b => b[0] >= X + E && b[2] <= X + w - E && b[1] >= Y + E && b[3] <= Y + h - E && !pris.some(r => b[0] + t < r[2] && b[2] - t > r[0] && b[1] + t < r[3] && b[3] - t > r[1]);
    const colle = (b, g) => GR.some(o => o !== g && Math.abs(o.p[1] - (b[1] + b[3]) / 2) < H && (Math.abs(b[0] - o.p[0] - o.r) < 9 * s || Math.abs(o.p[0] - o.r - b[2]) < 9 * s));   // collé au rond d'à côté, un nom se lirait comme le sien
    GR.slice().sort((a, b) => on(b) - on(a) || b.l.length - a.l.length).forEach(g => { const [x, y] = g.p, r = g.r, d = r + E, e = .8 * r, v = r + s + H;
      for (const nom of [g.n.join(", "), ...(g.n.length > 1 ? g.n.slice().sort((a, b) => larg(a) - larg(b)).map(n => n + "…") : [])]) { const l = larg(nom) * 13 * s + 2 * s;
        // [écart, écart, bord du nom posé là : 0 début, 1 milieu, 2 fin] : à droite, à gauche, dessous, dessus, puis en biais
        const L = [[d, 0, 0], [-d, 0, 2], [0, v, 1], [0, -v, 1], [0, v, 0], [0, v, 2], [e, -r, 0], [e, r, 0], [-e, -r, 2], [-e, r, 2]].map(([a, b, q]) => ({ a, b, q, nom, z: [x + a - l * q / 2, y + b - H, x + a - l * q / 2 + l, y + b + H] }));
        g.nom = L.find(o => libre(o.z) && !colle(o.z, g)) || (on(g) ? L[0] : null); if (g.nom) { pris.push(g.nom.z); break; } } });
    $("#mpins").innerHTML = GR.map(g => { const n = g.l.length, ep = 5 * s, r = g.r - ep / 2, tour = 2 * Math.PI * r, nb = {}, N = g.nom; let o = 0; g.l.forEach(z => { nb[z.c.type] = (nb[z.c.type] || 0) + 1; });
      const seg = TYPES.filter(t => nb[t]).map(t => { const l = tour * nb[t] / n, a = `<circle r="${f(r)}" class="seg ty-${TY[t]}" stroke-width="${f(ep)}" stroke-dasharray="${f(l)} ${f(tour - l)}" stroke-dashoffset="${f(-o)}" transform="rotate(-90)"/>`; o += l; return a; }).join("");
      return `<g class="pin${on(g) ? " on" : ""}" transform="translate(${g.p.map(f)})" tabindex="0" role="button" data-com="${esc(g.n.join("|"))}" aria-label="${esc(g.n.join(", ") + " : " + pl(n))}"><circle r="${f(22 * s)}" class="hit"/><circle r="${f(g.r)}" class="core"/>${seg}<text class="n" aria-hidden="true" font-size="${f((n > 9 ? 13 : 14) * s)}">${n}</text>${N ? `<text class="lbl" aria-hidden="true" font-size="${f(13 * s)}" stroke-width="${f(3 * s)}" x="${f(N.a)}" y="${f(N.b)}" style="text-anchor:${["start", "middle", "end"][N.q]}">${esc(N.nom)}</text>` : ""}</g>`; }).join("");
    $$("#mcom .commune").forEach(p => { p.classList.toggle("has", !!m[p.dataset.com]); p.classList.toggle("sel", p.dataset.com === choisie); });
  }
  function pose(v) { let w = Math.max(MW / 9, Math.min(MW, v[2])); const h = w * MH / MW, b = (x, l, T, m = .3) => Math.max(-l * .4, Math.min(T - l * m, x)); vb = w >= MW ? [0, 0, MW, MH] : [b(v[0], w, MW), b(v[1], h, MH, full() ? -.1 : .3), w, h]; svg.setAttribute("viewBox", vb.map(n => n.toFixed(1)).join(" ")); $("#z-all").hidden = w >= MW; }
  let fini = 0, due = 0; const suit = () => { due = due || requestAnimationFrame(() => { due = 0; ronds(); }); }, apres = () => { clearTimeout(fini); fini = setTimeout(photo, 140); ronds(); };
  function va(cible) { const de = vb.slice(), t0 = performance.now(), T = reduced() ? 0 : 280; cancelAnimationFrame(anim); const pas = t => { const k = T ? Math.min(1, (t - t0) / T) : 1, e = 1 - (1 - k) ** 3; pose(de.map((v, i) => v + (cible[i] - v) * e)); if (k < 1) anim = requestAnimationFrame(pas); else apres(); }; anim = requestAnimationFrame(pas); }
  function zoome(f, x, y) { const w = vb[2] / f; if (x == null) { x = vb[0] + vb[2] / 2; y = vb[1] + vb[3] / 2; } return [x - (x - vb[0]) / f, y - (y - vb[1]) / f, w, w * MH / MW]; }
  const surCarte = (px, py) => { const r = svg.getBoundingClientRect(), s = 1 / ech(); return [vb[0] + vb[2] / 2 + (px - r.left - r.width / 2) * s, vb[1] + vb[3] / 2 + (py - r.top - r.height / 2) * s]; };
  function dessine() {
    photo(); ronds(); const g = parCommune()[choisie], box = $("#mpop"); if (!g) { choisie = ""; box.hidden = true; return; }
    box.hidden = false; box.innerHTML = `<div class="mpop-h"><h2>${esc(choisie)}</h2><span>${pl(g.length)}</span><button type="button" class="qx mpop-x" aria-label="Fermer">${CROIX}</button></div><div class="mpop-l">${g.slice().sort((a, b) => a.i - b.i).map(r => `<a class="rw crw" href="/clubs/${r.c.id}/" data-club="${r.c.id}">${logo(r.c, "clg")}<span class="rwt"><b>${esc(r.c.nom)}</b><small>${esc(r.c.type)}</small></span></a>`).join("")}</div>`;
  }
  function choisit(c) {   // on zoome sur la commune, au milieu de ce que la liste de ses clubs laisse voir de la carte
    choisie = choisie === c ? "" : c; dessine(); if (!choisie) return va([0, 0, MW, MH]); const [x, y] = P(CO[choisie]), w = 560, h = w * MH / MW, r = svg.getBoundingClientRect(), p = $("#mpop").getBoundingClientRect(), k = Math.min(r.width / w, r.height / h), large = p.width > r.width * .6;
    va([x - w / 2 - (large ? 0 : (p.left - r.left) / 2 - r.width / 2) / k, y - h / 2 - (large ? (Math.max(p.top - r.top, 60) + (full() ? 0 : 40)) / 2 - r.height / 2 : 0) / k, w, h]);
  }
  function ouvreGroupe(g) { const xs = g.pts.map(p => p[0]), ys = g.pts.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), w = Math.max(x1 - x0 + 80, 360, (y1 - y0 + 80) * MW / MH), h = w * MH / MW; va([(x0 + x1 - w) / 2, (y0 + y1 - h) / 2, w, h]); }
  const touche = d => { const n = d.split("|"), g = n.length > 1 && GR.find(g => g.n.join("|") === d); g ? ouvreGroupe(g) : choisit(n[0]); };
  let yListe = 0;
  function carte(on) {   // téléphone : la carte prend tout l'écran, la barre du bas reste ; au retour, la liste est au même endroit
    if (on) yListe = scrollY; view = on ? "carte" : "liste"; $("#main").dataset.view = view; document.body.classList.toggle("tabmap", on); plein(on); onglets(); if (!on) { if (choisie) { choisie = ""; pose([0, 0, MW, MH]); } scrollTo(0, yListe); }
  }
  let place = null;   // en plein écran, la carte sort de sa colonne (qui reste collée en haut) : sinon la liste passe devant
  function plein(on) {
    const mb = $("#mapbox"); if (on && !place) { place = document.createComment(""); mb.before(place); document.body.append(mb); } else if (!on && place) { place.replaceWith(mb); place = null; }
    document.body.classList.toggle("mapfull", on); $("#map-full").hidden = on; $("#map-fullx").hidden = !on; verrou(); charge().then(() => requestAnimationFrame(dessine)); }
  let CH = null; function charge() { return CH = CH || fetch("/clubs/communes.json?v=1").then(r => r.json()).then(d => { COMMUNES = d; const NOM = { "Avirons": "Les Avirons", "Port": "Le Port", "Possession": "La Possession", "Tampon": "Le Tampon", "Étang-Salé": "L'Étang-Salé", "Plaine-des-Palmistes": "La Plaine-des-Palmistes", "Trois-Bassins": "Les Trois-Bassins" }; const clef = Object.keys(CO); $("#mcom").innerHTML = d.map(k => `<path class="commune" d="${k.d}" data-com="${esc(NOM[k.n] || clef.find(c => fold(c).endsWith(fold(k.n))) || k.n)}"/>`).join(""); }).catch(() => { CH = null; }); }
  function gestes() {
    let drag = null, bouge = false, pince = null;
    svg.addEventListener("pointerdown", e => { if (e.pointerType === "touch" && vb[2] >= MW && !full()) return; drag = { x: e.clientX, y: e.clientY, vb: vb.slice(), id: e.pointerId, s: 1 / ech() }; bouge = false; });
    addEventListener("pointermove", e => { if (!drag || pince || e.pointerId !== drag.id) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (!bouge && Math.abs(dx) + Math.abs(dy) < 6) return; bouge = true; svg.classList.add("dragging"); pose([drag.vb[0] - dx * drag.s, drag.vb[1] - dy * drag.s, drag.vb[2], drag.vb[3]]); suit(); });
    addEventListener("pointerup", () => { if (drag && bouge) { svg.dataset.bouge = 1; setTimeout(() => delete svg.dataset.bouge, 60); apres(); } drag = null; svg.classList.remove("dragging"); });
    svg.addEventListener("click", e => { if (svg.dataset.bouge) return; const p = e.target.closest("[data-com]"); if (p && (p.classList.contains("pin") || p.classList.contains("has"))) touche(p.dataset.com); });
    svg.addEventListener("keydown", e => { const p = e.target.closest(".pin"); if (p && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); touche(p.dataset.com); } });
    svg.addEventListener("wheel", e => { if (!full() && !e.ctrlKey && !e.metaKey) return; e.preventDefault(); pose(zoome(e.deltaY < 0 ? 1.25 : .8, ...surCarte(e.clientX, e.clientY))); apres(); }, { passive: false });
    svg.addEventListener("dblclick", e => va(zoome(2, ...surCarte(e.clientX, e.clientY))));
    const ecart = t => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY), mil = t => [(t[0].clientX + t[1].clientX) / 2, (t[0].clientY + t[1].clientY) / 2];
    const serre = e => { if (!pince || e.touches.length !== 2) return; e.preventDefault(); const w = Math.max(MW / 9, Math.min(MW, pince.w * pince.d / ecart(e.touches))), [x, y] = surCarte(...mil(e.touches)), k = w / vb[2]; pose([pince.m[0] - (x - vb[0]) * k, pince.m[1] - (y - vb[1]) * k, w, w * MH / MW]); suit(); }, lache = e => { if (pince && e.touches.length < 2) { pince = null; apres(); } };
    svg.addEventListener("touchstart", e => { pince = null; if (e.touches.length !== 2) return; drag = null; pince = { d: ecart(e.touches), m: surCarte(...mil(e.touches)), w: vb[2] };
      [...e.touches].forEach(t => { if (t.target.closest?.(".pin")) { t.target.addEventListener("touchmove", serre, { passive: false }); t.target.addEventListener("touchend", lache); } }); }, { passive: true });   // le rond touché est redessiné pendant le geste : on suit aussi le doigt sur lui
    svg.addEventListener("touchmove", serre, { passive: false }); svg.addEventListener("touchend", lache);
    $("#z-in").onclick = () => va(zoome(1.7)); $("#z-out").onclick = () => va(zoome(1 / 1.7)); $("#z-all").onclick = () => { choisie = ""; dessine(); va([0, 0, MW, MH]); };
    $("#map-full").onclick = () => { plein(true); etape("plein"); }; $("#map-fullx").onclick = () => { plein(false); rend("plein"); }; $("#mpop").addEventListener("click", e => { if (e.target.closest(".mpop-x")) { choisie = ""; dessine(); va([0, 0, MW, MH]); } });
    addEventListener("keydown", e => { if (e.key === "Escape" && full() && !$("dialog[open]")) { const c = document.body.classList.contains("tabmap"); c ? carte(false) : plein(false); rend(c ? "carte" : "plein"); } });
    let t; addEventListener("resize", () => { clearTimeout(t); t = setTimeout(() => { if (svg.clientWidth) dessine(); }, 200); });
    // ordinateur : le rond de la commune du club survolé s'allume
    if (matchMedia("(hover: hover)").matches) $("#list").addEventListener("mouseover", e => { const a = e.target.closest(".crw"), c = a && base(club(a.dataset.club)?.commune || ""); $$("#mpins .pin").forEach(p => p.classList.toggle("hov", p.dataset.com.split("|").includes(c))); });
    if (matchMedia("(hover: hover)").matches) $("#list").addEventListener("mouseleave", () => $$("#mpins .hov").forEach(p => p.classList.remove("hov")));
  }

  /* ---------- barre du haut (logo qui glisse, recherche, filtres) et barre du bas : mêmes gestes que l'accueil ---------- */
  function onglets() { $$("#tabbar [data-tab]").forEach(b => b.dataset.tab === view ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current")); }
  function barres() {
    const big = $("#bigbrand"), bar = $("#topbar"), lg = $(".biglogo", big); let tick = false, ghost = null;
    const pas = () => { tick = false; if (reduced()) { const on = big.getBoundingClientRect().bottom < 0; bar.classList.toggle("on", on); bar.style.setProperty("--hp", on ? "1" : "0"); return; }
      lg.style.visibility = ""; const b = lg.getBoundingClientRect(), o = { left: b.left, cy: b.top + b.height / 2 + scrollY, w: b.width }, m = { left: Math.max(16, (innerWidth - 1320) / 2), cy: 30, w: 36 }, k = Math.max(0, Math.min(1, scrollY / Math.max(80, o.cy - m.cy - 20)));
      bar.style.setProperty("--hp", k.toFixed(3)); bar.classList.toggle("on", k >= 1);
      if (k > 0 && k < 1) { if (!ghost) { ghost = document.createElement("div"); ghost.className = "bghost"; ghost.setAttribute("aria-hidden", "true"); ghost.style.cssText = "display:flex;align-items:center;transform-origin:0 50%"; const c = lg.cloneNode(true); c.setAttribute("class", ""); c.style.cssText = `width:${o.w}px;height:auto;display:block;flex:none`; ghost.append(c); document.body.append(ghost); }
        ghost.style.display = "flex"; Object.assign(ghost.style, { left: o.left + "px", top: o.cy - ghost.offsetHeight / 2 + "px", transform: `translate(${(m.left - o.left) * k}px, ${(m.cy - o.cy) * k}px) scale(${1 + (m.w / o.w - 1) * k})` }); lg.style.visibility = "hidden"; }
      else { if (ghost) ghost.style.display = "none"; lg.style.visibility = k >= 1 ? "hidden" : ""; } };
    addEventListener("scroll", () => { if (!tick) { tick = true; requestAnimationFrame(() => { pas(); azSpy(); }); } }, { passive: true }); addEventListener("resize", pas); requestAnimationFrame(pas);
    // recherche depuis la barre du haut, page descendue : la barre se change en champ, la liste reste dessous
    const box = $("#hqbox"), hq = $("#h-q"); let t0 = 0; const clos = () => { bar.classList.remove("srch"); bar.style.translate = ""; box.hidden = true; hq.blur(); }, vv = window.visualViewport;
    $("#h-srch").onclick = () => { box.hidden = false; bar.classList.add("srch"); t0 = Date.now(); hq.focus({ preventScroll: true }); setTimeout(versListe, 60); }; $("#h-qx").onclick = clos;
    if (vv) { const pin = () => { bar.style.translate = bar.classList.contains("srch") && vv.offsetTop > 0 ? `0 ${Math.round(vv.offsetTop)}px` : ""; }; vv.addEventListener("resize", pin); vv.addEventListener("scroll", pin); }
    hq.addEventListener("blur", () => setTimeout(() => { if (!hq.value.trim() && document.activeElement !== hq) clos(); }, 150)); addEventListener("scroll", () => { if (!box.hidden && !hq.value.trim() && Date.now() - t0 > 800) clos(); }, { passive: true });
    hq.addEventListener("keydown", e => { if (e.key === "Escape") clos(); if (e.key === "Enter") hq.blur(); }); hq.addEventListener("input", () => { clearTimeout(hq.t); hq.t = setTimeout(versListe, 250); });
    // barre du bas : elle s'efface en descendant et revient en remontant (ou en haut, ou en bas de page)
    const tb = $("#tabbar"); let calme = 0, py = scrollY;
    tb.addEventListener("click", e => { const b = e.target.closest("[data-tab]"); if (!b) return; calme = Date.now() + 800; tb.classList.remove("hide"); if (b.dataset.tab === "carte") { if (view !== "carte") { carte(true); etape("carte"); } } else if (view === "carte") { carte(false); rend("carte"); } else scrollTo({ top: 0, behavior: doux() }); });
    addEventListener("scroll", () => { const y = scrollY, d = y - py; py = y; if (Date.now() < calme || full()) return; if (y < 40 || y + innerHeight >= document.documentElement.scrollHeight - 4 || d < -3) tb.classList.remove("hide"); else if (d > 3) tb.classList.add("hide"); }, { passive: true });
    // la couleur du haut de l'écran suit la page, comme sur l'accueil
    const mt = $('meta[name="theme-color"]'), R = document.documentElement; let k0 = null; const teinte = force => { const n = scrollY < 60; if (n === k0 && force !== true) return; k0 = n; mt.content = getComputedStyle(R).getPropertyValue(n ? "--k1" : "--bg").trim(); }; addEventListener("scroll", teinte, { passive: true }); matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => teinte(true)); teinte(true);
  }

  function branche() {
    let t; $$("#q, #h-q").forEach(i => i.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { st.q = i.value; render(); }, 90); }));
    [["#qx", "#q"], ["#h-qc", "#h-q"]].forEach(([b, i]) => { $(b).onclick = () => { st.q = ""; render(); $(i).focus({ preventScroll: true }); }; }); $("#q").addEventListener("keydown", e => { if (e.key === "Enter") { e.target.blur(); versListe(doux()); } });
    $$("#qchips [data-s]").forEach(b => { b.onclick = () => { st.sect = st.sect === b.dataset.s ? "" : b.dataset.s; if (st.sect && st.commune) st.commune = ""; render(); }; });
    $("#near").onclick = () => { if (st.near) { st.near = null; return render(); } if (!navigator.geolocation) return toast("La localisation n'est pas disponible sur cet appareil"); const b = $("#near"); b.disabled = true; navigator.geolocation.getCurrentPosition(p => { b.disabled = false; st.near = [p.coords.latitude, p.coords.longitude]; render(); }, () => { b.disabled = false; toast("Position refusée ou indisponible"); }, { timeout: 10000, maximumAge: 600000 }); };
    const of = () => { filtres(); ouvre($("#dfilters")); etape("dfilters"); }; $("#openf").onclick = of; $("#h-filt").onclick = of;
    $("#dfilters").addEventListener("click", e => { const b = e.target.closest("[data-k]"); if (!b) return; const { k, v } = b.dataset; st[k] = st[k] === v ? "" : v; $$(`#dfilters [data-k="${k}"]`).forEach(x => x.setAttribute("aria-pressed", String(st[k] === x.dataset.v))); render(); });
    $("#fcommune").onchange = e => { st.commune = e.target.value; if (st.commune) st.sect = ""; e.target.classList.toggle("set", !!st.commune); render(); }; $("#fjeunes").onchange = e => { st.jeunes = e.target.checked; render(); }; $("#fclear").onclick = () => { ote("filtres"); filtres(); }; $("#fshow").addEventListener("click", () => { if (tel()) requestAnimationFrame(() => versListe()); });
    $("#openadd").onclick = () => { formulaire("add"); etape("dform"); }; $("#formbox").addEventListener("submit", envoie);
    document.addEventListener("click", e => { const q = s => e.target.closest(s); let x;
      if (x = q("[data-ote]")) ote(x.dataset.ote);
      if (x = q("[data-maj]")) { const id = x.dataset.maj; CARTE = null; ferme($("#dclub")); 
        if (history.state && history.state.club) history.replaceState({ ...history.state, club: 0, p: [...etapes(), "dform"] }, "", "/clubs/"); else { if (idPage()) history.replaceState(null, "", "/clubs/"); etape("dform"); }
        compte = ""; document.title = TL; setTimeout(() => { if (etapes().includes("dform")) formulaire("maj", id); }, reduced() ? 0 : 190); }
      if (x = q("[data-share]")) partage(x.dataset.share);
      if ((x = q("a[data-club]")) && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.button && club(x.dataset.club)) { e.preventDefault(); history.pushState({ club: 1, p: etapes() }, "", "/clubs/" + x.dataset.club + "/"); ouvreClub(x.dataset.club, x); }
      if (x = q("[data-close]")) quitte(x.closest("dialog"));
      if (x = q(".az a[href]")) { e.preventDefault(); const g = document.getElementById(visee = decodeURIComponent(x.hash.slice(1))); g?.scrollIntoView({ behavior: "auto", block: "start" }); }
      $$(".agd[open]").forEach(d => { if (!d.contains(e.target)) d.open = false; }); });
    $$("dialog").forEach(d => { glisse(d); d.addEventListener("click", e => { if (e.target === d) quitte(d); }); d.addEventListener("cancel", e => { e.preventDefault(); quitte(d); }); });
    addEventListener("hashchange", ancre); addEventListener("popstate", () => { const p = etapes(), sans = n => !p.includes(n); if (!p.length) setTimeout(() => { if (!etapes().length) history.scrollRestoration = "auto"; }, 200);
      ["dfilters", "dform"].forEach(n => { if ($("#" + n).open && sans(n)) ferme($("#" + n)); }); if (view === "carte") { if (sans("carte")) carte(false); } else if (full() && sans("plein")) plein(false); route(); });
  }

  /* ---------- démarrage ---------- */
  barres(); onglets();
  Promise.all([fetch("/clubs/clubs.json?v=2").then(r => r.json()), fetch("/clubs/courses.json").then(r => r.json()).catch(() => ({}))]).then(([j, k]) => {
    DATA = j.clubs; COURSES = k;
    L = $$("#list .crw").map((el, i) => { const c = club(el.dataset.club); return c && { el, i, c, com: base(c.commune), g: el.parentNode, h: [c.nom, c.complet, c.commune, c.secteur, c.type, c.type === "Athlé + trail" ? "athletisme" : "", ...c.courses, ...((k[c.id] || [])[0] || []).map(x => x[1]), ...(c.alias || []), c.ffa ? "ffa" : ""].filter(Boolean).map(fold).join(" | ") }; }).filter(Boolean); vus = L;
    communes(); branche(); gestes(); azSpy();
    if (matchMedia("(min-width: 761px)").matches) { dessine(); (window.requestIdleCallback || setTimeout)(() => charge().then(dessine)); }
    if (location.hash === "#ajouter") formulaire("add"); else if (location.hash.length > 1 && !/^#lettre-/.test(location.hash)) ancre(); else if (idPage()) route();
  });
})();
