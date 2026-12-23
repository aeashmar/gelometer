/* Andrew brand kit — theme toggle and chart colors.
   Usage: add <button data-theme-toggle>Dark theme</button> anywhere, then load this file.
   Charts: call andrewSeries() for the six series colors in the current theme,
   and listen for the "andrew-theme-change" event to redraw. */
(function () {
  var root = document.documentElement;
  var KEY = "andrew-theme";

  function current() {
    var set = root.getAttribute("data-theme");
    if (set) return set;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function sync() {
    var dark = current() === "dark";
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      b.setAttribute("aria-pressed", dark ? "true" : "false");
      b.textContent = dark ? "Light theme" : "Dark theme";
    });
    document.dispatchEvent(new CustomEvent("andrew-theme-change", { detail: { theme: current() } }));
  }

  function toggle() {
    var next = current() === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem(KEY, next); } catch (e) {}
    sync();
  }

  try {
    var saved = localStorage.getItem(KEY);
    if (saved === "light" || saved === "dark") root.setAttribute("data-theme", saved);
  } catch (e) {}

  document.addEventListener("click", function (e) {
    if (e.target.closest && e.target.closest("[data-theme-toggle]")) toggle();
  });
  if (window.matchMedia) {
    var mq = window.matchMedia("(prefers-color-scheme: dark)");
    if (mq.addEventListener) mq.addEventListener("change", sync);
  }

  window.andrewSeries = function () {
    var cs = getComputedStyle(root);
    return ["red", "orange", "yellow", "green", "teal", "blue"].map(function (n) {
      return cs.getPropertyValue("--" + n).trim();
    });
  };
  window.andrewColor = function (name) {
    return getComputedStyle(root).getPropertyValue("--" + name).trim();
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", sync);
  else sync();
})();
