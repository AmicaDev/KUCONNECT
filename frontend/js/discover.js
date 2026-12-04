import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";

const DEMO_DISCOVER = {
  categories: [
    { name: "Admissions & Entry", slug: "admissions" },
    { name: "Tuition & Fees Clearance", slug: "fees" },
    { name: "Examinations & Permits", slug: "exams" },
    { name: "Hostels & Accommodation", slug: "accommodation" },
    { name: "Campus Life & Guild", slug: "campus-life" },
    { name: "ICT Support & Portals", slug: "ict-support" },
  ],
  trending_programmes: [
    { id: 1, code: "BIT", name: "Bachelor of Information Technology", faculty_name: "Computing & Information Sciences", award_level: "BACHELOR", study_duration_years: "3.0" },
    { id: 2, code: "BCS", name: "Bachelor of Computer Science", faculty_name: "Computing & Information Sciences", award_level: "BACHELOR", study_duration_years: "3.0" },
    { id: 3, code: "BBA", name: "Bachelor of Business Administration", faculty_name: "Business & Management", award_level: "BACHELOR", study_duration_years: "3.0" },
    { id: 4, code: "LLB", name: "Bachelor of Laws", faculty_name: "Faculty of Law", award_level: "BACHELOR", study_duration_years: "4.0" },
  ],
  popular_faqs: [
    { question: "How do I pay my tuition fees via Mobile Money or Bank?", category__name: "Tuition & Fees" },
    { question: "What are the minimum entry requirements for Bachelor of Laws?", category__name: "Admissions" },
    { question: "How do I download my official examination permit?", category__name: "Examinations" },
    { question: "Where is the main campus located and how can I visit?", category__name: "Campus Info" },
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

async function loadDiscover() {
  let data = null;
  try {
    const res = await apiCall("/discover/");
    data = res.data;
  } catch (err) {
    data = DEMO_DISCOVER;
  }

  renderCategories(data.categories || DEMO_DISCOVER.categories);
  renderProgrammes(data.trending_programmes || DEMO_DISCOVER.trending_programmes);
  renderFaqs(data.popular_faqs || DEMO_DISCOVER.popular_faqs);
}

function renderCategories(items) {
  const container = document.getElementById("discover-categories");
  if (!container) return;

  container.innerHTML = items
    .map(
      (c) => `
    <a href="/programmes" class="badge" style="font-size:var(--text-xs); padding:0.4rem 0.8rem; text-decoration:none; color:var(--ink);">
      ${c.name}
    </a>
  `
    )
    .join("");
}

function renderProgrammes(items) {
  const container = document.getElementById("discover-programmes");
  if (!container) return;

  container.innerHTML = items
    .map(
      (p) => `
    <div class="card glass" style="display:flex; flex-direction:column; justify-content:space-between;">
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:var(--space-2);">
          <span class="badge badge-info" style="font-size:10px;">${p.code}</span>
          <span class="muted" style="font-size:10px;">${p.study_duration_years} Years</span>
        </div>
        <h3 style="margin:0 0 var(--space-1) 0; font-size:var(--text-md);">${p.name}</h3>
        <p class="muted" style="margin:0; font-size:var(--text-xs);">${p.faculty_name || ""}</p>
      </div>
      <div style="margin-top:var(--space-3);">
        <a href="/programmes" class="btn btn-ghost" style="width:100%; font-size:var(--text-xs); min-height:2rem;">Explore Curriculum &rarr;</a>
      </div>
    </div>
  `
    )
    .join("");
}

function renderFaqs(items) {
  const container = document.getElementById("discover-faqs");
  if (!container) return;

  container.innerHTML = items
    .map(
      (f) => `
    <a href="/chat?q=${encodeURIComponent(f.question)}" style="display:flex; justify-content:space-between; align-items:center; padding:var(--space-2); border:1px solid var(--border); border-radius:var(--radius-md); text-decoration:none; color:var(--ink); background:var(--surface);">
      <span style="font-size:var(--text-sm);">${f.question}</span>
      <span class="badge" style="font-size:10px; flex:none;">${f.category__name || "General"}</span>
    </a>
  `
    )
    .join("");
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadDiscover();
});
