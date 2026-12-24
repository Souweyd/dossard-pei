// 3D view of the track (IGN photo and relief), coloured by the prayer window, with the stops.
// Loaded only when asked. Same engine and same IGN relay as the 3D view of the race pages.
(function () {
  "use strict";
  const ML_URL = "https://cdn.jsdelivr.net/npm/maplibre-gl@4.7.1/dist/maplibre-gl";
  const IGN_WMS = "https://data.geopf.fr/wms-r?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&STYLES=&CRS=EPSG:3857&WIDTH=256&HEIGHT=256";
  const IGN_ORTHO = "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg";
  const ISLAND = [55.18, -21.42, 55.86, -20.84];
  const TUILES = "/tuiles/";   // the site's relay: Cloudflare keeps each IGN piece 30 days
  const has3D = (() => { try { return !!document.createElement("canvas").getContext("webgl2"); } catch (e) { return false; } })();
  async function fetchT(url, ms = 7000, tries = 2) {
    for (let i = 1; ; i++) {
      const ac = new AbortController(), t = setTimeout(() => ac.abort(), ms);
      try { const r = await fetch(url, { signal: ac.signal }); if (!r.ok) throw new Error(String(r.status)); return await r.arrayBuffer(); }
      catch (e) { if (i >= tries) throw e; } finally { clearTimeout(t); }
    }
  }
  async function viaRelay(path, direct, ms) {
    try { return await fetchT(TUILES + path, ms, 1); }
    catch (e) { if (String(e && e.message) === "404") throw e; return fetchT(direct, ms); }
  }
  const DEMC = new Map();
  const cached = (k, f) => { if (!DEMC.has(k)) { const pr = f(); DEMC.set(k, pr); pr.catch(() => DEMC.delete(k)); } return DEMC.get(k); };
  let MLP = null;
  function loadML() {
    if (MLP) return MLP;
    MLP = Promise.all([
      new Promise((ok, ko) => { if (window.maplibregl) return ok(); const s = document.createElement("script"); s.src = ML_URL + ".js"; s.onload = ok; s.onerror = () => ko(new Error("moteur 3D")); document.head.appendChild(s); }),
      fetch(ML_URL + ".css").then(r => r.text()).then(t => { const s = document.createElement("style"); s.textContent = t; document.head.appendChild(s); })
    ]).then(() => {
      const E = 20037508.342789244;
      maplibregl.addProtocol("ignphoto", async p => { const [z, x, y] = p.url.split("://")[1].split("/");
        return { data: await viaRelay(`photo/${z}/${x}/${y}.jpg`, IGN_ORTHO.replace("{z}", z).replace("{x}", x).replace("{y}", y)) }; });
      maplibregl.addProtocol("ignalt", async p => ({ data: (await cached(p.url.split("://")[1], async () => {
        const [z, x, y] = p.url.split("://")[1].split("/").map(Number), s = 2 * E / 2 ** z;
        const bb = [-E + x * s, E - (y + 1) * s, -E + (x + 1) * s, E - y * s].map(v => v.toFixed(2)).join(",");
        const f = new Float32Array(await viaRelay(`relief/${z}/${x}/${y}.bil`, `${IGN_WMS}&LAYERS=ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES&BBOX=${bb}&FORMAT=${encodeURIComponent("image/x-bil;bits=32")}`, 9000)), off = typeof OffscreenCanvas !== "undefined";
        const cv = off ? new OffscreenCanvas(256, 256) : Object.assign(document.createElement("canvas"), { width: 256, height: 256 });
        const cx = cv.getContext("2d"), im = cx.createImageData(256, 256), d = im.data;
        for (let i = 0; i < f.length; i++) { const v = (f[i] > -500 ? f[i] : -10) + 32768; d[4 * i] = v >> 8 & 255; d[4 * i + 1] = Math.floor(v) & 255; d[4 * i + 2] = Math.floor(v % 1 * 256); d[4 * i + 3] = 255; }
        cx.putImageData(im, 0, 0);
        const blob = off ? await cv.convertToBlob({ type: "image/png" }) : await new Promise(ok => cv.toBlob(ok, "image/png"));
        return blob.arrayBuffer();
      })).slice(0) }));
      return maplibregl;
    }).catch(e => { MLP = null; throw e; });
    return MLP;
  }

  let box = null, map = null;
  function close() { if (map) { map.remove(); map = null; } if (box) { box.remove(); box = null; } document.body.style.overflow = ""; }
  // d: { name, pts:[[lat,lng,alt]], runs:[{key|null, pts:[[lat,lng]]}], stops:[{lat,lng,key,label}], legend:[[key,name]], colors, start }
  async function open(d) {
    close();
    box = document.createElement("div"); box.className = "v3"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Vue 3D du parcours");
    box.innerHTML = `<div class="v3top"><b>${d.name}</b><button type="button" class="v3x" aria-label="×">×</button></div><div class="v3map"></div>
      <div class="v3leg">${d.legend.map(([k, n]) => `<span><i style="background:${k ? d.colors[k] : "#c9d0cd"}"></i>${n}</span>`).join("")}</div>
      <p class="v3msg">${d.loading || ""}</p>`;
    document.body.appendChild(box); document.body.style.overflow = "hidden";
    box.querySelector(".v3x").addEventListener("click", close);
    const msg = box.querySelector(".v3msg");
    if (!has3D) { msg.textContent = d.no3d || ""; return; }
    try {
      const ml = await loadML(); if (!box) return;
      const lons = d.pts.map(p => p[1]), lats = d.pts.map(p => p[0]);
      const bb = [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]];
      map = new ml.Map({
        container: box.querySelector(".v3map"), attributionControl: { compact: true }, maxPitch: 80, pitch: 62, bearing: -15,
        bounds: bb, fitBoundsOptions: { padding: 50 },
        style: { version: 8,
          sources: {
            // France and its overseas departments: IGN photo and relief; elsewhere Sentinel-2 cloudless (EOX) and AWS Terrain Tiles
            ign: d.ign ? { type: "raster", tiles: ["ignphoto://{z}/{x}/{y}"], tileSize: devicePixelRatio > 1.4 ? 128 : 256, maxzoom: 19, attribution: "Photo et relief © IGN" }
              : { type: "raster", tiles: ["https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg"], tileSize: 256, maxzoom: 15, attribution: "Sentinel-2 cloudless 2020 © EOX IT Services GmbH (Copernicus Sentinel data 2020)" },
            dem: d.ign ? { type: "raster-dem", tiles: ["ignalt://{z}/{x}/{y}"], tileSize: 256, encoding: "terrarium", minzoom: 8, maxzoom: 15 }
              : { type: "raster-dem", tiles: ["https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png"], tileSize: 256, encoding: "terrarium", maxzoom: 14, attribution: "Relief : AWS Terrain Tiles (Mapzen, SRTM)" },
            trk: { type: "geojson", data: { type: "FeatureCollection", features: d.runs.map(r => ({ type: "Feature", properties: { c: r.key ? d.colors[r.key] : "#e8ecea", w: r.key ? 6 : 4 }, geometry: { type: "LineString", coordinates: r.pts.map(p => [p[1], p[0]]) } })) } }
          },
          layers: [
            { id: "bg", type: "background", paint: { "background-color": "#0b3a59" } },
            { id: "photo", type: "raster", source: "ign" },
            { id: "trk-halo", type: "line", source: "trk", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#0d1626", "line-width": ["+", ["get", "w"], 3], "line-opacity": .55 } },
            { id: "trk", type: "line", source: "trk", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": ["get", "c"], "line-width": ["get", "w"] } }
          ],
          terrain: { source: "dem", exaggeration: 1.25 },
          sky: { "sky-color": "#5b9bd0", "horizon-color": "#a8cfe8", "fog-color": "#a8cfe8", "sky-horizon-blend": .5, "horizon-fog-blend": .4, "fog-ground-blend": .95 }
        }
      });
      map.addControl(new ml.NavigationControl({ visualizePitch: true }), "top-left");
      const mk = (html, ll) => { const el = document.createElement("div"); el.innerHTML = html; return new ml.Marker({ element: el.firstChild }).setLngLat([ll[1], ll[0]]).addTo(map); };
      mk(`<div class="pin st"><svg viewBox="0 0 8 8"><path d="M1 0l7 4-7 4z"/></svg></div>`, d.start);
      d.stops.forEach(s => mk(`<div class="pin" style="background:${d.colors[s.key]}" title="${s.label}">${s.letter}</div>`, [s.lat, s.lng]));
      map.once("idle", () => { if (msg) msg.textContent = d.hint3d || ""; });
      // credits folded behind the (i) button, as on a phone
      map.once("load", () => { const at = box && box.querySelector(".maplibregl-ctrl-attrib"); if (at) at.classList.remove("maplibregl-compact-show"); });
    } catch (e) { msg.textContent = (d.fail3d || "") + " (" + (e.message || e) + ")"; }
  }
  window.SALAT3D = { open, close, ok: has3D };
})();
