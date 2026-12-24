#!/usr/bin/env python3
"""Photos aériennes des cartes du site (24/12/2026).

1. Fiches des courses : mm/photo/<x>_<y>_<l>_{700,1200}.webp. Une photo par parcours (ou par lieu de départ quand il n'y a pas
   de tracé), au cadre exact que calcule mmBox() dans l'application : le nom du fichier est ce cadre, en dixièmes d'unité de
   carte. Un tracé qui change donne donc un autre nom, et l'application garde la carte dessinée tant que la photo n'existe pas.
   Lancé par tools/profiles.py (mise à jour horaire) : seulement les photos qui manquent, quelques-unes par passage.
2. Carte de l'accueil et carte plein écran d'une course : tiles/p1_<ligne>_<colonne>.webp (grille de 2 x 2, 65 m par point : l'île
   entière sur un téléphone), p2_… (4 x 4, 32 m), p3_… (8 x 8, 16 m) et p4_… (16 x 16, 8 m).
   À refaire seulement quand l'IGN change ses photos : python3 tools/photos_carte.py ile

Source : BD ORTHO de l'IGN (licence ouverte Etalab 2.0), par le service WMS de la Géoplateforme, dans la projection de la carte.
Au large (de 700 à 1 300 m de la côte), la photo se fond dans le bleu de la carte (ocean.webp) ; plus près, là où l'IGN n'a pas de
photo, le bleu voisin est prolongé. Les ombres des ravines sont éclaircies.
"""
import io
import json
import math
import os
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import net

net.SLOW["data.geopf.fr"] = .2     # service fait pour ça (40 demandes par seconde permises)
W, H, LON0, LON1, LAT0, LAT1 = 1100, 1013, 55.205, 55.845, -21.405, -20.855   # MAP dans index.html
UNITE = 60.4                       # mètres par unité de carte
DOSSIER = "mm/photo"
TAILLES = ((700, 62), (1200, 56))  # largeur, qualité
OCEAN, MER = (8, 60, 90), (12, 52, 110)   # la mer de la carte (ocean.webp) ; la mer de l'IGN, faute de voisine
MIN_TRACE, MIN_LIEU = 22, 40       # taille minimale du sujet, comme PHMIN dans index.html
_fondu = []                        # masques de la côte, faits une fois


def cadre(pts, ll):
    """même calcul que mmBox(pts, r, 16 / 9, 1) dans l'application"""
    a = 16 / 9
    p = lambda la, lo: ((lo - LON0) / (LON1 - LON0) * W, (LAT1 - la) / (LAT1 - LAT0) * H)
    xy = [p(q[0], q[1]) for q in pts] if pts else [p(*ll)]
    x0, x1, y0, y1 = min(q[0] for q in xy), max(q[0] for q in xy), min(q[1] for q in xy), max(q[1] for q in xy)
    w, h = max(x1 - x0, MIN_TRACE if pts else MIN_LIEU) * 1.18, max(y1 - y0, MIN_TRACE if pts else MIN_LIEU / a) * 1.18
    if w / h < a:
        w = h * a
    else:
        h = w / a
    return (x0 + x1) / 2 - w / 2, (y0 + y1) / 2 - h / 2, w, h


def cle(bx):
    return "_".join(str(math.floor(v * 10 + .5)) for v in bx[:3])


def cadres(d):
    """{clé: cadre} de toutes les cartes que les fiches peuvent montrer"""
    out = {}
    for r in d["races"]:
        if r.get("hidden"):
            continue
        g, tr = (d.get("gpx") or {}).get(r["id"]), []
        if g:
            try:
                tr = json.load(open(g["file"]))["tracks"] if g.get("file") else [g]
            except Exception:
                tr = []
        L = [cadre(t["pts"], None) for t in tr if t.get("pts")] or ([cadre(None, r["ll"])] if r.get("ll") else [])
        for bx in L:
            out[cle(bx)] = bx
    return out


