export const FONT_SIZE_OPTIONS = [
  { value: "small", label: "Small", size: "13px" },
  { value: "default", label: "Medium (Default)", size: "14.5px" },
  { value: "large", label: "Large", size: "16.5px" },
  { value: "xlarge", label: "Extra Large", size: "18.5px" },
];

export const FONT_STYLE_OPTIONS = [
  { value: "sans", label: "Modern Sans", family: "'Plus Jakarta Sans', 'Inter', system-ui, -apple-system, sans-serif" },
  { value: "serif", label: "Editorial Serif", family: "Georgia, Cambria, 'Times New Roman', serif" },
  { value: "mono", label: "Code Mono", family: "'JetBrains Mono', 'Fira Code', Consolas, monospace" },
  { value: "rounded", label: "Soft Rounded", family: "'Nunito', 'Quicksand', 'Segoe UI', system-ui, sans-serif" },
];

export const FONT_SIZE_MAP = Object.fromEntries(FONT_SIZE_OPTIONS.map((o) => [o.value, o.size]));
export const FONT_FAMILY_MAP = Object.fromEntries(FONT_STYLE_OPTIONS.map((o) => [o.value, o.family]));

export function getChatTypographyStyle(prefs = {}) {
  return {
    fontSize: FONT_SIZE_MAP[prefs?.font_size] || "14.5px",
    fontFamily: FONT_FAMILY_MAP[prefs?.font_style] || FONT_FAMILY_MAP.sans,
    lineHeight: 1.55,
  };
}

export async function copyToClipboard(text) {
  const value = String(text ?? "");
  if (!value) return false;
  try {
    if (navigator?.clipboard?.writeText) {
      await navigator.clipboard.writeText(value);
      return true;
    }
  } catch {
    // Fallback below
  }
  try {
    const el = document.createElement("textarea");
    el.value = value;
    el.setAttribute("readonly", "");
    el.style.position = "fixed";
    el.style.opacity = "0";
    document.body.appendChild(el);
    el.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(el);
    return ok;
  } catch {
    return false;
  }
}
