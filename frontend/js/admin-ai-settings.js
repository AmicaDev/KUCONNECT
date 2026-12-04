import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let currentUser = null;

async function loadSettings() {
  try {
    const s = await apiRequest("/chatbot/settings/");
    $("#ai-enabled").checked = Boolean(s.enabled);
    $("#ai-provider").value = s.provider || "";
    $("#ai-model").value = s.model || "";
    $("#ai-temp").value = s.temperature !== undefined ? s.temperature : 0.2;
    $("#temp-val").textContent = $("#ai-temp").value;
    $("#ai-tokens").value = s.max_response_tokens || 600;
    $("#th-high").value = s.threshold_high !== undefined ? s.threshold_high : 0.75;
    $("#th-med").value = s.threshold_medium !== undefined ? s.threshold_medium : 0.50;
    $("#th-low").value = s.threshold_low !== undefined ? s.threshold_low : 0.30;
    $("#ai-fallback").value = s.fallback_message || "";
    $("#ai-prompt").value = s.system_prompt || "";
    $("#ai-turns").value = s.history_turns !== undefined ? s.history_turns : 6;
    $("#ai-cache").value = s.cache_seconds !== undefined ? s.cache_seconds : 3600;

    $("#prompt-hash-badge").textContent = `Fingerprint: ${s.prompt_fingerprint || "default"}`;
    if (s.updated_at) {
      const date = new Date(s.updated_at).toLocaleString();
      $("#last-updated").textContent = `Last updated: ${date} ${s.updated_by_name ? `by ${s.updated_by_name}` : ""}`;
    }
  } catch (err) {
    toast(`Failed to load AI settings: ${err.message}`, { type: "error" });
  }
}

async function loadLogs() {
  const tbody = $("#logs-body");
  tbody.innerHTML = '<tr><td colspan="6" class="muted">Loading provider logs…</td></tr>';
  try {
    const res = await apiRequest("/chatbot/logs/");
    const logs = Array.isArray(res) ? res : res.results || [];
    if (!logs.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">No external AI provider calls recorded yet.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    logs.slice(0, 30).forEach((l) => {
      const tr = document.createElement("tr");
      const date = new Date(l.created_at).toLocaleTimeString();
      const statusBadge = l.ok
        ? '<span class="badge badge-published">Success</span>'
        : `<span class="badge badge-danger">Failed (${escapeHtml(l.error_kind || "error")})</span>`;
      const tokens = `${l.prompt_tokens || 0} / ${l.completion_tokens || 0}`;

      tr.innerHTML = `
        <td>${date}</td>
        <td><strong>${escapeHtml(l.provider)}</strong></td>
        <td><code>${escapeHtml(l.model || "default")}</code></td>
        <td>${statusBadge}</td>
        <td>${l.latency_ms} ms</td>
        <td>${tokens}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-danger">${err.message}</td></tr>`;
  }
}

async function saveSettings(e) {
  e.preventDefault();
  if (currentUser.role !== "SUPERADMIN") {
    toast("Only super administrators can change AI parameters.", { type: "warning" });
    return;
  }

  const high = parseFloat($("#th-high").value);
  const med = parseFloat($("#th-med").value);
  const low = parseFloat($("#th-low").value);
  if (!(high > med && med > low)) {
    toast("Thresholds must satisfy High > Medium > Low.", { type: "error" });
    return;
  }

  const body = {
    enabled: $("#ai-enabled").checked,
    provider: $("#ai-provider").value,
    model: $("#ai-model").value.trim(),
    temperature: parseFloat($("#ai-temp").value),
    max_response_tokens: parseInt($("#ai-tokens").value, 10),
    threshold_high: high,
    threshold_medium: med,
    threshold_low: low,
    fallback_message: $("#ai-fallback").value.trim(),
    system_prompt: $("#ai-prompt").value.trim(),
    history_turns: parseInt($("#ai-turns").value, 10),
    cache_seconds: parseInt($("#ai-cache").value, 10),
  };

  const btn = $("#btn-save-ai");
  btn.disabled = true;
  try {
    const updated = await apiRequest("/chatbot/settings/", {
      method: "PATCH",
      body,
    });
    toast("AI assistant settings updated and audited.", { type: "success" });
    $("#prompt-hash-badge").textContent = `Fingerprint: ${updated.prompt_fingerprint || "default"}`;
  } catch (err) {
    toast(err.message, { type: "error" });
  } finally {
    btn.disabled = false;
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function init() {
  initTheme($("[data-theme-toggle]"));
  $$("[data-icon]").forEach((n) => n.prepend(icon(n.dataset.icon)));
  setupDrawer();
  registerServiceWorker();

  const gate = $("#gate");
  let session;
  try {
    session = await apiRequest("/auth/session/");
  } catch (err) {
    gate.textContent = err.message;
    return;
  }
  if (!session.authenticated) {
    location.replace("/login?next=/admin/ai-settings");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to AI Assistant Settings.";
    return;
  }
  currentUser = session.user;
  gate.hidden = true;
  $("#view").hidden = false;

  if (currentUser.role === "SUPERADMIN") {
    $("#superadmin-note").hidden = false;
  } else {
    $("#btn-save-ai").disabled = true;
    $("#btn-save-ai").title = "Superadmin role required to update settings";
  }

  loadSettings();
  loadLogs();

  $("#ai-temp").addEventListener("input", (e) => {
    $("#temp-val").textContent = e.target.value;
  });
  $("#form-settings").addEventListener("submit", saveSettings);
}

init();
