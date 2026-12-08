#!/usr/bin/env python3
"""Conditions around the races, from rundata.re (MCP service over HTTP, as tools/weather.py), every hour.

Writes conditions.json = {
  "at": ISO time,
  "cyclone": {"niveau": "pré-alerte"|"orange"|"rouge"|"violette"|..., "txt": "..."} or null   (cyclone alert for the island),
  "volcan": {"eruption": bool, "niveau": "Vigilance", "enclos": "réouverture partielle", "jour": "2026-10-26"} or null,
  "races": {id: {
      "sentiers": [{"s": name, "c": commune, "cause": "...", "prec": "Réouverture 2026", "f": format name}],  # closed ONF trails on the track
      "volcan": 1,                       # start or track in the Piton de la Fournaise sector
      "air": {"n": 3, "q": "dégradé"},   # ATMO index of the commune, only when 3 (dégradé) or worse, race today or tomorrow
      "crues": "orange",                 # Vigicrues vigilance orange or red in the commune, race today or tomorrow
      "mer": "26,5 °C"                   # sea temperature near the start, triathlons and swimruns within 3 days
  }}
}
Closed trails: the list is read every hour; the trail lines (GPX) are downloaded once and kept in
state/rd_trails.json. A race is concerned when its track runs on a closed trail for at least 200 m
(within 30 m of it), so that a simple crossing does not count.
Anything that fails keeps the previous answer for at most 6 hours, then is dropped (no stale warning).
"""
import datetime as dt, json, math, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import net  # noqa: E402
from weather import rd_call  # noqa: E402

NOW = dt.datetime.now(dt.timezone(dt.timedelta(hours=4)))
TODAY = NOW.date().isoformat()
OUT, CACHE = "conditions.json", "state/rd_trails.json"
UA = {"user-agent": "DossardPei/1.0 (+https://dossardpei.re)"}
MAXAGE = dt.timedelta(hours=6)

# Piton de la Fournaise sector: Enclos Fouqué, Plaine des Sables and the Grand Brûlé down to the sea
VOLCAN = [(-21.195, 55.640), (-21.185, 55.760), (-21.195, 55.825), (-21.290, 55.840), (-21.345, 55.790),
          (-21.330, 55.700), (-21.270, 55.640)]


