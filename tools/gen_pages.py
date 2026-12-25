#!/usr/bin/env python3
# (régénéré automatiquement par .github/workflows/course-pages.yml)
"""Generate one static page per race (course/<id>/index.html), its share image (og/<id>.jpg),
sitemap.xml and robots.txt from data.json. Run from the repository root.

The pages are light, readable on their own and indexable; the full app (map, track, profile)
stays at / and opens the same race with /#c-<id>."""
import hashlib, html, json, os, re, shutil, sys
import datetime as dt_mod
from datetime import date


def reu_today():
    """today in La Réunion (UTC+4): the runner's clock is UTC"""
    return (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).date()

SITE = "https://dossardpei.re"
HOME_TITLE = "Dossard Péi : toutes les courses à pied de La Réunion"
FIRST = {}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
DISC = {"trail": "Trail", "route": "Route", "marche": "Rando / marche", "cross": "Cross", "multisport": "Multisport",
        "relais": "Relais", "jeunes": "Jeunes", "autre": "Autre"}
MULTI = {"triathlon", "duathlon", "aquathlon", "swimrun", "raid-multisport", "biathlon"}
SPORT = {"trail": "Trail running", "route": "Course sur route", "marche": "Randonnée", "cross": "Cross-country",
         "multisport": "Multisport", "relais": "Relais", "jeunes": "Course jeunes", "autre": "Course à pied"}

esc = lambda s: html.escape(str(s if s is not None else ""), quote=True)



# French typography in visible text: no line break between a number and its unit, nor before « : ; ! ? · »
_NB_UNIT = re.compile(r"(\d) (?=(?:€|km\b|m\b|D\+|h\b|j\b|min\b|ans?\b|places?\b|%|à \d|et \d))")
def nbsp_html(doc):
    def fix(m):
        t = _NB_UNIT.sub("\\1\u00a0", m.group(1))
        t = re.sub(r" ([:;!?»·–])", "\u00a0\\1", t)
        return ">" + t + "<"
    head, sep, body = doc.partition("<body")
    return head + sep + re.sub(r">([^<>]+)<", fix, body) if sep else doc

def d_of(s):
    y, m, d = map(int, s.split("-")); return date(y, m, d)


def date_long(s):
    d = d_of(s); return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}"


def date_range(r):
    """« jeudi 6 mai 2027 » or, for an event over several days, « du jeudi 6 au dimanche 9 mai 2027 »"""
    if not r.get("fin") or r["fin"] == r["date"]:
        return date_long(r["date"])
    a, b = d_of(r["date"]), d_of(r["fin"])
    start = f"{JOURS[a.weekday()]} {a.day}" + ("" if a.month == b.month else f" {MOIS[a.month - 1]}")
    return f"du {start} au {date_long(r['fin'])}"


def day_short(s):
    d = d_of(s); return f"{JOURS[d.weekday()][:3]}. {d.day}"


def thou(n):
    """14368 -> « 14 368 » (thousands separated by a narrow no-break space)"""
    try: return f"{round(float(n)):,}".replace(",", "\u202f")
    except (TypeError, ValueError): return str(n)


def fmt_km(k):
    return (f"{k:.1f}".rstrip("0").rstrip(".")).replace(".", ",")


def typ(e):
    return "multisport" if e.get("type") in MULTI else e.get("type", "autre")


def disc_of(r):
    ts = [typ(e) for e in r.get("epreuves", [])]
    return next((t for t in ["trail", "route", "cross", "multisport", "relais", "marche", "autre", "jeunes"] if t in ts), "autre")


def summary(r):
    eps = [e for e in r.get("epreuves", []) if e.get("km")]
    parts = []
    for e in sorted(eps, key=lambda e: -e["km"])[:4]:
        s = f"{fmt_km(e['km'])} km"
        if e.get("dp"): s += f" ({thou(e['dp'])} m D+)"
        if s not in parts:   # two épreuves of the same distance (e.g. solo and relay) are named once
            parts.append(s)
    return ", ".join(parts)


def note_html(e):
    return f'<div class=note>{esc(e["note"])}</div>' if e.get("note") else ""


def org_html(r):
    """« , organisé par X », the organiser's name linked to its club page when it has one (several clubs: each name)"""
    cl = CLUBS.get("courses", {}).get(r["id"], [])
    if not r.get("org") and not cl:
        return ""
    lk = lambda c, t: f'<a href="/clubs/{esc(c)}/">{esc(t)}</a>'
    if len(cl) == 1:
        return ", organisé par " + lk(cl[0], r.get("org") or CLUBNAME.get(cl[0], cl[0]))
    if cl:
        return ", organisé par " + " et ".join(lk(c, CLUBNAME.get(c, c)) for c in cl)
    return ", organisé par " + esc(r["org"])


def price_num(p):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*€", p or "")
    return float(m.group(1).replace(",", ".")) if m else (0.0 if p and "gratuit" in p.lower() else None)


# ---------------------------------------------------------------- summary sentence (S1, read by search engines and AI assistants)
PLATF = {"sportpro.re": "Sport PRO", "chronorun974": "Chrono Run 974", "topchrono": "Top Chrono", "utoi": "UTOI",
         "chronometrage.com": "Chronometrage.com", "klikego": "Klikego", "njuko": "njuko", "helloasso": "HelloAsso",
         "sport-innovation": "Sport Innovation", "grandraid-reunion": "le site du Grand Raid", "werun": "WeRun"}
UPDATED = None   # date of data.json (« mis à jour le … »)


def day_month(s):
    d = d_of(s); return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"


def platform(url):
    host = re.sub(r"^https?://(www\.)?", "", url or "").split("/")[0].lower()
    return next((v for k, v in PLATF.items() if k in host), "le site de l’organisateur" if host else "")


def ep_state(r, e, today, now_reu):
    """registration state of one format: complet / clos / avenir / ouvert:<limite> (format values override the race's)"""
    x = {**{k: r.get(k) for k in ("ouverture", "avenir", "limite", "clos", "complet")}, **{k: v for k, v in e.items() if v not in (None, "")}}
    if x.get("complet"): return "complet"
    if x.get("clos") or (x.get("limite") and x["limite"] < today): return "clos"
    if (x.get("ouverture") and x["ouverture"] > now_reu) or (x.get("avenir") and not x.get("ouverture")): return "avenir"
    return "ouvert:" + (x.get("limite") or "")


def lead(r, today, now_reu, past):
    """One plain factual paragraph at the top of the race page: when, where, formats, prices, registration status
    per format (a race can be closed for one format and open for another), platform and freshness. It says what the
    table says, in sentences an assistant can quote."""
    nom, com = r["nom"], r.get("commune", "")
    lieu = r.get("lieu") if r.get("lieu") and r.get("lieu") != com else ""
    where = a_commune(com) + ((f", {lieu}" if "(" in lieu else f" ({lieu})") if lieu else "") + ", La Réunion"   # un lieu qui a déjà ses parenthèses n'en reçoit pas d'autres
    single = not r.get("fin") or r["fin"] == r["date"]
    when = ("le " if single else "") + date_range(r)
    if r.get("annule"):
        return f"{nom}, prévu {when} {where}, est annulé."
    out = [f"{nom} {'a eu' if past else 'a'} lieu {when} {where}."]
    eps = [e for e in r.get("epreuves", []) if e.get("type") != "jeunes"]
    kids = [e for e in r.get("epreuves", []) if e.get("type") == "jeunes"]
    def fmt(e):
        bits = [fmt_km(e["km"]) + " km"] if e.get("km") else []
        if e.get("dp"): bits.append(f"{thou(e['dp'])} m D+")
        hm = re.match(r"\s*0?(\d{1,2})\s*[hH:]\s*(\d{2})?", e.get("h") or "")
        if hm and not (e.get("date") and e["date"] != r["date"]): bits.append(f"départ {hm.group(1)} h {hm.group(2) or '00'}")
        if e.get("prix"): bits.append(e["prix"])
        return (e.get("nom") or nom) + (" : " + ", ".join(bits) if bits else "")
    if eps:
        out.append(("Au programme : " if len(eps) > 1 else "Format : ") + " ; ".join(fmt(e) for e in eps[:8]) + "."
                   + (" Courses enfants également proposées." if kids else ""))
    if not past:
        groups = {}
        for e in eps or [{}]:
            groups.setdefault(ep_state(r, e, today, now_reu), []).append(e.get("nom") or nom)
        multi = len(groups) > 1
        parts = []
        for k, names in groups.items():
            who = (" pour " + ", ".join(names)) if multi else ""
            if k == "complet": parts.append(("complet" + who) if multi else "Complet")
            elif k == "clos": parts.append(f"inscriptions closes{who}")
            elif k == "avenir":
                o = r.get("ouverture") or ""
                parts.append(f"ouverture des inscriptions {('le ' + day_month(o[:10])) if o else 'à venir'}{who}")
            else:
                lim = k.split(":", 1)[1]
                parts.append(f"inscriptions ouvertes{(' jusqu’au ' + day_month(lim)) if lim else ''}{who}")
        txt = " ; ".join(parts)
        txt = txt[0].upper() + txt[1:]
        pf = platform(r.get("inscription"))
        if pf and any(k.startswith("ouvert") or k == "avenir" for k in groups): txt += f", sur {pf}"
        out.append(txt + ".")
    if r.get("org"): out.append(f"Organisation : {r['org']}.")
    if UPDATED: out.append(f"Informations mises à jour le {day_month(UPDATED)} {UPDATED[:4]} sur Dossard Péi.")
    return " ".join(out)


