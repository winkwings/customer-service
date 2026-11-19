/* TODO-PORTAL: placeholder for /static/ui/theme.js. Loaded blocking so the
   theme is set before the page paints (no flash). Choice: light | dark | system. */
(function () {
  var choice = "system";
  try { choice = localStorage.getItem("lv-theme") || "system"; } catch (e) {}
  var dark = choice === "dark" ||
    (choice === "system" && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.setAttribute("data-theme", dark ? "levida-dark" : "levida-light");
  document.documentElement.setAttribute("data-theme-choice", choice);
})();