# ---------- fabrication d'une photo ----------
def demander(x0, y0, x1, y1, w, h):
    from PIL import Image
    lon, lat = lambda v: LON0 + v / W * (LON1 - LON0), lambda v: LAT1 - v / H * (LAT1 - LAT0)
    q = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS="ORTHOIMAGERY.ORTHOPHOTOS", STYLES="", CRS="CRS:84", WIDTH=w, HEIGHT=h,
             FORMAT="image/jpeg", BBOX=f"{lon(x0):.7f},{lat(y1):.7f},{lon(x1):.7f},{lat(y0):.7f}")
    for essai in range(3):
        try:
            b = net.urlopen("https://data.geopf.fr/wms-r?" + urllib.parse.urlencode(q), timeout=40, cap=12_000_000).read()
            if b[:2] != b"\xff\xd8":
                raise ValueError("réponse de l'IGN : " + b[:120].decode("utf-8", "replace"))
            return Image.open(io.BytesIO(b)).convert("RGB")
        except net.Backoff:
            raise
        except Exception:
            if essai == 2:
                raise
            time.sleep(4 * (essai + 1))


def masque(n, bx, taille):
    """n = 0 : part de la photo gardée en chaque point (255 à terre et jusqu'à 700 m de la côte, 0 au-delà de 1 300 m) ; n = 1 : la mer"""
    from PIL import Image, ImageChops, ImageFilter
    if not _fondu:
        t = Image.open("relief.webp").convert("RGBA").getchannel("A").resize((W * 2, H * 2)).point(lambda v: 255 if v > 90 else 0)
        c = Image.new("L", (W + 200, H + 200)); c.paste(t.resize((W, H), Image.BOX).point(lambda v: 255 if v > 90 else 0), (100, 100))
        for _ in range(2):   # la terre élargie d'environ 1 000 m, en gardant des angles ronds
            c = c.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(2.2)).point(lambda v: 255 if v > 20 else 0)
        m = Image.new("L", (W * 2 + 400, H * 2 + 400), 255); m.paste(ImageChops.invert(t), (200, 200))
        _fondu.extend([(c.filter(ImageFilter.GaussianBlur(2.6)), 1), (m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1)), 2)])
    (c, z), (x, y, w, h) = _fondu[n], bx
    return c.transform(taille, Image.AFFINE, (w / taille[0] * z, 0, (x + 100) * z, 0, h / taille[1] * z, (y + 100) * z), Image.BICUBIC, fillcolor=255 * n)


def quadrillage(bx, taille):
    """les dalles de l'IGN (1 km de côté, en UTM 40 sud) dans l'image : {(est, nord): ((x, y) du coin)}"""
    a, e2, k0 = 6378137.0, 0.00669438, .9996
    def ll(e, n):   # UTM 40 sud -> longitude, latitude
        x, m = e - 500000, (n - 1e7) / k0
        mu = m / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64)); e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
        p = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + 21 * e1 ** 2 / 16 * math.sin(4 * mu) + 151 * e1 ** 3 / 96 * math.sin(6 * mu)
        ep = e2 / (1 - e2); c, t = ep * math.cos(p) ** 2, math.tan(p) ** 2; q = 1 - e2 * math.sin(p) ** 2; n1, r1 = a / math.sqrt(q), a * (1 - e2) / q ** 1.5; d = x / (n1 * k0)
        la = p - n1 * math.tan(p) / r1 * (d ** 2 / 2 - (5 + 3 * t + 10 * c - 4 * c ** 2 - 9 * ep) * d ** 4 / 24)
        return 57 + math.degrees((d - (1 + 2 * t + c) * d ** 3 / 6) / math.cos(p)), math.degrees(la)
    out = {}
    for e in range(300, 390):
        for n in range(7625, 7705):
            lo, la = ll(e * 1000, n * 1000)
            out[e, n] = (((lo - LON0) / (LON1 - LON0) * W - bx[0]) / bx[2] * taille[0], ((LAT1 - la) / (LAT1 - LAT0) * H - bx[1]) / bx[3] * taille[1])
    return out


