// Salat sur ma sortie: where the runner is at each prayer time along a track, and where to stop.
// Everything runs in the browser: the GPX file is read here and never sent anywhere.
(function () {
  "use strict";
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const A = window.adhan, rad = Math.PI / 180;
  const KEYS = ["fajr", "dhuhr", "asr", "maghrib", "isha"];
  const COL = { fajr: "#4a58a8", dhuhr: "#8f6800", asr: "#b8500f", maghrib: "#ab385c", isha: "#2b3f75" };   // on the map; elsewhere the same colours come from salat.css
  const NEAR = 150;   // m: a water point or a mosque this close to the track counts as on the way
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const store = { get(k) { try { return JSON.parse(localStorage.getItem("salat." + k)); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem("salat." + k, JSON.stringify(v)); return true; } catch (e) { return false; } } };
  const QS = new URLSearchParams(location.search);

  // ---------- language ----------
  const DICT = window.SALAT_I18N;
  let LANG = QS.get("lang") || store.get("lang") || ((navigator.language || "fr").slice(0, 2) === "ar" ? "ar" : (navigator.language || "fr").slice(0, 2) === "en" ? "en" : "fr");
  if (!DICT[LANG]) LANG = "fr";
  let T = DICT[LANG];
  const tr = (k, v) => String(T[k] ?? DICT.fr[k] ?? k).replace(/\{(\w+)\}/g, (_, x) => v && v[x] != null ? v[x] : "");
  const NAME = k => T.P[k];
  // all clock times are those of the place where the track starts (its time zone), not of the phone
  let TZ = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const fmtCache = {};
  function parts(ms, tz) {
    tz = tz || TZ; const f = fmtCache[tz] || (fmtCache[tz] = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric" }));
    const o = {}; f.formatToParts(ms).forEach(x => { if (x.type !== "literal") o[x.type] = +x.value; }); return { y: o.year, m: o.month, d: o.day, h: o.hour % 24, mi: o.minute };
  }
  const offMin = (ms, tz) => { const p = parts(ms, tz); return (Date.UTC(p.y, p.m - 1, p.d, p.h, p.mi) - Math.floor(ms / 6e4) * 6e4) / 6e4; };
  const localToUtc = (y, m, d, h, mi) => { const g = Date.UTC(y, m - 1, d, h, mi); return g - offMin(g - offMin(g) * 6e4) * 6e4; };
  const hm = x => { const p = parts(x); return T.hm(p.h, String(p.mi).padStart(2, "0")); };
  const dayStr = x => { const p = parts(x); return p.y + "-" + p.m + "-" + p.d; };
  const k1 = x => x.toFixed(1).replace(".", T.dec);
  const nb = x => String(x).replace(".", T.dec);
  const nth = n => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
  const dur = ms => { const m = Math.round(ms / 6e4); return T.hm(Math.floor(m / 60), String(m % 60).padStart(2, "0")); };
  const LOC = () => LANG === "ar" ? "ar-u-nu-latn" : LANG === "en" ? "en-GB" : "fr-FR";
  function applyLang() {
    T = DICT[LANG]; document.documentElement.lang = LANG; document.documentElement.dir = LANG === "ar" ? "rtl" : "ltr";
    $$("[data-t]").forEach(e => { e.textContent = tr(e.dataset.t); });
    $$("[data-tp]").forEach(e => { e.placeholder = tr(e.dataset.tp); });
    $$("[data-ta]").forEach(e => { e.setAttribute("aria-label", tr(e.dataset.ta)); e.title = tr(e.dataset.ta); });
    $$("[data-min]").forEach(e => { e.textContent = T.min(+e.value); });
    $$("#langs button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.l === LANG)));
    document.title = tr("title"); $("#paceo").textContent = nb($("#pace").value);
  }

  // ---------- geometry and prayer times ----------
  function dist(a, b) {
    const dl = (b[0] - a[0]) * rad, dn = (b[1] - a[1]) * rad;
    const h = Math.sin(dl / 2) ** 2 + Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin(dn / 2) ** 2;
    return 2 * 6371000 * Math.asin(Math.sqrt(h));
  }
  // horizon dip seen from altitude h: sunrise earlier and sunset later (about 6 min at 2 000 m in the tropics)
  function altShiftMin(h, lat, date) {
    if (!h || h < 50) return 0;
    const dip = 0.0347 * Math.sqrt(h);
    const doy = Math.floor((date - new Date(date.getFullYear(), 0, 0)) / 864e5);
    const decl = -23.44 * Math.cos(2 * Math.PI / 365 * (doy + 10));
    return Math.min(20, dip / (15 * Math.cos(lat * rad) * Math.cos(decl * rad)) * 60);
  }
  function params(o) {
    let p;
    const other = (f, i) => { const q = A.CalculationMethod.Other(); q.fajrAngle = f; q.ishaAngle = i; return q; };
    if (o.method === "France12") p = other(12, 12);
    else if (o.method === "France18") p = other(18, 18);
    else if (o.method === "Morocco") p = other(19, 17);
    else p = (A.CalculationMethod[o.method] || A.CalculationMethod.MuslimWorldLeague)();
    p.madhab = o.madhab === "shafi" ? A.Madhab.Shafi : A.Madhab.Hanafi;
    return p;
  }
  // the usual settings where the track starts (rough country boxes; the runner can always change them)
  const REGIONS = [
    ["re", [-21.5, -20.8, 55.1, 55.9], "Karachi", "hanafi", "Indian/Reunion"], ["mu", [-20.6, -19.9, 57.2, 57.9], "Karachi", "hanafi", "Indian/Mauritius"],
    ["yt", [-13.1, -12.6, 44.9, 45.4], "MuslimWorldLeague", "shafi", "Indian/Mayotte"], ["km", [-12.5, -11.3, 43.1, 44.6], "MuslimWorldLeague", "shafi", "Indian/Comoro"],
    ["qa", [24.4, 26.3, 50.7, 51.7], "Qatar", "shafi", "Asia/Qatar"], ["ae", [22.6, 26.1, 51.5, 56.4], "Dubai", "shafi", "Asia/Dubai"], ["kw", [28.5, 30.1, 46.5, 48.5], "Kuwait", "shafi", "Asia/Kuwait"],
    ["sa", [16, 32.2, 34.5, 55.7], "UmmAlQura", "shafi", "Asia/Riyadh"], ["eg", [22, 31.7, 24.7, 36.9], "Egyptian", "shafi", "Africa/Cairo"],
    ["ma", [27.6, 35.95, -13.2, -1], "Morocco", "shafi", "Africa/Casablanca"], ["tn", [30.2, 37.6, 7.5, 11.6], "MuslimWorldLeague", "shafi", "Africa/Tunis"], ["dz", [19, 37.1, -8.7, 12], "MuslimWorldLeague", "shafi", "Africa/Algiers"],
    ["sn", [12.3, 16.7, -17.6, -11.3], "MuslimWorldLeague", "shafi", "Africa/Dakar"], ["tr", [35.8, 42.2, 25.6, 44.9], "Turkey", "hanafi", "Europe/Istanbul"],
    ["pk", [23.5, 37.1, 60.8, 77.8], "Karachi", "hanafi", "Asia/Karachi"], ["bd", [20.6, 26.7, 88, 92.7], "Karachi", "hanafi", "Asia/Dhaka"], ["in", [6.5, 35.7, 68, 97.5], "Karachi", "hanafi", "Asia/Kolkata"],
    ["gb", [49.8, 60.9, -8.2, 1.8], "MoonsightingCommittee", "hanafi", "Europe/London"], ["fr", [41.3, 51.2, -5.2, 9.7], "MuslimWorldLeague", "shafi", "Europe/Paris"],
    ["us", [24.5, 70, -168, -52], "NorthAmerica", "shafi", null], ["my", [-11, 7.5, 95, 141], "Singapore", "shafi", null]
  ];
  const regionAt = p => REGIONS.find(([, b]) => p[0] >= b[0] && p[0] <= b[1] && p[1] >= b[2] && p[1] <= b[3]) || ["other", null, "MuslimWorldLeague", "shafi", null];
  // time zone of a point: the country's, else one from the longitude (no summer time)
  const tzAt = p => { const r = regionAt(p); if (r[4]) return r[4]; const h = Math.round(p[1] / 15); return h === 0 ? "UTC" : "Etc/GMT" + (h > 0 ? "-" : "+") + Math.abs(h); };

  // the windows of the day that holds moment t at point a ([start, end] in ms); the night window
  // before Fajr belongs to the previous evening's Isha
  const wcache = new Map();
  function windows(a, t, o) {
    const pt = parts(t), d = new Date(pt.y, pt.m - 1, pt.d, 12);   // adhan reads the calendar day from the date's fields
    const key = dayStr(t) + a[0].toFixed(2) + a[1].toFixed(2) + Math.round((a[2] || 0) / 100) + o.method + o.madhab;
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
  let TR = null;   // { name, info, src, pts:[[lat,lng,alt,time?]], km, up, times, near, total, dp }
  let POIS = [];   // [[lat,lng,type,name]] e: drinking water, p: water point, s: spring, m: mosque
  function prepare(name, info, pts, kmOfficial, src) {
    pts = pts.filter(p => isFinite(p[0]) && isFinite(p[1]));
    if (pts.length < 2) throw new Error(tr("eNoTrack"));
    let L0 = 0; const raw = [0];
    for (let i = 1; i < pts.length; i++) { L0 += dist(pts[i - 1], pts[i]) / 1000; raw.push(L0); }
    const scale = kmOfficial && L0 ? kmOfficial / L0 : 1;
    const km = raw.map(x => x * scale), up = [0];
    // D+ with a 3 m threshold so the noise of a GPS altitude does not add climbing
    let base = pts[0][2] || 0, acc = 0;
    for (let i = 1; i < pts.length; i++) { const z = pts[i][2]; if (z == null) { up.push(acc); continue; } if (z - base > 3) { acc += z - base; base = z; } else if (base - z > 3) base = z; up.push(acc); }
    const times = pts.every(p => p[3]) && pts[pts.length - 1][3] > pts[0][3];
    TR = { name, info, src, pts, km, up, times, near: nearOf(pts), total: km[km.length - 1], dp: acc };
    TZ = tzAt(pts[0]); wcache.clear();
  }
  function nearOf(pts) {
    const grid = new Map(), cell = p => Math.floor(p[0] * 100) + ":" + Math.floor(p[1] * 100);
    POIS.forEach(q => { const k = cell(q); (grid.get(k) || grid.set(k, []).get(k)).push(q); });
    return pts.map(p => {
      let w = null, m = null; const a = Math.floor(p[0] * 100), b = Math.floor(p[1] * 100);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const q of grid.get((a + i) + ":" + (b + j)) || []) {
        const d = dist(p, q); if (d > NEAR) continue;
        if (q[2] === "m") { if (!m || d < m.d) m = { d, q }; } else if (!w || d < w.d) w = { d, q };
      }
      return { w, m };
    });
  }
  // water points and mosques outside La Réunion: asked to OpenStreetMap for the area around the track only
  // (a rectangle, never the track itself), kept on the phone for 30 days
  const RE_BOX = [-21.45, -20.85, 55.2, 55.85];
  async function fetchPois() {
    const P = TR.pts, la = P.map(p => p[0]), lo = P.map(p => p[1]);
    const b = [Math.min(...la) - .003, Math.max(...la) + .003, Math.min(...lo) - .003, Math.max(...lo) + .003].map(v => +v.toFixed(3));
    if (b[0] >= RE_BOX[0] && b[1] <= RE_BOX[1] && b[2] >= RE_BOX[2] && b[3] <= RE_BOX[3]) return;   // the island's file already has them
    if ((b[1] - b[0]) * (b[3] - b[2]) > 1.2) return;   // a very long track: too large an area to ask
    const key = "pois:" + b.join(","), kept = store.get(key);
    let pts = kept && Date.now() - kept.at < 30 * 864e5 ? kept.p : null;
    if (!pts) {
      const bb = `(${b[0]},${b[2]},${b[1]},${b[3]})`;
      const q = `[out:json][timeout:25];(nwr["amenity"="drinking_water"]${bb};nwr["amenity"="water_point"]${bb};nwr["man_made"="water_tap"]${bb};nwr["natural"="spring"]${bb};nwr["amenity"="place_of_worship"]["religion"="muslim"]${bb};);out center tags;`;
      for (const u of ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]) {
        try { const r = await fetch(u, { method: "POST", body: "data=" + encodeURIComponent(q), headers: { "Content-Type": "application/x-www-form-urlencoded" } }); if (!r.ok) continue; const j = await r.json(); pts = j.elements.map(e => { const t = e.tags || {}, k = t.religion === "muslim" ? "m" : t.amenity === "drinking_water" || (t.natural === "spring" && t.drinking_water === "yes") ? "e" : t.natural === "spring" ? "s" : t.drinking_water === "no" ? null : "p"; const a = e.lat ?? (e.center && e.center.lat), o = e.lon ?? (e.center && e.center.lon); return k && a != null ? [+a.toFixed(5), +o.toFixed(5), k, t.name || ""] : null; }).filter(Boolean); break; } catch (e) { /* next server */ }
      }
      if (!pts) return;
      store.set(key, { at: Date.now(), p: pts });
    }
    if (!pts.length) return;
    const have = new Set(POIS.map(q => q[0] + "," + q[1]));
    pts.forEach(q => { if (!have.has(q[0] + "," + q[1])) POIS.push(q); });
    TR.near = nearOf(TR.pts); render();
  }
  function parseGPX(text) {
    const x = new DOMParser().parseFromString(text, "application/xml");
    if (x.querySelector("parsererror")) throw new Error(tr("eNotGpx"));
    let nodes = [...x.getElementsByTagName("trkpt")];
    if (!nodes.length) nodes = [...x.getElementsByTagName("rtept")];
    if (!nodes.length) throw new Error(tr("eNotGpx"));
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
    const tb = new Array(n);
    if (o.useTime) { const t0 = P[0][3]; for (let i = 0; i < n; i++) tb[i] = start + (P[i][3] - t0); }
    else for (let i = 0; i < n; i++) tb[i] = start + (TR.km[i] + TR.up[i] / 100) / o.pace * 36e5;
    const slope = i => {
      let a = i, b = i; while (a > 0 && TR.km[i] - TR.km[a] < .075) a--; while (b < n - 1 && TR.km[b] - TR.km[i] < .075) b++;
      const d = (TR.km[b] - TR.km[a]) * 1000; return d > 0 ? Math.abs((P[b][2] || 0) - (P[a][2] || 0)) / d : 0;
    };
    const seg = [], stops = [], done = new Set(), crossed = {};
    let shift = 0, plan = null;
    for (let i = 0; i < n; i++) {
      const t = tb[i] + shift, cur = openAt(P[i], t, o);
      seg.push({ i, t, key: cur && cur.key });
      if (!cur) continue;
      const id = cur.key + dayStr(cur.win[0] + 3 * 36e5);   // one window per prayer and day, whatever the point
      (crossed[id] || (crossed[id] = { key: cur.key, win: cur.win, i0: i, i1: i })).i1 = i;
      if (done.has(id)) { if (plan && plan.id === id && plan.j === i) apply(i, t, cur); continue; }
      if (cur.win[0] < start) { done.add(id); stops.push({ key: cur.key, before: true, win: cur.win, i, t, q: A.Qibla(new A.Coordinates(P[i][0], P[i][1])) }); continue; }
      const s0 = cur.win[0] + mg, s1 = cur.win[1] - mg;
      if (t < s0 || t + stopMs > s1) continue;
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
      if (j === i) apply(i, t, cur);
    }
    function apply(i, t, cur) {
      stops.push({ key: plan.key, win: plan.win, safe: plan.safe, i, t, q: A.Qibla(new A.Coordinates(P[i][0], P[i][1])), water: TR.near[i].w, mosque: TR.near[i].m });
      shift += stopMs; plan = null;
      seg.push({ i, t: t + stopMs, key: cur.key, stop: true });
    }
    const missed = Object.entries(crossed).filter(([id]) => !done.has(id)).map(([, c]) => c);
    for (const s of stops) {
      const c = Object.values(crossed).find(c => c.key === s.key && c.win[0] === s.win[0]); s.range = c;
      if (!c) continue;
      const ws = [], ms = [];
      for (let k = c.i0; k <= c.i1; k++) { const nr = TR.near[k]; if (nr.w && !ws.some(x => x.q === nr.w.q)) ws.push({ ...nr.w, k }); if (nr.m && !ms.some(x => x.q === nr.m.q)) ms.push({ ...nr.m, k }); }
      s.ws = ws; s.ms = ms;
    }
    return { seg, stops, missed, end: tb[n - 1] + shift };
  }

  // ---------- settings ----------
  const F = { day: $("#day"), hour: $("#hour"), pace: $("#pace"), stop: $("#stop"), margin: $("#margin"), where: $("#where"), method: $("#method"), madhab: $("#madhab"), usetime: $("#usetime") };
  const saved = store.get("opts") || {};
  ["pace", "stop", "margin", "where"].forEach(k => { if (saved[k] != null) F[k].value = saved[k]; });
  let MANUAL = saved.manual ? { method: saved.method, madhab: saved.madhab } : null;
  // a shared link carries its own settings (they are not saved)
  const SH = { p: "pace", s: "stop", m: "margin", w: "where" };
  Object.entries(SH).forEach(([q, k]) => { if (QS.get(q) != null) F[k].value = QS.get(q); });
  if (QS.get("me")) MANUAL = { method: QS.get("me"), madhab: QS.get("ma") || "hanafi" };
  function opts() {
    const [y, m, d] = F.day.value.split("-").map(Number), [h, mi] = F.hour.value.split(":").map(Number);
    return { start: localToUtc(y, m, d, h, mi), pace: +F.pace.value, stop: +F.stop.value, margin: +F.margin.value, where: F.where.value, method: F.method.value, madhab: F.madhab.value, useTime: !!(TR && TR.times && F.usetime.checked) };
  }
  function save() { const o = opts(); store.set("opts", { pace: o.pace, stop: o.stop, margin: o.margin, where: o.where, manual: !!MANUAL, method: MANUAL && MANUAL.method, madhab: MANUAL && MANUAL.madhab }); }
  // method and Asr: the runner's own choice, else the usual ones where the track starts
  function applyRegion() {
    const auto = $("#autonote"), btn = $("#autobtn");
    if (MANUAL) { F.method.value = MANUAL.method; F.madhab.value = MANUAL.madhab; auto.textContent = tr("manual"); btn.hidden = !TR; return; }
    const r = TR ? regionAt(TR.pts[0]) : REGIONS[0];
    F.method.value = r[2]; F.madhab.value = r[3]; btn.hidden = true;
    auto.textContent = TR ? tr("autoNote", { c: `${T.C[r[0]]} (${F.method.options[F.method.selectedIndex].text}, ${tr("asrL")} ${r[3] === "hanafi" ? tr("asrH") : tr("asrS")})` }).replace(/\(([^,]+), /, (m, x) => `(${x}${T.sep}`) : "";
  }
  const span = ms => ms < 36e5 ? T.min(Math.round(ms / 6e4)) : dur(ms);
  let raf = 0;
  const rerender = () => { if (!TR) return; cancelAnimationFrame(raf); raf = requestAnimationFrame(render); };
  F.pace.addEventListener("input", () => { $("#paceo").textContent = nb(F.pace.value); rerender(); });
  F.pace.addEventListener("change", save);
  [F.day, F.hour].forEach(e => e.addEventListener("change", rerender));
  F.usetime.addEventListener("change", () => { $("#pacewrap").hidden = F.usetime.checked; rerender(); });
  [F.stop, F.margin, F.where].forEach(e => e.addEventListener("change", () => { save(); rerender(); }));
  [F.method, F.madhab].forEach(e => e.addEventListener("change", () => { MANUAL = { method: F.method.value, madhab: F.madhab.value }; save(); applyRegion(); rerender(); }));
  $("#autobtn").addEventListener("click", () => { MANUAL = null; save(); applyRegion(); rerender(); });
  $("#langs").addEventListener("click", e => { const b = e.target.closest("[data-l]"); if (!b) return; LANG = b.dataset.l; store.set("lang", LANG); applyLang(); applyRegion(); renderFavs(); fillRaces(); if (TR) render(); });
  const pad = n => String(n).padStart(2, "0");
  function setStart(t) { const p = parts(+t); F.day.value = p.y + "-" + pad(p.m) + "-" + pad(p.d); F.hour.value = pad(p.h) + ":" + pad(p.mi); }

  // ---------- views: bottom tabs, and list / map inside Salât ----------
  let VIEW = "trace";
  function go(v) {
    VIEW = v;
    $$(".view").forEach(s => { s.hidden = s.dataset.view !== v; });
    $$("#tabs [data-go]").forEach(b => b.setAttribute("aria-selected", String(b.dataset.go === v)));
    document.body.classList.toggle("piste", v === "salat" && !!TR);   // with a track, its name is the heading
    if (v === "salat" && map && visible()) setTimeout(() => { map.invalidateSize(); fitOnce(); declutter(); relief(); }, 30);
    window.scrollTo(0, 0);
  }
  document.addEventListener("click", e => { const b = e.target.closest("[data-go]"); if (b) go(b.dataset.go); });
  let SUB = "list";
  const LARGE = matchMedia("(min-width: 1000px)"), visible = () => LARGE.matches || SUB === "map";   // the map is always there on a computer
  function sub(v, fit) {
    SUB = v; $("#res").dataset.sub = v;
    $("#s-list").setAttribute("aria-selected", String(v === "list")); $("#s-map").setAttribute("aria-selected", String(v === "map"));
    if (v === "map" && map) setTimeout(() => { map.invalidateSize(); if (fit !== false) fitAll(); declutter(); relief(); }, 30);
  }
  LARGE.addEventListener("change", () => { if (map && visible()) setTimeout(() => { map.invalidateSize(); fitAll(); declutter(); relief(); }, 30); });
  $("#s-list").addEventListener("click", () => sub("list"));
  $("#s-map").addEventListener("click", () => { choose(null); sub("map"); });

  // ---------- display ----------
  let map, layer, qrose, hl = null, LAST3D = null, LASTR = null; const BASE = {}; let IGN3D = true;
  const KAABA = `<g class="kaaba"><path d="M-9 -4 L0 -8 L9 -4 L9 7 L0 11 L-9 7 Z" fill="#1b1b1b"/><path d="M-9 -4 L0 -8 L9 -4 L0 0 Z" fill="#3a3a3a"/><path d="M-9 -1.2 L0 2.8 L9 -1.2 L9 .6 L0 4.6 L-9 .6 Z" fill="#d4af37"/><path d="M2 5.6 L5 4.3 L5 8.4 L2 9.7 Z" fill="#d4af37"/></g>`;
  const qsvg = deg => `<svg viewBox="-20 -20 40 40" aria-hidden="true"><circle r="19" fill="#f2f2f7"/><g transform="rotate(${deg})"><path d="M0 -18 L5 -10 L0 -12 L-5 -10 Z" fill="#00706b"/></g><g transform="scale(.8)">${KAABA}</g></svg>`;
  const poiName = q => (q[3] ? `<bdi>${esc(q[3])}</bdi>` + T.sep : "") + T.poi[q[2]];
  const DROP = c => `<svg viewBox="0 0 16 18" aria-hidden="true"><path d="M8 1C8 1 2 8 2 11.5a6 6 0 0 0 12 0C14 8 8 1 8 1z" fill="${c}"/></svg>`, DOME = `<svg viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="9" fill="#0d6b67"/><path d="M5 12.500h8V10a4 4 0 0 0-8 0z" fill="#fff"/></svg>`;
  const BLEU = "#1f78c8", SOURCE = "#5d8fb0", range = w => tr("win2", { a: hm(w[0]), b: hm(w[1]) });
  const fitAll = () => map && map.fitBounds(L.latLngBounds(TR.pts.map(p => [p[0], p[1]])), { paddingTopLeft: [74, 24], paddingBottomRight: [62, 30], animate: false });
  const fitOnce = () => { if (map && !map._fitted) { map._fitted = 1; fitAll(); } };
  function render() {
    const o = opts(), R = simulate(o), P = TR.pts; LASTR = R;
    $("#empty").hidden = true; $("#res").hidden = false;
    document.body.classList.toggle("piste", VIEW === "salat");
    $("#tname").textContent = TR.src.nom || TR.name;
    $("#tinfo").textContent = [TR.src.trk, tr("kmq", { km: k1(TR.total) }), tr("dplus", { m: nth(TR.dp) })].filter(Boolean).join(T.sep);
    const isFav = FAVS.some(f => f.key === favKey()); $("#fav").setAttribute("aria-pressed", String(isFav)); $("#fav").dataset.ta = isFav ? "favDel" : "favAdd"; $("#fav").setAttribute("aria-label", tr($("#fav").dataset.ta));
    // map
    if (!map) {
      map = L.map("map", { zoomControl: true, attributionControl: true, scrollWheelZoom: false, zoomSnap: .25 });
      map.attributionControl.setPrefix(false);
      BASE.ign = L.tileLayer("https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/png", { maxZoom: 18, attribution: "© IGN, © OpenStreetMap" });
      BASE.osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" });
      { const p = map.createPane("mer"); p.style.zIndex = 250; p.style.pointerEvents = "none"; }
      BASE.mer = L.polygon([[[-17, 51], [-17, 60], [-25, 60], [-25, 51]], [[-20.815, 55.09], [-20.815, 55.868], [-21.448, 55.868], [-21.448, 55.09]]], { pane: "mer", stroke: false, fillColor: "#aad5e9", fillOpacity: 1, interactive: false });
      map.on("zoomend moveend", () => setTimeout(declutter, 0));
      window.SALATMAP = map;
    }
    // base map: IGN in France and its overseas departments, OpenStreetMap elsewhere
    const want = ["re", "fr", "yt"].includes(regionAt(P[0])[0]) ? "ign" : "osm";
    if (regionAt(P[0])[0] === "re") BASE.mer.addTo(map); else BASE.mer.remove();
    if (BASE.cur !== want) { if (BASE.cur) BASE[BASE.cur].remove(); BASE[want].addTo(map).bringToBack(); BASE.cur = want; $(".mapw").classList.toggle("osm", want === "osm"); }
    IGN3D = want === "ign";   // 3D: IGN in France and its overseas departments, Sentinel-2 and AWS relief elsewhere
    if (layer) layer.remove(); if (hl) { hl.remove(); hl = null; }
    layer = L.layerGroup().addTo(map);
    const runs = []; { let rn = null; R.seg.filter(x => !x.stop).forEach(x => {
      if (!rn || x.key !== rn.key) { if (rn) rn.idx.push(x.i); rn = { key: x.key, idx: [x.i], t0: x.t }; runs.push(rn); } else rn.idx.push(x.i);
      rn.t1 = x.t; }); }
    runs.forEach(rn => { const w = rn.key ? openAt(P[rn.idx[0]], rn.t0, o) : null; rn.win = w && w.key === rn.key ? w.win : null; rn.pts = rn.idx.map(i => [P[i][0], P[i][1]]); });
    runs.forEach(rn => {
      if (rn.pts.length < 2) return;
      const v = { k0: k1(TR.km[rn.idx[0]]), t0: hm(rn.t0), k1: k1(TR.km[rn.idx.at(-1)]), t1: hm(rn.t1) };
      const pop = rn.key && rn.win ? `<b>${NAME(rn.key)}</b>${T.sep}${range(rn.win)}<br>${tr("youAre", v)}` : `<b>${tr("outside")}</b><br>${tr("fromTo", v)}`;
      L.polyline(rn.pts, { color: rn.key ? COL[rn.key] : "#9aa3a0", weight: rn.key ? 6 : 4, opacity: .95 }).addTo(layer);
      L.polyline(rn.pts, { color: "#000", weight: 24, opacity: 0 }).bindPopup(`<div dir="${document.documentElement.dir}">${pop}</div>`).addTo(layer);
      if (!rn.key || !rn.win) return;
      const at = rn.pts[Math.round((rn.pts.length - 1) / 2)];
      L.marker(at, { icon: L.divIcon({ className: "", html: `<span class="tl" dir="${document.documentElement.dir}" style="--c:${COL[rn.key]}">${NAME(rn.key)} <small>${hm(rn.win[0])} – ${hm(rn.win[1])}</small></span>`, iconSize: null }), interactive: false, keyboard: false, zIndexOffset: 320 }).addTo(layer);
    });
    const stops = R.stops.filter(s => !s.before);
    LAST3D = { name: esc(TR.src.nom || TR.name), pts: P, start: P[0], colors: COL, ign: IGN3D, loading: tr("load3d"), hint3d: tr("hint3d"), no3d: tr("no3d"), fail3d: tr("fail3d"),
      stops: stops.map(s => ({ lat: P[s.i][0], lng: P[s.i][1], key: s.key, letter: T.L[s.key], label: NAME(s.key) + " " + hm(s.t) })),
      legend: [...KEYS.filter(k => R.seg.some(x => x.key === k)).map(k => [k, NAME(k)]), [null, tr("outside")]], runs: runs.filter(r => r.pts.length > 1).map(r => ({ key: r.key, pts: r.pts })) };
    const icon = (html, sz) => L.divIcon({ className: "rp", html, iconSize: [sz, sz], iconAnchor: [sz / 2, sz / 2] });
    const shown = new Set();
    TR.near.forEach(nr => [nr.w, nr.m].forEach(x => { if (!x || shown.has(x.q)) return; shown.add(x.q); const q = x.q, m = q[2] === "m";
      L.marker([q[0], q[1]], { icon: icon(m ? `<svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="8" fill="#0d6b67" stroke="#fff" stroke-width="2"/><path d="M5 12h8v-2.5a4 4 0 0 0-8 0z" fill="#fff"/></svg>` : `<svg width="16" height="18" viewBox="0 0 16 18"><path d="M8 1C8 1 2 8 2 11.5a6 6 0 0 0 12 0C14 8 8 1 8 1z" fill="${q[2] === "s" ? "#7aa6c2" : "#1f78c8"}" stroke="#fff" stroke-width="1.5"/></svg>`, 28), title: (q[3] ? q[3] + T.sep : "") + T.poi[q[2]] }).bindPopup(poiName(q)).addTo(layer); }));
    stops.forEach(s => L.marker([P[s.i][0], P[s.i][1]], { icon: icon(`<div class="pin" style="background:${COL[s.key]}">${T.L[s.key]}</div>`, 28), zIndexOffset: 500, title: NAME(s.key) }).bindPopup(`<div dir="${document.documentElement.dir}"><b>${NAME(s.key)}</b><br>${tr("stopAt", { km: k1(TR.km[s.i]), t: hm(s.t) })}</div>`).addTo(layer));
    L.marker([P[0][0], P[0][1]], { icon: icon(`<div class="pin st"><svg viewBox="0 0 8 8"><path d="M1 0l7 4-7 4z"/></svg></div>`, 28), title: tr("startPin") }).bindPopup(tr("startPin")).addTo(layer);
    const qd = A.Qibla(new A.Coordinates(P[0][0], P[0][1]));
    if (!qrose) { qrose = L.control({ position: "topright" }); qrose.onAdd = () => L.DomUtil.create("div", "qrose"); qrose.addTo(map); }
    // the north mark sits outside the ring, so the arrow never covers it
    qrose.getContainer().innerHTML = `<svg viewBox="-36 -42 72 90" width="72" height="90" role="img" aria-label="${tr("qibla")} ${Math.round(qd)}°"><circle r="28" fill="#fff" stroke="#00706b" stroke-width="2"/><circle cy="-33" r="8" fill="#fff"/><text y="-29" text-anchor="middle" font-size="11" font-weight="800" fill="#14181a">${T.NESO[0]}</text><g transform="rotate(${qd.toFixed(1)})"><path d="M0 -25.500 L7 -12 L0 -15.500 L-7 -12 Z" fill="#00706b"/></g><g transform="scale(.8)">${KAABA}</g><rect x="-35" y="30" width="70" height="17" rx="8.5" fill="#00706b"/><text y="42.500"${LANG === "ar" ? ' direction="rtl"' : ""} text-anchor="middle" font-size="12" font-weight="700" fill="#fff">${tr("qibla")} ${Math.round(qd)}°</text></svg>`;
    relief();
    const keys = KEYS.filter(k => R.seg.some(s => s.key === k));
    $("#legend").innerHTML = keys.map(k => `<span><i style="--c:var(--${k})"></i>${NAME(k)}</span>`).join("") + (R.seg.some(s => !s.key) ? `<span><i style="--c:var(--creux)"></i>${tr("outside")}</span>` : "") + ([...shown].some(q => q[2] !== "m") ? `<span class="lieu">${DROP(BLEU)}${tr("water")}</span>` : "") + ([...shown].some(q => q[2] === "m") ? `<span class="lieu">${DOME}${tr("mosque")}</span>` : "");
    // cards, in order along the way
    const items = [...R.stops.map(s => ({ s, t: s.before ? 0 : s.t })), ...R.missed.map(m => ({ m, t: R.seg.find(x => x.i === m.i0).t }))].sort((a, b) => a.t - b.t);
    ITEMS = items;
    const tile = (big, small) => `<span class="prh">${big ? `<b>${big}</b>` : ""}<span${big ? "" : ' style="font:inherit;white-space:normal"'}>${small}</span></span>`;
    const day = ({ s, m }) => dayStr(m ? R.seg.find(x => x.i === m.i0).t : s.before ? o.start : s.t), many = new Set(items.map(day)).size > 1; let last = "";
    const title = it => { const d = day(it); if (!many || d === last) return ""; last = d; const [y, mo, j] = d.split("-").map(Number); return `<h3>${new Date(Date.UTC(y, mo - 1, j, 12)).toLocaleDateString(LOC(), { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" })}</h3>`; };
    $("#cards").innerHTML = items.map(({ s, m }, n) => title({ s, m }) + (() => {
      const k = (s || m).key, w = (s || m).win, c = `style="--c:var(--${k})"`;
      if (m) return `<div class="pr hc" ${c}><button type="button" class="prgo" data-n="${n}">${tile("", tr("sumOut"))}<span class="prx"><b>${NAME(k)}</b><span class="gris">${range(w)}</span><span class="fort">${tr("noRoom", { s: o.stop, m: o.margin })}</span></span></button></div>`;
      const qb = `<button type="button" class="qb" data-q="${s.q.toFixed(1)}">${qsvg(s.q)}${tr("compass")}</button>`;
      if (s.before) return `<div class="pr av" ${c}><div class="prgo">${tile("", tr("sumBefore"))}<span class="prx"><b>${NAME(k)}</b><span class="gris">${range(w)}</span><span class="fort">${tr("before")}</span></span></div>${qb}</div>`;
      return `<div class="pr" ${c}><button type="button" class="prgo" data-n="${n}">${tile(hm(s.t), tr("kmAt", { km: k1(TR.km[s.i]) }))}<span class="prx"><b>${NAME(k)}</b><span class="gris">${range(w)}</span>${places(s, 1).map(x => `<span class="lieu">${x}</span>`).join("")}</span></button>${qb}</div>`;
    })()).join("") || `<div class="box rien"><h2>${tr("noWin")}</h2><p>${tr("noWinDet")}</p></div>`;
    $("#touche").textContent = items.some(x => x.m || !x.s.before) ? tr("tapOne") : tr("sumNone"); $("#touche").hidden = !items.length;
    const ns = stops.length * o.stop * 6e4, rd = o.useTime ? P[P.length - 1][3] - P[0][3] : (TR.total + TR.dp / 100) / o.pace * 36e5;
    const other = dayStr(R.end) !== dayStr(o.start), jour = other ? new Date(R.end).toLocaleDateString(LOC(), { weekday: "long", timeZone: TZ }) : "";
    $("#arr").textContent = tr(ns ? "endRun" : "endNo", { d: span(rd), s: span(ns), end: tr(other ? "endDay" : "endAt", { j: jour, t: hm(R.end) }) });
    if (SEL != null && items[SEL]) panel(items[SEL]); else choose(null);
    $("#note").textContent = tr("noteM", { m: F.method.options[F.method.selectedIndex].text, a: o.madhab === "shafi" ? tr("asrS") : tr("asrH") }) + " " + (o.useTime ? tr("noteGpx") : tr("notePace", { p: nb(o.pace) })) + (POIS.length ? "" : " " + tr("notePoi"));
    if (visible()) setTimeout(() => { map.invalidateSize(); fitOnce(); declutter(); relief(); }, 30);
  }
  let ITEMS = [], SEL = null;
  // water and mosques of a stop: the closest ones on the way (one of each in the list, more of them under the map)
  function places(s, n) {
    const out = [], at = x => "", near = l => (l || []).slice().sort((a, b) => Math.abs(TR.km[a.k] - TR.km[s.i]) - Math.abs(TR.km[b.k] - TR.km[s.i])).slice(0, n).sort((a, b) => a.k - b.k);
    const drop = q => DROP(q[2] === "s" ? SOURCE : BLEU);
    if (n === 1) {
      if (s.water) out.push(drop(s.water.q) + tr(s.water.q[2] === "s" ? "springHere" : "waterHere")); else near(s.ws).forEach(x => out.push(drop(x.q) + tr(x.q[2] === "s" ? "springKm" : "waterKm", { km: k1(TR.km[x.k]) })));
      if (s.mosque) out.push(DOME + tr("mosqueAt", { d: Math.round(s.mosque.d) })); else near(s.ms).forEach(x => out.push(DOME + tr("mosqueKm", { km: k1(TR.km[x.k]) })));
      return out;
    }
    if (s.water) out.push(`${drop(s.water.q)}<span><b>${tr("waterHere")}</b>${T.col}${poiName(s.water.q)}${T.sep}${tr("atM", { d: Math.round(s.water.d) })}</span>`);
    else near(s.ws).forEach(x => out.push(`${drop(x.q)}<span>${poiName(x.q)} ${tr("atKm", { km: k1(TR.km[x.k]) })}</span>`));
    if (s.mosque) out.push(`${DOME}<span><b>${tr("mosqueAt", { d: Math.round(s.mosque.d) })}</b>${T.col}${poiName(s.mosque.q)}</span>`);
    else near(s.ms).forEach(x => out.push(`${DOME}<span>${poiName(x.q)} ${tr("atKm", { km: k1(TR.km[x.k]) })}</span>`));
    return out;
  }
  // under the map: everything about the chosen prayer
  function panel({ s, m }) {
    const P = TR.pts, b = $("#sel"), x = s || m, r = m || s.range; b.style.setProperty("--c", `var(--${x.key})`); b.hidden = false;
    b.innerHTML = m ? `<div><h2>${NAME(m.key)}</h2><p class="quand">${tr("noRoom", { s: F.stop.value, m: F.margin.value })}</p><p>${range(m.win)}. ${tr("noRoomDet", { a: k1(TR.km[m.i0]), b: k1(TR.km[m.i1]) })}</p></div>`
      : `<div><h2>${NAME(s.key)}</h2><p class="quand">${tr("stopAt", { km: k1(TR.km[s.i]), t: hm(s.t) })}</p><p>${range(s.win)}${T.sep}${tr("safe", { a: hm(s.safe[0]), b: hm(s.safe[1]) })}.</p><p>${P[s.i][2] != null ? tr("alt", { m: nth(P[s.i][2]) }) + " " : ""}${r ? tr("inWin", { a: k1(TR.km[r.i0]), b: k1(TR.km[r.i1]) }) : ""}</p>${places(s, 3).map(y => `<p class="lieu">${y}</p>`).join("")}
</div><button type="button" class="qb" data-q="${s.q.toFixed(1)}">${qsvg(s.q)}${tr("compass")}</button>
        <a class="btn2" href="https://www.qiblalocator.com/?lat=${P[s.i][0].toFixed(6)}&amp;lon=${P[s.i][1].toFixed(6)}&amp;zoom=18" target="_blank" rel="noopener">${tr("qLink")}</a>`;
  }
  function choose(n) { SEL = n; if (hl) { hl.remove(); hl = null; } if (n == null) { $("#sel").hidden = true; return; } panel(ITEMS[n]); }
  // the profile, drawn at the width of its box: one mark per stop, on up to three rows so that they never overlap
  function relief() {
    const box = $("#prof"), P = TR && TR.pts, R = LASTR; if (!P || !R) return;
    box.parentNode.classList.toggle("plat", !P.some(p => p[2] != null)); if (!P.some(p => p[2] != null)) { box.innerHTML = ""; return; }
    const W = Math.max(260, Math.round(box.clientWidth || $("#res").clientWidth - 24 || 330)), X = 48, segs = R.seg.filter(s => !s.stop), stops = R.stops.filter(s => !s.before), alts = P.map(p => p[2] || 0), mx = Math.max(...alts), mn = Math.min(0, ...alts);
    const x = k => X + k / TR.total * (W - X - 1), rows = [], place = stops.map(s => { const c = Math.min(W - 11, Math.max(X, x(TR.km[s.i]))); let r = 0; while (rows[r] && rows[r].some(v => Math.abs(v - c) < 23)) r++; (rows[r] || (rows[r] = [])).push(c); return [c, r]; });
    const top = rows.length ? rows.length * 24 + 4 : 6, H = top + 118, y = v => H - 20 - (v - mn) / ((mx - mn) || 1) * (H - 20 - top);
    const rtl = LANG === "ar", end = rtl ? "start" : "end", start = rtl ? "end" : "start", dir = rtl ? ' direction="rtl"' : "";
    let svg = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${tr("max", { m: nth(mx) })}">`, c0 = segs[0].key, poly = [];
    const area = () => { if (poly.length > 1) svg += `<path d="M${poly[0][0]},${H - 20} L${poly.map(p => p.join(",")).join(" L")} L${poly[poly.length - 1][0]},${H - 20} Z" fill="var(--${c0 || "creux"})"/>`; };
    segs.forEach(s => { const p = [x(TR.km[s.i]).toFixed(1), y(alts[s.i]).toFixed(1)]; if (s.key !== c0) { poly.push(p); area(); poly = [p]; c0 = s.key; } else poly.push(p); }); area();
    const pas = [50, 100, 200, 500, 1000, 2000].find(v => (mx - mn) / v <= 3.2) || 5000;
    for (let v = Math.ceil(mn / pas) * pas; v <= mx; v += pas) if (v > mn + pas * .3) svg += `<line x1="${X}" x2="${W}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}" stroke="currentColor" stroke-width="1" opacity=".16"/><text x="${X - 6}" y="${(y(v) + 4).toFixed(1)}"${dir} text-anchor="${end}">${tr("altN", { m: nth(v) })}</text>`;
    stops.forEach((s, n) => { const xx = x(TR.km[s.i]).toFixed(1), [c, r] = place[n], cy = 11 + r * 24; svg += `<line x1="${xx}" x2="${xx}" y1="${cy + 10}" y2="${H - 20}" stroke="currentColor" stroke-dasharray="2 3" opacity=".75"/><circle cx="${c}" cy="${cy}" r="10.5" fill="var(--${s.key})"/><text class="pl" x="${c}" y="${cy + 4.3}" text-anchor="middle">${T.L[s.key]}</text>`; });
    const step = TR.total > 120 ? 40 : TR.total > 60 ? 20 : TR.total > 25 ? 10 : TR.total > 12 ? 5 : 2;
    for (let k = 0; k <= TR.total + .01; k += step) if (k + step * .45 < TR.total || k + step > TR.total + .01) svg += `<text x="${Math.min(x(k), k ? W - 20 : W).toFixed(1)}" y="${H - 5}"${dir} text-anchor="${k === 0 ? start : "middle"}">${tr("kmq", { km: k })}</text>`;
    box.innerHTML = svg + "</svg>";
  }
  addEventListener("resize", () => { if (TR && VIEW === "salat" && visible()) relief(); });
  // labels on the map: a label that would cover a stop pin or another label is hidden
  function declutter() {
    const box = $("#map"); if (!box) return;
    const taken = [...box.querySelectorAll(".pin, .leaflet-bar, .qrose"), $("#bfs"), $("#bfx")].filter(e => e.offsetParent !== null || e.getClientRects().length).map(e => e.getBoundingClientRect());
    const hit = (a, b) => !(a.right < b.left - 2 || a.left > b.right + 2 || a.bottom < b.top - 2 || a.top > b.bottom + 2);
    box.querySelectorAll(".tl").forEach(e => { e.style.visibility = ""; const r = e.getBoundingClientRect(); if (taken.some(t => hit(r, t))) e.style.visibility = "hidden"; else taken.push(r); });
  }
  // tapping a prayer in the list shows its part of the track on the map
  function highlight(n) {
    const it = ITEMS[n]; if (!it) return; const r = it.m || it.s.range; if (!r) return;
    const pts = TR.pts.slice(r.i0, Math.max(r.i1, r.i0 + 1) + 1).map(p => [p[0], p[1]]), c = COL[(it.s || it.m).key];
    choose(n); sub("map", false);
    setTimeout(() => {
      if (hl) hl.remove();
      hl = L.layerGroup([L.polyline(pts, { color: "#fff", weight: 14, opacity: .95, interactive: false }), L.polyline(pts, { color: c, weight: 8, opacity: 1, className: "hlpulse", interactive: false })]).addTo(map);
      map._fitted = 1; map.fitBounds(L.latLngBounds(pts), { padding: [58, 40], maxZoom: 16, animate: false });
      if (!LARGE.matches) window.scrollTo({ top: $(".seg").getBoundingClientRect().top + scrollY - 8, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }, 60);
  }
  $("#res").addEventListener("click", e => {
    const b = e.target.closest("[data-q]"); if (b) return openCompass(+b.dataset.q);
    const c = e.target.closest("button.prgo"); if (c) highlight(+c.dataset.n);
  });

  // ---------- full-screen map, and from there the 3D view ----------
  function fullscreen(on) {
    const w = $(".mapw"); w.classList.toggle("fs", on); document.body.classList.toggle("fsmap", on);
    $("#bfs").hidden = on; $("#b3d").hidden = !on; $("#bfx").hidden = !on; $("#fsleg").hidden = !on;
    if (on) $("#fsleg").innerHTML = $("#legend").innerHTML;
    requestAnimationFrame(() => requestAnimationFrame(() => { map.invalidateSize({ pan: false }); fitAll(); declutter(); }));
  }
  $("#bfs").addEventListener("click", () => fullscreen(true));
  $("#bfx").addEventListener("click", () => fullscreen(false));
  document.addEventListener("keydown", e => { if (e.key === "Escape" && $(".mapw").classList.contains("fs") && !document.querySelector(".v3")) fullscreen(false); });
  $("#b3d").addEventListener("click", () => {
    if (!LAST3D) return;
    const run3 = () => window.SALAT3D.open(LAST3D);
    if (window.SALAT3D) return run3();
    const sc = document.createElement("script"); sc.src = "/salat/v3d.js?v=4"; sc.onload = run3; document.head.appendChild(sc);
  });

  // ---------- Qibla compass: the phone's heading turns the dial; the Kaaba is in the middle ----------
  let QIB = 0, onOri = null;
  const cmp = document.createElement("div"); cmp.className = "cmp"; cmp.hidden = true; cmp.setAttribute("role", "dialog");
  document.body.appendChild(cmp);
  function buildCompass() {
    cmp.setAttribute("aria-label", tr("qibla")); cmp.setAttribute("aria-modal", "true");
    cmp.innerHTML = `<button type="button" class="cmpx" aria-label="${tr("close")}"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button><p class="cmpt">${tr("qibla")}</p>
      <div class="dial" dir="ltr"><svg viewBox="-110 -110 220 220"><circle r="104" class="ring"/><g class="rose">${Array.from({ length: 36 }, (_, i) => `<line transform="rotate(${i * 10})" y1="-104" y2="${i % 9 ? -97 : -92}" class="tick"/>`).join("")}<g class="qa"><path d="M0 -66 L15 -40 L5 -43 L5 -26 L-5 -26 L-5 -43 L-15 -40 Z"/></g></g>${[0, 1, 2, 3].map(i => `<text text-anchor="middle" class="card">${T.NESO[i]}</text>`).join("")}<g transform="scale(2)">${KAABA}</g><path class="top" d="M0 -110 L9 -94 L-9 -94 Z"/></svg></div>
      <p class="cmpm" id="cmpm"></p><button type="button" class="btn" id="cmpgo">${tr("cGo")}</button>
      <p class="cmpn">${tr("cNote", { q: '<span id="cmpq"></span>' })}</p>`;
    cmp.querySelector(".cmpx").addEventListener("click", closeCompass);
    cmp.querySelector("#cmpgo").addEventListener("click", startCompass);
  }
  const letters = h => cmp.querySelectorAll(".dial .card").forEach((t, i) => { const g = (i * 90 - h) * rad; t.setAttribute("x", (80 * Math.sin(g)).toFixed(1)); t.setAttribute("y", (6 - 80 * Math.cos(g)).toFixed(1)); });
  function heading(h) {
    letters(h);
    cmp.querySelector(".rose").style.transform = `rotate(${-h}deg)`;
    const diff = ((QIB - h + 540) % 360) - 180, ok = Math.abs(diff) <= 5, msg = cmp.querySelector("#cmpm");
    cmp.classList.toggle("ok", ok);
    msg.textContent = ok ? tr("cOk") : diff > 0 ? tr("cRight", { n: Math.round(diff) }) : tr("cLeft", { n: Math.round(-diff) });
    if (ok && navigator.vibrate && !cmp.dataset.buzz) { navigator.vibrate(60); cmp.dataset.buzz = 1; } if (!ok) delete cmp.dataset.buzz;
  }
  function startCompass() {
    const msg = cmp.querySelector("#cmpm");
    const on = () => {
      onOri = e => { const h = e.webkitCompassHeading != null ? e.webkitCompassHeading : e.absolute && e.alpha != null ? 360 - e.alpha : null; if (h != null) heading(h); };
      window.addEventListener("deviceorientationabsolute", onOri); window.addEventListener("deviceorientation", onOri);
      cmp.querySelector("#cmpgo").hidden = true; msg.textContent = tr("cTurn");
    };
    const D = window.DeviceOrientationEvent;
    if (D && typeof D.requestPermission === "function") D.requestPermission().then(r => r === "granted" ? on() : (msg.textContent = tr("cDenied"))).catch(() => (msg.textContent = tr("cNo")));
    else if (D) on(); else msg.textContent = tr("cNo");
  }
  function openCompass(q) {
    buildCompass(); QIB = q; cmp.querySelector("#cmpq").textContent = Math.round(q); cmp.querySelector(".qa").setAttribute("transform", `rotate(${q})`);
    letters(0); cmp.classList.remove("ok"); cmp.hidden = false; cmp.querySelector("#cmpm").textContent = tr("cFlat"); FROM = document.activeElement; cmp.querySelector(".cmpx").focus();
    if (QS.get("heading") != null) { cmp.querySelector("#cmpgo").hidden = true; heading(+QS.get("heading")); }
  }
  let FROM = null;
  cmp.addEventListener("keydown", e => { if (e.key === "Escape") closeCompass(); });
  function closeCompass() { cmp.hidden = true; if (FROM && FROM.focus) FROM.focus({ preventScroll: true }); if (onOri) { window.removeEventListener("deviceorientationabsolute", onOri); window.removeEventListener("deviceorientation", onOri); onOri = null; } }

  // ---------- favourites: races, or a GPX kept on the phone ----------
  let FAVS = store.get("favs") || [];
  const favKey = () => TR ? (TR.src.course ? "c:" + TR.src.course + ":" + TR.src.t : "g:" + TR.name + ":" + TR.pts.length) : "";
  function slim(pts) {   // a kept GPX: at most about 2 500 points, rounded
    const step = Math.max(1, Math.ceil(pts.length / 2500));
    return pts.filter((p, i) => i % step === 0 || i === pts.length - 1).map(p => [+p[0].toFixed(5), +p[1].toFixed(5), p[2], p[3] || null]);
  }
  const trackOf = (id, i) => { const g = DATA && DATA.gpx[id]; return g && (g.tracks || [g])[i]; };
  function renderFavs() {
    $("#favs").hidden = !FAVS.length;
    $("#favlist").innerHTML = FAVS.map((f, i) => { const r = f.course && DATA && DATA.races.find(x => x.id === f.course), t = r && trackOf(f.course, f.t);
      const sub = [t && t.km ? tr("kmq", { km: court(t.km) }) : "", f.date ? new Date(f.date).toLocaleDateString(LOC(), { weekday: "short", day: "numeric", month: "long", timeZone: f.tz || TZ }) : ""].filter(Boolean).join(T.sep);
      return `<li><button type="button" class="favgo" data-i="${i}"><b><bdi>${esc(r ? r.nom : f.name)}</bdi></b>${sub ? `<small>${esc(sub)}</small>` : ""}</button><button type="button" class="favx" data-x="${i}" aria-label="${tr("remove")}"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7l10 10M17 7 7 17"/></svg></button></li>`; }).join("");
  }
  $("#favlist").addEventListener("click", e => {
    const x = e.target.closest("[data-x]"); if (x) { FAVS.splice(+x.dataset.x, 1); store.set("favs", FAVS); renderFavs(); if (TR) render(); return; }
    const b = e.target.closest("[data-i]"); if (!b) return; const f = FAVS[+b.dataset.i];
    if (f.course) pickCourse(f.course + "|" + f.t, true);
    else { loaded(f.name, tr("yourFile"), f.pts, null, f.start ? +f.start : null, { gpx: 1 }); go("salat"); }
  });
  $("#fav").addEventListener("click", () => {
    if (!TR) return; const k = favKey(), i = FAVS.findIndex(f => f.key === k);
    if (i >= 0) FAVS.splice(i, 1);
    else FAVS.unshift(TR.src.course ? { key: k, name: TR.name, course: TR.src.course, t: TR.src.t, date: opts().start, tz: TZ } : { key: k, name: TR.name, pts: slim(TR.pts), start: opts().start, date: opts().start, tz: TZ });
    if (!store.set("favs", FAVS)) { FAVS = FAVS.filter(f => f.course); store.set("favs", FAVS); }
    renderFavs(); render();
  });

  // ---------- share on WhatsApp: the prayers for this pace, and a link that keeps the settings ----------
  $("#share").addEventListener("click", () => {
    if (!LASTR) return; const o = opts(), R = LASTR;
    const date = new Date(o.start).toLocaleDateString(LOC(), { weekday: "long", day: "numeric", month: "long", timeZone: TZ });
    const lines = [tr("shTitle", { name: TR.name }), o.useTime ? tr("shLineGpx", { date, t: hm(o.start) }) : tr("shLine", { date, t: hm(o.start), p: String(o.pace).replace(".", T.dec) }), ""];
    const items = [...R.stops.map(s => ({ s, t: s.before ? 0 : s.t })), ...R.missed.map(m => ({ m, t: m.win[0] }))].sort((a, b) => a.t - b.t);
    if (!items.length) lines.push(tr("shNone"));
    items.forEach(({ s, m }) => lines.push("- " + (m ? tr("shOut", { p: NAME(m.key) }) : s.before ? tr("shBefore", { p: NAME(s.key) }) : tr("shStop", { p: NAME(s.key), km: k1(TR.km[s.i]), t: hm(s.t) }))));
    const u = new URL(location.origin + "/salat/");
    if (TR.src.course) {
      const q = { course: TR.src.course, t: TR.src.t, d: F.day.value, h: F.hour.value, p: o.pace, s: o.stop, m: o.margin, w: o.where, me: o.method, ma: o.madhab, lang: LANG };
      Object.entries(q).forEach(([k, v]) => u.searchParams.set(k, v));
    }
    lines.push("", tr("shLink", { u: u.toString() }));
    window.open("https://wa.me/?text=" + encodeURIComponent(lines.join("\n")), "_blank", "noopener");
  });

  // ---------- sources: a GPX file, a link, or a race of the calendar ----------
  function showErr(m) { const e = $("#err"); e.textContent = m || ""; e.hidden = !m; if (m) e.scrollIntoView({ block: "center" }); }
  function loaded(name, info, pts, km, start, src) {
    prepare(name, info, pts, km, src || {});
    applyRegion();
    $("#usetimewrap").hidden = !TR.times; $("#pacewrap").hidden = !!(TR.times && F.usetime.checked);
    const ds = QS.get("d"), hs = QS.get("h");
    if (src && src.course && ds && hs && src.fromUrl) { F.day.value = ds; F.hour.value = hs; }
    else { if (typeof start === "function") start = start(); setStart(start || (TR.times ? TR.pts[0][3] : (() => { const n = parts(Date.now()), w = new Date(Date.UTC(n.y, n.m - 1, n.d)).getUTCDay(), dd = (6 - w + 7) % 7 || 7; const g = new Date(Date.UTC(n.y, n.m - 1, n.d + dd)); return localToUtc(g.getUTCFullYear(), g.getUTCMonth() + 1, g.getUTCDate(), 6, 0); })())); }
    showErr(""); SEL = null; if (map) map._fitted = 0; sub("list"); render();
    fetchPois();
  }
  $("#gpxfile").addEventListener("change", e => {
    const f = e.target.files[0]; if (!f) return;
    f.text().then(txt => { const g = parseGPX(txt); CUR = ""; fillRaces(); history.replaceState(null, "", location.pathname); loaded(g.name || f.name.replace(/\.gpx$/i, ""), tr("yourFile"), g.pts, null, null, { gpx: 1 }); go("salat"); }).catch(err => showErr(err.message));
  });
  $("#urlf").addEventListener("submit", e => {
    e.preventDefault(); const u = $("#gpxurl").value.trim(); if (!/^https:\/\//i.test(u)) return showErr(tr("eUrl"));
    fetch(u).then(r => { if (!r.ok) throw 0; return r.text(); }).then(txt => { const g = parseGPX(txt); CUR = ""; fillRaces(); loaded(g.name || decodeURIComponent(u.split("/").pop().replace(/\.gpx.*$/i, "")), tr("yourFile"), g.pts, null, null, { gpx: 1, url: u }); go("salat"); })
      .catch(() => showErr(tr("eUrl")));
  });
  let DATA = null, RACES = [], CUR = "", ALL = false;
  const startOf = (r, t) => {   // the race day, and the start hour of the épreuve closest to this track
    const e = (r.epreuves || []).filter(e => e.h && e.km).sort((a, b) => Math.abs(a.km - t.km) - Math.abs(b.km - t.km))[0];
    const m = e && /(\d{1,2})\s*h\s*(\d{2})?/i.exec(e.h);
    const [y, mo, d] = ((e && e.date) || r.date).split("-").map(Number);
    return () => localToUtc(y, mo, d, m ? +m[1] : 6, m && m[2] ? +m[2] : 0);
  };
  function pickCourse(v, toSalat, fromUrl) {
    if (!v || !DATA) return;
    const [id, ix] = v.split("|"), r = DATA.races.find(x => x.id === id), g = DATA.gpx[id]; if (!r || !g) return showErr(tr("eRace"));
    CUR = v; fillRaces();
    const run1 = tracks => { const t = tracks[+ix] || tracks[0]; loaded(r.nom + (tracks.length > 1 ? ", " + t.nom : ""), tracks.length > 1 ? "" : r.commune || "", t.pts, t.km, startOf(r, t), { course: id, t: +ix, fromUrl, nom: r.nom, trk: tracks.length > 1 && !/^[\d.,]+ ?km$/i.test(t.nom) && !r.nom.startsWith(t.nom) && !t.nom.startsWith(r.nom) ? t.nom : "" }); if (toSalat) go("salat"); };
    if (g.pts) run1([{ nom: g.nom || "", km: g.km, pts: g.pts }]);
    else fetch("/" + g.file).then(x => x.json()).then(j => run1(j.tracks)).catch(() => showErr(tr("eRace")));
  }
  const court = km => nb(Math.round(km * 10) / 10);
  function fillRaces() {
    const show = ALL ? RACES : RACES.slice(0, 6); $("#courses").hidden = !RACES.length;
    $("#races").innerHTML = show.map(r => { const g = DATA.gpx[r.id], tracks = g.tracks || [g], d = new Date(r.date + "T12:00");
      const nom = `<strong><bdi>${esc(r.nom)}</bdi></strong>`, un = tracks.length === 1;
      return `<li class="lig${un ? " un" : ""}"><span class="jour"><b>${d.getDate()}</b>${d.toLocaleDateString(LOC(), { month: "short" })}</span>${un ? nom : `<div>${nom}`}<div class="puces">${tracks.map((t, i) => `<button type="button" data-c="${esc(r.id)}|${i}" aria-pressed="${CUR === r.id + "|" + i}" aria-label="${esc([r.nom, t.nom, tr("kmq", { km: court(t.km || 0) })].filter(Boolean).join(", "))}">${t.km ? tr("kmq", { km: court(t.km) }) : tr("open")}</button>`).join("")}</div>${un ? "" : "</div>"}</li>`; }).join("");
    const p = $("#plus"); p.hidden = ALL || RACES.length <= 6; p.textContent = tr("allRaces", { n: RACES.length });
  }
  $("#plus").addEventListener("click", () => { ALL = true; fillRaces(); });
  $("#races").addEventListener("click", e => { const b = e.target.closest("[data-c]"); if (!b) return; const [id, i] = b.dataset.c.split("|"); history.replaceState(null, "", "?course=" + encodeURIComponent(id) + "&t=" + i); pickCourse(b.dataset.c, true); });

  applyLang(); applyRegion(); renderFavs();
  Promise.all([
    fetch("/data.json").then(r => r.json()).catch(() => null),
    fetch("/salat/pois.json").then(r => r.ok ? r.json() : null).catch(() => null)
  ]).then(([d, p]) => {
    if (p && p.p) POIS = p.p;
    if (!d) return;
    DATA = d;
    const today = new Date().toISOString().slice(0, 10);
    RACES = d.races.filter(r => !r.hidden && d.gpx && d.gpx[r.id] && (r.fin || r.date) >= today).sort((a, b) => a.date.localeCompare(b.date));
    fillRaces(); renderFavs();
    const c = QS.get("course");
    if (c && RACES.some(r => r.id === c)) pickCourse(c + "|" + (QS.get("t") || 0), true, true);
  });
})();
