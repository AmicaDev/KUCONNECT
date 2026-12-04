import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEMO_EVENTS = [
  {
    id: 1,
    title: "Semester 2 Commencement & Orientation",
    category: "SEMESTER",
    description: "Orientation for new entrants and reporting of continuing students across all Kampala University campuses.",
    start_date: "2025-02-03",
    end_date: "2025-02-07",
    academic_year: "2024/2025",
    semester: "Semester 2",
    is_major: true,
  },
  {
    id: 2,
    title: "Coursework Registration & Enrollment Deadline",
    category: "REGISTRATION",
    description: "Final deadline to submit semester course registration forms and verify enrolled course units.",
    start_date: "2025-02-28",
    academic_year: "2024/2025",
    semester: "Semester 2",
    is_major: false,
  },
  {
    id: 3,
    title: "Mid-Semester Assessment & Tests",
    category: "EXAMS",
    description: "Continuous assessment tests and submission of midterm coursework across faculties.",
    start_date: "2025-04-14",
    end_date: "2025-04-25",
    academic_year: "2024/2025",
    semester: "Semester 2",
    is_major: true,
  },
  {
    id: 4,
    title: "100% Tuition Clearance Deadline for Exams",
    category: "DEADLINE",
    description: "Last day to settle outstanding tuition fees and obtain official examination permits.",
    start_date: "2025-05-02",
    academic_year: "2024/2025",
    semester: "Semester 2",
    is_major: true,
  },
  {
    id: 5,
    title: "Final End-of-Semester Examinations",
    category: "EXAMS",
    description: "University-wide final examinations for undergraduate and postgraduate programmes.",
    start_date: "2025-05-19",
    end_date: "2025-06-06",
    academic_year: "2024/2025",
    semester: "Semester 2",
    is_major: true,
  },
  {
    id: 6,
    title: "21st Annual Graduation Ceremony",
    category: "CEREMONY",
    description: "Conferment of degrees, diplomas, and awards at the Main Campus, Ggaba.",
    start_date: "2025-06-26",
    academic_year: "2024/2025",
    semester: "Special",
    is_major: true,
  },
];

let allEvents = [];
let upcomingOnly = false;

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

async function loadCalendar() {
  try {
    const res = await apiCall("/student/calendar/");
    allEvents = res.results || res.data || [];
    if (!allEvents.length) throw new Error("Empty events");
  } catch (err) {
    allEvents = DEMO_EVENTS;
  }

  updateCountdown();
  renderEvents();
}

function updateCountdown() {
  const now = new Date();
  const future = allEvents
    .filter((e) => new Date(e.start_date) >= now && e.is_major)
    .sort((a, b) => new Date(a.start_date) - new Date(b.start_date));

  const target = future[0] || allEvents[allEvents.length - 1];
  if (!target) return;

  const targetDate = new Date(target.start_date);
  const diffDays = Math.ceil((targetDate - now) / (1000 * 60 * 60 * 24));

  const titleEl = document.getElementById("next-event-title");
  const dateEl = document.getElementById("next-event-date");
  const daysEl = document.getElementById("countdown-days");

  if (titleEl) titleEl.textContent = target.title;
  if (dateEl) {
    dateEl.textContent = targetDate.toLocaleDateString("en-GB", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  }
  if (daysEl) daysEl.textContent = diffDays > 0 ? diffDays : "0";
}

function renderEvents() {
  const container = document.getElementById("events-container");
  const catFilter = document.getElementById("cal-filter-cat")?.value;
  if (!container) return;

  const now = new Date();
  const filtered = allEvents.filter((e) => {
    const matchCat = !catFilter || e.category === catFilter;
    const matchUpcoming = !upcomingOnly || new Date(e.start_date) >= now;
    return matchCat && matchUpcoming;
  });

  if (!filtered.length) {
    container.innerHTML = '<p class="muted">No academic calendar events match this filter.</p>';
    return;
  }

  container.innerHTML = filtered
    .map((e) => {
      const d = new Date(e.start_date);
      const month = d.toLocaleDateString("en-GB", { month: "short" });
      const day = d.getDate();
      const endD = e.end_date ? new Date(e.end_date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : null;

      return `
      <div class="event-card glass">
        <div class="event-date-badge">
          <span class="event-date-month">${month}</span>
          <span class="event-date-day">${day}</span>
        </div>
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:4px;">
            <strong style="font-size:var(--text-md);">${e.title}</strong>
            <span class="badge badge-info" style="font-size:10px;">${e.category}</span>
          </div>
          <p class="muted" style="margin:var(--space-1) 0; font-size:var(--text-sm);">${e.description || ""}</p>
          <div style="font-size:var(--text-xs); color:var(--muted); display:flex; gap:var(--space-3); flex-wrap:wrap;">
            <span>🗓 ${d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}${endD ? ` – ${endD}` : ""}</span>
            <span>🎓 ${e.semester} (${e.academic_year})</span>
          </div>
        </div>
      </div>
    `;
    })
    .join("");
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));

  document.getElementById("cal-filter-cat")?.addEventListener("change", renderEvents);

  const btnUpcoming = document.getElementById("btn-upcoming-only");
  btnUpcoming?.addEventListener("click", () => {
    upcomingOnly = !upcomingOnly;
    btnUpcoming.classList.toggle("btn-primary", upcomingOnly);
    btnUpcoming.classList.toggle("btn-ghost", !upcomingOnly);
    renderEvents();
  });

  loadCalendar();
});
