"""Reel « Ouverture des inscriptions » avec les parcours (1080x1920, ~17 s, bruitages, sans musique) : pour une course dont les tracés
sont sur le site (gpx/<id>.json, tracé de l'organisateur ; jamais WeRun). Vue de dessus, zoom modéré sur l'ensemble des parcours,
un parcours après l'autre du plus court au plus long (zoom sur le premier, puis on recule), une couleur par format (--couleurs pour reprendre celles de l'affiche), légende avec km et D+.
  python3 social/ouverture_traces.py <id> [--ouvert] [--couleurs '#4aa3ea,#6cc32f,#f59a1e,#e23e9c']
Les couleurs suivent l'ordre des formats du plus long au plus court ; le relais n'est pas tracé (mention sur la ligne du format qu'il suit). Sortie : social/out/ouverture/<id>-traces[-ouvert].mp4 + couverture."""
import sys, re, json, datetime as D
from core import load, MAP, P_xy, ROOT, SOC
import nouveau as N
import ouverture as O
import rec, sfx, picto, safe
from meteo import SEA

OUT = O.OUT; W, H = 1080, 1920
INK, TEAL, SURF, MUTED, SUN, GREEN = N.INK, N.TEAL, N.SURF, N.MUTED, '#ffd400', '#2e7d32'
PAL = ['#4aa3ea', '#6cc32f', '#f59a1e', '#e23e9c', '#9b6be0']


def tracks(r, data):
    g = (data.get('gpx') or {}).get(r['id'])
    if not g or not g.get('file') or 'werun' in (g.get('src') or ''):
        return []
    return json.loads((ROOT / g['file']).read_text())['tracks']


