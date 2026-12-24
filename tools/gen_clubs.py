#!/usr/bin/env python3
"""Clubs péi : les liens entre courses et clubs, la page de l'annuaire et une page par club (clubs/<id>/index.html).

Appelé par gen_pages.py à chaque construction (toutes les heures) : tout suit data.json et clubs.json.
- clubs/liens.json : course -> clubs (et l'inverse), pour /clubs/lien.js, qui relie l'organisateur d'une course à son club.
  Une course est à un club si son organisateur (« org ») cite le club (nom, nom complet ou alias), ou si son nom est dans les « courses » du club.
- clubs/courses.json : les courses de chaque club, prêtes à écrire (jour, lieu, distances, état des inscriptions), pour la fiche ouverte depuis la liste.
- clubs/logos/<clé>.webp (160 px) et <clé>_s.webp (104 px) : un fichier par logo, découpé dans la planche clubs/logos.webp (que l'admin utilise) quand elle change :
  la page ne charge que les logos qu'on voit.
- clubs/index.html : la liste des clubs y est écrite, telle qu'on la voit ; /clubs/annuaire.js ne fait que la filtrer.
- clubs/<id>/index.html : la même page, avec la fiche du club déjà ouverte et écrite dedans (titre, description, adresse, données
  structurées du club). On la voit avant que le script démarre, elle se lit aussi sans JavaScript.
  La fiche est dessinée ici et dans annuaire.js (fiche()) : si l'un change, changer l'autre.
Renvoie les liens, pour que gen_pages.py nomme le club sur les pages des courses."""
import hashlib, html, json, os, re, shutil, sys, unicodedata

SITE = "https://dossardpei.re"
MARK = "<!-- page club (tools/gen_clubs.py) -->"
esc = lambda s: html.escape(str(s or ""), quote=True)