def inpoly(lat, lon, poly=VOLCAN):
    ins, j = False, len(poly) - 1
    for i in range(len(poly)):
        (yi, xi), (yj, xj) = poly[i], poly[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def xy(lat, lon):
    return lon * 111320 * math.cos(math.radians(-21.1)), lat * 110540


def segd(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if not L else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def on_trail(track, trail, near=30, need=200):
    """metres of the track that run within `near` m of the trail"""
    if len(track) < 2 or len(trail) < 2:
        return 0
    xs, ys = [p[0] for p in trail], [p[1] for p in trail]
    bx0, bx1, by0, by1 = min(xs) - near, max(xs) + near, min(ys) - near, max(ys) + near
    tot = 0
    for i in range(1, len(track)):
        a, b = track[i - 1], track[i]
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if not (bx0 <= m[0] <= bx1 and by0 <= m[1] <= by1):
            continue
        if min(segd(m, trail[j - 1], trail[j]) for j in range(1, len(trail))) < near:
            tot += math.hypot(b[0] - a[0], b[1] - a[1])
    return tot


def thin(pts, step=15):
    """keeps a point every `step` metres (trail lines stay light in the cache)"""
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= step:
            out.append(p)
    if pts and out[-1] != pts[-1]:
        out.append(pts[-1])
    return out


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def fresh(prev, key):
    """previous answer kept for at most 6 hours"""
    v, at = prev.get(key), prev.get(key + "_at")
    if v is not None and at and NOW - dt.datetime.fromisoformat(at) < MAXAGE:
        return v, at
    return None, None


def main():
    data = json.load(open("data.json", encoding="utf-8"))
    gpx = data.get("gpx", {})
    races = [r for r in data["races"] if not r.get("hidden") and (r.get("fin") or r["date"]) >= TODAY]
    prev = load(OUT, {})
    out = {"at": NOW.isoformat(timespec="minutes"), "races": {}}
    R = out["races"]
    calls = 0

    # ---------- cyclone alert (whole island) ----------
    try:
        c = rd_call("cyclones", {}); calls += 1
        a = c.get("alerte_cyclonique")
        txt = a if isinstance(a, str) else json.dumps(a, ensure_ascii=False)
        cyc = None
        if txt and not re.search(r"pas d.alerte", txt, re.I):
            lv = next((w for w in ("violette", "rouge", "orange", "pré-alerte", "pre-alerte", "jaune") if re.search(w, txt, re.I)), "en cours")
            cyc = {"niveau": "pré-alerte" if lv.startswith("pr") else lv, "txt": (a.get("titre") if isinstance(a, dict) else None) or txt[:160]}
        out["cyclone"], out["cyclone_at"] = cyc, out["at"]
    except Exception as e:
        print(f"cyclones : indisponible ({e.__class__.__name__})")
        out["cyclone"], out["cyclone_at"] = fresh(prev, "cyclone")

    # ---------- volcano (whole island; races of the sector) ----------
    try:
        v = rd_call("volcan_seismes", {}); calls += 1
        et = v.get("etat") or {}
        com = ((et.get("acces_enclos") or {}).get("communique") or {})
        out["volcan"] = {"eruption": bool(et.get("eruption_en_cours")), "niveau": et.get("niveau_orsec") or "",
                         "enclos": com.get("mots") or "", "jour": com.get("jour") or ""}
        out["volcan_at"] = out["at"]
    except Exception as e:
        print(f"volcan : indisponible ({e.__class__.__name__})")
        out["volcan"], out["volcan_at"] = fresh(prev, "volcan")
    for r in races:
        hit = bool(r.get("ll")) and inpoly(r["ll"][0], r["ll"][1])
        g = gpx.get(r["id"])
        if not hit and g and os.path.exists(g["file"]):
            for t in load(g["file"], {}).get("tracks", []):
                if any(inpoly(p[0], p[1]) for p in t.get("pts", [])[::5]):
                    hit = True; break
        if hit:
            R.setdefault(r["id"], {})["volcan"] = 1

    # ---------- closed trails on the tracks ----------
    try:
        s = rd_call("sentiers_randonnee", {}); calls += 1
        closed = {}
        for c in s.get("fermes_par_commune") or []:
            for t in c.get("sentiers_fermes") or []:
                if t.get("etat") == "fermé" and t.get("trace_gpx"):
                    closed.setdefault(t["trace_gpx"], {"s": t["sentier"], "c": [], "cause": t.get("cause") or "", "prec": t.get("precision") or ""})["c"].append(c.get("commune") or "")
        cache = load(CACHE, {})
        for u in closed:
            if u not in cache:
                with net.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as f:
                    pts = [(float(a), float(b)) for a, b in re.findall(r'lat="([-\d.]+)"\s+lon="([-\d.]+)"', f.read().decode("utf-8", "replace"))]
                cache[u] = [[round(x, 1), round(y, 1)] for x, y in thin([xy(a, b) for a, b in pts])]
        cache = {u: v for u, v in cache.items() if u in closed}   # reopened trails leave the cache
        os.makedirs("state", exist_ok=True)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), separators=(",", ":"))
        for r in races:
            g = gpx.get(r["id"])
            if not g or not os.path.exists(g["file"]):
                continue
            hits = {}
            for t in load(g["file"], {}).get("tracks", []):
                tr = [xy(p[0], p[1]) for p in t.get("pts", [])]
                for u, line in cache.items():
                    if on_trail(tr, line) >= 200:
                        h = hits.setdefault(u, dict(closed[u], f=[]))
                        if t.get("nom"):
                            h["f"].append(t["nom"])
            if hits:
                R.setdefault(r["id"], {})["sentiers"] = [{"s": h["s"], "c": ", ".join(dict.fromkeys(x for x in h["c"] if x)), "cause": h["cause"], "prec": h["prec"], "f": ", ".join(dict.fromkeys(h["f"]))} for h in hits.values()]
        out["sentiers_at"] = out["at"]
    except Exception as e:
        print(f"sentiers : indisponibles ({e.__class__.__name__})")
        if prev.get("sentiers_at") and NOW - dt.datetime.fromisoformat(prev["sentiers_at"]) < MAXAGE:
            out["sentiers_at"] = prev["sentiers_at"]
            for rid, x in (prev.get("races") or {}).items():
                if x.get("sentiers"):
                    R.setdefault(rid, {})["sentiers"] = x["sentiers"]

    # ---------- air, floods (today and tomorrow), sea (triathlons within 3 days) ----------
    soon = [r for r in races if 0 <= (dt.date.fromisoformat(r["date"]) - NOW.date()).days <= 1 and r.get("commune")]
    air, crues = {}, {}
    for r in soon:
        com, day = r["commune"], r["date"]
        try:
            if com not in air:
                air[com] = rd_call("qualite_air", {"lieu": com}).get("indices") or []; calls += 1
            x = next((i for i in air[com] if i.get("jour") == day), None)
            if x and (x.get("niveau") or 0) >= 3:
                R.setdefault(r["id"], {})["air"] = {"n": x["niveau"], "q": x.get("qualite") or ""}
        except Exception as e:
            print(f"air {com} : indisponible ({e.__class__.__name__})")
        try:
            if com not in crues:
                v = rd_call("crues_rivieres", {"lieu": com}).get("vigilance_crues") or {}; calls += 1
                txt = json.dumps(v, ensure_ascii=False).lower() if v.get("active") else ""
                crues[com] = "rouge" if "rouge" in txt else "orange" if "orange" in txt else None
            if crues[com]:
                R.setdefault(r["id"], {})["crues"] = crues[com]
        except Exception as e:
            print(f"crues {com} : indisponibles ({e.__class__.__name__})")
    for r in races:
        tri = r.get("disc") == "multisport" or any(re.search(r"tri|swim|aquath", (e.get("nom") or "") + " " + (e.get("type") or ""), re.I) for e in r.get("epreuves") or [])
        if not tri or not r.get("ll") or not 0 <= (dt.date.fromisoformat(r["date"]) - NOW.date()).days <= 3:
            continue
        try:
            m = (rd_call("temperature_mer", {"lieu": f"{r['ll'][0]}, {r['ll'][1]}"}).get("mesure") or {}); calls += 1
            if m.get("temperature_eau") and (m.get("distance_km") or 99) <= 10:
                R.setdefault(r["id"], {})["mer"] = m["temperature_eau"]
        except Exception as e:
            print(f"mer {r['id']} : indisponible ({e.__class__.__name__})")

    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n = {k: sum(1 for x in R.values() if k in x) for k in ("sentiers", "volcan", "air", "crues", "mer")}
    print(f"conditions : {calls} appels rundata, cyclone {out.get('cyclone') or 'aucun'}, {n}")


if __name__ == "__main__":
    main()
