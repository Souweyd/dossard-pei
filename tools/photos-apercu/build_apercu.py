"""Construit une copie autonome de Photos péi (liens relatifs) pour l'aperçu en ligne : python3 build_apercu.py <dossier>"""
import os, re, shutil, sys
R = os.path.abspath(os.path.dirname(__file__) + "/../.."); D = os.path.abspath(sys.argv[1])
shutil.rmtree(D, ignore_errors=True)
shutil.copytree(R + "/photos", D + "/photos")
for f in ["clubs/site-hero.css", "clubs/clubs.css", "clubs/mood.js", "admin/photos.js", "admin/photos.css", "favicon.svg"]:
    os.makedirs(os.path.dirname(D + "/" + f), exist_ok=True); shutil.copy(R + "/" + f, D + "/" + f)
shutil.copy(D + "/photos/index.html", D + "/index.html")
import json
for c in json.load(open(R + "/photos/demo/seed.json"))["courses"]:
    for k in ("poster", "poster_lg"):
        if c.get(k): os.makedirs(D + "/posters", exist_ok=True); shutil.copy(R + "/" + c[k], D + "/" + c[k])
LOCAL = ("photos/", "clubs/site-hero.css", "clubs/clubs.css", "clubs/mood.js", "admin/photos.", "favicon.svg")
def fix(path):
    s = open(path).read(); up = "../" * (os.path.relpath(path, D).count("/"))
    s = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n?', "", s)
    s = re.sub(r'<script data-goatcounter[^>]*></script>\n?', "", s)
    s = re.sub(r'<link rel="(manifest|apple-touch-icon)"[^>]*>', "", s)
    def rep(m):
        a, u = m.group(1), m.group(2); p = u[1:]
        if p.startswith(LOCAL) and not p.startswith("photos/conditions"):
            p = re.sub(r"\?v=\d+$", "", p)
            if p.endswith("/") or p == "": p += "index.html"
            return f'{a}="{up}{p}"'
        return f'{a}="https://dossardpei.re{u}"'
    s = re.sub(r'(href|src)="(/[^"/][^"]*|/)"', rep, s)
    if "<title>" in s and 'name="claude:search"' not in s:
        s = s.replace("</title>", '</title>\n<meta name="claude:search" content="Aperçu de Photos péi, la rubrique photos de Dossard Péi : accueil des courses en photos, recherche par numéro de dossard, dépôt de photos par les photographes et onglet de modération de l\'admin. Images de démonstration, données gardées dans le navigateur.">', 1)
    open(path, "w").write(s)
for dp, _, fs in os.walk(D):
    for f in fs:
        if f.endswith(".html"): fix(os.path.join(dp, f))
for f in ["photos/demo/trail-villele-2026-11.json"]:
    if os.path.exists(D + "/" + f): os.remove(D + "/" + f)
print(sum(len(fs) for _, _, fs in os.walk(D)), "fichiers")
