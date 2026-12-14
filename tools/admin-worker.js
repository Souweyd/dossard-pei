// Dossard Péi — service de la page admin (Cloudflare Worker, routes dossardpei.re/admin/api/*, dossardpei.re/api/form, dossardpei.re/api/push/*,
// dossardpei.re/tuiles/*, et pour Photos péi dossardpei.re/api/photos/* et dossardpei.re/photos-img/*).
//
// /api/form (public) : reçoit les formulaires du site (contact, clubs, avec logo déposé par un club) et les range dans l'espace MSG,
// lu seulement par l'admin. Effacés automatiquement au bout d'un an. Si ce service ne répond pas, le site
// envoie le message par e-mail comme avant.
//
// Accès : mot de passe choisi par le propriétaire (secret ADMIN_PASSWORD, 12 caractères minimum). Une fois
// entré, un cookie signé garde la session 30 jours sur l'appareil ; changer le mot de passe déconnecte tout le
// monde. 5 erreurs en 1 heure depuis un même appareil bloquent les essais pendant 1 heure.
// (Cloudflare Access reste accepté si ACCESS_TEAM et ACCESS_AUD sont renseignés.)
// Le service lit et écrit les fichiers de données du dépôt GitHub en un seul commit, et relaie les
// statistiques (compteur d'audience, Web Analytics). Aucune clé n'est dans ce fichier : elles sont
// des « secrets » du Worker, saisis par le propriétaire dans Cloudflare.
//
// Variables (Paramètres › Variables et secrets) :
//   REPO           Souweyd/dossard-pei            BRANCH        main
//   ADMIN_PASSWORD (secret) mot de passe de l'admin, 12 caractères minimum
//   GITHUB_TOKEN   (secret) clé GitHub limitée au dépôt, droit « Contents : lecture et écriture »
//   GC_SITE        dossardpei                     GC_TOKEN      (secret, facultatif) clé « lecture des statistiques »
//   CF_ACCOUNT     identifiant du compte          CF_ZONE       identifiant de la zone dossardpei.re
//   CF_SITE_TAG    identifiant du site Web Analytics
//   CF_API_TOKEN   (secret, facultatif) jeton « Analytics : lecture » (compte et zone)
//   MSG            espace de stockage KV (liaison « KV namespace ») pour les messages des formulaires
//   DB             base D1 (liaison « D1 database ») pour les notifications ; déclencheur cron « 20 * * * * »
//   PHOTOS         compartiment R2 « dossardpei-photos » (liaison « Compartiment R2 ») pour Photos péi
//   SALT           (secret) texte au hasard, pour compter les envois par appareil sans garder l'adresse IP

const WRITE = /^(data\.json|state\/overrides\.json|clubs\/clubs\.json|saison2027\.json|posters\/in\/[a-z0-9-]+\.(jpg|png))$/;
const READ = /^(data\.json|saison2027\.json|clubs\/clubs\.json|state\/[a-z0-9_-]+\.json)$/;
const GC_PATHS = /^stats\/(total|hits|toprefs|browsers|systems|sizes|locations|campaigns)(\/[\w%.+-]{1,120})?$/;   // + niveau de détail (une page, un navigateur, un pays…)
const MAX = 4_000_000;

// ---------- Tuiles de la vue 3D (photo, relief, noms IGN) gardées 30 jours par Cloudflare (03/12/2026) ----------
// /tuiles/photo/z/x/y.jpg · /tuiles/relief/z/x/y.bil · /tuiles/plan/z/x/y.pbf → Géoplateforme IGN (données ouvertes).
// Le serveur de l'IGN ne permet aucun cache (0,4 à 0,7 s par morceau) ; ici, chaque morceau est pris une fois chez l'IGN
// puis servi depuis le cache Cloudflare de Saint-Denis, et gardé 30 jours par le navigateur. Limité à La Réunion.
const T_ISLAND = [55.1, -21.5, 55.95, -20.75], T_TTL = 2592000, T_E = 20037508.342789244;
const T_SRC = {
  photo: { max: 19, type: "image/jpeg", url: (z, x, y) => `https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX=${z}&TILEROW=${y}&TILECOL=${x}&FORMAT=image/jpeg` },
  relief: { min: 8, max: 15, type: "application/octet-stream", url: (z, x, y) => { const s = 2 * T_E / 2 ** z;
    const bb = [-T_E + x * s, T_E - (y + 1) * s, -T_E + (x + 1) * s, T_E - y * s].map(v => v.toFixed(2)).join(",");
    return `https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&STYLES=&CRS=EPSG:3857&WIDTH=256&HEIGHT=256&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&BBOX=${bb}&FORMAT=${encodeURIComponent("image/x-bil;bits=32")}`; } },
  plan: { max: 18, type: "application/x-protobuf", url: (z, x, y) => `https://data.geopf.fr/tms/1.0.0/PLAN.IGN/${z}/${x}/${y}.pbf` } };
async function tuiles(req, url) {
  const m = url.pathname.match(/^\/tuiles\/(photo|relief|plan)\/(\d{1,2})\/(\d{1,7})\/(\d{1,7})\.(jpg|bil|pbf)$/);
  const cors = { "access-control-allow-origin": "*" };
  if (!m || req.method !== "GET") return new Response("introuvable", { status: 404, headers: cors });
  const [, k, z, x, y] = [m[1], m[1], +m[2], +m[3], +m[4]], src = T_SRC[k], n = 2 ** z;
  // la tuile doit toucher La Réunion (pas de relais ouvert vers le reste de la carte)
  const lon = v => v / n * 360 - 180, lat = v => Math.atan(Math.sinh(Math.PI * (1 - 2 * v / n))) * 180 / Math.PI;
  if (z > src.max || (src.min && z < src.min) || x >= n || y >= n || lon(x + 1) < T_ISLAND[0] || lon(x) > T_ISLAND[2] || lat(y) < T_ISLAND[1] || lat(y + 1) > T_ISLAND[3])
    return new Response("hors zone", { status: 404, headers: cors });
  let r;
  try { r = await fetch(src.url(z, x, y), { cf: { cacheEverything: true, cacheTtl: T_TTL, cacheTtlByStatus: { "200-299": T_TTL, "400-599": 0 } } }); }
  catch (e) { return new Response("IGN injoignable", { status: 502, headers: cors }); }
  if (!r.ok) return new Response(r.status === 404 ? "vide" : "IGN indisponible", { status: r.status === 404 ? 404 : 502, headers: { ...cors, "cache-control": "no-store" } });
  return new Response(r.body, { status: 200, headers: { ...cors, "content-type": r.headers.get("content-type") || src.type, "cache-control": `public, max-age=${T_TTL}, immutable`, "x-tuiles": r.headers.get("cf-cache-status") || "" } });
}

export default {
  async scheduled(event, env, ctx) { ctx.waitUntil(sendRun(env).catch(e => console.log("notifications", e))); },
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname.startsWith("/tuiles/")) return tuiles(req, url);
    if (url.pathname.startsWith("/api/photos/") || url.pathname.startsWith("/photos-img/")) return photosPublic(req, env, url, ctx);
    if (url.pathname === "/api/form") return form(req, env);
    if (url.pathname.startsWith("/api/push/")) return pushApi(req, env, url.pathname.slice(10));
    const path = url.pathname.replace(/^\/admin\/api\/?/, "");
    if (path === "login" && req.method === "POST") return login(req, env);
    if (path === "logout") return json({ ok: true }, 200, { "set-cookie": "dp_admin=; Path=/admin; Max-Age=0; HttpOnly; Secure; SameSite=Strict" });
    let who = await session(req, env).catch(() => null);
    if (!who) { try { who = await access(req, env); } catch (e) { who = null; } }
    if (!who) return json({ error: "connexion nécessaire", login: true }, 401);
    if (req.method === "POST" && req.headers.get("x-admin") !== "1") return json({ error: "requête refusée" }, 400);
    try {
      if (path === "me") return json({ email: who, gc: !!env.GC_TOKEN, cf: !!(env.CF_API_TOKEN && env.CF_ACCOUNT) });
      if (path === "files" && req.method === "GET") return json(await files(env, (url.searchParams.get("paths") || "").split(",")));
      if (path === "commit" && req.method === "POST") return await commit(env, await req.json());
      if (path === "history") return json(await history(env));
      if (path.startsWith("gc/")) return await gc(env, path.slice(3), url.searchParams);
      if (path === "cf" && req.method === "POST") return await cf(env, await req.json());
      if (path === "push" || path.startsWith("push/")) return await pushAdmin(req, env, path);
      if (path === "photos" || path.startsWith("photos/")) return await photosAdmin(req, env, path, url);
      if (path === "messages" && req.method === "GET") return json(await messages(env));
      if (path.startsWith("messages/") && path.endsWith("/logo")) return await msgLogo(env, decodeURIComponent(path.slice(9, -5)));
      if (path.startsWith("messages/")) return await message(env, req, decodeURIComponent(path.slice(9)));
      return json({ error: "inconnu" }, 404);
    } catch (e) {
      return json({ error: String(e && e.message || e).slice(0, 300) }, 500);
    }
  },
};

const json = (o, status = 200, extra = {}) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...extra } });

