import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let currentUser = null;
let currentSelectedUser = null;
let currentTab = "users";

function roleBadge(role) {
  const map = {
    SUPERADMIN: ["Superadmin", "badge-danger"],
    ADMIN: ["Admin", "badge-warning"],
    KNOWLEDGE_ADMIN: ["Knowledge Mgr", "badge-verified-status"],
    LECTURER: ["Lecturer", "badge-info"],
    STAFF: ["Staff", "badge-pending"],
    MODERATOR: ["Moderator", "badge-pending"],
    STUDENT: ["Student", "badge-draft"],
  };
  const [label, cls] = map[role] || [role, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

async function loadUsers() {
  const tbody = $("#users-body");
  tbody.innerHTML = '<tr><td colspan="7" class="muted">Loading users…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#user-q").value.trim();
  const role = $("#user-role").value;
  const active = $("#user-active").value;

  if (q) params.set("q", q);
  if (role) params.set("role", role);
  if (active) params.set("is_active", active);

  try {
    const res = await apiRequest(`/auth/users/?${params.toString()}`);
    const users = Array.isArray(res) ? res : res.results || [];
    if (!users.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">No users found.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    users.forEach((u) => {
      const tr = document.createElement("tr");
      const name = u.display_name || `${u.first_name} ${u.last_name}`.trim() || u.username;
      const joined = new Date(u.date_joined).toLocaleDateString();

      tr.innerHTML = `
        <td><strong>${escapeHtml(u.username)}</strong><br><span class="text-sm muted">${escapeHtml(name)}</span></td>
        <td>${escapeHtml(u.email)}</td>
        <td>${roleBadge(u.role)}</td>
        <td>${u.is_active ? '<span class="badge badge-published">Active</span>' : '<span class="badge badge-draft">Inactive</span>'}</td>
        <td>${u.email_verified ? "Yes" : '<span class="text-danger">No</span>'}</td>
        <td>${joined}</td>
        <td><button class="btn btn-ghost btn-sm" data-action="manage">Manage</button></td>
      `;

      tr.querySelector('[data-action="manage"]').addEventListener("click", () => openUserModal(u));
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-danger">${err.message}</td></tr>`;
  }
}

function openUserModal(u) {
  currentSelectedUser = u;
  $("#user-info-text").textContent = `Managing account: ${u.username} (${u.email})`;
  $("#edit-role").value = u.role;
  $("#edit-active").checked = Boolean(u.is_active);

  if (currentUser.role !== "SUPERADMIN") {
    $("#btn-save-user").disabled = true;
    $("#btn-save-user").title = "Superadmin role required to change user roles.";
  } else {
    $("#btn-save-user").disabled = false;
  }

  $("#modal-user").showModal();
}

async function saveUser(e) {
  e.preventDefault();
  if (currentUser.role !== "SUPERADMIN") {
    toast("Only super administrators can change user roles.", { type: "warning" });
    return;
  }

  const role = $("#edit-role").value;
  const is_active = $("#edit-active").checked;

  try {
    await apiRequest(`/auth/users/${currentSelectedUser.id}/`, {
      method: "PATCH",
      body: { role, is_active },
    });
    toast(`User ${currentSelectedUser.username} updated.`, { type: "success" });
    $("#modal-user").close();
    loadUsers();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function loadAudit() {
  const tbody = $("#audit-body");
  tbody.innerHTML = '<tr><td colspan="6" class="muted">Loading audit log…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#audit-q").value.trim();
  const action = $("#audit-action").value;

  if (q) params.set("q", q);
  if (action) params.set("action", action);

  try {
    const res = await apiRequest(`/auth/audit-logs/?${params.toString()}`);
    const logs = Array.isArray(res) ? res : res.results || [];
    if (!logs.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">No audit records found.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    logs.forEach((a) => {
      const tr = document.createElement("tr");
      const date = new Date(a.created_at).toLocaleString();
      const details = a.reason || JSON.stringify(a.new || a.previous || {});

      tr.innerHTML = `
        <td>${date}</td>
        <td><strong>${escapeHtml(a.actor_name || a.actor_username || "System")}</strong></td>
        <td><code>${escapeHtml(a.action)}</code></td>
        <td>${escapeHtml(a.object_type || "—")} ${escapeHtml(a.object_id || "")}</td>
        <td class="text-sm">${escapeHtml(details)}</td>
        <td><code>${escapeHtml(a.ip_address || "—")}</code></td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-danger">${err.message}</td></tr>`;
  }
}

async function loadConversations() {
  const tbody = $("#conv-body");
  tbody.innerHTML = '<tr><td colspan="6" class="muted">Loading conversations…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#conv-q").value.trim();
  const lang = $("#conv-lang").value;

  if (q) params.set("q", q);
  if (lang) params.set("language", lang);

  try {
    const res = await apiRequest(`/chat/admin/sessions/?${params.toString()}`);
    const sessions = Array.isArray(res) ? res : res.results || [];
    if (!sessions.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="muted">No active conversations found.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    sessions.forEach((s) => {
      const tr = document.createElement("tr");
      const lastActive = s.last_message_at ? new Date(s.last_message_at).toLocaleTimeString() : "—";
      tr.innerHTML = `
        <td><strong>${escapeHtml(s.title || "Untitled Conversation")}</strong></td>
        <td>${escapeHtml(s.category || "general")}</td>
        <td>${(s.language || "en").toUpperCase()}</td>
        <td><span class="badge badge-info">${s.message_count || 0} messages</span></td>
        <td>${lastActive}</td>
        <td><button class="btn btn-ghost btn-sm" data-action="inspect">Inspect</button></td>
      `;
      tr.querySelector('[data-action="inspect"]').addEventListener("click", () => inspectConversation(s.public_id));
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="text-danger">${err.message}</td></tr>`;
  }
}

async function inspectConversation(publicId) {
  try {
    const res = await apiRequest(`/chat/admin/sessions/${publicId}/`);
    const session = res.session;
    const messages = res.messages || [];

    $("#conv-title").textContent = session.title || "Conversation Detail";
    const box = $("#conv-messages");
    box.innerHTML = "";

    messages.forEach((m) => {
      const isUser = m.sender === "USER";
      const div = document.createElement("div");
      div.className = `timeline-item ${isUser ? "public" : ""}`;
      div.innerHTML = `
        <div class="timeline-meta">
          <strong>${isUser ? "👤 Student" : "🤖 KU AI"}</strong>
          <span>${new Date(m.created_at).toLocaleTimeString()}</span>
        </div>
        <p style="white-space: pre-wrap; margin: 0;">${escapeHtml(m.content)}</p>
        ${!isUser && m.confidence_band ? `<span class="badge badge-draft mt-2">${m.confidence_band} support</span>` : ""}
      `;
      box.appendChild(div);
    });

    $("#modal-conv").showModal();
  } catch (err) {
    toast(`Failed to load conversation: ${err.message}`, { type: "error" });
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

function switchTab(tab) {
  currentTab = tab;
  $("#tab-users").setAttribute("aria-selected", tab === "users");
  $("#tab-audit").setAttribute("aria-selected", tab === "audit");
  $("#tab-conversations").setAttribute("aria-selected", tab === "conversations");

  $("#panel-users").hidden = tab !== "users";
  $("#panel-audit").hidden = tab !== "audit";
  $("#panel-conversations").hidden = tab !== "conversations";

  if (tab === "users") loadUsers();
  else if (tab === "audit") loadAudit();
  else if (tab === "conversations") loadConversations();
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
    location.replace("/login?next=/admin/users");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to User & Governance Administration.";
    return;
  }
  currentUser = session.user;
  gate.hidden = true;
  $("#view").hidden = false;

  loadUsers();

  $("#tab-users").addEventListener("click", () => switchTab("users"));
  $("#tab-audit").addEventListener("click", () => switchTab("audit"));
  $("#tab-conversations").addEventListener("click", () => switchTab("conversations"));

  $("#user-q").addEventListener("input", debounce(loadUsers, 300));
  $("#user-role").addEventListener("change", loadUsers);
  $("#user-active").addEventListener("change", loadUsers);

  $("#audit-q").addEventListener("input", debounce(loadAudit, 300));
  $("#audit-action").addEventListener("change", loadAudit);

  $("#conv-q").addEventListener("input", debounce(loadConversations, 300));
  $("#conv-lang").addEventListener("change", loadConversations);

  $("#btn-refresh").addEventListener("click", () => switchTab(currentTab));
  $("#form-user").addEventListener("submit", saveUser);

  $$("[data-close-modal]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog").close());
  });
}

init();
