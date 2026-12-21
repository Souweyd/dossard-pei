// Salat sur ma sortie: where the runner is at each prayer time along a track, and where to stop.
// Everything runs in the browser: the GPX file is read here and never sent anywhere.
(function () {
  "use strict";
  const $ = s => document.querySelector(s);
  const A = window.adhan, rad = Math.PI / 180;
  const KEYS = ["fajr", "dhuhr", "asr", "maghrib", "isha"];
  const NAMES = { fajr: "Fajr", dhuhr: "Dhuhr", asr: "Asr", maghrib: "Maghrib", isha: "Isha" };
  const COL = { fajr: "#5161b8", dhuhr: "#c99200", asr: "#d9641f", maghrib: "#c2456b", isha: "#2b3f75" };
  const NEAR = 150;   // m: a water point or a mosque this close to the track counts as on the way
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const hm = x => { const d = new Date(x); return d.getHours() + " h " + String(d.getMinutes()).padStart(2, "0"); };
  const k1 = x => x.toFixed(1).replace(".", ",");
  const nth = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
  const dur = ms => { const m = Math.round(ms / 6e4); return Math.floor(m / 60) + " h " + String(m % 60).padStart(2, "0"); };
  const store = { get(k) { try { return JSON.parse(localStorage.getItem("salat." + k)); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem("salat." + k, JSON.stringify(v)); } catch (e) { /* private mode */ } } };

  function dist(a, b) {
    const dl = (b[0] - a[0]) * rad, dn = (b[1] - a[1]) * rad;
    const h = Math.sin(dl / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dn / 2) ** 2;
    return 2 * 6371000 * Math.asin(Math.sqrt(h));
  }
  // horizon dip seen from altitude h: sunrise earlier and sunset later, by about 6 min at 2 000 m here
  function altShiftMin(h, lat, date) {
    if (!h || h < 50) return 0;
    const dip = 0.0347 * Math.sqrt(h);
    const doy = Math.floor((date - new Date(date.getFullYear(), 0, 0)) / 864e5);
    const decl = -23.44 * Math.cos(2 * Math.PI / 365 * (doy + 10));
    return dip / (15 * Math.cos(lat * rad) * Math.cos(decl * rad)) * 60;
  }
  function params(o) {
    let p;
    if (o.method === "France12" || o.method === "France18") { p = A.CalculationMethod.Other(); p.fajrAngle = p.ishaAngle = o.method === "France12" ? 12 : 18; }
    else p = A.CalculationMethod[o.method]();
    p.madhab = o.madhab === "shafi" ? A.Madhab.Shafi : A.Madhab.Hanafi;
    return p;
  }
  // the windows of the day that holds moment t at point a ([start, end] in ms); the night window
  // before Fajr belongs to the previous evening's Isha
  const wcache = new Map();
  function windows(a, t, o) {
    const d = new Date(t); d.setHours(12, 0, 0, 0);
    const key = d.toDateString() + (a[0]).toFixed(2) + (a[1]).toFixed(2) + Math.round((a[2] || 0) / 100) + o.method + o.madhab;
    if (wcache.has(key)) return wcache.get(key);
    const p = params(o), c = new A.Coordinates(a[0], a[1]);
    const td = new A.PrayerTimes(c, d, p), nx = new A.PrayerTimes(c, new Date(+d + 864e5), p), pv = new A.PrayerTimes(c, new Date(+d - 864e5), p);
    const s = altShiftMin(a[2], a[0], d) * 6e4;
    const w = { fajr: [+td.fajr, +td.sunrise - s], dhuhr: [+td.dhuhr, +td.asr], asr: [+td.asr, +td.maghrib + s], maghrib: [+td.maghrib + s, +td.isha], isha: [+td.isha, +nx.fajr], isha0: [+pv.isha, +td.fajr] };
    wcache.set(key, w); return w;
  }
  function openAt(a, t, o) {
    const w = windows(a, t, o);
    for (const k of KEYS) if (t >= w[k][0] && t < w[k][1]) return { key: k, win: w[k] };
    if (t >= w.isha0[0] && t < w.isha0[1]) return { key: "isha", win: w.isha0 };
    return null;
  }

  // ---------- track ----------
  let TR = null;   // { name, info, pts:[[lat,lng,alt,time?]], km:[cum km], up:[cum D+], scale, times }
  let POIS = [];   // [[lat,lng,type,name]] e: drinking water, p: water point, s: spring, m: mosque
  function prepare(name, info, pts, kmOfficial) {
    pts = pts.filter(p => isFinite(p[0]) && isFinite(p[1]));
    if (pts.length < 2) throw new Error("Ce fichier ne contient pas de tracé lisible.");
    let L = 0; const raw = [0];
    for (let i = 1; i < pts.length; i++) { L += dist(pts[i - 1], pts[i]) / 1000; raw.push(L); }
    const scale = kmOfficial && L ? kmOfficial / L : 1;
    const km = raw.map(x => x * scale), up = [0];
    // D+ with a 3 m threshold so the noise of a GPS altitude does not add climbing
    let base = pts[0][2] || 0, acc = 0;
    for (let i = 1; i < pts.length; i++) { const z = pts[i][2]; if (z == null) { up.push(acc); continue; } if (z - base > 3) { acc += z - base; base = z; } else if (base - z > 3) base = z; up.push(acc); }
    const times = pts.every(p => p[3]) && pts[pts.length - 1][3] > pts[0][3];
    // nearest water point and mosque for each point (grid of about 1 km)
    const grid = new Map(), cell = p => Math.floor(p[0] * 100) + ":" + Math.floor(p[1] * 100);
    POIS.forEach(q => { const k = cell(q); (grid.get(k) || grid.set(k, []).get(k)).push(q); });
    const near = pts.map(p => {
      let w = null, m = null; const a = Math.floor(p[0] * 100), b = Math.floor(p[1] * 100);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const q of grid.get((a + i) + ":" + (b + j)) || []) {
        const d = dist(p, q); if (d > NEAR) continue;
        if (q[2] === "m") { if (!m || d < m.d) m = { d, q }; } else if (!w || d < w.d) w = { d, q };
      }
      return { w, m };
    });
    TR = { name, info, pts, km, up, scale, times, near, total: km[km.length - 1], dp: acc };
  }
  function parseGPX(text) {
    const x = new DOMParser().parseFromString(text, "application/xml");
    if (x.querySelector("parsererror")) throw new Error("Ce fichier n'est pas un GPX lisible.");
    let nodes = [...x.getElementsByTagName("trkpt")];
    if (!nodes.length) nodes = [...x.getElementsByTagName("rtept")];
    const pts = nodes.map(n => {
      const e = n.getElementsByTagName("ele")[0], t = n.getElementsByTagName("time")[0];
      return [+n.getAttribute("lat"), +n.getAttribute("lon"), e ? Math.round(+e.textContent) : null, t ? Date.parse(t.textContent) || null : null];
    });
    const nm = x.getElementsByTagName("name")[0];
    return { name: nm ? nm.textContent.trim() : "", pts };
  }

  // ---------- simulation ----------
  function simulate(o) {
    const P = TR.pts, n = P.length, stopMs = o.stop * 6e4, mg = o.margin * 6e4, start = o.start;
    // base time at each point, without stops: real times of the GPX, or the km-effort pace
    const tb = new Array(n);
    if (o.useTime) { const t0 = P[0][3]; for (let i = 0; i < n; i++) tb[i] = start + (P[i][3] - t0); }
    else for (let i = 0; i < n; i++) tb[i] = start + (TR.km[i] + TR.up[i] / 100) / o.pace * 36e5;
    const slope = i => { // average slope over about 150 m around i
      let a = i, b = i; while (a > 0 && TR.km[i] - TR.km[a] < .075) a--; while (b < n - 1 && TR.km[b] - TR.km[i] < .075) b++;
      const d = (TR.km[b] - TR.km[a]) * 1000; return d > 0 ? Math.abs((P[b][2] || 0) - (P[a][2] || 0)) / d : 0;
    };
    const seg = [], stops = [], done = new Set(), crossed = {};
    let shift = 0, plan = null;
    for (let i = 0; i < n; i++) {
      const t = tb[i] + shift, cur = openAt(P[i], t, o);
      seg.push({ i, t, key: cur && cur.key });
      if (!cur) continue;
      const id = cur.key + new Date(cur.win[0] + 3 * 36e5).toDateString();   // one window per prayer and day, whatever the point
      (crossed[id] || (crossed[id] = { key: cur.key, win: cur.win, i0: i, i1: i })).i1 = i;
      if (done.has(id)) { if (plan && plan.id === id && plan.j === i) { apply(i, t, cur, id); } continue; }
      if (cur.win[0] < start) {   // already open at the start: to pray before leaving
        done.add(id); stops.push({ key: cur.key, before: true, win: cur.win, i, t, q: A.Qibla(new A.Coordinates(P[i][0], P[i][1])) }); continue;
      }
      const s0 = cur.win[0] + mg, s1 = cur.win[1] - mg;
      if (t < s0 || t + stopMs > s1) continue;
      // first point inside the safe window: choose where to stop among the points still in it
      done.add(id);
      let j = i;
      if (o.where !== "first") {
        let best = null;
        for (let k = i; k < n; k++) {
          const tk = tb[k] + shift; if (tk + stopMs > s1 || tk - t > 90 * 6e4) break;
          const sc = o.where === "water" ? (TR.near[k].w ? TR.near[k].w.d + (tk - t) / 6e4 * 5 : Infinity) : slope(k) * 1000 + (tk - t) / 6e4 * .5;
          if (sc < Infinity && (!best || sc < best.sc)) best = { k, sc };
        }
        if (best) j = best.k;
      }
      plan = { id, j, key: cur.key, win: cur.win, safe: [s0, s1] };
      if (j === i) apply(i, t, cur, id);
    }
    function apply(i, t, cur, id) {
      const w = plan.win;
      stops.push({ key: plan.key, win: w, safe: plan.safe, i, t, q: A.Qibla(new A.Coordinates(P[i][0], P[i][1])), water: TR.near[i].w, mosque: TR.near[i].m });
      shift += stopMs; plan = null;
      seg.push({ i, t: t + stopMs, key: cur.key, stop: true });
    }
    // windows crossed without room for a safe stop
    const missed = Object.entries(crossed).filter(([id]) => !done.has(id)).map(([, c]) => c);
    // water points and mosques inside each crossed window
    for (const s of stops) {
      const c = Object.values(crossed).find(c => c.key === s.key && c.win[0] === s.win[0]); s.range = c;
      if (!c) continue;
      const ws = [], ms = [];
      for (let k = c.i0; k <= c.i1; k++) { const nr = TR.near[k]; if (nr.w && !ws.some(x => x.q === nr.w.q)) ws.push({ ...nr.w, k }); if (nr.m && !ms.some(x => x.q === nr.m.q)) ms.push({ ...nr.m, k }); }
      s.ws = ws; s.ms = ms;
    }
    return { seg, stops, missed, end: tb[n - 1] + shift };
  }

  // ---------- form ----------
  const F = { day: $("#day"), hour: $("#hour"), pace: $("#pace"), stop: $("#stop"), margin: $("#margin"), where: $("#where"), method: $("#method"), madhab: $("#madhab"), usetime: $("#usetime") };
  const saved = store.get("opts") || {};
  ["pace", "stop", "margin", "where", "method", "madhab"].forEach(k => { if (saved[k] != null) F[k].value = saved[k]; });
  $("#paceo").textContent = F.pace.value;
  function opts() {
    const [y, m, d] = F.day.value.split("-").map(Number), [h, mi] = F.hour.value.split(":").map(Number);
    return { start: +new Date(y, m - 1, d, h, mi), pace: +F.pace.value, stop: +F.stop.value, margin: +F.margin.value, where: F.where.value, method: F.method.value, madhab: F.madhab.value, useTime: !!(TR && TR.times && F.usetime.checked) };
  }
  function estDur() { if (!TR) return; const o = opts(); $("#dur").textContent = dur((TR.total + TR.dp / 100) / o.pace * 36e5); }
  F.pace.addEventListener("input", () => { $("#paceo").textContent = F.pace.value; estDur(); });
  F.usetime.addEventListener("change", () => { $("#pacewrap").hidden = F.usetime.checked; });
  $("#edit").addEventListener("click", () => { const s = $("#set"); s.hidden = !s.hidden; $("#edit").setAttribute("aria-expanded", String(!s.hidden)); });
  $("#set").addEventListener("submit", e => { e.preventDefault(); const o = opts(); store.set("opts", { pace: o.pace, stop: o.stop, margin: o.margin, where: o.where, method: o.method, madhab: o.madhab }); render(); $("#set").hidden = true; $("#edit").setAttribute("aria-expanded", "false"); $("#res").scrollIntoView({ behavior: "smooth" }); });
  const pad = n => String(n).padStart(2, "0");
  function setStart(t) { const d = new Date(t); F.day.value = d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); F.hour.value = pad(d.getHours()) + ":" + pad(d.getMinutes()); }

  // ---------- display ----------
  let map, layer, qrose, LAST3D = null;
  const qsvg = deg => `<svg viewBox="-20 -20 40 40" aria-hidden="true"><circle r="18" fill="var(--bg)"/><text y="-10" text-anchor="middle" font-size="7" fill="currentColor">N</text><g transform="rotate(${deg})"><path d="M0 -14 L5 4 L0 1 L-5 4 Z" fill="var(--accent)"/></g></svg>`;
  const POIN = { e: "fontaine d'eau potable", p: "point d'eau", s: "source (eau non contrôlée)", m: "mosquée" };
  const poiName = q => (q[3] ? esc(q[3]) + ", " : "") + POIN[q[2]];
  function render() {
    const o = opts(), R = simulate(o), P = TR.pts;
    $("#res").hidden = false;
    $("#tname").textContent = TR.name;
    $("#tinfo").textContent = `${k1(TR.total)} km, ${nth(TR.dp)} m D+${TR.info ? ", " + TR.info : ""}. Arrivée estimée vers ${hm(R.end)}.`;
    const methodTxt = F.method.options[F.method.selectedIndex].text;
    $("#chips").innerHTML = [new Date(o.start).toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "long" }) + ", départ " + hm(o.start), o.useTime ? "Heures de ton GPX" : o.pace + " km-e/h", "Arrêt " + o.stop + " min", "Marge " + o.margin + " min", "Asr " + (o.madhab === "shafi" ? "chaféite" : "hanafite")].map(x => `<span class="chip">${esc(x)}</span>`).join("");
    // map
    if (!map) {
      map = L.map("map", { zoomControl: true, attributionControl: true, scrollWheelZoom: false, zoomSnap: .25 });
      map.attributionControl.setPrefix(false);
      L.tileLayer("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/png", { maxZoom: 18, attribution: "© IGN, OpenStreetMap" }).addTo(map);
    }
    if (layer) layer.remove(); if (hl) { hl.remove(); hl = null; }
    layer = L.layerGroup().addTo(map);
    // the track in runs of one colour; each run knows its prayer window and when the runner is on it
    const runs = []; { let rn = null; R.seg.filter(x => !x.stop).forEach(x => {
      if (!rn || x.key !== rn.key) { if (rn) rn.idx.push(x.i); rn = { key: x.key, idx: [x.i], t0: x.t }; runs.push(rn); } else rn.idx.push(x.i);
      rn.t1 = x.t; }); }
    runs.forEach(rn => { const w = rn.key ? openAt(P[rn.idx[0]], rn.t0, o) : null; rn.win = w && w.key === rn.key ? w.win : null; rn.pts = rn.idx.map(i => [P[i][0], P[i][1]]); });
    const LV = 3, last = runs.length - 1;
    runs.forEach((rn, n) => {
      if (rn.pts.length < 2) return;
      const pop = rn.key ? `<b>${NAMES[rn.key]}</b><br>Plage : ${hm(rn.win[0])} à ${hm(rn.win[1])}<br>Tu y es du km ${k1(TR.km[rn.idx[0]])} (${hm(rn.t0)}) au km ${k1(TR.km[rn.idx.at(-1)])} (${hm(rn.t1)})` : `<b>Hors plage</b><br>Du km ${k1(TR.km[rn.idx[0]])} (${hm(rn.t0)}) au km ${k1(TR.km[rn.idx.at(-1)])} (${hm(rn.t1)})`;
      L.polyline(rn.pts, { color: rn.key ? COL[rn.key] : "#9aa3a0", weight: rn.key ? 6 : 4, opacity: .95 }).addTo(layer);
      L.polyline(rn.pts, { color: "#000", weight: 24, opacity: 0 }).bindPopup(pop).addTo(layer);   // wider area to tap
      if (!rn.key || !rn.win) return;
      const lab = (ll, html, cls) => L.marker(ll, { icon: L.divIcon({ className: "", html: `<span class="tl ${cls || ""}" style="--c:${COL[rn.key]}">${html}</span>`, iconSize: null }), interactive: false, zIndexOffset: cls === "tn" ? 320 : 300 }).addTo(layer);
      const at = f => rn.pts[Math.min(rn.pts.length - 1, Math.round((rn.pts.length - 1) * f))];
      if (LV === 1) {   // a time at each end of the block, the prayer's name near its start
        if (n > 0) lab(rn.pts[0], hm(rn.win[0]), "tb");
        if (n < last) lab(rn.pts.at(-1), hm(rn.win[1]), "tb");
        lab(at(.18), NAMES[rn.key], "tn");
      } else if (LV === 3) {   // one label in the middle of the block: name and window
        lab(at(.5), `${NAMES[rn.key]} <small>${hm(rn.win[0])} à ${hm(rn.win[1])}</small>`, "tn");
      }
    });
    if (LV === 2) setTimeout(() => {   // name and window written along the line, like a street name
      runs.forEach((rn, n) => { if (!rn.key || !rn.win || rn.pts.length < 4) return;
        const pts = rn.pts[0][1] > rn.pts.at(-1)[1] ? [...rn.pts].reverse() : rn.pts;
        const ln = L.polyline(pts, { opacity: 0, weight: 1, interactive: false }).addTo(layer), path = ln._path; if (!path) return;
        const id = "tp" + n + Math.random().toString(36).slice(2, 6); path.id = id;
        const NS = "http://www.w3.org/2000/svg", tx = document.createElementNS(NS, "text"), tp = document.createElementNS(NS, "textPath");
        tx.setAttribute("class", "tpl"); tx.setAttribute("dy", "-7"); tp.setAttribute("href", "#" + id); tp.setAttribute("startOffset", "50%"); tp.setAttribute("text-anchor", "middle");
        tp.textContent = `${NAMES[rn.key]}  ${hm(rn.win[0])} à ${hm(rn.win[1])}`; tp.style.fill = COL[rn.key]; tx.appendChild(tp); path.parentNode.appendChild(tx);
      }); }, 0);
    LAST3D = { name: TR.name, pts: P, start: P[0], colors: COL, runs: [], stops: R.stops.filter(s => !s.before).map(s => ({ lat: P[s.i][0], lng: P[s.i][1], key: s.key, label: NAMES[s.key] + " vers " + hm(s.t) })),
      legend: [...KEYS.filter(k => R.seg.some(x => x.key === k)).map(k => [k, NAMES[k]]), [null, "Hors plage"]] };
    { let rr = [], ck; R.seg.filter(x => !x.stop).forEach(x => { const p = P[x.i]; if (x.key !== ck) { rr.push(p); if (rr.length > 1) LAST3D.runs.push({ key: ck, pts: rr }); rr = [p]; ck = x.key; } else rr.push(p); }); if (rr.length > 1) LAST3D.runs.push({ key: ck, pts: rr }); }
    const icon = (html, sz) => L.divIcon({ className: "", html, iconSize: [sz, sz], iconAnchor: [sz / 2, sz / 2] });
    const shown = new Set();
    TR.near.forEach(nr => [nr.w, nr.m].forEach(x => { if (!x || shown.has(x.q)) return; shown.add(x.q); const q = x.q, m = q[2] === "m";
      L.marker([q[0], q[1]], { icon: icon(m ? `<svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="8" fill="#0d6b67" stroke="#fff" stroke-width="2"/><path d="M5 12h8v-2.5a4 4 0 0 0-8 0z" fill="#fff"/></svg>` : `<svg width="16" height="18" viewBox="0 0 16 18"><path d="M8 1C8 1 2 8 2 11.5a6 6 0 0 0 12 0C14 8 8 1 8 1z" fill="${q[2] === "s" ? "#7aa6c2" : "#1f78c8"}" stroke="#fff" stroke-width="1.5"/></svg>`, 18) }).bindPopup(poiName(q)).addTo(layer); }));
    R.stops.filter(s => !s.before).forEach(s => L.marker([P[s.i][0], P[s.i][1]], { icon: icon(`<div class="pin" style="background:${COL[s.key]}">${NAMES[s.key][0]}</div>`, 26), zIndexOffset: 500 }).bindPopup(`${NAMES[s.key]} vers ${hm(s.t)}, km ${k1(TR.km[s.i])}`).addTo(layer));
    L.marker([P[0][0], P[0][1]], { icon: icon(`<div class="pin st">D</div>`, 20) }).bindPopup("Départ").addTo(layer);
    // Qibla rose in the corner: the direction hardly changes across the island (about 339°)
    const qd = A.Qibla(new A.Coordinates(P[0][0], P[0][1]));
    if (!qrose) { qrose = L.control({ position: "topright" }); qrose.onAdd = () => L.DomUtil.create("div", "qrose"); qrose.addTo(map); }
    qrose.getContainer().innerHTML = `<svg viewBox="-32 -32 64 72" width="64" height="72" role="img" aria-label="Qibla à ${Math.round(qd)} degrés du nord"><circle r="28" fill="#fff" stroke="#0d6b67" stroke-width="2"/><text y="-17" text-anchor="middle" font-size="9" font-weight="700" fill="#1d2523">N</text><g transform="rotate(${qd.toFixed(1)})"><path d="M0 -24 L6 -6 L0 -10 L-6 -6 Z" fill="#0d6b67"/><path d="M0 -10 V14" stroke="#0d6b67" stroke-width="2"/></g><rect x="-26" y="31" width="52" height="11" rx="5.5" fill="#0d6b67"/><text y="39.5" text-anchor="middle" font-size="7.5" font-weight="700" fill="#fff">Qibla ${Math.round(qd)}°</text></svg>`;
    map.invalidateSize();
    map.fitBounds(L.latLngBounds(P.map(p => [p[0], p[1]])), { padding: [18, 18] });
    // profile
    const hasAlt = P.some(p => p[2] != null);
    if (hasAlt) {
      const W = 360, H = 160, X = 4, segs = R.seg.filter(s => !s.stop), alts = P.map(p => p[2] || 0), mx = Math.max(...alts), mn = Math.min(0, ...alts);
      const x = k => X + k / TR.total * (W - 2 * X), y = a => H - 20 - (a - mn) / ((mx - mn) || 1) * (H - 44);
      let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Profil d'altitude coloré par heure de prière">`, c0 = segs[0].key, poly = [];
      const area = () => { if (poly.length > 1) svg += `<path d="M${poly[0][0]},${H - 20} L${poly.map(p => p.join(",")).join(" L")} L${poly[poly.length - 1][0]},${H - 20} Z" fill="${c0 ? COL[c0] : "#9aa3a0"}" opacity="${c0 ? .9 : .45}"/>`; };
      segs.forEach(s => { const p = [x(TR.km[s.i]).toFixed(1), y(alts[s.i]).toFixed(1)]; if (s.key !== c0) { poly.push(p); area(); poly = [p]; c0 = s.key; } else poly.push(p); }); area();
      const st = R.stops.filter(s => !s.before);
      st.forEach((s, n) => { const xx = x(TR.km[s.i]); svg += `<line x1="${xx}" x2="${xx}" y1="${n % 2 ? 24 : 13}" y2="${H - 20}" stroke="currentColor" stroke-dasharray="2 2" opacity=".7"/><text class="lb" x="${Math.min(W - 30, Math.max(30, xx))}" y="${n % 2 ? 22 : 11}" text-anchor="middle">${NAMES[s.key]} ${hm(s.t)}</text>`; });
      const step = TR.total > 120 ? 40 : TR.total > 60 ? 20 : TR.total > 25 ? 10 : 5;
      for (let k = 0; k <= TR.total + .01; k += step) svg += `<text x="${x(k)}" y="${H - 5}" font-size="9" text-anchor="${k === 0 ? "start" : k + step > TR.total ? "end" : "middle"}">${k} km</text>`;
      svg += `<text x="${W - 4}" y="${H - 22}" font-size="9" text-anchor="end">max ${nth(mx)} m</text></svg>`;
      $("#prof").innerHTML = svg; $("#prof").hidden = false;
    } else $("#prof").hidden = true;
    const keys = KEYS.filter(k => R.seg.some(s => s.key === k));
    $("#legend").innerHTML = keys.map(k => `<span><i style="background:${COL[k]}"></i>${NAMES[k]}</span>`).join("") + `<span><i style="background:#9aa3a0"></i>Hors plage</span>` + (shown.size ? `<span class="poi"><svg width="10" height="12" viewBox="0 0 16 18"><path d="M8 1C8 1 2 8 2 11.5a6 6 0 0 0 12 0C14 8 8 1 8 1z" fill="#1f78c8"/></svg>Eau</span><span class="poi"><svg width="12" height="12" viewBox="0 0 18 18"><circle cx="9" cy="9" r="8" fill="#0d6b67"/></svg>Mosquée</span>` : "");
    // cards, in order along the way
    const items = [...R.stops.map(s => ({ s, t: s.before ? 0 : s.t })), ...R.missed.map(m => ({ m, t: R.seg.find(x => x.i === m.i0).t }))].sort((a, b) => a.t - b.t);
    $("#cards").innerHTML = items.map(({ s, m }) => {
      if (m) return `<div class="card warn"><span class="bar" style="background:${COL[m.key]}"></span><div><h2>${NAMES[m.key]}</h2><div class="w">${hm(m.win[0])} à ${hm(m.win[1])}</div></div><span></span>
        <div class="stop">Pas de place pour un arrêt de ${o.stop} min avec ${o.margin} min de marge</div><div class="det">Tu passes dans cette plage du km ${k1(TR.km[m.i0])} au km ${k1(TR.km[m.i1])}. Prévois-la avant le départ ou après l'arrivée, ou réduis la marge.</div></div>`;
      const qb = `<button type="button" class="qb" data-q="${s.q.toFixed(1)}" aria-label="Ouvrir la boussole Qibla">${qsvg(s.q)}Boussole</button>`;
      if (s.before) return `<div class="card soft"><span class="bar" style="background:${COL[s.key]}"></span><div><h2>${NAMES[s.key]}</h2><div class="w">${hm(s.win[0])} à ${hm(s.win[1])}</div></div>${qb}<div class="stop">Déjà ouverte au départ : à faire avant de partir</div></div>`;
      const r = s.range, near = [];
      if (s.water) near.push(`<b>Eau ici</b> : ${poiName(s.water.q)}, à ${Math.round(s.water.d)} m`);
      else if (s.ws && s.ws.length) near.push(`<b>Eau dans la plage</b> : ${s.ws.slice(0, 2).map(w => `${poiName(w.q)} au km ${k1(TR.km[w.k])}`).join(" ; ")}`);
      if (s.mosque) near.push(`<b>Mosquée</b> à ${Math.round(s.mosque.d)} m : ${poiName(s.mosque.q)}`);
      else if (s.ms && s.ms.length) near.push(`<b>Mosquée dans la plage</b> : ${s.ms.slice(0, 2).map(w => `${poiName(w.q)} au km ${k1(TR.km[w.k])}`).join(" ; ")}`);
      return `<div class="card" data-hl="${r ? r.i0 + "-" + r.i1 : ""}" data-key="${s.key}" tabindex="0"><span class="bar" style="background:${COL[s.key]}"></span>
        <div><h2>${NAMES[s.key]}</h2><div class="w">${hm(s.win[0])} à ${hm(s.win[1])}, plage sûre ${hm(s.safe[0])} à ${hm(s.safe[1])}</div></div>${qb}
        <div class="stop">Arrêt au km ${k1(TR.km[s.i])} vers ${hm(s.t)}</div>
        <div class="det">${P[s.i][2] != null ? nth(P[s.i][2]) + " m d'altitude. " : ""}${r ? `Tu es dans cette plage du km ${k1(TR.km[r.i0])} au km ${k1(TR.km[r.i1])}.` : ""}</div>
        ${near.map(x => `<div class="poi">${x}</div>`).join("")}
        <div class="poi"><a class="qlink" href="https://www.qiblalocator.com/?lat=${P[s.i][0].toFixed(6)}&amp;lon=${P[s.i][1].toFixed(6)}&amp;zoom=18" target="_blank" rel="noopener">Qibla sur la photo aérienne ›</a> <span class="hint">Touche ce bloc pour le voir sur le tracé</span></div></div>`;
    }).join("") || `<div class="card"><span class="bar" style="background:#9aa3a0"></span><div><h2>Aucune plage</h2></div><span></span><div class="stop">Aucune heure de prière ne commence pendant ta sortie.</div></div>`;
    const on = R.stops.filter(x => !x.before), bf = R.stops.filter(x => x.before);
    const where = x => `km ${k1(TR.km[x.i])}, vers ${hm(x.t)}`;
    let sum = "";
    if (!on.length && !R.missed.length) sum = `<p class="sm0"><b>Aucune salât pendant la course.</b>${bf.length ? " " + bf.map(x => NAMES[x.key]).join(" et ") + " : avant le départ." : ""}</p>`;
    else sum = `<table class="sm2"><caption>Les salât de ta sortie</caption>${[...bf.map(x => [x.key, "Avant le départ", ""]), ...on.map(x => [x.key, "km " + k1(TR.km[x.i]), "vers " + hm(x.t)]), ...R.missed.map(m => [m.key, "Hors course", "plage trop courte"])].map(([k, a2, b2]) => `<tr><th><i style="background:${COL[k]}"></i>${NAMES[k]}</th><td>${a2}</td><td>${b2}</td></tr>`).join("")}</table>`;
    $("#sumq").innerHTML = sum;
    $("#note").textContent = `Méthode : ${methodTxt}, Asr ${o.madhab === "shafi" ? "chaféite" : "hanafite"}. ${o.useTime ? "Heures de passage reprises de ton GPX, décalées au départ choisi." : `Heures de passage estimées à ${o.pace} km-e/h, sans les ravitaillements.`}${POIS.length ? "" : " Les points d'eau et les mosquées ne sont pas encore chargés."}`;
    $("#res").hidden = false; estDur();
    const bb = L.latLngBounds(P.map(p => [p[0], p[1]]));
    setTimeout(() => { map.invalidateSize(); map.fitBounds(bb, { padding: [18, 18] }); declutter(); }, 60);
    if (!map._dc) { map._dc = 1; map.on("zoomend moveend", () => setTimeout(declutter, 0)); }
    window.SALATMAP = map;
  }

  // labels on the map: a label that would cover a stop, the start or a label already placed is hidden
  function declutter() {
    const box = $("#map"); if (!box) return;
    const pins = [...box.querySelectorAll(".pin")].map(e => e.getBoundingClientRect()), taken = [];
    const hit = (a, b) => !(a.right < b.left - 2 || a.left > b.right + 2 || a.bottom < b.top - 2 || a.top > b.bottom + 2);
    // times first (they say where a window starts and ends), then names; names also keep off the stop pins
    [...box.querySelectorAll(".tl.tb"), ...box.querySelectorAll(".tl.tn")].forEach(e => {
      e.style.visibility = ""; const r = e.getBoundingClientRect();
      if (taken.some(t => hit(r, t)) || (e.classList.contains("tn") && pins.some(t => hit(r, t)))) e.style.visibility = "hidden"; else taken.push(r);
    });
  }
  let hl = null;
  function highlight(card) {
    const [i0, i1] = (card.dataset.hl || "").split("-").map(Number); if (!(i1 > i0)) return;
    const pts = TR.pts.slice(i0, i1 + 1).map(p => [p[0], p[1]]), c = COL[card.dataset.key];
    if (hl) hl.remove();
    hl = L.layerGroup([L.polyline(pts, { color: "#fff", weight: 14, opacity: .95, interactive: false }), L.polyline(pts, { color: c, weight: 8, opacity: 1, className: "hlpulse", interactive: false })]).addTo(map);
    document.querySelectorAll(".card.sel").forEach(x => x.classList.remove("sel")); card.classList.add("sel");
    $(".mapw").scrollIntoView({ behavior: "smooth", block: "start" });
    setTimeout(() => map.fitBounds(L.latLngBounds(pts), { padding: [40, 40], maxZoom: 16 }), 350);
  }
  $("#cards").addEventListener("click", e => { if (e.target.closest(".qb, a")) return; const c = e.target.closest(".card[data-hl]"); if (c) highlight(c); });
  $("#cards").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches(".card[data-hl]")) highlight(e.target); });
  // ---------- full-screen map, and from there the 3D view ----------
  function fullscreen(on) {
    const w = $(".mapw"); w.classList.toggle("fs", on); document.body.style.overflow = on ? "hidden" : "";
    $("#bfs").hidden = on; $("#b3d").hidden = !on; $("#bfx").hidden = !on; $("#fsleg").hidden = !on;
    if (on) $("#fsleg").innerHTML = $("#legend").innerHTML;
    requestAnimationFrame(() => requestAnimationFrame(() => { map.invalidateSize({ pan: false }); map.fitBounds(L.latLngBounds(TR.pts.map(p => [p[0], p[1]])), { padding: [40, 40], animate: false }); declutter(); }));
  }
  $("#bfs").addEventListener("click", () => fullscreen(true));
  $("#bfx").addEventListener("click", () => fullscreen(false));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && $(".mapw").classList.contains("fs") && !document.querySelector(".v3")) fullscreen(false); });
  // ---------- 3D view, loaded on demand ----------
  $("#b3d").addEventListener("click", () => {
    if (!LAST3D) return;
    const go = () => window.SALAT3D.open(LAST3D);
    if (window.SALAT3D) return go();
    const sc = document.createElement("script"); sc.src = "/salat/v3d.js?v=1"; sc.onload = go; document.head.appendChild(sc);
  });
  // ---------- Qibla compass: the phone's heading turns the arrow; aligned = green ----------
  let QIB = 0, onOri = null;
  const cmp = document.createElement("div"); cmp.className = "cmp"; cmp.hidden = true; cmp.setAttribute("role", "dialog"); cmp.setAttribute("aria-label", "Boussole Qibla");
  cmp.innerHTML = `<button type="button" class="cmpx" aria-label="Fermer">×</button><p class="cmpt">Qibla</p>
    <div class="dial"><svg viewBox="-110 -110 220 220"><circle r="104" class="ring"/><g class="rose">${[0, 90, 180, 270].map((d, i) => `<text transform="rotate(${d}) translate(0 -84)" text-anchor="middle" class="card">${"NESO"[i]}</text>`).join("")}${Array.from({ length: 36 }, (_, i) => `<line transform="rotate(${i * 10})" y1="-104" y2="${i % 9 ? -97 : -92}" class="tick"/>`).join("")}<g class="qa"><path d="M0 -78 L14 -46 L5 -50 L5 -8 L-5 -8 L-5 -50 L-14 -46 Z"/><circle r="6"/></g></g><path class="top" d="M0 -110 L8 -96 L-8 -96 Z"/></svg></div>
    <p class="cmpm" id="cmpm">Tiens ton téléphone à plat.</p><button type="button" class="btn" id="cmpgo">Activer la boussole</button>
    <p class="cmpn">Indication de la boussole du téléphone : écarte-le des objets métalliques. Qibla à ${"<span id=cmpq></span>"}° du nord.</p>`;
  document.body.appendChild(cmp);
  const rose = cmp.querySelector(".rose"), msg = cmp.querySelector("#cmpm");
  function heading(h) {
    rose.style.transform = `rotate(${-h}deg)`;
    const diff = ((QIB - h + 540) % 360) - 180, ok = Math.abs(diff) <= 5;
    cmp.classList.toggle("ok", ok);
    msg.textContent = ok ? "Tu es face à la Qibla." : diff > 0 ? `Tourne à droite de ${Math.round(diff)}°` : `Tourne à gauche de ${Math.round(-diff)}°`;
    if (ok && navigator.vibrate && !cmp.dataset.buzz) { navigator.vibrate(60); cmp.dataset.buzz = 1; } if (!ok) delete cmp.dataset.buzz;
  }
  function startCompass() {
    const go = () => {
      onOri = e => { const h = e.webkitCompassHeading != null ? e.webkitCompassHeading : e.absolute && e.alpha != null ? 360 - e.alpha : null; if (h != null) heading(h); };
      window.addEventListener("deviceorientationabsolute", onOri); window.addEventListener("deviceorientation", onOri);
      $("#cmpgo").hidden = true; msg.textContent = "Tiens ton téléphone à plat et tourne-toi doucement.";
    };
    const D = window.DeviceOrientationEvent;
    if (D && typeof D.requestPermission === "function") D.requestPermission().then(r => r === "granted" ? go() : (msg.textContent = "La boussole n'est pas autorisée : suis la flèche de la carte.")).catch(() => (msg.textContent = "Boussole indisponible sur ce téléphone."));
    else if (D) go(); else msg.textContent = "Boussole indisponible sur cet appareil.";
  }
  function openCompass(q) {
    QIB = q; cmp.querySelector("#cmpq").textContent = Math.round(q); cmp.querySelector(".qa").setAttribute("transform", `rotate(${q})`);
    rose.style.transform = ""; cmp.classList.remove("ok"); cmp.hidden = false; $("#cmpgo").hidden = false; msg.textContent = "Tiens ton téléphone à plat.";
    const sim = new URLSearchParams(location.search).get("heading"); if (sim != null) { $("#cmpgo").hidden = true; heading(+sim); }
  }
  cmp.querySelector(".cmpx").addEventListener("click", () => { cmp.hidden = true; if (onOri) { window.removeEventListener("deviceorientationabsolute", onOri); window.removeEventListener("deviceorientation", onOri); onOri = null; } });
  $("#cmpgo").addEventListener("click", startCompass);
  $("#cards").addEventListener("click", e => { const b = e.target.closest(".qb"); if (b) openCompass(+b.dataset.q); });

  // ---------- sources: a GPX file, or a race of the calendar ----------
  function showErr(m) { const e = $("#err"); e.textContent = m; e.hidden = !m; }
  function loaded(name, info, pts, km, start) {
    prepare(name, info, pts, km);
    $("#usetimewrap").hidden = !TR.times; $("#pacewrap").hidden = !!(TR.times && F.usetime.checked);
    setStart(start || (TR.times ? TR.pts[0][3] : (() => { const d = new Date(); d.setDate(d.getDate() + ((6 - d.getDay() + 7) % 7 || 7)); d.setHours(6, 0, 0, 0); return d; })()));
    showErr(""); render();
  }
  $("#gpxfile").addEventListener("change", e => {
    const f = e.target.files[0]; if (!f) return;
    f.text().then(txt => { const g = parseGPX(txt); $("#course").value = ""; loaded(g.name || f.name.replace(/\.gpx$/i, ""), "ton fichier", g.pts, null, null); }).catch(err => showErr(err.message || "Fichier illisible."));
  });
  let DATA = null;
  const startOf = (r, tr) => {   // the race day, and the start hour of the épreuve closest to this track
    const e = (r.epreuves || []).filter(e => e.h && e.km).sort((a, b) => Math.abs(a.km - tr.km) - Math.abs(b.km - tr.km))[0];
    const m = e && /(\d{1,2})\s*h\s*(\d{2})?/i.exec(e.h);
    const [y, mo, d] = ((e && e.date) || r.date).split("-").map(Number);
    return new Date(y, mo - 1, d, m ? +m[1] : 6, m && m[2] ? +m[2] : 0);
  };
  function pickCourse(v) {
    if (!v) return;
    const [id, ix] = v.split("|"), r = DATA.races.find(x => x.id === id), g = DATA.gpx[id];
    const go = tracks => { const tr = tracks[+ix]; loaded(r.nom + (tracks.length > 1 ? ", " + tr.nom : ""), tracks.length > 1 ? "" : r.commune || "", tr.pts, tr.km, startOf(r, tr)); };
    if (g.pts) go([{ nom: g.nom || "", km: g.km, pts: g.pts }]);
    else fetch("/" + g.file).then(x => x.json()).then(j => go(j.tracks)).catch(() => showErr("Le tracé n'a pas pu être chargé."));
  }
  $("#course").addEventListener("change", e => { history.replaceState(null, "", e.target.value ? "?course=" + encodeURIComponent(e.target.value.split("|")[0]) + "&t=" + e.target.value.split("|")[1] : location.pathname); pickCourse(e.target.value); });
  Promise.all([
    fetch("/data.json").then(r => r.json()).catch(() => null),
    fetch("/salat/pois.json").then(r => r.ok ? r.json() : null).catch(() => null)
  ]).then(([d, p]) => {
    if (p && p.p) POIS = p.p;
    if (!d) return;
    DATA = d;
    const today = new Date().toISOString().slice(0, 10);
    const races = d.races.filter(r => !r.hidden && d.gpx && d.gpx[r.id] && (r.fin || r.date) >= today).sort((a, b) => a.date.localeCompare(b.date));
    const sel = $("#course");
    races.forEach(r => {
      const g = d.gpx[r.id], tracks = g.tracks || [{ nom: g.nom || "" }];
      const og = document.createElement("optgroup"); og.label = r.nom + ", " + new Date(r.date + "T12:00").toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
      tracks.forEach((t, i) => { const op = document.createElement("option"); op.value = r.id + "|" + i; op.textContent = r.nom + (tracks.length > 1 || t.nom ? " : " + (t.nom || "") : "") + (t.km && !String(t.nom).includes("km") ? " (" + k1(t.km) + " km)" : ""); og.appendChild(op); });
      sel.appendChild(og);
    });
    const q = new URLSearchParams(location.search), c = q.get("course");
    if (c && races.some(r => r.id === c)) { sel.value = c + "|" + (q.get("t") || 0); pickCourse(sel.value); }
  });
})();