def fold(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def same_race(course, race_name):
    sw = lambda x: " ".join(w for w in x.split() if w not in ("de", "du", "des", "la", "le", "les", "l", "d", "et"))
    a, b = sw(fold(re.sub(r"\(.*?\)", "", course))), sw(fold(race_name))
    if len(a) < 6 or len(b) < 6:
        return False
    a, b = a.replace("trans ", "trans"), b.replace("trans ", "trans")
    return a == b or f" {a} " in f" {b} " or f" {b} " in f" {a} "


def links(clubs, races):
    by_race, by_club = {}, {}
    for r in sorted(races, key=lambda r: r["date"]):
        org = f" {fold(r.get('org'))} "
        for c in clubs:
            names = [c["nom"], c.get("complet")] + list(c.get("alias") or [])
            hit = any(len(fold(n)) >= 3 and f" {fold(n)} " in org for n in names if n)
            hit = hit or any(same_race(x, r["nom"]) for x in c.get("courses", []))
            if hit:
                by_race.setdefault(r["id"], []).append(c["id"])
                by_club.setdefault(c["id"], []).append(r)
    out_clubs = {}
    for cid, rs in by_club.items():
        c = next(x for x in clubs if x["id"] == cid)
        autres = [x for x in c.get("courses", []) if not any(same_race(x, r["nom"]) for r in rs)]
        out_clubs[cid] = {"r": [[SLUG.get(r["id"], r["id"]), r["nom"], r["date"]] for r in rs], "autres": autres}   # [0] = address of the race page (S3)
    return {"courses": by_race, "clubs": out_clubs, "noms": {c["id"]: c["nom"] for c in clubs if c["id"] in by_club}}


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def date_fr(s):
    y, m, d = (int(x) for x in s.split("-"))
    return f"{d} {MOIS[m - 1]} {y}"


KIND = {"Athlétisme": "club d’athlétisme", "Athlé + trail": "club d’athlétisme et de trail", "Trail": "club de trail",
        "Trail + rando": "club de trail et de randonnée", "Multisport": "club multisport"}


def a_lieu(commune):
    b = re.sub(r"\s*\(.*$", "", commune)
    for art, rep in (("Le ", "au "), ("Les ", "aux ")):
        if b.startswith(art): return rep + b[len(art):]
    return "à " + b


def club_page(tpl, c, lk):
    url = f"{SITE}/clubs/{c['id']}/"
    full = c.get("complet") or ""
    kind = KIND.get(c["type"], "club")
    # short enough not to be cut in results (70 characters): the full name stays in the H1 block and the description
    title = f"{c['nom']} : {kind} {a_lieu(c['commune'])} – Clubs péi"
    if len(title) > 70: title = title.rsplit(" – ", 1)[0]
    if len(title) > 70: title = f"{c['nom']} : club {a_lieu(c['commune'])}"
    bits = [x for x in ("adresse" if c.get("adresse") or c.get("entrainement") else "", "contact" if c.get("tel") or c.get("mail") else "", "site" if c.get("site") else "") if x]
    desc = f"{c['nom']}{' (' + full + ')' if full and fold(full) != fold(c['nom']) else ''}, {kind} {a_lieu(c['commune'])} ({c['secteur']}, La Réunion)"
    desc += (" : " + ", ".join(bits) + (" et courses organisées." if lk else ".")) if bits else (" : courses organisées et infos du club." if lk else ".")
    same = [x for x in [c.get("site")] + [r["url"] for r in c.get("reseaux", [])] if x]
    ld = {"@context": "https://schema.org", "@type": "SportsClub", "name": c["nom"], "url": url,
          "sport": {"Athlétisme": "Athlétisme", "Trail": "Trail", "Athlé + trail": "Athlétisme et trail", "Trail + rando": "Trail et randonnée", "Multisport": "Multisport"}.get(c["type"], c["type"]),
          "address": {"@type": "PostalAddress", "addressLocality": re.sub(r"\s*\(.*$", "", c["commune"]), "addressRegion": "La Réunion", "addressCountry": "FR",
                      **({"streetAddress": c["adresse"]} if c.get("adresse") else {})}}
    if full: ld["alternateName"] = full
    if same: ld["sameAs"] = same
    if c.get("tel"): ld["telephone"] = c["tel"]
    if c.get("mail"): ld["email"] = c["mail"]
    if c.get("ffa"): ld["memberOf"] = {"@type": "SportsOrganization", "name": "Fédération française d'athlétisme"}
    ldj = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    lead = f"{c['nom']}{' (' + full + ')' if full and fold(full) != fold(c['nom']) else ''} est un {kind} {a_lieu(c['commune'])}, {('dans l’' if c['secteur'][:1] in 'AEIOU' else 'dans le ') + c['secteur']} de La Réunion"
    lead += (", affilié à la FFA." if c.get("ffa") else ".")
    if c.get("entrainement"): lead += f" Lieu d’entraînement : {c['entrainement']}."
    if c.get("jeunes"): lead += " Section jeunes (annuaire FFA)."
    nr = len((lk or {}).get("p", []))
    if nr: lead += f" {nr} course{'s' if nr > 1 else ''} organisée{'s' if nr > 1 else ''} à venir sur Dossard Péi."
    static = (f'<dialog class="dlg pre" id="dclub" open aria-labelledby="club-n">{fiche_html(c, lk, "h1")}</dialog>\n'
              f'<section class="cfiche" aria-label="Résumé"><p>{esc(lead)}</p><p><a href="/clubs/">Tous les clubs de La Réunion</a>, <a href="/">toutes les courses de La Réunion</a></p></section>\n')
    p = tpl
    p = re.sub(r"<title>.*?</title>", f"<title>{esc(title)}</title>", p, flags=re.S)
    p = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(desc)}">', p)
    p = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', p)
    p = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', p)
    p = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(c["nom"])} – Clubs péi">', p)
    p = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(desc)}">', p)
    p = p.replace("</head>", f'<script type="application/ld+json">{ldj}</script>\n{MARK}\n</head>', 1)
    p = p.replace(VIDE, static, 1).replace("</head>", SANS_JS_FICHE + "\n</head>", 1)
    # un seul <h1> par page : le nom du club ; le grand titre « Clubs péi » devient un <div> dessiné pareil
    p = p.replace("<h1>Clubs péi</h1>", '<div class="bh">Clubs péi</div>', 1)
    return p


