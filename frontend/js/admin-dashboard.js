import { ApiError, apiRequest } from "./api.js";
import { barChart, lineChart, rankedBars } from "./charts.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN", "KNOWLEDGE_ADMIN"];
const $ = (s) => document.querySelector(s);
const make = (tag, className, text) => { const n = document.createElement(tag); if (className) n.className = className; if (text !== undefined) n.textContent = text; return n; };
const pct = (v) => (v === null || v === undefined ? "\u2014" : (v * 100).toFixed(1) + "%");
const num = (v) => (v === null || v === undefined ? "\u2014" : new Intl.NumberFormat("en-GB").format(v));
const secs = (v) => (v === null || v === undefined ? "\u2014" : v < 60 ? v.toFixed(1) + " s" : (v / 60).toFixed(1) + " min");
const when = (iso) => new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }).format(new Date(iso));
const days = () => $("#period").value;

function facts(container, rows) {
  const dl = make("dl", "facts");
  rows.forEach(([k, v]) => { const d = make("div"); d.append(make("dt", "", k), make("dd", "", v)); dl.append(d); });
  container.replaceChildren(dl);
}

function table(container, headers, rows, empty) {
  if (!rows.length) { container.replaceChildren(make("p", "muted", empty)); return; }
  const wrap = make("div", "table-wrap"), t = make("table"), head = make("tr");
  headers.forEach((h) => head.append(make("th", "", h))); t.append(head);
  rows.forEach((r) => { const tr = make("tr"); r.forEach((c) => tr.append(make("td", "", String(c)))); t.append(tr); });
  wrap.append(t); container.replaceChildren(wrap);
}

// Each panel loads on its own: one failure never blanks the page.
async function load(path, targets, render) {
  targets.forEach((id) => { const el = $("#" + id); el.replaceChildren(make("div", "skeleton")); el.firstChild.style.height = "4rem"; });
  try {
    render(await apiRequest(`/analytics/${path}/?days=${days()}`));
  } catch (error) {
    targets.forEach((id) => {
      const box = make("div", "failed"); box.setAttribute("role", "alert");
      box.append(make("span", "", error instanceof ApiError && error.status ? error.message : "Could not load this section."));
      const retry = make("button", "btn btn-ghost", "Try again"); retry.type = "button";
      retry.addEventListener("click", () => load(path, targets, render));
      box.append(retry); $("#" + id).replaceChildren(box);
    });
  }
}

const KPIS = (k) => [
  ["Conversations", num(k.conversations), `${num(k.conversations_today)} today`, null],
  ["Questions", num(k.questions), `${num(k.questions_today)} today`, null],
  ["AI resolution rate", pct(k.resolution_rate), `${num(k.answered)} of ${num(k.answer_attempts)} answers`, "resolution_rate"],
  ["Helpful rate", pct(k.helpful_rate), `${num(k.thumbs_up)} up, ${num(k.thumbs_down)} down`, "helpful_rate"],
  ["Escalation rate", pct(k.escalation_rate), `${num(k.escalation_offers)} hand-over offers`, "escalation_rate"],
  ["Unanswered", num(k.unanswered), "low or no verified support", "unanswered"],
  ["Open knowledge gaps", num(k.open_gaps), "to fill with verified answers", null],
  ["Open tickets", num(k.open_tickets), `${num(k.tickets_created)} created`, null],
  ["Average response", secs(k.avg_response_seconds), "question to answer", "avg_response_seconds"],
  ["Active users", num(k.active_users), `${num(k.active_guests)} guests`, null],
  ["AI provider failures", num(k.provider_failures), "calls that failed", null],
];

function renderOverview(d) {
  const defs = d.definitions, grid = $("#kpis"); grid.replaceChildren();
  KPIS(d.kpis).forEach(([label, value, sub, def]) => {
    const card = make("div", "glass kpi"); if (def) card.title = defs[def];
    card.append(make("span", "kpi-label", label), make("span", "kpi-value", value), make("span", "kpi-sub", sub)); grid.append(card);
  });
  lineChart($("#chart-conversations"), d.series.conversations, { title: "Conversations per day" });
  barChart($("#chart-hours"), d.series.hourly_questions, [...Array(24).keys()].map((h) => `${h}h`), { title: "Questions by hour of day" });
  const a = d.breakdowns.ai_vs_staff;
  rankedBars($("#chart-ai-staff"), [{ label: "Answered by AI", count: a.answered_by_ai }, { label: "Handed to staff", count: a.handed_to_staff }, { label: "Unanswered", count: a.unanswered }]);
  rankedBars($("#chart-feedback"), d.breakdowns.feedback_reasons, { empty: "No negative feedback in this period." });
  rankedBars($("#chart-categories"), d.breakdowns.categories, { empty: "No conversations in this period." });
  rankedBars($("#chart-languages"), d.breakdowns.languages, { empty: "No questions in this period." });
}

