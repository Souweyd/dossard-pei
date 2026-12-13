"""Story vidéo « Météo des courses » du week-end (1080×1920, MP4 avec bruitages), à partir de weather.json.
Modèle validé le 14/11/2026 : « Météo des courses » et les dates sur la carte floutée, puis vue d'ensemble de l'île ;
course après course (ordre chronologique), un point se pose sur le départ, un trait en part vers son cadre météo
(nom, temps et température pendant la course, jour et heure, commune, terrain glissant, pluie, vent).
Depuis le 12/12/2026 : températures en compteurs, pictos animés (soleil qui tourne, picto qui flotte) et, à la fin,
chaque cadre se soulève à son tour dans l'ordre des départs (anneau sur son point) au lieu d'une image fixe.
Cadres au-dessus de l'île pour les courses du nord, en dessous pour celles du sud ; 7 courses au plus (4 au-dessus, 3 en dessous)
(au-delà : 6 + « + N autres courses »). Une course sur deux jours n'a qu'un cadre (son premier jour).
Usage (depuis la racine du dépôt) : python3 social/meteo.py <date du vendredi>   ex. python3 social/meteo.py 2026-11-13
Sortie : social/out/meteo/story-meteo-<vendredi>.mp4 ; « rien » s'il n'y a pas de course avec météo samedi / dimanche."""
import sys, json, pathlib, re, datetime as D
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from core import load, MAP, P_xy, ROOT, JOURS, JOURS_C, MOIS
from nouveau import island, INK, TEAL, SURF, esc
import rec, sfx, picto, safe

OUT = ROOT / 'social' / 'out' / 'meteo'
F = (ROOT / 'social' / 'fonts').as_uri()
LOGO = (ROOT / 'social' / 'assets' / 'logo-512.png').as_uri()
OCEAN = (ROOT / 'ocean.webp').as_uri()        # same IGN sea picture as the site map
SEA = '#083b5a'
W, H = 1080, 1920
WXT = {'clearsky': 'Ensoleillé', 'fair': 'Plutôt beau', 'partlycloudy': 'Éclaircies', 'cloudy': 'Nuageux', 'fog': 'Brouillard',
       'lightrain': 'Faible pluie', 'rain': 'Pluie', 'heavyrain': 'Fortes pluies', 'lightrainshowers': 'Quelques averses',
       'rainshowers': 'Averses', 'heavyrainshowers': 'Fortes averses'}
# line icons of the site (same drawings as the weather block of a race page)
SUN = '<circle cx="12" cy="12" r="4.2"/><g class="rays"><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></g>'
CLOUD = '<path d="M7 18.5h10.2a3.8 3.8 0 0 0 .4-7.6 5.6 5.6 0 0 0-10.9 1.2A3.2 3.2 0 0 0 7 18.5Z"/>'
PART = '<g class="rays"><path d="M8.5 4.2v1.6M3.6 9.1h1.6M5 5.6l1.1 1.1M12 5.6l-1.1 1.1"/></g><path d="M5.9 11.6a3.2 3.2 0 0 1 5.6-3"/><g class="drift"><path d="M9 19.5h8.6a3.4 3.4 0 0 0 .3-6.8 5 5 0 0 0-9.7 1.1A2.9 2.9 0 0 0 9 19.5Z"/></g>'
RAIN = '<path d="M7 15h10.2a3.6 3.6 0 0 0 .4-7.2 5.4 5.4 0 0 0-10.5 1.1A3 3 0 0 0 7 15Z"/><g class="drops"><path d="M8.5 18l-1 2.5M12.5 18l-1 2.5M16.5 18l-1 2.5"/></g>'
STORM = '<path d="M7 14.5h10.2a3.6 3.6 0 0 0 .4-7.2 5.4 5.4 0 0 0-10.5 1.1A3 3 0 0 0 7 14.5Z"/><g class="flash"><path d="m12.5 15.5-2 3.5h3l-2 3.5"/></g>'
ICON = dict(sun=(SUN, '#fff4d6', '#e39a00'), part=(PART, '#fff1d9', '#d98a00'), cloud=(CLOUD, '#eef1f4', '#6b7a88'),
            fog=(CLOUD, '#eef1f4', '#6b7a88'), rain=(RAIN, '#e3f0fb', '#2b7bc0'), storm=(STORM, '#ece8f7', '#5b4bb0'))
