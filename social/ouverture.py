"""Story « Ouverture des inscriptions » (1080x1920, ~18 s, bruitages, sans musique) : pour une course dont les inscriptions ouvrent
à une date annoncée (champ ouverture), à places limitées ou très attendue. Même traitement pour toutes les courses.
  python3 social/ouverture.py <id>            → version « avant » : « Ce soir · 17 h »
  python3 social/ouverture.py <id> --ouvert   → version « c'est ouvert », à publier à l'heure de l'ouverture
Déroulé : pastille + étiquette verte + accroche sur l'île floutée ; zoom sur le départ ; une carte par format (4 au plus) ;
places limitées (lues dans le champ info, si « … à N par parcours ») et dates ; affiche, plateforme d'inscription, logo.
Textes et cadres dans la zone de sécurité 9:16 (safe.py). Sortie : social/out/ouverture/<id>[-ouvert].mp4 et …-couverture.jpg."""
import sys, re, datetime as D
from urllib.parse import urlparse
from core import load, MAP, P_xy, poster_path, art_path, JOURS_C, MOIS_C, SOC
import nouveau as N
import rec, sfx, picto, safe
from meteo import SEA

OUT = SOC / 'out' / 'ouverture'
W, H = 1080, 1920
INK, TEAL, SURF, MUTED, SUN, GREEN = N.INK, N.TEAL, N.SURF, N.MUTED, '#ffd400', '#2e7d32'
HOSTS = {'alekour.re': 'AléKour', 'sportpro.re': 'Sportpro', 'topchrono.run': 'Top Chrono', 'utoi-inscriptions.com': 'UTOI', 'utoi.re': 'UTOI', 'klikego.com': 'Klikego',
         'njuko.com': 'njuko', 'helloasso.com': 'HelloAsso', 'chronometrage.com': 'chronometrage.com', 'chronorun974.re': 'Chrono Run'}


def platform(r):
    h = urlparse(r.get('inscription') or '').netloc.lower()
    return next((v for k, v in HOSTS.items() if h.endswith(k)), None)


def moment(o, today):
    """« Ce soir », « Demain », « Sam. 5 déc. » + heure « 17 h » / « 17 h 30 »"""
    hh = f"{o.hour} h" + (f" {o.minute:02d}" if o.minute else '')
    if o.date() == today:
        return ('Ce soir' if o.hour >= 17 else "Cet après-midi" if o.hour >= 12 else 'Ce matin'), hh
    if o.date() == today + D.timedelta(days=1):
        return 'Demain', hh
    return f"{JOURS_C[o.weekday()].capitalize()} {o.day} {MOIS_C[o.month - 1]}", hh


