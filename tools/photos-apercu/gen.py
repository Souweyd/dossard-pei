import json, re, os, shutil, sys
LIVE = '--live' in sys.argv   # pages du vrai site (Worker), sans données de démonstration
P = os.path.dirname(os.path.abspath(__file__)); S = RT = os.path.abspath(P + "/../..")   # écrit directement dans le dépôt
src = open(RT + "/clubs/index.html").read().split("\n")
head = "\n".join(src[:33])
hero_top = "\n".join(src[33:36]).replace("Clubs péi</h1>", "Photos péi</h1>")   # section + herobg + bigbrand
szrow = src[45]
foot = '<footer class="foot"><a href="/">Toutes les courses de La Réunion</a> · <a href="/clubs/">Clubs péi</a> · <a href="/photos/depot/">Déposer des photos</a> · <a href="mailto:contact@dossardpei.re">contact@dossardpei.re</a></footer>'
SEARCH = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="m15.5 15.5 5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
CAM = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.6"/></svg>'

def page(path, title, desc, tagl, find, main, script, canon, course_id=""):
    h = head
    h = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", h)
    h = re.sub(r'(<meta name="description" content=")[^"]*', r"\g<1>" + desc, h)
    h = h.replace("https://dossardpei.re/clubs/", "https://dossardpei.re" + canon)
    h = re.sub(r'(og:title" content=")[^"]*', r"\g<1>" + title, h)
    h = re.sub(r'(og:description" content=")[^"]*', r"\g<1>" + desc, h)
    h = re.sub(r'<script src="/clubs/clubs\.js\?v=\d+" defer></script>', '<link rel="stylesheet" href="/fonts/fonts.css">\n<link rel="stylesheet" href="/photos/photos.css?v=4">\n<script src="/photos/store.js?v=2" defer></script>\n<script src="/photos/photos.js?v=4" defer></script>' + ('\n<meta name="pp-mode" content="live">' if LIVE else ''), h)
    assert "/photos/photos.js" in h
    h = h.replace("img-src 'self' data: https:", "img-src 'self' data: blob: https:")
    h = h.replace("<body>", f'<body data-page="{script}"' + (f' data-course="{course_id}"' if course_id else "") + '>')
    sz = szrow.replace('<a class="szlink" href="/">', f'<a class="szlink" href="/clubs/">Clubs péi <span aria-hidden="true">›</span></a><a class="szlink" href="/">', 1)
    out = f'''{h}
{hero_top.replace('aria-label="Recherche de club"', 'aria-label="Photos péi"')}
    <p class="tagl">{tagl}</p>
    {find}
{sz}
    </div>
  </section>
<main id="main">
{'' if LIVE else '<p class="demo">Aperçu : images de démonstration.</p>'}
{main}
</main>
{foot}
<dialog id="dlb" class="lb" aria-label="Photo"></dialog>
<dialog id="dform" class="dlg" aria-label="Formulaire"><div id="formbox"></div></dialog>
</div>
</body>
</html>'''
    os.makedirs(os.path.dirname(S + path), exist_ok=True); open(S + path, "w").write(out)

demo = json.load(open(S + "/photos/demo/trail-villele-2026-11.json")) if not LIVE else None
T = json.load(open(RT + "/state/terminees.json"))
PASSEES = sorted(T.items(), key=lambda kv: kv[1]["date"], reverse=True)
MO = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
def dfr(d): y, m, j = d.split('-'); return f"{int(j)} {MO[int(m)-1]} {y}"
RECENT = sorted(T.items(), key=lambda kv: kv[1]["date"], reverse=True)[:14]

def affiche(k):
    return {"poster": f"posters/{k}.webp", "poster_lg": f"posters/{k}_lg.webp"} if os.path.exists(f"{RT}/posters/{k}.webp") else {}
