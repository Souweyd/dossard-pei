"""Hook des reels du planning (décision du 13/12/2026) : 2 secondes d'accroche ajoutées AU DÉBUT de la vidéo,
calculées avec les données du jour. L'image de couverture ne change pas (elle est prise sur le reel d'origine,
avant l'ajout) : la grille des publications reste homogène. Les carrousels ne changent pas.

  python3 social/hook.py KIND JOUR VIDEO.mp4     KIND = weekend | theme | region | mois
  (importé par reel_post.py ; appelé par reel3d/make.py du dépôt dossard-pei-posts pour le reel du lundi)

Déroulé (2,2 s) : la première image du reel, floutée et assombrie ; étiquette à la couleur du type, hook en grand,
sous-titre sur panneau crème ; puis fondu vers la première image nette du reel d'origine, qui enchaîne."""
import sys, json, pathlib, subprocess, datetime as D
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from core import load, upcoming, status, fmt_km, MOIS, JOURS_C, SOC
import picto, rec, sfx, nouveau as N

DUR = 2.2
TAGS = {'weekend': 'Ce week-end', 'theme': 'Le thème de la semaine', 'region': 'Près de chez toi', 'mois': 'Les courses du mois'}


def _s(n, word):
    return f"{n} {word}{'s' if n > 1 else ''}"


def text(kind, ref, races):
    """(hook, sous-titre) ou None. Que des faits tirés de data.json, comme le reste du reel."""
    if kind == 'weekend':
        sat = ref + D.timedelta(days=(5 - ref.weekday()) % 7)
        rs = upcoming(races, sat, sat + D.timedelta(days=1))
        n = len(rs)
        if not n:
            return None
        opn = sum(status(r, ref)[0] in ('ouvert', 'clot') for r in rs)
        if opn == 0:
            return f"{_s(n, 'course')} ce week-end. {'Toutes complètes' if n > 1 else 'Complète'}.", 'Les suivantes sur dossardpei.re'
        if opn == n:
            return (f"{_s(n, 'course')} ce week-end. {'Toutes encore ouvertes' if n > 1 else 'Encore ouverte'}.",
                    'à La Réunion')
        return (f"Il reste de la place dans {opn}." if opn > 1 else 'Il reste de la place dans 1 seule.',
                f"{_s(n, 'course')} ce week-end à La Réunion")
    if kind == 'theme':
        from gen import pick_theme, courses
        th, s = pick_theme(ref, races)
        if not th:
            return None
        cs = courses(s[:30], th); n = len(cs)        # même compte que le reel du thème
        km = [c['_main'].get('km') for c in cs if c['_main'].get('km')]
        dp = [c['_main'].get('dp') for c in cs if c['_main'].get('dp')]
        lab = 'ces 10 semaines'
        if th['id'] == 'premiere' and km:
            return f"Ta première course ? Dès {fmt_km(min(km))} km.", f"{_s(n, 'course')} pour se lancer · {lab}"
        if th['id'] == 'rando':
            return f"{n} dossard{'s' if n > 1 else ''} sans courir.", f"Rando et marche · {lab}"
        if th['id'] == 'route':
            return "Pas de D+, pas d'excuse.", f"{_s(n, 'course')} sur route · {lab}"
        if th['id'] == 'gros-dp' and dp:
            return f"Jusqu'à {max(dp):,} m de D+.".replace(',', ' '), f"{_s(n, 'course')} pour grimpeurs · {lab}"
        if th['id'] == 'longues' and km:
            return f"Jusqu'à {fmt_km(max(km))} km.", f"{_s(n, 'longue distance').replace('longue distances', 'longues distances')} · {lab}"
        if th['id'] == 'relais':
            return f"{_s(n, 'relais').replace('relaiss', 'relais')} : trouve ton équipe.", lab
        if th['id'] == 'marmailles':
            return 'Les marmailles aussi ont leur dossard.', f"{_s(n, 'course')} jeunes · {lab}"
        return f"{th['short']} : {n}.", lab
    if kind in ('region', 'mois'):
        import reel_post
        S = reel_post.select(kind, ref, races)
        if not S:
            return None
        sel = S['sel']; n = len(sel)
        if kind == 'mois':
            m = ref.replace(day=1); j = (sel[0]['_d'] - ref).days
            when = "dès aujourd'hui" if j <= 0 else ('demain' if j == 1 else f"dans {j} jours")
            return f"{MOIS[m.month - 1].capitalize()} : {_s(n, 'course')}.", f"La première {when}"
        full = sum(status(r, ref)[0] == 'complet' for r in sel)
        if n >= 3 and full * 2 >= n:
            return f"{full} courses sur {n} déjà complètes.", f"{S['title']} · {S['sub']}"
        r0 = sel[0]; dd = r0['_d']
        return f"La prochaine : {JOURS_C[dd.weekday()]} {dd.day}, {r0['commune']}.", f"{S['title']} · {_s(n, 'course')}"
    return None


