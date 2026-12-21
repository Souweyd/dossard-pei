#!/usr/bin/env python3
"""Water points and mosques of La Réunion for the salat simulator (salat/pois.json).

Source: OpenStreetMap through the Overpass API (data under ODbL: the page credits the contributors).
Run by the hourly update; it only asks Overpass again when the file is more than 7 days old.
Output: {"at": ISO date, "src": ..., "p": [[lat, lng, type, name], ...]} with type
e = drinking water fountain, p = water point / tap, s = spring (water not checked), m = mosque.
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

OUT = "salat/pois.json"
BBOX = "(-21.40,55.20,-20.85,55.85)"
MAX_AGE = dt.timedelta(days=7)
QUERY = f"""[out:json][timeout:120];
(
  nwr["amenity"="drinking_water"]{BBOX};
  nwr["amenity"="water_point"]{BBOX};
  nwr["man_made"="water_tap"]{BBOX};
  nwr["natural"="spring"]{BBOX};
  nwr["amenity"="place_of_worship"]["religion"="muslim"]{BBOX};
);
out center tags;"""
SERVERS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]


def kind(t):
    if t.get("religion") == "muslim":
        return "m"
    if t.get("amenity") == "drinking_water":
        return "e"
    if t.get("natural") == "spring":
        return "e" if t.get("drinking_water") == "yes" else "s"
    if t.get("drinking_water") == "no":
        return None   # a tap or water point marked as not drinkable is left out
    return "p"


def main():
    force = "--force" in sys.argv
    if not force and os.path.exists(OUT):
        try:
            at = json.load(open(OUT, encoding="utf-8")).get("at")
            if at and dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(at) < MAX_AGE:
                print("pois: à jour"); return
        except (ValueError, OSError):
            pass
    data = None
    for url in SERVERS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": QUERY}).encode(),
                                         headers={"User-Agent": "dossardpei.re salat (noreply@dossardpei.re)"})
            data = json.load(urllib.request.urlopen(req, timeout=180))
            break
        except Exception as e:   # next server
            print("pois:", url, e)
    if not data or "elements" not in data:
        print("pois: pas de réponse, fichier inchangé"); return
    pts = []
    for e in data["elements"]:
        t = e.get("tags", {})
        k = kind(t)
        lat, lon = (e.get("lat"), e.get("lon")) if e.get("type") == "node" else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
        if k and lat is not None:
            pts.append([round(lat, 5), round(lon, 5), k, t.get("name", "")])
    pts.sort()
    if len(pts) < 20:   # an empty or broken answer does not replace a good file
        print("pois: réponse trop maigre", len(pts)); return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "src": "OpenStreetMap (ODbL)", "p": pts},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("pois:", len(pts), {k: sum(p[2] == k for p in pts) for k in "epsm"})


if __name__ == "__main__":
    main()