# ---------------------------------------------------------------- dessin : les mêmes classes que l'accueil (assets/app.….css) et clubs/annuaire.css
VIDE = '<!--fiche--><dialog id="dclub" aria-labelledby="club-n"></dialog>'
TY = {"Athlé + trail": "mix", "Trail": "trail", "Trail + rando": "rando", "Multisport": "multi", "Athlétisme": "athle"}
JEUNES = {"u7": "moins de 7 ans", "u11": "7 à 10 ans", "u15": "11 à 14 ans"}
RES = {"fb": "Facebook", "ig": "Instagram", "strava": "Strava", "wa": "WhatsApp"}
PIC = {"tel": '<path d="M6.6 3.5h2.6l1.5 4-2 1.3a11 11 0 0 0 6.5 6.5l1.3-2 4 1.5v2.6a2 2 0 0 1-2 2A16.5 16.5 0 0 1 4.6 5.5a2 2 0 0 1 2-2z"/>',
       "mail": '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="m3.5 7 8.5 6.5L20.5 7"/>',
       "iti": '<path d="M12 21.5s7-6 7-11.7a7 7 0 1 0-14 0c0 5.7 7 11.7 7 11.7z"/><circle cx="12" cy="9.8" r="2.5"/>',
       "web": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.7 5.6 3.7 9s-1.2 6.4-3.7 9c-2.5-2.6-3.7-5.6-3.7-9S9.5 5.6 12 3z"/>',
       "shr": '<path d="M12 15V3M7 8l5-5 5 5M5 13v7h14v-7"/>'}
pic = lambda k: f'<svg viewBox="0 0 24 24" aria-hidden="true">{PIC[k]}</svg>'
# sans JavaScript : la fiche est un bloc ordinaire en haut de la page, suivie du résumé et de tous les clubs

SANS_JS_FICHE = ("<noscript><style>.dlg.pre{position:static;display:block;padding:0;background:none}.dlg.pre .dlg-panel{width:auto;max-width:1000px;max-height:none;margin:16px auto;box-shadow:none;overflow:visible}"
                 ".dlg-x,.ab-shr,.links,.hero2,header.top{display:none!important}.main{margin-top:24px}</style></noscript>")


def sigle(nom):
    """clubs sans logo : le sigle (« ACBP », « CA »), sinon les initiales"""
    m = re.match(r"[A-Z]{2,5}(?=\s|$)", nom)
    return m.group(0) if m else "".join(w[0] for w in re.sub(r"['’]", " ", nom).split()[:2]).upper()


def logo_html(c, cl, lazy=True):
    u = f'/clubs/logos/{esc(c.get("logo"))}'   # dans la liste (50 px) : 104 points, 160 sur les écrans les plus fins ; en tête de fiche : 160
    if c.get("logo"): return f'<span class="{cl}">' + (f'<img src="{u}_s.webp" srcset="{u}_s.webp 104w, {u}.webp 160w" sizes="50px" width="50" height="50" alt="" loading="lazy" decoding="async">' if lazy else f'<img src="{u}.webp" width="160" height="160" alt="" decoding="async">') + "</span>"
    t = sigle(c["nom"]); return f'<span class="{cl} ini{" s" if len(t) > 2 else ""}{" l" if len(t) > 3 else ""}" aria-hidden="true">{esc(t)}</span>'


def rang(c):
    """un club dans la liste (demande du 13/12/2026 : petit logo, nom, commune ; le reste est dans la fiche)"""
    return (f'<a class="rw crw" href="/clubs/{esc(c["id"])}/" data-club="{esc(c["id"])}">{logo_html(c, "clg")}<span class="rwt"><b>{esc(c["nom"])}</b>'
            f'<small><span>{esc(c["commune"])}<span class="nj">, {esc(c["type"])}</span></span></small></span></a>')


def lettre(nom):
    l = (fold(nom) or "#")[0].upper()
    return "0-9" if l.isdigit() else l


