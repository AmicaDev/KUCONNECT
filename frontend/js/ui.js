import { icon } from "./icons.js";

let region;
function toastRegion() {
  if (!region) {
    region = document.createElement("div");
    region.className = "toast-region";
    region.setAttribute("role", "status");
    region.setAttribute("aria-live", "polite");
    document.body.appendChild(region);
  }
  return region;
}

// Text is always set with textContent, never innerHTML.
export function toast(message, { type = "info", timeout = 5000 } = {}) {
  const el = document.createElement("div");
  el.className = "toast toast-" + type;
  el.appendChild(icon(type === "error" ? "alert" : type === "success" ? "check" : "bell"));
  const text = document.createElement("span");
  text.textContent = message;
  el.appendChild(text);
  const close = document.createElement("button");
  close.className = "btn btn-ghost btn-icon";
  close.style.minHeight = "2rem"; close.style.width = "2rem";
  close.setAttribute("aria-label", "Dismiss notification");
  close.appendChild(icon("close"));
  const remove = () => el.remove();
  close.addEventListener("click", remove);
  el.appendChild(close);
  toastRegion().appendChild(el);
  if (timeout) setTimeout(remove, timeout);
  return el;
}

export function confirmDialog({ title, message, confirmLabel = "Confirm", cancelLabel = "Cancel", danger = false }) {
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.className = "modal";
    dialog.setAttribute("aria-labelledby", "dlg-title");
    const h = document.createElement("h2"); h.id = "dlg-title"; h.textContent = title;
    const p = document.createElement("p"); p.textContent = message;
    const actions = document.createElement("div"); actions.className = "modal-actions";
    const cancel = document.createElement("button"); cancel.className = "btn btn-ghost"; cancel.textContent = cancelLabel;
    const ok = document.createElement("button"); ok.className = "btn " + (danger ? "btn-danger" : "btn-primary"); ok.textContent = confirmLabel;
    actions.append(cancel, ok);
    dialog.append(h, p, actions);
    document.body.appendChild(dialog);
    const done = (value) => { dialog.close(); dialog.remove(); resolve(value); };
    cancel.addEventListener("click", () => done(false));
    ok.addEventListener("click", () => done(true));
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); done(false); });
    dialog.showModal();
    cancel.focus();
  });
}

export function setupDrawer() {
  const sidebar = document.getElementById("sidebar");
  const scrim = document.querySelector(".scrim");
  const openers = document.querySelectorAll("[data-drawer-open]");
  if (!sidebar || !scrim) return { open() {}, close() {} };
  let lastFocus = null;
  const set = (open) => {
    sidebar.classList.toggle("is-open", open);
    scrim.hidden = !open;
    openers.forEach((b) => b.setAttribute("aria-expanded", String(open)));
    if (open) { lastFocus = document.activeElement; sidebar.querySelector("a, button")?.focus(); }
    else if (lastFocus) lastFocus.focus();
  };
  openers.forEach((b) => b.addEventListener("click", () => set(true)));
  document.querySelectorAll("[data-drawer-close]").forEach((b) => b.addEventListener("click", () => set(false)));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && sidebar.classList.contains("is-open")) set(false); });
  return { open: () => set(true), close: () => set(false) };
}