if not LIVE:
    # ---------- données de départ de l'aperçu (photos/demo/seed.json) ----------
    import datetime
    EXP = (datetime.date.today() + datetime.timedelta(days=30)).isoformat() + "T23:59:00+04:00"
    PHS = [
      {"id": "p1", "prenom": "Photographe", "nom": "Démo 1", "mail": "demo1@example.org", "ig": "https://www.instagram.com/", "st": "confiance"},
      {"id": "p2", "prenom": "Photographe", "nom": "Démo 2", "mail": "demo2@example.org", "fb": "https://www.facebook.com/", "st": "invite"},
      {"id": "p3", "prenom": "Photographe", "nom": "Démo 3", "mail": "demo3@example.org", "site": "https://example.org/", "st": "confiance"},
      {"id": "p4", "prenom": "Photographe", "nom": "Démo 4", "mail": "", "st": "invitation", "inv": {"code": "demo4x", "exp": EXP}},
      {"id": "p5", "prenom": "Photographe", "nom": "Démo 5", "mail": "demo5@example.org", "ig": "@photographe.demo5", "st": "nouveau"},
    ]
    ph = demo["photos"]
    def rec(c, p, who, serie, etat="en_ligne"):
        return {"id": f"d-{c}-{p['f']}", "f": p["f"], "course": c, "ph": who, "serie": serie, "t": p["t"], "dos": p["dos"], "w": p["w"], "h": p["h"], "etat": etat}
    photos = [rec("villele", p, p["ph"], "s-villele-" + p["ph"]) for p in ph]
    photos += [rec("trail-urbain-saint-pierre-2026-11", p, "p2", "s-sp-p2") for p in ph[5:17]]
    photos += [rec("possession", p, "p3", "s-pos-p3") for p in ph[17:26]]
    photos += [rec("3villages", p, "p5", "s-3v-p5", "attente") for p in ph[0:27:3]]
    def find(c, f): return next(x for x in photos if x["course"] == c and x["f"] == f)
    find("possession", ph[20]["f"])["etat"] = "masquee"
    series = [{"id": k, "ph": w, "course": c, "at": "2026-11-30T19:%02d:00+04:00" % i, "statut": "publiee", "n": sum(1 for x in photos if x["serie"] == k)}
              for i, (k, w, c) in enumerate([("s-villele-p1", "p1", "villele"), ("s-villele-p2", "p2", "villele"), ("s-villele-p3", "p3", "villele"), ("s-sp-p2", "p2", "trail-urbain-saint-pierre-2026-11"), ("s-pos-p3", "p3", "possession")])]
    series.append({"id": "s-3v-p5", "ph": "p5", "course": "3villages", "at": "2026-12-12T21:12:00+04:00", "statut": "attente", "n": 9})
    sig = [
      {"id": "g1", "k": "retirer", "photo": find("possession", ph[20]["f"])["id"], "course": "possession", "at": "2026-12-13T07:40:00+04:00", "etat": "ouvert", "raison": "Mon enfant est sur la photo", "mail": "parent@example.org", "enfant": True, "auto": "masquée dès la demande"},
      {"id": "g2", "k": "retirer", "photo": find("villele", ph[6]["f"])["id"], "course": "villele", "at": "2026-12-12T09:40:00+04:00", "etat": "ouvert", "raison": "C'est moi et je ne veux pas qu'elle soit en ligne", "mail": "", "enfant": False},
      {"id": "g3", "k": "moi", "photo": find("villele", ph[12]["f"])["id"], "course": "villele", "at": "2026-12-12T08:05:00+04:00", "etat": "ouvert", "dos": 412},
    ]
    seed = {"v": 2, "courses": [dict({"id": k, "nom": v["nom"], "date": v["date"], "commune": v["commune"]}, **affiche(k)) for k, v in RECENT],
            "photographes": PHS, "series": series, "photos": photos, "sig": sig}
    json.dump(seed, open(S + "/photos/demo/seed.json", "w"), ensure_ascii=False, separators=(",", ":"))
    for old in ["/photos/index.json"] + [f"/photos/{x}/photos.json" for x in ("villele", "possession", "trail-urbain-saint-pierre-2026-11")]:
        if os.path.exists(S + old): os.remove(S + old)