# ---------------------------------------------------------------- share image (1200 x 630)
def og_image(r, out, fonts):
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except ImportError:
        return False
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#f5efe6")
    src = r.get("poster_lg") or r.get("poster")
    if not (src and os.path.exists(src)): src = f"tools/art_{disc_of(r)}.png"
    x0 = 70
    if src and os.path.exists(src):
        p = Image.open(src).convert("RGB")
        bg = p.resize((W, int(W * p.height / p.width))).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(28))
        img = Image.blend(img, bg, .28)
        ph = H - 90; pw = int(p.width * ph / p.height)
        if pw > 470: pw = 470; ph = int(p.height * pw / p.width)
        p = p.resize((pw, ph))
        shadow = Image.new("RGBA", (pw + 40, ph + 40), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((20, 24, pw + 20, ph + 24), 22, fill=(0, 0, 0, 70))
        shadow = shadow.filter(ImageFilter.GaussianBlur(12))
        img.paste(shadow, (45 - 20, (H - ph) // 2 - 20), shadow)
        mask = Image.new("L", (pw, ph), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw, ph), 20, fill=255)
        img.paste(p, (45, (H - ph) // 2), mask)
        x0 = 45 + pw + 50
    elif os.path.exists("tools/og_band.png"):
        band = Image.open("tools/og_band.png").convert("RGB").resize((W, 300))
        fade = Image.linear_gradient("L").resize((W, 300))  # black (top) to white (bottom)
        fade = fade.point(lambda v: min(255, int(v * 2.2)))
        img.paste(band, (0, H - 300), fade)
    d = ImageDraw.Draw(img)
    fb = lambda s: ImageFont.truetype(fonts["bold"], s)
    fm = lambda s: ImageFont.truetype(fonts["medium"], s)
    maxw = W - x0 - 50

    def wrap(text, font, maxw, maxl):
        words, lines, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) <= maxw: cur = t
            else:
                if cur: lines.append(cur)
                cur = w
        if cur: lines.append(cur)
        if len(lines) > maxl: lines = lines[:maxl]; lines[-1] = lines[-1].rstrip(".,") + "…"
        return lines

    dd = d_of(r["date"])
    y = 92
    d.text((x0, y), f"{JOURS[dd.weekday()].upper()} {dd.day} {MOIS[dd.month - 1].upper()} {dd.year}", font=fb(30), fill="#d2481e"); y += 62
    size = 64
    while size > 40:
        lines = wrap(r["nom"], fb(size), maxw, 3)
        if len(lines) <= 3 and all(d.textlength(l, font=fb(size)) <= maxw for l in lines): break
        size -= 4
    for l in lines:
        d.text((x0, y), l, font=fb(size), fill="#2a211c"); y += int(size * 1.12)
    y += 18
    d.text((x0, y), r.get("commune", ""), font=fm(34), fill="#5b4f45"); y += 52
    s = summary(r)
    if s:
        for l in wrap(s, fm(28), maxw, 2):
            d.text((x0, y), l, font=fm(28), fill="#776a5f"); y += 40
    d.text((x0, H - 78), "dossardpei.re", font=fb(30), fill="#0d6b67")
    img.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return True


# ---------------------------------------------------------------- related races
TH_SLUGS, TH_LINKS = set(), []   # theme pages of this run (filled in main before the race pages)


def see_also(r):
    """links from a race page to its theme pages (month, discipline, this weekend)"""
    d = d_of(r["date"]); out = []
    sl = f"{MSLUG[d.month - 1]}-{d.year}"
    if sl in TH_SLUGS: out.append(f'<a href="/calendrier/{sl}/">Toutes les courses de {MOIS[d.month - 1]} {d.year}</a>')
    for k in ("trail", "route", "cross"):
        if k in TH_SLUGS and k in [typ(e) for e in r.get("epreuves", [])]:
            out.append(f'<a href="/calendrier/{k}/">{ {"trail": "Tous les trails", "route": "Toutes les courses sur route", "cross": "Tous les cross"}[k] } à La Réunion</a>')
    out.append('<a href="/calendrier/ce-week-end/">Les courses de ce week-end</a>')
    return f'<p class="seeall">Voir aussi : {", ".join(out)}</p>'


def related(r, races):
    today = reu_today().isoformat()
    up = [x for x in races if x["id"] != r["id"] and x["date"] >= today]
    d = d_of(r["date"]); wd = d.weekday()
    sat = d.toordinal() - (wd - 5 if wd >= 5 else wd + 2)        # Saturday of that weekend (or the one before a weekday race)
    same_we = [x for x in up if sat <= d_of(x["date"]).toordinal() <= sat + 1] if wd >= 5 else [x for x in up if x["date"] == r["date"]]
    same_com = [x for x in up if x.get("commune") == r.get("commune") and x not in same_we]
    now_reu = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    def block(title, xs):
        return f'<section class="rel"><h2>{title}</h2><div class="epcs">{"".join(autre_html(x, now_reu, "h3") for x in sorted(xs, key=lambda x: x["date"])[:6])}</div></section>' if xs else ""
    return block("Le même week-end" if wd >= 5 else "Le même jour", same_we) + block(f"Aussi {esc(a_commune(r.get('commune', '')))}", same_com)


# ---------------------------------------------------------------- la fiche, écrite dans la page d'une course (24/12/2026)
# Même gabarit, mêmes textes et mêmes classes que openDetail() de l'application (index.html) : la fiche s'affiche dès l'arrivée sur
# /course/<nom>/, avant que l'application démarre, puis l'application la reprend sans que rien ne bouge. Elle se lit aussi sans JavaScript.
# Si le gabarit change d'un côté, le changer de l'autre (le pire qui arrive sinon : un petit saut au chargement).
JR = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MABR = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
DCOL = {"trail": "trail", "route": "route", "marche": "marche", "cross": "cross", "multisport": "tri", "relais": "relais", "jeunes": "jeunes", "autre": "marche"}
VERIF = {}      # verif.json : état de la vérification de chaque course
SRC = {}        # sources de data.json par identifiant
TRACKS = {}     # tracés de data.json
_X = {"doc": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
      "cal": '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M16 3v4M8 3v4M4 10h16M12 13.5v5M9.5 16h5"/>',
      "fav": '<path d="M12 3.6l2.6 5.2 5.8.9-4.2 4.1 1 5.7-5.2-2.7-5.2 2.7 1-5.7-4.2-4.1 5.8-.9z"/>', "shr": '<path d="M12 15V3M7 8l5-5 5 5M5 13v7h14v-7"/>'}
ico = lambda k: f'<svg viewBox="0 0 24 24" aria-hidden="true">{_X[k]}</svg>'


def dcs(k):
    c = DCOL.get(k, "marche"); return f"--dc:var(--c-{c});--di:var(--i-{c});--on:" + ("var(--on-sun)" if k == "relais" else "#fff")


def f1(n):
    """au plus une décimale, comme dans l'application (173,75 -> 173,8)"""
    x = int(float(n) * 10 + .5) / 10; return (str(int(x)) if x == int(x) else str(x)).replace(".", ",")


def fold(s):
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "")); s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("œ", "oe").replace("æ", "ae")
    return re.sub(r"\s+", " ", re.sub(r"\bst\b", "saint", re.sub(r"\bste\b", "sainte", re.sub(r"[-'’_.]", " ", s)))).strip()


def dnum(r):
    a = d_of(r["date"])
    if not r.get("fin") or r["fin"] == r["date"]: return str(a.day)
    b = d_of(r["fin"]); return f"{a.day}–{b.day}" if a.month == b.month else f"{a.day}/{a.month}–{b.day}/{b.month}"


def fiche_date(r):
    a = d_of(r["date"]); b = d_of(r["fin"]) if r.get("fin") and r["fin"] != r["date"] else None; n = dnum(r)
    mo = f"{MABR[a.month - 1]}–{MABR[b.month - 1]} {a.year}" if b and b.month != a.month else f"{MOIS[a.month - 1] if len(MOIS[a.month - 1]) <= 8 else MABR[a.month - 1]} {a.year}"
    j = "" if r.get("approx") else f"<i>{JR[a.weekday()]}{'–' + JR[b.weekday()] if b else ''}</i>"
    return f'<p class="fh-d{"" if n.isdigit() else " rng"}"><span class="vh">{esc(date_range(r))}</span><span aria-hidden="true">{j}<b>{"?" if r.get("approx") else n}</b><i>{mo}</i></span></p>'


def fiche_lieu(r):
    c, l = r.get("commune", ""), r.get("lieu")
    if not l or l == c: return esc(c)
    return esc(c) + ", " + esc(re.sub(r"^(Terrain|Stade|Parking|Plage|Place|Kiosque|Collège|Lycée|Gymnase|Mairie|Salle|Complexe|École|Site|Esplanade|Piscine|Boulodrome|Médiathèque|Front) ", lambda m: m.group(0).lower(), l))


def fiche_tete(r, titre="h1", art=None):
    """l'en-tête de couleur : affiche (ou paysage de la discipline), date, nom, lieu"""
    disc = art or disc_of(r); p = r.get("poster")
    if p and os.path.exists(p):
        w, h = 420, 594
        try:
            from PIL import Image
            with Image.open(p) as im: w, h = im.size
        except Exception: pass
        vis = (f'<a class="dlg-poster" data-poster="{esc(r["id"])}" href="/{esc(r.get("poster_lg") or p)}" aria-label="Agrandir l\'affiche">'
               f'<img src="/{esc(p)}" width="{w}" height="{h}" fetchpriority="high" data-err="art" alt="Affiche de {esc(r["nom"])}"></a>')
    else:
        flip = " flip" if sum(map(ord, r.get("id", ""))) % 2 else ""
        vis = f'<div class="dlg-poster dlg-art art art-{disc}{flip}" aria-hidden="true"></div>'
    return f'<header class="fh">{vis}<div class="fh-t">{fiche_date(r)}<{titre} class="fh-n">{esc(r["nom"])}</{titre}><p class="fh-l">{fiche_lieu(r)}</p></div></header>'


class Etat:
    """l'état des inscriptions d'une course à un moment donné, comme l'application le calcule (isOpen, regLine, epState…)"""
    def __init__(s, r, now_reu):
        s.r, s.now, s.t = r, now_reu, now_reu[:10]; s.eps = r.get("epreuves") or []
        s.annul = bool(r.get("annule") or r.get("annulee")); s.fini = (r.get("fin") or r["date"]) < s.t
        s.plein = bool(s.eps) and all(e.get("complet") for e in s.eps); s.ferme = bool(s.eps) and all(e.get("complet") or e.get("clos") for e in s.eps)
        v = r.get("vagues") or []; s.i = max([k for k, w in enumerate(v) if w["at"] <= now_reu], default=-1); s.v = v
        s.cur = v[s.i] if v and s.i >= 0 else None; s.next = v[s.i + 1] if v and s.i + 1 < len(v) else None
        s.vague = bool(v) and not s.annul and not r.get("clos") and (bool(s.next) or (bool(s.cur) and not s.cur.get("complet")))
    def bientot(s, x): return bool(x.get("ouverture") and x["ouverture"] > s.now)
    def avenir(s, x): return bool(x.get("avenir") and not x.get("ouverture"))
    @property
    def ouvert(s):
        r = s.r; return not (s.annul or r.get("complet") or r.get("clos") or s.ferme or s.avenir(r) or s.bientot(r)) and (not r.get("limite") or r["limite"] >= s.t)
    @property
    def inscr(s): return s.ouvert or s.bientot(s.r) or bool(s.r.get("approx")) or s.vague
    @property
    def bouton(s): return "Page d'inscription" if s.bientot(s.r) or s.r.get("approx") or VERIF.get(s.r["id"]) == "alerte" else "S'inscrire"
    def j(s, d): return (d_of(d) - d_of(s.t)).days
    def ouv(s, o): return ("aujourd'hui" if o[:10] == s.t else f"le {int(o[8:10])}/{o[5:7]}") + f" à {int(o[11:13])}h{'' if o[14:16] == '00' else o[14:16]}"
    @property
    def limites(s):
        """clôtures des formats encore ouverts, de la plus proche à la plus lointaine (comme limsR dans l'application)"""
        L = [x.get("limite") or s.r.get("limite") for x in s.eps if not x.get("complet") and not x.get("clos")]
        if not L or not all(L): return [s.r["limite"]] if s.r.get("limite") else []
        D = sorted(set(L)); return [x for x in D if x >= s.t] or D[-1:]
    def ligne(s, long=False):
        r = s.r; jour = lambda l: f"{'1er' if d_of(l).day == 1 else d_of(l).day} {MOIS[d_of(l).month - 1]}"
        if s.annul: return "Course annulée", "bad"
        if s.cur and not r.get("clos"):
            if not s.cur.get("complet"): return f"Vague {s.i + 1} ouverte", "ok"
            if s.next: return f"Prochaine vague {s.ouv(s.next['at'])}", "soon"
        if VERIF.get(r["id"]) == "alerte": return "Statut à vérifier", "hot"
        if r.get("complet") or s.plein: return "Complet", "bad"
        if s.bientot(r): return f"Ouverture {s.ouv(r['ouverture'])}", "soon"
        if s.avenir(r): return "Inscriptions à venir", "off"
        if not s.ouvert: return "Inscriptions closes", "off"
        if r.get("approx"): return "Date à confirmer", "off"
        L = s.limites
        if L:
            n = s.j(L[0]); plus = long and len(L) > 1
            if n <= 7: return ("Clôture aujourd'hui" if n <= 0 else "Clôture demain" if n == 1 else f"Clôture dans {n} jours" + (f", le {jour(L[0])}" if long else "")) + (" pour certains formats" if plus else ""), "hot"
            return f"Inscriptions jusqu'au {jour(L[0])}" + (f" ou au {jour(L[-1])}, selon le format" if plus else ""), "ok"
        return "Inscriptions ouvertes", "ok"
    def stop(s):
        """annulée, complète ou close : plus d'inscription possible"""
        if s.cur and not s.r.get("clos") and not s.annul and (not s.cur.get("complet") or s.next): return False
        return s.annul or bool(s.r.get("complet")) or s.plein or bool(s.r.get("clos")) or s.ferme or bool(s.r.get("limite") and s.r["limite"] < s.t)
    def format(s, e):
        """l'état d'un format, écrit seulement s'il diffère d'un format à l'autre"""
        r = s.r
        if s.annul: return ""
        lim = e.get("limite") or r.get("limite"); url = e.get("url") or r.get("inscription")
        mot = lambda k, t: f'<span class="state {k}">{t}</span>'; lien = f'<a class="epins" href="{esc(url)}" target="_blank" rel="noopener">S\'inscrire</a>'
        if lim and lim < s.t: return mot("full clos", "Clos")
        if s.vague and url: return lien
        if e.get("complet") or (r.get("complet") and not e.get("url")): return mot("full complet", "Complet")
        if e.get("clos") or (r.get("clos") and not e.get("url")): return mot("full clos", "Clos")
        if s.bientot(e) or (not e.get("url") and s.bientot(r)): return mot("ouv", "Ouverture " + s.ouv((e if s.bientot(e) else r)["ouverture"]))
        if s.avenir(e) or (not e.get("url") and not e.get("ouverture") and s.avenir(r)): return mot("full clos avenir", "À venir")
        n = s.j(lim) if lim else None; same = lim and lim == r.get("limite") and all((x.get("limite") or r.get("limite")) == lim for x in s.eps)
        when = "" if n is None or same else f'<span class="eslim hot">{"clôture aujourd" + chr(39) + "hui" if n <= 0 else f"clôture dans {n} j"}</span>' if n <= 7 else f'<span class="eslim">jusqu\'au {"1er" if lim[8:10] == "01" else int(lim[8:10])} {MABR[int(lim[5:7]) - 1]}</span>'
        return (lien if url else mot("", "Ouvert")) + when


def ep_court(e, r):
    """nom d'un format sans répéter celui de la course ni sa distance"""
    t = str(e.get("nom") or "").strip(); b = r["nom"].strip()
    if t.lower().startswith(b.lower()) and len(t) > len(b): t = re.sub(r"^[\s–—:,-]+", "", t[len(b):])
    if e.get("km"):
        k = str(e["km"]); k = k[:-2] if k.endswith(".0") else k
        t = re.sub(r"\s+", " ", re.sub(rf"(^|\s){k.replace('.', '[.,]')}\s?km\b", " ", t, count=1, flags=re.I)); t = re.sub(r"^[\s–—:,-]+|[\s–—:,-]+$", "", t)
    if re.match(r"((de|des|du) |d')", t, re.I) and e.get("km"): t = ""
    m = re.match(r"^\((.*[a-zà-ÿ].*)\)$", t, re.I)
    if m: t = m.group(1)
    elif t.startswith("("): t = str(e.get("nom") or "").strip()
    return t[0].upper() + t[1:] if t and t.lower() != b.lower() else ""


def itra_of(e):
    if e.get("itra") is not None and float(e["itra"]) >= 0: return int(e["itra"])
    m = re.search(r"\bITRA\s*:?\s*([0-6])\b|\b([0-6])\s*points?\s*ITRA\b", str(e.get("note") or ""), re.I); return int(m.group(1) or m.group(2)) if m else None


def note_ep(e):
    n = str(e.get("note") or "")
    if e.get("itra") is not None and not re.search("ITRA", n, re.I): return n
    t = re.sub(r"\bITRA\s*:?\s*[0-6]\b\s*[,;.]?\s*|\b[0-6]\s*points?\s*ITRA\b\s*[,;.]?\s*", "", n, count=1, flags=re.I).strip(); return t[:1].upper() + t[1:]


def prix_jour(v, r, today):
    """tarif du jour : (prix en grand, « dès » ?, précision, phrase des tarifs), comme prixJour() de l'application"""
    s = re.sub("[\u00a0\u202f]", " ", str(v if v is not None else "")).strip()
    if not s: return "", 0, "", ""
    eur = lambda x: x.replace(".", ",") + " €"; N = r"(\d+(?:[.,]\d+)?) ?€"
    if re.fullmatch(r"\d+([.,]\d+)?", s): return eur(s), 0, "", ""
    al = re.findall(N, s)
    if not al: return "", 0, "", s
    U = re.match(N + r" ?(?:/|par) ?([a-zà-ÿ][^,;]*?)(?= jusqu|,|$)", s, re.I); unit = "par " + U.group(2) if U else ""
    P = s.split(", "); F = []
    for x in P:
        m = re.search(r"jusqu['’]au (\d{1,2})/(\d{1,2})/(\d{4})", x); F.append(f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None)
    if F[0]:
        k = next((i for i, d in enumerate(F) if not d or d >= today), len(P) - 1); c = re.search(N, P[k])
        mot = lambda m: f"{'1er' if int(m.group(1)) == 1 else int(m.group(1))} {MOIS[int(m.group(2)) - 1]}" + ("" if m.group(3) == r["date"][:4] else " " + m.group(3))   # 05/04/2027 → 5 avril
        if c: return eur(c.group(1)), 0, unit, re.sub(r"(\d{1,2})/(\d{1,2})/(\d{4})", mot, ", ".join(P[k:])) if len(P) - k > 1 else ""
    m = re.fullmatch(N + r" \(" + N + r" après le (\d{1,2})(?:er)? ([a-zûé]+)\)", s, re.I)
    if m and m.group(4).lower() in MOIS:
        md = f"-{MOIS.index(m.group(4).lower()) + 1:02d}-{int(m.group(3)):02d}"; y = int(r["date"][:4]); d = f"{y if f'{y}{md}' <= r['date'] else y - 1}{md}"
        return (eur(m.group(2)), 0, "", "") if today > d else (eur(m.group(1)), 0, "", s)
    m = re.fullmatch(N + r" \([^()\d]+ " + N + r"\)", s)   # « 42 € (cadets 22 €) » : le prix de tout le monde en grand
    if m: return eur(m.group(1)), 0, "", s
    if len(set(al)) == 1:
        if U and U.end() == len(s): return eur(al[0]), 0, unit, ""
        return eur(al[0]), 0, "", "" if s.replace(" ", "") == al[0] + "€" else s
    return eur(min(al, key=lambda x: float(x.replace(",", ".")))), 1, "", s


def soleil(iso, lat, lon):
    """lever et coucher du soleil, en minutes (formule NOAA, heure de La Réunion)"""
    from math import cos, sin, tan, acos, pi
    d = d_of(iso); g = 2 * pi / 365 * (d.timetuple().tm_yday - 1)
    eq = 229.18 * (7.5e-5 + .001868 * cos(g) - .032077 * sin(g) - .014615 * cos(2 * g) - .040849 * sin(2 * g))
    de = .006918 - .399912 * cos(g) + .070257 * sin(g) - .006758 * cos(2 * g) + 9.07e-4 * sin(2 * g) - .002697 * cos(3 * g) + .00148 * sin(3 * g)
    la = lat * pi / 180; ha = acos(cos(90.833 * pi / 180) / (cos(la) * cos(de)) - tan(la) * tan(de)) * 180 / pi; noon = 720 - 4 * lon - eq + 240
    return noon - 4 * ha, noon + 4 * ha


_PIC = {"multisport": '<circle cx="6.5" cy="9" r="3.8"/><circle cx="17.5" cy="9" r="3.8"/><path d="M6.5 9 10 5.5h3.5L17.5 9M10 5.5 12 9"/><path d="M2 19.5c2-1.6 3.5-1.6 5 0s3.5 1.6 5 0 3.5-1.6 5 0 3 1.6 5 0"/>',
        "jeunes": '<circle cx="9.5" cy="4.5" r="2"/><path d="M9.5 7 8.5 13l-3 5.5M8.5 13l3 2 .8 5M9 9.2 5.8 11M9.6 8.8 13 10.8"/><path d="m18 4 .9 1.9 2.1.3-1.5 1.4.4 2.1-1.9-1-1.9 1 .4-2.1-1.5-1.4 2.1-.3Z"/>',
        "trail": '<path d="M2.5 19.5 9 8l3.5 5.5L15 10l6.5 9.5Z"/><path d="M9 19.5c.8-1.6 2.6-1.5 3.2-3 .4-1-.4-1.8.3-2.8"/>', "route": '<path d="M7.5 21 10.5 3M16.5 21 13.5 3"/><path d="M12 5.5v2M12 11v2.5M12 17v3"/>',
        "marche": '<path d="M5.5 4.5 3.5 21M4 4.5h3.5"/><ellipse cx="13.5" cy="8.5" rx="2" ry="3"/><ellipse cx="18.5" cy="16" rx="2" ry="3"/>',
        "cross": '<path d="M2 20c3.5-2.6 6.5-2.6 10 0s6.5 2.6 10 0"/><path d="M5 16.5v-2.5M7.5 17v-3M17 17v-3M19.5 16.5v-2.5"/><path d="M12 15.5V3.5l6 2.6-6 2.6"/>',
        "relais": '<path d="m8.2 13.8 7-5.3 1.6 2.1-7 5.3Z"/><path d="M3 6.5h5M6 4.5l2 2-2 2"/><path d="M21 18h-5M18 16l-2 2 2 2"/>'}
_FFA = [("XXS", 0, 25), ("XS", 25, 45), ("S", 45, 75), ("M", 75, 115), ("L", 115, 155), ("XL", 155, 210), ("XXL", 210, 1e9)]


def formats_html(r, E):
    eps = E.eps; md = len({e["date"] for e in eps if e.get("date")}) > 1; L = [E.format(e) for e in eps]
    own = len(eps) > 1 and (len({re.sub(r'href="[^"]*"', "", x) for x in L}) > 1 or (not E.stop() and any(e.get("url") and e["url"] != r.get("inscription") for e in eps))); out = []
    for i, e in enumerate(eps):
        ty = typ(e); k = (float(e["km"]) + float(e.get("dp") or 0) / 100) if e.get("km") else None
        lab = e.get("cat") or ("Trail " + next(f[0] for f in _FFA if f[1] <= k < f[2]) if ty == "trail" and k is not None else "Rando" if ty == "marche" else DISC.get(ty, ""))
        note = note_ep(e); com = e.get("commune") if e.get("commune") and e["commune"] != r.get("commune") else ""; lieu = e.get("lieu") or ""
        place = ", ".join(esc(x) for x in (com, lieu) if x) if com or (lieu and lieu != r.get("lieu") and fold(lieu) not in fold(note)) else ""
        prix, des, unite, tarif = prix_jour(e.get("prix"), r, E.t); h = re.sub(r"^0(\d)", r"\1", str(e.get("h") or "")); I = []
        if e.get("dp"): I.append(f"<b>{thou(e['dp'])}</b> m D+")
        if h or (md and e.get("date")):
            jd = f"{JR[d_of(e['date']).weekday()]} {d_of(e['date']).day}" + (" à " if h else "") if md and e.get("date") else ""; I.append(f"départ {jd}{f'<b>{esc(h)}</b>' if h else ''}")
        m = re.match(r"(\d{1,2})\s*h\s*(\d{2})?", str(e.get("h") or "")); ll = e.get("ll") or r.get("ll")
        if m and ll:
            t = int(m.group(1)) * 60 + int(m.group(2) or 0); up, down = soleil(e.get("date") or r["date"], ll[0], ll[1]); hm = lambda x: f"{int(x // 60)}h{int(x % 60 + .5):02d}"
            if t < up or t > down + 120: I.append(f"lever du soleil {hm(up)}")
            elif t > down: I.append(f"coucher du soleil {hm(down)}")
        if I and not I[0].startswith("<"): I[0] = I[0][0].upper() + I[0][1:]
        it = itra_of(e); court = ep_court(e, r); nom = court or (f1(e["km"]) + " km" if e.get("km") else r["nom"]); champ = e.get("champ") if not re.search("championnat", nom, re.I) else ""
        info = f'<p class="fmt-i">{", ".join(f"<span class=nw>{x}</span>" for x in I)}</p>' if I else ""; seul = not court and e.get("km") and info
        px = f'<b class="fmt-p">{"<small>dès</small> " if des else ""}{prix}{f"<small class=u>{esc(unite)}</small>" if unite else ""}</b>' if prix else ""
        c = ((r.get("compteur") or {}).get("ep") or {}).get(e.get("nom")); cnt = ""
        if c and isinstance(c.get("n"), (int, float)):
            n = c["n"]; who = ("équipes inscrites" if n > 1 else "équipe inscrite") if c.get("eq") else ("inscrits" if n > 1 else "inscrit")
            if not c.get("max"): cnt = f'<div class="epcnt"><span><b>{thou(n)}</b> {who}</span></div>'
            else:
                p = n / c["max"] * 100; lv = "full" if p >= 100 else "hi" if p >= 80 else "mid" if p >= 50 else "lo"
                cnt = f'<div class="epcnt cnt-{lv}"><span class="epbar" aria-hidden="true"><i style="width:{max(min(100, int(p + .5)), 2)}%"></i></span><span><b>{thou(n)}</b> {who} sur {thou(c["max"])}</span></div>'
        if champ:
            a, _, b = str(champ).partition(" · "); champ = f'<p class="fmt-c">Championnat de La Réunion {esc(("du " if re.match(r"[0-9]|kilom", a, re.I) else "de ") + a[:1].lower() + a[1:] + (f" ({b})" if b else ""))}</p>'
        km = f'<b{" class=l" if len(f1(e["km"])) > 3 else ""}>{f1(e["km"])}</b>km' if e.get("km") else f'<svg class="dpic" viewBox="0 0 24 24" aria-hidden="true">{_PIC.get(ty, _PIC["marche"])}</svg>'
        out.append(f'<article class="fmt{" off" if e.get("complet") or e.get("clos") or E.annul else ""}" style="{dcs(ty)}"><div class="fmt-k">{km}{f"<span>{esc(lab)}</span>" if lab else ""}</div>'
                   f'<div class="fmt-b{f" u2{chr(34)} data-u={chr(34)}{esc(unite)}" if unite and prix else ""}"><div class="fmt-h">{f"<h4 class=vh>{esc(nom)}</h4>{info}" if seul else f"<h4>{esc(nom)}</h4>"}{px}</div>{"" if seul else info}{champ or ""}{cnt}'
                   + (f'<p class="fmt-n">Tarif : {esc(tarif)}</p>' if tarif else "") + (f'<p class="fmt-n">Départ : {place}</p>' if place else "") + (f'<p class="fmt-n">{esc(note)}</p>' if note else "")
                   + (f'<div class="fmt-s">{L[i] if own else ""}{f"<i class={chr(34)}eitra itra{chr(34)}>ITRA {it}</i>" if it is not None else ""}</div>' if own or it is not None else "") + "</div></article>")
    c = r.get("compteur") or {}; rel = ""
    if c.get("at") and c.get("ep"):
        try:
            d = dt_mod.datetime.fromisoformat(c["at"]); d = d.astimezone(dt_mod.timezone(dt_mod.timedelta(hours=4))) if d.tzinfo else d
            rel = f'<p class="note epcntn">Inscrits relevés sur {esc(c.get("src") or "le site d" + chr(39) + "inscription")} le {d.day}/{d.month} à {d.hour} h {d.minute:02d}.</p>'
        except ValueError: pass
    return f'<section><h3 class="vh">Formats</h3><div class="epcs{" one" if len(eps) == 1 else ""}">{"".join(out)}</div>{rel}</section>'


def ligne_course(x, now_reu):
    """une course à écrire sur une ligne : [adresse, nom, jour, numéro, mois, commune, km mini, km maxi, état, couleur de l'état, discipline]
    (dans cet ordre dans clubs/courses.json, lu par clubs/annuaire.js)"""
    d = d_of(x["date"]); K = [float(e["km"]) for e in x.get("epreuves", []) if e.get("km") and e.get("type") != "jeunes"]; t, c = Etat(x, now_reu).ligne(); flou = x.get("approx")
    return [su(x["id"]), x["nom"], "" if flou else JR[d.weekday()], "?" if flou else dnum(x), MABR[d.month - 1], x.get("commune", ""), f1(min(K)) if K else "", f1(max(K)) if K else "", t, c, DCOL.get(disc_of(x), "marche")]


def ligne_club(x):
    """la même chose pour la fiche de son club ; rien pour une course passée"""
    now = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    return ligne_course(x, now) if (x.get("fin") or x["date"]) >= now[:10] else None


def autre_html(x, now_reu, h="h4", detail=None):
    """une autre course : même forme qu'un format, la date à la place de la distance ; detail : ce qui suit la commune (sinon la plus petite et la plus grande distance)"""
    sl, nom, jour, n, mois, com, k1, k2, t, c, _ = ligne_course(x, now_reu)
    km = detail if detail is not None else "" if not k2 else f', <span class="nw">{"" if k1 == k2 else f"<b>{k1}</b> à "}<b>{k2}</b> km</span>'
    return (f'<a class="fmt autre" href="/course/{esc(sl)}/" data-autre="{esc(x["id"])}" style="{dcs(disc_of(x))}"><div class="fmt-k"><small>{jour}</small><b{"" if n.isdigit() else " class=l"}>{n}</b>{mois}</div>'
            f'<div class="fmt-b"><{h}>{esc(nom)}</{h}><p class="fmt-i"><span class="nw">{esc(com)}</span>{km}</p><p class="fmt-e {c}">{esc(t)}</p></div></a>')


def autres_html(r, E, races):
    if not (E.fini or E.stop()): return ""
    dist = lambda x: abs((d_of(x["date"]) - d_of(r["date"])).days)
    L = sorted([x for x in races if x["id"] != r["id"] and not x.get("hidden") and not x.get("approx") and x["date"] >= E.t and Etat(x, E.now).ouvert], key=lambda x: x["date"])
    X = [] if E.fini else sorted(sorted([x for x in L if dist(x) <= 8], key=lambda x: (dist(x), disc_of(x) != disc_of(r)))[:3], key=lambda x: x["date"])
    X = X or L[:3]
    return f'<section class="autres"><h3>Autres courses ouvertes</h3><div class="epcs">{"".join(autre_html(x, E.now) for x in X)}</div></section>' if X else ""


def vagues_html(E):
    if not E.v: return ""
    J = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]; tot = sum(w.get("places") or 0 for w in E.v); li = []
    for k, w in enumerate(E.v):
        st = "soon" if k > E.i else "full" if w.get("complet") or k < E.i or E.annul or E.r.get("clos") else "ok"; d = d_of(w["at"][:10]); n = E.j(w["at"][:10])
        jour = "Aujourd'hui" if n == 0 else "Demain" if n == 1 else J[d.weekday()] + ("" if 0 <= n < 6 else f" {d.day}/{d.month:02d}")
        pl = f"<small>{w['places']} places</small>" if w.get("places") else ""; hh = f"{int(w['at'][11:13])}h{'' if w['at'][14:16] == '00' else w['at'][14:16]}"
        li.append(f'<li class="{st}"><span class="vdot"></span><span><b>{jour} {hh}</b>{pl}</span><span class="vs">{dict(full="Complète", ok="En cours", soon="À venir")[st]}</span></li>')
    if not E.next and E.cur and E.cur.get("complet") and E.ouvert:
        return f'<details class="vagues reouv"><summary><span><b>De nouvelles places sont disponibles</b><small>Les {len(E.v)} vagues{f" ({thou(tot)} places)" if tot else ""} étaient complètes</small></span></summary><ol>{"".join(li)}</ol></details>'
    return f'<section class="vagues"><h3>Inscriptions en {len(E.v)} vagues</h3>{f"<p>{thou(tot)} places en tout</p>" if tot else ""}<ol>{"".join(li)}</ol></section>'


