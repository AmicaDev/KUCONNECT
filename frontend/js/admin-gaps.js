import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN", "KNOWLEDGE_ADMIN", "STAFF"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let currentGap = null;

function statusBadge(status) {
  const map = {
    NEW: ["New", "badge-danger"],
    UNDER_REVIEW: ["Under Review", "badge-pending"],
    RESOLVED: ["Resolved", "badge-published"],
    IGNORED: ["Ignored", "badge-draft"],
  };
  const [label, cls] = map[status] || [status, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

async function loadGaps() {
  const tbody = $("#gaps-body");
  tbody.innerHTML = '<tr><td colspan="7" class="muted">Loading knowledge gaps…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#filter-q").value.trim();
  const status = $("#filter-status").value;
  const lang = $("#filter-lang").value;
  const ordering = $("#filter-ordering").value;

  if (q) params.set("q", q);
  if (status) params.set("status", status);
  if (lang) params.set("language", lang);
  if (ordering) params.set("ordering", ordering);

  try {
    const res = await apiRequest(`/knowledge/gaps/?${params.toString()}`);
    const gaps = Array.isArray(res) ? res : res.results || [];
    if (!gaps.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">No knowledge gaps found. Nice!</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    gaps.forEach((g) => {
      const tr = document.createElement("tr");
      const lastAsked = g.last_asked ? new Date(g.last_asked).toLocaleDateString() : "—";
      tr.innerHTML = `
        <td><strong>${escapeHtml(g.question)}</strong></td>
        <td><span class="badge badge-info">${g.occurrences}x</span></td>
        <td><code>${escapeHtml(g.category_hint || "general")}</code></td>
        <td>${g.language.toUpperCase()}</td>
        <td>${lastAsked}</td>
        <td>${statusBadge(g.status)}</td>
        <td class="actions">
          <button class="btn btn-ghost btn-sm" data-action="review">Review</button>
          <button class="btn btn-primary btn-sm" data-action="draft-faq">Create FAQ Draft</button>
        </td>
      `;

      tr.querySelector('[data-action="review"]').addEventListener("click", () => openReviewModal(g));
      tr.querySelector('[data-action="draft-faq"]').addEventListener("click", () => createFAQDraft(g));
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-danger">${err.message}</td></tr>`;
  }
}

function openReviewModal(gap) {
  currentGap = gap;
  $("#review-question").textContent = gap.question;
  $("#review-status").value = gap.status;
  $("#review-notes").value = gap.notes || "";
  $("#modal-review").showModal();
}

async function saveReview(e) {
  e.preventDefault();
  const status = $("#review-status").value;
  const notes = $("#review-notes").value.trim();
  try {
    await apiRequest(`/knowledge/gaps/${currentGap.public_id}/review/`, {
      method: "PATCH",
      body: { status, notes },
    });
    toast("Gap review updated.", { type: "success" });
    $("#modal-review").close();
    loadGaps();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function createFAQDraft(gap) {
  try {
    await apiRequest(`/knowledge/gaps/${gap.public_id}/create-faq/`, {
      method: "POST",
      body: { category: gap.category_hint || "general" },
    });
    toast("Draft FAQ created with placeholder ready to edit.", { type: "success" });
    loadGaps();
  } catch (err) {
    toast(err.message, { type: "error" });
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

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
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
    location.replace("/login?next=/admin/gaps");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to Knowledge Gaps.";
    return;
  }
  gate.hidden = true;
  $("#view").hidden = false;

  loadGaps();

  $("#filter-q").addEventListener("input", debounce(loadGaps, 300));
  $("#filter-status").addEventListener("change", loadGaps);
  $("#filter-lang").addEventListener("change", loadGaps);
  $("#filter-ordering").addEventListener("change", loadGaps);
  $("#btn-refresh").addEventListener("click", loadGaps);
  $("#form-review").addEventListener("submit", saveReview);

  $$("[data-close-modal]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog").close());
  });
}

init();