# --- hub
page("/photos/index.html", "Photos péi : les photos des courses de La Réunion",
     "Les photos des courses de La Réunion, déposées par les photographes. Retrouve-toi avec ton numéro de dossard.",
     "Trouv out photo !",
     f'''<div class="hfind"><div class="sbar">{SEARCH}<input type="search" id="q" placeholder="Course, commune…" aria-label="Rechercher une course" autocomplete="off"></div></div><div class="pchips"><a class="pchip dep" href="/photos/depot/">{CAM}Déposer mes photos <span aria-hidden="true">›</span></a><a class="pchip all" href="/">Les courses <span aria-hidden="true">›</span></a></div>''',
     '''<section class="grp"><h2>Dernières courses en photos</h2><div class="pgrid" id="clist"></div></section>
<section class="grp"><h2>Les photographes</h2><div class="phlist" id="phlist"></div></section>
<section class="cta2"><div><h2>Tu es photographe ?</h2><p>Dépose tes photos de course : elles sont affichées avec ton nom et un lien vers tes réseaux. Elles restent à toi.</p></div><a class="btn" href="/photos/depot/">''' + CAM + '''Déposer mes photos</a></section>''',
     "hub", "/photos/")
# --- course (une page par course récente, avec ou sans photos)
for cid, c in (PASSEES if LIVE else RECENT):
    page(f"/photos/{cid}/index.html", f"Photos : {c['nom']}", f"Les photos de {c['nom']} ({c['commune']}). Cherche ton numéro de dossard.",
         '<a class="back" href="/photos/">Photos péi</a><span class="ctag">Cherche tes photos</span>',
         f'''<div class="hfind"><div class="sbar">{SEARCH}<input type="search" id="bib" inputmode="numeric" pattern="[0-9]*" placeholder="Ton n° de dossard" aria-label="Chercher un numéro de dossard" autocomplete="off"></div>
    <div class="qchips" role="group" aria-label="Photographes" id="phchips"></div></div>''',
         f'<header class="chead" id="chead"><button type="button" class="cposter" id="cposter" hidden aria-label="Voir l’affiche en grand"></button><div class="ctxt"><p class="cdate" id="cdate">{dfr(c["date"])} · {c["commune"]}</p><h1 class="cname">{c["nom"]}</h1><p class="cstats" id="cstats"></p><a class="clink" href="/course/{cid}/">Fiche de la course</a></div></header>'
         '<script type="application/json" id="pp-course">' + json.dumps(dict({"id": cid, "nom": c["nom"], "date": c["date"], "commune": c["commune"]}, **affiche(cid)), ensure_ascii=False).replace("<", "\\u003c") + '</script>'
         '<div id="bibinfo" class="bibinfo" aria-live="polite"></div><div id="plist"></div><p class="src">Chaque photo appartient à son photographe. Pour la réutiliser, contacte-le. Une photo te gêne ? Ouvre-la et appuie sur « Retirer cette photo ».</p>',
         "course", f"/photos/{cid}/", cid)
