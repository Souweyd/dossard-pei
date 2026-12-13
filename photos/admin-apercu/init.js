(function () {
  var v = document.getElementById("view"), n = document.getElementById("adnote");
  v.parentNode.insertBefore(n, v);
  document.getElementById("reset").onclick = function () { PP.remettreAZero().then(function () { location.reload(); }); };
  viewPhotos(v);
})();
