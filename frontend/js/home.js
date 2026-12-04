import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";

const DEMO_HOME = {
  greeting: "Welcome back, Kampala University Student!",
  announcements: [
    {
      id: 1,
      title: "Semester 2 Course Registration Deadline Extended",
      body: "The academic registrar announces an extension of the course registration deadline to Friday, 28 February 2025.",
      priority: "HIGH",
      created_at: new Date(Date.now() - 1000 * 60 * 300).toISOString(),
    },
    {
      id: 2,
      title: "Main Campus Library Wi-Fi Upgrade Completed",
      body: "High-speed optical fiber connectivity is now active across all study halls in the Ggaba campus library.",
      priority: "NORMAL",
      created_at: new Date(Date.now() - 1000 * 60 * 1200).toISOString(),
    },
  ],
  upcoming_events: [
    { title: "Mid-Semester Examination Week", start_date: "2025-04-14", category: "EXAMS" },
    { title: "Final Tuition Settlement Deadline", start_date: "2025-05-02", category: "DEADLINE" },
    { title: "End of Semester Examinations", start_date: "2025-05-19", category: "EXAMS" },
  ],
  featured_groups: [
    { id: 1, name: "BIT Year 2: Database Systems Revision", category: "Computing & Tech", member_count: 28, max_members: 40 },
    { id: 2, name: "Business Law & Ethics Cohort", category: "Law & Society", member_count: 16, max_members: 20 },
  ],
};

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

async function loadHome() {
  let data = null;
  try {
    const res = await apiCall("/home/");
    data = res.data;
  } catch (err) {
    data = DEMO_HOME;
  }

  if (data.greeting) {
    const h1 = document.getElementById("home-welcome");
    if (h1) h1.textContent = data.greeting;
  }

  renderAnnouncements(data.announcements || []);
  renderGroups(data.featured_groups || []);
  renderDeadlines(data.upcoming_events || []);
}

function renderAnnouncements(items) {
  const container = document.getElementById("home-announcements-list");
  if (!container) return;

  if (!items.length) {
    container.innerHTML = '<p class="muted" style="font-size:var(--text-sm);">No active announcements.</p>';
    return;
  }

  container.innerHTML = items
    .map(
      (a) => `
    <div style="padding:var(--space-2) 0; border-bottom:1px solid var(--border);">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:4px;">
        <strong style="font-size:var(--text-sm);">${a.title}</strong>
        ${a.priority === "HIGH" ? '<span class="badge badge-danger" style="font-size:9px;">Important</span>' : ""}
      </div>
      <p class="muted" style="margin:2px 0 0 0; font-size:var(--text-xs); line-height:1.4;">${a.body || ""}</p>
    </div>
  `
    )
    .join("");
}

function renderGroups(items) {
  const container = document.getElementById("home-groups-list");
  if (!container) return;

  if (!items.length) {
    container.innerHTML = '<p class="muted" style="font-size:var(--text-sm);">No study groups available.</p>';
    return;
  }

  container.innerHTML = items
    .map(
      (g) => `
    <div style="display:flex; justify-content:space-between; align-items:center; padding:var(--space-2) 0; border-bottom:1px solid var(--border);">
      <div>
        <strong style="font-size:var(--text-sm);">${g.name}</strong>
        <span class="muted" style="display:block; font-size:var(--text-xs);">${g.category} &bull; ${g.member_count} / ${g.max_members} members</span>
      </div>
      <a href="/groups" class="btn btn-ghost" style="min-height:1.75rem; padding:0 0.5rem; font-size:10px;">View &rarr;</a>
    </div>
  `
    )
    .join("");
}

function renderDeadlines(items) {
  const container = document.getElementById("home-deadlines-list");
  if (!container) return;

  if (!items.length) {
    container.innerHTML = '<p class="muted" style="font-size:var(--text-sm);">No upcoming academic deadlines.</p>';
    return;
  }

  container.innerHTML = items
    .map(
      (d) => `
    <div style="display:flex; align-items:center; gap:var(--space-2); padding:var(--space-2) 0; border-bottom:1px solid var(--border);">
      <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--primary); flex:none;"></span>
      <div style="flex:1; min-width:0;">
        <p style="margin:0; font-size:var(--text-xs); font-weight:600;">${d.title}</p>
        <span class="muted" style="font-size:10px;">${new Date(d.start_date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}</span>
      </div>
    </div>
  `
    )
    .join("");
}

function setupAiPrompt() {
  const form = document.getElementById("home-ai-form");
  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = document.getElementById("home-ai-input")?.value.trim();
    if (q) {
      location.href = `/chat?q=${encodeURIComponent(q)}`;
    } else {
      location.href = "/chat";
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupAiPrompt();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadHome();
});
