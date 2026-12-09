#!/usr/bin/env python3
"""Inscriptions en plusieurs vagues (Trail des Anglais 2027 : 4 vagues, chacune complète en quelques minutes).

data.json : race["vagues"] = [{"at": "2026-12-09T10:00", "places": 400, "complet": true}, ...]   (heure de La Réunion)
Lancé par la synchro horaire (sync-sources.yml, étape « vagues ») quand une vague ouvre dans l'heure : les tâches
planifiées de GitHub ne partent pas sur ce dépôt (09/12/2026, vague de 19 h manquée). Si une vague ouvre dans les 75 minutes ou est ouverte
depuis moins de 3 heures sans être complète, on lit la page d'inscription toutes les 5 minutes jusqu'à « Complet »
(étiquette data-heat-tag="completed" de Klikego sur toutes les épreuves), puis on enregistre « complet » sur la vague
(et sur les vagues précédentes), et sur les épreuves après la dernière vague. Sinon on s'arrête tout de suite.
Pas de nombre d'inscrits : Klikego ne donne que la liste nominative.
"""
import datetime as dt, json, re, subprocess, sys, time, urllib.request

TZ = dt.timezone(dt.timedelta(hours=4))
UA = {"user-agent": "DossardPei/1.0 (+https://dossardpei.re)"}
STEP, BEFORE, AFTER = 300, dt.timedelta(minutes=75), dt.timedelta(hours=3)


def now():
    return dt.datetime.now(TZ)


def at(w):
    return dt.datetime.fromisoformat(w["at"]).replace(tzinfo=TZ)


def full(url):
    """True / False from the registration page; None when it cannot be read"""
    try:
        page = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "replace")
    except Exception as e:
        print(f"  page illisible ({e.__class__.__name__})"); return None
    heats = re.split(r'<h3 class="flex-1[^"]*">', page)[1:]
    if not heats:
        print("  aucune épreuve trouvée sur la page"); return None
    return all('data-heat-tag="completed"' in h.split("<h3", 1)[0][:6000] for h in heats)


def save(rid, i):
    """marks wave i (and the earlier ones) complete on the latest main; retries when another update pushed first"""
    for _ in range(5):
        subprocess.run(["git", "fetch", "-q", "origin", "main"], check=True)
        subprocess.run(["git", "reset", "-q", "--hard", "origin/main"], check=True)
        d = json.load(open("data.json", encoding="utf-8"))
        r = next((x for x in d["races"] if x["id"] == rid), None)
        if not r or not r.get("vagues"):
            return
        for w in r["vagues"][: i + 1]:
            w["complet"] = True
        if i == len(r["vagues"]) - 1:
            for e in r.get("epreuves") or []:
                e["complet"] = True
        json.dump(d, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        if not subprocess.run(["git", "diff", "--quiet", "data.json"]).returncode:
            return
        subprocess.run(["git", "commit", "-q", "-m", f"Vague {i + 1} complète : {r['nom']}", "data.json"], check=True)
        if not subprocess.run(["git", "push", "-q", "origin", "HEAD:main"]).returncode:
            print(f"  enregistré : vague {i + 1} complète"); return
        time.sleep(10)
    print("  impossible d'enregistrer (conflits répétés)")


def main():
    d = json.load(open("data.json", encoding="utf-8"))
    check = "--check" in sys.argv   # code 0 s'il y a une vague à suivre (la synchro lance alors le suivi), 1 sinon
    todo = []
    for r in d["races"]:
        v, url = r.get("vagues") or [], r.get("inscription") or ""
        for i, w in enumerate(v):
            if not w.get("complet") and at(w) - BEFORE <= now() <= at(w) + AFTER and url:
                todo.append((r["id"], r["nom"], i, w, url)); break
    if not todo:
        print("aucune vague en cours"); sys.exit(1 if check else 0)
    if check:
        print(f"vague à suivre : {todo[0][1]}, vague {todo[0][2] + 1} ({todo[0][3]['at']})"); return
    rid, nom, i, w, url = todo[0]
    print(f"{nom} : vague {i + 1} ({w['at']}, {w.get('places', '?')} places)")
    if now() < at(w):
        time.sleep((at(w) - now()).total_seconds())
    time.sleep(60)                       # laisse la vague s'ouvrir avant la première lecture
    while now() <= at(w) + AFTER:
        f = full(url)
        print(f"  {now():%H:%M} : {'complet' if f else 'ouvert' if f is False else '?'}")
        if f:
            save(rid, i); return
        time.sleep(STEP)
    print("  toujours ouvert après 3 heures : on laisse la synchro horaire suivre")


if __name__ == "__main__":
    main()