def page(r, ouvert=False, today=None):
    M = MAP(); E = N.esc; F = N.F; today = today or D.date.today()
    o = D.datetime.fromisoformat(r['ouverture']) if r.get('ouverture') else None
    bg, fg = picto.TAG['ouverture']
    rows = N.rows(r); more = max(0, len(rows) - 4); rows = rows[:4 if not more else 3]; n = len(rows)
    mlim = re.search(r'(\d[\d ]*) par (parcours|course|épreuve|format)', r.get('info') or '')
    lim = (int(mlim.group(1).replace(' ', '')), mlim.group(2)) if mlim else None
    plat = platform(r)
    poster = poster_path(r)
    if poster and 'utoi-logo' in str(poster): poster = None
    img = (poster or art_path(r)).as_uri()
    if ouvert or not o:
        tag, hook, cnt, status = 'Inscriptions', "C'est ouvert !", None, 'Inscriptions ouvertes'
    else:
        day, hh = moment(o, today); tag = 'Ouverture des inscriptions'
        cnt = o.hour if not o.minute else None
        hook = f'{day} · ' + ('<span class="cnt anim"></span> h' if cnt is not None else hh)
        status = f"Ouverture {day[0].lower() + day[1:]} à {hh}"
    nm = r['nom']; nfs = 92 if len(nm) <= 18 else (76 if len(nm) <= 28 else 62)
    # ---- camera : whole island, then the start
    k0 = 1000 / M['W']; px, py = P_xy(*r['ll']); KF = 2.6 * k0; PX, PY = 540, 560          # pin on screen after the zoom
    cam = lambda k, wx, wy, sx, sy: f'translate({sx - wx * k:.1f}px,{sy - wy * k:.1f}px) scale({k:.4f})'
    T1, T2 = 2.6, 5.2; STEP = 1.25; T3 = T2 + n * STEP + (1.3 if more else .9); T4 = T3 + (2.9 if lim else 0); DUR = T4 + 4.6
    p = lambda t: f'{t / DUR * 100:.2f}%'
    CH = 148; CG = 16; CY0 = safe.Y1 - (n + (1 if more else 0)) * (CH + CG) + CG                 # stack of cards anchored at the bottom of the safe zone
    cards = ''
    for i, (t, name, h, fig, dp) in enumerate(rows):
        col = N.TCOL.get(t, N.TCOL['autre']); a = T2 + i * STEP; lab = N.TLAB.get(t, 'Course')
        par = re.search(r'\s*\(([^)]*)\)\s*$', name)                      # « Relais X (équipe de 3) » → étiquette « Relais · équipe de 3 »
        if par: name, lab = name[:par.start()], f'{lab} · {par.group(1)}'
        if t == 'relais': name = re.sub(r'^Relais\s+', '', name)
        cards += f'''<div class="cd anim" style="top:{CY0 + i * (CH + CG)}px;animation-name:cd{i}"><i style="background:{col}"></i><div class="tx"><div class="lb" style="color:{col}">{E(lab)}</div><div class="nm s">{E(name)}</div></div>
 <div class="fg"><div class="km s">{fig}</div><div class="dp">{dp}</div></div></div>
<style>@keyframes cd{i}{{0%,{p(a)}{{opacity:0;transform:translateX(420px) skewX(-8deg);filter:blur(16px)}} {p(a)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(a + .5)},{p(T3)}{{opacity:1;transform:none;filter:blur(0)}} {p(T3)}{{animation-timing-function:ease-in}} {p(T3 + .35)},100%{{opacity:0;transform:translateX(-420px) skewX(8deg);filter:blur(16px)}}}}</style>'''
    if more:
        a = T2 + n * STEP
        cards += f'''<div class="cd anim mo" style="top:{CY0 + n * (CH + CG)}px;animation-name:cdm"><div class="tx"><div class="nm s">+ {more} autre{'s' if more > 1 else ''} format{'s' if more > 1 else ''}</div></div></div>
<style>@keyframes cdm{{0%,{p(a)}{{opacity:0;transform:translateX(420px);filter:blur(16px)}} {p(a + .5)},{p(T3)}{{opacity:1;transform:none;filter:blur(0)}} {p(T3 + .35)},100%{{opacity:0;transform:translateX(-420px);filter:blur(16px)}}}}</style>'''
    limh = f'''<div id="lim" class="anim"><div class="big s"><span class="lc anim"></span></div><div class="lt s">places par {lim[1]}</div><div class="ld">{E(N.when(r))}<br>{E(r['commune'])}</div></div>''' if lim else ''
    html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:S;font-weight:800;src:url('{F}/SairaCondensed-800.woff2')}}