def sources_html(r):
    from urllib.parse import urlsplit
    host = lambda u: re.sub(r"^www\.", "", urlsplit(u).hostname or "") if u else ""; S = {}; fiche = r.get("fiche") or r.get("page"); src = SRC.get(r.get("source")) or {"nom": r.get("source") or "", "url": r.get("page")}
    def add(quoi, url, rang, nom=None):
        if not url or url == "#": return
        x = S.setdefault(host(url) or url, {"url": url, "nom": host(url) or url, "q": [], "rang": -1})
        if nom: x["nom"] = nom
        if rang > x["rang"]: x["url"], x["rang"] = url, rang
        if quoi not in x["q"]: x["q"].append(quoi)
    add("calendrier", src.get("url"), 0, src.get("nom")); add("fiche", fiche, 3); add("inscription", r.get("inscription"), 2)
    if r.get("page") and r["page"] not in (r.get("inscription"), fiche): add("organisateur", r["page"], 1)
    add("affiche", r.get("affiche"), 0); g = TRACKS.get(r["id"]) or {}; add("tracé", g.get("src") or g.get("source"), 1)
    L = ", ".join(f'<a href="{esc(x["url"])}" target="_blank" rel="noopener">{esc(x["nom"])}</a> ({", ".join(x["q"])})' for x in S.values()); cl = CLUBS.get("courses", {}).get(r["id"], []); org = ""
    if r.get("org") or cl:
        lk = lambda c, t: f'<a href="/clubs/{esc(c)}/">{esc(t)}</a>'
        org = lk(cl[0], r.get("org") or CLUBNAME.get(cl[0], cl[0])) if len(cl) == 1 else " et ".join(lk(c, CLUBNAME.get(c, c)) for c in cl) if cl else esc(r["org"])
    return f'<div class="srcs">{f"<p class=orga>Organisé par {org}</p>" if org else ""}<p>{f"Sources : {L}. " if L else ""}Carte : photo aérienne IGN, © OpenStreetMap.</p></div>'


