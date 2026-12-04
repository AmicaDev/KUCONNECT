import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN", "KNOWLEDGE_ADMIN"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

function reasonBadge(reason) {
  const map = {
    INCORRECT: ["Incorrect", "badge-danger"],
    OUTDATED: ["Outdated", "badge-warning"],
    INCOMPLETE: ["Incomplete", "badge-pending"],
    NOT_RELEVANT: ["Not Relevant", "badge-draft"],
    DIDNT_UNDERSTAND: ["Didn't Understand", "badge-info"],
    OTHER: ["Other", "badge-draft"],
  };
  const [label, cls] = map[reason] || [reason, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

function bandBadge(band) {
  const map = {
    high: ["High Support", "badge-published"],
    medium: ["Medium Support", "badge-warning"],
    low: ["Low Support", "badge-danger"],
    none: ["No Support", "badge-draft"],
  };
  const [label, cls] = map[band] || [band || "none", "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

async function loadFeedback() {
  const container = $("#feedback-list");
  container.innerHTML = '<p class="muted">Loading feedback…</p>';

  const reason = $("#filter-reason").value;
  const endpoint = reason ? `/feedback/review/?reason=${encodeURIComponent(reason)}` : "/feedback/review/";

  try {
    const res = await apiRequest(endpoint);
    const items = Array.isArray(res) ? res : res.results || [];
    if (!items.length) {
      container.innerHTML = '<div class="state"><p class="muted">No negative feedback reported in this view. Great job!</p></div>';
      return;
    }
    container.innerHTML = "";
    items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "card glass timeline-item mb-4";
      const date = new Date(item.created_at).toLocaleString();

      const sourcesHtml = (item.sources || []).map((s) => `
        <span class="badge badge-draft">${escapeHtml(s.title || "Record")} (${escapeHtml(s.department || "Office")})</span>
      `).join(" ");

      card.innerHTML = `
        <div class="timeline-meta">
          <div class="flex items-center gap-2">
            ${reasonBadge(item.reason)}
            ${bandBadge(item.band)}
          </div>
          <span>${date}</span>
        </div>
        <div class="mb-3">
          <strong>Question:</strong>
          <p class="mt-1" style="white-space: pre-wrap;">${escapeHtml(item.question || "—")}</p>
        </div>
        <div class="mb-3">
          <strong>Answer given by assistant:</strong>
          <div class="code-preview mt-1">${escapeHtml(item.answer || "")}</div>
        </div>
        ${item.comment ? `
          <div class="mb-3">
            <strong>Student's comment:</strong>
            <p class="mt-1 text-sm italic" style="color: var(--warning);">${escapeHtml(item.comment)}</p>
          </div>
        ` : ""}
        ${item.sources && item.sources.length ? `
          <div class="mt-3">
            <strong>Sources used:</strong>
            <div class="mt-1">${sourcesHtml}</div>
          </div>
        ` : ""}
        <div class="mt-3 flex justify-between">
          <a class="btn btn-ghost btn-sm" href="/admin/knowledge">Check Knowledge Base</a>
        </div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="state state-error"><p>${err.message}</p></div>`;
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
    location.replace("/login?next=/admin/feedback");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to Feedback Review.";
    return;
  }
  gate.hidden = true;
  $("#view").hidden = false;

  loadFeedback();
  $("#filter-reason").addEventListener("change", loadFeedback);
  $("#btn-refresh").addEventListener("click", loadFeedback);
}

init();
