// "My support requests": list, read and reply. Signed-in users only.
import { ApiError, apiRequest } from "./api.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { openTicketDialog } from "./support.js";
import { toast } from "./ui.js";

const $ = (s) => document.querySelector(s);
const make = (tag, className, text) => { const n = document.createElement(tag); if (className) n.className = className; if (text !== undefined) n.textContent = text; return n; };
const date = (iso) => new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(iso));
const STATUS = { OPEN: "Open", IN_PROGRESS: "In progress", WAITING_FOR_STUDENT: "Waiting for you", RESOLVED: "Resolved", CLOSED: "Closed" };
const view = $("#view"), status = $("#status");

function badge(ticketStatus) {
  const b = make("span", "badge " + (ticketStatus === "RESOLVED" || ticketStatus === "CLOSED" ? "badge-success" : ticketStatus === "WAITING_FOR_STUDENT" ? "badge-warning" : ""), STATUS[ticketStatus] || ticketStatus);
  return b;
}

async function showList() {
  history.replaceState(null, "", location.pathname);
  view.replaceChildren();
  const head = make("div", "page-header");
  head.append(make("h1", "", "My support requests"));
  const add = make("button", "btn btn-primary", "New request"); add.type = "button";
  add.addEventListener("click", () => openTicketDialog({}));
  head.append(add);
  const list = make("div", "ticket-list");
  view.append(head, list);
  try {
    const data = await apiRequest("/support/tickets/");
    if (!data.results.length) list.append(make("p", "muted", "You have no requests yet. Use New request, or ask KU AI and choose Contact KU support."));
    data.results.forEach((t) => {
      const row = make("button", "ticket-row"); row.type = "button";
      const top = make("span", "ticket-top"); top.append(make("strong", "", t.number), badge(t.status));
      row.append(top, make("span", "", t.subject), make("span", "muted", `${t.department.name} \u00b7 ${date(t.created_at)}`));
      row.addEventListener("click", () => showTicket(t.public_id));
      list.append(row);
    });
  } catch (error) { list.append(make("p", "error-text", error.message)); }
}

async function showTicket(id) {
  history.replaceState(null, "", "?t=" + id);
  view.replaceChildren();
  let t;
  try { t = await apiRequest(`/support/tickets/${id}/`); }
  catch (error) { toast(error.status === 404 ? "That request was not found." : error.message, { type: "error" }); return showList(); }
  const back = make("button", "btn btn-ghost", "\u2190 All requests"); back.type = "button"; back.addEventListener("click", showList);
  const head = make("div", "page-header"); head.append(make("h1", "", t.number), badge(t.status));
  const meta = make("p", "muted", `${t.subject} \u00b7 ${t.department.name} \u00b7 sent ${date(t.created_at)}`);
  const body = make("p", "ticket-body", t.description);
  const timeline = make("ol", "timeline");
  t.events.forEach((e) => {
    if (e.kind === "COMMENT") { const li = make("li", e.actor === "You" ? "mine" : "theirs"); li.append(make("strong", "", e.actor), make("p", "", e.body), make("span", "muted", date(e.created_at))); timeline.append(li); }
    else if (e.kind === "STATUS") { const li = make("li", "system"); li.append(make("span", "muted", `${date(e.created_at)}: status is now ${STATUS[e.data.to] || e.data.to}`)); timeline.append(li); }
  });
  view.append(back, head, meta, body, timeline);
  if (t.status === "CLOSED") { view.append(make("p", "muted", "This request is closed. Start a new request if you still need help.")); return; }
  const form = make("form", "reply"); form.noValidate = true;
  const label = make("label", "visually-hidden", "Your reply"); label.htmlFor = "reply";
  const box = make("textarea", "textarea"); box.id = "reply"; box.rows = 3; box.maxLength = 4000; box.placeholder = "Write a reply";
  const send = make("button", "btn btn-primary", "Send reply"); send.type = "submit";
  const err = make("p", "error-text"); err.setAttribute("role", "alert");
  form.append(label, box, err, send);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!box.value.trim()) { err.textContent = "Write something first."; return; }
    send.disabled = true; err.textContent = "";
    try { await apiRequest(`/support/tickets/${id}/comments/`, { method: "POST", body: { body: box.value } }); await showTicket(id); }
    catch (error) { err.textContent = error instanceof ApiError && error.errors[0] ? error.errors[0].detail : error.message; send.disabled = false; }
  });
  view.append(form);
}

async function init() {
  initTheme($("[data-theme-toggle]"));
  registerServiceWorker();
  try {
    const session = await apiRequest("/auth/session/");
    if (!session.authenticated) { location.replace("/login?next=/support"); return; }
  } catch (error) { status.textContent = error.message; return; }
  status.hidden = true;
  const id = new URLSearchParams(location.search).get("t");
  id ? showTicket(id) : showList();
}
init();
