// Koyu / açık tema. Sayfa çizilmeden önce çalışır (index.html <head>), böylece açılışta beyaz flaş olmaz.
// Seçim tarayıcıda saklanır; seçim yoksa açık tema (demo ve projeksiyon için öngörülebilir olsun diye).
(function () {
  var KEY = "notizi-theme";
  var root = document.documentElement;
  function saved() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function apply(t) {
    root.dataset.theme = t;
    var b = document.getElementById("theme-toggle");
    if (b) {
      b.setAttribute("aria-pressed", t === "dark" ? "true" : "false");
      b.title = t === "dark" ? "Açık temaya geç" : "Koyu temaya geç";
    }
  }
  apply(saved() === "dark" ? "dark" : "light");
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.getElementById("theme-toggle");
    if (!b) return;
    apply(root.dataset.theme);
    b.addEventListener("click", function () {
      var t = root.dataset.theme === "dark" ? "light" : "dark";
      apply(t);
      try { localStorage.setItem(KEY, t); } catch (e) { /* gizli sekme vb.: yalnızca bu oturum */ }
    });
  });
})();