def liste_html(clubs):
    """(liste de A à Z, index des lettres : tout l'alphabet, en gris les lettres sans club)"""
    cle = lambda c: [fold(x) for x in re.split(r"\s+", c["nom"])]
    G = {}
    for c in sorted(clubs, key=lambda c: (lettre(c["nom"]) == "#", cle(c))): G.setdefault(lettre(c["nom"]), []).append(c)
    L = sorted(G, key=lambda l: (l == "#", l))
    return ("".join(f'<section class="lt" id="lettre-{l}"><h3>{l}</h3><div class="rwl">{"".join(rang(c) for c in G[l])}</div></section>' for l in L),
            '<nav class="az" aria-label="Aller à la lettre">' + "".join(f'<a href="#lettre-{l}"><span>{l}</span></a>' if l in G else f'<a role="link" aria-disabled="true"><span>{l}</span></a>'
                                                                    for l in [x for x in L if x < "A" and x != "#"] + [chr(65 + i) for i in range(26)] + [x for x in L if x == "#"]) + "</nav>")


def course_html(x):
    """une course du club, comme « Le même week-end » sur la page d'une course ; x : voir ligne_club() dans gen_pages.py"""
    sl, nom, jour, num, mois, com, k1, k2, etat, cl, disc = x
    km = "" if not k2 else f', <span class="nw">{"" if k1 == k2 else f"<b>{k1}</b> à "}<b>{k2}</b> km</span>'
    return (f'<a class="fmt autre" href="/course/{esc(sl)}/" style="--dc:var(--c-{disc});--on:{"var(--on-sun)" if disc == "relais" else "#fff"}"><div class="fmt-k"><small>{jour}</small><b{"" if num.isdigit() else " class=l"}>{num}</b>{mois}</div>'
            f'<div class="fmt-b"><h4>{esc(nom)}</h4><p class="fmt-i"><span class="nw">{esc(com)}</span>{km}</p>' + (f'<p class="fmt-e {cl}">{esc(etat)}</p>' if etat else "") + "</div></a>")


def bloc(a):
    """une adresse : quand la ligne est trop courte, on la coupe après une virgule (« Bourg-Murat », « 97418 La Plaine des Cafres » restent entiers)"""
    p = (a or "").split(", "); return " ".join((f"<span>{esc(x)}{v}</span>" if i else esc(x) + v) for i, x in enumerate(p) for v in ["," if i < len(p) - 1 else ""])


def tel_lien(t): return "tel:+262" + re.sub(r"^0", "", re.sub(r"\D", "", t))


