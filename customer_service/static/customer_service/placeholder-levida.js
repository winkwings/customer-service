/* TODO-PORTAL: placeholder for /static/ui/levida.js and /static/portal/session.js.
   Only the shared behaviours this module relies on. No inline handlers (CSP). */
(function () {
  "use strict";

  // Theme choice buttons in the account menu.
  function applyTheme(choice) {
    try { localStorage.setItem("lv-theme", choice); } catch (e) {}
    var dark = choice === "dark" ||
      (choice === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.setAttribute("data-theme", dark ? "levida-dark" : "levida-light");
    document.documentElement.setAttribute("data-theme-choice", choice);
    markTheme();
  }
  function markTheme() {
    var current = document.documentElement.getAttribute("data-theme-choice") || "system";
    document.querySelectorAll("[data-lv-theme-choice]").forEach(function (b) {
      b.setAttribute("aria-pressed", b.getAttribute("data-lv-theme-choice") === current ? "true" : "false");
    });
  }

  // Unsaved-changes guard for forms marked data-dirty-form.
  var dirty = false;
  var submitting = false;

  document.addEventListener("DOMContentLoaded", function () {
    markTheme();
    document.querySelectorAll("[data-lv-theme-choice]").forEach(function (b) {
      b.addEventListener("click", function () { applyTheme(b.getAttribute("data-lv-theme-choice")); });
    });

    document.querySelectorAll("form[data-dirty-form]").forEach(function (form) {
      form.addEventListener("input", function () { dirty = true; });
      form.addEventListener("change", function () { dirty = true; });
    });
    // A failed save comes back with the user's entries: still unsaved.
    if (document.querySelector("[data-lv-error-summary]") && document.querySelector("form[data-dirty-form]")) {
      dirty = true;
    }
    window.addEventListener("beforeunload", function (e) {
      if (dirty && !submitting) { e.preventDefault(); e.returnValue = ""; }
    });

    // Submit once: disable the submit buttons while the server works.
    document.querySelectorAll("form[method=post], form[method=POST]").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        if (form.hasAttribute("data-lv-submitting")) { e.preventDefault(); return; }
        if (form.hasAttribute("data-lv-confirm") && !form.hasAttribute("data-lv-confirmed")) {
          e.preventDefault();
          openConfirm(form);
          return;
        }
        submitting = true;
        form.setAttribute("data-lv-submitting", "");
        var buttons = form.querySelectorAll("button[type=submit]");
        if (form.id) {
          buttons = Array.prototype.slice.call(buttons).concat(
            Array.prototype.slice.call(document.querySelectorAll('button[type=submit][form="' + form.id + '"]')));
        }
        Array.prototype.forEach.call(buttons, function (b) { b.disabled = true; b.setAttribute("aria-busy", "true"); });
      });
    });

    // Focus the error summary after a failed submit.
    var summary = document.querySelector("[data-lv-error-summary]");
    if (summary) { summary.focus(); }

    // Toasts: success/info hide after 6 s; errors stay until dismissed.
    document.querySelectorAll("[data-lv-toast]").forEach(function (t) {
      var kind = t.getAttribute("data-lv-toast");
      var btn = t.querySelector("[data-lv-dismiss]");
      if (btn) { btn.addEventListener("click", function () { t.remove(); }); }
      if (kind === "success" || kind === "info") { setTimeout(function () { t.remove(); }, 6000); }
    });

    // Shared confirm dialog.
    var dialog = document.getElementById("lv-confirm");
    var pending = null;
    function openConfirm(form) {
      if (!dialog || typeof dialog.showModal !== "function") {
        if (window.confirm(form.getAttribute("data-lv-confirm"))) { form.setAttribute("data-lv-confirmed", ""); form.requestSubmit(); }
        return;
      }
      pending = form;
      dialog.querySelector("[data-lv-confirm-text]").textContent = form.getAttribute("data-lv-confirm");
      dialog.showModal();
      dialog.querySelector("[data-lv-confirm-cancel]").focus();
    }
    if (dialog) {
      dialog.querySelector("[data-lv-confirm-cancel]").addEventListener("click", function () { dialog.close(); });
      dialog.querySelector("[data-lv-confirm-ok]").addEventListener("click", function () {
        dialog.close();
        if (pending) { pending.setAttribute("data-lv-confirmed", ""); pending.requestSubmit(); }
      });
      dialog.addEventListener("click", function (e) { if (e.target === dialog) { dialog.close(); } });
      dialog.addEventListener("close", function () { pending = null; });
    }

    // Close the account menu with Escape.
    document.querySelectorAll("details.lv-account").forEach(function (d) {
      d.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && d.open) { d.open = false; d.querySelector("summary").focus(); }
      });
    });
  });
})();
