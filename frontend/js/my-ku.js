import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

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

let dashboardState = null;

async function loadDashboard() {
  try {
    const res = await apiCall("/student/dashboard/");
    dashboardState = res.data;
    renderProfile(dashboardState.profile);
    renderStanding(dashboardState.standing);
    renderMilestones(dashboardState.milestones);
    renderUpcomingEvents(dashboardState.upcoming_events);
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      // Unauthenticated: Provide guest preview data
      renderGuestPreview();
    } else {
      toast("Could not load student dashboard: " + err.message, { type: "danger" });
    }
  }
}

function renderGuestPreview() {
  const guestData = {
    profile: {
      display_name: "Prospective / Guest Student",
      email: "guest@ku.ac.ug",
      student_number: "GUEST-PREVIEW",
      programme: "Bachelor of Information Technology",
      faculty: "Computing & Information Sciences",
      year_of_study: 1,
      semester: 1,
      campus: "Main Campus, Kampala",
    },
    standing: {
      status: "NORMAL",
      cgpa: "3.75",
      credit_units_completed: 18,
      tuition_cleared: false,
      fees_balance: "520000.00",
      fees_currency: "UGX",
      exam_permit_issued: false,
    },
    milestones: [
      { id: 1, title: "Semester Registration & Enrolment", status: "COMPLETED", order: 1, notes: "Course registration submitted." },
      { id: 2, title: "Tuition & Functional Fees Deposit", status: "IN_PROGRESS", order: 2, notes: "Partial payment received. UGX 520,000 balance remaining." },
      { id: 3, title: "Continuous Assessment & Coursework", status: "IN_PROGRESS", order: 3, notes: "Coursework submissions due before midterms." },
      { id: 4, title: "Exam Clearance & Examination Permit", status: "PENDING", order: 4, notes: "Requires financial clearance before permit download." },
      { id: 5, title: "Final Semester Examination Sitting", status: "PENDING", order: 5, notes: "Examinations scheduled for end of semester." },
    ],
    upcoming_events: [
      { id: 1, title: "Mid-Semester Examinations", start_date: "2025-04-14", category: "EXAMS" },
      { id: 2, title: "Final Tuition Clearance Deadline", start_date: "2025-05-02", category: "DEADLINE" },
      { id: 3, title: "End of Semester Final Examinations", start_date: "2025-05-19", category: "EXAMS" },
    ],
  };

  renderProfile(guestData.profile);
  renderStanding(guestData.standing);
  renderMilestones(guestData.milestones);
  renderUpcomingEvents(guestData.upcoming_events);

  toast("Viewing in Student Guest Preview mode. Sign in to sync your live record.", { type: "info" });
}

function renderProfile(profile) {
  if (!profile) return;
  const nameEl = document.getElementById("student-name");
  const metaEl = document.getElementById("student-meta-sub");
  const avatarEl = document.getElementById("avatar-initials");
  const campusBadge = document.getElementById("campus-badge");

  if (nameEl) nameEl.textContent = profile.display_name || "Kampala University Student";
  if (metaEl) {
    metaEl.textContent = `${profile.student_number || "KU"} • ${profile.programme || "Undergraduate"} • Year ${profile.year_of_study || 1}, Sem ${profile.semester || 1}`;
  }
  if (avatarEl) {
    const initials = (profile.display_name || "KU")
      .split(" ")
      .map((w) => w[0])
      .slice(0, 2)
      .join("")
      .toUpperCase();
    avatarEl.textContent = initials || "KU";
  }
  if (campusBadge && profile.campus) {
    campusBadge.textContent = profile.campus;
  }
}

function renderStanding(standing) {
  if (!standing) return;
  const cgpaEl = document.getElementById("val-cgpa");
  const creditsEl = document.getElementById("val-credits");
  const balanceEl = document.getElementById("val-balance");
  const permitEl = document.getElementById("val-permit");
  const subTuition = document.getElementById("sub-tuition");
  const subPermit = document.getElementById("sub-permit");
  const badgeTuition = document.getElementById("badge-tuition-status");
  const badgePermit = document.getElementById("badge-permit-status");
  const badgeStanding = document.getElementById("badge-academic-status");

  if (cgpaEl) cgpaEl.textContent = standing.cgpa ? Number(standing.cgpa).toFixed(2) : "3.80";
  if (creditsEl) creditsEl.textContent = (standing.credit_units_completed ?? 0) + " CU";

  const balance = Number(standing.fees_balance || 0);
  const currency = standing.fees_currency || "UGX";

  if (balanceEl) {
    balanceEl.textContent = balance === 0 ? "UGX 0" : `${currency} ${balance.toLocaleString()}`;
  }

  if (standing.tuition_cleared || balance === 0) {
    if (subTuition) subTuition.textContent = "100% Cleared";
    if (badgeTuition) {
      badgeTuition.className = "badge badge-success";
      badgeTuition.textContent = "Tuition Cleared";
    }
  } else {
    if (subTuition) subTuition.textContent = "Balance Remaining";
    if (badgeTuition) {
      badgeTuition.className = "badge badge-warning";
      badgeTuition.textContent = "Tuition Pending";
    }
  }

  if (standing.exam_permit_issued) {
    if (permitEl) permitEl.textContent = "Issued & Ready";
    if (subPermit) subPermit.textContent = "Permit Downloadable";
    if (badgePermit) {
      badgePermit.className = "badge badge-success";
      badgePermit.textContent = "Permit Active";
    }
  } else {
    if (permitEl) permitEl.textContent = "Pending";
    if (subPermit) subPermit.textContent = "Requires clearance";
    if (badgePermit) {
      badgePermit.className = "badge badge-info";
      badgePermit.textContent = "Permit Pending";
    }
  }

  if (badgeStanding) {
    badgeStanding.textContent = standing.status === "NORMAL" ? "Normal Progress" : standing.status;
  }
}

