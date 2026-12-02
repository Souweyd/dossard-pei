"""Reel « Ouverture des inscriptions » avec les parcours (1080x1920, ~17 s, bruitages, sans musique) : pour une course dont les tracés
sont sur le site (gpx/<id>.json, tracé de l'organisateur ; jamais WeRun). Vue de dessus, zoom modéré sur l'ensemble des parcours,
tous tracés en même temps, une couleur par format (--couleurs pour reprendre celles de l'affiche), légende avec km et D+.
  python3 social/ouverture_traces.py <id> [--ouvert] [--couleurs '#4aa3ea,#6cc32f,#f59a1e,#e23e9c']
Les couleurs suivent l'ordre des formats du plus long au plus court, relais en dernier. Sortie : social/out/ouverture/<id>-traces[-ouvert].mp4 + couverture."""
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
    # ---- formats : solo du plus long au plus court, puis relais ; chacun rattaché au tracé de distance la plus proche
    eps = sorted(r['epreuves'], key=lambda e: ((e.get('type') == 'relais'), -(e.get('km') or 0)))
    eps = [e for e in eps if e.get('km')][:5]
    items = []
    for i, e in enumerate(eps):
        ti = min(range(len(TR)), key=lambda k: abs(TR[k]['km'] - e['km']))
        nm = re.sub(r'\s*\([^)]*\)\s*$', '', e['nom']); par = re.search(r'\(([^)]*)\)\s*$', e['nom'])
        if e.get('type') == 'relais': nm = re.sub(r'^Relais\s+', 'Relais ', nm)
        items.append(dict(nm=nm, sub=par.group(1) if par else '', km=N.fmt_km(e['km']), dp=f"{e['dp']:,}".replace(',', ' ') if e.get('dp') else '', col=pal[i % len(pal)], ti=ti, dup=any(x['ti'] == ti for x in items)))
    n = len(items)
    # ---- cadrage : tous les parcours dans la zone de carte, avec de la marge (zoom modéré)
    LH, LG = 100, 12; LY0 = safe.Y1 - n * (LH + LG) + LG
    AX, AY0, AY1 = 540, 430, LY0 - 40; AW, AH = 800, AY1 - AY0
    proj = [[P_xy(p[0], p[1]) for p in t['pts']] for t in TR]
    xs = [x for t in proj for x, _ in t]; ys = [y for t in proj for _, y in t]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    KF = .86 * min(AW / (max(xs) - min(xs)), AH / (max(ys) - min(ys))); AY = (AY0 + AY1) / 2
    S = lambda x, y: (AX + (x - cx) * KF, AY + (y - cy) * KF)
    k0 = 1000 / M['W']
    cam = lambda k, wx, wy, sx, sy: f'translate({sx - wx * k:.1f}px,{sy - wy * k:.1f}px) scale({k:.4f})'
    T1 = 2.6; TA, TB = T1 + 1.5, T1 + 6.6; T3 = TB + 1.3; lim = re.search(r'(\d[\d ]*) par (parcours|course|épreuve|format)', r.get('info') or '')
    T4 = T3 + (2.8 if lim else 0); DUR = T4 + 4.2
    p = lambda t: f'{t / DUR * 100:.2f}%'
    paths, defs = '', ''
    for i, it in enumerate(items):
        k = it['ti'] - (len(TR) - 1) / 2; ox, oy = 7 * k, 5 * k              # léger décalage par parcours : les couleurs restent visibles sur les tronçons communs
        pts = proj[it['ti']]; dd = 'M' + 'L'.join(f'{x + ox:.1f} {y + oy:.1f}' for x, y in (S(*q) for q in pts))
        if it['dup']:      # même parcours qu'un autre format (relais) : pointillés par-dessus, révélés par un masque
            defs += f'<mask id="mk{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><path class="dr anim" pathLength="1" d="{dd}" fill="none" stroke="#fff" stroke-width="20"/></mask>'
            paths += f'<path d="{dd}" fill="none" stroke="{it["col"]}" stroke-width="9" stroke-linecap="round" stroke-dasharray="2 22" mask="url(#mk{i})"/>'
        else:
            paths += f'<path class="dr anim" pathLength="1" d="{dd}" fill="none" stroke="#06202e" stroke-opacity=".6" stroke-width="16" stroke-linejoin="round" stroke-linecap="round"/><path class="dr anim" pathLength="1" d="{dd}" fill="none" stroke="{it["col"]}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/>'
    sx, sy = S(*proj[0][0])
    leg = ''.join(f'''<div class="lg anim" style="top:{LY0 + i * (LH + LG)}px;animation-name:lg{i}"><i style="background:{it['col']}{';background-image:repeating-linear-gradient(90deg,transparent 0 10px,' + SURF + ' 10px 20px)' if it['dup'] else ''}"></i>
 <div class="nm s">{E(it['nm'])}{f'<small> · {E(it["sub"])}</small>' if it['sub'] else ''}</div><div class="fg"><b class="s">{it['km']}<small> km</small></b>{f'<span>{it["dp"]} D+</span>' if it['dp'] else ''}</div></div>
<style>@keyframes lg{i}{{0%,{p(TA - .3 + i * .16)}{{opacity:0;transform:translateX(380px) skewX(-8deg);filter:blur(16px)}} {p(TA - .3 + i * .16)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(TA + .2 + i * .16)},{p(T3)}{{opacity:1;transform:none;filter:blur(0)}} {p(T3)}{{animation-timing-function:ease-in}} {p(T3 + .35)},100%{{opacity:0;transform:translateX(-380px) skewX(8deg);filter:blur(16px)}}}}</style>''' for i, it in enumerate(items))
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
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#083b5a}}
body{{font-family:I,sans-serif;color:{INK};position:relative}} .s{{font-family:S,sans-serif;font-weight:800}}
.anim{{animation-duration:{DUR}s;animation-fill-mode:both;animation-timing-function:linear}}
#lens{{position:absolute;inset:0;background:{SEA};animation-name:lens}}
@keyframes lens{{0%,{p(T1 - .4)}{{filter:blur(22px) saturate(.8)}} {p(T1 - .4)}{{animation-timing-function:ease-out}} {p(T1 + .9)},100%{{filter:blur(0) saturate(.9)}}}}
#world{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px;transform-origin:0 0;animation-name:cam}}
@keyframes cam{{0%{{transform:{cam(k0 * .96, M['W'] / 2, M['H'] / 2, 540, 900)}}} {p(T1 - .3)}{{transform:{cam(k0, M['W'] / 2, M['H'] / 2, 540, 900)};animation-timing-function:cubic-bezier(.6,0,.25,1)}} {p(T1 + 1.4)},100%{{transform:{cam(KF, cx, cy, AX, AY)}}}}}
#world img{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px}}
#veil{{position:absolute;inset:0;background:#06202e;animation-name:veil}} @keyframes veil{{0%,{p(T1 - .3)}{{opacity:.35}} {p(T1 + .8)},100%{{opacity:.28}}}}
svg.tr{{position:absolute;left:0;top:0}} .dr{{stroke-dasharray:1;animation-name:dr}} @keyframes dr{{0%,{p(TA)}{{stroke-dashoffset:1}} {p(TA)}{{animation-timing-function:cubic-bezier(.45,.05,.3,1)}} {p(TB)},100%{{stroke-dashoffset:0}}}}
#dep{{position:absolute;left:{sx:.0f}px;top:{sy:.0f}px;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;background:#fff;border:7px solid {INK};animation-name:dep}}
@keyframes dep{{0%,{p(TA - .4)}{{opacity:0;transform:scale(.1)}} {p(TA - .15)}{{opacity:1;transform:scale(1.5)}} {p(TA)},100%{{opacity:1;transform:scale(1)}}}}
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
<div id="lens" class="anim"><div id="world" class="anim"><img src="{N.OCEAN}"><img src="{N.island()}"></div></div><div id="veil" class="anim"></div>
<svg class="tr" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>{defs}</defs>{paths}</svg><div id="dep" class="anim"></div>
<div id="hd" class="anim"><div class="s t">{E(status if (ouvert or not o) else tag)}</div><div class="s n">{E(nm)}</div></div>
{leg}{limh}
<div id="st" class="anim"><div class="s t">{E(status)}</div>{f'<span>Inscriptions sur {E(plat)}</span>' if plat else ''}</div>
<div id="lo" class="anim"><div class="b"><img src="{N.LOGO}"><div>Dossard Péi<small>Parcours, infos et inscription · dossardpei.re</small></div></div></div>
<div id="hk" class="anim"><div class="bd anim">{picto.picto('ouverture' if (ouvert or not o) else 'ouverture-h')}</div><div class="s t">{E(tag)}</div><div class="s n anim">{hook}<u class="anim"></u></div></div>
</body></html>'''
    page.ev = [(.25, 'pop', 520), (.5, 'pop', 420), (.6, 'pop', 700)] + [(.6 + i * .09, 'tick', 1400 + 60 * i, .04, .12) for i in range(8)] + [(1.05, 'whoosh', .6, .35), (T1 - .4, 'whoosh', 1.6), (TA - .3, 'pop', 640)] + \
              [(TA - .3 + i * .16, 'pop', 480 + 70 * i, .1, .3) for i in range(n)] + [(TA, 'whoosh', 2.2, .3)] + [(TA + .5 + i * .32, 'tick', 1200 + 40 * i, .04, .1) for i in range(int((TB - TA - .6) / .32))] + [(TB, 'chime'), (T3, 'whoosh', .6, .35)] + \
              ([(T3 + .4, 'thud')] + [(T3 + .45 + i * .1, 'tick', 1300 + 70 * i, .04, .12) for i in range(11)] + [(T3 + 1.6, 'chime'), (T4, 'whoosh', .6, .35)] if lim else []) + [(T4 + .45, 'thud'), (T4 + .5, 'pop', 900, .12, .35), (T4 + 1.1, 'chime')]
    page.times = [1.5, (TA + TB) / 2, TB + .8] + ([T4 - .2] if lim else []) + [DUR - .1]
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
