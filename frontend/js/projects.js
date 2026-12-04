import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEFAULT_TASKS = [
  { id: 1, title: "Design PostgreSQL database ERD diagram", col: "done", priority: "HIGH", assignee: "Sarah Nambi" },
  { id: 2, title: "Implement Django REST authentication endpoints", col: "done", priority: "HIGH", assignee: "Alex Kateregga" },
  { id: 3, title: "Frontend mobile viewport QA tests & responsive layout", col: "review", priority: "NORMAL", assignee: "Sarah Nambi" },
  { id: 4, title: "Integrate Web Speech API voice synthesis & input", col: "progress", priority: "NORMAL", assignee: "Joan Nakafeero" },
  { id: 5, title: "Draft capstone project documentation & architecture chapter", col: "todo", priority: "HIGH", assignee: "Paul Mukasa" },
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

function getTasks() {
  try {
    const raw = localStorage.getItem("ku_project_tasks");
    if (!raw) {
      localStorage.setItem("ku_project_tasks", JSON.stringify(DEFAULT_TASKS));
      return DEFAULT_TASKS;
    }
    return JSON.parse(raw);
  } catch (e) {
    return DEFAULT_TASKS;
  }
}

function saveTasks(tasks) {
  localStorage.setItem("ku_project_tasks", JSON.stringify(tasks));
}

function renderKanban() {
  const tasks = getTasks();

  const cols = {
    todo: document.getElementById("col-todo"),
    progress: document.getElementById("col-progress"),
    review: document.getElementById("col-review"),
    done: document.getElementById("col-done"),
  };

  const counts = { todo: 0, progress: 0, review: 0, done: 0 };
  Object.values(cols).forEach((c) => { if (c) c.innerHTML = ""; });

  tasks.forEach((t) => {
    const colEl = cols[t.col] || cols.todo;
    counts[t.col] = (counts[t.col] || 0) + 1;

    const priBadge = t.priority === "HIGH" ? '<span class="badge badge-danger" style="font-size:9px;">High</span>' : "";
    const nextCol = t.col === "todo" ? "progress" : t.col === "progress" ? "review" : t.col === "review" ? "done" : null;

    const card = document.createElement("div");
    card.className = "task-card";
    card.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:var(--space-2);">
        <strong style="font-size:var(--text-sm); line-height:1.3;">${t.title}</strong>
        ${priBadge}
      </div>
      <div style="display:flex; justify-content:space-between; align-items:center; margin-top:var(--space-2); font-size:var(--text-xs);">
        <span class="muted">👤 ${t.assignee}</span>
        ${nextCol ? `<button type="button" class="btn btn-ghost btn-advance-task" data-id="${t.id}" data-next="${nextCol}" style="min-height:1.75rem; padding:0 0.5rem; font-size:10px;">Advance &rarr;</button>` : '<span class="badge badge-success" style="font-size:9px;">Completed</span>'}
      </div>
    `;

    colEl.appendChild(card);
  });

  document.getElementById("badge-todo").textContent = String(counts.todo);
  document.getElementById("badge-progress").textContent = String(counts.progress);
  document.getElementById("badge-review").textContent = String(counts.review);
  document.getElementById("badge-done").textContent = String(counts.done);

  document.querySelectorAll(".btn-advance-task").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = parseInt(btn.dataset.id, 10);
      const next = btn.dataset.next;
      const all = getTasks();
      const task = all.find((x) => x.id === id);
      if (task) {
        task.col = next;
        saveTasks(all);
        renderKanban();
        toast(`Task advanced to ${next}!`, { type: "success" });
      }
    });
  });
}

function setupModal() {
  const modal = document.getElementById("task-modal");
  const btnOpen = document.getElementById("btn-add-task");
  const btnCancel = document.getElementById("btn-cancel-task");
  const form = document.getElementById("task-form");

  btnOpen?.addEventListener("click", () => modal.showModal());
  btnCancel?.addEventListener("click", () => modal.close());

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    const title = document.getElementById("task-title").value.trim();
    const col = document.getElementById("task-col").value;
    const priority = document.getElementById("task-priority").value;
    const assignee = document.getElementById("task-assignee").value.trim() || "Unassigned";

    const all = getTasks();
    all.push({
      id: Date.now(),
      title,
      col,
      priority,
      assignee,
    });
    saveTasks(all);

    modal.close();
    form.reset();
    renderKanban();
    toast("New task created!", { type: "success" });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupModal();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  renderKanban();
});