function renderQuestions(d) {
  rankedBars($("#topics"), d.most_asked_answered.map((t) => ({ label: t.topic, count: t.count })), { empty: "No answered questions yet." });
  rankedBars($("#gaps"), d.top_gaps.map((g) => ({ label: g.question, count: g.count })), { empty: "No open gaps. Nice." });
}

const renderHealth = (d) => facts($("#health"), [
  ["Public now", num(d.public_now)], ["Published", num(d.by_status.PUBLISHED)], ["Verified, unpublished", num(d.by_status.VERIFIED)],
  ["Pending review", num(d.by_status.PENDING_REVIEW)], ["Drafts", num(d.by_status.DRAFT)], ["Expired", num(d.by_status.EXPIRED)],
  ["Due for review in 30 days", num(d.due_for_review_30_days)], ["Open gaps (new / in review)", `${num(d.gaps.new)} / ${num(d.gaps.under_review)}`],
  ["Weakest area", d.most_problematic_area || "\u2014"], ["Most requested missing", d.most_requested_missing || "\u2014"],
]);

function renderAI(d) {
  const box = $("#ai"), top = make("div"), tbl = make("div");
  facts(top, [["Resolution rate", pct(d.resolution_rate)], ["Helpful rate", pct(d.helpful_rate)], ["Unanswered rate", pct(d.unanswered_rate)],
    ["Escalation rate", pct(d.escalation_rate)], ["Negative feedback", num(d.negative_feedback)], ["Average response", secs(d.avg_response_seconds)],
    ["Answers served from record text after a fault", num(d.degraded_answers)], ["Model answers replaced (unsupported facts)", num(d.grounding_replacements)]]);
  table(tbl, ["Provider", "Calls", "Failures", "Failure rate", "Avg latency", "Tokens in / out"],
    d.providers.map((p) => [p.provider, num(p.calls), num(p.failures), pct(p.failure_rate), p.avg_latency_ms === null ? "\u2014" : p.avg_latency_ms + " ms", `${num(p.prompt_tokens)} / ${num(p.completion_tokens)}`]),
    "No AI provider calls in this period.");
  box.replaceChildren(top, tbl);
}

function renderTickets(d) {
  const box = $("#tickets"), top = make("div"), list = make("div");
  facts(top, [["Open", num(d.open)], ["Unassigned", num(d.open_unassigned)], ["Urgent", num(d.open_urgent)],
    ["Average age of open tickets", d.avg_open_age_hours === null ? "\u2014" : d.avg_open_age_hours + " h"], ["Created in period", num(d.created_in_period)]]);
  rankedBars(list, d.open_by_department.map((x) => ({ label: x.department, count: x.count })), { empty: "No open tickets." });
  box.replaceChildren(top, list);
}

function renderRecent(d) {
  const box = $("#recent"), top = make("p", "", `${d.active_last_15_minutes} conversation(s) active in the last 15 minutes.`), tbl = make("div");
  table(tbl, ["Last activity", "Category", "Language", "Messages", "Last answer", "Signed in"],
    d.recent.map((r) => [when(r.last_activity), r.category, r.language, r.messages, r.last_band || "\u2014", r.signed_in ? "yes" : "guest"]), "No conversations yet.");
  box.replaceChildren(top, tbl);
}

function loadAll() {
  $("#refresh").disabled = true;
  Promise.allSettled([
    load("overview", ["kpis", "chart-conversations", "chart-hours", "chart-ai-staff", "chart-feedback", "chart-categories", "chart-languages"], renderOverview),
    load("questions", ["topics", "gaps"], renderQuestions),
    load("knowledge-health", ["health"], renderHealth),
    load("ai-performance", ["ai"], renderAI),
    load("tickets", ["tickets"], renderTickets),
    load("chats", ["recent"], renderRecent),
  ]).then(() => { $("#refresh").disabled = false; });
}

async function init() {
  initTheme($("[data-theme-toggle]"));
  document.querySelectorAll("[data-icon]").forEach((n) => n.prepend(icon(n.dataset.icon)));
  setupDrawer(); registerServiceWorker();
  const gate = $("#gate");
  let session;
  try { session = await apiRequest("/auth/session/"); }
  catch (error) { gate.textContent = error.message; return; }
  if (!session.authenticated) { location.replace("/login?next=/admin/dashboard"); return; }
  if (!ALLOWED.includes(session.user.role)) { gate.textContent = "You do not have access to the dashboard. It is for administrators and knowledge managers."; return; }
  gate.hidden = true; $("#dash").hidden = false;
  $("#period").addEventListener("change", loadAll);
  $("#refresh").addEventListener("click", loadAll);
  loadAll();
}
init();
