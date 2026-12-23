#!/usr/bin/env python3
"""Posters for the races that have none (run by the hourly workflow, free): first on the race's own
pages (Sportpro « Affiches », chronometrage.com media.dag-system image, Top Chrono og:image,
Klikego « affiche » image), then on WeRun.

WeRun hosts the organisers' posters of many Réunion races ("Affiche-<name>.jpg"; its logos are
"Logo-..." files and are never taken). For each visible race to come without a poster (UTOI races keep
the UTOI logo; a poster set by the owner in the admin is never touched), the WeRun event of the same day
whose name shares a word is looked up; its image is used only if the file is named "affiche" and is a
portrait. Writes posters/<id>.webp (420 px) and posters/<id>_lg.webp (1100 px max) and sets affiche,
poster, poster_lg in data.json. A race without result is tried again after 24 h (state/posters.json).
"""
import datetime as dt
import html
import io
import json
import os
import re
import sys
import unicodedata
import urllib.parse
import urllib.request

import net  # one honest User-Agent, polite delay, size and time limits on every request

UA = {"User-Agent": "Mozilla/5.0 (DossardPei sync; +https://dossardpei.re)"}
XS = 256   # width of the list thumbnails
STOP = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "en", "sur", "trail", "course",
        "courses", "foulees", "foulee", "reunion", "edition", "run", "the", "of"}


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("æ", "ae").replace("Æ", "Ae")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def words(s):
    return {w for w in norm(s).split() if w not in STOP and not w.isdigit() and len(w) > 2}


def get(u, raw=False):
    for i in range(2):
        try:
            with net.urlopen(urllib.request.Request(u, headers=UA), timeout=30, cap=25_000_000 if raw else None) as r:
                b = r.read()
            return b if raw else b.decode("utf-8", "replace")
        except Exception:
            if i:
                raise


def find(r):
    """WeRun poster URL for race r, or None"""
    ws = sorted(words(r["nom"]), key=len, reverse=True)
    if not ws:
        return None
    q = ws[0]   # one word: WordPress search is accent-sensitive and needs every word
    u = ("https://werun.world/wp-json/tribe/events/v1/events?" +
         urllib.parse.urlencode({"search": q, "start_date": r["date"], "end_date": r["date"] + " 23:59:59", "per_page": 20}))
    try:
        evs = json.loads(get(u)).get("events", [])
    except Exception:
        return None
    for e in evs:
        if (e.get("start_date") or "")[:10] != r["date"] or not (words(html.unescape(e.get("title", ""))) & words(r["nom"])):
            continue
        im = e.get("image") or {}
        url, w, h = im.get("url") or "", im.get("width") or 0, im.get("height") or 0
        if "affiche" in url.rsplit("/", 1)[-1].lower() and h >= 1.1 * w > 0:
            return url
    return None


ORG = [   # poster on the race's own pages (organiser or registration platform)
    (r"sportpro\.re/", r"""(?:https?://www\.sportpro\.re/|/)?res/images/Affiches/[^"'<>\s]+?\.(?:jpe?g|png|webp)"""),
    (r"chronometrage\.com/events/", r"""https://media\.dag-system\.com/[^"'<>\s]+?\.(?:jpe?g|png|webp)"""),
    (r"topchrono\.run/", r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)"""),
    (r"klikego\.com/", r"""https?://[^"'<>\s]*affiche[^"'<>\s]*?\.(?:jpe?g|png|webp)"""),
]


def find_org(r):
    """poster URL found on the race's own pages, or None (ignores Sportpro's « _defaut » placeholder)"""
    for u in dict.fromkeys(x for x in (r.get("fiche"), r.get("inscription"), r.get("page")) if x):
        for site, pat in ORG:
            if not re.search(site, u):
                continue
            try:
                page = get(u)
            except Exception:
                continue
            for m in re.finditer(pat, page, re.I):
                img = html.unescape(m.group(1) if m.groups() else m.group(0))
                if "_defaut" in img.lower() or "logo" in img.rsplit("/", 1)[-1].lower():
                    continue
                return urllib.parse.urljoin(u, img)
    return None


def trim_white(im):
    """Poster saved on an A4 page with white bands around it (12/12/2026): crop the bands so the poster fills its
    thumbnail. Only when each cut side is at least 3 % and the poster stays portrait (a logo on white is left as is)."""
    from PIL import Image, ImageChops
    mask = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L").point(lambda v: 255 if v > 22 else 0)
    bb = mask.getbbox()
    if not bb:
        return im
    l, t, r, b = bb
    w, h = r - l, b - t
    side = min(l, im.width - r) >= .03 * im.width or min(t, im.height - b) >= .03 * im.height
    if not side or not (1.15 <= h / w <= 2.2):
        return im
    return im.crop(bb)


def stem_for(r, im):
    """file name of a poster (15/12/2026): the race id for a first poster; a NEW name when a poster is replaced
    (provisional logo, screenshot, admin upload), else browsers and Cloudflare keep showing the old image up to 24 h"""
    import hashlib
    old = r.get("poster") or ""
    if not old and not os.path.exists(f"posters/{r['id']}.webp"):
        return r["id"]
    return f"{r['id']}-{hashlib.sha1(im.tobytes()).hexdigest()[:6]}"


def drop_old(r, keep):
    """remove the files of the replaced poster (never the new ones)"""
    for f in {r.get("poster"), r.get("poster_lg"), r.get("poster_xs")}:
        if f and f.startswith("posters/") and f not in keep and os.path.exists(f):
            os.remove(f)