TEMP = '<path d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0Z"/><path d="M12 9v7.5"/>'
SMALL = {'drop': '<path d="M12 3.5s-5.5 6.2-5.5 10a5.5 5.5 0 0 0 11 0c0-3.8-5.5-10-5.5-10Z"/>',
         'wind': '<path d="M3 9h11a2.5 2.5 0 1 0-2.5-2.5M3 13h15a2.5 2.5 0 1 1-2.5 2.5M3 17h7"/>',
         'peak': '<path d="m3 19 6.5-11 3.5 6 2-3.2L21 19Z"/><path d="m8 10.4 1.5 1.3 1.5-1.3"/>',
         'wet': '<path d="M4 18c2 0 2-1.5 4-1.5s2 1.5 4 1.5 2-1.5 4-1.5 2 1.5 4 1.5"/><path d="M12 4s-3 3.4-3 5.5a3 3 0 0 0 6 0C15 7.4 12 4 12 4Z"/>'}


SRC = 'MET Norway'


def kind(s):
    s = s or ''
    if 'thunder' in s: return 'storm'
    if any(k in s for k in ('rain', 'sleet', 'snow')): return 'rain'
    if s == 'fog': return 'fog'
    if s == 'cloudy': return 'cloud'
    if s in ('partlycloudy', 'fair'): return 'part'
    return 'sun'


def svg(p, s, col, sw=1.8): return f'<svg width="{s}" height="{s}" viewBox="0 0 24 24" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round" style="overflow:visible">{p}</svg>'


def mm(x): return '0 mm' if x < 1 else (f'{round(x)} mm' if x >= 10 else f'{x:.1f} mm'.replace('.', ','))


GRAD = dict(sun=('#f6b73c', '#e3762a'), part=('#5fb3ec', '#2f7fc9'), cloud=('#8597a8', '#536576'), fog=('#8597a8', '#536576'),
            rain=('#4f86b8', '#2a4f7a'), storm=('#5b5891', '#2e2b57'))
# zone de sécurité 9:16 (safe.py, 27/11/2026) : 4 cadres au plus au-dessus de l'île, 3 en dessous (les boutons de TikTok
# occupent la droite à cette hauteur), pied (logo + source) en une ligne au-dessus de la bande du bas
CW, CH, GAP = 216, 244, 12                   # weather card size and gap
KF, CY = 600 / 1100, 912                     # final zoom and centre of the island
TOP_Y, BOT_Y = 388, safe.Y1 - 76 - 244       # rows of cards above / under the island
TOP_X, BOT_X = (safe.X0, safe.X1), (safe.X0, safe.BTN_X)
STEP = .5                                    # one race every half second


def races(friday):
    wx = json.loads((ROOT / 'weather.json').read_text())
    global SRC
    # source de la prévision citée en bas de la story (rundata.re depuis le 27/11, MET Norway en secours)
    SRC = 'rundata.re' if 'rundata' in (wx.get('src') or '') else 'MET Norway'
    data, rs = load(); by = {r['id']: r for r in rs}
    days = {friday + D.timedelta(days=1), friday + D.timedelta(days=2)}
    out, seen = [], set()
    for rid, lst in wx['races'].items():
        for x in sorted(lst, key=lambda x: x['date']):
            if rid in by and rid not in seen and D.date.fromisoformat(x['date']) in days:
                seen.add(rid); out.append((x['date'], x.get('h') or '99', by[rid], x))
    return wx, out


VIGP = {'pluie-inondation': 'fortes pluies', 'pluie': 'fortes pluies', 'fortes pluies': 'fortes pluies', 'orages': 'orages', 'vent': 'vents forts',
        'vents forts': 'vents forts', 'vagues-submersion': 'houle', 'houle': 'houle', 'canicule': 'fortes chaleurs', 'fortes chaleurs': 'fortes chaleurs'}
