import sys
f = sys.argv[1]; s = open(f).read()
CAM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.6"/></svg>'
s = s.replace('<span class="lb">Saison 2027</span></button>', '<span class="lb">Saison 2027</span></button>\n  <button data-t="photos" class="x">' + CAM + '<span class="lb">Photos</span><span class="bd a" id="nbp">3</span></button>', 1)
s = s.replace("sante: viewSante })[TAB]();", "sante: viewSante, photos: viewPhotos })[TAB]();", 1)
css = """
  .ptabs{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 12px}.ptabs button{border:1px solid var(--line);background:var(--bg);border-radius:99px;padding:8px 13px;font:inherit;font-size:14px;font-weight:600;cursor:pointer;color:var(--ink)}.ptabs button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}.ptabs .bd{margin-left:6px}
  .pg{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:6px;margin-top:10px}
  .pg label{position:relative;aspect-ratio:3/2;border-radius:10px;overflow:hidden;background:var(--chip) center/cover;cursor:pointer;display:block}
  .pg input{position:absolute;top:6px;left:6px;width:22px;height:22px;margin:0;accent-color:var(--teal)}
  .pg label:has(input:checked){box-shadow:0 0 0 3px var(--teal)}
  .pg label.hid{opacity:.4}.pg label i{position:absolute;right:5px;bottom:5px;font-style:normal;font-size:11px;font-weight:700;padding:1px 6px;border-radius:99px;background:rgba(13,22,38,.75);color:#fff}
  .selbar{position:sticky;bottom:calc(10px + env(safe-area-inset-bottom));z-index:20;display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px;padding:10px 12px;border-radius:16px;background:var(--ink);color:var(--bg);box-shadow:0 10px 30px rgba(0,0,0,.25)}
  .selbar b{margin-right:auto}.selbar .btn{background:rgba(255,255,255,.14);color:var(--bg)}.selbar .btn.d{background:#d9402b;color:#fff}
  @media (max-width:760px){.selbar{bottom:calc(76px + env(safe-area-inset-bottom))}}
  .pmeta{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px;color:var(--ink2)}
  .pact{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
  .plink{display:flex;gap:6px;margin-top:8px}.plink input{flex:1;min-width:0;font-size:13px}
"""
s = s.replace("</style>", css + "</style>", 1)
js = r'''
/* ============ Photos (aperçu, données de démonstration) ============ */
let PTAB = "attente", PSEL = new Set(), PCOURSE = "villele";
const PDEMO = (() => {
  const ph = [{ id: "p1", nom: "Photographe Démo 1", ig: "@demo1", st: "confiance", n: 9 }, { id: "p2", nom: "Photographe Démo 2", fb: "facebook.com/demo2", st: "invité", n: 21 }, { id: "p3", nom: "Photographe Démo 3", site: "example.org", st: "première série", n: 18 }, { id: "p4", nom: "Photographe Démo 4", st: "invitation envoyée", n: 0 }];
  const f = i => `demo-${String(i).padStart(2, "0")}`;
  return { ph,
    attente: [{ id: "d1", ph: "p3", course: "Trail de Villèle", at: "lun. 30/11 à 21 h 12", n: 12, imgs: [2, 5, 8, 11, 14, 17, 20, 23, 26, 1, 4, 7].map(f), dos: 9, enfants: 0 }],
    courses: [["villele", "Trail de Villèle", 27], ["trail-urbain-saint-pierre-2026-11", "Trail Urbain de Saint-Pierre", 12], ["possession", "Les Foulées de la Possession", 9]],
    photos: Array.from({ length: 27 }, (_, i) => ({ f: f(i), ph: ["p1", "p2", "p3"][i % 3], hid: i === 6 })),
    sig: [{ k: "retirer", f: f(6), course: "Trail de Villèle", at: "mar. 1/12 à 9 h 40", raison: "C'est moi et je ne veux pas qu'elle soit en ligne", mail: "o***@gmail.com" },
          { k: "moi", f: f(12), course: "Trail de Villèle", at: "mar. 1/12 à 8 h 05", dos: 412 }] };
})();
function viewPhotos() {
  const v = $("#view"), D = PDEMO, PH = Object.fromEntries(D.ph.map(p => [p.id, p]));
  const tabs = [["attente", "À valider", D.attente.length], ["photos", "Photos", 0], ["photographes", "Photographes", 0], ["sig", "Signalements", D.sig.length]];
  let h = `<h2>Photos <span style="color:var(--mut);font-weight:500;font-size:15px">48 en ligne · 3 photographes</span></h2>
  <div class="ptabs">${tabs.map(([k, l, n]) => `<button data-pt="${k}" aria-pressed="${PTAB === k}">${l}${n ? `<span class="bd a">${n}</span>` : ""}</button>`).join("")}</div>`;
  if (PTAB === "attente") h += D.attente.map(d => `<div class="card"><h3 style="margin:4px 0 2px">${esc(PH[d.ph].nom)} · ${d.n} photos</h3>
    <div class="pmeta"><span>${esc(d.course)}</span><span>déposé ${d.at}</span><span>${d.dos} dossards lus</span><span>Première série : à vérifier</span></div>
    <div class="pg">${d.imgs.map((x, i) => `<label style="background-image:url(/photos/demo/${x}_s.webp)"><input type="checkbox" data-ps="${x}" ${PSEL.has(x) ? "checked" : ""}></label>`).join("")}</div>
    <div class="pact"><button class="btn p" data-a="pub">Tout publier</button><button class="btn" data-a="pubsel">Publier sans les photos cochées</button><button class="btn d" data-a="ref">Refuser la série</button></div>
    <p style="font-size:13px;color:var(--ink2);margin:8px 0 0">Après une série publiée, ses prochains dépôts passent directement.</p></div>`).join("") || `<div class="empty">Rien à valider</div>`;
  if (PTAB === "photos") { const L = D.photos;
    h += `<div class="bar"><select id="pcourse">${D.courses.map(([id, n, k]) => `<option value="${id}" ${id === PCOURSE ? "selected" : ""}>${esc(n)} (${k})</option>`).join("")}</select><select><option>Tous les photographes</option>${D.ph.slice(0, 3).map(p => `<option>${esc(p.nom)}</option>`).join("")}</select><input class="search" placeholder="N° de dossard"><button class="btn s" data-a="all">Tout sélectionner</button><a class="btn s" href="/photos/${PCOURSE}/" target="_blank" rel="noopener">Voir ↗</a></div>
    <div class="pg">${L.map(p => `<label class="${p.hid ? "hid" : ""}" style="background-image:url(/photos/demo/${p.f}_s.webp)" title="${esc(PH[p.ph].nom)}"><input type="checkbox" data-ps="${p.f}" ${PSEL.has(p.f) ? "checked" : ""}>${p.hid ? "<i>masquée</i>" : ""}</label>`).join("")}</div>`;
    if (PSEL.size) h += `<div class="selbar"><b>${PSEL.size} sélectionnée${PSEL.size > 1 ? "s" : ""}</b><button class="btn" data-a="none">Annuler</button><button class="btn" data-a="hide">Masquer</button><button class="btn d" data-a="del">Supprimer</button></div>`; }
  if (PTAB === "photographes") h += `<div class="bar"><button class="btn p" data-a="inv">+ Inviter un photographe</button></div><div class="list">${D.ph.map(p => `<div class="row" style="cursor:default"><span class="ph" style="display:grid;place-items:center;font-weight:800;color:var(--teal-d)">${p.nom.split(" ").map(w => w[0]).join("").slice(0, 2)}</span><span class="t" style="flex:1"><span class="n">${esc(p.nom)}<span class="bd ${p.st === "première série" ? "c" : p.st === "invitation envoyée" ? "h" : "l"}">${p.st}</span></span><span class="m">${p.n} photos${p.ig ? " · Instagram " + esc(p.ig) : ""}${p.fb ? " · " + esc(p.fb) : ""}${p.site ? " · " + esc(p.site) : ""}</span></span><button class="btn s" data-a="phm">…</button></div>`).join("")}</div>
    <div class="card" id="invbox" hidden><h3 style="margin:4px 0">Lien d'invitation</h3><div class="grid"><div class="f"><label>Prénom</label><input value="Prénom"></div><div class="f"><label>Nom</label><input value="Nom"></div></div>
    <div class="plink"><input readonly value="https://dossardpei.re/photos/depot/?i=7Kq2xP&p=Prénom&n=Nom"><button class="btn p">Copier</button></div><p style="font-size:13px;color:var(--ink2);margin:8px 0 0">Ses photos seront publiées sans validation. Le lien marche 30 jours.</p></div>`;
  if (PTAB === "sig") h += `<div class="list">${D.sig.map(s => `<div class="card" style="display:flex;gap:12px;align-items:flex-start;margin:0"><img src="/photos/demo/${s.f}_s.webp" alt="" style="width:120px;aspect-ratio:3/2;object-fit:cover;border-radius:10px;flex:none"><div style="flex:1;min-width:0">
    ${s.k === "retirer" ? `<b>Demande de retrait</b><div class="pmeta"><span>${esc(s.course)}</span><span>${s.at}</span><span>${esc(s.mail)}</span></div><p style="margin:6px 0 0;font-size:14px">« ${esc(s.raison)} »</p><div class="pact"><button class="btn d">Supprimer la photo</button><button class="btn">Masquer</button><button class="btn">Ignorer</button></div>`
      : `<b>« C'est moi » : dossard ${s.dos}</b><div class="pmeta"><span>${esc(s.course)}</span><span>${s.at}</span></div><div class="pact"><button class="btn p">Ajouter le dossard ${s.dos}</button><button class="btn">Ignorer</button></div>`}</div></div>`).join("")}</div>`;
  v.innerHTML = `<p style="margin:0 0 10px;padding:6px 10px;border-radius:10px;background:var(--warn-bg);color:var(--warn);font-size:13px;font-weight:600">Aperçu : données et images de démonstration.</p>` + h;
  $$("[data-pt]", v).forEach(b => b.onclick = () => { PTAB = b.dataset.pt; PSEL.clear(); viewPhotos(); });
  $$("[data-ps]", v).forEach(c => c.onchange = () => { c.checked ? PSEL.add(c.dataset.ps) : PSEL.delete(c.dataset.ps); if (PTAB === "photos") viewPhotos(); });
  $$("[data-a]", v).forEach(b => b.onclick = () => { const a = b.dataset.a;
    if (a === "all") { D.photos.forEach(p => PSEL.add(p.f)); viewPhotos(); }
    else if (a === "none") { PSEL.clear(); viewPhotos(); }
    else if (a === "del") { if (confirm(`Supprimer définitivement ${PSEL.size} photo${PSEL.size > 1 ? "s" : ""} ? Elles seront effacées du site et du stockage. Le photographe est prévenu.`)) { D.photos = D.photos.filter(p => !PSEL.has(p.f)); PSEL.clear(); toast("Photos supprimées"); viewPhotos(); } }
    else if (a === "hide") { D.photos.forEach(p => { if (PSEL.has(p.f)) p.hid = true; }); PSEL.clear(); toast("Photos masquées"); viewPhotos(); }
    else if (a === "inv") $("#invbox").hidden = false;
    else toast("Aperçu : rien n'est enregistré"); });
  const pc = $("#pcourse"); if (pc) pc.onchange = () => { PCOURSE = pc.value; viewPhotos(); };
}
'''
s = s.replace("function viewClubs() {", js + "function viewClubs() {", 1)
open(f, "w").write(s)
