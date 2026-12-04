import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEMO_PROGRAMMES = [
  {
    id: 1,
    code: "BIT",
    name: "Bachelor of Information Technology",
    award_level: "BACHELOR",
    study_duration_years: "3.0",
    study_modes: "Day, Evening, Weekend",
    campuses: "Main Campus (Ggaba), Jinja",
    faculty_name: "Faculty of Computing & Information Sciences",
    description: "Equips students with modern skills in software development, cloud systems, network administration, database design, and IT project management.",
    career_prospects: "Software Engineer, Systems Administrator, Cloud Architect, IT Consultant, Database Manager.",
    requirements: [
      {
        entry_type: "DIRECT_ENTRY",
        min_principal_passes: 2,
        min_points: 10.0,
        essential_subjects: ["Mathematics", "Physics", "Economics"],
        details: "Two principal passes at UACE in relevant science or arts subjects.",
      },
    ],
    tuition_fees: [
      { student_category: "EAST_AFRICAN", amount_per_semester: "1250000.00", functional_fees_per_year: "350000.00", currency: "UGX" },
      { student_category: "INTERNATIONAL", amount_per_semester: "750.00", functional_fees_per_year: "150.00", currency: "USD" },
    ],
  },
  {
    id: 2,
    code: "BCS",
    name: "Bachelor of Computer Science",
    award_level: "BACHELOR",
    study_duration_years: "3.0",
    study_modes: "Day, Evening",
    campuses: "Main Campus (Ggaba)",
    faculty_name: "Faculty of Computing & Information Sciences",
    description: "Focuses on algorithm design, machine learning, artificial intelligence, low-level architecture, and distributed computing.",
    career_prospects: "AI Engineer, Algorithms Researcher, Full-Stack Developer, Cybersecurity Analyst.",
    requirements: [
      {
        entry_type: "DIRECT_ENTRY",
        min_principal_passes: 2,
        min_points: 12.0,
        essential_subjects: ["Mathematics"],
        details: "At least two principal passes with Mathematics as an essential subject.",
      },
    ],
    tuition_fees: [
      { student_category: "EAST_AFRICAN", amount_per_semester: "1350000.00", functional_fees_per_year: "350000.00", currency: "UGX" },
    ],
  },
  {
    id: 3,
    code: "BBA",
    name: "Bachelor of Business Administration",
    award_level: "BACHELOR",
    study_duration_years: "3.0",
    study_modes: "Day, Evening, Weekend, Distance",
    campuses: "Main Campus (Ggaba), Jinja, Luweero, Mutundwe",
    faculty_name: "Faculty of Business & Management",
    description: "Develops management expertise in finance, accounting, human resources, procurement, and marketing.",
    career_prospects: "Accountant, Financial Analyst, Marketing Executive, HR Manager, Entrepreneur.",
    requirements: [
      {
        entry_type: "DIRECT_ENTRY",
        min_principal_passes: 2,
        min_points: 9.0,
        essential_subjects: ["Economics", "Mathematics", "Entrepreneurship"],
        details: "Two principal passes in any arts or commercial subjects.",
      },
    ],
    tuition_fees: [
      { student_category: "EAST_AFRICAN", amount_per_semester: "1100000.00", functional_fees_per_year: "300000.00", currency: "UGX" },
    ],
  },
  {
    id: 4,
    code: "LLB",
    name: "Bachelor of Laws",
    award_level: "BACHELOR",
    study_duration_years: "4.0",
    study_modes: "Day, Evening",
    campuses: "Main Campus (Ggaba)",
    faculty_name: "Faculty of Law",
    description: "Comprehensive legal education covering constitutional law, human rights, corporate law, environmental law, and jurisprudence.",
    career_prospects: "Advocate, Legal Advisor, Magistrate, Compliance Officer, Corporate Counsel.",
    requirements: [
      {
        entry_type: "DIRECT_ENTRY",
        min_principal_passes: 2,
        min_points: 13.0,
        essential_subjects: ["Literature", "History", "Economics"],
        details: "Two principal passes in arts or humanities and passing the pre-entry examination.",
      },
    ],
    tuition_fees: [
      { student_category: "EAST_AFRICAN", amount_per_semester: "1650000.00", functional_fees_per_year: "400000.00", currency: "UGX" },
    ],
  },
  {
    id: 5,
    code: "DCS",
    name: "Diploma in Computer Science",
    award_level: "DIPLOMA",
    study_duration_years: "2.0",
    study_modes: "Day, Evening",
    campuses: "Main Campus (Ggaba), Jinja",
    faculty_name: "Faculty of Computing & Information Sciences",
    description: "Hands-on foundation in computer hardware, web application programming, networking, and IT troubleshooting.",
    career_prospects: "IT Support Technician, Web Designer, Helpdesk Engineer, Junior Developer.",
    requirements: [
      {
        entry_type: "DIRECT_ENTRY",
        min_principal_passes: 1,
        min_points: 5.0,
        essential_subjects: ["Mathematics", "Physics"],
        details: "At least one principal pass and two subsidiary passes at UACE.",
      },
    ],
    tuition_fees: [
      { student_category: "EAST_AFRICAN", amount_per_semester: "750000.00", functional_fees_per_year: "250000.00", currency: "UGX" },
    ],
  },
];