WARN = '<path d="M12 3 2 20h20Z"/><path d="M12 10v4.5M12 17.3v.2"/>'
SHUT = '<circle cx="12" cy="12" r="9"/><path d="M6.5 12h11"/>'


def notes(items):
    """« À savoir avant de partir » (13/12/2026) : alerte cyclonique, vigilance Météo-France et sentiers ONF fermés sur le
    parcours des courses du week-end, tels que rundata.re les donne (conditions.json, weather.json). Rien si rien à signaler."""
    try:
        c = json.loads((ROOT / 'conditions.json').read_text())
    except Exception:
        c = {}
    out, at = [], c.get('at')
    cy = c.get('cyclone')
    if cy and cy.get('niveau'):
        out.append(('r', f"Alerte cyclonique : {cy['niveau']}", cy.get('txt') or 'consignes de la préfecture'))
    vig = {}
    for ds, h, r, x in items:
        v = x.get('vig') or {}
        if v.get('c') in ('jaune', 'orange', 'rouge'):
            ph = ', '.join(dict.fromkeys(VIGP.get(str(q).lower(), str(q).lower()) for q in (v.get('p') or [])[:2]))
            ph = ph if len(ph) <= 34 else ''
            vig.setdefault((v['c'], ph), set()).add(JOURS[D.date.fromisoformat(ds).weekday()])
    for (col, ph), days in vig.items():
        out.append(('y' if col == 'jaune' else ('o' if col == 'orange' else 'r'), f"Vigilance {col}{' ' + ph if ph else ''}",
                    ' et '.join(sorted(days, key=JOURS.index)) + ', Météo-France'))
    for ds, h, r, x in sorted(items, key=lambda t: (t[0], t[1])):
        for t in ((c.get('races') or {}).get(r['id']) or {}).get('sentiers') or []:
            cause = (t.get('cause') or '').strip()
            out.append(('r', r['nom'], f"{t['s']} fermé{' (' + cause[0].lower() + cause[1:] + ')' if cause else ''}{', sur le ' + t['f'] if t.get('f') else ''}"))
    more = max(0, len(out) - 4)
    notes.shut = {rid for rid, v in (c.get('races') or {}).items() if v.get('sentiers')}   # pastilles « Sentier fermé » des cadres
    return out[:4] if not more else out[:3], (more + 1 if more else 0), at


def spread(xs, x0, x1):
    """card centres near their pins, in the same order, without overlap, between x0 and x1"""
    lo, hi, d = x0 + CW / 2, x1 - CW / 2, CW + GAP
    c = [min(max(x, lo), hi) for x in xs]
    for _ in range(50):
        for i in range(1, len(c)):
            if c[i] - c[i - 1] < d:
                m = (c[i] + c[i - 1]) / 2; c[i - 1], c[i] = m - d / 2, m + d / 2
        c = [min(max(x, lo + i * 0), hi) for i, x in enumerate(c)]
        if c and c[0] < lo:
            c = [x + lo - c[0] for x in c]
        if c and c[-1] > hi:
            c = [x - (c[-1] - hi) for x in c]
    return c


