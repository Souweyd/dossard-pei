"""Dossard Péi – generator of the weekly social-media kits (Instagram/Facebook 4:5 + TikTok 9:16).

Planning: Monday = week-end races, Wednesday = theme, Friday = region, 1st of the month = the month.
Usage (from the repository root):
  python social/gen.py semaine 2026-10-26      # Monday's date -> Monday, Tuesday, Thursday, Friday (+ the 1st of the month if it falls in that week)
  python social/gen.py lundi 2026-10-26        # one post: lundi | mardi | jeudi | vendredi | mois
Output: social/out/<date>-<kind>/{instagram,tiktok}/*.jpg, reel .mp4 for Friday, legende-*.txt
"""
import sys, asyncio, pathlib, datetime as D, json, shutil, math
from core import *
from core import _norm, _same
import capture
import charte as CH

OUT = SOC / 'out'
TMP = SOC / 'out' / '_tmp'

# ------------------------------------------------------------------ themes (Tuesday) – rotate weekly
def _has(r, f): return any(f(e) for e in r.get('epreuves', []))

THEMES = [
    dict(id='premiere', ep=lambda e: e.get('km') and e['km'] < 15 and (e.get('dp') or 0) < 500 and e.get('type') in ('route', 'trail', 'cross'), emo='🎽', title='Ta première<br>course', short='Ta première course',
         sub='Moins de 15 km, moins de 500 m de D+ : idéal pour se lancer.',
         pred=lambda r: _has(r, lambda e: e.get('km') and e['km'] < 15 and (e.get('dp') or 0) < 500 and e.get('type') in ('route', 'trail', 'cross')),
         filt={'f-dist': 'court', 'f-dp': 'dp1'}, cta='Tague quelqu\'un qui devrait se lancer 👇', flab='Distance « < 15 km » et Dénivelé « < 500 m »', tag='#premierecourse'),
    dict(id='relais', ep=lambda e: e.get('type') == 'relais', emo='🤝', title='À faire<br>en équipe', short='Les relais',
         sub='Relais entre potes, collègues ou en famille.', pred=lambda r: 'relais' in r['_types'], cta='Tague ton équipe de relais 👇',
         filt={'f-disc': 'relais'}, flab='Discipline « Relais »', tag='#relais', duo=True),
    dict(id='gros-dp', ep=lambda e: (e.get('dp') or 0) >= 1500 and e.get('type') in ('trail', 'marche'), emo='⛰️', title='Les gros<br>dénivelés', short='Les gros D+',
         sub='Plus de 1 500 m de D+ : pour les grimpeurs.', pred=lambda r: _has(r, lambda e: (e.get('dp') or 0) >= 1500 and e.get('type') in ('trail', 'marche')), cta='Tu es plutôt montée ou descente ? 👇',
         filt={'f-dp': 'dp3'}, flab='Dénivelé « 1 500 – 3 000 m »', tag='#trailrunning'),
    dict(id='marmailles', ep=lambda e: e.get('type') == 'jeunes', emo='🧒', title='Avec les<br>marmailles', short='Les courses jeunes',
         sub='Des courses pour les enfants, le même jour que les grands.', pred=lambda r: 'jeunes' in r['_types'], cta='Tague les parents de futurs champions 👇',
         filt={'f-disc': 'jeunes'}, flab='Discipline « Jeunes »', tag='#marmailles'),
    dict(id='route', ep=lambda e: e.get('type') == 'route', emo='🏃', title='Sur la<br>route', short='Les courses sur route',
         sub='10 km, semi, foulées : pour aller vite.', pred=lambda r: 'route' in r['_types'], cta='Ton record sur 10 km ? Dis-le en commentaire 👇',
         filt={'f-disc': 'route'}, flab='Discipline « Route »', tag='#running'),
    dict(id='rando', ep=lambda e: e.get('type') == 'marche', emo='🥾', title='Rando<br>et marche', short='Rando et marche',
         sub='Pas besoin de courir pour prendre un dossard.', pred=lambda r: 'marche' in r['_types'], cta='Tague ton binôme de rando 👇',
         filt={'f-disc': 'marche'}, flab='Discipline « Rando / marche »', tag='#randonnee'),
    dict(id='longues', ep=lambda e: (e.get('km') or 0) > 30 and e.get('type') in ('trail', 'route', 'marche'), emo='🔥', title='Les longues<br>distances', short='Les longues distances',
         sub='Plus de 30 km.', pred=lambda r: _has(r, lambda e: (e.get('km') or 0) > 30 and e.get('type') in ('trail', 'route', 'marche')), cta='Ta plus longue course, c\'était combien ? 👇',
         filt={'f-dist': 'long'}, flab='Distance « > 30 km »', tag='#ultratrail'),
    dict(id='multisport', ep=lambda e: e.get('type') == 'multisport', emo='🏊', title='Triathlon,<br>swimrun…', short='Le multisport',
         sub='Nager, pédaler, courir : les épreuves multisport.', pred=lambda r: 'multisport' in r['_types'], cta='Nage, vélo ou course : ton point fort ? 👇',
         filt={'f-disc': 'multisport'}, flab='Discipline « Multisport »', tag='#triathlon',
         off=True),     # retiré des posts le 24/11/2026 (demande du propriétaire) ; gardé dans la liste pour ne pas décaler la rotation
]

for _t in THEMES:          # l'événement entre dans le thème s'il a au moins une course du thème (même règle qu'avant)
    _t['pred'] = (lambda f: lambda r: _has(r, f))(_t['ep'])