def main(today, now):
    from PIL import Image
    data = json.load(open("data.json"))
    try:
        ov = json.load(open("state/overrides.json"))
        locked = {k: set(v.get("fields", [])) for k, v in ov.get("overrides", {}).items() if isinstance(v, dict)}
    except Exception:
        locked = {}
    try:
        tried = json.load(open("state/posters.json"))
    except Exception:
        tried = {}
    changed, added = False, []
    # posters uploaded in the admin page (posters/in/<id>.jpg|png): converted to the site's sizes, then removed
    for r in data["races"]:
        for ext in ("jpg", "png"):
            src = f"posters/in/{r['id']}.{ext}"
            if not os.path.exists(src):
                continue
            try:
                from PIL import ImageOps
                im = ImageOps.exif_transpose(Image.open(src))
                if im.mode in ("RGBA", "LA", "P"):
                    im = im.convert("RGBA")
                    bg = Image.new("RGB", im.size, "white")
                    bg.paste(im, mask=im.split()[-1])
                    im = bg
                else:
                    im = im.convert("RGB")
                im = trim_white(im)
                st = stem_for(r, im)
                new = (f"posters/{st}.webp", f"posters/{st}_lg.webp")
                for name, width, q in ((new[0], 420, 78), (new[1], 1100, 82)):
                    k = min(1, width / im.width)
                    im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(name, "WEBP", quality=q)
                drop_old(r, new)
                r.update(poster=new[0], poster_lg=new[1])
                r.pop("affiche_capture", None)
                r.pop("poster_xs", None)   # redrawn below
                changed = True
                print(f"affiche {r['id']} : affiche déposée dans l'admin")
            except Exception as e:
                print(f"affiche {r['id']} : image déposée illisible ({e.__class__.__name__})")
            os.remove(src)
    for r in data["races"]:
        cap = bool(r.get("affiche_capture"))   # poster taken from a screenshot (Facebook…): replaced by the organiser's own as soon as found
        if r.get("hidden") or (r.get("fin") or r["date"]) < today or (r.get("poster") and not cap) or (r.get("source") == "utoi" and not cap):
            continue
        if re.search(r"utoi", (r.get("inscription") or "") + (r.get("org") or ""), re.I):
            continue
        if {"poster", "poster_lg", "affiche"} & locked.get(r["id"], set()):
            continue
        if tried.get(r["id"], "") > (now - dt.timedelta(hours=24)).isoformat():
            continue
        tried[r["id"]] = now.isoformat(timespec="minutes")
        url, org = find_org(r), True
        if not url and not cap:   # a screenshot is only replaced by a poster from the organiser's or platform's own page
            url, org = find(r), False
        if not url:
            continue
        try:
            im = Image.open(io.BytesIO(get(url, raw=True)))
            im.load()
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, "white")
                bg.paste(im, mask=im.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
            if im.width > 4 * im.height or (org and min(im.size) < 300):   # banner, or icon-sized image
                continue
            im = trim_white(im)
            st = stem_for(r, im)
            new = (f"posters/{st}.webp", f"posters/{st}_lg.webp")
            for name, width, q in ((new[0], 420, 78), (new[1], 1100, 82)):
                k = min(1, width / im.width)
                im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(name, "WEBP", quality=q)
        except Exception as e:
            print(f"affiche {r['id']} : image illisible ({e.__class__.__name__})")
            continue
        drop_old(r, new)
        r.update(affiche=url, poster=new[0], poster_lg=new[1])
        if cap:
            r.pop("affiche_capture", None); r.pop("poster_xs", None)   # the small thumbnail is redrawn from the new poster below
            print(f"affiche {r['id']} : capture remplacée par l'affiche de l'organisateur")
        tried.pop(r["id"], None)
        changed = True
        added.append(r["nom"])
    # 256 px thumbnail for the list (84 px column, sharp on every iPhone; 160 px until 23/12/2026), every poster, also the ones added by hand
    for r in data["races"]:
        src = r.get("poster_lg") or r.get("poster") or ""
        if not re.fullmatch(r"posters/[a-z0-9-]+(?:_lg)?\.webp", src) or not os.path.exists(src):
            continue
        xs = re.sub(r"(?:_lg)?\.webp$", "_xs.webp", src)   # named after the poster: a new poster gets a new thumbnail name
        try:
            im = Image.open(src)
            if r.get("poster_xs") == xs and os.path.exists(xs) and Image.open(xs).width >= min(XS, im.width):
                continue
            im = im.convert("RGB")
            k = min(1, XS / im.width)
            im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).save(xs, "WEBP", quality=70, method=6)
            if r.get("poster_xs") != xs:
                r["poster_xs"] = xs
                changed = True
        except Exception as e:
            print(f"vignette {r['id']} : {e.__class__.__name__}")
    tried = {k: v for k, v in tried.items() if v > (now - dt.timedelta(days=7)).isoformat()}
    json.dump(tried, open("state/posters.json", "w"), ensure_ascii=False, indent=0, sort_keys=True)
    if changed:
        json.dump(data, open("data.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"affiches ajoutées : {', '.join(added) if added else 'aucune'}")


if __name__ == "__main__":
    try:
        n = dt.datetime.now(dt.timezone(dt.timedelta(hours=4)))
        main(n.date().isoformat(), n)
    except Exception as e:
        print(f"affiches non traitées ({e.__class__.__name__}: {e})")
    sys.exit(0)
