(function () {
  function copy(btn, text) {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(text).then(function () {
      var t = btn.textContent; btn.textContent = btn.dataset.copied;
      setTimeout(function () { btn.textContent = t; }, 1800);
    }, function () {});
  }
  var b = document.getElementById("copynpub"), c = document.getElementById("npub");
  if (b && c) b.addEventListener("click", function () { copy(b, c.textContent.trim()); });
  // Code blocks: data-copy="<id>" copies that element, an empty data-copy the block's own <pre>.
  document.querySelectorAll("button[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-copy");
      var el = id ? document.getElementById(id) : btn.closest(".code").querySelector("pre");
      if (el) copy(btn, el.textContent.replace(/\s+$/, "") + "\n");
    });
  });
  // Placeholder links do not navigate away.
  document.querySelectorAll("[data-placeholder]").forEach(function (a) {
    a.addEventListener("click", function (e) { e.preventDefault(); });
  });
})();

/* language menu: close on outside click or Escape */
document.addEventListener("click", function (e) {
  document.querySelectorAll("details.langs[open]").forEach(function (d) { if (!d.contains(e.target)) d.open = false; });
});
document.addEventListener("keydown", function (e) {
  if (e.key === "Escape") document.querySelectorAll("details.langs[open]").forEach(function (d) { d.open = false; d.querySelector("summary").focus(); });
});

/* mark the section in view in the header nav */
(function () {
  var links = [].slice.call(document.querySelectorAll(".top nav a[href^='#']"));
  if (!links.length || !("IntersectionObserver" in window)) return;
  var map = {};
  links.forEach(function (a) { var s = document.querySelector(a.getAttribute("href")); if (s) map[s.id] = a; });
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      links.forEach(function (a) { a.removeAttribute("aria-current"); });
      if (map[e.target.id]) map[e.target.id].setAttribute("aria-current", "true");
    });
  }, { rootMargin: "-30% 0px -60% 0px" });
  Object.keys(map).forEach(function (id) { io.observe(document.getElementById(id)); });
})();
