/* Clubs péi : sur la fiche d'une course, le nom de l'organisateur devient un lien vers sa fiche club (dossardpei.re/clubs/<id>/).
   Autonome : lit /clubs/liens.json (fait par tools/gen_clubs.py) et complète la ligne « Organisé par … »
   de la fiche ouverte. Si la fiche change de forme, rien ne s'affiche et rien ne casse. */
(function () {
  if (window.__dpClubs) return; window.__dpClubs = 1;
  var L = null, busy = false;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  // l'identifiant de la course est sur la fiche ouverte (l'adresse, elle, n'a plus l'édition depuis le 10/12/2026 : le lien ne se faisait plus)
  function rid() { var d = document.querySelector('.dlg[data-id]'); return d ? d.dataset.id : ''; }
  function apply() {
    busy = false;
    var id = rid(); if (!id || !L) return;
    var cs = L.courses[id]; if (!cs || !cs.length) return;
    var ns = document.querySelectorAll('.dlg .orga');
    for (var i = 0; i < ns.length; i++) {
      var n = ns[i];
      if (n.dataset.club === id || !/^Organisé par /.test(n.textContent)) continue;
      var old = n.parentNode.querySelector('.dpclub'); if (old) old.remove();
      n.dataset.club = id;
      // the organiser's name itself becomes the link to its club page (one club: the name as written on the race;
      // several clubs: each club's name)
      var lk = function (c, t) { return '<a href="/clubs/' + esc(c) + '/" data-goatcounter-click="club/' + esc(c) + '">' + esc(t) + '</a>'; };
      var org = n.textContent.replace(/^Organisé par\s*/, '');
      n.innerHTML = 'Organisé par ' + (cs.length === 1 ? lk(cs[0], org) : cs.map(function (c) { return lk(c, L.noms[c] || c); }).join(' et '));
    }
  }
  function go() { if (!busy) { busy = true; requestAnimationFrame(apply); } }
  fetch('/clubs/liens.json').then(function (r) { return r.json(); }).then(function (j) {
    L = j; go();
    new MutationObserver(go).observe(document.body, { childList: true, subtree: true });
    addEventListener('popstate', go);
  }).catch(function () {});
})();
