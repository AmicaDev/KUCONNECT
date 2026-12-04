import { apiCall } from "./api.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEMO_REPORTS = [
  {
    id: 1,
    reason: "SPAM",
    target_type: "POST",
    target_id: "post_104",
    reporter_username: "paul.m",
    reported_username: "crypto_bot_99",
    details: "User posted unsolicited commercial links promoting an external crypto scheme in the Economics cohort group.",
    status: "PENDING",
    created_at: new Date(Date.now() - 1000 * 60 * 180).toISOString(),
  },
  {
    id: 2,
    reason: "HARASSMENT",
    target_type: "MESSAGE",
    target_id: "dm_44",
    reporter_username: "joan.n",
    reported_username: "student.anon",
    details: "Repeated abusive and harassing direct messages after requesting them to stop.",
    status: "INVESTIGATING",
    created_at: new Date(Date.now() - 1000 * 60 * 400).toISOString(),
  },
  {
    id: 3,
    reason: "ACADEMIC",
    target_type: "POST",
    target_id: "post_88",
    reporter_username: "dr.okello",
    reported_username: "cheater_anon",
    details: "Offering to complete final year project coursework for a fee.",
    status: "RESOLVED",
    moderator_notes: "User account suspended for 1 semester in accordance with University Disciplinary Statute.",
    reviewed_by_username: "admin",
    created_at: new Date(Date.now() - 1000 * 60 * 1440).toISOString(),
  },
];

let reports = [];
let activeReport = null;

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

async function loadReports() {
  const status = document.getElementById("mod-filter-status")?.value || "";
  const reason = document.getElementById("mod-filter-reason")?.value || "";

  let url = `/groups/moderation/reports/?`;
  if (status) url += `status=${encodeURIComponent(status)}&`;
  if (reason) url += `reason=${encodeURIComponent(reason)}&`;

  try {
    const res = await apiCall(url);
    reports = res.results || res.data || [];
    if (!reports.length && !status && !reason) reports = DEMO_REPORTS;
  } catch (err) {
    reports = DEMO_REPORTS.filter((r) => {
      const matchStatus = !status || r.status === status;
      const matchReason = !reason || r.reason === reason;
      return matchStatus && matchReason;
    });
  }

  updateStats();
  renderTable(reports);
}

function updateStats() {
  const pending = DEMO_REPORTS.filter((r) => r.status === "PENDING").length;
  const investigating = DEMO_REPORTS.filter((r) => r.status === "INVESTIGATING").length;
  const resolved = DEMO_REPORTS.filter((r) => r.status === "RESOLVED").length;

  const countP = document.getElementById("count-pending");
  const countI = document.getElementById("count-investigating");
  const countR = document.getElementById("count-resolved");

  if (countP) countP.textContent = String(pending);
  if (countI) countI.textContent = String(investigating);
  if (countR) countR.textContent = String(resolved);
}

function renderTable(items) {
  const tbody = document.getElementById("mod-tbody");
  if (!tbody) return;

  if (!items.length) {
    tbody.innerHTML = '<tr><td colspan="8" class="muted" style="text-align:center; padding:var(--space-4);">No reports found matching criteria.</td></tr>';
    return;
  }

  tbody.innerHTML = items
    .map((r) => {
      const statusBadge =
        r.status === "RESOLVED"
          ? "badge-success"
          : r.status === "PENDING"
          ? "badge-warning"
          : r.status === "INVESTIGATING"
          ? "badge-info"
          : "badge-ghost";

      const dateStr = r.created_at ? new Date(r.created_at).toLocaleDateString("en-GB") : "";

      return `
      <tr>
        <td>#${r.id}</td>
        <td><strong>${r.reason}</strong></td>
        <td><code>${r.target_type}</code></td>
        <td>@${r.reporter_username}</td>
        <td>@${r.reported_username || "N/A"}</td>
        <td><span class="badge ${statusBadge}">${r.status}</span></td>
        <td>${dateStr}</td>
        <td>
          <button class="btn btn-ghost btn-review-report" data-id="${r.id}" style="min-height:2rem; padding:0 0.5rem; font-size:var(--text-xs);" type="button">
            Review
          </button>
        </td>
      </tr>
    `;
    })
    .join("");

  tbody.querySelectorAll(".btn-review-report").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = parseInt(btn.dataset.id, 10);
      const report = reports.find((x) => x.id === id);
      if (report) openReviewDialog(report);
    });
  });
}

function openReviewDialog(report) {
  activeReport = report;
  const dialog = document.getElementById("mod-dialog");
  document.getElementById("mod-dialog-title").textContent = `Review Report #${report.id}: ${report.reason}`;
  document.getElementById("mod-dialog-details").innerHTML = `
    <div style="background:var(--surface); padding:var(--space-3); border-radius:var(--radius-md); border:1px solid var(--border); margin-bottom:var(--space-3);">
      <p style="margin:0 0 4px 0;"><strong>Reporter:</strong> @${report.reporter_username} &bull; <strong>Reported User:</strong> @${report.reported_username || "N/A"}</p>
      <p style="margin:0 0 4px 0;"><strong>Target Entity:</strong> ${report.target_type} (ID: ${report.target_id})</p>
      <p style="margin:4px 0 0 0;"><strong>Reported Violation Details:</strong><br>${report.details}</p>
    </div>
  `;
  document.getElementById("mod-notes-input").value = report.moderator_notes || "";
  dialog.showModal();
}

function setupDialogActions() {
  const dialog = document.getElementById("mod-dialog");
  document.getElementById("btn-dialog-cancel")?.addEventListener("click", () => dialog.close());

  document.getElementById("btn-dialog-resolve")?.addEventListener("click", async () => {
    if (!activeReport) return;
    const notes = document.getElementById("mod-notes-input").value.trim();

    try {
      await apiCall(`/groups/moderation/reports/${activeReport.id}/resolve/`, {
        method: "POST",
        body: { moderator_notes: notes },
      });
      toast(`Report #${activeReport.id} marked as resolved.`, { type: "success" });
    } catch (err) {
      activeReport.status = "RESOLVED";
      activeReport.moderator_notes = notes;
      toast(`Report #${activeReport.id} resolved locally (demo mode).`, { type: "success" });
    }
    dialog.close();
    loadReports();
  });

  document.getElementById("btn-dialog-dismiss")?.addEventListener("click", async () => {
    if (!activeReport) return;
    const notes = document.getElementById("mod-notes-input").value.trim();

    try {
      await apiCall(`/groups/moderation/reports/${activeReport.id}/dismiss/`, {
        method: "POST",
        body: { moderator_notes: notes },
      });
      toast(`Report #${activeReport.id} dismissed.`, { type: "info" });
    } catch (err) {
      activeReport.status = "DISMISSED";
      activeReport.moderator_notes = notes;
      toast(`Report #${activeReport.id} dismissed locally (demo mode).`, { type: "info" });
    }
    dialog.close();
    loadReports();
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupDialogActions();

  document.getElementById("mod-filter-status")?.addEventListener("change", loadReports);
  document.getElementById("mod-filter-reason")?.addEventListener("change", loadReports);

  loadReports();
});