@font-face{{font-family:I;font-weight:400;src:url('{F}/inter-latin-400-normal.woff2')}}
@font-face{{font-family:I;font-weight:600;src:url('{F}/inter-latin-600-normal.woff2')}}
@font-face{{font-family:I;font-weight:700;src:url('{F}/inter-latin-700-normal.woff2')}}
@property --n{{syntax:'<integer>';initial-value:0;inherits:false}}
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#083b5a}}
body{{font-family:I,sans-serif;color:{INK};position:relative}} .s{{font-family:S,sans-serif;font-weight:800}}
.anim{{animation-duration:{DUR}s;animation-fill-mode:both;animation-timing-function:linear}}
#lens{{position:absolute;inset:0;background:{SEA};animation-name:lens}}
@keyframes lens{{0%,{p(T1 - .4)}{{filter:blur(22px) saturate(.8)}} {p(T1 - .4)}{{animation-timing-function:ease-out}} {p(T1 + .9)},100%{{filter:blur(0) saturate(1)}}}}
#world{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px;transform-origin:0 0;animation-name:cam}}
@keyframes cam{{0%{{transform:{cam(k0 * .96, M['W'] / 2, M['H'] / 2, 540, 900)}}} {p(T1 - .3)}{{transform:{cam(k0, M['W'] / 2, M['H'] / 2, 540, 900)};animation-timing-function:cubic-bezier(.6,0,.25,1)}} {p(T1 + 1.5)}{{transform:{cam(KF, px, py, PX, PY)}}} 100%{{transform:{cam(KF * 1.08, px, py, PX, PY)}}}}}
#world img{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px}}
#veil{{position:absolute;inset:0;background:#083b5a;animation-name:veil}} @keyframes veil{{0%,{p(T1 - .3)}{{opacity:.35}} {p(T1 + .6)},{p(T2 - .4)}{{opacity:0}} {p(T2 + .3)},{p(T3)}{{opacity:.3}} {p(T3 + .5)},100%{{opacity:.55}}}}
/* 1. accroche */
#hk{{position:absolute;left:0;right:0;top:0;display:flex;flex-direction:column;align-items:center;transform-origin:50% 0;animation-name:hk}}
@keyframes hk{{0%,{p(.25)}{{transform:translateY(720px) scale(.5);opacity:0;filter:blur(0)}} {p(.25)}{{animation-timing-function:cubic-bezier(.3,1.6,.5,1)}} {p(.8)},{p(T1 - .45)}{{transform:translateY(720px) scale(1);opacity:1;filter:blur(0)}}
  {p(T1 - .45)}{{animation-timing-function:ease-in}} {p(T1)},100%{{transform:translateY(520px) scale(.9);opacity:0;filter:blur(18px)}}}}
