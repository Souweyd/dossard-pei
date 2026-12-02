import json, re, os, shutil, sys
P = os.path.dirname(os.path.abspath(__file__)); S = P + "/site"; RT = "/home/claude/rt"
src = open(RT + "/clubs/index.html").read().split("\n")
head = "\n".join(src[:33])
hero_top = "\n".join(src[33:36]).replace("Clubs péi</h1>", "Photos péi</h1>")   # section + herobg + bigbrand
szrow = src[45]
foot = '<footer class="foot"><a href="/">Toutes les courses de La Réunion</a> · <a href="/clubs/">Clubs péi</a> · <a href="/photos/depot/">Déposer des photos</a> · <a href="mailto:contact@dossardpei.re">contact@dossardpei.re</a></footer>'
SEARCH = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="m15.5 15.5 5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
CAM = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><circle cx="12" cy="13.2" r="3.6"/></svg>'

def page(path, title, desc, tagl, find, main, script, canon):
    h = head
    h = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", h)
    h = re.sub(r'(<meta name="description" content=")[^"]*', r"\g<1>" + desc, h)
    h = h.replace("https://dossardpei.re/clubs/", "https://dossardpei.re" + canon)
    h = re.sub(r'(og:title" content=")[^"]*', r"\g<1>" + title, h)
    h = re.sub(r'(og:description" content=")[^"]*', r"\g<1>" + desc, h)
    h = h.replace('<script src="/clubs/clubs.js?v=18" defer></script>', f'<link rel="stylesheet" href="/photos/photos.css?v=1">\n<script src="/photos/photos.js?v=1" defer></script>')
    h = h.replace("<body>", f'<body data-page="{script}">')
    sz = szrow.replace('<a class="szlink" href="/">', f'<a class="szlink" href="/clubs/">Clubs péi <span aria-hidden="true">›</span></a><a class="szlink" href="/">', 1)
    out = f'''{h}
{hero_top.replace('aria-label="Recherche de club"', 'aria-label="Photos péi"')}
    <p class="tagl">{tagl}</p>
    {find}
{sz}
    </div>
  </section>
<main id="main">
<p class="demo">Aperçu : images de démonstration, aucune vraie photo.</p>
{main}
</main>
{foot}
<dialog id="dlb" class="lb" aria-label="Photo"></dialog>
<dialog id="dform" class="dlg" aria-label="Formulaire"><div id="formbox"></div></dialog>
</div>
</body>
</html>'''
    os.makedirs(os.path.dirname(S + path), exist_ok=True); open(S + path, "w").write(out)

demo = json.load(open(S + "/photos/demo/trail-villele-2026-11.json"))
T = json.load(open(RT + "/state/terminees.json"))
def course(cid, photos, phs):
    c = T[cid]; return {"id": cid, "nom": c["nom"], "date": c["date"], "commune": c["commune"], "photographes": phs, "photos": photos}
V = course("villele", demo["photos"], demo["photographes"])
SP = course("trail-urbain-saint-pierre-2026-11", [dict(p, ph="p2") for p in demo["photos"][5:17]], [demo["photographes"][1]])
PO = course("possession", [dict(p, ph="p3") for p in demo["photos"][17:26]], [demo["photographes"][2]])
for c in (V, SP, PO):
    os.makedirs(f"{S}/photos/{c['id']}", exist_ok=True); json.dump(c, open(f"{S}/photos/{c['id']}/photos.json", "w"), ensure_ascii=False)
idx = [{"id": c["id"], "nom": c["nom"], "date": c["date"], "commune": c["commune"], "n": len(c["photos"]), "np": len(c["photographes"]), "cover": c["photos"][3]["f"],
        "phs": [p["nom"] for p in c["photographes"]]} for c in (V, SP, PO)]
json.dump({"courses": idx, "photographes": [dict(p, n=sum(1 for c in (V, SP, PO) for x in c["photos"] if x["ph"] == p["id"]), courses=sum(1 for c in (V,SP,PO) if any(x["ph"]==p["id"] for x in c["photos"]))) for p in demo["photographes"]]},
          open(S + "/photos/index.json", "w"), ensure_ascii=False)