def fiche_pre(r, races, now_reu, ics_ok):
    """la fiche entière, telle que l'application l'ouvre (sans la carte ni la météo, qu'elle ajoute ensuite)"""
    E = Etat(r, now_reu); rid = esc(r["id"]); t, c = E.ligne(True); fiche = r.get("fiche") or r.get("page"); d = d_of(now_reu[:10]); v = VERIF.get(r["id"])
    fst = "" if E.annul else f'<div class="fst"><span class="{"off" if E.fini else c}">{"Course terminée" if E.fini else esc(t)}</span></div>'
    vl = ""
    if not E.annul and not E.fini:
        vl = (f'<p class="vline">Le mois est repris de l\'édition précédente. Vérifie avant de t\'organiser.</p>' if r.get("approx") else f'<p class="vline ok">Vérifié le {"1er" if d.day == 1 else d.day} {MOIS[d.month - 1]}</p>' if v == "ok"
              else '<p class="vline warn">La page d\'inscription semble indiquer une fermeture. Vérifie sur le site de l\'organisateur avant de t\'organiser.</p>' if v == "alerte"
              else f'<p class="vline">À confirmer sur le site {"d" + chr(39) + "inscription" if r.get("inscription") else "de l" + chr(39) + "organisateur"}</p>' if v else "")
    annul = "" if not E.annul else f'<p class="annulbox"><b>Course annulée</b>, selon {esc((r.get("annule_source") or {}).get("nom") or r.get("_srcnom") or "l" + chr(39) + "organisateur")}.' + (f' <a href="{esc(r["page"])}" target="_blank" rel="noopener">Voir l\'annonce</a>' if r.get("page") else "") + "</p>"
    cta = f'<a class="cta{" doux" if VERIF.get(r["id"]) == "alerte" else ""}" href="{esc(r["inscription"])}" target="_blank" rel="noopener" data-goatcounter-click="inscription/{rid}" data-goatcounter-title="Clic S\'inscrire (page course)">{E.bouton}</a>' if r.get("inscription") and E.inscr and not E.fini else \
          f'<button type="button" class="cta alerte" data-alerte="{rid}">{"Me prévenir si une place se libère" if r.get("complet") or E.plein else "Me prévenir à l" + chr(39) + "ouverture"}</button>' if not E.annul and not E.inscr and not E.v and not E.fini and (r.get("complet") or E.plein or E.avenir(r)) else ""
    row = (f'<a class="abtn ab-doc" href="{esc(fiche)}" target="_blank" rel="noopener" aria-label="Fiche technique">{ico("doc")}<span>Fiche</span></a>' if fiche else "") + \
          ("" if E.fini else f'<button type="button" class="abtn ab-fav" data-fav="{rid}" aria-pressed="false" aria-label="Suivre, ajouter à mes courses">{ico("fav")}<span>Suivre</span></button>') + \
          (f'<a class="abtn ab-cal" href="/course/{rid}/course.ics" aria-label="Ajouter à mon agenda">{ico("cal")}<span>Agenda</span></a>' if ics_ok and not E.fini else "") + \
          f'<button type="button" class="abtn ab-shr" data-share="{rid}" aria-label="Partager cette course">{ico("shr")}<span>Partager</span></button>'
    savoir = f'<section class="savoir"><h3>À savoir</h3><p>{esc(r["info"])}</p></section>' if r.get("info") and not r.get("vagues") else ""
    site = f'<a href="{esc(r["page"])}" target="_blank" rel="noopener">Site de la course</a>' if r.get("page") and r["page"] not in (r.get("inscription"), fiche) else ""
    return (f'<div class="dlg pre" id="fiche-pre" data-id="{rid}"><div class="dlg-panel fi wide{" annul" if E.annul else ""}" style="{dcs(disc_of(r))}"><a class="dlg-x" href="/" aria-label="Fermer">×</a>'
            f'<div class="dcols"><div class="dcl">{fiche_tete(r)}{annul}{fst}{vl}<div class="actions">{cta}</div><div class="arow">{row}</div>{sources_html(r)}<div class="links">{site}<a href="/#contact-{rid}">Signaler une erreur</a></div></div>'
            f'<div class="dcr"><div class="detail">{vagues_html(E)}{formats_html(r, E)}{savoir}{autres_html(r, E, races)}</div></div></div></div></div>')


# sans JavaScript, la fiche est un bloc ordinaire en haut de la page, suivi du résumé, des courses voisines et de toutes les courses ; le reste de l'accueil (recherche, carte, liste) a besoin du script
SANS_JS = ("<noscript><style>.pre{position:static;display:block;padding:0;background:none}.pre .dlg-panel.fi{min-height:0;max-height:none;width:auto;max-width:1240px;margin:16px auto;box-shadow:none;overflow:visible}"
           ".pre .dlg-panel .dlg-x,.pre .ab-fav,.pre .ab-shr,.pre .alerte,.wrap>:not(.allr,.sitefoot){display:none!important}.pre .srcs{display:block}.pre .links{display:flex}.cplus{display:block}</style></noscript>")


# ---------------------------------------------------------------- page
# couleurs, tailles et arrondis : les jetons de la page d'accueil (assets/jetons.css, écrit par split_assets.py)
JETONS = open("assets/jetons.css", encoding="utf-8").read() if os.path.exists("assets/jetons.css") else ""
CSS = JETONS + """
:root{--muted:var(--fg-2)}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:var(--t4)/1.5 var(--body)}
a{color:var(--accent-ink)}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;max-width:1040px;margin:0 auto;padding:14px 16px}
.brand{display:inline-flex;align-items:center;gap:10px;color:var(--fg);text-decoration:none;font-weight:700;font-size:1.15rem;letter-spacing:-.02em}
.brand svg{width:38px;height:38px}
.all{font-size:.92rem;font-weight:600;text-decoration:none}
main{max-width:1040px;margin:0 auto;padding:8px 16px 40px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:22px;padding:clamp(18px,3vw,32px);display:grid;gap:26px;grid-template-columns:minmax(0,300px) minmax(0,1fr)}
@media (max-width:720px){.card{grid-template-columns:minmax(0,1fr)}.card>div:first-child{width:min(68%,260px);margin:0 auto}td{white-space:nowrap}}
.poster{width:100%;height:auto;border-radius:14px;display:block;box-shadow:0 10px 30px rgba(0,0,0,.12)}
.ph{aspect-ratio:3/4;border-radius:14px;background:linear-gradient(transparent 45%,rgba(20,16,12,.62)),var(--art) center/cover,#9cc4d6;display:flex;align-items:flex-end;padding:18px;color:#fff;font-weight:700;font-size:1.4rem;line-height:1.1;box-shadow:0 10px 30px rgba(0,0,0,.12)}
.when{color:var(--hot);font-weight:700;font-size:var(--t3);margin:0}
h1{font-size:clamp(1.9rem,4.5vw,2.8rem);line-height:1.05;letter-spacing:-.03em;margin:6px 0 10px}
.where{color:var(--muted);margin:0 0 14px}
.tags{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px;padding:0;list-style:none}
.tags li{border:1px solid var(--line);border-radius:999px;padding:3px 12px;font-size:.88rem;font-weight:600}
.tags .st{background:var(--accent-soft);color:var(--accent-ink);border-color:transparent}
.annul{margin:12px 0 0;padding:12px 14px;border-radius:var(--r2);background:var(--bad-soft);color:var(--bad)}.annul a{color:inherit}
.cta{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 22px}
.btn{display:inline-flex;align-items:center;gap:8px;border-radius:999px;padding:11px 20px;font-weight:700;text-decoration:none;border:1px solid var(--line);color:var(--fg);background:var(--surface)}
.btn.main{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.btn.map{color:var(--accent-ink)}
.tbl{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.95rem}
th,td{text-align:left;padding:9px 10px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:var(--t2);color:var(--muted);font-weight:600}
td.n{white-space:nowrap}
.note{color:var(--muted);font-size:.86rem}
.src{margin-top:18px;color:var(--muted);font-size:.84rem}
.src a{color:inherit}
.rels{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));margin-top:22px}
.rel h2{font-size:1.1rem;margin:0 0 10px;letter-spacing:-.02em}
.rel ul{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.rel a{display:grid;gap:2px;padding:12px 14px;border:1px solid var(--line);border-radius:14px;background:var(--surface);text-decoration:none;color:var(--fg)}
.rel a:hover{border-color:var(--accent)}
.rel span{color:var(--muted);font-size:.88rem}
footer{max-width:1040px;margin:0 auto;padding:0 16px 40px;color:var(--muted);font-size:.86rem}
"""