def page(kind, hook, sub, frame):
    bg, fg = picto.TAG[kind]; F = N.F; E = N.esc
    p = lambda t: f'{t / DUR * 100:.2f}%'
    size = 150 if len(hook) <= 28 else (128 if len(hook) <= 40 else 110)
    return f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:S;font-weight:800;src:url('{F}/SairaCondensed-800.woff2')}}
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:1080px;height:1920px;overflow:hidden;background:#083b5a}}
.anim{{animation-duration:{DUR}s;animation-fill-mode:both;animation-timing-function:linear}}
.raw,.ov{{position:absolute;inset:0}} .raw{{background:url('{frame}') center/cover}}
.ov{{animation-name:ov}} @keyframes ov{{0%,{p(1.8)}{{opacity:1}} {p(2.15)},100%{{opacity:0}}}}
.blur{{position:absolute;inset:-80px;background:url('{frame}') center/cover;filter:blur(70px) brightness(.55) saturate(.7)}}
.box{{position:absolute;left:110px;right:110px;top:560px;text-align:center;font-family:S,sans-serif;font-weight:800}}
.tag{{display:inline-block;font-size:64px;line-height:1;background:{bg};color:{fg};padding:12px 34px 16px;border-radius:22px;box-shadow:0 14px 34px rgba(0,0,0,.35);animation-name:tg}}
@keyframes tg{{0%,{p(.05)}{{opacity:0;transform:scale(.5)}} {p(.05)}{{animation-timing-function:cubic-bezier(.3,1.6,.5,1)}} {p(.4)},100%{{opacity:1;transform:none}}}}
.hook{{font-size:{size}px;line-height:.95;color:#fff;margin-top:60px;text-shadow:0 6px 28px rgba(0,0,0,.45);animation-name:hk}}
@keyframes hk{{0%,{p(.2)}{{opacity:0;transform:translateY(40px) scale(.9)}} {p(.2)}{{animation-timing-function:cubic-bezier(.2,.9,.3,1)}} {p(.55)},100%{{opacity:1;transform:none}}}}
.sub{{display:inline-block;margin-top:60px;font-size:58px;line-height:1.1;background:#fffcf7;color:#1d2523;padding:16px 34px 20px;border-radius:22px;box-shadow:0 12px 30px rgba(0,0,0,.35);animation-name:sb}}
@keyframes sb{{0%,{p(.55)}{{opacity:0;transform:translateY(30px)}} {p(.55)}{{animation-timing-function:cubic-bezier(.2,.9,.3,1)}} {p(.85)},100%{{opacity:1;transform:none}}}}
</style></head><body><div class="raw"></div><div class="ov anim"><div class="blur"></div>
<div class="box"><div class="tag anim">{E(TAGS[kind])}</div><div class="hook anim">{E(hook)}</div><div><div class="sub anim">{E(sub)}</div></div></div></div>
</body></html>'''


def prepend(mp4, kind, ref, races):
    """Ajoute le hook au début de mp4 (remplacé sur place). → le texte du hook, ou None si rien à dire (vidéo inchangée)."""
    t = text(kind, ref, races)
    if not t:
        return None
    mp4 = pathlib.Path(mp4); tmpd = mp4.parent
    frame = tmpd / f'_hook_{kind}.jpg'; html = tmpd / f'_hook_{kind}.html'; clip = tmpd / f'_hook_{kind}.mp4'; wav = tmpd / f'_hook_{kind}.wav'
    out = tmpd / f'_hook_{kind}_full.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '0', '-i', str(mp4), '-frames:v', '1', '-q:v', '2', str(frame)], check=True)
    html.write_text(page(kind, *t, frame.as_uri()))
    rec.record(html, clip, DUR)
    sfx.track([(.05, 'pop', 520), (.22, 'thud'), (.55, 'pop', 900, .12, .35), (1.85, 'whoosh', .5, .15)], DUR, wav)
    sfx.mux(clip, wav)
    fps = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=r_frame_rate',
                                     '-of', 'json', str(mp4)], capture_output=True, text=True, check=True).stdout)['streams'][0]['r_frame_rate']
    has_a = bool(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', str(mp4)],
                                capture_output=True, text=True).stdout.strip())
    if not has_a:     # reel d'origine sans son : on lui met un silence pour pouvoir enchaîner
        dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(mp4)],
                                   capture_output=True, text=True, check=True).stdout)
        sil = tmpd / f'_hook_{kind}_sil.wav'; sfx.track([], dur, sil); sfx.mux(mp4, sil); sil.unlink()
    fc = (f'[0:v]fps={fps},scale=1080:1920,setsar=1[v0];[1:v]fps={fps},scale=1080:1920,setsar=1[v1];'
          '[0:a]aresample=44100,aformat=channel_layouts=stereo[a0];[1:a]aresample=44100,aformat=channel_layouts=stereo[a1];'
          '[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(clip), '-i', str(mp4), '-filter_complex', fc, '-map', '[v]', '-map', '[a]',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '19', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k',
                    '-movflags', '+faststart', str(out)], check=True)
    out.replace(mp4)
    for f in (frame, html, clip, wav):
        f.unlink(missing_ok=True)
    return t[0]


if __name__ == '__main__':
    kind, ref, video = sys.argv[1], D.date.fromisoformat(sys.argv[2]), sys.argv[3]
    _, races = load()
    h = prepend(video, kind, ref, races)
    print(f'hook : {h}' if h else 'hook : rien (vidéo inchangée)')