// ---------- mot de passe ----------
const DAYS30 = 30 * 86400;
const hex = buf => [...new Uint8Array(buf)].map(x => x.toString(16).padStart(2, "0")).join("");
const sha = async t => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)));
async function sign(env, text) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode("dp-admin:" + env.ADMIN_PASSWORD + ":" + (env.SALT || "")), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(text)));
}
async function session(req, env) {
  if (!env.ADMIN_PASSWORD || env.ADMIN_PASSWORD.length < 12) return null;
  const m = (req.headers.get("cookie") || "").match(/(?:^|;\s*)dp_admin=(\d+)\.([0-9a-f]{64})/);
  if (!m || +m[1] < Date.now() / 1000) return null;
  return (await sign(env, m[1])) === m[2] ? "admin" : null;
}
const FAILS = new Map();   // secours si l'espace KV n'est pas relié
async function login(req, env) {
  if (!env.ADMIN_PASSWORD || env.ADMIN_PASSWORD.length < 12) return json({ error: "Mot de passe non réglé dans Cloudflare (12 caractères minimum)." }, 503);
  const h = (await sha((env.SALT || "dp") + (req.headers.get("cf-connecting-ip") || ""))).slice(0, 16), k = `lg:${h}:${Math.floor(Date.now() / 3600e3)}`;
  const n = env.MSG ? +(await env.MSG.get(k)) || 0 : FAILS.get(k) || 0;
  if (n >= 5) return json({ error: "Trop d'essais. Réessaie dans une heure." }, 429);
  let b = {}; try { b = await req.json(); } catch { }
  const ok = (await sha(String(b.password || ""))) === (await sha(env.ADMIN_PASSWORD));
  if (!ok) {
    if (env.MSG) await env.MSG.put(k, String(n + 1), { expirationTtl: 3700 }); else FAILS.set(k, n + 1);
    await new Promise(r => setTimeout(r, 800));
    return json({ error: n + 1 >= 5 ? "Mot de passe incorrect. Trop d'essais : réessaie dans une heure." : `Mot de passe incorrect (${4 - n} essai${4 - n > 1 ? "s" : ""} restant${4 - n > 1 ? "s" : ""}).` }, 401);
  }
  const exp = String(Math.floor(Date.now() / 1000) + DAYS30);
  return json({ ok: true }, 200, { "set-cookie": `dp_admin=${exp}.${await sign(env, exp)}; Path=/admin; Max-Age=${DAYS30}; HttpOnly; Secure; SameSite=Strict` });
}

// ---------- Cloudflare Access ----------
let CERTS = null, CERTS_AT = 0;
const b64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), c => c.charCodeAt(0));
async function access(req, env) {
  const jwt = req.headers.get("cf-access-jwt-assertion");
  if (!jwt || !env.ACCESS_TEAM || !env.ACCESS_AUD) return null;
  const [h, p, s] = jwt.split(".");
  const head = JSON.parse(new TextDecoder().decode(b64u(h)));
  const body = JSON.parse(new TextDecoder().decode(b64u(p)));
  if (!CERTS || Date.now() - CERTS_AT > 3600e3 || !CERTS.find(k => k.kid === head.kid)) {
    CERTS = (await (await fetch(`https://${env.ACCESS_TEAM}/cdn-cgi/access/certs`)).json()).keys || [];
    CERTS_AT = Date.now();
  }
  const jwk = CERTS.find(k => k.kid === head.kid);
  if (!jwk) return null;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64u(s), new TextEncoder().encode(`${h}.${p}`));
  const aud = [].concat(body.aud || []);
  if (!ok || !aud.includes(env.ACCESS_AUD) || body.exp * 1000 < Date.now() || body.iss !== `https://${env.ACCESS_TEAM}`) return null;
  const allowed = (env.ADMIN_EMAILS || "").toLowerCase().split(",").map(x => x.trim()).filter(Boolean);
  const email = String(body.email || "").toLowerCase();
  return allowed.includes(email) ? email : null;
}