THEME_ANCHOR = D.date(2026, 12, 16)
# Mercredis sans thème automatique (un autre post est préparé à part) : aucun post thème ce jour-là, et la rotation
# reprend la semaine suivante là où elle en était.
THEME_OFF = {D.date(2026, 12, 30): 'remplacé par le post « Les grands rendez-vous 2027 » (décision du 13/12/2026)'}    # premier mercredi de la rotation « après le dernier thème » (13/12/2026)


def pick_theme(ref, races):
    """Thème du mercredi → (thème, événements) ou (None, None). Utilisé aussi par reel_post.py et reel_theme.py.
    Depuis le 13/12/2026, la rotation reprend APRÈS le dernier thème publié : avant, un thème sauté (moins de 3 courses)
    faisait ressortir le même remplaçant plusieurs semaines de suite. Les tâches ne gardent aucune trace d'une semaine
    à l'autre : on rejoue donc chaque mercredi depuis THEME_ANCHOR (règle d'origine week_index pour celui-là), chaque
    semaine partant du thème qui suit celui de la semaine d'avant. Limite : data.json ne garde pas les courses passées,
    le rejeu des semaines passées se fait avec les courses restantes (même résultat sauf cas limite à 3 courses)."""
    days = [ref] if ref <= THEME_ANCHOR else \
        [THEME_ANCHOR + D.timedelta(days=7 * i) for i in range((ref - THEME_ANCHOR).days // 7 + 1)]
    if days[-1] != ref:
        days.append(ref)
    last = found = None
    for day in days:
        if day in THEME_OFF:
            found = None; continue
        horizon = upcoming(races, day, day + D.timedelta(days=70))
        k0 = (THEMES.index(last) + 1) if last else week_index(day) % len(THEMES)
        found = None
        for k in range(len(THEMES)):
            t = THEMES[(k0 + k) % len(THEMES)]
            if t.get('off'):
                continue
            s = [r for r in horizon if t['pred'](r)]
            if len(s) >= 3:
                found = (t, s); break
        if found:
            last = found[0]
    return found or (None, None)


def courses(sel, th, per=3, maxn=15):
    """Posts thème (demande du 02/12/2026) : une entrée par COURSE du thème, pas par événement. Chaque entrée est une copie de la fiche
    réduite à cette épreuve : nom de la course, _ev = nom de l'événement, ses km / D+ / heure / jour / commune / statut d'inscription.
    Au plus `per` courses par événement et `maxn` en tout, dans l'ordre des dates. _spark = False si le profil du site (celui du
    plus long parcours de l'événement) ne correspond pas à cette course."""
    out = []
    for r in sel:
        for e in [e for e in r.get('epreuves', []) if th['ep'](e)][:per]:
            x = dict(r); x['_ev'] = r['nom']; x['nom'] = e.get('nom') or r['nom']; x['_main'] = e; x['epreuves'] = [e]
            x['_type'] = e.get('type') or r['_type']; x['_types'] = {x['_type']}
            if e.get('date'): x['_d'] = D.date.fromisoformat(e['date'][:10])
            for f in ('commune', 'lieu', 'll'):
                if e.get(f): x[f] = e[f]
            x['_h'] = e.get('h') or r.get('_h')
            for f in ('complet', 'clos', 'limite', 'avenir', 'ouverture'):
                if f in e: x[f] = e[f]
            m = r.get('_main') or {}
            x['_spark'] = bool(e.get('km') and m.get('km') and abs(e['km'] - m['km']) < .5)
            out.append(x)
    return sorted(out, key=lambda x: (x['_d'], x['_h'] or '99', x['_ev'], -(x['_main'].get('km') or 0)))[:maxn]


TAGS = ['#trail', '#run', '#iledelareunion', '#reunionisland']      # the owner's 4 hashtags, same on every network


# ------------------------------------------------------------------ shared slide parts
def row(r, ref, num=None, f=1.0):
    """One race line; f scales it down for long lists."""
    col = TYPE_COL.get(r['_type'], C['muted'])
    code, lab = status(r, ref)
    badge = ''
    if code == 'complet':
        badge = f'<span class="saira" style="font-weight:800;font-size:{22 * f:.0f}px;color:#fff;background:{C["red"]};border-radius:7px;padding:1px 9px;margin-left:10px">COMPLET</span>'
    elif code == 'clot':
        badge = f'<span style="font-weight:700;font-size:{20 * f:.0f}px;color:#fff;background:{C["hot"]};border-radius:7px;padding:2px 9px;margin-left:10px">{lab}</span>'
    numb = (f'<span class="saira" style="flex:none;width:{56 * f:.0f}px;height:{56 * f:.0f}px;border-radius:50%;background:{C["red"] if code == "complet" else col};color:#fff;display:grid;place-items:center;font-weight:800;font-size:{34 * f:.0f}px">{num}</span>'
            if num is not None else '')
    dt = r['_d']
    dl = dist_label(r)
    return f'''<div style="display:flex;gap:{16 * f:.0f}px;align-items:center;background:#fff;border-radius:{18 * f:.0f}px;padding:{12 * f:.0f}px {16 * f:.0f}px;border-left:{8 * f:.0f}px solid {col};min-width:0">
      {numb}<div style="flex:none;width:{80 * f:.0f}px;text-align:center;line-height:1">
        <div style="font-size:{20 * f:.0f}px;font-weight:700;color:{C['muted']};text-transform:uppercase">{JOURS_C[dt.weekday()]}</div>
        <div class="saira" style="font-size:{44 * f:.0f}px;font-weight:800">{dt.day}</div>
        <div style="font-size:{18 * f:.0f}px;font-weight:600;color:{C['muted']}">{MOIS_C[dt.month - 1]}</div></div>
      <div style="min-width:0;flex:1"><div class="saira" style="font-weight:700;font-size:{36 * f:.0f}px;line-height:1.02;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{esc(r['nom'])}</div>
        <div style="font-size:{24 * f:.0f}px;font-weight:600;color:{C['muted']};margin-top:{6 * f:.0f}px;display:flex;align-items:center;white-space:nowrap"><span style="min-width:0;overflow:hidden;text-overflow:ellipsis">{esc(r['commune'])}{' · ' + esc(dl) if dl else ''}</span><span style="flex:none;display:inline-flex">{badge}</span></div></div></div>'''


ROW_H = 118


def row_small(r, ref, num=None, h=64):
    """Two-column line: date pill + name + commune, sized to the available height h."""
    col = TYPE_COL.get(r['_type'], C['muted'])
    code, lab = status(r, ref)
    dt = r['_d']
    k = h / 64
    badge = (f'<span class="saira" style="font-weight:800;font-size:{15 * k:.0f}px;color:#fff;background:{C["red"]};border-radius:5px;padding:0 6px;margin-left:6px">COMPLET</span>' if code == 'complet'
             else (f'<span style="font-weight:700;font-size:{14 * k:.0f}px;color:#fff;background:{C["hot"]};border-radius:5px;padding:1px 6px;margin-left:6px">{lab.replace("Clôture ", "Clôt. ")}</span>' if code == 'clot' else ''))
    nb = f'<b style="color:{col}">{num}.</b> ' if num is not None else ''
    return f'''<div style="height:{h:.0f}px;display:flex;gap:{10 * k:.0f}px;align-items:center;background:#fff;border-radius:{12 * k:.0f}px;padding:0 {10 * k:.0f}px;border-left:{6 * k:.0f}px solid {col};min-width:0">
      <div style="flex:none;width:{50 * k:.0f}px;text-align:center;line-height:1"><div style="font-size:{13 * k:.0f}px;font-weight:700;color:{C['muted']};text-transform:uppercase">{JOURS_C[dt.weekday()]}</div>
        <div class="saira" style="font-size:{30 * k:.0f}px;font-weight:800">{dt.day}</div></div>
      <div style="min-width:0;flex:1"><div class="saira" style="font-weight:700;font-size:{25 * k:.0f}px;line-height:1.05;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{nb}{esc(r['nom'])}</div>
        <div style="font-size:{17 * k:.0f}px;font-weight:600;color:{C['muted']};white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{esc(r['commune'])}{badge}</div></div></div>'''


def list_page(i, n, P, kicker, title, races, ref, numbers=False):
    """ALL the races on one slide: full rows, smaller rows, or two columns of small rows."""
    top = P['T'] + 300
    avail = P['H'] - P['B'] - top
    nr = len(races)
    cols = 1
    f = min(1.3, (avail / max(1, nr) - 12) / ROW_H)
    if f < .62:                                    # too small in one column: two columns
        cols = 2
        f = min(.78, (avail / math.ceil(nr / 2) - 10) / ROW_H)
    gap = max(6, int(14 * f))
    if cols == 2:
        half = math.ceil(nr / 2)
        h = min(84, (avail - 8 * (half - 1)) / half)
        gap = 8
        rows = ''.join(row_small(r, ref, (k + 1) if numbers else None, h) for k, r in enumerate(races))
    else:
        rows = ''.join(row(r, ref, (k + 1) if numbers else None, f) for k, r in enumerate(races))
    grid = (f'display:grid;grid-template-columns:1fr 1fr;grid-auto-flow:column;grid-template-rows:repeat({math.ceil(nr / 2)},auto);gap:{gap}px 14px'
            if cols == 2 else f'display:flex;flex-direction:column;gap:{gap}px')
    return page(f'''
    {head(i, n, P)}
    <div style="position:absolute;left:64px;right:64px;top:{P['T'] + 112}px">
      <div class="saira" style="font-weight:700;font-size:40px;color:{C['hot']}">{kicker}</div>
      <div class="saira" style="font-weight:800;font-size:76px;line-height:1;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{title}</div></div>
    <div style="position:absolute;left:{64 if cols == 1 else 48}px;right:{P['R'] if cols == 1 else max(48, P['R'])}px;top:{top}px;{grid}">{rows}</div>''', P)


def swipe(P, txt):
    return (f'''<div style="position:absolute;right:{P['R']}px;bottom:{P['B']}px;display:flex;align-items:center;gap:14px;background:{C['fg']};color:#fff;border-radius:40px;padding:14px 18px 14px 30px">
      <span class="saira" style="font-weight:700;font-size:40px">{txt}</span>
      <span style="width:58px;height:58px;border-radius:50%;background:{C['hot']};display:grid;place-items:center">
      <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span></div>''')


def how(i, n, P, feature, title, steps, shot):
    """'Sur le site' slide. shot(maxw, maxh) -> (html, w, h) or None."""
    st = ''.join(f'''<div style="display:flex;gap:16px;align-items:center;font-size:32px;font-weight:600;line-height:1.2">
        <span class="saira" style="flex:none;width:48px;height:48px;border-radius:50%;background:{C['hot']};color:#fff;display:grid;place-items:center;font-weight:800;font-size:30px">{k}</span>
        <span>{s}</span></div>''' for k, s in enumerate(steps, 1))
    top = P['T'] + 400 + 70 * len(steps)
    maxw, maxh = P['W'] - 64 - P['R'], P['H'] - P['B'] - top
    res = shot(maxw, maxh) if shot else None
    vis = ''
    if res:
        h_, w_, hh = res
        x = 64 + (maxw - w_) // 2
        vis = f'<div style="position:absolute;left:{x}px;top:{top}px">{h_}</div>'
    return page(f'''
    {head(i, n, P)}
    <div style="position:absolute;left:64px;right:64px;top:{P['T'] + 112}px">
      <div class="saira" style="font-weight:700;font-size:40px;color:{C['hot']}">SUR LE SITE · {feature}</div>
      <div class="saira" style="font-weight:800;font-size:84px;line-height:.92;margin-top:4px">{title}</div></div>
    <div style="position:absolute;left:64px;right:{P['R']}px;top:{P['T'] + 370}px;display:flex;flex-direction:column;gap:20px">{st}</div>
    {vis}''', P)


def fit_crop(path, box, maxw, maxh, extra_fn=None):
    x0, y0, x1, y1 = box
    w = min(maxw, int(maxh * (x1 - x0) / (y1 - y0)))
    _, _, sc = crop_img(path, x0, y0, x1, y1, w)
    extra = extra_fn(sc) if extra_fn else ''
    h_, hh, _ = crop_img(path, x0, y0, x1, y1, w, extra=extra)
    return h_, w, hh


MASK = '-webkit-mask-image:radial-gradient(closest-side,#000 72%,transparent 100%);mask-image:radial-gradient(closest-side,#000 72%,transparent 100%)'


def region_vb(communes, races):
    import re as _re
    xs, ys = [], []
    for c in MAP()['communes']:
        if _same(c['nom'], communes):
            nums = [float(v) for v in _re.findall(r'-?\d+\.?\d*', c['d'])]
            xs += nums[0::2]; ys += nums[1::2]
    for r in races:
        x, y = P_xy(*r['ll']); xs.append(x); ys.append(y)
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0
    side = max(w, h * 1.05) * 1.18
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return (cx - side / 2, cy - side * .5, side, side)


def hfmt(h):
    h = h.replace('h00', 'h')
    return h[1:] if h.startswith('0') else h


def dnum(x):
    return f"{x.day}{'ER' if x.day == 1 else ''}"


# ------------------------------------------------------------------ MONDAY : the coming week-end
def race_slide(i, n, P, r, ref):
    pth = poster_path(r) or art_path(r)
    poster = pth.as_uri()
    code, lab = status(r, ref)
    col = TYPE_COL.get(r['_type'], C['muted'])
    top_poster = P['T'] + 140
    hp = P['H'] - P['B'] - 140 - P['T'] - 390
    sash = ''
    if code == 'complet':
        sash = f'''<div style="position:absolute;top:0;right:0;width:330px;height:330px;overflow:hidden;border-top-right-radius:24px">
          <div class="saira" style="position:absolute;top:78px;right:-96px;width:460px;transform:rotate(45deg);background:{C['red']};color:#fff;
          text-align:center;font-weight:800;font-size:60px;letter-spacing:4px;line-height:1;padding:16px 0;box-shadow:0 8px 24px rgba(0,0,0,.35);
          border-top:4px solid rgba(255,255,255,.85);border-bottom:4px solid rgba(255,255,255,.85)">COMPLET</div></div>'''
    if code == 'complet':
        st = f'<span class="saira" style="font-weight:800;font-size:30px;letter-spacing:1.5px;color:#fff;background:{C["red"]};border-radius:10px;padding:4px 14px">COMPLET</span>'
    elif code == 'clot':
        st = f'<span style="font-weight:700;font-size:28px;color:#fff;background:{C["hot"]};border-radius:10px;padding:6px 14px">⏳ {lab}</span>'
    elif code in ('clos', 'bientot'):
        st = f'<span style="font-weight:700;font-size:26px;color:{C["muted"]};background:#e1e6e2;border-radius:10px;padding:6px 14px">{lab}</span>'
    else:
        st = f'<span style="font-weight:700;font-size:26px;color:{C["accent"]};background:{C["soft"]};border-radius:10px;padding:6px 14px">{lab or "Inscriptions ouvertes"}</span>'
    mini = island_svg(170, [dict(ll=r['ll'], color=C['red'] if code == 'complet' else col, r=80)])
    nm = r['nom']; ns = 74 if len(nm) < 26 else (62 if len(nm) < 36 else 52)
    dt = r['_d']
    when = f"{JOURS[dt.weekday()].upper()} {dt.day} {MOIS_C[dt.month - 1].upper().rstrip('.')}"
    right = '' if P['R'] > 64 else ('Viens encourager les coureurs !' if code in ('complet', 'clos') else 'Infos sur le site')
    other = [e for e in r.get('epreuves', []) if e is not r['_main'] and e.get('type')]
    extra = ''
    if other:
        kinds = sorted({TYPE_LAB.get(e['type'], '') for e in other} - {''})
        if kinds:
            extra = f'<div style="font-size:30px;font-weight:500;color:{C["muted"]};margin-top:6px">Aussi : {", ".join(k.lower() for k in kinds)}</div>'
    body = f'''
    <div style="position:absolute;inset:-60px;background:url('{poster}') center/cover;filter:blur(46px) saturate(1.1)"></div>
    <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(238,242,238,.62) 0%,rgba(238,242,238,.80) 45%,{C['bg']} 64%)"></div>
    <div style="position:absolute;left:64px;top:{P['T'] - 4}px;right:64px;display:flex;justify-content:space-between;align-items:flex-start">
      <div><div class="saira" style="font-weight:800;font-size:58px;line-height:1;color:{C['hot']}">{when}</div>
        <div class="saira" style="font-weight:700;font-size:40px;line-height:1.1;margin-top:4px">{'Départ ' + hfmt(r['_h']) if r['_h'] else esc(r['commune'])}</div></div>
      <div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px"><span class="count">{i}/{n}</span><div style="margin-top:-6px;margin-right:-14px">{mini}</div></div></div>
    <div style="position:absolute;left:0;right:0;top:{top_poster}px;height:{hp}px;display:flex;justify-content:center">
      <div style="position:relative;height:{hp}px"><img src="{poster}" style="height:{hp}px;max-width:900px;object-fit:contain;display:block;border-radius:24px;box-shadow:0 24px 60px rgba(29,37,35,.32)">{sash}</div></div>
    <div style="position:absolute;left:64px;right:{P['R']}px;top:{top_poster + hp + 30}px">
      <div style="display:flex;gap:12px;align-items:center;margin-bottom:12px;flex-wrap:wrap">
        <span class="chip" style="background:{col}">{TYPE_LAB.get(r['_type'], 'Course')}</span>{st}</div>
      <div class="saira" style="font-weight:800;font-size:{ns}px;line-height:.98">{esc(nm)}</div>
      <div style="display:flex;align-items:center;gap:10px;font-size:34px;font-weight:600;margin-top:12px;flex-wrap:wrap">
        <svg width="30" height="30" viewBox="0 0 24 24" fill="{C['hot']}"><path d="M12 2a7 7 0 0 0-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z"/></svg>
        {esc(r['commune'])}{f'<span style="color:{C["line"]}">|</span><span>{esc(dist_label(r))}</span>' if dist_label(r) else ''}</div>{extra}</div>
    <div style="position:absolute;left:64px;right:64px;bottom:{P['B'] - 8}px;display:flex;align-items:center;justify-content:space-between">
      <div class="brand">{LOGO}<div><b>Dossard Péi</b><div style="font-weight:700;color:{C['accent']};font-size:28px">dossardpei.re</div></div></div>
      <div style="text-align:right;font-weight:600;font-size:26px;color:{C['muted']}">{right}</div></div>'''
    return page(body, P)


def cover_map(i, n, P, kicker, big, sub, races, ref, highlight=None, relief=False, swipe_txt=None):
    vb = region_vb(highlight, races) if highlight else None
    pins = [dict(ll=r['ll'], color=C['red'] if status(r, ref)[0] == 'complet' else TYPE_COL.get(r['_type'], C['muted']), n=k, r=40)
            for k, r in enumerate(races, 1)]
    ytop = P['T'] + 470
    ybot = P['H'] - P['B'] - 100
    ratio = (vb[3] / vb[2]) if vb else (MAP()['H'] + 40) / (MAP()['W'] + 80)
    mapw = int(min(P['W'] - 40, (ybot - ytop) / ratio))
    x = (P['W'] - mapw) // 2
    body = f'''
    {scene(P, .42)}
    {head(i, n, P)}
    <div style="position:absolute;left:64px;right:64px;top:{P['T'] + 110}px">
      <div class="saira" style="font-weight:700;font-size:40px;color:{C['hot']}">{kicker}</div>
      <div class="saira" style="font-weight:800;font-size:{150 if len(big) < 14 else 112}px;line-height:.86;letter-spacing:-.045em">{big}</div>
      <div style="font-size:36px;font-weight:600;color:{C['muted']};margin-top:12px">{sub}</div></div>
    <div style="position:absolute;left:{x}px;top:{ytop}px;{MASK if vb else ''}">{island_svg(mapw, pins, highlight=highlight, relief=relief, contours=not relief, vb=vb)}</div>
    {swipe(P, swipe_txt or f"Les {len(races)} courses")}'''
    return page(body, P)


def _and(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' et ' + xs[-1]


def communes_txt(rs, k=4):
    """« : Salazie, Saint-André et Saint-Benoît » ; au-delà de k communes : « , dans 7 communes »"""
    cs = list(dict.fromkeys(r['commune'] for r in rs))
    return f" : {_and(cs)}" if len(cs) <= k else f", dans {len(cs)} communes"


DISC = {'trail': ('trail', 'trails'), 'route': ('sur route', 'sur route'), 'marche': ('rando', 'randos'), 'relais': ('relais', 'relais'),
        'cross': ('cross', 'cross'), 'jeunes': ('course jeunes', 'courses jeunes'), 'multisport': ('multisport', 'multisport'), 'autre': ('autre', 'autres')}


def disc_txt(rs):
    """« 11 trails, 5 sur route, 2 relais et 1 jeunes »"""
    from collections import Counter
    c = Counter(r['_type'] for r in rs)
    return _and(f"{v} {DISC.get(t, (t, t))[v > 1]}" for t, v in c.most_common())


def build_lundi(ref, data, races):
    """Nouveau modèle (15/11/2026) : voir post_lundi.py."""
    import post_lundi
    return post_lundi.build(ref, data, races)


def build_lundi_ancien(ref, data, races):
    """Ce week-end (charte : ambiance matin) : couverture île + liste + 4 courses au plus (ouvertes d'abord) + fin."""
    sat = ref + D.timedelta(days=5)
    days = [ref + D.timedelta(days=k) for k in (4, 5, 6)]
    rs = upcoming(races, days[0], days[-1])
    rs = [r for r in rs if r['_d'] != days[0] or (r['_h'] and int(r['_h'][:2]) >= 16)]   # Friday only if evening
    if not rs:
        return None
    first = min(r['_d'] for r in rs)
    lab = f"{CH.dlabel(first)} – {CH.dlabel(days[-1])}".upper().replace('.', '') if first != days[-1] else CH.dlabel(first).upper().replace('.', '')
    shown = sorted(rs, key=lambda r: (status(r, ref)[0] == 'complet', r['_d'], r['_h'] or '99'))[:4]
    shown = sorted(shown, key=lambda r: (r['_d'], r['_h'] or '99'))
    pages = {}
    for fmt, P in CH.LAYOUT.items():
        nl = CH.n_list_pages(P, rs)
        n = 1 + nl + len(shown) + 1
        sl = [CH.cover_island(P, 1, n, 'matin', lab, 'Ce week-end', f"{len(rs)} course{'s' if len(rs) > 1 else ''} à La Réunion", rs, ref)]
        sl += CH.list_pages(P, 2, n, 'Le programme du week-end', f"{len(rs)} course{'s' if len(rs) > 1 else ''}", rs, ref, numbers=True)
        sl += [CH.race_slide(P, len(sl) + 1 + k, n, r, ref) for k, r in enumerate(shown)]
        sl.append(CH.fin(P, 'matin'))
        pages[fmt] = sl
    clot = [r for r in rs if status(r, ref)[0] == 'clot']
    lines = [f"Ce week-end, {len(rs)} course{'s' if len(rs) > 1 else ''} à La Réunion 🏃⛰️", '']
    for dd in sorted({r['_d'] for r in rs}):
        lines.append(f"📅 {JOURS_C[dd.weekday()].capitalize()} {dd.day} : " + ' · '.join(f"{r['nom']} ({r['commune']})" for r in rs if r['_d'] == dd))
    if clot:
        lines += ['', '⏳ Dernières inscriptions : ' + ' · '.join(f"{r['nom']} ({status(r, ref)[1].replace('Clôture ', '').lower()})" for r in clot)]
    lines += ['', 'Infos et inscriptions 👉 dossardpei.re (lien en bio)']
    return pages, lines, TAGS


# ------------------------------------------------------------------ WEDNESDAY : a theme (filters)
def stxt(r, ref):
    """registration state written after a race in the captions (same as the visuals), so nobody reads a list
    of races as « places left » when a race is full or closed"""
    code, lab = status(r, ref)
    if code == 'complet':
        full = r.get('complet') or any(e.get('complet') for e in r.get('epreuves', []))
        return ' · complet' if full else ' · inscriptions closes'
    return ' · ' + (lab[0].lower() + lab[1:] if lab else 'inscriptions ouvertes')


def build_mardi(ref, data, races):
    """Thème (charte : ambiance couchant) : couverture + liste + capture des filtres + fin."""
    th, sel = pick_theme(ref, races)
    if not th:
        return None
    sel = sel[:30]
    cs = courses(sel, th)          # une carte par course du thème (02/12/2026)
    shot_p, info = capture.run(capture.filters(TMP / 'filters.png', th['filt']))
    pages = {}
    import post_lundi as PL
    for fmt, P in CH.LAYOUT.items():
        if PL.V2:   # same style as the Monday post (proposition of 15/11): sunset mood in the title
            st = PL.by_type(cs)       # grouped by discipline, as on Monday
            n = 1 + PL.n_list_v2(P, st) + (1 if shot_p else 0) + 1
            sl = [PL.cover_theme_v2(P, n, th, cs if th['id'] in PL.HEROES else sel, ref)]   # accroche + Sam / Ana (validée le 16/11/2026) ; carte de l'île : un point par événement
            sl += PL.list_v2(P, 2, n, th['short'], st, ref, kind='theme')
            if shot_p:
                def shot(mw, mh, info=info):
                    b = info['box']
                    taps = [(2, *info['taps'][0]), (3, *info['taps'][1])] if len(info.get('taps') or []) == 2 else []   # où toucher (24/11/2026)
                    return fit_crop(shot_p, [b[0], b[1], b[2], b[3]], mw, mh, extra_fn=PL.rings(taps, b[0], b[1]) if taps else None)
                sl.append(PL.how_v2(P, len(sl) + 1, n, 'Filtres', 'Trouve-les en 2 secondes', ['Touche <b>Filtres</b>', th['flab'], 'Touche <b>Voir les courses</b>'], shot, kind='theme'))
            sl.append(PL.fin_sea(P, n, ref, duo=th.get('duo', False)))   # team themes: Sam and Ana together
            pages[fmt] = sl
            continue
        nl = CH.n_list_pages(P, sel)
        n = 1 + nl + (1 if shot_p else 0) + 1
        sl = [CH.cover_theme(P, 1, n, th, sel, ref)]
        sl += CH.list_pages(P, 2, n, 'Ces 10 prochaines semaines', th['short'], sel, ref)
        if shot_p:
            def shot(mw, mh, info=info):
                b = info['box']
                return fit_crop(shot_p, [b[0], b[1], b[2], b[3]], mw, mh)
            sl.append(CH.how_slide(P, len(sl) + 1, n, 'Filtres', 'Trouve-les en 2 secondes',
                                   ['Touche <b>Filtres</b>', th['flab'], 'Touche <b>Voir les courses</b>'], shot))
        sl.append(CH.fin(P, 'couchant'))
        pages[fmt] = sl
    # légende courte, sans détail des courses (24/11/2026) : tout est dans le post
    lines = [f"{th['emo']} {th['short']} : {len(cs)} courses à venir.", '',
             'Toutes les infos 👉 dossardpei.re (lien en bio)']
    return pages, lines, TAGS


# ------------------------------------------------------------------ FRIDAY : a region (map)
def build_jeudi(ref, data, races):
    """Région (charte : ambiance lagon) : couverture carte de la région + liste + capture de la carte + fin."""
    k0 = week_index(ref) % len(REGION_ORDER)
    for weeks in (6, 10):
        for k in range(len(REGION_ORDER)):
            reg = REGION_ORDER[(k0 + k) % len(REGION_ORDER)]
            name, communes = REGIONS[reg]
            end = ref + D.timedelta(days=7 * weeks)
            sel = [r for r in upcoming(races, ref + D.timedelta(days=1), end) if r['commune'] in communes]
            if len(sel) >= 3:
                break
        if len(sel) >= 3:
            break
    else:
        return None
    sel = sel[:30]
    top_commune = max(communes, key=lambda c: sum(r['commune'] == c for r in sel))
    shot_p, info = capture.run(capture.map_commune(TMP / 'map.png', top_commune))
    endlab = f"ces {weeks} prochaines semaines"
    vb = region_vb(communes, sel)
    pages = {}
    import post_lundi as PL
    for fmt, P in CH.LAYOUT.items():
        if PL.V2:   # same style as the Monday post (proposition of 15/11): lagoon mood in the title
            st = PL.by_type(sel)      # grouped by discipline, as on Monday (the numbers follow)
            n = 1 + PL.n_list_v2(P, st) + (1 if shot_p else 0) + 1
            sl = [PL.cover_region_v2(P, n, name, f"{len(sel)} courses {endlab}", st, communes)]   # zoom sur la région (validé le 15/11/2026)
            sl += PL.list_v2(P, 2, n, name[0].upper() + name[1:], st, ref, numbered=True, kind='region')
            if shot_p:
                def shot(mw, mh, info=info):
                    ile = info['ile']; pop = info['pop']
                    mw2 = min(mw, int(mh * 470 / 437 * .95))
                    m, mh2, _ = crop_img(ile, 0, 128, 470, 565, mw2)
                    pw = int(mw2 * .58)
                    pp, ph, _ = crop_img(shot_p, pop[0], pop[1], pop[2], pop[3], pw)
                    tot = max(mh2, mh2 * .55 + ph)
                    if tot > mh:
                        return None
                    return (f'<div style="position:relative;width:{mw2}px;height:{tot:.0f}px">{m}'
                            f'<div style="position:absolute;left:-10px;top:{mh2 * .55:.0f}px">{pp}</div></div>', mw2, tot)
                sl.append(PL.how_v2(P, len(sl) + 1, n, 'Carte', 'Les courses autour de toi', ['Touche <b>Carte</b>', 'Agrandis la carte en plein écran', "Touche ta commune : <b>ses courses s'affichent</b>"], shot, kind='region'))
            sl.append(PL.fin_sea(P, n, ref))
            pages[fmt] = sl
            continue
        nl = CH.n_list_pages(P, sel)
        n = 1 + nl + (1 if shot_p else 0) + 1
        sl = [CH.cover_region(P, 1, n, 'Près de chez toi', f'Courir dans<br>{name}', f"{len(sel)} courses {endlab}", sel, ref, communes, vb)]
        sl += CH.list_pages(P, 2, n, endlab, name[0].upper() + name[1:], sel, ref, numbers=True)
        if shot_p:
            def shot(mw, mh, info=info):
                ile = info['ile']; pop = info['pop']
                mw2 = min(mw, int(mh * 470 / 437 * .95))
                m, mh2, _ = crop_img(ile, 0, 128, 470, 565, mw2)
                pw = int(mw2 * .58)
                pp, ph, _ = crop_img(shot_p, pop[0], pop[1], pop[2], pop[3], pw)
                tot = max(mh2, mh2 * .55 + ph)
                if tot > mh:
                    return None
                return (f'<div style="position:relative;width:{mw2}px;height:{tot:.0f}px">{m}'
                        f'<div style="position:absolute;left:-10px;top:{mh2 * .55:.0f}px">{pp}</div></div>', mw2, tot)
            sl.append(CH.how_slide(P, len(sl) + 1, n, 'Carte', 'Les courses autour de toi',
                                   ['Touche <b>Carte</b>', 'Agrandis la carte en plein écran', 'Touche ta commune : <b>ses courses s\'affichent</b>'], shot))
        sl.append(CH.fin(P, 'lagon'))
        pages[fmt] = sl
    nm_ = {'nord': 'le Nord', 'sud': 'le Sud', 'est': 'l’Est', 'ouest': 'l’Ouest'}[reg]
    lines = [f"📍 Courir dans {nm_} : {len(sel)} courses à venir.", '',     # légende courte (24/11/2026)
             'Toutes les courses sur la carte 👉 dossardpei.re (lien en bio)']
    return pages, lines, TAGS


# ------------------------------------------------------------------ 1st of the month (calendar)
def build_mois(ref, data, races):
    """Le mois (charte : ambiance soir) : couverture calendrier + liste + capture du calendrier + fin."""
    y, m = ref.year, ref.month
    import calendar
    last = D.date(y, m, calendar.monthrange(y, m)[1])
    sel = upcoming(races, D.date(y, m, 1), last)
    if not sel:
        return None
    shot_p, info = capture.run(capture.cal_month(TMP / 'cal_m.png', f'{y}-{m:02d}'))
    pages = {}
    import post_lundi as PL
    for fmt, P in CH.LAYOUT.items():
        if PL.V2:   # same style as the other posts: evening mood in the title, grouped by discipline
            st = PL.by_type(sel)
            n = 1 + PL.n_list_v2(P, st) + (1 if shot_p else 0) + 1
            sl = [PL.cover_cal_v2(P, n, y, m, sel, ref)]   # couverture calendrier (validée le 15/11/2026)
            sl += PL.list_v2(P, 2, n, MOIS[m - 1].capitalize(), st, ref, kind='mois')
            if shot_p:
                sl.append(PL.how_v2(P, len(sl) + 1, n, 'Calendrier', 'Tout le mois sur un écran',
                                    ['Touche <b>Calendrier</b>', 'Une pastille = une course', 'Touche un jour pour voir ses courses'],
                                    lambda mw, mh: fit_crop(shot_p, info, mw, mh), kind='mois'))
            sl.append(PL.fin_sea(P, n, ref))
            pages[fmt] = sl
            continue
        nl = CH.n_list_pages(P, sel)
        n = 1 + nl + (1 if shot_p else 0) + 1
        sl = [CH.cover_month(P, 1, n, y, m, sel, ref)]
        sl += CH.list_pages(P, 2, n, 'Toutes les courses du mois', MOIS[m - 1].capitalize(), sel, ref)
        if shot_p:
            sl.append(CH.how_slide(P, len(sl) + 1, n, 'Calendrier', 'Tout le mois sur un écran',
                                   ['Touche <b>Calendrier</b>', 'Une pastille = une course', 'Touche un jour pour voir ses courses'],
                                   lambda mw, mh: fit_crop(shot_p, info, mw, mh)))
        sl.append(CH.fin(P, 'soir'))
        pages[fmt] = sl
    lines = [f"📅 {MOIS[m - 1].capitalize()} à La Réunion : {len(sel)} course{'s' if len(sel) > 1 else ''}.", '',     # légende courte (24/11/2026)
             'Le calendrier complet 👉 dossardpei.re (lien en bio)']
    return pages, lines, TAGS


# ------------------------------------------------------------------ render
async def _render(pages, outdir):
    from playwright.async_api import async_playwright
    from PIL import Image
    files = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for fmt, sl in pages.items():
            P = CH.LAYOUT[fmt]
            d_ = outdir / fmt; d_.mkdir(parents=True, exist_ok=True)
            pg = await b.new_page(viewport={'width': 1080, 'height': P['H']})
            files[fmt] = []
            for k, h in enumerate(sl, 1):
                f = TMP / f'_{fmt}_{k}.html'; f.write_text(h)
                await pg.goto(f.as_uri()); await pg.evaluate('document.fonts.ready'); await pg.wait_for_timeout(250)
                png = d_ / f'{k}.png'
                await pg.screenshot(path=str(png))
                jp = d_ / f'{outdir.name}-{fmt}-{k:02d}.jpg'
                Image.open(png).convert('RGB').save(jp, quality=92); png.unlink()
                files[fmt].append(str(jp))
            await pg.close()
        await b.close()
    return files


BUILDERS = {'lundi': build_lundi, 'mardi': build_mardi, 'jeudi': build_jeudi, 'mois': build_mois,
            'theme': build_mardi, 'region': build_jeudi}


def make(kind, day, data, races):
    TMP.mkdir(parents=True, exist_ok=True)
    outdir = OUT / f'{day.isoformat()}-{kind}'
    if outdir.exists():
        shutil.rmtree(outdir)
    outdir.mkdir(parents=True)
    if kind == 'vendredi':
        import reel
        res = reel.build(day, data, races, outdir)
        if not res:
            return None
        path, lines, tags = res
        files = {'reel': [str(path)]}
    else:
        res = BUILDERS[kind](day, data, races)
        if not res:
            return None
        pages, lines, tags = res
        files = asyncio.run(_render(pages, outdir))
    for fmt in ('instagram', 'tiktok'):
        (outdir / f'legende-{fmt}.txt').write_text(caption(lines, tags, fmt))
    files['legendes'] = [str(outdir / 'legende-instagram.txt'), str(outdir / 'legende-tiktok.txt')]
    (outdir / 'files.json').write_text(json.dumps(files, ensure_ascii=False, indent=1))
    return outdir, files


def plan_week(monday):
    """[(kind, date)] for the week starting monday; the 1st of the month replaces that day's post."""
    plan = [('lundi', monday), ('theme', monday + D.timedelta(days=2)), ('region', monday + D.timedelta(days=4))]
    for k in range(7):
        dd = monday + D.timedelta(days=k)
        if dd.day == 1:
            plan = [p for p in plan if p[1] != dd] + [('mois', dd)]
    return sorted(plan, key=lambda p: p[1])


def main():
    kind, day = sys.argv[1], D.date.fromisoformat(sys.argv[2])
    data, races = load()
    if kind == 'jour':                      # the post of the day (Mon/Tue/Thu/Fri); the 1st of the month has its own run
        k = {0: 'lundi', 2: 'theme', 4: 'region'}.get(day.weekday())     # Monday, Wednesday, Friday
        if k == 'theme' and day in THEME_OFF and day.day != 1:
            k = None; why = THEME_OFF[day]
        else:
            why = None
        if day.day == 1 or not k:
            note = why or ("le 1er du mois, c'est le post du mois (18 h 30)" if day.day == 1 else 'pas de post prévu ce jour-là')
            report = [{'kind': k or '-', 'date': day.isoformat(), 'ok': False, 'skip': True, 'note': note}]
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / 'rapport.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
            print(json.dumps(report, ensure_ascii=False, indent=1)); return
        todo = [(k, day)]
    elif kind == 'mois' and day.day != 1:
        todo = [('mois', day.replace(day=1))]
    else:
        todo = plan_week(day) if kind == 'semaine' else [(kind, day)]
    report = []
    for k, dd in todo:
        try:
            r = make(k, dd, data, races)
            report.append({'kind': k, 'date': dd.isoformat(), 'ok': bool(r), 'dir': str(r[0]) if r else None,
                           'files': r[1] if r else None, 'note': None if r else 'aucune course pour ce format'})
        except Exception as e:
            import traceback; traceback.print_exc()
            report.append({'kind': k, 'date': dd.isoformat(), 'ok': False, 'note': f'erreur : {e}'})
    (OUT / 'rapport.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
