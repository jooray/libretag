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