let allProgrammes = [];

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

function initTabs() {
  const tabCat = document.getElementById("tab-catalog");
  const tabEl = document.getElementById("tab-eligibility");
  const panelCat = document.getElementById("panel-catalog");
  const panelEl = document.getElementById("panel-eligibility");

  tabCat.addEventListener("click", () => {
    tabCat.setAttribute("aria-selected", "true");
    tabEl.setAttribute("aria-selected", "false");
    panelCat.hidden = false;
    panelEl.hidden = true;
  });

  tabEl.addEventListener("click", () => {
    tabEl.setAttribute("aria-selected", "true");
    tabCat.setAttribute("aria-selected", "false");
    panelEl.hidden = false;
    panelCat.hidden = true;
  });
}

async function loadProgrammes() {
  const grid = document.getElementById("catalog-grid");
  const facultySelect = document.getElementById("catalog-faculty");

  try {
    const res = await apiCall("/programmes/");
    allProgrammes = res.results || res.data || [];
    if (!allProgrammes.length) throw new Error("Empty programmes");
  } catch (err) {
    // Fallback to rich demo data
    allProgrammes = DEMO_PROGRAMMES;
  }

  // Populate faculty filter options
  const faculties = [...new Set(allProgrammes.map((p) => p.faculty_name).filter(Boolean))];
  if (facultySelect) {
    facultySelect.innerHTML = '<option value="">All Faculties</option>' +
      faculties.map((f) => `<option value="${f}">${f}</option>`).join("");
  }

  filterCatalog();
}

function filterCatalog() {
  const q = document.getElementById("catalog-search")?.value.trim().toLowerCase() || "";
  const f = document.getElementById("catalog-faculty")?.value || "";
  const l = document.getElementById("catalog-level")?.value || "";

  const filtered = allProgrammes.filter((p) => {
    const matchQ = !q || p.name.toLowerCase().includes(q) || p.code.toLowerCase().includes(q) || (p.description && p.description.toLowerCase().includes(q));
    const matchF = !f || p.faculty_name === f;
    const matchL = !l || p.award_level === l;
    return matchQ && matchF && matchL;
  });

  renderCatalog(filtered);
}

function renderCatalog(items) {
  const grid = document.getElementById("catalog-grid");
  if (!grid) return;

  if (!items.length) {
    grid.innerHTML = '<p class="muted">No programmes match the selected filters.</p>';
    return;
  }

  grid.innerHTML = items
    .map(
      (p) => `
    <div class="prog-card glass">
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:var(--space-2);">
          <span class="prog-code-badge">${p.code}</span>
          <span class="badge badge-info" style="font-size:11px;">${p.award_level}</span>
        </div>
        <h3 style="margin:0 0 var(--space-1) 0; font-size:var(--text-md);">${p.name}</h3>
        <p class="muted" style="font-size:var(--text-xs); margin:0 0 var(--space-2) 0;">${p.faculty_name || ""}</p>
        <p style="font-size:var(--text-sm); line-height:1.4; color:var(--ink-muted); margin-bottom:var(--space-3);">
          ${(p.description || "").slice(0, 110)}...
        </p>
      </div>
      <div>
        <div style="font-size:var(--text-xs); color:var(--muted); margin-bottom:var(--space-3);">
          <span>⏱ ${p.study_duration_years} Years</span> &bull; <span>📍 ${p.campuses ? p.campuses.split(",")[0] : "Main Campus"}</span>
        </div>
        <button class="btn btn-ghost btn-view-prog" data-id="${p.id}" style="width:100%; font-size:var(--text-sm);" type="button">
          View Details & Requirements
        </button>
      </div>
    </div>
  `
    )
    .join("");

  grid.querySelectorAll(".btn-view-prog").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.id);
      const prog = allProgrammes.find((x) => x.id === id);
      if (prog) openProgrammeModal(prog);
    });
  });
}