def page(r, logo, has_og, has_trk, races=(), data_date=None):
    rid = r["id"]; url = f"{SITE}/course/{su(rid)}/"
    disc = disc_of(r); dl = date_range(r)
    s = summary(r)
    a = d_of(r["date"]); b = d_of(r.get("fin") or r["date"])
    when = f"{a.day} {MOIS[a.month - 1]}" if a == b else (f"{a.day}–{b.day} {MOIS[b.month - 1]}" if a.month == b.month else f"{a.day} {MOIS[a.month - 1]} – {b.day} {MOIS[b.month - 1]}")
    title = f"{r['nom']} {a.year}{', course annulée' if r.get('annule') else ''}, {when}, {r.get('commune', '')} | Dossard Péi"
    # titles over 70 characters are cut in results (Bing flags them): drop the site name, then the town
    if len(title) > 70: title = title.rsplit(" | ", 1)[0]
    if len(title) > 70: title = title.rsplit(", ", 1)[0]
    desc = f"{r['nom']} : {DISC[disc].lower()} {'le ' if not r.get('fin') or r['fin'] == r['date'] else ''}{dl} {a_commune(r.get('commune', ''))}, La Réunion."
    if r.get("annule"): desc = f"Course annulée. {desc}"
    else:
        if s: desc += f" {s}."
        # 160 characters at most (longer descriptions are cut in results): shorter ending, then without the summary
        for end in (" Horaires, tarifs, parcours et lien d'inscription.", " Horaires, tarifs et inscription.", ""):
            if len(desc + end) <= 160: break
        if len(desc + end) > 160 and s:
            desc = desc[: -len(f" {s}.")]
            end = " Horaires, tarifs et inscription." if len(desc) <= 127 else ""
        desc += end
    img = f"{SITE}/og/{rid}.jpg" if has_og else f"{SITE}/og/home.jpg"
    poster = r.get("poster_lg") or r.get("poster")
    lieu = r.get("lieu") if r.get("lieu") and r.get("lieu") != r.get("commune") else ""
    now_reu = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    today = now_reu[:10]   # Réunion time (UTC+4), not the server's
    past = (r.get("fin") or r["date"]) < today
    # JSON-LD
    ev = {"@context": "https://schema.org", "@type": "SportsEvent", "name": r["nom"], "startDate": r["date"], "endDate": r.get("fin") or r["date"],
          "eventStatus": "https://schema.org/EventCancelled" if r.get("annule") else "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
          "sport": SPORT[disc], "url": url, "description": desc,
          "location": {"@type": "Place", "name": lieu or r.get("commune", ""),
                       "address": {"@type": "PostalAddress", "addressLocality": r.get("commune", ""), "addressRegion": "La Réunion", "addressCountry": "RE"}}}
    if r.get("ll"): ev["location"]["geo"] = {"@type": "GeoCoordinates", "latitude": r["ll"][0], "longitude": r["ll"][1]}
    if poster or has_og: ev["image"] = [img] + ([f"{SITE}/{poster}"] if poster else [])
    org = {"@type": "Organization", "name": r.get("org") or r["nom"], **({"url": r["page"]} if r.get("page") else {})}
    ev["organizer"] = org
    # offers (tarifs): one per épreuve whose price is known (Google flags offers without price), with its own
    # registration link and status; several prices give a range « de … à … € »
    def avail(x, top=False):
        if x.get("complet") or (top and r.get("complet")): return "https://schema.org/SoldOut"
        if x.get("clos") or (x.get("limite") and x["limite"] < today) or (top and (r.get("clos") or past)): return "https://schema.org/SoldOut"
        if (x.get("ouverture") and x["ouverture"] > now_reu) or (x.get("avenir") and not x.get("ouverture")): return "https://schema.org/PreOrder"
        return "https://schema.org/InStock"
    reg = r.get("inscription") or r.get("fiche") or r.get("page")
    offs = []
    for e in r.get("epreuves", []):
        pr = price_num(e.get("prix"))
        if pr is None or e.get("type") == "jeunes" and pr == 0: continue
        o = {"@type": "Offer", "name": e.get("nom") or r["nom"], "price": pr, "priceCurrency": "EUR",
             "availability": avail({**{k: r.get(k) for k in ("ouverture", "avenir", "limite", "clos")}, **{k: v for k, v in e.items() if v not in (None, "")}}),
             "validFrom": e.get("ouverture") or r.get("ouverture") or (data_date or today)}
        if e.get("url") or reg: o["url"] = e.get("url") or reg
        if e.get("limite") or r.get("limite"): o["validThrough"] = e.get("limite") or r.get("limite")
        offs.append(o)
    if offs and not r.get("annule"):
        ps = [o["price"] for o in offs]
        if len(offs) == 1:
            ev["offers"] = offs[0]
        else:
            ev["offers"] = {"@type": "AggregateOffer", "lowPrice": min(ps), "highPrice": max(ps), "offerCount": len(offs), "priceCurrency": "EUR",
                            "availability": next((x for x in ("https://schema.org/InStock", "https://schema.org/PreOrder") if any(o["availability"] == x for o in offs)), "https://schema.org/SoldOut"), "validFrom": r.get("ouverture") or (data_date or today), "offers": offs,
                            **({"url": reg} if reg else {})}
    ld = json.dumps(ev, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Dossard Péi"><meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{esc(r['nom'])}, {esc(dl)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f2f2f7" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0d1626" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/fonts/fonts.css">
<script type="application/ld+json">{ld}</script>
<script data-goatcounter="https://dossardpei.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<style>{CSS}</style></head><body>
<header class="top"><a class="brand" href="/">{logo}<span>Dossard Péi</span></a><a class="all" href="/">Toutes les courses →</a></header>
<main>{SANS_JS}{fiche_pre(r, races, now_reu, not r.get("approx") and not r.get("annule"))}<section class="cfiche cplus" aria-label="Résumé"><p class="lead">{esc(lead(r, today, now_reu, past))}</p>{related(r, races)}{see_also(r)}</section></main>
<footer>Dossard Péi, toutes les courses de La Réunion au même endroit.&emsp;<a href="/">dossardpei.re</a>&emsp;<a href="/#contact">Nous contacter</a></footer>
</body></html>
"""


HOME_HEAD = re.compile(r'<link rel="canonical"[^>]*>|<meta property="og:[^>]*>|<meta name="twitter:card"[^>]*>|'
                       r'<script type="application/ld\+json">.*?</script>|<title>.*?</title>|<meta name="description"[^>]*>', re.S)


# ---------------------------------------------------------------- finished races
TERM = "state/terminees.json"   # {id: {nom, date, fin, commune, lieu, epreuves, until}}: pages kept after the race
KEEP_DAYS = 180                 # « quelques mois » after the race


def norm_name(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").replace("œ", "oe").replace("Œ", "Oe").replace("æ", "ae")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(19|20)\d\d\b|\b\d+(e|eme|ème)\b|\bedition\b", " ", s)
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", s).split() if w not in {"la", "le", "les", "de", "du", "des", "d", "l", "et", "a"})


def term_record(r):
    """what a finished race's page needs (the race itself is no longer in data.json)"""
    end = d_of(r.get("fin") or r["date"])
    return {"nom": r["nom"], "date": r["date"], **({"fin": r["fin"]} if r.get("fin") and r["fin"] != r["date"] else {}),
            "commune": r.get("commune", ""), **({"lieu": r["lieu"]} if r.get("lieu") else {}), **({"org": r["org"]} if r.get("org") else {}),
            **({"page": r.get("page") or r.get("fiche")} if r.get("page") or r.get("fiche") else {}),
            "epreuves": [{k: e[k] for k in ("nom", "km", "dp", "type") if e.get(k) not in (None, "")} for e in r.get("epreuves", [])][:12],
            "until": (end + dt_mod.timedelta(days=KEEP_DAYS)).isoformat()}


def snapshot_race(path, rid):
    """the race as the page last showed it (its embedded data snapshot)"""
    try:
        t = open(path, encoding="utf-8").read()
        m = re.search(r'<script type="application/json" id="snapshot">(.*?)</script>', t, re.S)
        if m:
            return next((r for r in json.loads(m.group(1).replace("<\\/", "</")).get("races", []) if r.get("id") == rid), None)
    except Exception:
        pass
    return None


def a_commune(c):
    """« à Saint-Leu », « au Tampon », « aux Avirons »"""
    return "au " + c[3:] if c.startswith("Le ") else "aux " + c[4:] if c.startswith("Les ") else "à " + c


def ended_page(rid, t, logo, races):
    """« Course terminée » (ou annulée) : le même en-tête que la fiche, où trouver les résultats, la prochaine édition si elle
    est connue, et les courses à venir, dans la commune puis à La Réunion"""
    now_reu = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M"); today = now_reu[:10]
    a = d_of(t["date"]); b = d_of(t.get("fin") or t["date"])
    when = date_range({"date": t["date"], "fin": t.get("fin")})
    nn = norm_name(t["nom"])
    up = sorted([r for r in races if (r.get("fin") or r["date"]) >= today and not r.get("annule")], key=lambda r: r["date"])
    nxt = next((r for r in up if norm_name(r["nom"]) == nn and r["date"] > t["date"]), None)
    up = [r for r in up if not Etat(r, now_reu).stop()]   # les prochaines où l'on peut encore s'inscrire
    near = [r for r in up if r.get("commune") == t.get("commune") and r is not nxt][:3]
    soon = [r for r in up if r is not nxt and r not in near][:6 - len(near)]
    cartes = lambda titre, xs: f'<section class="autres"><h2>{titre}</h2><div class="epcs">{"".join(autre_html(r, now_reu, "h3") for r in xs)}</div></section>' if xs else ""
    K = sorted({float(e["km"]) for e in t.get("epreuves", []) if e.get("km") and e.get("type") != "jeunes"}, reverse=True); kms = [f1(k) for k in K]
    kms = "" if not kms else (", ".join(kms[:-1]) + " et " + kms[-1] if len(kms) > 1 else kms[0]) + " km"
    ann = bool(t.get("annule"))   # a cancelled race whose date has passed: same page, « Course annulée »
    title = f"{t['nom']} {a.year}, course {'annulée' if ann else 'terminée'} | Dossard Péi"
    desc = (f"{t['nom']}, prévu {'le ' if a == b else ''}{when} {a_commune(t.get('commune', ''))}, a été annulé." if ann else
            f"{t['nom']} a eu lieu {'le ' if a == b else ''}{when} {a_commune(t.get('commune', ''))}.") + " Les prochaines courses de La Réunion sont sur Dossard Péi."
    qui = ", ".join(x for x in (kms, "organisé par " + t["org"] if t.get("org") else "") if x); qui = qui[:1].upper() + qui[1:]
    ou = re.sub(r"^https?://(www\.)?", "", t.get("page") or "").split("/")[0]
    lien = f'<a class="lig" href="{esc(t["page"])}" target="_blank" rel="noopener"><span class="gd-l"><small>{"Prochaine édition" if ann else "Résultats et prochaine édition"}</small><b>{esc(ou)}</b></span><span class="gd-go out" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M8 16 17 7M9 7h8v8"/></svg></span></a>' if ou else ""
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex, follow">
<meta name="theme-color" content="#f2f2f7" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0d1626" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/fonts/fonts.css">
<script data-goatcounter="https://dossardpei.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<style>{FIN_CSS}</style></head><body>
<header class="top"><a class="brand" href="/">{logo}<span>Dossard Péi</span></a><a class="all" href="/">Toutes les courses</a></header>
<main><article class="fi fin{' annul' if ann else ''}" style="{dcs(disc_of(t))}">{fiche_tete({**t, "id": rid})}
<div class="corps"><div class="fst"><span class="{'bad' if ann else 'off'}">{'Course annulée' if ann else 'Course terminée'}</span></div>{f'<p class="vline">{esc(qui)}</p>' if qui else ''}
<div class="actions"><a class="cta" href="/">Voir les courses à venir</a></div>
{f'<div class="trkfoot">{lien}</div>' if lien else ''}{cartes("Prochaine édition", [nxt]) if nxt else ''}
{cartes("Prochaines courses " + esc(a_commune(t.get("commune", ""))), near)}
{cartes("Prochaines courses à La Réunion", soon)}</div></article></main>
<footer>Une erreur, une question ? <a href="/#contact">Nous contacter</a></footer>
</body></html>
"""


# styles de la page « Course terminée » : les jetons du site et la partie commune de la fiche (assets/fiche.css, écrit par split_assets.py)
FICHE_COMMUNE = open("assets/fiche.css", encoding="utf-8").read() if os.path.exists("assets/fiche.css") else ""
FIN_CSS = JETONS + FICHE_COMMUNE + """
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--bg);color:var(--fg);font:var(--t4)/1.5 var(--body)}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}.nw{white-space:nowrap}a{color:var(--accent-ink)}
.top,main,footer{max-width:760px;margin:0 auto;padding:0 16px}.top{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:64px}
.brand{display:inline-flex;align-items:center;gap:10px;min-height:44px;color:var(--fg);text-decoration:none;font-weight:700;font-size:var(--t4);letter-spacing:-.02em}.brand svg{width:36px;height:36px}
.all{display:inline-flex;align-items:center;min-height:44px;font-size:var(--t3);font-weight:600;text-decoration:none}
.fin{overflow:hidden;border-radius:var(--r4);background:var(--surface)}.corps{padding:0 20px 24px}.trkfoot{margin-top:18px}.autres{margin-top:26px}
.dlg-art{background-size:cover;background-position:center}""" + "".join(f".art-{k}{{background-image:url(/art/{k}.svg)}}" for k in ("trail", "route", "marche", "cross", "multisport", "relais", "jeunes", "autre")) + """
.autres h2{margin:0 0 12px;font-size:var(--t5);line-height:1.2;font-weight:800;letter-spacing:-.02em}
footer{padding:20px 16px 40px;color:var(--fg-2);font-size:var(--t3)}footer a{display:inline-block;padding:10px 0}
@media (max-width:760px){main{padding:0}.fin{border-radius:var(--r4) var(--r4) 0 0}}
@media (min-width:761px){.corps{padding:0 28px 28px}.epcs:has(>:nth-child(2)){grid-template-columns:1fr 1fr}}
"""


def all_races_block(races, today):
    """Plain HTML list of every race to come, at the bottom of the home page (and so of every race page): a link to each
    race page that search engines see without running the script (until now they only found the pages through the sitemap)."""
    up = sorted([r for r in races if (r.get("fin") or r["date"]) >= today], key=lambda r: (r["date"], r["nom"]))
    by = {}
    for r in up: by.setdefault(r["date"][:7], []).append(r)
    parts = []
    for ym, rs in by.items():
        y, m = ym.split("-")
        li = "".join(f'<li><a href="/course/{esc(su(r["id"]))}/">{esc(r["nom"])}</a> <span>{d_of(r["date"]).day}'
                     f'{"–" + str(d_of(r["fin"]).day) if r.get("fin") and r["fin"] != r["date"] and r["fin"][:7] == ym else ""}'
                     f', {esc(r.get("commune", ""))}{" (annulée)" if r.get("annule") else ""}</span></li>' for r in rs)
        sl = f"{MSLUG[int(m) - 1]}-{y}"
        hd = f'<a href="/calendrier/{sl}/">{MOIS[int(m) - 1].capitalize()} {y}</a>' if sl in TH_SLUGS else f"{MOIS[int(m) - 1].capitalize()} {y}"
        parts.append(f'<div><h3>{hd}</h3><ul>{li}</ul></div>')
    # folded by default (the list above already shows them); the links are in the page either way.
    # The count matches the one at the top of the list (cancelled races left out), cancelled ones named apart.
    n_ann = sum(1 for r in up if r.get("annule"))
    count = f'{len(up) - n_ann}' + (f', plus {n_ann} annulée{"s" if n_ann > 1 else ""}' if n_ann else '')
    return (f'<!--toutes-courses--><details class="allr"><summary><h2>Toutes les courses à venir <span>({count})</span></h2></summary>'
            f'<p class="allr-nav">Calendriers : <a href="/calendrier/">tous</a>'
            + "".join(f', <a href="/calendrier/{sl}/">{esc(lb)}</a>' for sl, lb in TH_LINKS) + '</p>'
            f'<div class="allr-g">{"".join(parts)}</div></details><!--/toutes-courses-->')

# ---------------------------------------------------------------- S4: theme pages (/calendrier/…)
# Plain static pages that answer the searches people (and AI assistants) make: « courses ce week-end à La Réunion »,
# « calendrier trail Réunion décembre »… Each one: a factual introduction, the list of races (links to the race pages),
# links to the other theme pages, ItemList structured data. Rebuilt at each run, so « ce week-end » follows the days.
CAL = "calendrier"
MSLUG = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre"]
MONTHS_AHEAD = 6   # month pages: the current month and the next 5 (further ones hold one or two races, thin pages)
THEMES = {"trail": ("Trail", "trails", "Calendrier trail à La Réunion : tous les trails à venir"),
          "route": ("Route", "courses sur route", "Courses sur route à La Réunion : le calendrier"),
          "cross": ("Cross", "cross", "Cross à La Réunion : le calendrier")}


def race_state(r, today, now_reu):
    """one short registration word for a list: from the formats' states (adult formats)"""
    if r.get("annule"): return "annulée"
    eps = [e for e in r.get("epreuves", []) if e.get("type") != "jeunes"] or [{}]
    st = [ep_state(r, e, today, now_reu) for e in eps]
    op = sorted(x.split(":", 1)[1] for x in st if x.startswith("ouvert"))
    if op: return "inscriptions ouvertes" + (f" jusqu’au {day_month(max(op))}" if all(op) else "")
    if "avenir" in st: return "inscriptions bientôt"
    if set(st) == {"complet"}: return "complet"
    return "inscriptions closes"


def cal_list(rs, today, now_reu, group=True, titre=None):
    """les courses, une par ligne (même dessin que sur la page d'une course) ; group=False : rangées par mois (listes longues)"""
    li = lambda xs: '<div class="epcs">' + "".join(autre_html(r, now_reu, "h3", f', {esc(DISC[disc_of(r)].lower())}{(", " + summary(r)) if summary(r) else ""}') for r in xs) + "</div>"
    if group: return f'<h2>{titre or (str(len(rs)) + " courses" if len(rs) > 1 else "1 course")}</h2>{li(rs)}'
    by = {}
    for r in rs: by.setdefault(r["date"][:7], []).append(r)
    out = []
    for k, xs in by.items():
        y, m = k.split("-"); sl = f"{MSLUG[int(m) - 1]}-{y}"; t = f"{MOIS[int(m) - 1].capitalize()} {y}"
        out.append(f'<h2>{f"<a href=/{CAL}/{sl}/>{t}</a>" if sl in TH_SLUGS else t}</h2>{li(xs)}')
    return "".join(out)


