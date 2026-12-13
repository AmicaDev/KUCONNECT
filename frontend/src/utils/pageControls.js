/**
 * Global page controls:
 *  1. Block zoom in / out (pinch, ctrl+wheel, ctrl +/-/0, iOS gestures, double-tap).
 *  2. Soft refresh: F5 / Ctrl+R / Cmd+R refresh app content in place without a
 *     full page reload (no logo splash). Hard refresh (Ctrl+Shift+R, Ctrl+F5,
 *     Shift+F5, Cmd+Shift+R) is left to the browser and shows the splash.
 */

export const HARD_RELOAD_FLAG = "ku_hard_reload";
export const BOOT_CACHE_KEY = "ku_boot_state";
export const SOFT_REFRESH_EVENT = "ku:soft-refresh";

export function readBootCache() {
  try {
    if (sessionStorage.getItem(HARD_RELOAD_FLAG)) {
      sessionStorage.removeItem(HARD_RELOAD_FLAG);
      sessionStorage.removeItem(BOOT_CACHE_KEY);
      localStorage.removeItem(BOOT_CACHE_KEY);
      return null;
    }
    const raw = localStorage.getItem(BOOT_CACHE_KEY) || sessionStorage.getItem(BOOT_CACHE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function writeBootCache(state) {
  try {
    if (state) {
      const json = JSON.stringify(state);
      localStorage.setItem(BOOT_CACHE_KEY, json);
      sessionStorage.setItem(BOOT_CACHE_KEY, json);
    } else {
      clearBootCache();
    }
  } catch {
    // storage unavailable (private mode) - splash will simply show on reload
  }
}

export function clearBootCache() {
  try {
    localStorage.removeItem(BOOT_CACHE_KEY);
    sessionStorage.removeItem(BOOT_CACHE_KEY);
  } catch {
    // ignore storage errors
  }
}

let installed = false;

export function installPageControls() {
  if (installed || typeof window === "undefined") return;
  installed = true;

  // ---- Zoom blocking ----
  const blockCtrlWheel = (e) => {
    if (e.ctrlKey || e.metaKey) e.preventDefault();
  };
  window.addEventListener("wheel", blockCtrlWheel, { passive: false });

  const blockGesture = (e) => e.preventDefault();
  ["gesturestart", "gesturechange", "gestureend"].forEach((evt) =>
    document.addEventListener(evt, blockGesture, { passive: false })
  );

  document.addEventListener(
    "touchmove",
    (e) => {
      if (e.touches && e.touches.length > 1) e.preventDefault();
      if (typeof e.scale === "number" && e.scale !== 1) e.preventDefault();
    },
    { passive: false }
  );

  let lastTouchEnd = 0;
  document.addEventListener(
    "touchend",
    (e) => {
      const now = Date.now();
      const tag = (e.target && e.target.tagName) || "";
      const isField = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
      if (!isField && now - lastTouchEnd <= 300) e.preventDefault();
      lastTouchEnd = now;
    },
    { passive: false }
  );

  // ---- Keyboard: zoom keys + soft / hard refresh ----
  window.addEventListener(
    "keydown",
    (e) => {
      const mod = e.ctrlKey || e.metaKey;
      const key = e.key;

      if (
        mod &&
        (["+", "=", "-", "_", "0"].includes(key) ||
          ["Equal", "Minus", "Digit0", "NumpadAdd", "NumpadSubtract", "Numpad0"].includes(e.code))
      ) {
        e.preventDefault();
        return;
      }

      const isF5 = key === "F5";
      const isR = mod && (key === "r" || key === "R");
      if (!isF5 && !isR) return;

      const hard = e.shiftKey || (isF5 && mod);
      if (hard) {
        // Let the browser perform a true hard reload and show the splash logo.
        try {
          sessionStorage.setItem(HARD_RELOAD_FLAG, "1");
        } catch {
          // ignore
        }
        return;
      }

      e.preventDefault();
      window.dispatchEvent(new CustomEvent(SOFT_REFRESH_EVENT));
    },
    true
  );
}