def fiche_html(c, lk, H="h2"):
    """la fiche d'un club ; même dessin que fiche() dans clubs/annuaire.js"""
    r = (lk or {}).get("p", []); autres = (lk or {}).get("autres") if lk else c.get("courses", []); rs = c.get("reseaux", [])
    tels = [t.strip() for t in str(c.get("tel") or "").split("/") if t.strip()]; base = re.sub(r"\s*\(.*$", "", c["commune"])
    dest = c["adresse"] + ", La Réunion" if c.get("adresse") else f'{c["entrainement"]}, {base}, La Réunion' if c.get("entrainement") else ""
    b = lambda k, href, t, ext="": f'<a class="abtn ab-{k}" href="{esc(href)}"{ext}>{pic(k)}<span>{t}</span></a>'
    from urllib.parse import quote
    e = quote(dest, safe="!~*'()"); ext = ' target="_blank" rel="noopener"'
    row = (b("tel", tel_lien(tels[0]), "Appeler") if tels else "") + (b("mail", "mailto:" + c["mail"], "E-mail") if c.get("mail") else "") + \
          (f'<details class="agd"><summary class="abtn ab-iti">{pic("iti")}<span>Itinéraire</span></summary><div class="agm"><a href="https://www.google.com/maps/dir/?api=1&amp;destination={esc(e)}"{ext}>Google Maps</a><a href="https://waze.com/ul?q={esc(e)}&amp;navigate=yes"{ext}>Waze</a></div></details>' if dest else "") + \
          (b("web", c["site"], "Site", ext) if c.get("site") else "") + f'<button type="button" class="abtn ab-shr" data-share="{esc(c["id"])}">{pic("shr")}<span>Partager</span></button>'
    host = lambda u: re.sub(r"/$", "", re.sub(r"^https?://(www\.)?", "", u))
    L = [("Téléphone", "".join(f'<a href="{tel_lien(t)}">{esc(t)}</a>' for t in tels)), ("E-mail", f'<a href="mailto:{esc(c["mail"])}">{esc(c["mail"])}</a>' if c.get("mail") else ""),
         (c["siteLabel"] if c.get("site") and c.get("siteLabel") else "Site", f'<a href="{esc(c["site"])}"{ext}>{esc(host(c["site"]))}</a>' if c.get("site") else ""),
         ("Réseaux", "".join(f'<a href="{esc(x["url"])}"{ext}>{RES.get(x["t"], "Site")}</a>' for x in rs)), ("Adresse", bloc(c.get("adresse"))), ("Entraînement", esc(c.get("entrainement"))),
         ("Section jeunes", ", ".join(f"<span>{JEUNES[k] if i else JEUNES[k][0].upper() + JEUNES[k][1:]}</span>" for i, k in enumerate(k for k in c.get("jeunes") or [] if k in JEUNES)) + (" <small>(annuaire FFA)</small>" if c.get("jeunes") else ""))]
    if not r: L.append(("Courses organisées", ", ".join(esc(x) for x in autres)))
    dl = "".join(f'<div><dt>{esc(a)}</dt><dd>{v or "<i class=no aria-label=" + chr(34) + "non renseigné" + chr(34) + ">–</i>"}</dd></div>' for a, v in L)
    crs = "" if not r else f'<section><h3>{"Course organisée" if len(r) + len(autres) < 2 else "Courses organisées"}</h3><div class="epcs">{"".join(course_html(x) for x in r)}</div>' + (f'<p class="caussi">Aussi : {", ".join(esc(x) for x in autres)}</p>' if autres else "") + "</section>"
    full = c.get("complet") or ""
    return (f'<div class="dlg-panel fi wide club ty-{TY.get(c["type"], "mix")}" id="club" data-id="{esc(c["id"])}" tabindex="-1" autofocus><div class="dlg-bar" aria-hidden="true"><span{" class=l" if len(c["nom"]) > 18 else ""}>{esc(c["nom"])}</span></div>'
            f'<button type="button" class="dlg-x" data-close aria-label="Fermer">×</button><div class="dcols"><div class="dcl"><header class="fh ch">{logo_html(c, "cl2", False)}<div class="fh-t"><{H} class="fh-n" id="club-n">{esc(c["nom"])}</{H}>'
            + (f'<p class="fh-l">{esc(full)}</p>' if full else "") + f'<p class="fh-l">{esc(c["type"])}, {esc(c["commune"])}{"<br>Affilié FFA" if c.get("ffa") else ""}</p></div></header><div class="arow">{row}</div>'
            f'<div class="links"><button type="button" class="clk" data-maj="{esc(c["id"])}">Mettre à jour la fiche</button></div></div><div class="dcr"><div class="detail"><section><h3>Coordonnées</h3><dl class="cco">{dl}</dl></section>{crs}</div></div></div></div>')


def logos(J):
    """clubs/logos/<clé>.webp : découpés dans la planche clubs/logos.webp, seulement quand elle (ou sa table) change"""
    S = J["sprite"]; T = S["tile"]; cles = sorted({c["logo"] for c in J["clubs"] if c.get("logo") in S["pos"]}); d = "clubs/logos"; f = d + "/planche.txt"
    if not os.path.exists("clubs/logos.webp"): return
    sig = hashlib.sha1(open("clubs/logos.webp", "rb").read() + json.dumps([[k, S["pos"][k]] for k in cles]).encode()).hexdigest()
    if os.path.exists(f) and open(f).read().strip() == sig and all(os.path.exists(f"{d}/{k}{t}.webp") for k in cles for t in ("", "_s")): return
    from PIL import Image
    os.makedirs(d, exist_ok=True); im = Image.open("clubs/logos.webp").convert("RGB")
    for k in cles:
        x, y = S["pos"][k]; i = im.crop((x, y, x + T, y + T)); i.save(f"{d}/{k}.webp", "WEBP", quality=86, method=6); i.resize((104, 104), Image.LANCZOS).save(f"{d}/{k}_s.webp", "WEBP", quality=78, method=6)
    for n in os.listdir(d):
        if n.endswith(".webp") and re.sub(r"(_s)?\.webp$", "", n) not in cles: os.remove(f"{d}/{n}")
    open(f, "w").write(sig + "\n")