def counts(rs):
    """« 11 trails, 5 courses sur route et 1 cross »"""
    n = {}
    for r in rs:
        if r.get("annule"): continue
        n[disc_of(r)] = n.get(disc_of(r), 0) + 1
    lab = {"trail": ("trail", "trails"), "route": ("course sur route", "courses sur route"), "cross": ("cross", "cross"),
           "multisport": ("épreuve multisport", "épreuves multisport"), "relais": ("relais", "relais"),
           "marche": ("rando ou marche", "randos ou marches"), "jeunes": ("course jeunes", "courses jeunes"), "autre": ("autre course", "autres courses")}
    xs = [f"{v} {lab[k][v > 1]}" for k, v in sorted(n.items(), key=lambda kv: -kv[1])]
    return (", ".join(xs[:-1]) + " et " + xs[-1]) if len(xs) > 1 else (xs[0] if xs else "")


def longest(rs):
    best = None
    for r in rs:
        for e in r.get("epreuves", []):
            if e.get("km") and not r.get("annule") and (not best or e["km"] > best[1]["km"]): best = (r, e)
    if not best: return ""
    r, e = best
    return f" Le plus long : {r['nom']} ({fmt_km(e['km'])} km{', ' + thou(e['dp']) + ' m D+' if e.get('dp') else ''})."


def theme_page(slug, title, desc, h1, intro, body, nav, logo, rs):
    url = f"{SITE}/{CAL}/{slug + '/' if slug else ''}"
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": h1, "url": url, "numberOfItems": len(rs),
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/course/{su(r['id'])}/", "name": r["nom"]} for i, r in enumerate(rs)]}
    ldj = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    upd = f"Informations mises à jour le {day_month(UPDATED)} {UPDATED[:4]}." if UPDATED else ""
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:url" content="{url}"><meta property="og:title" content="{esc(h1)}">
<meta property="og:description" content="{esc(desc)}"><meta property="og:image" content="{SITE}/og/home.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#f2f2f7" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0d1626" media="(prefers-color-scheme: dark)">
<link rel="stylesheet" href="/fonts/fonts.css">
<script data-goatcounter="https://dossardpei.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<script type="application/ld+json">{ldj}</script>
<style>{CSS}
.lead{{font-size:1.05rem;margin:0 0 6px}} .upd{{color:var(--muted);font-size:.86rem;margin:0}}
ul.up{{list-style:none;padding:0;margin:10px 0 0;display:grid;gap:8px}} ul.up a{{display:flex;flex-direction:column;min-height:44px;justify-content:center;padding:8px 12px;border-radius:12px;background:var(--surface);border:1px solid var(--line);text-decoration:none;color:inherit}}
ul.up a:hover{{border-color:var(--accent)}} ul.up span{{color:var(--muted);font-size:.92rem}} h2{{font-size:1.15rem;margin:26px 0 0}} h2 a{{color:inherit}}
.cnav{{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0;padding:0;list-style:none}} .cnav a{{display:inline-block;padding:6px 12px;border-radius:99px;border:1px solid var(--line);text-decoration:none;font-weight:600;font-size:.92rem}}
.cnav a[aria-current]{{background:var(--accent-soft);border-color:transparent}}</style></head><body>
<header class="top"><a class="brand" href="/">{logo}<span>Dossard Péi</span></a><a class="all" href="/">Toutes les courses →</a></header>
<main><h1>{esc(h1)}</h1>
<p class="lead">{esc(intro)}</p>
<p class="upd">{upd}</p>
{body}
<h2>{"Autres calendriers" if slug else "Par mois et par discipline"}</h2><ul class="cnav">{nav}</ul></main>
<footer>Dossard Péi, toutes les courses de La Réunion au même endroit.&emsp;<a href="/">dossardpei.re</a>&emsp;<a href="/#contact">Nous contacter</a></footer>
</body></html>
"""


def short(t, n=160):
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0] + "…"


FILTRE_JS = """// /calendrier/<page>/ : opens the site with the page's filter (read by the app from the address)
(function () {
  try {
    var m = location.pathname.match(/^\\/calendrier\\/([a-z0-9-]+)\\/?$/);
    if (!m || location.search) return;
    var s = m[1], q = "", M = """ + json.dumps({x: i + 1 for i, x in enumerate(MSLUG)}) + """;
    if (s === "ce-week-end") q = "quand=we";
    else if (/^(trail|route|cross)$/.test(s)) q = "type=" + s;
    else { var x = s.match(/^([a-z]+)-(\\d{4})$/); if (x && M[x[1]]) q = "mois=" + x[2] + "-" + ("0" + M[x[1]]).slice(-2); }
    if (q) history.replaceState(history.state, "", location.pathname + "?" + q + location.hash);
  } catch (e) {}
})();
"""


def llms_txt(races):
    """/llms.txt: the site presented to AI assistants (format proposed at llmstxt.org): what it is, the calendar
    pages, every race to come in one line with a link to its page, the clubs. Rebuilt at each run."""
    now_reu = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    today = now_reu[:10]
    up = sorted([r for r in races if (r.get("fin") or r["date"]) >= today], key=lambda r: (r["date"], r["nom"]))
    live = [r for r in up if not r.get("annule")]
    out = ["# Dossard Péi", "",
           "> Toutes les courses à pied de La Réunion au même endroit : trail, route, cross, multisport. Pour chaque course : "
           "date, lieu, formats (distance, dénivelé), tarifs, état des inscriptions et lien d’inscription officiel.", "",
           f"Calendrier mis à jour toutes les heures à partir des plateformes d’inscription (Sport PRO, Top Chrono, Chrono Run 974, UTOI…) "
           f"et des sites des organisateurs. {len(live)} courses à venir au {day_month(today)} {today[:4]}"
           + (f" ({counts(live)})" if live else "") + ". Les informations de chaque fiche datent de la dernière synchronisation ; "
           "en cas de doute, la plateforme d’inscription fait foi.", "",
           "## Calendriers", "",
           f"- [Tous les calendriers]({SITE}/{CAL}/) : par week-end, par mois et par discipline"]
    for sl, lb in TH_LINKS:
        desc = {"ce-week-end": "les courses du prochain week-end", "trail": "tous les trails à venir", "route": "toutes les courses sur route à venir",
                "cross": "tous les cross à venir"}.get(sl, ("les courses d’" if lb[:1] in "AEIOUaeiou" else "les courses de ") + lb.lower())
        out.append(f"- [{lb}]({SITE}/{CAL}/{sl}/) : {desc}")
    out += ["", "## Courses à venir", ""]
    for r in up:
        st = race_state(r, today, now_reu)
        sm = summary(r)
        out.append(f"- [{r['nom']}]({SITE}/course/{su(r['id'])}/) : {date_range(r)}, {r.get('commune', '')} ; {DISC[disc_of(r)].lower()}"
                   + (f", {sm}" if sm else "") + f" ; {st}")
    out += ["", "## Clubs", "",
            f"- [Clubs péi]({SITE}/clubs/) : annuaire des clubs de course à pied et de trail de La Réunion (coordonnées, lieux d’entraînement, courses organisées)",
            "", "## Optional", "",
            f"- [Plan du site]({SITE}/sitemap.xml)",
            f"- [Contact]({SITE}/#contact) : signaler une course ou une erreur", ""]
    return nbsp_txt("\n".join(out)) if "nbsp_txt" in globals() else "\n".join(out)


def theme_pages(races, logo):
    """{relative path: html} of the /calendrier/ pages, and the list of (slug, label) for the links"""
    now_reu = (dt_mod.datetime.now(dt_mod.timezone.utc) + dt_mod.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    today = now_reu[:10]; td = d_of(today)
    up = sorted([r for r in races if (r.get("fin") or r["date"]) >= today], key=lambda r: (r["date"], r["nom"]))
    live = [r for r in up if not r.get("annule")]
    pages, links = {}, []
    # ce week-end: Friday to Sunday of the current week (from today on); on Monday-Thursday, the coming one
    fri = td + dt_mod.timedelta(days=(4 - td.weekday()) % 7 if td.weekday() < 4 else 0)
    if td.weekday() >= 4: fri = td - dt_mod.timedelta(days=td.weekday() - 4)
    sun = fri + dt_mod.timedelta(days=2); a, b = max(fri, td).isoformat(), sun.isoformat()
    we = [r for r in up if r["date"] <= b and (r.get("fin") or r["date"]) >= a]
    sat = fri + dt_mod.timedelta(days=1)
    wlab = (f"samedi {sat.day} et dimanche {sun.day} {MOIS[sun.month - 1]}" if sat.month == sun.month
            else f"samedi {sat.day} {MOIS[sat.month - 1]} et dimanche {sun.day} {MOIS[sun.month - 1]}") + f" {sun.year}"
    links.append(("ce-week-end", "Ce week-end"))
    months = []
    for r in up:
        k = r["date"][:7]
        if k not in months: months.append(k)
    lim = f"{td.year + (td.month + MONTHS_AHEAD - 1 - 1) // 12}-{(td.month + MONTHS_AHEAD - 1 - 1) % 12 + 1:02d}"
    months = [k for k in months if k <= lim]
    for k in months:
        y, m = k.split("-"); links.append((f"{MSLUG[int(m) - 1]}-{y}", f"{MOIS[int(m) - 1].capitalize()} {y}"))
    for k, (lab, plur, _) in THEMES.items():
        if any(k in [typ(e) for e in r.get("epreuves", [])] for r in live): links.append((k, lab))
    nav = lambda cur: "".join(f'<li><a href="/{CAL}/{sl}/"{" aria-current=page" if sl == cur else ""}>{esc(lb)}</a></li>' for sl, lb in links) + \
        (f'<li><a href="/{CAL}/"{" aria-current=page" if cur == "" else ""}>Tous les calendriers</a></li>')

    lwe = [r for r in we if not r.get("annule")]
    if lwe:
        intro = (f"Ce week-end ({wlab}), {len(lwe)} course{'s' if len(lwe) > 1 else ''} à La Réunion : {counts(lwe)}. "
                 + " ; ".join(f"{r['nom']} {a_commune(r.get('commune', ''))}" for r in lwe[:6]) + "." + longest(lwe))
        body = cal_list(we, today, now_reu)
    else:
        nxt = live[:6]
        intro = f"Aucune course n’est annoncée à La Réunion ce week-end ({wlab}). Les prochaines : " + \
            " ; ".join(f"{r['nom']} le {date_range(r)} {a_commune(r.get('commune', ''))}" for r in nxt[:3]) + "."
        body = cal_list(nxt, today, now_reu, titre="Prochaines courses")
    pages["ce-week-end"] = theme_page("ce-week-end", "Courses à pied ce week-end à La Réunion | Dossard Péi",
                                      short(intro), "Les courses à pied ce week-end à La Réunion", intro, body, nav("ce-week-end"), logo, we or live[:6])
    for k in months:
        y, m = k.split("-"); mois = MOIS[int(m) - 1]; slug = f"{MSLUG[int(m) - 1]}-{y}"
        rs = [r for r in up if r["date"][:7] == k]; lrs = [r for r in rs if not r.get("annule")]
        ann = len(rs) - len(lrs)
        intro = (f"En {mois} {y}, Dossard Péi recense {len(lrs)} course{'s' if len(lrs) > 1 else ''} à pied à La Réunion"
                 + (f" : {counts(lrs)}" if lrs else "") + "."
                 + (f" Du {d_of(lrs[0]['date']).day} au {d_of(lrs[-1]['date']).day} {mois} : {lrs[0]['nom']} ouvre le mois, {lrs[-1]['nom']} le termine." if len(lrs) > 1 else "")
                 + longest(lrs) + (f" {ann} course{'s' if ann > 1 else ''} annulée{'s' if ann > 1 else ''}." if ann else ""))
        pages[slug] = theme_page(slug, f"Calendrier des courses à La Réunion : {mois} {y} | Dossard Péi", short(intro),
                                 f"Courses à pied à La Réunion en {mois} {y}", intro, cal_list(rs, today, now_reu), nav(slug), logo, rs)
    for k, (lab, plur, ttl) in THEMES.items():
        rs = [r for r in up if k in [typ(e) for e in r.get("epreuves", [])]]
        lrs = [r for r in rs if not r.get("annule")]
        if not lrs: continue
        last = d_of(lrs[-1]["date"])
        intro = (f"{len(lrs)} {plur if len(lrs) > 1 else plur.rstrip('s') if k != 'cross' else 'cross'} à venir à La Réunion "
                 f"d’ici {MOIS[last.month - 1]} {last.year}, du plus proche au plus lointain. {'Prochaine course' if k == 'route' else 'Prochain'} : {lrs[0]['nom']}, le {date_range(lrs[0])} {a_commune(lrs[0].get('commune', ''))}."
                 + longest(lrs))
        pages[k] = theme_page(k, f"{ttl} | Dossard Péi" if len(ttl) <= 56 else ttl, short(intro),
                              {"trail": "Les trails à La Réunion", "route": "Les courses sur route à La Réunion", "cross": "Les cross à La Réunion"}[k],
                              intro, cal_list(rs, today, now_reu, group=False), nav(k), logo, rs)
    # hub
    intro = (f"Tous les calendriers des courses à pied de La Réunion : {len(live)} courses à venir ({counts(live)}). "
             "Par week-end, par mois ou par discipline, chaque course renvoie vers sa fiche : horaires, tarifs, parcours et inscription.")
    body = ""   # la liste complète est plus bas dans la page (« Toutes les courses à venir »)
    pages[""] = theme_page("", "Calendrier des courses à pied à La Réunion | Dossard Péi", short(intro),
                           "Calendrier des courses à pied à La Réunion", intro, body, nav(""), logo, live)
    return pages, links


def app_page(idx, static_doc, rid):
    """The page of a race = the full site (same as a click on the race: list behind, race open in the
    dialog), with the race's own title, description, share image and structured data.
    S1 (25/11/2026): the race's own summary (title, summary sentence, table of formats, related races) is now real,
    visible content at the top of the body, no longer inside <noscript>. Search engines and AI assistants that do not
    run JavaScript read it first; with JavaScript it is hidden at once (the « sky » script at the top of the page sets
    html[data-mood] before the block is parsed) and the site shows the same race in its dialog, so nothing changes
    for visitors."""
    sh, _, sb = static_doc.partition("</head>")
    tags = "".join(re.findall(r'<title>.*?</title>|<meta name="description"[^>]*>|<link rel="canonical"[^>]*>|<meta property="og:[^>]*>|'
                              r'<meta name="twitter:card"[^>]*>|<script type="application/ld\+json">.*?</script>', sh, re.S))
    m = re.search(r"<main>(.*)</main>", sb, re.S)
    # index.html has no </head> / <body> tags: the head ends with the first </style>, the page starts at <div class="wrap">
    i = idx.find('<div class="wrap">')
    if i < 0:
        return static_doc
    head, body = HOME_HEAD.sub("", idx[:i]), idx[i:]
    # the site opens the race of /course/<id>/ itself (it reads the address); at the permanent address /course/<slug>/,
    # /course/ouvrir.js gives it the id first (#c-<id>, which the app reads before the address)
    j = head.find("<style>")
    if j < 0: j = head.find('<link rel="stylesheet" href="assets/')
    head = head[:j] + tags + "\n" + head[j:] if j >= 0 else head + tags
    if rid and su(rid) != rid:
        tag = f'<script src="/course/ouvrir.js" data-c="{esc(rid)}"></script>'
        head = head.replace(OPEN_TAG, tag, 1) if OPEN_TAG in head else head.replace("</title>", "</title>" + tag, 1)
        body = body.replace(OPEN_TAG + "\n", "", 1).replace(OPEN_TAG, "", 1)   # loaded once, in the head, with the race to open
    if not m:
        return head + body
    if rid != "calendrier":   # la fiche elle-même, au début de la page (voir fiche_pre)
        return head + m.group(1) + "\n" + body.replace("<h1>Dossard Péi</h1>", '<div class="bh">Dossard Péi</div>', 1)
    blk = f'<style>{FICHE_CSS}</style>{SANS_JS_CAL}<section class="cfiche" aria-label="Calendrier">{m.group(1)}</section>\n'
    # one <h1> per page = the race's name: the site's big title « Dossard Péi » becomes a <div> drawn exactly like it
    body = body.replace("<h1>Dossard Péi</h1>", '<div class="bh">Dossard Péi</div>', 1)
    # juste après l'en-tête : le script du ciel, dans l'en-tête, a déjà marqué html[data-mood], donc la liste écrite ne se voit pas un instant quand JavaScript tourne
    k = body.find("</section>", body.find('<section class="hero2"'))
    if k > 0 and body.find('<section class="hero2"') >= 0:
        k += len("</section>")
        return head + body[:k] + blk + body[k:]
    return head + body.replace('<div class="wrap">', '<div class="wrap">' + blk, 1)


# la liste écrite des pages /calendrier/ (sans JavaScript, moteurs de recherche) : les lignes ont le dessin de la feuille du site (.fmt.autre), il ne reste que les titres et les liens
FICHE_CSS = """
html[data-mood] .cfiche{display:none}
.cfiche{max-width:760px;margin:0 auto;padding-bottom:24px}.cfiche h1{margin:0 0 10px;font:800 var(--t7)/1.12 var(--display);letter-spacing:-.035em;text-transform:none;text-wrap:balance}
.cfiche h2{margin:28px 0 12px;font:800 var(--t5)/1.25 var(--display);letter-spacing:-.02em}.cfiche h2 a{color:inherit}.cfiche .lead{margin:0 0 8px}.cfiche .upd{margin:0;font-size:var(--t2);color:var(--fg-2)}
.cfiche .fmt{background:var(--surface)}.cfiche .cnav{display:flex;flex-wrap:wrap;gap:0 20px;margin:0;padding:0;list-style:none}.cfiche .cnav a{display:inline-flex;align-items:center;min-height:44px;font-weight:600;color:var(--accent-ink)}.cfiche .cnav a[aria-current]{color:var(--fg);text-decoration:none}
"""
# sans JavaScript, la recherche, les raccourcis, la carte et la liste de l'accueil ne marchent pas : on ne les montre pas
SANS_JS_CAL = "<noscript><style>.hfind,.szrow,.soonwrap,.main,.tabbar,.ntbell,.mapfab,.skip,header.top{display:none!important}.hero2{padding-bottom:56px}</style></noscript>"


CLUBS, CLUBNAME = {}, {}


# ---------------------------------------------------------------- S3: one permanent address per race
# The address of a race no longer carries its edition: /course/trail-de-la-crete/ instead of /course/trail-de-la-crete-2027-02/,
# so it stays the same from one year to the next and keeps what it has earned in search engines (S3, 10/12/2026).
# The race keeps its id everywhere else (data.json, admin, notifications, favourites, tracks, posters, og images, GoatCounter).
# - slug = the race's own "slug" field if set (admin correction), else its id without the final « -AAAA-MM »;
# - races whose id has no edition suffix (charrette, pace…) keep their address; then, by date, the first race claims a slug,
#   a later one with the same slug keeps its id as address until the earlier one has left the data;
# - /course/<id>/ (the old address, and the one the app writes when it opens a race) becomes a redirect page to /course/<slug>/,
#   with the race's calendar file kept there for the app's « Agenda du téléphone » link;
# - state/slugs.json remembers id -> slug, so the old address of a finished race follows its « Course terminée » page.
SLUG = {}
SLUGS_FILE = "state/slugs.json"
OPEN_JS = r"""/* Dossard Péi, permanent race addresses (S3, written by tools/gen_pages.py).
   1. The app writes /course/<id>/ in the address bar when it opens a race: it becomes /course/<slug>/, the address to share.
   2. At /course/<slug>/, data-c gives the app the race to open (#c-<id>, read before the address).
   3. The « Partager » button shares https://dossardpei.re/course/<id>/?ref=partage: the link shared is the permanent one. */