def page(r, data, ouvert=False, pal=None, today=None):
    TR = tracks(r, data)
    if not TR:
        return None, 0
    M = MAP(); E = N.esc; F = N.F; today = today or D.date.today(); pal = pal or PAL
    o = D.datetime.fromisoformat(r['ouverture']) if r.get('ouverture') else None
    bg, fg = picto.TAG['ouverture']
    # ---- formats : du plus court au plus long ; le relais n'est pas tracé (même parcours), il est signalé sur la ligne du format qu'il suit
    solo = sorted([e for e in r['epreuves'] if e.get('km') and e.get('type') != 'relais'], key=lambda e: e['km'])[:4]
    rel = [e for e in r['epreuves'] if e.get('km') and e.get('type') == 'relais']
    big = sorted(solo, key=lambda e: -e['km'])                  # couleurs dans l'ordre de l'affiche : du plus long au plus court
    items, used = [], set()
    for e in solo:
        ti = min((k for k in range(len(TR)) if k not in used), key=lambda k: abs(TR[k]['km'] - e['km']), default=None)
        if ti is None: continue
        used.add(ti); rl = next((x for x in rel if abs(x['km'] - e['km']) < 1), None); par = re.search(r'\(([^)]*)\)\s*$', rl['nom']) if rl else None
        sub = ('ou en relais' + (' à ' + re.sub(r'\D', '', par.group(1)) if par and re.search(r'\d', par.group(1)) else '')) if rl else ''
        items.append(dict(nm=re.sub(r'\s*\([^)]*\)\s*$', '', e['nom']), sub=sub, km=N.fmt_km(e['km']), dp=f"{e['dp']:,}".replace(',', ' ') if e.get('dp') else '', col=pal[big.index(e) % len(pal)], ti=ti))
    n = len(items)
    # ---- cadrage par étape : zoom sur le plus petit parcours, puis on recule à chaque parcours suivant
    LH, LG = 100, 12; LY0 = safe.Y1 - n * (LH + LG) + LG
    AX, AY0, AY1 = 540, 430, LY0 - 40; AW, AH = 800, AY1 - AY0; AY = (AY0 + AY1) / 2
    proj = [[P_xy(q[0], q[1]) for q in TR[it['ti']]['pts']] for it in items]
    k0 = 1000 / M['W']; ST = []
    for j in range(n):
        xs = [x for t in proj[:j + 1] for x, _ in t]; ys = [y for t in proj[:j + 1] for _, y in t]
        K = min(.84 * min(AW / (max(xs) - min(xs)), AH / (max(ys) - min(ys))), 9 * k0)
        ST.append((K, (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    KF = ST[-1][0]
    cam = lambda k, wx, wy, sx, sy: f'translate({sx - wx * k:.1f}px,{sy - wy * k:.1f}px) scale({k:.4f})'
    T1 = 2.6; A, B = [], []; t = T1 + 1.4
    for j in range(n):
        d = 1.9 + .55 * j; A.append(t); B.append(t + d); t += d + 1.1          # tracé, courte pause, puis recul vers le cadrage suivant
    T3 = B[-1] + 1.0; lim = re.search(r'(\d[\d ]*) par (parcours|course|épreuve|format)', r.get('info') or '')
    T4 = T3 + (2.8 if lim else 0); DUR = T4 + 4.2
    p = lambda t: f'{t / DUR * 100:.2f}%'
    EZ = 'animation-timing-function:cubic-bezier(.6,0,.25,1)'
    stops = [(0, k0 * .96, M['W'] / 2, M['H'] / 2, 540, 900, ''), (T1 - .3, k0, M['W'] / 2, M['H'] / 2, 540, 900, EZ), (A[0], *ST[0], AX, AY, '')]
    for j in range(1, n):
        stops += [(B[j - 1] + .25, *ST[j - 1], AX, AY, EZ), (A[j] + .15, *ST[j], AX, AY, '')]
    stops.append((DUR, ST[-1][0] * 1.04, ST[-1][1], ST[-1][2], AX, AY, ''))
    camk = ' '.join(f'{p(t)}{{transform:{cam(K, x, y, sx, sy)};--k:{K:.4f};{e}}}' for t, K, x, y, sx, sy, e in stops)
    paths = ''
    for i in sorted(range(n), key=lambda i: -TR[items[i]['ti']]['km']):          # le plus long dessous, le plus court dessus
        it = items[i]
        dd = 'M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in proj[i])
        k = i - (n - 1) / 2; tf = f'transform:translate(calc({6 * k:.1f}px / var(--k)),calc({4 * k:.1f}px / var(--k)))'   # décalage constant à l'écran (quelques px, quel que soit le zoom) : les couleurs restent côte à côte sur les tronçons communs
        paths += f'<path class="dr cs anim" style="animation-name:dr{i};{tf}" pathLength="1" d="{dd}"/><path class="dr cl anim" style="animation-name:dr{i};stroke:{it["col"]};{tf}" pathLength="1" d="{dd}"/>'
    drk = ''.join(f'@keyframes dr{i}{{0%,{p(A[i])}{{stroke-dashoffset:1}} {p(A[i])}{{animation-timing-function:cubic-bezier(.45,.05,.3,1)}} {p(B[i])},100%{{stroke-dashoffset:0}}}}' for i in range(n))
    sx, sy = proj[0][0]
    leg = ''.join(f"""<div class="lg anim" style="top:{LY0 + i * (LH + LG)}px;animation-name:lg{i}"><i style="background:{it['col']}"></i>
 <div class="nm s">{E(it['nm'])}{f'<small> · {E(it["sub"])}</small>' if it['sub'] else ''}</div><div class="fg"><b class="s">{it['km']}<small> km</small></b>{f'<span>{it["dp"]} D+</span>' if it['dp'] else ''}</div></div>
<style>@keyframes lg{i}{{0%,{p(A[i] - .25)}{{opacity:0;transform:translateX(380px) skewX(-8deg);filter:blur(16px)}} {p(A[i] - .25)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(A[i] + .25)},{p(T3)}{{opacity:1;transform:none;filter:blur(0)}} {p(T3)}{{animation-timing-function:ease-in}} {p(T3 + .35)},100%{{opacity:0;transform:translateX(-380px) skewX(8deg);filter:blur(16px)}}}}</style>""" for i, it in enumerate(items))
    if ouvert or not o:
        tag, hook, cnt, status = 'Inscriptions', "C'est ouvert !", None, 'Inscriptions ouvertes'
    else:
        day, hh = O.moment(o, today); tag = 'Ouverture des inscriptions'; cnt = o.hour if not o.minute else None
        hook = f'{day} · ' + ('<span class="cnt anim"></span> h' if cnt is not None else hh); status = f"Ouverture {day[0].lower() + day[1:]} à {hh}"
    plat = O.platform(r); nm = r['nom']; nfs = 92 if len(nm) <= 18 else (76 if len(nm) <= 28 else 62)
    limh = f'''<div id="lim" class="anim"><div class="big s"><span class="lc anim"></span></div><div class="x"><div class="lt s">places par {lim.group(2)}</div><div class="ld">{E(N.when(r))} · {E(r['commune'])}</div></div></div>''' if lim else ''
    html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:S;font-weight:800;src:url('{F}/SairaCondensed-800.woff2')}}
@font-face{{font-family:I;font-weight:600;src:url('{F}/inter-latin-600-normal.woff2')}}
@font-face{{font-family:I;font-weight:700;src:url('{F}/inter-latin-700-normal.woff2')}}
@property --n{{syntax:'<integer>';initial-value:0;inherits:false}}
@property --k{{syntax:'<number>';initial-value:1;inherits:true}}
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#083b5a}}
body{{font-family:I,sans-serif;color:{INK};position:relative}} .s{{font-family:S,sans-serif;font-weight:800}}
.anim{{animation-duration:{DUR}s;animation-fill-mode:both;animation-timing-function:linear}}
#lens{{position:absolute;inset:0;background:{SEA};animation-name:lens}}
@keyframes lens{{0%,{p(T1 - .4)}{{filter:blur(22px) saturate(.8)}} {p(T1 - .4)}{{animation-timing-function:ease-out}} {p(T1 + .9)},100%{{filter:blur(0) saturate(.9)}}}}
#world{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px;transform-origin:0 0;animation-name:cam}}
@keyframes cam{{{camk}}}
#world img{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px}}
#veil{{position:absolute;inset:-2000px;background:#06202e;animation-name:veil}} @keyframes veil{{0%,{p(T1 - .3)}{{opacity:.35}} {p(T1 + .8)},100%{{opacity:.28}}}}
#world svg{{position:absolute;left:0;top:0;overflow:visible}} .dr{{fill:none;stroke-linejoin:round;stroke-linecap:round;stroke-dasharray:1}}
.cs{{stroke:#06202e;stroke-opacity:.5;stroke-width:calc(12px / var(--k))}} .cl{{stroke-width:calc(8px / var(--k))}} {drk}
#dep{{fill:#fff;stroke:{INK};stroke-width:calc(7px / var(--k));animation-name:dep}} @keyframes dep{{0%,{p(A[0] - .4)}{{opacity:0}} {p(A[0] - .1)},100%{{opacity:1}}}}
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
#hd{{position:absolute;left:0;right:0;top:{safe.Y0 + 6}px;display:flex;flex-direction:column;align-items:center;animation-name:hd}}
@keyframes hd{{0%,{p(T1 + .1)}{{opacity:0;transform:translateY(-60px);filter:blur(14px)}} {p(T1 + .1)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T1 + .65)},100%{{opacity:1;transform:none;filter:blur(0)}}}}
#hd .t{{font-size:50px;padding:8px 28px 11px;border-radius:16px}} #hd .n{{margin-top:14px;max-width:860px;background:{SURF};font-size:{nfs}px;line-height:1;text-align:center;padding:12px 36px 16px;border-radius:22px;box-shadow:0 18px 40px rgba(0,0,0,.3)}}
.lg{{position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;height:{LH}px;background:{SURF};border-radius:24px;box-shadow:0 16px 34px rgba(4,20,30,.45);display:flex;align-items:center;gap:22px;padding:0 {26 + safe.X1 - safe.BTN_X}px 0 26px}}
.lg i{{width:64px;height:14px;border-radius:7px;flex:none}} .lg .nm{{flex:1;min-width:0;font-size:52px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}} .lg .nm small{{font:600 30px I,sans-serif;color:{MUTED}}}
.lg .fg{{flex:none;text-align:right;line-height:1}} .lg .fg b{{font-size:56px}} .lg .fg b small{{font-size:30px}} .lg .fg span{{display:block;font-weight:700;font-size:26px;color:{MUTED};margin-top:2px}}
#lim{{position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;top:{safe.Y1 - 330}px;height:330px;background:{SURF};border-radius:34px;box-shadow:0 26px 54px rgba(4,20,30,.5);display:flex;align-items:center;gap:30px;padding:0 {30 + safe.X1 - safe.BTN_X}px 0 44px;animation-name:lim}}
@keyframes lim{{0%,{p(T3 + .3)}{{opacity:0;transform:translateX(380px) skewX(-8deg);filter:blur(16px)}} {p(T3 + .3)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T3 + .8)},{p(T4)}{{opacity:1;transform:none;filter:blur(0)}} {p(T4)}{{animation-timing-function:ease-in}} {p(T4 + .35)},100%{{opacity:0;transform:translateX(-380px) skewX(8deg);filter:blur(16px)}}}}
#lim .big{{font-size:250px;line-height:1;color:{GREEN};flex:none}} #lim .lt{{font-size:76px;line-height:1}} #lim .ld{{font-weight:700;font-size:32px;line-height:1.25;color:{MUTED};margin-top:14px}}
.lc{{animation-name:lc;counter-reset:n var(--n)}} .lc::after{{content:counter(n)}} @keyframes lc{{0%,{p(T3 + .4)}{{--n:0}} {p(T3 + .4)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(T3 + 1.6)},100%{{--n:{int(lim.group(1).replace(' ', '')) if lim else 0}}}}}
#st{{position:absolute;left:0;right:0;top:{safe.Y1 - 330}px;display:flex;flex-direction:column;align-items:center;gap:16px;animation-name:st}} #st .t{{font-size:68px;padding:12px 40px 16px}}
#st span{{font-weight:700;font-size:34px;background:{SURF};padding:8px 24px 10px;border-radius:14px;box-shadow:0 10px 24px rgba(0,0,0,.3)}}
@keyframes st{{0%,{p(T4 + .4)}{{opacity:0;transform:scale(.4)}} {p(T4 + .4)}{{animation-timing-function:cubic-bezier(.3,1.6,.5,1)}} {p(T4 + .9)},100%{{opacity:1;transform:none}}}}
#lo{{position:absolute;left:0;right:0;top:{safe.Y1 - 122}px;display:flex;justify-content:center;animation-name:lo}}
@keyframes lo{{0%,{p(T4 + 1.0)}{{opacity:0;transform:translateY(30px)}} {p(T4 + 1.5)},100%{{opacity:1;transform:none}}}}
#lo .b{{display:flex;align-items:center;gap:18px;background:#fff;border:5px solid {INK};border-radius:999px;padding:10px 36px 10px 14px;box-shadow:0 16px 30px rgba(4,20,30,.3)}}
#lo .b img{{width:84px;display:block}} #lo .b div{{font:800 46px/1 S,sans-serif}} #lo .b small{{display:block;font:700 26px I,sans-serif;color:{TEAL};margin-top:3px}}
</style></head><body>
<div id="lens" class="anim"><div id="world" class="anim"><img src="{N.OCEAN}"><img src="{N.island()}"><div id="veil" class="anim"></div>
<svg width="{M['W']}" height="{M['H']}" viewBox="0 0 {M['W']} {M['H']}">{paths}<circle id="dep" class="anim" cx="{sx:.2f}" cy="{sy:.2f}" r="{13 / ST[0][0]:.3f}"/></svg></div></div>
<div id="hd" class="anim"><div class="s t">{E(status if (ouvert or not o) else tag)}</div><div class="s n">{E(nm)}</div></div>
{leg}{limh}
<div id="st" class="anim"><div class="s t">{E(status)}</div>{f'<span>Inscriptions sur {E(plat)}</span>' if plat else ''}</div>
<div id="lo" class="anim"><div class="b"><img src="{N.LOGO}"><div>Dossard Péi<small>Parcours, infos et inscription · dossardpei.re</small></div></div></div>
<div id="hk" class="anim"><div class="bd anim">{picto.picto('ouverture' if (ouvert or not o) else 'ouverture-h')}</div><div class="s t">{E(tag)}</div><div class="s n anim">{hook}<u class="anim"></u></div></div>
</body></html>'''
    page.ev = [(.25, 'pop', 520), (.5, 'pop', 420), (.6, 'pop', 700)] + [(.6 + i * .09, 'tick', 1400 + 60 * i, .04, .12) for i in range(8)] + [(1.05, 'whoosh', .6, .35), (T1 - .4, 'whoosh', 1.6)]
    for i in range(n):
        page.ev += [(A[i] - .25, 'pop', 480 + 90 * i, .1, .3), (A[i], 'whoosh', B[i] - A[i], .3)] + [(A[i] + .3 + k * .3, 'tick', 1200 + 60 * k, .04, .1) for k in range(int((B[i] - A[i] - .4) / .3))] + [(B[i], 'pop', 760 + 120 * i, .12, .3)]
        if i < n - 1: page.ev.append((B[i] + .25, 'whoosh', .9, .25, False))
    page.ev += [(B[-1] + .1, 'chime'), (T3, 'whoosh', .6, .35)] + \
               ([(T3 + .4, 'thud')] + [(T3 + .45 + i * .1, 'tick', 1300 + 70 * i, .04, .12) for i in range(11)] + [(T3 + 1.6, 'chime'), (T4, 'whoosh', .6, .35)] if lim else []) + [(T4 + .45, 'thud'), (T4 + .5, 'pop', 900, .12, .35), (T4 + 1.1, 'chime')]
    page.times = [1.5] + [B[i] - .2 for i in range(n)] + ([T4 - .2] if lim else []) + [DUR - .1]
    return html, DUR


def main(a):
    ouvert = '--ouvert' in a; pal = a[a.index('--couleurs') + 1].split(',') if '--couleurs' in a else None
    ids = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--couleurs')]
    data, races = load(); byid = {r['id']: r for r in races}; OUT.mkdir(parents=True, exist_ok=True)
    for rid in ids:
        r = byid.get(rid)
        if not r:
            print(f'{rid} : introuvable ou masquée'); continue
        html, dur = page(r, data, ouvert, pal)
        if not html:
            print(f"{rid} : pas de tracé de l'organisateur sur le site (gpx) ; utilise ouverture.py"); continue
        name = f"{rid}-traces{'-ouvert' if ouvert else ''}"; f = OUT / f'_{name}.html'; f.write_text(html); tmp = OUT / f'_{name}.mp4'
        rec.record(f, tmp, dur, stills=[(1.6, OUT / f'{name}-couverture.jpg')])
        wav = OUT / f'_{name}.wav'; sfx.track(page.ev, dur, wav); sfx.mux(tmp, wav); wav.unlink()
        tmp.replace(OUT / f'{name}.mp4'); f.unlink()
        print(f'ok {dur:.1f} s\n{OUT / (name + ".mp4")}\n{OUT / (name + "-couverture.jpg")}')


if __name__ == '__main__':
    main(sys.argv[1:])
