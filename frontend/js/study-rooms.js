import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEMO_PEERS = [
  { id: 1, name: "Sarah Nambi", avatar_color: "#12306b", goal: "Review Database Normalization (3NF & BCNF)", is_focusing: true },
  { id: 2, name: "Alex Kateregga", avatar_color: "#0284c7", goal: "Complete Operating Systems Lab Assignment 2", is_focusing: true },
  { id: 3, name: "Joan Nakafeero", avatar_color: "#16a34a", goal: "Read Commercial Law chapter on Breach of Contract", is_focusing: true },
  { id: 4, name: "Paul Mukasa", avatar_color: "#d97706", goal: "Organize revision questions for midterm tests", is_focusing: false },
];

let timerInterval = null;
let secondsRemaining = 25 * 60;
let isRunning = false;
let isBreak = false;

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

function updateTimerDisplay() {
  const mins = Math.floor(secondsRemaining / 60);
  const secs = secondsRemaining % 60;
  const str = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  const el = document.getElementById("timer-number");
  if (el) el.textContent = str;
}

function toggleTimer() {
  const btn = document.getElementById("btn-timer-toggle");
  if (isRunning) {
    clearInterval(timerInterval);
    isRunning = false;
    if (btn) btn.textContent = "Resume";
  } else {
    isRunning = true;
    if (btn) btn.textContent = "Pause";
    timerInterval = setInterval(() => {
      if (secondsRemaining > 0) {
        secondsRemaining--;
        updateTimerDisplay();
      } else {
        clearInterval(timerInterval);
        isRunning = false;
        isBreak = !isBreak;
        secondsRemaining = isBreak ? 5 * 60 : 25 * 60;
        updateTimerDisplay();
        const badge = document.getElementById("timer-mode-badge");
        if (badge) {
          badge.textContent = isBreak ? "Short Break (5 min)" : "Focus Session (25 min)";
          badge.className = isBreak ? "badge badge-success" : "badge badge-info";
        }
        if (btn) btn.textContent = "Start " + (isBreak ? "Break" : "Focus");
        toast(isBreak ? "Focus session complete! Take a 5-minute break." : "Break over! Time to focus.", { type: "success" });
      }
    }, 1000);
  }
}

function resetTimer() {
  clearInterval(timerInterval);
  isRunning = false;
  isBreak = false;
  secondsRemaining = 25 * 60;
  updateTimerDisplay();
  const btn = document.getElementById("btn-timer-toggle");
  if (btn) btn.textContent = "Start Focus";
  const badge = document.getElementById("timer-mode-badge");
  if (badge) {
    badge.textContent = "Focus Session (25 min)";
    badge.className = "badge badge-info";
  }
}

function renderPeers() {
  const container = document.getElementById("peers-list");
  if (!container) return;

  container.innerHTML = DEMO_PEERS.map(
    (p) => `
    <div style="display:flex; align-items:center; gap:var(--space-2); padding:var(--space-2); border-radius:var(--radius-md); background:var(--bg); border:1px solid var(--border);">
      <div class="avatar" style="width:2rem; height:2rem; font-size:11px; background:${p.avatar_color};">
        ${p.name.slice(0, 2).toUpperCase()}
      </div>
      <div style="flex:1; min-width:0;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <strong style="font-size:var(--text-xs);">${p.name}</strong>
          ${p.is_focusing ? '<span class="badge badge-success" style="font-size:9px;">Focusing</span>' : '<span class="badge" style="font-size:9px;">Idle</span>'}
        </div>
        <p class="muted" style="margin:2px 0 0 0; font-size:11px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
          🎯 ${p.goal}
        </p>
      </div>
    </div>
  `
  ).join("");
}

function setupGoalTracker() {
  document.getElementById("btn-set-goal")?.addEventListener("click", () => {
    const val = document.getElementById("study-goal-input")?.value.trim();
    if (val) {
      DEMO_PEERS[0].goal = val;
      renderPeers();
      toast("Study goal updated!", { type: "success" });
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  updateTimerDisplay();
  renderPeers();
  setupGoalTracker();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));

  document.getElementById("btn-timer-toggle")?.addEventListener("click", toggleTimer);
  document.getElementById("btn-timer-reset")?.addEventListener("click", resetTimer);
});
