#!/usr/bin/env python3
"""Does a track fit the distances announced by the organiser? Used by tools/tracks.py (a track found on a race
page is published only when it fits; otherwise it waits in state/tracks_pending.json to be checked by hand) and
by tools/digest.py (morning summary: « Tracés à vérifier », also for the tracks already on the site).

A track fits when its measured length is close (± max(1.5 km, 15 %)) to one of:
  - the distance of an épreuve;
  - one leg or one loop written in an épreuve name (« Relais 5 × 3,7 km », « 2 boucles » of a 10 km);
  - the sum of all the tracks of the race (a long race given in several pieces);
  - the whole route of a relay: « 7 relais de 2,5 à 3,6 km » accepts a track between 7 × 2,5 and 7 × 3,6 km (± the same margin).
Races whose épreuves have no distance are not checked.
"""
import re


def _num(s):
    return float(s.replace(",", "."))


def targets(eps):
    out = []
    for e in eps:
        if not e.get("km"):
            continue
        k = float(e["km"])
        out.append((k, e))
        nom = e.get("nom") or ""
        for m in re.finditer(r"[x×]\s*(\d+(?:[.,]\d+)?)\s*km", nom):   # « 5 × 3,7 km »: one leg
            out.append((_num(m.group(1)), e))
        n = re.search(r"(\d+)\s*(?:boucles?|tours?)", nom + " " + (e.get("note") or ""))   # « 10 km (2 boucles) »: one loop
        if n and int(n.group(1)) > 1:
            out.append((k / int(n.group(1)), e))
    return out


def relays(eps):
    """(min km, max km, épreuve) of the whole route for « N relais de X à Y km » (or « N relais de X km »)"""
    out = []
    for e in eps:
        txt = (e.get("nom") or "") + " " + (e.get("note") or "")
        m = re.search(r"(\d+)\s*(?:relais|relayeurs?|tron[çc]ons?)\s+(?:de\s+)?(\d+(?:[.,]\d+)?)(?:\s*(?:à|-)\s*(\d+(?:[.,]\d+)?))?\s*km", txt, re.I)
        if m and int(m.group(1)) > 1:
            n, a = int(m.group(1)), _num(m.group(2))
            out.append((n * a, n * _num(m.group(3) or m.group(2)), e))
    return out


def near(a, b):
    return abs(a - b) <= max(1.5, .15 * a) + 1e-6   # a gap exactly at the limit passes (rounding)


def fits(km, eps, total=None):
    """(True/False/None, closest épreuve); None when nothing can be compared"""
    tg = targets(eps)
    if not tg or not km:
        return None, None
    for lo, hi, e in relays(eps):
        if lo - max(1.5, .15 * lo) <= km <= hi + max(1.5, .15 * hi):
            return True, e
    if total:
        tg = tg + [(k, e) for k, e in tg if near(k, total)]
    best = min(tg, key=lambda x: abs(x[0] - km))
    if near(best[0], km):
        return True, best[1]
    if total and any(near(k, total) for k, e in tg):   # pieces of one long race
        return True, best[1]
    return False, best[1]


def problems(race, tracks):
    """list of (track, closest épreuve) that do not fit"""
    eps = race.get("epreuves", [])
    total = sum(t.get("km") or 0 for t in tracks) if len(tracks) > 1 else None
    out = []
    for t in tracks:
        ok, e = fits(t.get("km"), eps, total)
        if ok is False:
            out.append((t, e))
    return out
