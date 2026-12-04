import { apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN", "STAFF", "KNOWLEDGE_ADMIN", "LECTURER", "MODERATOR"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let currentUser = null;
let currentTicket = null;
let departments = [];

function statusBadge(status) {
  const map = {
    OPEN: ["Open", "badge-danger"],
    IN_PROGRESS: ["In Progress", "badge-pending"],
    WAITING_FOR_STUDENT: ["Waiting for Student", "badge-info"],
    RESOLVED: ["Resolved", "badge-published"],
    CLOSED: ["Closed", "badge-draft"],
  };
  const [label, cls] = map[status] || [status, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

function priorityBadge(priority) {
  const map = {
    URGENT: ["URGENT", "priority-urgent"],
    HIGH: ["HIGH", "priority-high"],
    NORMAL: ["NORMAL", "priority-normal"],
    LOW: ["LOW", "priority-low"],
  };
  const [label, cls] = map[priority] || [priority, "priority-normal"];
  return `<span class="badge ${cls}">${label}</span>`;
}

async function loadDepartments() {
  try {
    departments = await apiRequest("/support/departments/");
    const filterDept = $("#filter-dept");
    const detailDept = $("#detail-dept");
    filterDept.replaceChildren(new Option("All departments", ""));
    detailDept.replaceChildren();
    departments.forEach((d) => {
      filterDept.add(new Option(d.name, d.slug));
      detailDept.add(new Option(d.name, d.slug));
    });
  } catch (err) {
    console.error("Failed to load departments", err);
  }
}

async function loadTickets() {
  const tbody = $("#tickets-body");
  tbody.innerHTML = '<tr><td colspan="9" class="muted">Loading support queue…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#filter-q").value.trim();
  const status = $("#filter-status").value;
  const dept = $("#filter-dept").value;
  const priority = $("#filter-priority").value;
  const assigned = $("#filter-assigned").value;

  if (q) params.set("q", q);
  if (status) params.set("status", status);
  if (dept) params.set("department", dept);
  if (priority) params.set("priority", priority);
  if (assigned) params.set("assigned", assigned);

  try {
    const res = await apiRequest(`/support/tickets/?${params.toString()}`);
    const tickets = Array.isArray(res) ? res : res.results || [];
    if (!tickets.length) {
      tbody.innerHTML = '<tr><td colspan="9" class="muted">No tickets found matching filters.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    tickets.forEach((t) => {
      const tr = document.createElement("tr");
      const created = new Date(t.created_at).toLocaleDateString();
      const requester = t.requester_name || (t.requester ? t.requester.display_name : "Guest");
      const assignee = t.assigned_to ? t.assigned_to.display_name : "Unassigned";

      tr.innerHTML = `
        <td><strong>${escapeHtml(t.number)}</strong></td>
        <td>${escapeHtml(t.subject)}</td>
        <td>${escapeHtml(t.department ? t.department.name : "—")}</td>
        <td>${priorityBadge(t.priority)}</td>
        <td>${statusBadge(t.status)}</td>
        <td>${escapeHtml(requester)}</td>
        <td>${escapeHtml(assignee)}</td>
        <td>${created}</td>
        <td><button class="btn btn-primary btn-sm" data-action="open">Work Ticket</button></td>
      `;

      tr.querySelector('[data-action="open"]').addEventListener("click", () => openTicketDetail(t.public_id));
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="9" class="text-danger">${err.message}</td></tr>`;
  }
}

async function openTicketDetail(publicId) {
  try {
    const t = await apiRequest(`/support/tickets/${publicId}/`);
    currentTicket = t;

    $("#modal-ticket-number").textContent = `Ticket ${t.number}`;
    $("#modal-ticket-subject").textContent = t.subject;
    $("#detail-status").value = t.status;
    $("#detail-priority").value = t.priority;
    if (t.department) $("#detail-dept").value = t.department.slug;

    // Summary box
    const sumBox = $("#ticket-summary-box");
    if (t.system_summary) {
      sumBox.hidden = false;
      $("#ticket-summary-text").textContent = t.system_summary;
    } else {
      sumBox.hidden = true;
    }

    // Attached Chat Excerpt
    const chatBox = $("#ticket-chat-box");
    if (t.conversation_excerpt) {
      chatBox.hidden = false;
      $("#ticket-chat-excerpt").textContent = t.conversation_excerpt;
    } else {
      chatBox.hidden = true;
    }

    // Timeline / Comments
    renderTimeline(t.events || []);

    $("#modal-ticket").showModal();
  } catch (err) {
    toast(`Failed to load ticket: ${err.message}`, { type: "error" });
  }
}

function renderTimeline(events) {
  const container = $("#ticket-timeline");
  if (!events.length) {
    container.innerHTML = '<p class="muted">No history yet on this ticket.</p>';
    return;
  }
  container.innerHTML = "";
  events.forEach((ev) => {
    const div = document.createElement("div");
    const isInternal = Boolean(ev.internal);
    div.className = `timeline-item ${isInternal ? "internal" : "public"}`;
    const date = new Date(ev.created_at).toLocaleString();
    const actorName = ev.actor ? ev.actor.display_name : "System";
    const label = isInternal ? "🔒 Staff Note" : "💬 Public Message";

    div.innerHTML = `
      <div class="timeline-meta">
        <strong>${escapeHtml(actorName)} (${label})</strong>
        <span>${date}</span>
      </div>
      <p style="margin: 0; white-space: pre-wrap;">${escapeHtml(ev.body)}</p>
    `;
    container.appendChild(div);
  });
}

async function updateTicket(e) {
  e.preventDefault();
  const status = $("#detail-status").value;
  const priority = $("#detail-priority").value;
  const department = $("#detail-dept").value;

  try {
    const updated = await apiRequest(`/support/tickets/${currentTicket.public_id}/`, {
      method: "PATCH",
      body: { status, priority, department },
    });
    currentTicket = updated;
    toast("Ticket updated.", { type: "success" });
    loadTickets();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function assignToMe() {
  if (!currentUser) return;
  try {
    const updated = await apiRequest(`/support/tickets/${currentTicket.public_id}/`, {
      method: "PATCH",
      body: { assigned_to: currentUser.username },
    });
    currentTicket = updated;
    toast("Ticket assigned to you.", { type: "success" });
    loadTickets();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function submitReply(e) {
  e.preventDefault();
  const body = $("#reply-body").value.trim();
  const internal = $("#reply-internal").checked;
  if (!body) return;

  try {
    const updated = await apiRequest(`/support/tickets/${currentTicket.public_id}/comments/`, {
      method: "POST",
      body: { body, internal },
    });
    currentTicket = updated;
    renderTimeline(updated.events || []);
    $("#reply-body").value = "";
    toast(internal ? "Internal note added." : "Reply sent to requester.", { type: "success" });
    loadTickets();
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
    location.replace("/login?next=/admin/tickets");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to the Staff Support Queue.";
    return;
  }
  currentUser = session.user;
  gate.hidden = true;
  $("#view").hidden = false;

  await loadDepartments();
  loadTickets();

  $("#filter-q").addEventListener("input", debounce(loadTickets, 300));
  $("#filter-status").addEventListener("change", loadTickets);
  $("#filter-dept").addEventListener("change", loadTickets);
  $("#filter-priority").addEventListener("change", loadTickets);
  $("#filter-assigned").addEventListener("change", loadTickets);
  $("#btn-refresh").addEventListener("click", loadTickets);

  $("#form-ticket-update").addEventListener("submit", updateTicket);
  $("#btn-assign-me").addEventListener("click", assignToMe);
  $("#form-reply").addEventListener("submit", submitReply);

  $$("[data-close-modal]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog").close());
  });
}

init();
