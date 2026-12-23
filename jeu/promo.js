/* Entrées du site vers le jeu « Une histoire de dossard ».
   Autonome : ajoute une carte dans le Scroll
   (juste après la première course, pour ne pas gêner le saut automatique vers la première course quand on
   filtre), et un lien en pied de page. Liens dans le même onglet, avec ?ref= pour GoatCounter.
   Ne touche à rien d'autre : si un élément du site change de nom, l'entrée correspondante ne s'affiche pas. */
(function () {
  if (window.__dpJeu) return; window.__dpJeu = 1;
  var URL = '/jeu/';
  // le gabarit et les styles sont ceux d'une course dans le Scroll ; seule la bande est jaune
  var CSS = '.dpjeu-card .rband .cdate svg{width:46px;height:46px}';
  var BIB = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2.5" fill="#fff" stroke="#1d2523" stroke-width="2"/><path d="M4.2 6.2h15.6v3.3H4.2z" fill="#1d4f9c"/><path d="M4 9.5h16" stroke="#1d2523" stroke-width="2"/><circle cx="6.5" cy="12.5" r="1" fill="#1d2523"/><circle cx="17.5" cy="12.5" r="1" fill="#1d2523"/></svg>';

  function style() {
    if (document.getElementById('dpjeu-css')) return;
    var s = document.createElement('style'); s.id = 'dpjeu-css'; s.textContent = CSS; document.head.appendChild(s);
  }
  function card() {
    var feed = document.querySelector('.rfeed');
    if (!feed) return;
    var first = feed.querySelector('.rs[data-id]'), have = feed.querySelector('.dpjeu-card');
    if (!first) { if (have) have.remove(); return; }
    if (have && have.previousElementSibling === first) return;
    if (have) have.remove();
    var s = document.createElement('section');
    s.className = 'rs dpjeu-card'; s.setAttribute('style', '--dc:var(--jeu,#ffd400);--on:#1d2523;--k:.7');
    s.innerHTML = '<div class="bgb" style="background-image:url(\'' + URL + 'affiche.jpg\')"></div>'
      + '<div class="rsi"><div class="rtopl"><div class="rcard"><img class="pimg" src="' + URL + 'affiche.jpg" alt="Affiche du jeu Une histoire de dossard" loading="lazy" decoding="async"></div></div>'
      + '<div class="rband"><span class="cdate">' + BIB + '</span><div><h2>Une histoire de dossard</h2><p>Le jeu de Dossard Péi</p></div></div>'
      + '<p class="rline"><span>6 courses, 2 coureurs</span><span></span></p>'
      + '<div class="rmore"><a class="rv dpjeu-go" href="' + URL + '?ref=scroll">Jouer</a></div></div>';
    first.insertAdjacentElement('afterend', s);
  }
  function foot() {
    var rows = document.querySelectorAll('.sitefoot .legrow');
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].querySelector('.dpjeu-foot')) continue;
      rows[i].insertAdjacentHTML('afterbegin', '<a class="dpjeu-foot" href="' + URL + '?ref=pied">Le jeu : Une histoire de dossard</a> · ');
    }
  }
  var busy = false;
  function run() {
    if (busy) return; busy = true;
    try { style(); card(); foot(); } catch (e) {}   // plus de pastille « Le jeu » dans le hero (08/12/2026) : carte du Scroll et pied de page seulement
    busy = false;
  }
  var t;
  function later() { clearTimeout(t); t = setTimeout(run, 60); }
  function start() {
    run();
    new MutationObserver(later).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
