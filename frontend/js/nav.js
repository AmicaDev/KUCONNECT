import { SHIPPED_PHASE } from "./config.js";
import { icon } from "./icons.js";
import { toast } from "./ui.js";

// `phase` is the phase in which the destination page ships.
export const NAV_ITEMS = [
  { label: "Home", href: "/home", icon: "home", phase: 23 },
  { label: "KU AI Assistant", short: "KU AI", href: "/chat", icon: "ai", phase: 7 },
  { label: "My KU", short: "My KU", href: "/my-ku", icon: "cap", phase: 12 },
  { label: "Programmes", short: "Programmes", href: "/programmes", icon: "book", phase: 13 },
  { label: "Academic Calendar", short: "Calendar", href: "/calendar", icon: "board", phase: 14 },
  { label: "Staff Directory", short: "Directory", href: "/directory", icon: "users", phase: 14 },
  { label: "Messages", href: "/messages", icon: "message", phase: 18 },
  { label: "Groups", href: "/groups", icon: "users", phase: 20 },
  { label: "Discover", href: "/discover", icon: "compass", phase: 23 },
  { label: "Study Rooms", href: "/study-rooms", icon: "book", phase: 26 },
  { label: "Course AI", href: "/course-ai", icon: "cap", phase: 24 },
  { label: "Projects", href: "/projects", icon: "board", phase: 27 },
  { label: "Saved Resources", href: "/saved", icon: "bookmark", phase: 25 },
  { label: "Notifications", href: "/notifications", icon: "bell", phase: 11 },
  { label: "My Profile", href: "/profile", icon: "user", phase: 17 },
  { label: "Settings", href: "/settings", icon: "gear", phase: 17 },
];

// previewAll is for development pages only: it shows every item and explains that it is not built yet.
export function visibleItems(previewAll = false) {
  return NAV_ITEMS.filter((item) => previewAll || item.phase <= SHIPPED_PHASE);
}

function link(item, previewAll, shortLabel = false) {
  const a = document.createElement("a");
  a.href = previewAll ? "#" : item.href;
  a.append(icon(item.icon));
  const span = document.createElement("span");
  span.textContent = shortLabel ? item.short || item.label : item.label;
  a.append(span);
  if (location.pathname === item.href) a.setAttribute("aria-current", "page");
  if (previewAll) {
    a.addEventListener("click", (event) => {
      event.preventDefault();
      toast(item.label + " ships in phase " + item.phase + ".", { type: "info" });
    });
  }
  return a;
}

export function renderNav(sidebarNav, bottomNav, { previewAll = false, onMore } = {}) {
  const items = visibleItems(previewAll);
  if (sidebarNav) sidebarNav.replaceChildren(...items.map((i) => link(i, previewAll)));
  if (bottomNav) {
    const main = items.slice(0, 4).map((i) => link(i, previewAll, true));
    const more = document.createElement("button");
    more.type = "button";
    more.append(icon("menu"));
    const label = document.createElement("span"); label.textContent = "More"; more.append(label);
    more.setAttribute("data-drawer-open", "");
    more.setAttribute("aria-controls", "sidebar");
    if (onMore) more.addEventListener("click", onMore);
    bottomNav.replaceChildren(...main, more);
  }
}
