/* Dossard Péi: a race page at its permanent address /course/<slug>/ tells the app which race to open (S3). */
(function () { var s = document.currentScript, c = s && s.getAttribute("data-c");
  if (c && !/^#/.test(location.hash)) try { history.replaceState(history.state, "", location.pathname + location.search + "#c-" + c); } catch (e) {} })();
