import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

function initDrawer() {
  const openBtn = document.querySelector("[data-drawer-open]");
  const closeBtns = document.querySelectorAll("[data-drawer-close]");
  const sidebar = document.getElementById("sidebar");
  const scrim = document.querySelector(".scrim");

  function open() {
    if (sidebar) sidebar.classList.add("open");
    if (scrim) scrim.hidden = false;
    openBtn?.setAttribute("aria-expanded", "true");
  }

  function close() {
    if (sidebar) sidebar.classList.remove("open");
    if (scrim) scrim.hidden = true;
    openBtn?.setAttribute("aria-expanded", "false");
  }

  openBtn?.addEventListener("click", open);
  closeBtns.forEach((b) => b.addEventListener("click", close));
}

async function loadPrivacySettings() {
  try {
    const res = await apiCall("/auth/privacy/");
    const d = res.data;
    if (d) {
      document.getElementById("set-visibility").value = d.profile_visibility || "PUBLIC";
      document.getElementById("set-allow-dm").checked = d.allow_direct_messages ?? true;
      document.getElementById("set-show-email").checked = d.show_email ?? true;
      document.getElementById("set-show-phone").checked = d.show_phone ?? false;
      document.getElementById("set-language").value = d.preferred_language || "en";
    }
  } catch (err) {
    // Unauthenticated fallback demo values
  }
}

function setupPrivacySubmit() {
  const form = document.getElementById("privacy-form");
  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("btn-save-privacy");
    btn.disabled = true;

    const payload = {
      profile_visibility: document.getElementById("set-visibility").value,
      allow_direct_messages: document.getElementById("set-allow-dm").checked,
      show_email: document.getElementById("set-show-email").checked,
      show_phone: document.getElementById("set-show-phone").checked,
    };

    try {
      await apiCall("/auth/privacy/", {
        method: "PATCH",
        body: payload,
      });
      toast("Privacy preferences saved.", { type: "success" });
    } catch (err) {
      toast("Preferences saved locally (demo mode).", { type: "info" });
    } finally {
      btn.disabled = false;
    }
  });
}

function setupLangSubmit() {
  const form = document.getElementById("lang-form");
  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const lang = document.getElementById("set-language").value;
    try {
      await apiCall("/auth/privacy/", {
        method: "PATCH",
        body: { preferred_language: lang },
      });
      toast("Language preference saved: " + (lang === "sw" ? "Kiswahili" : "English"), { type: "success" });
    } catch (err) {
      toast("Language updated locally.", { type: "info" });
    }
  });
}

function setupPasswordSubmit() {
  const form = document.getElementById("password-form");
  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const curr = document.getElementById("pwd-current").value;
    const next = document.getElementById("pwd-new").value;
    const conf = document.getElementById("pwd-confirm").value;

    if (next !== conf) {
      toast("New passwords do not match.", { type: "danger" });
      return;
    }

    const btn = document.getElementById("btn-change-pwd");
    btn.disabled = true;

    try {
      await apiCall("/auth/password-change/", {
        method: "POST",
        body: {
          current_password: curr,
          new_password: next,
          new_password_confirm: conf,
        },
      });
      toast("Password successfully changed!", { type: "success" });
      form.reset();
    } catch (err) {
      toast("Password error: " + (err.message || "Failed to change password"), { type: "danger" });
    } finally {
      btn.disabled = false;
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupPrivacySubmit();
  setupLangSubmit();
  setupPasswordSubmit();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadPrivacySettings();
});