def brut(bx, larg):
    """la photo au cadre bx, deux fois plus grande que demandé (à 9 m par point au plus : au-delà, l'IGN sert une autre photo, rosée) ;
    rien n'est demandé là où tout est au large"""
    from PIL import Image
    x, y, w, h = bx
    px = max(larg * 2, math.ceil(w * UNITE / 9)); n = math.ceil(px / 2000); tw = math.ceil(px / n)
    hh = tw * n * h / w; m = math.ceil(hh / 2000); th = math.ceil(hh / m)
    im = Image.new("RGB", (tw * n, th * m), (255, 255, 255))
    M = [(i, j, (x + w * i / n, y + h * j / m, w / n, h / m)) for i in range(n) for j in range(m)]
    M = [q for q in M if masque(0, q[2], (60, 60)).getextrema()[1] > 2]
    with ThreadPoolExecutor(4) as T:
        for (i, j, _), t in zip(M, T.map(lambda q: demander(q[2][0], q[2][1], q[2][0] + q[2][2], q[2][1] + q[2][3], tw, th), M)):
            im.paste(t, (i * tw, j * th))
    return im


def mer(im, bx):
    """près de la côte, là où l'IGN n'a pas de photo (des dalles blanches, et de fins traits entre deux dalles) : le bleu voisin est prolongé"""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageMath
    L = ImageMath.lambda_eval
    eau = masque(1, bx, im.size)
    if eau.getextrema()[1] < 200:
        return im
    mini = ImageChops.darker(ImageChops.darker(*im.split()[:2]), im.split()[2])
    bleu = lambda q: L(lambda e: e["convert"](((e["b"] > e["r"] + 38) & (e["b"] > e["g"] + 16) & (e["r"] < 62)) * 255, "L"), r=q.split()[0], g=q.split()[1], b=q.split()[2])
    G = quadrillage(bx, im.size); vide, trait = Image.new("L", im.size), Image.new("L", im.size); dv, dt = ImageDraw.Draw(vide), ImageDraw.Draw(trait)
    dans = lambda *q: max(p[0] for p in q) > 0 and min(p[0] for p in q) < im.width and max(p[1] for p in q) > 0 and min(p[1] for p in q) < im.height
    for (e, n), so in G.items():
        se, no, ne = G.get((e + 1, n)), G.get((e, n + 1)), G.get((e + 1, n + 1))
        if not (se and no and ne) or not dans(so, se, no, ne):
            continue
        for q in (se, no):
            dt.line([so, q], fill=255, width=5)
        b = [max(0, round(max(so[0], no[0]) + 1)), max(0, round(max(no[1], ne[1]) + 1)), min(im.width, round(min(se[0], ne[0]))), min(im.height, round(min(so[1], se[1])))]
        if b[2] <= b[0] or b[3] <= b[1]:
            continue
        r = [8 if b[k + 2] - b[k] > 40 else 0 for k in (0, 1)]   # le tour d'une dalle blanche est grisé par la compression
        h = mini.crop((b[0] + r[0], b[1] + r[1], b[2] - r[0], b[3] - r[1])).histogram()
        if sum(h[247:]) > .85 * sum(h):
            dv.polygon([so, se, ne, no], fill=255)
    clair_ = ImageChops.subtract(mini, mini.filter(ImageFilter.MedianFilter(9))).point(lambda v: 255 if v > 9 else 0)   # plus clair que ses voisins : un trait
    trait = ImageChops.darker(ImageChops.darker(trait, clair_), eau.point(lambda v: 255 if v > 200 else 0)).filter(ImageFilter.MaxFilter(5))
    p = im.resize((max(8, im.width // 4), max(8, im.height // 4)), Image.BOX)
    if vide.getextrema()[1] or trait.getextrema()[1]:
        trou = ImageChops.lighter(vide.filter(ImageFilter.MaxFilter(13)), trait)
        plein = lambda q, t: ImageChops.darker(q, ImageChops.invert(t.resize(p.size, Image.BOX)).point(lambda v: 255 if v == 255 else 0))
        ok = plein(ImageChops.darker(eau.resize(p.size, Image.BOX).point(lambda v: 255 if v > 250 else 0), p.convert("L").point(lambda v: 255 if v < 190 else 0)), trou)   # la mer voisine, sans l'écume
        P = [L(lambda e: e["float"](e["m"]) / 255, m=ok)]
        C = [[L(lambda e: e["float"](e["c"]) * e["w"], c=c, w=P[0]) for c in p.split()]]
        while min(P[-1].size) > 3:   # de plus en plus petit…
            t = tuple(max(1, v // 2) for v in P[-1].size)
            C.append([c.resize(t, Image.BOX) for c in C[-1]]); P.append(P[-1].resize(t, Image.BOX))
        U = [L(lambda e: e["c"] / (e["w"] + 1e-6) * (e["w"] > 1e-4) + m * (e["w"] <= 1e-4), c=c, w=P[-1]) for c, m in zip(C[-1], MER)]
        for c3, w1 in list(zip(C, P))[-2::-1]:   # …puis on remonte : un point sans mer connue prend la couleur de l'étage d'en dessous
            a = L(lambda e: e["min"](e["w"] * 4, 1.0), w=w1)
            U = [L(lambda e: e["a"] * (e["c"] / (e["w"] + 1e-6)) + (1 - e["a"]) * e["u"], a=a, c=c, w=w1, u=u.resize(w1.size, Image.BICUBIC)) for c, u in zip(c3, U)]
        fond = Image.merge("RGB", [u.convert("L") for u in U]).filter(ImageFilter.GaussianBlur(2)).resize(im.size, Image.BICUBIC)
        im = Image.composite(fond, im, trou.filter(ImageFilter.GaussianBlur(3)))
    # le bleu profond tire vers celui de la carte : pas de liseré vif le long de la côte (le lagon, turquoise, garde sa couleur)
    b = ImageChops.darker(bleu(im.resize(p.size, Image.BOX)).filter(ImageFilter.GaussianBlur(2)).resize(im.size, Image.BICUBIC), eau).point(lambda v: round(v * .45))
    return Image.composite(Image.new("RGB", im.size, (3, 38, 62)), im, b)


def clair(im):
    from PIL import ImageEnhance
    f = [round(255 * min(1, (v / 255) ** .74 * 1.02)) for v in range(256)]
    return ImageEnhance.Color(im.point(f * 3)).enhance(1.12)


def photo(bx, larg, haut=None):
    """la photo d'un cadre et sa transparence (au large). Faite avec une marge autour : les dalles coupées par le bord se reconnaissent mieux"""
    from PIL import Image
    haut, m = haut or round(larg * bx[3] / bx[2]), round(larg * .03)
    mx, my = bx[2] * m / larg, bx[3] * m / haut
    b2, t2 = (bx[0] - mx, bx[1] - my, bx[2] + 2 * mx, bx[3] + 2 * my), (larg + 2 * m, haut + 2 * m)
    im = clair(mer(brut(b2, t2[0]), b2)).resize(t2, Image.LANCZOS).crop((m, m, m + larg, m + haut))
    return im, masque(0, bx, im.size)


def faire(k, bx):
    from PIL import Image
    im, a = photo(bx, TAILLES[-1][0])
    im = Image.composite(im, Image.new("RGB", im.size, OCEAN), a)
    os.makedirs(DOSSIER, exist_ok=True)
    for w, q in TAILLES:
        t = f"{DOSSIER}/.{k}_{w}.webp"
        im.resize((w, round(w * im.height / im.width)), Image.LANCZOS).save(t, "WEBP", quality=q, method=6)
        os.replace(t, f"{DOSSIER}/{k}_{w}.webp")


def ile(q=((2, 1, 2048, 56), (3, 2, 1024, 52), (4, 4, 512, 50))):
    """les carreaux de la carte de l'accueil, par blocs de 4 x 4 ; chaque carreau déborde de 2 points à droite et en bas (pas de fil entre deux).
    Affiche la liste des carreaux qui existent, à recopier dans index.html (PHT) : une ligne par rangée, en base 16"""
    from PIL import Image
    L = {z: [0] * 2 ** z for z, *_ in q}
    for bi in range(4):
        for bj in range(4):
            bx = (W / 4 * bj, H / 4 * bi, W / 4 * 2056 / 2048, H / 4 * 1896 / 1888)
            if masque(0, bx, (80, 80)).getextrema()[1] < 3:
                continue
            im, a = photo(bx, 2056, 1896); im = Image.composite(im, Image.new("RGB", im.size, OCEAN), a.point(lambda v: 255 if v else 0))
            for z, n, px, qz in q:
                for i in range(n):
                    for j in range(n):
                        h, r = px * 472 // 512, px // 512; c = (j * px, i * h, j * px + 514 * r, i * h + 474 * r)
                        A = a.crop(c).resize((514, 474), Image.BOX); lo, hi = A.getextrema()
                        if hi < 3:
                            continue
                        t = im.crop(c).resize((514, 474), Image.LANCZOS)
                        if lo < 252:
                            t.putalpha(A)
                        I, J = bi * n + i, bj * n + j; L[z][I] |= 1 << J
                        t.save(f"tiles/p{z}_{I}_{J}.webp", "WEBP", quality=qz, alpha_quality=60, method=6)
            print("bloc", bi, bj, flush=True)
    L[1] = entiere()
    print(json.dumps({z: "".join(f"{v:0{math.ceil(2 ** z / 4)}x}" for v in l) for z, l in sorted(L.items())}))


def entiere(q=60):
    """le premier niveau (2 x 2), réduit à partir des carreaux p2"""
    from PIL import Image
    M = Image.new("RGBA", (2 * 1024 + 4, 2 * 944 + 4), (*OCEAN, 0)); L = [0, 0]
    for i in range(4):
        for j in range(4):
            if os.path.exists(f"tiles/p2_{i}_{j}.webp"):
                M.paste(Image.open(f"tiles/p2_{i}_{j}.webp").convert("RGBA"), (j * 512, i * 472))
    # réduction en tenant compte de la transparence : un point au large ne grise pas la côte
    a = M.getchannel("A"); im = Image.composite(M.convert("RGB"), Image.new("RGB", M.size, OCEAN), a.point(lambda v: 255 if v else 0))
    for i in range(2):
        for j in range(2):
            c = (j * 1024, i * 944, j * 1024 + 1028, i * 944 + 948)
            t = im.crop(c).resize((514, 474), Image.LANCZOS); t.putalpha(a.crop(c).resize((514, 474), Image.BOX))
            t.save(f"tiles/p1_{i}_{j}.webp", "WEBP", quality=q, alpha_quality=70, method=6); L[i] |= 1 << j
    return L


def main(max_=8):
    d = json.load(open("data.json"))
    K = cadres(d)
    ici = set(os.listdir(DOSSIER)) if os.path.isdir(DOSSIER) else set()
    manque = [k for k in sorted(K) if any(f"{k}_{w}.webp" not in ici for w, _ in TAILLES)]
    n = 0
    for k in manque[:max_]:
        try:
            faire(k, K[k]); n += 1
        except Exception as e:
            print(f"photo {k} : {e.__class__.__name__} {e}")
            if isinstance(e, net.Backoff):
                break
    # une photo qui ne sert plus (course passée, tracé refait) est retirée ; jamais plus de la moitié d'un coup
    vieux = [f for f in ici if not f.startswith(".") and f.rsplit("_", 1)[0] not in K]
    if K and len(vieux) <= max(6, len(ici) // 2):
        for f in vieux:
            os.remove(f"{DOSSIER}/{f}")
    if n or manque or vieux:
        print(f"photos des cartes : {n} faites, {len(manque) - n} à faire, {len(vieux)} retirées")


if __name__ == "__main__":
    try:
        ile() if sys.argv[1:2] == ["ile"] else main(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
    except Exception as e:
        print(f"photos des cartes non faites ({e.__class__.__name__}: {e})")
    sys.exit(0)