def page(friday):
    wx, items = races(friday)
    if not items:
        return None, 0
    M = MAP()
    more = 0
    if len(items) > 7:
        more = len(items) - 6; items = sorted(items, key=lambda t: (t[0], t[1]))[:6]
    # pins on screen (final framing)
    P = []
    for it in items:
        mx, my = P_xy(*it[2]['ll'])
        P.append((W / 2 + (mx - M['W'] / 2) * KF, CY + (my - M['H'] / 2) * KF))
    order = sorted(range(len(items)), key=lambda i: P[i][1])           # north first
    ntop = min(4, max(len(items) - 3, (len(items) + 1) // 2))
    top, bot = sorted(order[:ntop], key=lambda i: P[i][0]), sorted(order[ntop:], key=lambda i: P[i][0])
    slot = {}
    for row, y, (x0, x1) in ((top, TOP_Y, TOP_X), (bot, BOT_Y, BOT_X)):
        for i, cx in zip(row, spread([P[i][0] for i in row], x0, x1)):
            slot[i] = (cx, y)
    # appearance order: by date and hour
    seq = sorted(range(len(items)), key=lambda i: (items[i][0], items[i][1]))
    T0 = 3.0
    BASE = T0 + len(items) * STEP + 5.5
    NT, NMORE, NAT = notes(items)
    DUR = BASE + (4.5 if NT else 0)               # + écran « À savoir avant de partir »
    p = lambda t: f'{t / DUR * 100:.2f}%'
    ks = [kind(x['start']['sym']) for _, _, _, x in items]                 # pictogramme de la pastille : le temps dominant du week-end
    wet, dry = sum(k in ('rain', 'storm') for k in ks), sum(k == 'sun' for k in ks)
    wk = 'meteo-rain' if wet * 2 >= len(ks) else ('meteo-sun' if dry * 2 > len(ks) else 'meteo-part')
    k0 = 1000 / M['W']
    cam = lambda k, sy: f"translate({W / 2 - M['W'] / 2 * k:.1f}px,{sy - M['H'] / 2 * k:.1f}px) scale({k:.4f})"
    dset = sorted({D.date.fromisoformat(i[0]) for i in items})
    title = (f"{JOURS[dset[0].weekday()]} {dset[0].day} {MOIS[dset[0].month - 1]}" if len(dset) == 1
             else f"{JOURS_C[dset[0].weekday()]} {dset[0].day} et {JOURS_C[dset[1].weekday()]} {dset[1].day} {MOIS[dset[1].month - 1]}")
    title = title[0].upper() + title[1:]
    lines, pins, cards, xcss = [], [], [], []
    tf = T0 + len(items) * STEP + .2
    TK = tf + .9; GAPK = min(.7, (BASE - TK - .4) / max(1, len(items)))      # fin : un cadre après l'autre

    def cnt(name, val, t0, dur=.7):
        stops = ' '.join(f'{p(t0 + dur * k / 12)}{{--n:{round(val * (1 - (1 - k / 12) ** 3))}}}' for k in range(13))
        xcss.append(f'.{name}{{animation:{name} {DUR}s linear both}} @keyframes {name}{{0%{{--n:0}} {stops} 100%{{--n:{val}}}}}')
        return f'<span class="cnt {name}"></span>'
    for k, i in enumerate(seq):
        ds, h, r, x = items[i]; t = T0 + k * STEP
        px, py = P[i]; cx, cy = slot[i]
        vg = (x.get('vig') or {}).get('c'); vg = vg if vg in ('jaune', 'orange', 'rouge') else None
        shut = r['id'] in getattr(notes, 'shut', ())
        eh = 25 * max(0, bool(x.get('veille')) + bool(vg) + shut - 1)    # cadre plus haut s'il porte plusieurs pastilles (vers l'île)
        if cy != TOP_Y:
            cy -= eh
        ey = cy + CH + eh if cy == TOP_Y else cy                  # attach to the card edge facing the island
        kd = kind(x['start']['sym']); g = GRAD[kd]; w = x['window']
        tp = TK + k * GAPK
        xcss.append(f'@keyframes hk{k}{{0%,{p(tp)}{{scale:1;translate:0 0}} {p(tp + .18)}{{scale:1.1;translate:0 -10px}} {p(tp + .6)},100%{{scale:1;translate:0 0}}}}'
                    f'@keyframes pr{k}{{0%,{p(tp)}{{opacity:0;transform:scale(.6)}} {p(tp + .06)}{{opacity:.95;transform:scale(1)}} {p(tp + .8)},100%{{opacity:0;transform:scale(3.4)}}}}')
        lines.append(f'<line class="ln anim" style="animation-delay:{t + .15:.2f}s" x1="{px:.0f}" y1="{py:.0f}" x2="{cx:.0f}" y2="{ey:.0f}" pathLength="1"/>')
        pins.append(f'<div class="pin anim" style="left:{px:.0f}px;top:{py:.0f}px;animation-delay:{t:.2f}s;--c:{g[1]}"></div>'
                    f'<div class="pr anim" style="left:{px:.0f}px;top:{py:.0f}px;animation-name:pr{k}"></div>')
        d = D.date.fromisoformat(ds)
        hh = re.sub(r'^0(?=\d)', '', (x.get('h') or '').replace('h00', 'h'))
        temp = (f"{cnt(f't{k}a', w['tmin'], t + .45)}–{cnt(f't{k}b', w['tmax'], t + .45)}°" if w['tmin'] != w['tmax']
                else f"{cnt(f't{k}a', w['tmin'], t + .45)}°")
        txt = WXT.get(x['start']['sym'].replace('andthunder', ''), 'Orages' if kd == 'storm' else '')
        extra = f'<div class="wet">{svg(SMALL["wet"], 16, "#fff", 2)}Terrain glissant</div>' if x.get('veille') else ''
        if vg:                                                        # pastilles reprises sur l'écran « À savoir » (13/12/2026)
            extra += f'<div class="chx v{vg[0]}">{svg(WARN, 15, INK if vg == "jaune" else "#fff", 2.3)}Vigilance {vg}</div>'
        if shut:
            extra += f'<div class="chx vr">{svg(SHUT, 15, "#fff", 2.3)}Sentier fermé</div>'
        cards.append(f'''<div class="card anim" style="left:{cx - CW / 2:.0f}px;top:{cy}px;height:{CH + eh}px;z-index:5;animation-name:cin,hk{k};animation-delay:{t + .35:.2f}s,0s;background:linear-gradient(150deg,{g[0]},{g[1]})">
      <div class="cn s">{esc(r['nom'])}</div>
      <div class="ct">{svg(ICON[kd][0], 36, '#fff', 1.8)}<b>{temp}</b></div>
      <div class="cs"><b>{JOURS_C[d.weekday()].capitalize()} {hh}</b></div><div class="cs cc">{esc(r['commune'])}</div>
      {extra}
      <div class="cw"><span>{svg(SMALL['drop'], 16, '#fff', 2)}{mm(w['rain'])}</span><span>{svg(SMALL['wind'], 16, '#fff', 2)}{w['w']} km/h</span></div></div>''')
    at = D.datetime.fromisoformat(wx['at'])
    ask = ''
    if NT:
        TS = BASE
        xcss.append(f'#ask{{position:absolute;inset:0;z-index:20;background:rgba(8,59,90,.55);backdrop-filter:blur(14px);display:flex;align-items:center;justify-content:center;padding-bottom:{H - safe.Y1 + 70}px;padding-top:{safe.Y0}px;animation-name:askbg}}'
                    f'@keyframes askbg{{0%,{p(TS)}{{opacity:0}} {p(TS + .4)},100%{{opacity:1}}}}'
                    f'#ask .pn{{width:{safe.X1 - safe.X0}px;background:{SURF};color:{INK};border-radius:34px;padding:44px 46px 38px;box-shadow:0 20px 50px rgba(0,0,0,.35);animation-name:askpn}}'
                    f'@keyframes askpn{{0%,{p(TS + .15)}{{opacity:0;transform:translateX(160px) skewX(-6deg);filter:blur(18px)}} {p(TS + .15)}{{animation-timing-function:cubic-bezier(.15,.85,.25,1)}} {p(TS + .75)},100%{{opacity:1;transform:none;filter:blur(0)}}}}'
                    f'#ask h2{{font:800 66px/1 S,sans-serif;margin:0 0 30px}} #ask .it{{display:flex;gap:20px;align-items:flex-start;margin:0 0 26px;font-size:34px;line-height:1.22}}'
                    f'#ask .ic{{flex:none;width:62px;height:62px;border-radius:50%;display:flex;align-items:center;justify-content:center}}'
                    f'#ask .r{{background:#c62828}} #ask .o{{background:#ef7d00}} #ask .y{{background:#ffd400}}'
                    f'#ask small{{display:block;font-size:27px;font-weight:600;color:#55615c;margin-top:4px}} #ask .sr{{font-size:23px;font-weight:600;color:#55615c;line-height:1.3;margin-top:6px}}')
        its = []
        for k, (col, t1, t2) in enumerate(NT):
            ink = INK if col == 'y' else '#fff'
            ico = svg(WARN if col != 'r' or t1.startswith('Alerte') or t1.startswith('Vigilance') else SHUT, 34, ink, 2.3)
            xcss.append(f'.it{k}{{animation-name:it{k}}} @keyframes it{k}{{0%,{p(TS + .7 + k * .25)}{{opacity:0;transform:translateY(24px)}} {p(TS + 1.1 + k * .25)},100%{{opacity:1;transform:none}}}}')
            its.append(f'<div class="it anim it{k}"><div class="ic {col}">{ico}</div><div><b>{esc(t1)}</b><small>{re.sub(r"(\d) (km|m)\b", "\\1\u00a0\\2", esc(t2))}</small></div></div>')
        if NMORE:
            its.append(f'<div class="it"><div><small>+ {NMORE} autres infos sur dossardpei.re</small></div></div>')
        ca = D.datetime.fromisoformat(NAT) if NAT else at
        ask = (f'<div id="ask" class="anim"><div class="pn anim"><h2 class="s">À savoir avant de partir</h2>{"".join(its)}'
               f'<div class="sr">Météo-France et ONF, via rundata.re, {JOURS_C[ca.weekday()]} {ca.day:02d}/{ca.month:02d} à {ca.hour}h. '
               f'Infos officielles : vigilance.meteofrance.fr et onf.fr</div></div></div>')
    allc = ''.join(f'<path vector-effect="non-scaling-stroke" d="{c["d"]}"/>' for c in M['communes'])
    html = f'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:S;font-weight:800;src:url('{F}/SairaCondensed-800.woff2')}}
@font-face{{font-family:I;font-weight:400;src:url('{F}/inter-latin-400-normal.woff2')}}
@font-face{{font-family:I;font-weight:600;src:url('{F}/inter-latin-600-normal.woff2')}}
@font-face{{font-family:I;font-weight:700;src:url('{F}/inter-latin-700-normal.woff2')}}
*{{box-sizing:border-box;margin:0;padding:0}} html,body{{width:{W}px;height:{H}px;overflow:hidden;background:{SEA}}}
body{{font-family:I,sans-serif;color:{INK};position:relative}} .s{{font-family:S,sans-serif}}
.anim{{animation-duration:{DUR}s;animation-fill-mode:both;animation-timing-function:linear}}
#lens{{position:absolute;inset:0;background:{SEA};animation-name:lens}}
@keyframes lens{{0%,{p(1.3)}{{filter:blur(22px) saturate(.8)}} {p(1.3)}{{animation-timing-function:ease-out}} {p(2.4)},100%{{filter:blur(0) saturate(1)}}}}
#world{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px;transform-origin:0 0;animation-name:cam}}
@keyframes cam{{0%{{transform:{cam(k0 * .96, 900)}}} {p(1.4)}{{transform:{cam(k0, 900)};animation-timing-function:cubic-bezier(.6,0,.25,1)}} {p(2.7)},100%{{transform:{cam(KF, CY)}}}}}
#world img{{position:absolute;left:0;top:0;width:{M['W']}px;height:{M['H']}px}} #world svg{{position:absolute;left:0;top:0;overflow:visible}}
#tag{{position:absolute;left:0;right:0;top:0;display:flex;flex-direction:column;align-items:center;transform-origin:50% 0;animation-name:tag}}
#tag .t{{background:{picto.TAG['meteo'][0]};color:{picto.TAG['meteo'][1]};font-weight:800;font-size:92px;letter-spacing:1px;padding:10px 44px 14px;border-radius:22px;box-shadow:0 18px 40px rgba(0,0,0,.35);line-height:1}}
#tag .n{{margin-top:22px;background:{SURF};color:{INK};font-weight:800;font-size:68px;line-height:1;padding:12px 32px 16px;border-radius:22px;box-shadow:0 18px 40px rgba(0,0,0,.3);animation-name:nm}}
@keyframes tag{{0%,{p(.25)}{{transform:translateY(700px) scale(.5);opacity:0}} {p(.25)}{{animation-timing-function:cubic-bezier(.3,1.6,.5,1)}}
  {p(.8)},{p(1.5)}{{transform:translateY(700px) scale(1);opacity:1}} {p(1.5)}{{animation-timing-function:cubic-bezier(.6,0,.2,1)}} {p(2.5)},100%{{transform:translateY({safe.Y0 + 12}px) scale(.6);opacity:1}}}}
{picto.badge_css(p)}
@keyframes nm{{0%,{p(.55)}{{opacity:0;transform:translateY(30px)}} {p(.55)}{{animation-timing-function:cubic-bezier(.2,.9,.3,1)}} {p(1.0)},100%{{opacity:1;transform:none}}}}
#lines{{position:absolute;left:0;top:0}}
.ln{{stroke:#fff;stroke-width:4;stroke-linecap:round;stroke-dasharray:1;filter:drop-shadow(0 2px 3px rgba(0,0,0,.5));animation-name:draw}}
@keyframes draw{{0%{{stroke-dashoffset:1}} {.3 / DUR * 100:.2f}%,100%{{stroke-dashoffset:0}}}}
.pin{{position:absolute;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;background:var(--c);border:6px solid #fff;box-shadow:0 3px 10px rgba(0,0,0,.5);animation-name:pop}}
@keyframes pop{{0%{{opacity:0;transform:scale(.2)}} {.18 / DUR * 100:.2f}%{{opacity:1;transform:scale(1.25)}} {.3 / DUR * 100:.2f}%,100%{{opacity:1;transform:scale(1)}}}}
.card{{position:absolute;width:{CW}px;height:{CH}px;border-radius:20px;border:4px solid #fff;color:#fff;padding:10px 12px;box-shadow:0 14px 30px rgba(0,0,0,.4);display:flex;flex-direction:column;gap:3px;animation-name:cin}}
@keyframes cin{{0%{{opacity:0;transform:translateY(46px) scale(.92);filter:blur(12px)}} {.32 / DUR * 100:.2f}%,100%{{opacity:1;transform:none;filter:blur(0)}}}}
.ct{{display:flex;align-items:center;gap:7px;margin:4px 0 2px}} .ct b{{font:800 40px/1 S,sans-serif;white-space:nowrap}}
.cn{{font-weight:800;font-size:25px;line-height:1;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
.cs{{font-size:17px;font-weight:600;line-height:1.2;opacity:.95;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden}} .cs b{{font-weight:800}} .cs.cc{{-webkit-line-clamp:2}}
.cnd{{font-size:19px;opacity:.9}}
.chx{{display:flex;align-items:center;gap:4px;font-size:15px;font-weight:800;border-radius:8px;padding:1px 7px;align-self:flex-start}} .chx.vj{{background:#ffd400;color:{INK}}} .chx.vo{{background:#ef7d00;color:#fff}} .chx.vr{{background:#c62828;color:#fff}}
.wet{{display:flex;align-items:center;gap:4px;font-size:15px;font-weight:700;background:rgba(0,0,0,.22);border-radius:8px;padding:1px 7px;align-self:flex-start}}
.cw{{margin-top:auto;display:flex;gap:9px;font-size:17px;font-weight:700;white-space:nowrap}} .cw span{{display:flex;align-items:center;gap:3px}}
@property --n{{syntax:'<integer>';inherits:false;initial-value:0}} .cnt{{counter-reset:n var(--n)}} .cnt::after{{content:counter(n)}}
.ct svg .rays{{transform-box:fill-box;transform-origin:center;animation:spin 7s linear infinite}} @keyframes spin{{to{{transform:rotate(360deg)}}}}
.ct svg{{animation:bob 1.8s ease-in-out infinite alternate}} @keyframes bob{{from{{translate:0 -2px}}to{{translate:0 2px}}}}
.pr{{position:absolute;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;border:5px solid #fff}}
{''.join(xcss)}
#foot{{z-index:30;position:absolute;left:{safe.X0}px;right:{W - safe.X1}px;top:{safe.Y1 - 66}px;height:62px;display:flex;align-items:center;justify-content:center;gap:22px;animation-name:foot}}
@keyframes foot{{0%,{p(tf)}{{opacity:0;transform:translateY(20px)}} {p(tf + .5)},100%{{opacity:1;transform:none}}}}
#foot .b{{flex:none;display:flex;align-items:center;gap:10px;background:#fff;border:4px solid {INK};border-radius:999px;padding:4px 20px 4px 8px}}
#foot .b img{{width:46px;display:block}} #foot .b div{{font:800 28px/1 S,sans-serif}} #foot .b small{{display:block;font:700 16px I,sans-serif;color:{TEAL};margin-top:1px}}
#foot .src{{font-size:19px;font-weight:600;color:#fff;opacity:.9;line-height:1.2}}
</style></head><body>
<div id="lens" class="anim"><div id="world" class="anim"><img src="{OCEAN}"><img src="{island()}">
 <svg width="{M['W']}" height="{M['H']}" viewBox="0 0 {M['W']} {M['H']}"><g fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="1.5">{allc}</g></svg></div></div>
<svg id="lines" width="{W}" height="{H}">{''.join(lines)}</svg>
{''.join(pins)}{''.join(cards)}
{ask}
<div id="tag" class="anim">{picto.badge(wk)}<div class="s t">Météo des courses</div><div class="s n anim">{esc(title)}</div></div>
<div id="foot" class="anim"><div class="b"><img src="{LOGO}"><div>Dossard Péi<small>dossardpei.re</small></div></div>
 <div class="src">{f"+ {more} autres courses sur dossardpei.re<br>" if more else ""}Prévisions {SRC} du {at.day:02d}/{at.month:02d} à {at.hour}h</div></div>
</body></html>'''
    page.n = len(items) + more
    page.ev = [(.25, 'pop', 520), (.6, 'pop', 700), (1.45, 'whoosh', 1.4)] + [e for k in range(len(items)) for e in ((T0 + k * STEP, 'pop', 620, .1, .4), (T0 + k * STEP + .15, 'tick', 1400, .05, .15), (T0 + k * STEP + .35, 'pop', 900, .1, .3))] + [(tf, 'chime')] + \
              [(T0 + k * STEP + .45 + j * .07, 'tick', 1700, .02, .07) for k in range(len(items)) for j in range(6)] + \
              [(TK + k * GAPK, 'pop', 640 + 50 * k, .07, .2) for k in range(len(items))] + \
              ([(BASE + .15, 'whoosh', 1.2)] + [(BASE + .8 + k * .25, 'pop', 700, .08, .25) for k in range(len(NT))] if NT else [])
    return html, DUR


if __name__ == '__main__':
    fri = D.date.fromisoformat(sys.argv[1])
    html, dur = page(fri)
    if not html:
        print('rien : aucune course avec météo samedi / dimanche'); sys.exit(0)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / '_meteo.html'; f.write_text(html)
    mp4 = OUT / f'story-meteo-{fri}.mp4'; tmp = OUT / '_meteo.mp4'
    cover = OUT / f'story-meteo-{fri}-couverture.jpg'
    rec.record(f, tmp, dur, stills=[(1.2, cover)])
    wav = OUT / '_meteo.wav'; sfx.track(page.ev, dur, wav); sfx.mux(tmp, wav); wav.unlink()
    tmp.replace(mp4); f.unlink()
    wx_at = json.loads((ROOT / 'weather.json').read_text())['at']
    print(f'ok {page.n} course(s) · météo du {wx_at}\n{mp4}\n{cover}')