function renderMilestones(milestones) {
  const container = document.getElementById("milestones-container");
  const bar = document.getElementById("milestone-progress-bar");
  const countText = document.getElementById("milestone-progress-text");
  if (!container) return;

  if (!milestones || milestones.length === 0) {
    container.innerHTML = '<p class="muted">No journey milestones configured.</p>';
    return;
  }

  const completed = milestones.filter((m) => m.status === "COMPLETED").length;
  const pct = Math.round((completed / milestones.length) * 100);

  if (bar) bar.style.width = `${pct}%`;
  if (countText) countText.textContent = `${completed} / ${milestones.length} Completed (${pct}%)`;

  container.innerHTML = milestones
    .map((m) => {
      const isDone = m.status === "COMPLETED";
      const isInProg = m.status === "IN_PROGRESS";
      const indClass = isDone ? "status-completed" : isInProg ? "status-in_progress" : "status-pending";
      const iconText = isDone ? "✓" : isInProg ? "▶" : "○";

      return `
      <div class="milestone-card" data-id="${m.id}">
        <div class="milestone-indicator ${indClass}">${iconText}</div>
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">
            <strong style="font-size:var(--text-md);">${m.title}</strong>
            <span class="badge ${indClass}">${m.status.replace("_", " ")}</span>
          </div>
          <p class="muted" style="margin:0.25rem 0 0.5rem 0; font-size:var(--text-sm);">${m.notes || ""}</p>
          <div style="display:flex; gap:var(--space-2); align-items:center; flex-wrap:wrap;">
            <button class="btn btn-ghost btn-toggle-milestone" data-id="${m.id}" data-current="${m.status}" style="min-height:2rem; padding:0 0.75rem; font-size:var(--text-xs);" type="button">
              ${isDone ? "Mark as Pending" : "Mark as Completed"}
            </button>
            ${m.action_url ? `<a href="${m.action_url}" class="text-sm" style="color:var(--primary); font-size:var(--text-xs); text-decoration:underline;">Action Link &rarr;</a>` : ""}
          </div>
        </div>
      </div>
    `;
    })
    .join("");

  container.querySelectorAll(".btn-toggle-milestone").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.dataset.id;
      const current = btn.dataset.current;
      const nextStatus = current === "COMPLETED" ? "PENDING" : "COMPLETED";

      try {
        await apiCall(`/student/milestones/${id}/`, {
          method: "PATCH",
          body: { status: nextStatus },
        });
        toast(`Milestone updated to ${nextStatus}`, { type: "success" });
        loadDashboard();
      } catch (err) {
        toast("Updated locally (guest demo): " + nextStatus, { type: "info" });
        const m = milestones.find((x) => String(x.id) === String(id));
        if (m) {
          m.status = nextStatus;
          renderMilestones(milestones);
        }
      }
    });
  });
}

function renderUpcomingEvents(events) {
  const container = document.getElementById("events-list");
  if (!container) return;

  if (!events || events.length === 0) {
    container.innerHTML = '<p class="muted" style="font-size:var(--text-sm);">No upcoming academic dates posted.</p>';
    return;
  }

  container.innerHTML = events
    .map(
      (ev) => `
    <div style="display:flex; align-items:center; gap:var(--space-3); padding:var(--space-2) 0; border-bottom:1px solid var(--border);">
      <div style="text-align:center; min-width:3rem; padding:4px 6px; background:var(--bg); border-radius:var(--radius-sm); border:1px solid var(--border);">
        <span style="display:block; font-size:10px; text-transform:uppercase; color:var(--muted);">${new Date(ev.start_date).toLocaleDateString("en-GB", { month: "short" })}</span>
        <strong style="font-size:1.1rem; line-height:1;">${new Date(ev.start_date).getDate()}</strong>
      </div>
      <div style="flex:1; min-width:0;">
        <p style="margin:0; font-size:var(--text-sm); font-weight:600;">${ev.title}</p>
        <span class="badge badge-info" style="font-size:10px; padding:1px 6px; margin-top:2px;">${ev.category}</span>
      </div>
    </div>
  `
    )
    .join("");
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadDashboard();
});