def version(p):
    return hashlib.sha1(open(p, "rb").read()).hexdigest()[:8]


def gabarit(clubs):
    """clubs/index.html : la liste du jour, l'index, le nombre de clubs et les feuilles et scripts à jour (le reste de la page ne change pas)"""
    p = open("clubs/index.html", encoding="utf-8").read(); L, az = liste_html(clubs)
    app = re.search(r'assets/app\.\w+\.css', open("index.html", encoding="utf-8").read())
    if app: p = re.sub(r'href="/assets/app[\w.]*\.css"', f'href="/{app.group(0)}"', p, count=1)
    for f in ("annuaire.css", "annuaire.js"): p = re.sub(rf'"/clubs/{re.escape(f)}[^"]*"', f'"/clubs/{f}?v={version("clubs/" + f)}"', p, count=1)
    p = re.sub(r'<div class="list" id="list">.*?</div><!--/liste-->', lambda m: f'<div class="list" id="list">{L}</div><!--/liste-->', p, count=1, flags=re.S)
    p = re.sub(r'<div id="azbox">.*?</div><!--/az-->', lambda m: f'<div id="azbox">{az}</div><!--/az-->', p, count=1, flags=re.S)
    return re.sub(r'<h2 id="ctit">[^<]*</h2>', f'<h2 id="ctit">{len(clubs)} clubs</h2>', p, count=1)


SLUG = {}   # race id -> permanent address, given by gen_pages.py (S3)


def main(data, slugs=None, ligne=None):
    """ligne(course) : une course du club prête à écrire, donnée par gen_pages.py (il sait lire l'état des inscriptions)"""
    global SLUG
    SLUG = slugs or {}
    if not os.path.exists("clubs/clubs.json") or not os.path.exists("clubs/index.html"):
        return {"courses": {}, "clubs": {}}
    J = json.load(open("clubs/clubs.json", encoding="utf-8")); clubs = J["clubs"]
    races = [r for r in data.get("races", []) if r.get("id") and r.get("date") and not r.get("hidden")]
    lk = links(clubs, races)
    def ecrit(p, t):
        if not os.path.exists(p) or open(p, encoding="utf-8").read() != t: open(p, "w", encoding="utf-8").write(t)
    ecrit("clubs/liens.json", json.dumps(lk, ensure_ascii=False, separators=(",", ":")))
    R = {r["id"]: r for r in races}; P = {}   # les courses de chaque club, prêtes à écrire
    for i, cs in lk["courses"].items():
        x = ligne(R[i]) if ligne else None
        if x: [P.setdefault(k, []).append((R[i]["date"], x)) for k in cs]
    for k, v in lk["clubs"].items(): v["p"] = [x for _, x in sorted(P.get(k, []), key=lambda t: t[0])]
    ecrit("clubs/courses.json", json.dumps({k: [v["p"], v["autres"]] for k, v in sorted(lk["clubs"].items())}, ensure_ascii=False, separators=(",", ":")))
    try: logos(J)
    except Exception as e: print(f"logos des clubs : {e}", file=sys.stderr)
    ok = [c for c in clubs if re.fullmatch(r"[a-z0-9-]+", c["id"])]
    tpl = gabarit(ok); ecrit("clubs/index.html", tpl)
    ids = set()
    for c in ok:
        ids.add(c["id"]); os.makedirs(f"clubs/{c['id']}", exist_ok=True)
        ecrit(f"clubs/{c['id']}/index.html", club_page(tpl, c, lk["clubs"].get(c["id"])))
    for d in os.listdir("clubs"):
        p = f"clubs/{d}/index.html"
        if d not in ids and os.path.isfile(p) and MARK in open(p, encoding="utf-8").read():
            shutil.rmtree(f"clubs/{d}")
    lk["ids"] = sorted(ids)
    return lk


if __name__ == "__main__":
    print("Lancer tools/gen_pages.py : il fait aussi les pages des clubs.")
