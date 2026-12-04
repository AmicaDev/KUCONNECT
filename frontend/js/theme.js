// Light, dark or system theme. "system" removes the attribute so CSS follows the OS.
const KEY = "ku-theme";
const ORDER = ["system", "light", "dark"];

export function getTheme() {
  try {
    const stored = localStorage.getItem(KEY);
    return ORDER.includes(stored) ? stored : "system";
  } catch (error) {
    return "system";
  }
}

export function applyTheme(theme) {
  const root = document.documentElement;
  if (theme === "light" || theme === "dark") root.dataset.theme = theme;
  else delete root.dataset.theme;
  const dark = theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", dark ? "#0a1226" : "#12306b");
}

export function setTheme(theme) {
  try { localStorage.setItem(KEY, theme); } catch (error) { /* storage can be unavailable */ }
  applyTheme(theme);
}

export function cycleTheme() {
  const next = ORDER[(ORDER.indexOf(getTheme()) + 1) % ORDER.length];
  setTheme(next);
  return next;
}

export function initTheme(button) {
  applyTheme(getTheme());
  if (!button) return;
  const label = () => { button.setAttribute("aria-label", "Theme: " + getTheme() + ". Change theme"); };
  label();
  button.addEventListener("click", () => { cycleTheme(); label(); });
}
