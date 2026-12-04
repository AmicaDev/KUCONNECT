import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { setupDrawer } from "./ui.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";

export function initShell({ previewAll = false } = {}) {
  initTheme(document.querySelector("[data-theme-toggle]"));
  document.querySelectorAll("[data-icon]").forEach((el) => el.prepend(icon(el.dataset.icon)));
  // Render navigation first so the drawer binds to the "More" button too.
  renderNav(document.querySelector("[data-nav]"), document.querySelector("[data-bottom-nav]"), { previewAll });
  setupDrawer();
  registerServiceWorker();
}