# --- hub
page("/photos/index.html", "Photos péi : les photos des courses de La Réunion",
     "Les photos des courses de La Réunion, déposées par les photographes. Retrouve-toi avec ton numéro de dossard.",
     "Trouv out photo !",
     f'''<div class="hfind"><div class="sbar">{SEARCH}<input type="search" id="q" placeholder="Course, commune…" aria-label="Rechercher une course" autocomplete="off"></div></div>''',
     '''<section class="grp"><h2>Dernières courses en photos</h2><div class="pgrid" id="clist"></div></section>
<section class="grp"><h2>Les photographes</h2><div class="phlist" id="phlist"></div></section>
<section class="cta2"><div><h2>Tu es photographe ?</h2><p>Dépose tes photos de course : elles sont affichées avec ton nom et un lien vers tes réseaux. Elles restent à toi.</p></div><a class="btn" href="/photos/depot/">''' + CAM + '''Déposer mes photos</a></section>''',
     "hub", "/photos/")
# --- course
for c in (V, SP, PO):
    page(f"/photos/{c['id']}/index.html", f"Photos : {c['nom']} 2026", f"Les photos de {c['nom']} ({c['commune']}). Cherche ton numéro de dossard.",
         f'<a class="back" href="/photos/">Photos péi</a><span class="ctitle">{c["nom"]}</span><span class="csub" id="csub"></span>',
         f'''<div class="hfind"><div class="sbar">{SEARCH}<input type="search" id="bib" inputmode="numeric" pattern="[0-9]*" placeholder="Ton n° de dossard" aria-label="Chercher un numéro de dossard" autocomplete="off"></div>
    <div class="qchips" role="group" aria-label="Photographes" id="phchips"></div></div>''',
         '<div id="bibinfo" class="bibinfo" aria-live="polite"></div><div id="plist"></div><p class="src">Chaque photo appartient à son photographe. Pour la réutiliser, contacte-le. Une photo te gêne ? Ouvre-la et appuie sur « Retirer cette photo ».</p>',
         "course", f"/photos/{c['id']}/")
# --- dépôt
opts = "".join(f'<option value="{k}"{" selected" if k=="villele" else ""}>{v["nom"]} · {v["date"][8:10]}/{v["date"][5:7]}</option>' for k, v in sorted(T.items(), key=lambda kv: kv[1]["date"], reverse=True)[:12])
page("/photos/depot/index.html", "Déposer des photos de course : Photos péi", "Photographe ? Dépose tes photos de course sur Dossard Péi, avec ton nom et tes réseaux.",
     "Dépose tes photos", '<p class="hsub2">Tes photos restent à toi. On les affiche avec ton nom et tes réseaux.</p>',
     f'''<div class="invite" id="invite" hidden></div>
<form class="depot" id="depot" novalidate>
 <fieldset><legend>Toi</legend>
  <div class="two"><label>Prénom<input name="prenom" required autocomplete="given-name"></label><label>Nom<input name="nom" required autocomplete="family-name"></label></div>
  <label>Adresse mail <small>(jamais affichée, pour te prévenir quand c'est en ligne)</small><input name="mail" type="email" required autocomplete="email"></label>
  <div class="three"><label>Instagram <small>(facultatif)</small><input name="ig" placeholder="@toncompte"></label><label>Facebook <small>(facultatif)</small><input name="fb" placeholder="lien de ta page"></label><label>Site <small>(facultatif)</small><input name="site" placeholder="https://…"></label></div>
 </fieldset>
 <fieldset><legend>La course</legend>
  <label>Course<select name="course">{opts}</select></label>
  <label class="chk"><input type="checkbox" name="wm"> Ajouter mon nom en petit dans un coin de chaque photo</label>
 </fieldset>
 <fieldset><legend>Tes photos</legend>
  <label class="drop" id="drop">{CAM}<b>Choisir des photos</b><span>ou les glisser ici · JPEG, jusqu'à 300 par envoi</span><input type="file" id="files" accept="image/jpeg,image/png,image/heic" multiple></label>
  <p class="hint">Elles sont réduites sur ton appareil avant l'envoi (2 000 px). Les numéros de dossard sont lus ensuite par ordinateur : tu peux les corriger ou les ajouter.</p>
  <ul class="flist" id="flist"></ul>
 </fieldset>
 <fieldset><legend>Conditions</legend>
  <label class="chk"><input type="checkbox" required> Je suis l'auteur de ces photos.</label>
  <label class="chk"><input type="checkbox" required> J'autorise Dossard Péi à les afficher gratuitement sur dossardpei.re, avec mon nom et mes liens. Je peux les retirer quand je veux.</label>
  <p class="hint"><a href="/photos/conditions/">Lire les conditions</a> · Ta première série est vérifiée avant la mise en ligne, les suivantes sont publiées directement.</p>
 </fieldset>
 <button class="btn big" type="submit">Envoyer mes photos</button>
</form>''', "depot", "/photos/depot/")
print("ok")
