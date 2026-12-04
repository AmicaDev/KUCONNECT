import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";

const DEMO_STAFF = [
  {
    id: 1,
    name: "Prof. Badru Kateregga",
    title: "Vice-Chancellor",
    department: "Office of the Vice-Chancellor",
    faculty: "Executive Administration",
    email: "vc@ku.ac.ug",
    phone: "+256 414 269 832",
    office_location: "Main Administration Block, Ggaba Campus",
    office_hours: "Mon - Thu: 10:00 AM - 1:00 PM (By Appointment)",
  },
  {
    id: 2,
    name: "Dr. Florence Nakanyike",
    title: "Academic Registrar",
    department: "Academic Registrar's Department",
    faculty: "Academic Affairs",
    email: "ar@ku.ac.ug",
    phone: "+256 414 269 833",
    office_location: "Senate Building, Ground Floor, Ggaba Campus",
    office_hours: "Mon - Fri: 8:30 AM - 4:30 PM",
  },
  {
    id: 3,
    name: "Dr. Samuel Okello",
    title: "Dean, Faculty of Computing & Information Sciences",
    department: "Computer Science & IT",
    faculty: "Computing & Information Sciences",
    email: "dean.computing@ku.ac.ug",
    phone: "+256 701 445 566",
    office_location: "Technology Complex, Room TC-204",
    office_hours: "Tue, Thu: 2:00 PM - 5:00 PM",
  },
  {
    id: 4,
    name: "Ms. Sarah Namubiru",
    title: "University Bursar / Head of Finance",
    department: "Finance & Accounts Department",
    faculty: "Administration",
    email: "bursar@ku.ac.ug",
    phone: "+256 414 269 835",
    office_location: "Finance Block, Counter 2",
    office_hours: "Mon - Fri: 8:00 AM - 4:00 PM",
  },
  {
    id: 5,
    name: "Dr. Ronald Byaruhanga",
    title: "Dean of Students",
    department: "Dean of Students' Office",
    faculty: "Student Affairs",
    email: "deanofstudents@ku.ac.ug",
    phone: "+256 772 112 233",
    office_location: "Students' Centre, 1st Floor",
    office_hours: "Mon - Fri: 9:00 AM - 3:00 PM",
  },
  {
    id: 6,
    name: "Eng. Moses Mugisha",
    title: "Head, ICT Services & Infrastructure",
    department: "ICT Support Services",
    faculty: "Computing & Information Sciences",
    email: "helpdesk@ku.ac.ug",
    phone: "+256 414 269 838",
    office_location: "ICT Centre, Lab 1",
    office_hours: "Mon - Sat: 8:00 AM - 6:00 PM",
  },
];

let allStaff = [];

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

async function loadDirectory() {
  const deptSelect = document.getElementById("dir-department");

  try {
    const res = await apiCall("/student/directory/");
    allStaff = res.results || res.data || [];
    if (!allStaff.length) throw new Error("Empty directory");
  } catch (err) {
    allStaff = DEMO_STAFF;
  }

  const depts = [...new Set(allStaff.map((s) => s.department).filter(Boolean))];
  if (deptSelect) {
    deptSelect.innerHTML = '<option value="">All Departments & Offices</option>' +
      depts.map((d) => `<option value="${d}">${d}</option>`).join("");
  }

  filterDirectory();
}

function filterDirectory() {
  const q = document.getElementById("dir-search")?.value.trim().toLowerCase() || "";
  const d = document.getElementById("dir-department")?.value || "";

  const filtered = allStaff.filter((s) => {
    const matchQ = !q || s.name.toLowerCase().includes(q) || s.title.toLowerCase().includes(q) || s.department.toLowerCase().includes(q);
    const matchD = !d || s.department === d;
    return matchQ && matchD;
  });

  renderDirectory(filtered);
}

function renderDirectory(items) {
  const grid = document.getElementById("dir-grid");
  if (!grid) return;

  if (!items.length) {
    grid.innerHTML = '<p class="muted">No staff members or departments match your search.</p>';
    return;
  }

  grid.innerHTML = items
    .map((s) => {
      const initials = s.name
        .replace(/^(Prof\.|Dr\.|Eng\.|Mr\.|Ms\.|Mrs\.)\s*/i, "")
        .split(" ")
        .map((w) => w[0])
        .slice(0, 2)
        .join("")
        .toUpperCase();

      return `
      <div class="staff-card glass">
        <div>
          <div class="staff-head">
            <div class="staff-avatar">${initials}</div>
            <div style="min-width:0;">
              <h3 style="margin:0; font-size:var(--text-md);">${s.name}</h3>
              <p class="muted" style="margin:2px 0 0 0; font-size:var(--text-xs); font-weight:600;">${s.title}</p>
              <span class="badge badge-info" style="font-size:10px; margin-top:4px;">${s.department}</span>
            </div>
          </div>
          <ul class="staff-contact-list">
            ${s.office_location ? `<li>📍 <strong>Office:</strong> ${s.office_location}</li>` : ""}
            ${s.office_hours ? `<li>🕒 <strong>Hours:</strong> ${s.office_hours}</li>` : ""}
            ${s.email ? `<li>✉️ <strong>Email:</strong> <a href="mailto:${s.email}" style="color:var(--primary);">${s.email}</a></li>` : ""}
            ${s.phone ? `<li>📞 <strong>Phone:</strong> <a href="tel:${s.phone}" style="color:var(--primary);">${s.phone}</a></li>` : ""}
          </ul>
        </div>
        <div style="margin-top:var(--space-3); display:flex; gap:var(--space-2);">
          ${s.email ? `<a href="mailto:${s.email}" class="btn btn-ghost" style="flex:1; font-size:var(--text-xs); min-height:2.25rem;">Email Office</a>` : ""}
          <a href="/chat" class="btn btn-primary" style="flex:1; font-size:var(--text-xs); min-height:2.25rem;">Ask KU AI</a>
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

  document.getElementById("dir-search")?.addEventListener("input", filterDirectory);
  document.getElementById("dir-department")?.addEventListener("change", filterDirectory);

  loadDirectory();
});
