import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { renderNav } from "./nav.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let currentUser = null;
let currentTab = "notifs";

function categoryBadge(category) {
  const map = {
    ANNOUNCEMENT: ["Announcement", "badge-warning"],
    TICKET: ["Support Ticket", "badge-info"],
    ACADEMIC: ["Academic Notice", "badge-verified-status"],
    SOCIAL: ["Community", "badge-published"],
    SYSTEM: ["System Alert", "badge-draft"],
  };
  const [label, cls] = map[category] || [category, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

function priorityBadge(priority) {
  return priority === "URGENT"
    ? '<span class="badge priority-urgent">URGENT ALERT</span>'
    : '<span class="badge badge-published">Official</span>';
}

async function updateUnreadCount() {
  if (!currentUser) return;
  try {
    const res = await apiRequest("/notifications/unread-count/");
    const count = res.unread_count || 0;
    const dot = $("#unread-dot");
    if (dot) {
      if (count > 0) {
        dot.textContent = count > 99 ? "99+" : String(count);
        dot.style.display = "inline-block";
      } else {
        dot.style.display = "none";
      }
    }
  } catch (err) {
    // Non-blocking
  }
}

async function loadNotifications() {
  const container = $("#notifs-list");
  if (!currentUser) {
    container.innerHTML = `
      <div class="card glass state">
        <p>Please <a href="/login?next=/notifications">sign in</a> to view your personal notifications.</p>
      </div>
    `;
    return;
  }
  container.innerHTML = '<p class="muted">Loading notifications…</p>';
  try {
    const res = await apiRequest("/notifications/");
    const list = Array.isArray(res) ? res : res.results || [];
    if (!list.length) {
      container.innerHTML = '<div class="state"><p class="muted">No notifications yet. You are all caught up!</p></div>';
      return;
    }
    container.innerHTML = "";
    list.forEach((n) => {
      const card = document.createElement("div");
      card.className = `card glass timeline-item mb-3 ${n.is_read ? "" : "public"}`;
      card.style.cursor = "pointer";
      const date = new Date(n.created_at).toLocaleString();

      card.innerHTML = `
        <div class="timeline-meta">
          <div class="flex items-center gap-2">
            ${categoryBadge(n.category)}
            ${!n.is_read ? '<span class="badge badge-danger">New</span>' : ""}
          </div>
          <span>${date}</span>
        </div>
        <h3 style="margin: 0.25rem 0 0.5rem 0; font-size: var(--text-base);">${escapeHtml(n.title)}</h3>
        <p class="text-sm muted" style="margin: 0; white-space: pre-wrap;">${escapeHtml(n.message)}</p>
        ${n.link ? `<div class="mt-2"><span class="btn btn-ghost btn-sm">View details &rarr;</span></div>` : ""}
      `;

      card.addEventListener("click", async () => {
        if (!n.is_read) {
          try {
            await apiRequest(`/notifications/${n.id}/read/`, { method: "POST" });
            n.is_read = true;
            card.classList.remove("public");
            updateUnreadCount();
          } catch (e) {}
        }
        if (n.link) location.href = n.link;
      });

      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="state state-error"><p>${err.message}</p></div>`;
  }
}

async function loadAnnouncements() {
  const container = $("#announcements-list");
  container.innerHTML = '<p class="muted">Loading campus announcements…</p>';
  try {
    const res = await apiRequest("/notifications/announcements/");
    const list = Array.isArray(res) ? res : res.results || [];
    if (!list.length) {
      container.innerHTML = '<div class="state"><p class="muted">No active announcements at this time.</p></div>';
      return;
    }
    container.innerHTML = "";
    list.forEach((a) => {
      const card = document.createElement("article");
      card.className = "card glass mb-4";
      const date = new Date(a.published_at).toLocaleDateString();
      card.innerHTML = `
        <div class="timeline-meta mb-2">
          <div class="flex items-center gap-2">
            ${priorityBadge(a.priority)}
            <span class="badge badge-draft">${escapeHtml(a.audience)}</span>
            ${a.campus ? `<span class="badge badge-draft">${escapeHtml(a.campus)}</span>` : ""}
          </div>
          <span>${date}</span>
        </div>
        <h2 style="margin: 0 0 0.5rem 0; font-size: var(--text-lg);">${escapeHtml(a.title)}</h2>
        <div class="text-base" style="white-space: pre-wrap; line-height: 1.6;">${escapeHtml(a.body)}</div>
        <div class="mt-3 text-sm muted">Issued by: ${escapeHtml(a.author_name || "Kampala University Administration")}</div>
      `;
      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="state state-error"><p>${err.message}</p></div>`;
  }
}

async function loadWhatsNew() {
  const container = $("#whats-new-list");
  container.innerHTML = '<p class="muted">Loading release notes…</p>';
  try {
    const res = await apiRequest("/notifications/whats-new/");
    const list = Array.isArray(res) ? res : res.results || [];
    if (!list.length) {
      // Show default release highlights if database table has not been populated yet
      container.innerHTML = `
        <article class="card glass mb-4">
          <div class="timeline-meta mb-2">
            <span class="badge badge-published">v2.1.0 Current Release</span>
            <span>November 2026</span>
          </div>
          <h2 style="margin: 0 0 0.5rem 0;">Phase 9 & 10 Production Suite Live</h2>
          <p>We've launched complete institutional administrative governance, support queues, and student privacy controls under Uganda's Data Protection and Privacy Act 2019.</p>
          <div class="flex flex-wrap gap-2 mt-3">
            <span class="badge badge-info">Verified Knowledge Base</span>
            <span class="badge badge-info">Staff Support Handovers</span>
            <span class="badge badge-info">Campus Notifications</span>
            <span class="badge badge-info">Audit Trail</span>
          </div>
        </article>
      `;
      return;
    }
    container.innerHTML = "";
    list.forEach((rel) => {
      const card = document.createElement("article");
      card.className = "card glass mb-4";
      const date = new Date(rel.released_at).toLocaleDateString();
      const highlightsHtml = (rel.highlights || []).map((h) => `<span class="badge badge-info">${escapeHtml(typeof h === "string" ? h : h.title || "")}</span>`).join(" ");

      card.innerHTML = `
        <div class="timeline-meta mb-2">
          <span class="badge badge-published">${escapeHtml(rel.version)}</span>
          <span>${date}</span>
        </div>
        <h2 style="margin: 0 0 0.5rem 0;">${escapeHtml(rel.title)}</h2>
        <p style="white-space: pre-wrap; line-height: 1.6;">${escapeHtml(rel.summary)}</p>
        ${highlightsHtml ? `<div class="flex flex-wrap gap-2 mt-3">${highlightsHtml}</div>` : ""}
      `;
      container.appendChild(card);
    });
  } catch (err) {
    container.innerHTML = `<div class="state state-error"><p>${err.message}</p></div>`;
  }
}

async function markAllRead() {
  if (!currentUser) return;
  try {
    await apiRequest("/notifications/read-all/", { method: "POST" });
    toast("All notifications marked as read.", { type: "success" });
    loadNotifications();
    updateUnreadCount();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function postAnnouncement(e) {
  e.preventDefault();
  const body = {
    title: $("#ann-title").value.trim(),
    body: $("#ann-body").value.trim(),
    audience: $("#ann-audience").value,
    priority: $("#ann-priority").value,
    campus: $("#ann-campus").value.trim(),
  };

  try {
    await apiRequest("/notifications/announcements/", {
      method: "POST",
      body,
    });
    toast("Campus announcement published.", { type: "success" });
    $("#modal-announcement").close();
    $("#form-announcement").reset();
    switchTab("announcements");
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

function switchTab(tab) {
  currentTab = tab;
  $("#tab-notifs").setAttribute("aria-selected", tab === "notifs");
  $("#tab-announcements").setAttribute("aria-selected", tab === "announcements");
  $("#tab-whats-new").setAttribute("aria-selected", tab === "whats-new");

  $("#panel-notifs").hidden = tab !== "notifs";
  $("#panel-announcements").hidden = tab !== "announcements";
  $("#panel-whats-new").hidden = tab !== "whats-new";

  if (tab === "notifs") loadNotifications();
  else if (tab === "announcements") loadAnnouncements();
  else if (tab === "whats-new") loadWhatsNew();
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
  renderNav($("#sidebar-nav"), $("#bottom-nav"));

  try {
    const session = await apiRequest("/auth/session/");
    if (session.authenticated) {
      currentUser = session.user;
      const isStaff = ["SUPERADMIN", "ADMIN", "STAFF", "KNOWLEDGE_ADMIN", "LECTURER"].includes(currentUser.role);
      if (isStaff) {
        $("#btn-new-announcement").hidden = false;
        $("#btn-new-announcement").addEventListener("click", () => $("#modal-announcement").showModal());
      }
      updateUnreadCount();
    }
  } catch (err) {}

  switchTab("notifs");

  $("#tab-notifs").addEventListener("click", () => switchTab("notifs"));
  $("#tab-announcements").addEventListener("click", () => switchTab("announcements"));
  $("#tab-whats-new").addEventListener("click", () => switchTab("whats-new"));

  $("#btn-mark-all").addEventListener("click", markAllRead);
  $("#form-announcement").addEventListener("submit", postAnnouncement);

  $$("[data-close-modal]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog").close());
  });
}

init();