(function () {
  var M = __MAP__;
  var fx = function (u) {
    return typeof u !== "string" ? u : u.replace(/(^|https:\/\/dossardpei\.re)\/course\/([a-z0-9-]+)\//g, function (a, h, i) { return M[i] ? h + "/course/" + M[i] + "/" : a; });
  };
  ["pushState", "replaceState"].forEach(function (k) {
    var f = history[k];
    if (!f || f.dpS3) return;
    history[k] = function (st, t, u) { return f.call(this, st, t, fx(u)); };
    history[k].dpS3 = 1;
  });
  try {
    var n = navigator, sh = n.share, cb = n.clipboard, wt = cb && cb.writeText;
    if (sh && !sh.dpS3) { n.share = function (d) { if (d && d.url) { var c = {}; for (var k in d) c[k] = d[k]; c.url = fx(d.url); d = c; } return sh.call(n, d); }; n.share.dpS3 = 1; }
    if (wt && !wt.dpS3) { cb.writeText = function (t) { return wt.call(cb, fx(t)); }; cb.writeText.dpS3 = 1; }
  } catch (e) {}
  var s = document.currentScript, c = s && s.getAttribute("data-c");
  if (c && !/^#/.test(location.hash)) try { history.replaceState(history.state, "", location.pathname + location.search + "#c-" + c); } catch (e) {}
})();
"""
OPEN_TAG = '<script src="/course/ouvrir.js"></script>'


def su(rid):
    """permanent address (slug) of a race id"""
    return SLUG.get(rid, rid)


def compute_slugs(races):
    """id -> slug for the races of data.json (same result at every run for the same data)"""
    ok = lambda x: bool(x) and re.fullmatch(r"[a-z0-9-]+", x) is not None
    rs = [r for r in races if ok(r.get("id")) and r.get("date")]
    out, claimed = {}, set()
    for r in rs:   # ids without an edition suffix keep their address (they have always been there)
        if not re.search(r"-\d{4}-\d{2}$", r["id"]) and not ok(r.get("slug")):
            out[r["id"]] = r["id"]; claimed.add(r["id"])
    for r in sorted(rs, key=lambda r: (r["date"], r["id"])):
        if r["id"] in out: continue
        base = r["slug"] if ok(r.get("slug")) else re.sub(r"-\d{4}-\d{2}$", "", r["id"])
        sl = base if ok(base) and base not in claimed else r["id"]
        if sl in claimed: sl = r["id"]
        out[r["id"]] = sl; claimed.add(sl)
    return out


def redirect_page(target):
    url = f"{SITE}/course/{target}/"
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Redirection…</title>'
            f'<link rel="canonical" href="{url}"><meta name="robots" content="noindex">'
            # keeps ?ref=… (notifications, GoatCounter) and #… of the old link; the meta refresh is for browsers without JavaScript
            f'<script>location.replace("/course/{target}/"+location.search+location.hash)</script>'
            f'<meta http-equiv="refresh" content="0;url=/course/{target}/"></head>'
            f'<body><a href="/course/{target}/">Voir la course</a></body></html>')


def write_if_changed(p, out, newline=None):
    if not os.path.exists(p) or open(p, encoding="utf-8", newline=newline).read() != out:
        open(p, "w", encoding="utf-8", newline=newline).write(out)



def ics(r, today=None):
    """Calendar file of a race (course/<id>/course.ics): the race with a reminder 2 days before, the closing of
    registrations with a reminder the day before at 18:00, their opening when it is announced. Times are local
    (La Réunion, UTC+4, no summer time) written in UTC; whole days are floating dates."""
    today = today or date.today().isoformat()
    rid = r["id"]; url = f"{SITE}/course/{su(rid)}/"
    def tx(v):
        return str(v or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    def fold(line):
        b = line.encode("utf-8"); out = []
        while len(b) > 74:
            cut = 74
            while cut and (b[cut] & 0xC0) == 0x80: cut -= 1
            out.append(b[:cut].decode("utf-8")); b = b" " + b[cut:]
        out.append(b.decode("utf-8")); return "\r\n".join(out)
    def hm(h):
        m = re.match(r"\s*(\d{1,2})\s*[hH:]\s*(\d{2})?", str(h or ""))
        return (int(m.group(1)), int(m.group(2) or 0)) if m and int(m.group(1)) < 24 else None
    def utc(d, h, m):
        x = dt_mod.datetime(*map(int, d.split("-")), h, m) - dt_mod.timedelta(hours=4)
        return x.strftime("%Y%m%dT%H%M00Z")
    def day(d, plus=0):
        return (date(*map(int, d.split("-"))) + dt_mod.timedelta(days=plus)).strftime("%Y%m%d")
    eps = [e for e in r.get("epreuves", []) if e.get("type") != "jeunes"] or r.get("epreuves", [])
    lieu = ", ".join(x for x in (r.get("lieu"), r.get("commune"), "La Réunion") if x)
    fmts = "\n".join(f"- {e.get('nom', '')}" + (f" : {e['h']}" if e.get("h") else "") for e in eps[:12])
    stamp = day(r["date"]) + "T000000Z"
    ev = []
    # the race
    times = [hm(e.get("h")) for e in eps if (e.get("date") or r["date"]) == r["date"] and hm(e.get("h"))]
    a = ["BEGIN:VEVENT", f"UID:{rid}-course@dossardpei.re", f"DTSTAMP:{stamp}", f"SUMMARY:{tx(r['nom'])}"]
    if r.get("fin") and r["fin"] != r["date"]:
        a += [f"DTSTART;VALUE=DATE:{day(r['date'])}", f"DTEND;VALUE=DATE:{day(r['fin'], 1)}"]; trig = "-P1DT6H"
    elif times:
        h, m = min(times); a += [f"DTSTART:{utc(r['date'], h, m)}", "DURATION:PT5H"]; trig = "-P2D"
    else:
        a += [f"DTSTART;VALUE=DATE:{day(r['date'])}", f"DTEND;VALUE=DATE:{day(r['date'], 1)}"]; trig = "-P1DT6H"
    a += [f"LOCATION:{tx(lieu)}", f"URL:{url}",
          f"DESCRIPTION:{tx(('Formats :' + chr(10) + fmts + chr(10) + chr(10) if fmts else '') + 'Fiche : ' + url + (chr(10) + 'Inscription : ' + r['inscription'] if r.get('inscription') else ''))}",
          "BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{trig}", f"DESCRIPTION:{tx(r['nom'])} dans 2 jours", "END:VALARM", "END:VEVENT"]
    ev.append(a)
    # closing of registrations (the earliest one still to come, on a format that is not full)
    if not r.get("complet") and r.get("inscription"):
        lims = [x for x in [r.get("limite")] + [e.get("limite") for e in eps if not e.get("complet") and not e.get("clos")] if x and str(x)[:10] >= today]
        if lims:
            d = min(str(x)[:10] for x in lims)
            ev.append(["BEGIN:VEVENT", f"UID:{rid}-cloture@dossardpei.re", f"DTSTAMP:{stamp}", f"SUMMARY:{tx('Clôture des inscriptions : ' + r['nom'])}",
                       f"DTSTART;VALUE=DATE:{day(d)}", f"DTEND;VALUE=DATE:{day(d, 1)}", f"URL:{r['inscription']}",
                       f"DESCRIPTION:{tx('Dernier jour pour s’inscrire (selon l’organisateur). Inscription : ' + r['inscription'] + chr(10) + 'Fiche : ' + url)}",
                       "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT6H", f"DESCRIPTION:{tx('Inscriptions ' + r['nom'] + ' : clôture demain')}", "END:VALARM", "END:VEVENT"])
    # opening of registrations, when the organiser has announced it
    o = str(r.get("ouverture") or "")
    if re.match(r"\d{4}-\d{2}-\d{2}", o) and o[:10] >= today:
        t = hm(o[11:16].replace(":", "h")) if len(o) > 10 else None
        b = ["BEGIN:VEVENT", f"UID:{rid}-ouverture@dossardpei.re", f"DTSTAMP:{stamp}", f"SUMMARY:{tx('Ouverture des inscriptions : ' + r['nom'])}"]
        b += [f"DTSTART:{utc(o[:10], *t)}", "DURATION:PT30M"] if t else [f"DTSTART;VALUE=DATE:{day(o[:10])}", f"DTEND;VALUE=DATE:{day(o[:10], 1)}"]
        b += [f"URL:{r.get('inscription') or url}", "BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:{'-PT15M' if t else '-PT6H'}",
              f"DESCRIPTION:{tx('Inscriptions ' + r['nom'] + ' : ouverture')}", "END:VALARM", "END:VEVENT"]
        ev.append(b)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Dossard Pei//dossardpei.re//FR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{tx(r['nom'])}"] + [l for e in ev for l in e] + ["END:VCALENDAR"]
    return "\r\n".join(fold(l) for l in lines) + "\r\n"

def main():
    data = json.load(open("data.json", encoding="utf-8"))
    global CLUBS, CLUBNAME, UPDATED
    UPDATED = (data.get("updatedAt") or "")[:10] or None
    global SLUG
    SLUG = compute_slugs(data.get("races", []))
    try: HIST = json.load(open(SLUGS_FILE, encoding="utf-8"))
    except Exception: HIST = {}
    HIST.update(SLUG)
    global FIRST
    fs = "tools/first_seen.json"   # date a race first appeared on the site (stable "validFrom" for Google)
    FIRST = json.load(open(fs)) if os.path.exists(fs) else {}
    for r in data.get("races", []):
        if r.get("id") and r["id"] not in FIRST: FIRST[r["id"]] = reu_today().isoformat()
    json.dump(FIRST, open(fs, "w"), indent=0, sort_keys=True)
    # cancelled races (annule + hidden) keep a « Course annulée » page until their date, as the site shows them (not a 404)
    races = [r for r in data.get("races", []) if r.get("id") and r.get("date") and re.fullmatch(r"[a-z0-9-]+", r["id"])
             and (not r.get("hidden") or (r.get("annule") and (r.get("fin") or r["date"]) >= reu_today().isoformat()))]
    srcn = {x.get("id"): x.get("nom") for x in data.get("sources", [])}
    races = [{**r, "_srcnom": srcn.get(r.get("source"))} if r.get("annule") else r for r in races]
    SRC.update({x.get("id"): x for x in data.get("sources", [])}); TRACKS.update(data.get("gpx") or {})
    try: VERIF.update((json.load(open("verif.json", encoding="utf-8"))).get("races") or {})
    except Exception as e: print(f"verif.json : {e}", file=sys.stderr)
    try:   # Clubs péi: race <-> club links and the static club pages (tools/gen_clubs.py)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import gen_clubs
        CLUBS = gen_clubs.main(data, SLUG, ligne_club)
        CLUBNAME = {c["id"]: c["nom"] for c in json.load(open("clubs/clubs.json", encoding="utf-8"))["clubs"]}
    except Exception as e:
        print(f"clubs : {e}", file=sys.stderr)
    idx = open("index.html", encoding="utf-8").read()
    # keep the data snapshot embedded in the home page (and so in every course page) equal to data.json:
    # the page shows it at once, before its fresh fetch of data.json
    # (only when the races changed, not for a mere updatedAt/checkedAt, to keep the hourly commits small)
    snap = open("data.json", encoding="utf-8").read().strip().replace("</", "<\\/")
    old = re.search(r'<script type="application/json" id="snapshot">(.*?)</script>', idx, re.S)
    try: same = old and {k: v for k, v in json.loads(old.group(1).replace("<\\/", "</")).items() if k not in ("updatedAt", "checkedAt")} == {k: v for k, v in data.items() if k not in ("updatedAt", "checkedAt")}
    except ValueError: same = False
    idx2 = idx if same or not old else idx[:old.start(1)] + snap + idx[old.end(1):]
    # theme pages (/calendrier/…): their links go into the home block and the race pages
    global TH_SLUGS, TH_LINKS
    _, TH_LINKS = theme_pages(races, "")
    TH_SLUGS = {sl for sl, _ in TH_LINKS}
    # list of all races to come, in plain HTML, just before the footer (rebuilt at each run)
    blk = all_races_block(races, reu_today().isoformat())
    idx2 = re.sub(r'<!--toutes-courses-->.*?<!--/toutes-courses-->', '', idx2, flags=re.S)
    if '<footer class="sitefoot">' in idx2: idx2 = idx2.replace('<footer class="sitefoot">', blk + '<footer class="sitefoot">', 1)
    # title of the home page: 70 characters at most (the site's source writes a longer one at each sync)
    idx2 = re.sub(r"<title>[^<]*</title>", f"<title>{HOME_TITLE}</title>", idx2, count=1)
    if OPEN_TAG not in idx2 and '<script src="assets/app.' in idx2:   # S3: before the app's script
        idx2 = idx2.replace('<script src="assets/app.', OPEN_TAG + '\n<script src="assets/app.', 1)
    if idx2 != idx:
        open("index.html", "w", encoding="utf-8").write(idx2); idx = idx2
    m = re.search(r'<svg class="logo biglogo".*?</svg>', idx, re.S)
    logo = re.sub(r'class="logo biglogo"', 'aria-hidden="true"', m.group(0)) if m else ""
    logo = re.sub(r'\s(role|aria-label)="[^"]*"', "", logo)
    # each theme page is the site itself (same look as the home page), opened with the matching filter by
    # /calendrier/filtre.js (it adds ?type=trail, ?mois=2026-12 or ?quand=we to the address before the app reads it),
    # with its own title, description and structured data, and its list as plain HTML for engines without JavaScript
    th, _ = theme_pages(races, logo)
    os.makedirs(CAL, exist_ok=True)
    if not os.path.exists(f"{CAL}/filtre.js") or open(f"{CAL}/filtre.js", encoding="utf-8").read() != FILTRE_JS:
        open(f"{CAL}/filtre.js", "w", encoding="utf-8").write(FILTRE_JS)
    for sl, out in th.items():
        out = app_page(idx, nbsp_html(out), "calendrier")
        out = out.replace("</title>", '</title><script src="/calendrier/filtre.js"></script>', 1)
        d = f"{CAL}/{sl}".rstrip("/"); os.makedirs(d, exist_ok=True)
        if not os.path.exists(f"{d}/index.html") or open(f"{d}/index.html", encoding="utf-8").read() != out:
            open(f"{d}/index.html", "w", encoding="utf-8").write(out)
    lt = llms_txt(races)
    if not os.path.exists("llms.txt") or open("llms.txt", encoding="utf-8").read() != lt:
        open("llms.txt", "w", encoding="utf-8").write(lt)
    if os.path.isdir(CAL):   # months that have passed, disciplines without races: page removed
        for d in os.listdir(CAL):
            if os.path.isdir(f"{CAL}/{d}") and d not in th: shutil.rmtree(f"{CAL}/{d}", ignore_errors=True)
    fonts = {"bold": "tools/fonts/Poppins-Bold.ttf", "medium": "tools/fonts/Poppins-Medium.ttf"}
    os.makedirs("og", exist_ok=True)
    keep = set()
    tracks = data.get("gpx", {})
    for r in races:
        rid = r["id"]; keep.add(rid)
        try:   # one malformed race never stops the others (its previous page is kept)
            ogp = f"og/{rid}.jpg"
            has_og = os.path.exists(ogp)
            sig = json.dumps([r.get(k) for k in ("nom", "date", "commune", "epreuves", "poster", "poster_lg")] + ["art1"], ensure_ascii=False)
            sigp = f"og/.{rid}.sig"
            if not has_og or not os.path.exists(sigp) or open(sigp).read() != sig:
                has_og = og_image(r, ogp, fonts) or has_og
                if has_og: open(sigp, "w").write(sig)
            sl = su(rid); keep.add(sl)
            os.makedirs(f"course/{sl}", exist_ok=True)
            out = app_page(idx, nbsp_html(page(r, logo, has_og, rid in tracks, races, FIRST.get(rid))), rid)
            write_if_changed(f"course/{sl}/index.html", out)
            if sl != rid:   # old address -> permanent address
                os.makedirs(f"course/{rid}", exist_ok=True)
                write_if_changed(f"course/{rid}/index.html", redirect_page(sl))
            dirs = [sl] + ([rid] if sl != rid else [])
            if not r.get("approx") and not r.get("annule"):   # calendar file (reminders of the race and of the closing of registrations)
                ci = ics(r)
                for d in dirs: write_if_changed(f"course/{d}/course.ics", ci, newline="")
            else:
                for d in dirs:
                    if os.path.exists(f"course/{d}/course.ics"): os.remove(f"course/{d}/course.ics")
        except Exception as e:
            print(f"page {rid} non générée ({e.__class__.__name__}: {e})")
    # races merged into an event ("alias": old id -> event id) keep a page that redirects to the event,
    # so links already shared or indexed still work
    for old, new in (data.get("alias") or {}).items():
        # the event may be finished: its « Course terminée » page still exists for a few months, the old address follows it
        new = su(new)
        if (new not in keep and not os.path.exists(f"course/{new}/index.html")) or old in keep or not re.fullmatch(r"[a-z0-9-]+", old):
            continue
        os.makedirs(f"course/{old}", exist_ok=True)
        write_if_changed(f"course/{old}/index.html", redirect_page(new))
        keep.add(old + "#alias")
    # finished races: their page stays a few months as « Course terminée » (instead of a 404 for shared or indexed links)
    keep |= {k[:-6] for k in keep if k.endswith("#alias")}
    term = json.load(open(TERM, encoding="utf-8")) if os.path.exists(TERM) else {}
    today_s = reu_today().isoformat()
    in_data = {r.get("id") for r in data.get("races", [])}
    made = {r["id"] for r in races}
    # cancelled races whose date has passed (still in data.json, hidden): « Course annulée » page, 200 + noindex,
    # like a finished race, instead of a 404 (keeps the links and impressions they already had)
    for r in data.get("races", []):
        if (r.get("annule") and r.get("id") not in made and r.get("date") and (r.get("fin") or r["date"]) < today_s
                and re.fullmatch(r"[a-z0-9-]+", r.get("id", "")) and r["id"] not in term):
            term[r["id"]] = {**term_record(r), "annule": True}
    if os.path.isdir("course"):
        for d in os.listdir("course"):
            if d in keep or d in term or d in in_data or not re.fullmatch(r"[a-z0-9-]+", d):
                continue
            r = snapshot_race(f"course/{d}/index.html", next((i for i, x in HIST.items() if x == d and i not in in_data), d))
            if r and r.get("date") and (r.get("fin") or r["date"]) < today_s:
                term[d] = {**term_record(r), **({"annule": True} if r.get("annule") else {})}
    for d in sorted(term):
        if term[d].get("until", "") < today_s or d in keep or (d in in_data and not term[d].get("annule")):
            del term[d]; continue
        try:
            os.makedirs(f"course/{d}", exist_ok=True)
            out = nbsp_html(ended_page(d, term[d], logo, races)); p = f"course/{d}/index.html"
            if not os.path.exists(p) or open(p, encoding="utf-8").read() != out:
                open(p, "w", encoding="utf-8").write(out)
            keep.add(d)
        except Exception as e:
            print(f"page terminée {d} non générée ({e.__class__.__name__}: {e})")
    for i, sl in sorted(HIST.items()):
        if i == sl or i in keep or not re.fullmatch(r"[a-z0-9-]+", i): continue
        if sl in keep and os.path.exists(f"course/{sl}/index.html"):
            os.makedirs(f"course/{i}", exist_ok=True)
            write_if_changed(f"course/{i}/index.html", redirect_page(sl))
            keep.add(i)
    HIST = {i: sl for i, sl in HIST.items() if i in in_data or sl in keep}
    keep.add("ouvrir.js")
    write_if_changed("course/ouvrir.js", OPEN_JS.replace("__MAP__", json.dumps({i: sl for i, sl in sorted(HIST.items()) if i != sl and sl in keep}, separators=(",", ":"))))
    os.makedirs("state", exist_ok=True)
    js_h = json.dumps(HIST, ensure_ascii=False, indent=0, sort_keys=True)
    write_if_changed(SLUGS_FILE, js_h)
    if not os.path.exists(TERM) or json.load(open(TERM, encoding="utf-8")) != term:
        json.dump(term, open(TERM, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
    # drop pages of races that left the data (and whose « terminée » page has expired)
    if os.path.isdir("course"):
        for d in os.listdir("course"):
            if d not in keep and os.path.isdir(f"course/{d}"): shutil.rmtree(f"course/{d}", ignore_errors=True)
    for f in os.listdir("og"):
        base = f[1:-4] if f.startswith(".") else f[:-4]
        if f != "home.jpg" and base not in keep: os.remove(f"og/{f}")
    # posters and tracks of races that left the data (past races): files no longer referenced anywhere
    refs = open("data.json", encoding="utf-8").read() + open("index.html", encoding="utf-8").read()
    for extra in ("saison2027.json", "profiles.json"):
        if os.path.exists(extra):
            refs += open(extra, encoding="utf-8").read()
    for folder in ("posters", "gpx"):
        if not os.path.isdir(folder):
            continue
        for f in os.listdir(folder):
            if f"{folder}/{f}" not in refs and f.split("_")[0].split(".")[0] not in keep:
                os.remove(f"{folder}/{f}")
    # sitemap + robots
    # lastmod = the day a page's own content last changed (title, description, structured data, summary block),
    # kept in state/lastmod.json; not the hourly data update, which would mark every page as new every day
    lastmod = (data.get("updatedAt") or reu_today().isoformat())[:10]
    today = reu_today().isoformat()
    try: LM = json.load(open("state/lastmod.json", encoding="utf-8"))
    except Exception: LM = {}
    def lm(path):
        try: t = open(path, encoding="utf-8").read()
        except OSError: return today
        parts = re.findall(r'<title>.*?</title>|<meta name="description"[^>]*>|<script type="application/ld\+json">.*?</script>|'
                           r'<section class="cfiche[^"]*".*?</section>', t, re.S)
        sig = hashlib.sha1(re.sub(r"Informations mises à jour le [^.]*\.", "", "".join(parts)).encode()).hexdigest()[:16]
        if LM.get(path, [None])[0] != sig: LM[path] = [sig, today]
        return LM[path][1]
    urls = [f"<url><loc>{SITE}/</loc><lastmod>{lastmod}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>",
            f"<url><loc>{SITE}/jeu/</loc><lastmod>2026-11-08</lastmod><changefreq>monthly</changefreq></url>",
            f"<url><loc>{SITE}/clubs/</loc><lastmod>{lm('clubs/index.html')}</lastmod><changefreq>monthly</changefreq></url>"]
    for sl in [""] + [sl for sl, _ in TH_LINKS]:
        urls.append(f"<url><loc>{SITE}/{CAL}/{sl + '/' if sl else ''}</loc><lastmod>{lm(f'{CAL}/{sl}/index.html'.replace('//', '/'))}</lastmod><changefreq>daily</changefreq></url>")
    for cid in CLUBS.get("ids", []):
        urls.append(f"<url><loc>{SITE}/clubs/{cid}/</loc><lastmod>{lm(f'clubs/{cid}/index.html')}</lastmod><changefreq>monthly</changefreq></url>")
    for r in sorted(races, key=lambda r: r["date"]):
        urls.append(f"<url><loc>{SITE}/course/{su(r['id'])}/</loc><lastmod>{lm('course/' + su(r['id']) + '/index.html')}</lastmod><changefreq>weekly</changefreq></url>")
    os.makedirs("state", exist_ok=True)
    js = json.dumps(LM, ensure_ascii=False, indent=0, sort_keys=True)
    if not os.path.exists("state/lastmod.json") or open("state/lastmod.json", encoding="utf-8").read() != js:
        open("state/lastmod.json", "w", encoding="utf-8").write(js)
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n"
    if not os.path.exists("sitemap.xml") or open("sitemap.xml").read() != sm:
        open("sitemap.xml", "w").write(sm)
    open("robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"{len(races)} pages de course")


if __name__ == "__main__":
    main()