function openProgrammeModal(p) {
  const modal = document.getElementById("prog-modal");
  document.getElementById("modal-code").textContent = p.code;
  document.getElementById("modal-title").textContent = p.name;
  document.getElementById("modal-faculty").textContent = `${p.faculty_name} • ${p.award_level} • ${p.study_duration_years} Years`;

  const req = (p.requirements && p.requirements[0]) || {};
  const fee = (p.tuition_fees && p.tuition_fees[0]) || {};

  document.getElementById("modal-body").innerHTML = `
    <div class="mb-3">
      <strong>Programme Overview:</strong>
      <p style="margin:4px 0 0 0;">${p.description || "Comprehensive academic curriculum."}</p>
    </div>
    ${p.career_prospects ? `
      <div class="mb-3">
        <strong>Career Opportunities:</strong>
        <p style="margin:4px 0 0 0;">${p.career_prospects}</p>
      </div>
    ` : ""}
    <div class="mb-3" style="background:var(--bg); padding:var(--space-3); border-radius:var(--radius-md); border:1px solid var(--border);">
      <strong>Admission Requirements (Direct Entry):</strong>
      <p style="margin:4px 0 0 0;">
        • Minimum ${req.min_principal_passes || 2} Principal Passes at UACE.<br>
        ${req.essential_subjects && req.essential_subjects.length ? `• Essential Subjects: ${req.essential_subjects.join(", ")}.<br>` : ""}
        ${req.details ? `• Note: ${req.details}` : ""}
      </p>
    </div>
    ${fee.amount_per_semester ? `
      <div style="background:var(--bg); padding:var(--space-3); border-radius:var(--radius-md); border:1px solid var(--border);">
        <strong>Tuition Fees (${fee.student_category || "East African"}):</strong>
        <p style="margin:4px 0 0 0;">
          • Tuition: <strong>${fee.currency} ${Number(fee.amount_per_semester).toLocaleString()}</strong> per semester.<br>
          ${fee.functional_fees_per_year ? `• Functional Fees: ${fee.currency} ${Number(fee.functional_fees_per_year).toLocaleString()} per year.` : ""}
        </p>
      </div>
    ` : ""}
  `;

  modal.showModal();
}

function initModal() {
  const modal = document.getElementById("prog-modal");
  document.getElementById("modal-close")?.addEventListener("click", () => modal.close());
  document.getElementById("modal-done")?.addEventListener("click", () => modal.close());
}

function initEligibilityChecker() {
  const form = document.getElementById("eligibility-form");
  const container = document.getElementById("el-results-container");
  const countBadge = document.getElementById("el-count-badge");

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entryType = document.getElementById("el-entry-type").value;
    const passes = parseInt(document.getElementById("el-passes").value, 10);
    const points = parseFloat(document.getElementById("el-points").value || "0");
    const subjects = document.getElementById("el-subjects").value.split(",").map((s) => s.trim()).filter(Boolean);
    const awardLevel = document.getElementById("el-award").value;

    container.innerHTML = '<p class="muted">Evaluating eligibility across all university programmes...</p>';

    let resData = null;
    try {
      const res = await apiCall("/programmes/check-eligibility/", {
        method: "POST",
        body: { entry_type: entryType, principal_passes: passes, points, subjects, award_level: awardLevel },
      });
      resData = res.data;
    } catch (err) {
      // Local client-side calculation fallback
      resData = calculateLocalEligibility({ entryType, passes, points, subjects, awardLevel });
    }

    renderEligibilityResults(resData);
  });
}

