import { getLang, setLang, t, LANGS } from "./i18n.js";
import { initScan } from "./scan.js";
import { renderDashboard } from "./dashboard.js";

// ---- Offline detection ----
function updateOnline() {
  document.body.classList.toggle("offline", !navigator.onLine);
}
window.addEventListener("online", updateOnline);
window.addEventListener("offline", updateOnline);
updateOnline();

// ---- Translate static UI text ----
function applyTranslations() {
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    // Only translate genuine text nodes — skip elements that contain
    // interactive children (inputs, buttons) so we don't wipe them out.
    if (!el.querySelector("input, select, textarea, button, label")) {
      el.textContent = t(el.dataset.i18n);
    }
  });
  document.querySelectorAll("[data-i18n-ph]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPh);
  });
}

// ---- Language toggle ----
function initLangToggle() {
  const container = document.getElementById("lang-toggle");
  if (!container) return;
  LANGS.forEach((lang) => {
    const btn = container.querySelector(`[data-lang="${lang}"]`);
    if (!btn) return;
    btn.addEventListener("click", () => {
      setLang(lang);
      container.querySelectorAll("[data-lang]").forEach((b) => {
        b.classList.toggle("active", b.dataset.lang === lang);
      });
      applyTranslations();
    });
    btn.classList.toggle("active", lang === getLang());
  });
}

// ---- Tab navigation — exposed globally so HTML onclick can call it too ----
let dashDateFrom = null;
let dashDateTo = null;

window.showTab = function showTab(tab) {
  document.getElementById("scan").hidden = tab !== "scan";
  document.getElementById("dash").hidden = tab !== "dash";

  document.getElementById("tab-scan").classList.toggle("active", tab === "scan");
  document.getElementById("tab-dash").classList.toggle("active", tab === "dash");

  if (tab === "dash") {
    renderDashboard(dashDateFrom, dashDateTo);
  }
};

// ---- Date filter ----
function initDateFilter() {
  const form = document.getElementById("date-filter-form");
  if (!form) return;
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    dashDateFrom = document.getElementById("date-from").value || null;
    dashDateTo = document.getElementById("date-to").value || null;
    renderDashboard(dashDateFrom, dashDateTo);
  });
}

// ---- Boot ----
document.addEventListener("DOMContentLoaded", () => {
  initLangToggle();
  applyTranslations();
  initScan();
  initDateFilter();
  window.showTab("scan");
});
