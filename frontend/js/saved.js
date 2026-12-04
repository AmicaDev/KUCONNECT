import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEFAULT_SAVED = [
  {
    id: 1,
    type: "COURSE_NOTE",
    title: "Database Systems: Normalization 1NF to BCNF",
    content: "3NF eliminates transitive dependencies: all non-key attributes must directly depend on the candidate key. BCNF enforces that every determinant is a superkey.",
    saved_at: new Date(Date.now() - 1000 * 60 * 360).toISOString(),
  },
  {
    id: 2,
    type: "FAQ",
    title: "How to Clear Tuition and Obtain Examination Permits",
    content: "Clear at least 60% of tuition before mid-semester tests. 100% financial clearance is mandatory to download the digital examination permit before final sitting.",
    saved_at: new Date(Date.now() - 1000 * 60 * 1440).toISOString(),
  },
  {
    id: 3,
    type: "DEADLINE",
    title: "Final Tuition Settlement Deadline",
    content: "Friday, 2 May 2025. Last date to verify banking slips and clear fee balances for Semester 2.",
    saved_at: new Date(Date.now() - 1000 * 60 * 2880).toISOString(),
  },
];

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

function getSavedItems() {
  try {
    const raw = localStorage.getItem("ku_saved_resources");
    if (!raw) {
      localStorage.setItem("ku_saved_resources", JSON.stringify(DEFAULT_SAVED));
      return DEFAULT_SAVED;
    }
    return JSON.parse(raw);
  } catch (e) {
    return DEFAULT_SAVED;
  }
}

function renderSaved() {
  const container = document.getElementById("saved-list");
  const filterType = document.getElementById("saved-filter-type")?.value || "";
  if (!container) return;

  const items = getSavedItems();
  const filtered = items.filter((x) => !filterType || x.type === filterType);

  if (!filtered.length) {
    container.innerHTML = '<p class="muted" style="text-align:center; padding:var(--space-5);">No saved resources found. Bookmark course notes from Course AI or FAQs to view them here.</p>';
    return;
  }

  container.innerHTML = filtered
    .map((item) => {
      const typeLabel = item.type === "COURSE_NOTE" ? "Course Study Note" : item.type === "FAQ" ? "Knowledge Base FAQ" : "Calendar Deadline";
      const dateStr = item.saved_at ? new Date(item.saved_at).toLocaleDateString("en-GB") : "";

      return `
      <div class="panel glass" data-id="${item.id}">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:var(--space-2); margin-bottom:var(--space-2); flex-wrap:wrap;">
          <div>
            <h2 style="margin:0; font-size:var(--text-md);">${item.title}</h2>
            <span class="muted" style="font-size:10px;">Saved on ${dateStr}</span>
          </div>
          <span class="badge badge-info" style="font-size:10px;">${typeLabel}</span>
        </div>
        <div style="font-size:var(--text-sm); line-height:1.5; color:var(--ink-muted); margin-bottom:var(--space-3);">
          ${item.content}
        </div>
        <div style="display:flex; justify-content:flex-end; gap:var(--space-2);">
          <button class="btn btn-ghost btn-copy-resource" data-id="${item.id}" style="min-height:2rem; padding:0 0.75rem; font-size:var(--text-xs);" type="button">Copy</button>
          <button class="btn btn-ghost btn-delete-resource" data-id="${item.id}" style="min-height:2rem; padding:0 0.75rem; font-size:var(--text-xs); color:var(--danger);" type="button">Remove</button>
        </div>
      </div>
    `;
    })
    .join("");

  container.querySelectorAll(".btn-copy-resource").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = parseInt(btn.dataset.id, 10);
      const item = items.find((x) => x.id === id);
      if (item) {
        navigator.clipboard.writeText(`${item.title}\n\n${item.content}`);
        toast("Copied to clipboard!", { type: "success" });
      }
    });
  });

  container.querySelectorAll(".btn-delete-resource").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = parseInt(btn.dataset.id, 10);
      const updated = items.filter((x) => x.id !== id);
      localStorage.setItem("ku_saved_resources", JSON.stringify(updated));
      toast("Resource removed.", { type: "info" });
      renderSaved();
    });
  });
}

function setupActions() {
  document.getElementById("btn-clear-saved")?.addEventListener("click", () => {
    localStorage.setItem("ku_saved_resources", "[]");
    toast("All saved resources cleared.", { type: "info" });
    renderSaved();
  });

  document.getElementById("saved-filter-type")?.addEventListener("change", renderSaved);
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupActions();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  renderSaved();
});