// ---------- GitHub ----------
async function gh(env, method, path, body) {
  const r = await fetch(`https://api.github.com/repos/${env.REPO}${path}`, {
    method,
    headers: { authorization: `Bearer ${env.GITHUB_TOKEN}`, accept: "application/vnd.github+json", "user-agent": "dossardpei-admin", "x-github-api-version": "2022-11-28", ...(body ? { "content-type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const t = await r.text();
  let j; try { j = t ? JSON.parse(t) : {}; } catch { j = { raw: t }; }
  if (!r.ok) { const e = new Error(`GitHub ${r.status} : ${j.message || ""}`); e.status = r.status; throw e; }
  return j;
}
const dec = b64 => new TextDecoder().decode(Uint8Array.from(atob(b64.replace(/\n/g, "")), c => c.charCodeAt(0)));
const enc = s => { const b = new TextEncoder().encode(s); let o = ""; for (let i = 0; i < b.length; i += 0x8000) o += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(o); };
const branch = env => env.BRANCH || "main";

async function head(env) {
  const ref = await gh(env, "GET", `/git/ref/heads/${branch(env)}`);
  const c = await gh(env, "GET", `/git/commits/${ref.object.sha}`);
  return { commit: ref.object.sha, tree: c.tree.sha };
}
async function shaAt(env, commit, path) {
  try { return (await gh(env, "GET", `/contents/${path}?ref=${commit}`)).sha; } catch (e) { if (e.status === 404) return null; throw e; }
}

async function files(env, paths) {
  const { commit } = await head(env);
  const out = {};
  for (const p of paths.filter(Boolean)) {
    if (!READ.test(p)) { out[p] = { error: "non autorisé" }; continue; }
    try {
      const c = await gh(env, "GET", `/contents/${p}?ref=${commit}`);
      const b64 = c.content || (await gh(env, "GET", `/git/blobs/${c.sha}`)).content;
      out[p] = { sha: c.sha, text: dec(b64) };
    } catch (e) { out[p] = { error: e.status === 404 ? "absent" : e.message }; }
  }
  return { commit, files: out };
}

// body: { message, base: {path: sha}, files: [{path, text} | {path, b64}] }
async function commit(env, body) {
  const list = body.files || [];
  if (!list.length || list.length > 6) return json({ error: "rien à enregistrer" }, 400);
  let size = 0;
  for (const f of list) {
    if (!WRITE.test(f.path)) return json({ error: `fichier non autorisé : ${f.path}` }, 400);
    if (f.text != null) { if (/\.json$/.test(f.path)) JSON.parse(f.text); size += f.text.length; }
    else if (f.b64) size += f.b64.length * 0.75; else return json({ error: "fichier vide" }, 400);
  }
  if (size > MAX) return json({ error: "fichiers trop lourds" }, 413);
  const msg = String(body.message || "Admin").replace(/\s+/g, " ").slice(0, 200);
  for (let i = 0; i < 3; i++) {
    const h = await head(env);
    for (const [p, sha] of Object.entries(body.base || {})) {
      if ((await shaAt(env, h.commit, p)) !== sha) return json({ conflict: p }, 409);   // le fichier a changé (synchro) : la page recharge et réapplique
    }
    const tree = [];
    for (const f of list) {
      const b = await gh(env, "POST", "/git/blobs", f.text != null ? { content: enc(f.text), encoding: "base64" } : { content: f.b64, encoding: "base64" });
      tree.push({ path: f.path, mode: "100644", type: "blob", sha: b.sha });
    }
    const t = await gh(env, "POST", "/git/trees", { base_tree: h.tree, tree });
    const c = await gh(env, "POST", "/git/commits", { message: `Admin : ${msg}`, tree: t.sha, parents: [h.commit], author: { name: "Dossard Pei", email: "noreply@dossardpei.re" } });
    try {
      await gh(env, "PATCH", `/git/refs/heads/${branch(env)}`, { sha: c.sha, force: false });
      return json({ ok: true, commit: c.sha });
    } catch (e) { if (e.status !== 422) throw e; }   // une autre mise à jour vient de passer : on recommence sur elle
  }
  return json({ conflict: "branche" }, 409);
}

async function history(env) {
  const l = await gh(env, "GET", `/commits?sha=${branch(env)}&per_page=40`);
  return l.map(c => ({ sha: c.sha, msg: c.commit.message.split("\n")[0], at: c.commit.author.date, url: c.html_url }));
}

// ---------- statistiques ----------
async function gc(env, p, q) {
  if (!env.GC_TOKEN) return json({ error: "compteur non relié" }, 404);
  if (!GC_PATHS.test(p)) return json({ error: "non autorisé" }, 400);
  const qs = new URLSearchParams();
  for (const k of ["start", "end", "limit", "offset"]) if (q.get(k)) qs.set(k, q.get(k));
  for (const k of ["include_paths", "exclude_paths"]) for (const v of q.getAll(k)) if (/^\d+(,\d+)*$/.test(v)) qs.append(k, v);   // « 1,2,3 » ou répété   // pagination : plusieurs valeurs
  const r = await fetch(`https://${env.GC_SITE || "dossardpei"}.goatcounter.com/api/v0/${p}?${qs}`, { headers: { authorization: `Bearer ${env.GC_TOKEN}`, "content-type": "application/json" } });
  return new Response(await r.text(), { status: r.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

async function cf(env, body) {
  if (!env.CF_API_TOKEN) return json({ error: "statistiques Cloudflare non reliées" }, 404);
  const query = String(body.query || "");
  if (!/^\s*query\b/.test(query)) return json({ error: "non autorisé" }, 400);
  const variables = { ...(body.variables || {}), account: env.CF_ACCOUNT, zone: env.CF_ZONE, site: env.CF_SITE_TAG };
  const r = await fetch("https://api.cloudflare.com/client/v4/graphql", { method: "POST", headers: { authorization: `Bearer ${env.CF_API_TOKEN}`, "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  return new Response(await r.text(), { status: r.status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

// ---------- formulaires du site ----------
const YEAR = 365 * 86400;
const TYPES = { contact: 1, "club-ajout": 1, "club-maj": 1, "club-correction": 1 };
const str = (v, n) => typeof v === "string" ? v.trim().slice(0, n) : "";
async function form(req, env) {
  const out = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  if (req.method !== "POST" || !env.MSG) return out({ ok: false }, 503);   // le site passe alors par l'e-mail
  const origin = req.headers.get("origin") || "";
  if (origin && !/^https:\/\/(www\.)?dossardpei\.re$/.test(origin)) return out({ ok: false }, 403);
  const raw = await req.text();
  if (raw.length > (raw.includes('"logo":"data:image/') ? 900000 : 12000)) return out({ ok: false, error: "trop long" }, 413);
  let b; try { b = JSON.parse(raw); } catch { return out({ ok: false }, 400); }
  if (b.botcheck) return out({ ok: true });   // piège à robots : on fait comme si
  const type = TYPES[b.type] ? b.type : "contact";
  const msg = { type, at: new Date().toISOString(), objet: str(b.objet, 120), sujet: str(b.sujet, 200), course: str(b.course, 200), club: str(b.club, 120), page: str(b.page, 300),
    message: str(b.message, 6000), nom: str(b.nom, 120), email: str(b.email, 200), champs: {}, etat: "nouveau" };
  for (const [k, v] of Object.entries(b.champs || {}).slice(0, 40)) if (typeof v === "string" && v.trim()) msg.champs[str(k, 60)] = str(v, 1000);
  if (msg.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(msg.email)) msg.email = "";
  // logo déposé par un club (formulaires clubs) : image PNG, JPEG ou WebP déjà réduite par la page, 650 ko au plus
  let logo = null;
  if (type !== "contact" && typeof b.logo === "string") {
    const lm = b.logo.match(/^data:(image\/(?:png|jpeg|webp));base64,([A-Za-z0-9+/]+=*)$/);
    if (lm && lm[2].length <= 880000) { logo = { mime: lm[1], b64: lm[2] }; msg.logo = lm[1]; }
  }
  if (!msg.message && !Object.keys(msg.champs).length) return out({ ok: false, error: "vide" }, 400);
  // au plus 6 envois par heure et par appareil (adresse IP hachée, jamais enregistrée en clair)
  const ip = req.headers.get("cf-connecting-ip") || "";
  const h = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode((env.SALT || "dp") + ip)))].slice(0, 8).map(x => x.toString(16).padStart(2, "0")).join("");
  const rk = `rl:${h}:${Math.floor(Date.now() / 3600e3)}`;
  const n = +(await env.MSG.get(rk)) || 0;
  if (n >= 6) return out({ ok: false, error: "trop d'envois" }, 429);
  await env.MSG.put(rk, String(n + 1), { expirationTtl: 3700 });
  const id = `m:${(9e15 - Date.now()).toString().padStart(16, "0")}:${crypto.randomUUID().slice(0, 6)}`;   // les plus récents d'abord
  if (logo) await env.MSG.put("f:" + id.slice(2), logo.b64, { expirationTtl: YEAR, metadata: { mime: logo.mime } });
  await env.MSG.put(id, JSON.stringify(msg), { expirationTtl: YEAR, metadata: meta(msg) });
  return out({ ok: true });
}
const meta = m => ({ type: m.type, at: m.at, etat: m.etat, ...(m.logo ? { l: 1 } : {}), t: (m.sujet || m.objet || "").slice(0, 80), c: (m.course || m.club || "").slice(0, 80), x: (m.message || "").slice(0, 160) });
async function messages(env) {
  if (!env.MSG) return { error: "espace des messages non relié", list: [] };
  const list = []; let cursor;
  do { const r = await env.MSG.list({ prefix: "m:", cursor, limit: 1000 }); for (const k of r.keys) list.push({ id: k.name, ...(k.metadata || {}), exp: k.expiration }); cursor = r.list_complete ? null : r.cursor; } while (cursor && list.length < 3000);
  return { list };
}
async function msgLogo(env, id) {
  if (!env.MSG || !/^m:\d{16}:[0-9a-f]{6}$/.test(id)) return json({ error: "inconnu" }, 404);
  const { value, metadata } = await env.MSG.getWithMetadata("f:" + id.slice(2));
  if (value == null) return json({ error: "logo introuvable" }, 404);
  const bin = Uint8Array.from(atob(value), c => c.charCodeAt(0));
  const ext = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp" }[metadata && metadata.mime] || "png";
  return new Response(bin, { headers: { "content-type": (metadata && metadata.mime) || "image/png", "cache-control": "private, max-age=3600", "content-disposition": `inline; filename="logo-club.${ext}"`, "x-content-type-options": "nosniff" } });
}
async function message(env, req, id) {
  if (!env.MSG || !/^m:\d{16}:[0-9a-f]{6}$/.test(id)) return json({ error: "inconnu" }, 404);
  const { value, metadata } = await env.MSG.getWithMetadata(id);
  if (value == null) return json({ error: "message introuvable" }, 404);
  const m = JSON.parse(value);
  if (req.method === "GET") return json({ id, ...m });
  if (req.method === "DELETE") { await env.MSG.delete(id); await env.MSG.delete("f:" + id.slice(2)); return json({ ok: true }); }
  if (req.method === "POST") {
    const b = await req.json();
    if (["nouveau", "traite"].includes(b.etat)) m.etat = b.etat;
    // garde l'échéance d'origine (un an après l'envoi)
    const left = Math.max(60, Math.round((Date.parse(m.at) + YEAR * 1000 - Date.now()) / 1000));
    await env.MSG.put(id, JSON.stringify(m), { expirationTtl: left, metadata: meta(m) });
    return json({ ok: true });
  }
  return json({ error: "requête refusée" }, 400);
}

// ---------- notifications (Web Push) ----------
// Base D1 (liaison DB) : abonnements, journal des envois, état. Les clés d'envoi (VAPID) sont créées par le service
// lui-même au premier usage et gardées dans la base : aucune clé à saisir.
// Tâche horaire (déclencheur cron « 20 * * * * ») : lit le journal des changements du site et envoie, à toute heure
// (plus de pause la nuit depuis le 10/12/2026) ; rappels et clôtures à 18 h. Plus de 3 nouveaux dossards d'un coup : une seule notification.
const SITE = "https://dossardpei.re";
const TZ = 4 * 3600e3;   // La Réunion, UTC+4, sans heure d'été
const PREFS = { nouveau: 1, ouverture: 1, places: 1, cloture: 1, changement: 1, annul: 1, rappel: 1 };
const PUSH_HOSTS = /^https:\/\/([a-z0-9.-]+\.)?(fcm\.googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com|push\.api\.chromium\.org)\//;
const enc64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const dec64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), c => c.charCodeAt(0));
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
const te = s => new TextEncoder().encode(s);
async function hmac(key, data) { const k = await crypto.subtle.importKey("raw", key, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return new Uint8Array(await crypto.subtle.sign("HMAC", k, data)); }

let DBREADY = false;
async function db(env) {
  if (!env.DB) throw new Error("base des notifications non reliée");
  if (!DBREADY) {
    await env.DB.batch([
      env.DB.prepare("CREATE TABLE IF NOT EXISTS subs (id TEXT PRIMARY KEY, endpoint TEXT NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL, favs TEXT NOT NULL DEFAULT '[]', prefs TEXT NOT NULL DEFAULT '{}', created TEXT, updated TEXT, day TEXT, sent INTEGER DEFAULT 0, fails INTEGER DEFAULT 0, admin INTEGER DEFAULT 0)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS sends (n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, kind TEXT, race TEXT, title TEXT, body TEXT, sent INTEGER, ok INTEGER, gone INTEGER)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT)"),
    ]);
    DBREADY = true;
  }
  return env.DB;
}
const getState = async (env, k) => { const r = await (await db(env)).prepare("SELECT v FROM state WHERE k = ?").bind(k).first(); return r ? JSON.parse(r.v) : null; };
const setState = async (env, k, v) => (await db(env)).prepare("INSERT INTO state (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v").bind(k, JSON.stringify(v)).run();

// clés VAPID (ES256), créées une fois
async function vapid(env) {
  let k = await getState(env, "vapid");
  if (!k) {
    const p = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]);
    k = { priv: await crypto.subtle.exportKey("jwk", p.privateKey), pub: enc64u(await crypto.subtle.exportKey("raw", p.publicKey)) };
    await setState(env, "vapid", k);
  }
  return k;
}
async function vapidHeader(env, endpoint) {
  const k = await vapid(env);
  const head = enc64u(te(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const body = enc64u(te(JSON.stringify({ aud: new URL(endpoint).origin, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: "mailto:contact@dossardpei.re" })));
  const key = await crypto.subtle.importKey("jwk", k.priv, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, key, te(`${head}.${body}`));
  return `vapid t=${head}.${body}.${enc64u(sig)}, k=${k.pub}`;
}
// chiffrement du message (RFC 8291, aes128gcm)
async function encrypt(p256dh, auth, text) {
  const ua = dec64u(p256dh), secret = dec64u(auth);
  const eph = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const asPub = new Uint8Array(await crypto.subtle.exportKey("raw", eph.publicKey));
  const uaKey = await crypto.subtle.importKey("raw", ua, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const shared = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: uaKey }, eph.privateKey, 256));
  const prkKey = await hmac(secret, shared);
  const ikm = await hmac(prkKey, cat(te("WebPush: info\0"), ua, asPub, new Uint8Array([1])));
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const prk = await hmac(salt, ikm);
  const cek = (await hmac(prk, cat(te("Content-Encoding: aes128gcm\0"), new Uint8Array([1])))).slice(0, 16);
  const nonce = (await hmac(prk, cat(te("Content-Encoding: nonce\0"), new Uint8Array([1])))).slice(0, 12);
  const k = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, k, cat(te(text), new Uint8Array([2]))));
  return cat(salt, new Uint8Array([0, 0, 16, 0]), new Uint8Array([65]), asPub, ct);   // en-tête : sel, taille d'enregistrement 4096, clé
}
// envoie un message à un abonnement ; "gone" = l'appareil n'existe plus (on supprime l'abonnement)
// iOS ajoute toujours « from Dossard Péi » sous le titre : le titre dit donc le type de notification (11/12/2026),
// et le texte commence par la course
function asApp(msg) {
  const t = String(msg.title || "").replace(/\s*🔔$/, ""), b = String(msg.body || "").replace(/ · /g, ", ");
  const low = x => x && !/^.[A-ZÀ-Ý]/.test(x) ? x.charAt(0).toLowerCase() + x.slice(1) : x;
  const out = (title, body) => ({ ...msg, title, body });
  switch (msg.kind) {
    case "nouveau": return msg.race ? out("Nouveau dossard", `${t.replace(/^Nouveau dossard : /, "")}, ${b}`) : out(t, b);
    case "ouverture": return /^Vague /.test(b) ? out("Vague d'inscription", `${t} : ${low(b)}`) : out("Inscriptions ouvertes", t + b.replace(/^Les inscriptions sont ouvertes/, ""));
    case "places": return out("Places libérées", `${t} : inscriptions rouvertes`);
    case "changement": return out("Changement", `${t.replace(/^Changement : /, "")}, ${low(b)}`);
    case "annul": return out("Course annulée", t);
    case "cloture": return out("Clôture demain", `${t} : dernier jour pour t'inscrire`);
    case "rappel": { const m = t.match(/^(\S+) : (.*)$/); return m ? out(`Rappel : ${m[1].toLowerCase()}`, `${m[2]}, ${low(b)}`) : out("Rappel", `${t}, ${low(b)}`); }
    default: return out(t || "Dossard Péi", b);
  }
}

async function pushOne(env, s, msg) {
  msg = asApp(msg);
  try {
    const r = await fetch(s.endpoint, {
      method: "POST",
      headers: { authorization: await vapidHeader(env, s.endpoint), "content-encoding": "aes128gcm", "content-type": "application/octet-stream", ttl: String(msg.ttl || 86400), urgency: msg.urgency || "normal", ...(msg.topic ? { topic: msg.topic } : {}) },
      body: await encrypt(s.p256dh, s.auth, JSON.stringify(msg)),
    });
    if (r.status === 404 || r.status === 410) return "gone";
    return r.ok ? "ok" : "fail:" + r.status;
  } catch (e) { return "fail"; }
}

// ----- abonnement depuis le site (public) -----
async function pushApi(req, env, path) {
  const out = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
  try {
    if (path === "key") return out({ key: (await vapid(env)).pub });
    if (req.method !== "POST") return out({ error: "requête refusée" }, 405);
    const origin = req.headers.get("origin") || "";
    if (origin && !/^https:\/\/(www\.)?dossardpei\.re$/.test(origin)) return out({ error: "refusé" }, 403);
    const raw = await req.text();
    if (raw.length > 20000) return out({ error: "trop long" }, 413);
    const b = JSON.parse(raw || "{}");
    const sub = b.subscription || {}, ep = String(sub.endpoint || b.endpoint || "");
    if (!PUSH_HOSTS.test(ep) || ep.length > 1000) return out({ error: "abonnement invalide" }, 400);
    const id = (await sha(ep)).slice(0, 32), D = await db(env), now = new Date().toISOString();
    if (path === "unsub") { await D.prepare("DELETE FROM subs WHERE id = ?").bind(id).run(); return out({ ok: true }); }
    if (path !== "sub") return out({ error: "inconnu" }, 404);
    const p256dh = String(sub.keys?.p256dh || ""), auth = String(sub.keys?.auth || "");
    if (!/^[\w-]{80,100}$/.test(p256dh) || !/^[\w-]{16,30}$/.test(auth)) return out({ error: "clés invalides" }, 400);
    let favs = [...new Set((Array.isArray(b.favs) ? b.favs : []).filter(x => typeof x === "string" && /^[a-z0-9-]{2,80}$/.test(x)))].slice(0, 300);
    const prefs = {}; for (const k in PREFS) prefs[k] = b.prefs && k in b.prefs ? (b.prefs[k] ? 1 : 0) : 1;
    if (b.old && PUSH_HOSTS.test(String(b.old))) {   // abonnement renouvelé par le navigateur : on reprend les favoris et réglages de l'ancien
      const oid = (await sha(String(b.old))).slice(0, 32), o = await D.prepare("SELECT favs, prefs FROM subs WHERE id = ?").bind(oid).first();
      if (o) { favs = JSON.parse(o.favs || "[]"); Object.assign(prefs, JSON.parse(o.prefs || "{}")); if (oid !== id) await D.prepare("DELETE FROM subs WHERE id = ?").bind(oid).run(); }
    }
    await D.prepare(`INSERT INTO subs (id, endpoint, p256dh, auth, favs, prefs, created, updated, fails) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
      ON CONFLICT(id) DO UPDATE SET endpoint = excluded.endpoint, p256dh = excluded.p256dh, auth = excluded.auth, favs = excluded.favs, prefs = excluded.prefs, updated = excluded.updated, fails = 0`)
      .bind(id, ep, p256dh, auth, JSON.stringify(favs), JSON.stringify(prefs), now, now).run();
    if (b.welcome) {   // première activation : petite notification de confirmation (elle prouve que tout marche)
      await pushOne(env, { endpoint: ep, p256dh, auth }, { title: "Notifications activées 🔔", body: favs.length ? `Tu seras prévenu pour tes ${favs.length} course${favs.length > 1 ? "s" : ""} favorite${favs.length > 1 ? "s" : ""}.` : "Tu seras prévenu des nouveaux dossards.", url: "/?ref=notif-bienvenue", tag: "bienvenue" });
    }
    return out({ ok: true });
  } catch (e) { return out({ error: String(e.message || e).slice(0, 200) }, 500); }
}

// ----- envoi : tâche horaire -----
const reu = (ms = Date.now()) => new Date(ms + TZ);   // date et heure de La Réunion (lire avec getUTC…)
const dayStr = d => d.toISOString().slice(0, 10);
const addDays = (d, n) => dayStr(new Date(Date.parse(d + "T12:00:00Z") + n * 864e5));
const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
const fdate = d => { const x = new Date(d + "T12:00:00Z"); return `${JOURS[x.getUTCDay()]} ${x.getUTCDate()} ${MOIS[x.getUTCMonth()]}`; };
const dist = r => [...new Set((r.epreuves || []).map(e => e.km).filter(Boolean))].sort((a, b) => a - b).map(k => String(k).replace(".", ",") + " km").slice(0, 5).join(", ");
const getJSON = async u => (await fetch(`${SITE}/${u}?c=${Date.now()}`, { headers: { "user-agent": "Mozilla/5.0 (compatible; DossardPei-notifications/1.0; +https://dossardpei.re)" } })).json();

async function sendRun(env, opts = {}) {
  const now = reu(), h = now.getUTCHours(), today = dayStr(now);
  const D = await db(env);
  const [journal, data] = [await getJSON("state/journal.json"), await getJSON("data.json")];
  const races = Object.fromEntries((data.races || []).map(r => [r.id, r]));
  // 1. événements du journal pas encore traités
  const key = e => `${e.at}|${e.t}|${e.id}|${e.a || ""}`;
  let seen = await getState(env, "seen");
  if (!seen) { await setState(env, "seen", journal.map(key)); return { init: journal.length }; }   // première fois : on ne rejoue pas le passé
  const S = new Set(seen), fresh = journal.filter(e => !S.has(key(e)));
  const msgs = [];   // { kind, race, fav: bool, title, body, url, ins }
  const slugs = await getJSON("state/slugs.json").catch(() => ({})) || {};   // adresse permanente de la course (S3, 10/12/2026)
  const url = (id, k) => `/course/${slugs[id] || id}/?ref=notif-${k}`;
  const lastSent = async (kind, race, hours) => !!(await D.prepare("SELECT 1 FROM sends WHERE kind = ? AND race = ? AND at > ? LIMIT 1").bind(kind, race, new Date(Date.now() - hours * 3600e3).toISOString()).first());
  const chg = {};
  for (const e of fresh) {
    const r = races[e.id];
    if (e.t === "ajout" && r && !r.hidden) msgs.push({ kind: "nouveau", race: e.id, fav: false, title: `Nouveau dossard : ${r.nom}`, body: `${fdate(r.date)} · ${r.commune}${dist(r) ? " · " + dist(r) : ""}`, url: url(e.id, "nouveau"), image: r.poster_lg ? `${SITE}/${r.poster_lg}` : undefined });
    else if (e.t === "ouverture" && r) msgs.push({ kind: "ouverture", race: e.id, fav: true, title: r.nom, body: `Les inscriptions sont ouvertes${dist(r) ? " · " + dist(r) : ""}`, url: url(e.id, "ouverture"), ins: r.inscription });
    else if (e.t === "réouvert" && r && !r.complet && !r.vagues && !(await lastSent("places", e.id, 12))) {   // inscriptions en vagues : annoncées à part (2 bis)
      // anti yo-yo : la course doit être encore ouverte maintenant, et au plus un message toutes les 12 h
      const age = Date.now() - Date.parse(e.at);
      if (age < 50 * 60e3) continue;   // trop récent : on revérifiera à la prochaine heure
      msgs.push({ kind: "places", race: e.id, fav: true, title: r.nom, body: "Des places se sont libérées : inscriptions rouvertes", url: url(e.id, "places"), ins: r.inscription });
    } else if (["date", "heure", "lieu", "distance", "dénivelé"].includes(e.t) && r) {
      const lib = { date: "Date", heure: "Heure", lieu: "Lieu", distance: "Distance", "dénivelé": "Dénivelé" }[e.t];
      const hh = x => String(x).replace(/^0/, "").replace("h", " h ").replace(/ h 00$/, " h").trim();
      const v = e.t === "date" ? `${fdate(e.de)} → ${fdate(e.a)}` : e.t === "heure" ? `${hh(e.de)} → ${hh(e.a)}` : `${e.de} → ${e.a}`;
      const part = e.nom.includes(" – ") ? e.nom.split(" – ").slice(1).join(" – ") + " : " : "";
      (chg[e.id] = chg[e.id] || []).push(`${lib} ${part}${v}`);
    }
    S.add(key(e));
  }
  for (const [id, l] of Object.entries(chg)) msgs.push({ kind: "changement", race: id, fav: true, title: `Changement : ${races[id].nom}`, body: l.slice(0, 3).join(" · "), url: url(id, "changement") });
  // 2. annulations (repérées dans les données : la course reste affichée avec le tampon)
  const ann = new Set((await getState(env, "annules")) || []);
  for (const r of data.races || []) if (r.annule && !ann.has(r.id)) { ann.add(r.id); if ((r.fin || r.date) >= today) msgs.push({ kind: "annul", race: r.id, fav: true, title: r.nom, body: "Course annulée par l'organisateur", url: url(r.id, "annul"), urgency: "high" }); }
  // 2 bis. inscriptions en plusieurs vagues (data.json « vagues », 09/12/2026) : la tâche de :20 prévient les favoris
  // dans l'heure qui précède chaque vague (vers 18 h 20 pour 19 h, 9 h 20 pour 10 h), une seule fois par vague
  const vs = new Set((await getState(env, "vagues")) || []), nowS = now.toISOString().slice(0, 16), in70 = reu(Date.now() + 70 * 60e3).toISOString().slice(0, 16);
  for (const r of data.races || []) {
    if (r.hidden || r.annule || r.annulee || r.clos || !Array.isArray(r.vagues)) continue;
    r.vagues.forEach((w, k) => {
      const id = `${r.id}|${w.at}`;
      if (vs.has(id) || !(w.at > nowS && w.at <= in70)) return;
      vs.add(id);
      const hh = `${+w.at.slice(11, 13)} h${w.at.slice(14, 16) === "00" ? "" : " " + w.at.slice(14, 16)}`;
      msgs.push({ kind: "ouverture", race: r.id, fav: true, title: r.nom, body: `Vague ${k + 1}/${r.vagues.length} à ${hh}${w.places ? `, ${w.places} places` : ""}`, url: url(r.id, "vague"), ins: r.inscription });
    });
  }
  await setState(env, "vagues", [...vs].slice(-200));
  // 3. à 18 h : clôture des inscriptions demain, et rappel 2 jours avant la course
  if (h === 18 || opts.evening) {
    const done = (await getState(env, "soir")) || "";
    if (done !== today) {
      const tom = addDays(today, 1), j2 = addDays(today, 2);
      let meteo = {}; try { meteo = (await getJSON("weather.json")).races || {}; } catch (e) { }
      for (const r of data.races || []) {
        if (r.hidden) continue;
        if (r.limite === tom && !r.complet) msgs.push({ kind: "cloture", race: r.id, fav: true, title: r.nom, body: "Clôture des inscriptions demain", url: url(r.id, "cloture"), ins: r.inscription });
        if (r.date === j2) {
          const hs = [...new Set((r.epreuves || []).map(e => e.h).filter(Boolean))].sort();
          const w = (meteo[r.id] || [])[0], wt = w && w.window ? ` · ${w.window.tmin === w.window.tmax ? w.window.tmin : w.window.tmin + "-" + w.window.tmax}°C${w.window.rain >= 1 ? ", pluie possible" : ""}` : "";
          msgs.push({ kind: "rappel", race: r.id, fav: true, title: `${JOURS[new Date(r.date + "T12:00:00Z").getUTCDay()].replace(/^./, c => c.toUpperCase())} : ${r.nom}`, body: `${hs.length ? (hs.length > 1 ? "Premier départ " : "Départ ") + hs[0].replace(/^0/, "").replace("h", " h ").replace(/ h 00$/, " h") + " · " : ""}${r.lieu || r.commune}${wt}`, url: url(r.id, "rappel") });
        }
      }
      await setState(env, "soir", today);
    }
  }
  // 4. distribution : chaque abonné reçoit ce qui le concerne
  const res = { messages: msgs.length, envois: 0, ok: 0, supprimes: 0 };
  if (msgs.length) {
    const subs = (await D.prepare("SELECT * FROM subs").all()).results || [];
    const tally = {};
    for (const s of subs) {
      const favs = new Set(JSON.parse(s.favs || "[]")), prefs = { ...PREFS, ...JSON.parse(s.prefs || "{}") };
      const ORD = { annul: 0, places: 1, ouverture: 2, cloture: 3, changement: 4, rappel: 5, nouveau: 6 };   // le plus important d'abord
      const mine = msgs.filter(m => prefs[m.kind] && (!m.fav || favs.has(m.race))).sort((a, b) => ORD[a.kind] - ORD[b.kind]);
      if (!mine.length) continue;
      const sentToday = s.day === today ? s.sent : 0;
      // pas de plafond ; seule sécurité : plus de 3 nouveaux dossards d'un coup partent en une seule notification
      const nv = mine.filter(m => m.kind === "nouveau");
      const list = nv.length <= 3 ? mine : [...mine.filter(m => m.kind !== "nouveau"), { kind: "nouveau", race: "", title: `${nv.length} nouveaux dossards`, body: nv.map(m => m.title.replace(/^Nouveau dossard : /, "")).slice(0, 4).join(", ") + (nv.length > 4 ? "…" : ""), url: "/?ref=notif-nouveau" }];
      let n = 0, gone = false;
      for (const m of list) {
        const st = await pushOne(env, s, { kind: m.kind, title: m.title, body: m.body, url: m.url, ins: m.ins, image: m.image, tag: m.race ? `${m.kind}-${m.race}` : m.kind, topic: m.race ? (m.kind + m.race).replace(/[^\w-]/g, "").slice(-32) : undefined, urgency: m.urgency });
        const t = tally[m.kind + "|" + m.race] = tally[m.kind + "|" + m.race] || { m, sent: 0, ok: 0, gone: 0 };
        t.sent++; res.envois++;
        if (st === "ok") { t.ok++; res.ok++; n++; } else if (st === "gone") { t.gone++; gone = true; break; }
      }
      if (gone) { await D.prepare("DELETE FROM subs WHERE id = ?").bind(s.id).run(); res.supprimes++; }
      else await D.prepare("UPDATE subs SET day = ?, sent = ?, fails = CASE WHEN ? = 0 THEN fails + 1 ELSE 0 END WHERE id = ?").bind(today, sentToday + n, n, s.id).run();
    }
    const at = new Date().toISOString();
    for (const t of Object.values(tally)) await D.prepare("INSERT INTO sends (at, kind, race, title, body, sent, ok, gone) VALUES (?, ?, ?, ?, ?, ?, ?, ?)").bind(at, t.m.kind, t.m.race, t.m.title, t.m.body, t.sent, t.ok, t.gone).run();
    for (const m of msgs) if (!Object.keys(tally).includes(m.kind + "|" + m.race)) await D.prepare("INSERT INTO sends (at, kind, race, title, body, sent, ok, gone) VALUES (?, ?, ?, ?, ?, 0, 0, 0)").bind(at, m.kind, m.race, m.title, m.body).run();
  }
  // mémoire : 60 jours de journal suffisent ; on ne garde que les clés encore présentes
  const keys = new Set(journal.map(key));
  await setState(env, "seen", [...S].filter(k => keys.has(k)));
  await setState(env, "annules", [...ann].filter(id => races[id]));
  await D.prepare("DELETE FROM subs WHERE fails > 30").run();
  await D.prepare("DELETE FROM sends WHERE at < ?").bind(new Date(Date.now() - 180 * 864e5).toISOString()).run();
  return res;
}

// ----- admin -----
async function pushAdmin(req, env, path) {
  const D = await db(env);
  if (path === "push" && req.method === "GET") {
    const subs = (await D.prepare("SELECT favs, prefs, created, updated, day, sent, admin FROM subs").all()).results || [];
    const by = {}; for (const k in PREFS) by[k] = 0;
    const favCount = {};
    for (const s of subs) { const p = { ...PREFS, ...JSON.parse(s.prefs || "{}") }; for (const k in PREFS) if (p[k]) by[k]++; for (const f of JSON.parse(s.favs || "[]")) favCount[f] = (favCount[f] || 0) + 1; }
    const sends = (await D.prepare("SELECT * FROM sends ORDER BY n DESC LIMIT 60").all()).results || [];
    const week = new Date(Date.now() - 7 * 864e5).toISOString();
    return json({ abonnes: subs.length, nouveaux7j: subs.filter(s => (s.created || "") >= week).length, actifs7j: subs.filter(s => (s.updated || "") >= week).length, prefs: by, favoris: Object.entries(favCount).sort((a, b) => b[1] - a[1]).slice(0, 15), envois: sends, cle: (await vapid(env)).pub });
  }
  if (path === "push/test" && req.method === "POST") {
    const b = await req.json(), id = (await sha(String(b.endpoint || ""))).slice(0, 32);
    const s = await D.prepare("SELECT * FROM subs WHERE id = ?").bind(id).first();
    if (!s) return json({ error: "Cet appareil n'est pas abonné : active d'abord les notifications ici." }, 404);
    await D.prepare("UPDATE subs SET admin = 1 WHERE id = ?").bind(id).run();
    const st = await pushOne(env, s, { title: "Test Dossard Péi 🔔", body: "Si tu lis ceci, les notifications marchent sur cet appareil.", url: "/admin/", tag: "test" });
    return json({ ok: st === "ok", statut: st });
  }
  if (path === "push/run" && req.method === "POST") { const b = await req.json().catch(() => ({})); return json(await sendRun(env, { force: true, evening: !!b.soir })); }
  return json({ error: "inconnu" }, 404);
}

// ---------- Photos péi (13/12/2026) ----------
// Liaisons : PHOTOS (compartiment R2 « dossardpei-photos », Union européenne, accès public fermé) et DB (base D1, tables ph_*).
// Routes à ajouter au Worker : dossardpei.re/api/photos/*  et  dossardpei.re/photos-img/*
// Public :
//   GET  /api/photos/accueil                 courses avec photos en ligne + photographes
//   GET  /api/photos/course/<id>             photos en ligne d'une course
//   GET  /api/photos/invite?i=<code>         vérifie un lien d'invitation
//   POST /api/photos/depot                   {who, course, cle?} -> {serie, jeton, statut, cle}
//   POST /api/photos/depot/<serie>           FormData {jeton, meta, big, thumb} : une photo
//   POST /api/photos/depot/<serie>/fin       {jeton}
//   POST /api/photos/signal                  {k:"moi", photo, dos} | {k:"retirer", photo, raison, enfant, mail}
//   GET  /photos-img/<id>.jpg | <id>_s.jpg   seulement si la photo est en ligne
// Admin (session de l'admin) : /admin/api/photos/... (voir photosAdmin) ; /admin/api/photos/img/<id>[_s] sert toute photo.
// Un photographe « de confiance » n'est reconnu qu'avec sa clé (gardée sur son appareil) ou son lien d'invitation, jamais par son seul mail.
const PH_MAX = 300, PH_BIG = 4_000_000, PH_SMALL = 400_000;
const PH_ORIGIN = /^https:\/\/(www\.)?dossardpei\.re$/;
let PHREADY = false;
async function phdb(env) {
  if (!env.DB) throw new Error("base D1 non reliée");
  if (!PHREADY) {
    await env.DB.batch([
      env.DB.prepare("CREATE TABLE IF NOT EXISTS ph_courses (id TEXT PRIMARY KEY, nom TEXT, date TEXT, commune TEXT)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS ph_photographes (id TEXT PRIMARY KEY, prenom TEXT, nom TEXT, mail TEXT, ig TEXT, fb TEXT, site TEXT, st TEXT, cle TEXT, inv_code TEXT, inv_exp TEXT, created TEXT)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS ph_series (id TEXT PRIMARY KEY, ph TEXT, course TEXT, at TEXT, statut TEXT, n INTEGER DEFAULT 0, jeton TEXT, direct INTEGER)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS ph_photos (id TEXT PRIMARY KEY, course TEXT, ph TEXT, serie TEXT, t TEXT, dos TEXT, w INTEGER, h INTEGER, etat TEXT, exif TEXT, nom_fichier TEXT, at TEXT)"),
      env.DB.prepare("CREATE INDEX IF NOT EXISTS ph_photos_course ON ph_photos (course, etat)"),
      env.DB.prepare("CREATE TABLE IF NOT EXISTS ph_sig (id TEXT PRIMARY KEY, k TEXT, photo TEXT, course TEXT, at TEXT, etat TEXT, raison TEXT, mail TEXT, enfant INTEGER, dos INTEGER, action TEXT)"),
    ]);
    PHREADY = true;
  }
  return env.DB;
}
const phid = n => [...crypto.getRandomValues(new Uint8Array(n))].map(x => x.toString(16).padStart(2, "0")).join("");
const phnom = p => p ? `${p.prenom || ""} ${p.nom || ""}`.trim() : "";
const phpub = p => p && { id: p.id, nom: phnom(p), ig: p.ig || "", fb: p.fb || "", site: p.site || "" };
const phimg = (id, big, admin) => (admin ? "/admin/api/photos/img/" : "/photos-img/") + id + (big ? "" : "_s") + ".jpg";
const phview = (p, admin) => ({ id: p.id, t: p.t || "", dos: JSON.parse(p.dos || "[]"), ph: p.ph, course: p.course, w: p.w, h: p.h, etat: p.etat, thumb: phimg(p.id, false, admin), src: phimg(p.id, true, admin) });
const phout = (o, status = 200, cache) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": cache || "no-store" } });
const phurl = u => { u = str(u, 200); if (!u) return ""; if (/^@?[\w.]+$/.test(u) && !u.includes(".")) return u.startsWith("@") ? u : "@" + u; if (!/^https?:\/\//.test(u)) u = "https://" + u; return /^https?:\/\/[^\s"<>]+$/.test(u) ? u : ""; };

// courses passées connues du site (state/terminees.json du dépôt), gardées 15 min
let PH_T = null, PH_T_AT = 0;
async function phTerminees(env) {
  if (!PH_T || Date.now() - PH_T_AT > 900e3) {
    const f = (await files(env, ["state/terminees.json"])).files["state/terminees.json"];
    if (f && f.text) { PH_T = JSON.parse(f.text); PH_T_AT = Date.now(); }
  }
  return PH_T || {};
}
// limite par appareil (adresse IP hachée) et par heure, dans l'espace MSG
async function phLimit(req, env, kind, max) {
  if (!env.MSG) return true;
  const h = (await sha((env.SALT || "dp") + (req.headers.get("cf-connecting-ip") || ""))).slice(0, 16), k = `rp:${kind}:${h}:${Math.floor(Date.now() / 3600e3)}`;
  const n = +(await env.MSG.get(k)) || 0; if (n >= max) return false;
  await env.MSG.put(k, String(n + 1), { expirationTtl: 3700 }); return true;
}
// notification à l'admin (appareils marqués « admin » dans les notifications)
async function phNotifyAdmin(env, title, body, url) {
  try {
    const subs = (await (await db(env)).prepare("SELECT * FROM subs WHERE admin = 1").all()).results || [];
    await Promise.all(subs.map(s => pushOne(env, s, { title, body, url: url || "/admin/#photos", tag: "photos" })));
  } catch (e) { console.log("photos notif", e); }
}

async function photosPublic(req, env, url, ctx) {
  if (!env.PHOTOS) return phout({ error: "stockage des photos non relié" }, 503);
  const D = await phdb(env), p = url.pathname;
  if (p.startsWith("/photos-img/")) {
    const m = p.match(/^\/photos-img\/([0-9a-f]{24})(_s)?\.jpg$/); if (!m || req.method !== "GET") return new Response("introuvable", { status: 404 });
    const r = await D.prepare("SELECT etat FROM ph_photos WHERE id = ?").bind(m[1]).first();
    if (!r || r.etat !== "en_ligne") return new Response("introuvable", { status: 404, headers: { "cache-control": "no-store" } });
    return phServe(env, m[1] + (m[2] || ""), "public, max-age=3600");
  }
  const origin = req.headers.get("origin") || "";
  if (req.method === "POST" && origin && !PH_ORIGIN.test(origin)) return phout({ error: "refusé" }, 403);
  const path = p.replace(/^\/api\/photos\/?/, "");
  try {
    if (path === "accueil" && req.method === "GET") {
      const cs = (await D.prepare("SELECT c.id, c.nom, c.date, c.commune, COUNT(*) n, COUNT(DISTINCT p.ph) np FROM ph_photos p JOIN ph_courses c ON c.id = p.course WHERE p.etat = 'en_ligne' GROUP BY c.id ORDER BY c.date DESC").all()).results || [];
      const courses = [];
      for (const c of cs) {
        const L = (await D.prepare("SELECT id FROM ph_photos WHERE course = ? AND etat = 'en_ligne' ORDER BY t DESC LIMIT 4").bind(c.id).all()).results || [];
        courses.push({ ...c, poster: `/posters/${c.id}.webp`, cover: L[0] ? phimg(L[0].id) : "", minis: L.slice(0, 3).map(x => phimg(x.id)) });
      }
      const phs = (await D.prepare("SELECT f.*, COUNT(*) n, COUNT(DISTINCT p.course) courses FROM ph_photos p JOIN ph_photographes f ON f.id = p.ph WHERE p.etat = 'en_ligne' GROUP BY f.id ORDER BY n DESC").all()).results || [];
      return phout({ courses, photographes: phs.map(f => ({ ...phpub(f), n: f.n, courses: f.courses })) }, 200, "no-store");
    }
    if (path.startsWith("course/") && req.method === "GET") {
      const id = path.slice(7); if (!/^[a-z0-9-]{1,80}$/.test(id)) return phout({ error: "inconnu" }, 404);
      const L = (await D.prepare("SELECT * FROM ph_photos WHERE course = ? AND etat = 'en_ligne' ORDER BY t, at").bind(id).all()).results || [];
      const ids = [...new Set(L.map(x => x.ph))];
      const phs = ids.length ? ((await D.prepare(`SELECT * FROM ph_photographes WHERE id IN (${ids.map(() => "?").join(",")})`).bind(...ids).all()).results || []) : [];
      return phout({ id, photographes: ids.map(i => phpub(phs.find(f => f.id === i))).filter(Boolean), photos: L.map(x => phview(x)) }, 200, "no-store");
    }
    if (path === "invite" && req.method === "GET") {
      const f = await D.prepare("SELECT * FROM ph_photographes WHERE inv_code = ?").bind(String(url.searchParams.get("i") || "")).first();
      if (!f) return phout({ erreur: "inconnu" });
      if (f.st === "invitation" && f.inv_exp < new Date().toISOString()) return phout({ erreur: "expire" });
      return phout({ prenom: f.prenom, nom: f.nom });
    }
    if (path === "depot" && req.method === "POST") {
      if (!(await phLimit(req, env, "depot", 12))) return phout({ error: "trop d'envois, réessaie dans une heure" }, 429);
      const b = await req.json(), w = b.who || {};
      const T = await phTerminees(env), c = T[str(b.course, 80)];
      if (!c) return phout({ error: "course inconnue" }, 400);
      const who = { prenom: str(w.prenom, 60), nom: str(w.nom, 60), mail: str(w.mail, 200).toLowerCase(), ig: phurl(w.ig), fb: phurl(w.fb), site: phurl(w.site) };
      if (!who.prenom || !who.nom || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(who.mail)) return phout({ error: "informations incomplètes" }, 400);
      let f = null;
      const inv = str(w.inv, 40), cle = str(b.cle, 64);
      if (inv) f = await D.prepare("SELECT * FROM ph_photographes WHERE inv_code = ? AND (st != 'invitation' OR inv_exp > ?)").bind(inv, new Date().toISOString()).first();
      if (!f && cle) f = await D.prepare("SELECT * FROM ph_photographes WHERE cle = ?").bind(cle).first();
      let known = !!f;   // reconnu par sa clé ou son invitation
      if (!f) f = await D.prepare("SELECT * FROM ph_photographes WHERE mail = ? ORDER BY created LIMIT 1").bind(who.mail).first();
      if (f && f.st === "bloque") return phout({ statut: "refuse" });
      const now = new Date().toISOString();
      if (!f) { f = { id: phid(8), st: "nouveau", cle: phid(24), created: now }; await D.prepare("INSERT INTO ph_photographes (id, st, cle, created) VALUES (?, ?, ?, ?)").bind(f.id, f.st, f.cle, now).run(); known = true; }
      if (!f.cle) { f.cle = phid(24); }
      if (f.st === "invitation" && known) f.st = "invite";
      if (known) await D.prepare("UPDATE ph_photographes SET prenom = ?, nom = ?, mail = ?, ig = ?, fb = ?, site = ?, st = ?, cle = ? WHERE id = ?").bind(who.prenom, who.nom, who.mail, who.ig, who.fb, who.site, f.st, f.cle, f.id).run();
      const direct = known && (f.st === "confiance" || f.st === "invite");
      const serie = { id: phid(8), jeton: phid(16) };
      await D.batch([
        D.prepare("INSERT INTO ph_courses (id, nom, date, commune) VALUES (?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET nom = excluded.nom, date = excluded.date, commune = excluded.commune").bind(b.course, c.nom, c.date, c.commune),
        D.prepare("INSERT INTO ph_series (id, ph, course, at, statut, n, jeton, direct) VALUES (?, ?, ?, ?, 'envoi', 0, ?, ?)").bind(serie.id, f.id, b.course, now, serie.jeton, direct ? 1 : 0),
      ]);
      return phout({ serie: serie.id, jeton: serie.jeton, statut: direct ? "publiee" : "attente", cle: known ? f.cle : "" });
    }
    let m = path.match(/^depot\/([0-9a-f]{16})(\/fin)?$/);
    if (m && req.method === "POST") {
      const s = await D.prepare("SELECT * FROM ph_series WHERE id = ?").bind(m[1]).first();
      if (!s || s.statut !== "envoi" || Date.now() - Date.parse(s.at) > 6 * 3600e3) return phout({ error: "envoi terminé ou expiré" }, 410);
      if (m[2]) {
        const b = await req.json(); if (b.jeton !== s.jeton) return phout({ error: "refusé" }, 403);
        if (!s.n) { await D.prepare("DELETE FROM ph_series WHERE id = ?").bind(s.id).run(); return phout({ statut: "vide", n: 0 }); }
        const st = s.direct ? "publiee" : "attente";
        await D.prepare("UPDATE ph_series SET statut = ?, jeton = NULL WHERE id = ?").bind(st, s.id).run();
        const f = await D.prepare("SELECT * FROM ph_photographes WHERE id = ?").bind(s.ph).first(), c = await D.prepare("SELECT nom FROM ph_courses WHERE id = ?").bind(s.course).first();
        const note = phNotifyAdmin(env, st === "attente" ? "Photos à valider" : "Nouvelles photos en ligne", `${phnom(f)} · ${s.n} photo${s.n > 1 ? "s" : ""} · ${c ? c.nom : s.course}`);
        if (ctx) ctx.waitUntil(note); else await note;
        return phout({ statut: st, n: s.n, course: s.course });
      }
      const fd = await req.formData();
      if (fd.get("jeton") !== s.jeton) return phout({ error: "refusé" }, 403);
      if (s.n >= PH_MAX) return phout({ error: "300 photos au plus par envoi" }, 413);
      const big = fd.get("big"), small = fd.get("thumb");
      if (!big || !small || typeof big === "string" || big.size > PH_BIG || small.size > PH_SMALL) return phout({ error: "photo trop lourde" }, 413);
      const head2 = new Uint8Array(await big.slice(0, 3).arrayBuffer()), head3 = new Uint8Array(await small.slice(0, 3).arrayBuffer());
      if (head2[0] !== 0xFF || head2[1] !== 0xD8 || head3[0] !== 0xFF || head3[1] !== 0xD8) return phout({ error: "JPEG attendu" }, 415);
      let meta = {}; try { meta = JSON.parse(fd.get("meta") || "{}"); } catch { }
      const id = phid(12), t = /^\d\d:\d\d$/.test(meta.t || "") ? meta.t : "";
      const dos = (Array.isArray(meta.dos) ? meta.dos : []).map(Number).filter(n => Number.isInteger(n) && n > 0 && n < 100000).slice(0, 12);
      const exif = meta.exif && typeof meta.exif === "object" ? JSON.stringify({ date: str(meta.exif.date, 10), t: str(meta.exif.t, 5), gps: Array.isArray(meta.exif.gps) ? meta.exif.gps.slice(0, 2).map(Number) : null }) : null;
      await env.PHOTOS.put(`p/${id}.jpg`, big.stream(), { httpMetadata: { contentType: "image/jpeg" } });
      await env.PHOTOS.put(`p/${id}_s.jpg`, small.stream(), { httpMetadata: { contentType: "image/jpeg" } });
      await D.batch([
        D.prepare("INSERT INTO ph_photos (id, course, ph, serie, t, dos, w, h, etat, exif, nom_fichier, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)").bind(id, s.course, s.ph, s.id, t, JSON.stringify(dos), +meta.w || 0, +meta.h || 0, s.direct ? "en_ligne" : "attente", exif, str(meta.name, 120), new Date().toISOString()),
        D.prepare("UPDATE ph_series SET n = n + 1 WHERE id = ?").bind(s.id),
      ]);
      return phout({ ok: true, id });
    }
    if (path === "signal" && req.method === "POST") {
      if (!(await phLimit(req, env, "signal", 20))) return phout({ error: "trop d'envois" }, 429);
      const b = await req.json(), ph = await D.prepare("SELECT * FROM ph_photos WHERE id = ?").bind(str(b.photo, 24)).first();
      if (!ph || ph.etat !== "en_ligne") return phout({ ok: false }, 404);
      const g = { id: phid(8), k: b.k === "moi" ? "moi" : "retirer", at: new Date().toISOString() };
      const enfant = g.k === "retirer" && !!b.enfant, dos = g.k === "moi" ? parseInt(b.dos, 10) : null;
      if (g.k === "moi" && !(dos > 0 && dos < 100000)) return phout({ error: "dossard" }, 400);
      const mail = str(b.mail, 200); const okMail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(mail) ? mail : "";
      const q = [D.prepare("INSERT INTO ph_sig (id, k, photo, course, at, etat, raison, mail, enfant, dos) VALUES (?, ?, ?, ?, ?, 'ouvert', ?, ?, ?, ?)").bind(g.id, g.k, ph.id, ph.course, g.at, g.k === "retirer" ? str(b.raison, 600) : null, okMail, enfant ? 1 : 0, dos)];
      if (enfant) q.push(D.prepare("UPDATE ph_photos SET etat = 'masquee' WHERE id = ?").bind(ph.id));
      await D.batch(q);
      const note = phNotifyAdmin(env, enfant ? "Retrait urgent : enfant (photo déjà masquée)" : g.k === "moi" ? `« C'est moi » : dossard ${dos}` : "Demande de retrait de photo", "Ouvre Admin › Photos › Signalements");
      if (ctx) ctx.waitUntil(note); else await note;
      return phout({ ok: true, masquee: enfant });
    }
    return phout({ error: "inconnu" }, 404);
  } catch (e) { return phout({ error: String(e && e.message || e).slice(0, 200) }, 500); }
}
async function phServe(env, key, cache) {
  const o = await env.PHOTOS.get(`p/${key}.jpg`);
  if (!o) return new Response("introuvable", { status: 404 });
  return new Response(o.body, { headers: { "content-type": "image/jpeg", "cache-control": cache, "x-content-type-options": "nosniff" } });
}

// ----- admin (session vérifiée avant l'appel) -----
async function photosAdmin(req, env, path, url) {
  if (!env.PHOTOS) return json({ error: "stockage des photos non relié (liaison PHOTOS)" }, 503);
  const D = await phdb(env), now = new Date().toISOString();
  const body = req.method === "POST" ? await req.json().catch(() => ({})) : {};
  const ids = Array.isArray(body.ids) ? body.ids.filter(x => /^[0-9a-f]{24}$/.test(x)).slice(0, 500) : [];
  const inList = a => a.map(() => "?").join(",");
  const effacer = async list => {
    if (!list.length) return;
    for (const id of list) { await env.PHOTOS.delete([`p/${id}.jpg`, `p/${id}_s.jpg`]); }
    await D.batch([D.prepare(`DELETE FROM ph_photos WHERE id IN (${inList(list)})`).bind(...list), D.prepare(`DELETE FROM ph_sig WHERE photo IN (${inList(list)})`).bind(...list)]);
  };
  let m = path.match(/^photos\/img\/([0-9a-f]{24}(?:_s)?)\.jpg$/);
  if (m) return phServe(env, m[1], "private, max-age=600");
  const r = path.replace(/^photos\/?/, "");
  if (r === "resume") {
    const one = async q => (await D.prepare(q).first()).n;
    return json({ attente: await one("SELECT COUNT(*) n FROM ph_series WHERE statut = 'attente'"), sig: await one("SELECT COUNT(*) n FROM ph_sig WHERE etat = 'ouvert'"),
      enLigne: await one("SELECT COUNT(*) n FROM ph_photos WHERE etat = 'en_ligne'"), photographes: await one("SELECT COUNT(DISTINCT ph) n FROM ph_photos WHERE etat = 'en_ligne'") });
  }
  if (r === "attente") {
    const S = (await D.prepare("SELECT s.*, c.nom cnom FROM ph_series s LEFT JOIN ph_courses c ON c.id = s.course WHERE s.statut = 'attente' ORDER BY s.at").all()).results || [];
    const out = [];
    for (const s of S) {
      const f = await D.prepare("SELECT * FROM ph_photographes WHERE id = ?").bind(s.ph).first();
      const P = (await D.prepare("SELECT * FROM ph_photos WHERE serie = ? ORDER BY t, at").bind(s.id).all()).results || [];
      out.push({ id: s.id, at: s.at, photographe: { ...phpub(f), mail: f.mail || "" }, course: s.cnom || s.course, courseId: s.course, photos: P.map(x => phview(x, true)), dos: P.filter(x => x.dos && x.dos !== "[]").length });
    }
    return json(out);
  }
  if (r === "publier" && req.method === "POST") {
    const s = await D.prepare("SELECT * FROM ph_series WHERE id = ?").bind(str(body.serie, 16)).first(); if (!s) return json({ error: "série inconnue" }, 404);
    const ex = (Array.isArray(body.exclus) ? body.exclus : []).filter(x => /^[0-9a-f]{24}$/.test(x));
    await effacer((await D.prepare(`SELECT id FROM ph_photos WHERE serie = ? AND id IN (${inList(ex.length ? ex : ["-"])})`).bind(s.id, ...(ex.length ? ex : ["-"])).all()).results.map(x => x.id));
    await D.batch([D.prepare("UPDATE ph_photos SET etat = 'en_ligne' WHERE serie = ? AND etat = 'attente'").bind(s.id), D.prepare("UPDATE ph_series SET statut = 'publiee' WHERE id = ?").bind(s.id),
      D.prepare("UPDATE ph_photographes SET st = 'confiance' WHERE id = ? AND st = 'nouveau'").bind(s.ph)]);
    return json({ ok: true });
  }
  if (r === "refuser" && req.method === "POST") {
    const s = await D.prepare("SELECT * FROM ph_series WHERE id = ?").bind(str(body.serie, 16)).first(); if (!s) return json({ error: "série inconnue" }, 404);
    await effacer(((await D.prepare("SELECT id FROM ph_photos WHERE serie = ?").bind(s.id).all()).results || []).map(x => x.id));
    await D.prepare("UPDATE ph_series SET statut = 'refusee' WHERE id = ?").bind(s.id).run();
    return json({ ok: true });
  }
  if (r === "courses") {
    return json(((await D.prepare("SELECT c.id, c.nom, c.date, c.commune, COUNT(*) total FROM ph_photos p JOIN ph_courses c ON c.id = p.course WHERE p.etat IN ('en_ligne','masquee') GROUP BY c.id ORDER BY c.date DESC").all()).results) || []);
  }
  if (r === "liste") {
    const c = str(url.searchParams.get("course"), 80);
    const L = (await D.prepare("SELECT * FROM ph_photos WHERE course = ? AND etat IN ('en_ligne','masquee') ORDER BY t, at").bind(c).all()).results || [];
    const F = (await D.prepare("SELECT * FROM ph_photographes").all()).results || [];
    return json({ photos: L.map(x => phview(x, true)), photographes: F.map(phpub) });
  }
  if (r === "masquer" && req.method === "POST") { if (ids.length) await D.prepare(`UPDATE ph_photos SET etat = ? WHERE id IN (${inList(ids)}) AND etat IN ('en_ligne','masquee')`).bind(body.oui ? "masquee" : "en_ligne", ...ids).run(); return json({ ok: true }); }
  if (r === "supprimer" && req.method === "POST") { await effacer(ids); return json({ ok: true }); }
  if (r === "dossards" && req.method === "POST") {
    const dos = (Array.isArray(body.dos) ? body.dos : []).map(Number).filter(n => Number.isInteger(n) && n > 0 && n < 100000).slice(0, 12);
    await D.prepare("UPDATE ph_photos SET dos = ? WHERE id = ?").bind(JSON.stringify(dos), str(body.id, 24)).run(); return json({ ok: true });
  }
  if (r === "photographes") {
    const F = (await D.prepare("SELECT f.*, (SELECT COUNT(*) FROM ph_photos p WHERE p.ph = f.id AND p.etat = 'en_ligne') n FROM ph_photographes f WHERE f.prenom IS NOT NULL ORDER BY f.created DESC").all()).results || [];
    return json(F.map(f => ({ ...phpub(f), mail: f.mail || "", st: f.st, n: f.n, inv: f.inv_code ? { code: f.inv_code, exp: f.inv_exp } : null })));
  }
  if (r === "statut" && req.method === "POST") {
    if (!["nouveau", "confiance", "bloque"].includes(body.st)) return json({ error: "statut" }, 400);
    await D.prepare("UPDATE ph_photographes SET st = ? WHERE id = ?").bind(body.st, str(body.id, 16)).run(); return json({ ok: true });
  }
  if (r === "inviter" && req.method === "POST") {
    const prenom = str(body.prenom, 60), nom = str(body.nom, 60); if (!prenom || !nom) return json({ error: "prénom et nom" }, 400);
    const code = phid(6), exp = new Date(Date.now() + 30 * 864e5).toISOString();
    await D.prepare("INSERT INTO ph_photographes (id, prenom, nom, mail, st, inv_code, inv_exp, created) VALUES (?, ?, ?, ?, 'invitation', ?, ?, ?)").bind(phid(8), prenom, nom, str(body.mail, 200).toLowerCase(), code, exp, now).run();
    return json({ code, exp, lien: `${SITE}/photos/depot/?i=${code}` });
  }
  if (r === "supprimer-photographe" && req.method === "POST") {
    // supprime le compte, toutes ses photos (site et stockage), ses séries et les signalements liés
    const id = str(body.id, 16), f = await D.prepare("SELECT id FROM ph_photographes WHERE id = ?").bind(id).first();
    if (!f) return json({ error: "photographe inconnu" }, 404);
    const P = ((await D.prepare("SELECT id FROM ph_photos WHERE ph = ?").bind(id).all()).results || []).map(x => x.id);
    for (let i = 0; i < P.length; i += 100) await effacer(P.slice(i, i + 100));
    await D.batch([D.prepare("DELETE FROM ph_series WHERE ph = ?").bind(id), D.prepare("DELETE FROM ph_photographes WHERE id = ?").bind(id)]);
    return json({ ok: true, photos: P.length });
  }
  if (r === "annuler-invitation" && req.method === "POST") { await D.prepare("DELETE FROM ph_photographes WHERE id = ? AND st = 'invitation'").bind(str(body.id, 16)).run(); return json({ ok: true }); }
  if (r === "signalements") {
    const G = (await D.prepare("SELECT g.*, c.nom cnom FROM ph_sig g LEFT JOIN ph_courses c ON c.id = g.course WHERE g.etat = 'ouvert' ORDER BY g.enfant DESC, g.at DESC").all()).results || [];
    const out = [];
    for (const g of G) {
      const p = await D.prepare("SELECT * FROM ph_photos WHERE id = ?").bind(g.photo).first(), f = p && await D.prepare("SELECT * FROM ph_photographes WHERE id = ?").bind(p.ph).first();
      out.push({ id: g.id, k: g.k, at: g.at, raison: g.raison, mail: g.mail, enfant: !!g.enfant, dos: g.dos, course: g.cnom || g.course, courseId: g.course, photo: p ? phview(p, true) : null, photographe: phnom(f) });
    }
    return json(out);
  }
  if (r === "traiter" && req.method === "POST") {
    const g = await D.prepare("SELECT * FROM ph_sig WHERE id = ?").bind(str(body.id, 16)).first(); if (!g) return json({ error: "inconnu" }, 404);
    const a = body.action, p = await D.prepare("SELECT * FROM ph_photos WHERE id = ?").bind(g.photo).first();
    if (a === "supprimer") { if (p) await effacer([p.id]); return json({ ok: true }); }
    const q = [D.prepare("UPDATE ph_sig SET etat = 'traite', action = ? WHERE id = ?").bind(str(a, 20), g.id)];
    if (p && a === "ajouter") { const d = JSON.parse(p.dos || "[]"); if (!d.includes(g.dos)) d.push(g.dos); q.push(D.prepare("UPDATE ph_photos SET dos = ? WHERE id = ?").bind(JSON.stringify(d), p.id)); }
    if (p && a === "masquer") q.push(D.prepare("UPDATE ph_photos SET etat = 'masquee' WHERE id = ?").bind(p.id));
    if (p && a === "remettre") q.push(D.prepare("UPDATE ph_photos SET etat = 'en_ligne' WHERE id = ?").bind(p.id));
    await D.batch(q); return json({ ok: true });
  }
  return json({ error: "inconnu" }, 404);
}