function calculateLocalEligibility({ passes, points, subjects, awardLevel }) {
  const userSubs = subjects.map((s) => s.toLowerCase());
  const evaluated = allProgrammes
    .filter((p) => !awardLevel || p.award_level === awardLevel)
    .map((prog) => {
      const req = (prog.requirements && prog.requirements[0]) || { min_principal_passes: 2, min_points: 9.0 };
      const minPasses = req.min_principal_passes || (prog.award_level === "BACHELOR" ? 2 : 1);
      const minPoints = req.min_points || 0;
      const essential = (req.essential_subjects || []).map((s) => s.toLowerCase());

      let status = "ELIGIBLE";
      const reasons = [];

      if (passes < minPasses) {
        status = "INELIGIBLE";
        reasons.push(`Requires at least ${minPasses} principal passes; you indicated ${passes}.`);
      } else if (points > 0 && minPoints > 0 && points < minPoints) {
        status = "POTENTIALLY_ELIGIBLE";
        reasons.push(`Estimated cutoff is ${minPoints} points; your current score is ${points}.`);
      }

      if (essential.length && userSubs.length) {
        const missing = essential.filter((subj) => !userSubs.some((u) => u.includes(subj)));
        if (missing.length) {
          if (status === "ELIGIBLE") status = "POTENTIALLY_ELIGIBLE";
          reasons.push(`Essential subjects not matched: ${missing.join(", ")}.`);
        }
      }

      if (!reasons.length) {
        reasons.push("You meet the standard academic criteria for direct admission.");
      }

      return {
        programme_id: prog.id,
        code: prog.code,
        name: prog.name,
        faculty: prog.faculty_name,
        award_level: prog.award_level,
        duration: `${prog.study_duration_years} Years`,
        status,
        reasons,
      };
    });

  const orderMap = { ELIGIBLE: 1, POTENTIALLY_ELIGIBLE: 2, INELIGIBLE: 3 };
  evaluated.sort((a, b) => (orderMap[a.status] || 4) - (orderMap[b.status] || 4));

  return {
    eligible_count: evaluated.filter((x) => x.status === "ELIGIBLE").length,
    results: evaluated,
  };
}

function renderEligibilityResults(data) {
  const container = document.getElementById("el-results-container");
  const countBadge = document.getElementById("el-count-badge");
  if (!container) return;

  const results = data.results || [];
  if (countBadge) {
    countBadge.textContent = `${data.eligible_count || 0} Eligible Programmes`;
    countBadge.className = data.eligible_count > 0 ? "badge badge-success" : "badge badge-warning";
  }

  if (!results.length) {
    container.innerHTML = '<p class="muted">No programmes evaluated.</p>';
    return;
  }

  container.innerHTML = results
    .map((r) => {
      const isEligible = r.status === "ELIGIBLE";
      const isPartial = r.status === "POTENTIALLY_ELIGIBLE";
      const badgeCls = isEligible ? "badge-success" : isPartial ? "badge-warning" : "badge-danger";
      const badgeLabel = isEligible ? "Eligible for Admission" : isPartial ? "Potentially Eligible" : "Does Not Meet Criteria";

      return `
      <div style="border:1px solid var(--border); border-radius:var(--radius-md); padding:var(--space-3); margin-bottom:var(--space-3); background:var(--surface);">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:4px; margin-bottom:var(--space-1);">
          <div>
            <strong style="font-size:var(--text-md);">${r.code}: ${r.name}</strong>
            <span class="muted" style="display:block; font-size:var(--text-xs);">${r.faculty} &bull; ${r.award_level}</span>
          </div>
          <span class="badge ${badgeCls}">${badgeLabel}</span>
        </div>
        <ul style="margin:var(--space-2) 0 0 var(--space-4); padding:0; font-size:var(--text-xs); color:var(--ink-muted);">
          ${r.reasons.map((rs) => `<li>${rs}</li>`).join("")}
        </ul>
      </div>
    `;
    })
    .join("");
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  initTabs();
  initModal();
  initEligibilityChecker();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));

  document.getElementById("catalog-search")?.addEventListener("input", filterCatalog);
  document.getElementById("catalog-faculty")?.addEventListener("change", filterCatalog);
  document.getElementById("catalog-level")?.addEventListener("change", filterCatalog);

  loadProgrammes();
});