.t{{background:{bg};color:{fg};letter-spacing:1px;border-radius:22px;box-shadow:0 18px 40px rgba(0,0,0,.35);line-height:1}}
#hk .t{{font-size:74px;padding:10px 40px 14px}} #hk .n{{position:relative;margin-top:24px;background:{SURF};font-size:150px;line-height:1;padding:14px 50px 30px;border-radius:30px;box-shadow:0 22px 46px rgba(0,0,0,.35);white-space:nowrap;animation-name:nm}}
@keyframes nm{{0%,{p(.55)}{{opacity:0;transform:translateY(30px)}} {p(.55)}{{animation-timing-function:cubic-bezier(.2,.9,.3,1)}} {p(1.0)},100%{{opacity:1;transform:none}}}}
#hk .n u{{position:absolute;left:50px;right:50px;bottom:16px;height:12px;border-radius:6px;background:{SUN};box-shadow:0 0 22px {SUN};transform-origin:0 50%;animation-name:ul}}
@keyframes ul{{0%,{p(1.0)}{{transform:scaleX(0)}} {p(1.0)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(1.6)},100%{{transform:scaleX(1)}}}}
.cnt{{animation-name:cnt;counter-reset:n var(--n)}} .cnt::after{{content:counter(n)}} @keyframes cnt{{0%,{p(.55)}{{--n:0}} {p(.55)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(1.35)},100%{{--n:{cnt or 0}}}}}
#hk .bd{{position:absolute;left:50%;bottom:100%;width:340px;height:340px;margin:0 0 34px -170px;border-radius:50%;background:#fff;border:9px solid {INK};box-shadow:0 20px 44px rgba(0,0,0,.4);padding:46px;animation-name:bd}}
@keyframes bd{{0%,{p(.45)}{{opacity:0;transform:scale(.2) rotate(-25deg)}} {p(.45)}{{animation-timing-function:cubic-bezier(.3,1.7,.5,1)}} {p(.95)},100%{{opacity:1;transform:none}}}}
/* 2. en-tête + départ */
#hd{{position:absolute;left:0;right:0;top:{safe.Y0 + 6}px;display:flex;flex-direction:column;align-items:center;animation-name:hd}}
@keyframes hd{{0%,{p(T1 + .1)}{{opacity:0;transform:translateY(-60px);filter:blur(14px)}} {p(T1 + .1)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T1 + .65)},100%{{opacity:1;transform:none;filter:blur(0)}}}}
#hd .t{{font-size:50px;padding:8px 28px 11px;border-radius:16px}} #hd .n{{margin-top:14px;max-width:860px;background:{SURF};font-size:{nfs}px;line-height:1;text-align:center;padding:12px 36px 16px;border-radius:22px;box-shadow:0 18px 40px rgba(0,0,0,.3)}}
.pin{{position:absolute;left:{PX}px;top:{PY}px;width:54px;height:54px;margin:-27px 0 0 -27px;border-radius:50%;background:{GREEN};border:8px solid #fff;box-shadow:0 4px 14px rgba(0,0,0,.55);animation-name:pin}}
@keyframes pin{{0%,{p(T1 + 1.4)}{{opacity:0;transform:scale(.1)}} {p(T1 + 1.65)}{{opacity:1;transform:scale(1.5)}} {p(T1 + 1.85)},{p(T3)}{{opacity:1;transform:scale(1)}} {p(T3 + .4)},100%{{opacity:0;transform:scale(1)}}}}
.ring{{position:absolute;left:{PX}px;top:{PY}px;width:54px;height:54px;margin:-27px 0 0 -27px;border-radius:50%;border:6px solid #fff;animation-name:rg}}
@keyframes rg{{0%,{p(T1 + 1.45)}{{opacity:0;transform:scale(.6)}} {p(T1 + 1.6)}{{opacity:.9;transform:scale(1)}} {p(T1 + 2.5)},100%{{opacity:0;transform:scale(4.6)}}}}
#pl{{position:absolute;left:0;right:0;top:{PY + 44}px;display:flex;flex-direction:column;align-items:center;gap:10px;animation-name:pl}}
@keyframes pl{{0%,{p(T1 + 1.7)}{{opacity:0;transform:translateY(24px)}} {p(T1 + 2.1)},{p(T3)}{{opacity:1;transform:none}} {p(T3 + .4)},100%{{opacity:0;transform:none}}}}
#pl b{{font:800 54px/1 S,sans-serif;background:{INK};color:#fff;padding:8px 26px 11px;border-radius:16px;box-shadow:0 10px 24px rgba(0,0,0,.4)}} #pl span{{font:700 34px I,sans-serif;background:{SURF};padding:7px 22px 9px;border-radius:14px;box-shadow:0 10px 24px rgba(0,0,0,.3)}}
/* 3. formats */
.cd{{position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;height:{CH}px;background:{SURF};border-radius:30px;box-shadow:0 22px 46px rgba(4,20,30,.45);display:flex;align-items:center;overflow:hidden}}
.cd i{{width:22px;align-self:stretch;flex:none}} .cd .tx{{flex:1;min-width:0;padding:0 20px 4px 30px}} .cd .lb{{font-weight:700;font-size:30px;text-transform:uppercase;letter-spacing:.06em}}
.cd .nm{{font-size:60px;line-height:1.05;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .cd .fg{{flex:none;text-align:right;margin-right:{30 + safe.X1 - safe.BTN_X}px}}
.cd .km{{font-size:72px;line-height:1}} .cd .km small{{font-size:36px}} .cd .dp{{font-weight:700;font-size:30px;color:{MUTED}}} .cd.mo .nm{{font-size:50px;color:{MUTED}}}
/* 4. places limitées */
#lim{{position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;top:800px;background:{SURF};border-radius:34px;box-shadow:0 26px 54px rgba(4,20,30,.5);text-align:center;padding:26px 30px 40px;animation-name:lim}}
@keyframes lim{{0%,{p(T3 + .3)}{{opacity:0;transform:scale(.6);filter:blur(16px)}} {p(T3 + .3)}{{animation-timing-function:cubic-bezier(.3,1.5,.5,1)}} {p(T3 + .8)},{p(T4)}{{opacity:1;transform:none;filter:blur(0)}} {p(T4)}{{animation-timing-function:ease-in}} {p(T4 + .35)},100%{{opacity:0;transform:translateY(-120px);filter:blur(16px)}}}}
#lim .big{{font-size:330px;line-height:.95;color:{GREEN}}} #lim .lt{{font-size:84px;line-height:1}} #lim .ld{{display:inline-block;margin-top:26px;font-weight:700;font-size:36px;background:{INK};color:#fff;padding:9px 26px 11px;border-radius:16px}}
.lc{{animation-name:lc;counter-reset:n var(--n)}} .lc::after{{content:counter(n)}} @keyframes lc{{0%,{p(T3 + .4)}{{--n:0}} {p(T3 + .4)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T3 + 1.6)},100%{{--n:{lim[0] if lim else 0}}}}}
/* 5. fin */
#fin{{position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;top:640px;background:{SURF};border-radius:34px;box-shadow:0 26px 54px rgba(4,20,30,.5);padding:34px {34 + safe.X1 - safe.BTN_X}px 34px 34px;display:flex;gap:34px;align-items:center;animation-name:fin}}
@keyframes fin{{0%,{p(T4 + .35)}{{opacity:0;transform:translateY(160px);filter:blur(16px)}} {p(T4 + .35)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T4 + .9)},100%{{opacity:1;transform:none;filter:blur(0)}}}}
#fin img{{width:300px;max-height:430px;object-fit:cover;border-radius:18px;box-shadow:0 12px 26px rgba(4,20,30,.35);flex:none}} #fin .x{{flex:1;min-width:0}}
#fin .fn{{font-size:{66 if len(nm) <= 22 else 54}px;line-height:1.02}} #fin .fd{{font-weight:600;font-size:34px;line-height:1.3;margin-top:14px}} #fin .fp{{font-weight:600;font-size:32px;color:{MUTED};margin-top:10px}}
#st{{position:absolute;left:0;right:0;top:1160px;display:flex;justify-content:center;animation-name:st}} #st .t{{font-size:68px;padding:12px 40px 16px}}
@keyframes st{{0%,{p(T4 + 1.0)}{{opacity:0;transform:scale(.4)}} {p(T4 + 1.0)}{{animation-timing-function:cubic-bezier(.3,1.6,.5,1)}} {p(T4 + 1.45)},100%{{opacity:1;transform:none}}}}
#lg{{position:absolute;left:0;right:0;top:{safe.Y1 - 150}px;display:flex;justify-content:center;animation-name:lg}}
@keyframes lg{{0%,{p(T4 + 1.5)}{{opacity:0;transform:translateY(30px)}} {p(T4 + 2.0)},100%{{opacity:1;transform:none}}}}
#lg .b{{display:flex;align-items:center;gap:18px;background:#fff;border:5px solid {INK};border-radius:999px;padding:10px 36px 10px 14px;box-shadow:0 16px 30px rgba(4,20,30,.3)}}
#lg .b img{{width:84px;display:block}} #lg .b div{{font:800 46px/1 S,sans-serif}} #lg .b small{{display:block;font:700 26px I,sans-serif;color:{TEAL};margin-top:3px}}
</style></head><body>
<div id="lens" class="anim"><div id="world" class="anim"><img src="{N.OCEAN}"><img src="{N.island()}"></div></div><div id="veil" class="anim"></div>
<div class="ring anim"></div><div class="pin anim"></div><div id="pl" class="anim"><b>{E(r['commune'])}</b><span>{E(N.when(r))}</span></div>
<div id="hd" class="anim"><div class="s t">{E(status if (ouvert or not o) else tag)}</div><div class="s n">{E(nm)}</div></div>
{cards}{limh}
<div id="fin" class="anim"><img src="{img}"><div class="x"><div class="s fn">{E(nm)}</div><div class="fd">{E(N.when(r))}<br>{E(r['commune'])}</div>{f'<div class="fp">Inscriptions sur {E(plat)}</div>' if plat else ''}</div></div>
<div id="st" class="anim"><div class="s t">{E(status)}</div></div>
<div id="lg" class="anim"><div class="b"><img src="{N.LOGO}"><div>Dossard Péi<small>Infos et lien d'inscription · dossardpei.re</small></div></div></div>
<div id="hk" class="anim"><div class="bd anim">{picto.picto('ouverture' if (ouvert or not o) else 'ouverture-h')}</div><div class="s t">{E(tag)}</div><div class="s n anim">{hook}<u class="anim"></u></div></div>
</body></html>'''
    page.ev = [(.25, 'pop', 520), (.5, 'pop', 420), (.6, 'pop', 700)] + [(.6 + i * .09, 'tick', 1400 + 60 * i, .04, .12) for i in range(8)] + [(1.05, 'whoosh', .6, .35), (T1 - .4, 'whoosh', 1.6), (T1 + 1.55, 'pop', 640), (T1 + 1.6, 'thud')] + \
              [e for i in range(n + (1 if more else 0)) for e in ((T2 + i * STEP, 'whoosh', .5, .3), (T2 + i * STEP + .3, 'pop', 480 + 60 * i, .12, .35))] + [(T3, 'whoosh', .6, .35)] + \
              ([(T3 + .35, 'thud')] + [(T3 + .45 + i * .1, 'tick', 1300 + 70 * i, .04, .12) for i in range(11)] + [(T3 + 1.6, 'chime'), (T4, 'whoosh', .6, .35)] if lim else []) + \
              [(T4 + .45, 'pop', 480, .12, .35), (T4 + 1.05, 'thud'), (T4 + 1.1, 'pop', 900, .12, .35), (T4 + 1.6, 'chime')]
    page.times = [1.5, T1 + 2.3, T3 - .1] + ([T4 - .2] if lim else []) + [DUR - .1]
    return html, DUR


def main(a):
    ouvert = '--ouvert' in a; ids = [x for x in a if not x.startswith('--')]
    data, races = load(); byid = {r['id']: r for r in races}; OUT.mkdir(parents=True, exist_ok=True)
    for rid in ids:
        r = byid.get(rid)
        if not r:
            print(f'{rid} : introuvable ou masquée'); continue
        if not ouvert and not r.get('ouverture'):
            print(f"{rid} : pas de date d'ouverture annoncée (champ ouverture) ; utilise --ouvert si les inscriptions sont ouvertes"); continue
        html, dur = page(r, ouvert); name = rid + ('-ouvert' if ouvert else '')
        f = OUT / f'_{name}.html'; f.write_text(html); tmp = OUT / f'_{name}.mp4'
        rec.record(f, tmp, dur, stills=[(1.6, OUT / f'{name}-couverture.jpg')])
        wav = OUT / f'_{name}.wav'; sfx.track(page.ev, dur, wav); sfx.mux(tmp, wav); wav.unlink()
        tmp.replace(OUT / f'{name}.mp4'); f.unlink()
        print(f'ok {dur:.1f} s\n{OUT / (name + ".mp4")}\n{OUT / (name + "-couverture.jpg")}')


if __name__ == '__main__':
    main(sys.argv[1:])