# --- dépôt
page("/photos/depot/index.html", "Déposer des photos de course : Photos péi", "Photographe ? Dépose tes photos de course sur Dossard Péi, avec ton nom et tes réseaux.",
     '<a class="back" href="/photos/">Photos péi</a><span class="ctag">Dépose tes photos</span>', '<p class="hsub2">Tes photos restent à toi. On les affiche avec ton nom et tes réseaux.</p>',
     f'''<div class="invite" id="invite" hidden></div>
<form class="depot" id="depot" novalidate>
 <fieldset><legend>Toi</legend>
  <div class="two"><label>Prénom<input name="prenom" required autocomplete="given-name"></label><label>Nom<input name="nom" required autocomplete="family-name"></label></div>
  <p class="ferr" id="ferr-nom" hidden>Indique ton prénom et ton nom : ils sont affichés avec tes photos.</p>
  <label>Adresse mail <small>(jamais affichée, pour te contacter si besoin)</small><input name="mail" type="email" required autocomplete="email" inputmode="email"></label>
  <p class="ferr" id="ferr-mail" hidden>Cette adresse mail ne semble pas complète.</p>
  <div class="three"><label>Instagram <small>(facultatif)</small><input name="ig" placeholder="@toncompte" autocomplete="off"></label><label>Facebook <small>(facultatif)</small><input name="fb" placeholder="lien de ta page" autocomplete="off"></label><label>Site <small>(facultatif)</small><input name="site" placeholder="https://…" autocomplete="url"></label></div>
 </fieldset>
 <fieldset><legend>La course</legend>
  <label>Course<select name="course" required><option value="">Choisis la course</option></select></label>
  <p class="ferr" id="ferr-course" hidden>Choisis la course de tes photos.</p>
  <label class="chk"><input type="checkbox" name="wm"> Ajouter mon nom en petit dans un coin de chaque photo</label>
 </fieldset>
 <fieldset><legend>Tes photos</legend>
  <label class="drop" id="drop">{CAM}<b>Choisir des photos</b><span>ou les glisser ici · jusqu'à 300 par envoi</span><input type="file" id="files" accept="image/*" multiple></label>
  <p class="ferr" id="ferr-ph" hidden>Ajoute au moins une photo.</p>
  <p class="hint">Elles sont réduites sur ton appareil avant l'envoi (2 000 px) : 300 photos font environ 150 Mo. L'heure de prise de vue est lue dans chaque photo. Les numéros de dossard sont lus ensuite par ordinateur : tu peux déjà les indiquer, et les corriger plus tard.</p>
  <p class="fcount" id="fcount" aria-live="polite"></p>
  <ul class="flist" id="flist"></ul>
 </fieldset>
 <fieldset><legend>Conditions</legend>
  <label class="chk"><input type="checkbox" name="c1" required> Je suis l'auteur de ces photos.</label>
  <label class="chk"><input type="checkbox" name="c2" required> J'autorise Dossard Péi à les afficher gratuitement sur dossardpei.re, avec mon nom et mes liens. Je peux les retirer quand je veux.</label>
  <p class="ferr" id="ferr-cond" hidden>Coche les deux cases pour envoyer tes photos.</p>
  <p class="hint"><a href="/photos/conditions/">Lire les conditions</a> · <span id="premiere">Ta première série est vérifiée avant la mise en ligne, les suivantes sont publiées directement.</span></p>
 </fieldset>
 <div class="gprog" id="gprog" hidden><span></span><progress max="100" value="0"></progress></div>
 <button class="btn big" type="submit" id="send">Envoyer mes photos</button>
</form>
<div class="okbox" id="ok" hidden tabindex="-1"></div><script type="application/json" id="pp-courses">{json.dumps([{"id": k, "nom": v["nom"], "date": v["date"]} for k, v in PASSEES[:80]], ensure_ascii=False).replace("<", "\\u003c")}</script>''', "depot", "/photos/depot/")

if LIVE: print('ok (pages du site)'); sys.exit(0)
# --- admin, onglet Photos (aperçu autonome, mêmes données que les pages publiques)
adm = open(RT + "/admin/index.html").read()
st = adm[adm.find("<style>") + 7:adm.find("</style>")]
cut = st.find("\n  .ptabs{")
if cut > 0: st = st[:cut]
os.makedirs(S + "/photos/admin-apercu", exist_ok=True)
open(S + "/photos/admin-apercu/admin.css", "w").write(st)
logo = re.search(r'<svg class="logo".*?</svg>', adm, re.S).group(0)
open(S + "/photos/admin-apercu/index.html", "w").write(f'''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex">
<title>Admin › Photos (aperçu)</title>
<link rel="stylesheet" href="/photos/admin-apercu/admin.css?v=1">
<link rel="stylesheet" href="/admin/photos.css?v=1">
<script src="/photos/store.js?v=1" defer></script>
<script src="/admin/photos.js?v=1" defer></script>
<script src="/photos/admin-apercu/init.js?v=1" defer></script>
</head>
<body class="apercu">
<header class="top"><a class="brand" href="/photos/" aria-label="Photos péi">{logo}<span class="bname">Dossard Péi</span></a><span class="tag">admin</span><span class="sp" style="flex:1"></span><a href="/photos/">Pages publiques ↗</a></header>
<main id="view" style="max-width:1060px;margin:0 auto;padding:14px 16px 90px"><div class="loading">Chargement…</div></main>
<p class="adnote" id="adnote">Aperçu de l'onglet Photos de l'admin : mêmes données que les pages publiques, gardées dans ce navigateur. <button type="button" id="reset">Remettre à zéro</button></p>
</body>
</html>''')
open(S + "/photos/admin-apercu/init.js", "w").write('''(function () {
  var v = document.getElementById("view"), n = document.getElementById("adnote");
  v.parentNode.insertBefore(n, v);
  document.getElementById("reset").onclick = function () { PP.remettreAZero().then(function () { location.reload(); }); };
  viewPhotos(v);
})();
''')
print("ok")
