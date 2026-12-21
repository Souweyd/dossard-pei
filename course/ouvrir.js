/* Dossard Péi, permanent race addresses (S3, written by tools/gen_pages.py).
   1. The app writes /course/<id>/ in the address bar when it opens a race: it becomes /course/<slug>/, the address to share.
   2. At /course/<slug>/, data-c gives the app the race to open (#c-<id>, read before the address).
   3. The « Partager » button shares https://dossardpei.re/course/<id>/?ref=partage: the link shared is the permanent one. */
(function () {
  var M = {"10km-nocturne-saint-paul-2027-03":"10km-nocturne-saint-paul","atp-urban-trail-2027-01":"atp-urban-trail","bois-d-olives-urban-trail-2027-02":"bois-d-olives-urban-trail","boucle-pic-adam-2027-08":"boucle-pic-adam","championnat-trail-trans-volcano-2027-01":"championnat-trail-trans-volcano","course-des-amoureux-2027-02":"course-des-amoureux","eden-rox-challenge-2027-03":"eden-rox-challenge","ensemb-mon-zezer-2027-02":"ensemb-mon-zezer","festi-trail-saint-leu-2027-02":"festi-trail-saint-leu","foulee-nocturne-entre-deux-2027-02":"foulee-nocturne-entre-deux","foulees-adh-2027-03":"foulees-adh","foulees-berges-riviere-mat-les-bas-2027-01":"foulees-berges-riviere-mat-les-bas","foulees-cite-volcan-2026-12":"foulees-cite-volcan","foulees-de-la-cote-ouest-2027-01":"foulees-de-la-cote-ouest","foulees-de-la-liberte-2026-12":"foulees-de-la-liberte","foulees-des-amoureux-2027-02":"foulees-des-amoureux","foulees-nocturnes-saint-louis-2026-12":"foulees-nocturnes-saint-louis","foulees-plaine-des-palmistes-2027-02":"foulees-plaine-des-palmistes","foulees-pointe-2027-03":"foulees-pointe","foulees-saint-andre-2027-03":"foulees-saint-andre","foulees-verval-2026-12":"foulees-verval","grand-raid-2027-10":"grand-raid","gto-2027-07":"gto","hybrid-challenge-2027-02":"hybrid-challenge","la-boucle-infernale-2027-04":"la-boucle-infernale","la-ronde-de-cilaos-2027-04":"la-ronde-de-cilaos","la-salazienne-2027-05":"la-salazienne","laustral-2027-06":"laustral","le-dtour-2027-04":"le-dtour","les-kms-des-photographes-2027-08":"les-kms-des-photographes","leu-oxygene-trail-2027-07":"leu-oxygene-trail","marmailles-masters-trail-2026-12":"marmailles-masters-trail","odyssea-reunion-2027-05":"odyssea-reunion","primal-hyrox-challenge-2027-01":"primal-hyrox-challenge","raid-97-4-2027-03":"raid-97-4","raid-dalons-2026-12":"raid-dalons","relais-du-volcan-2027-01":"relais-du-volcan","relais-marrons-2026-12":"relais-marrons","relais-trail-vieux-saint-paul-2026-12":"relais-trail-vieux-saint-paul","reunion-tri-tour-2027-09":"reunion-tri-tour","trail-anglais-2027-02":"trail-anglais","trail-de-la-crete-2027-02":"trail-de-la-crete","trail-de-la-roche-ecrite-2027-06":"trail-de-la-roche-ecrite","trail-des-agriculteurs-2027-04":"trail-des-agriculteurs","trail-des-ananas-2027-04":"trail-des-ananas","trail-grand-bassin-2027-06":"trail-grand-bassin","trail-griffe-du-diable-2027-04":"trail-griffe-du-diable","trail-minuit-2027-05":"trail-minuit","trail-sclerose-en-plaques-2027-02":"trail-sclerose-en-plaques","trail-urbain-letchis-2026-12":"trail-urbain-letchis","trail-urbain-sainte-marie-2026-12":"trail-urbain-sainte-marie","trans-reunion-2027-03":"trans-reunion","tri974-2027-02":"tri974","triathlon-colosse-2027-04":"triathlon-colosse","trophee-champions-route-1re-manche-2027-01":"trophee-champions-route-1re-manche","trophee-champions-route-finale-2026-12":"trophee-champions-route-finale","ultra-marathon-cirques-2027-06":"ultra-marathon-cirques","ultra-trail-geants-2027-05":"ultra-trail-geants","verticale-de-la-fenetre-2027-03":"verticale-de-la-fenetre","volcarox-2027-01":"volcarox"};
  var fx = function (u) {
    return typeof u !== "string" ? u : u.replace(/(^|https:\/\/dossardpei\.re)\/course\/([a-z0-9-]+)\//g, function (a, h, i) { return M[i] ? h + "/course/" + M[i] + "/" : a; });
  };
  ["pushState", "replaceState"].forEach(function (k) {
    var f = history[k];
    if (!f || f.dpS3) return;
    history[k] = function (st, t, u) { return f.call(this, st, t, fx(u)); };
    history[k].dpS3 = 1;
  });
  try {
    var n = navigator, sh = n.share, cb = n.clipboard, wt = cb && cb.writeText;
    if (sh && !sh.dpS3) { n.share = function (d) { if (d && d.url) { var c = {}; for (var k in d) c[k] = d[k]; c.url = fx(d.url); d = c; } return sh.call(n, d); }; n.share.dpS3 = 1; }
    if (wt && !wt.dpS3) { cb.writeText = function (t) { return wt.call(cb, fx(t)); }; cb.writeText.dpS3 = 1; }
  } catch (e) {}
  var s = document.currentScript, c = s && s.getAttribute("data-c");
  if (c && !/^#/.test(location.hash)) try { history.replaceState(history.state, "", location.pathname + location.search + "#c-" + c); } catch (e) {}
})();
