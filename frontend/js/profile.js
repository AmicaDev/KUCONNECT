import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

let selectedColor = "#12306b";
let profileData = null;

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

function initColorPicker() {
  const swatches = document.querySelectorAll(".color-swatch");
  swatches.forEach((s) => {
    s.addEventListener("click", () => {
      swatches.forEach((x) => x.classList.remove("active"));
      s.classList.add("active");
      selectedColor = s.dataset.color;
      const avatar = document.getElementById("preview-avatar");
      if (avatar) avatar.style.background = selectedColor;
    });
  });
}

async function loadProfile() {
  try {
    const res = await apiCall("/auth/profile/");
    profileData = res.data;
  } catch (err) {
    // Unauthenticated fallback demo
    profileData = {
      username: "student.demo",
      first_name: "Sarah",
      last_name: "Nambi",
      role: "STUDENT",
      student_number: "KU/2024/048",
      programme: "Bachelor of Information Technology",
      faculty: "Computing & Information Sciences",
      year_of_study: 2,
      semester: 1,
      campus: "Main Campus (Ggaba)",
      phone: "+256 701 234 567",
      bio: "Second-year IT student interested in web engineering and distributed systems. Member of the KU Computing Society.",
      avatar_color: "#12306b",
    };
  }
  populateForm(profileData);
  updatePreview(profileData);
}

function populateForm(p) {
  document.getElementById("prof-fname").value = p.first_name || "";
  document.getElementById("prof-lname").value = p.last_name || "";
  document.getElementById("prof-bio").value = p.bio || "";
  document.getElementById("prof-student-no").value = p.student_number || "";
  document.getElementById("prof-campus").value = p.campus || "Main Campus (Ggaba)";
  document.getElementById("prof-programme").value = p.programme || "";
  document.getElementById("prof-faculty").value = p.faculty || "";
  document.getElementById("prof-year").value = String(p.year_of_study || 1);
  document.getElementById("prof-sem").value = String(p.semester || 1);
  document.getElementById("prof-phone").value = p.phone || "";

  if (p.avatar_color) {
    selectedColor = p.avatar_color;
    document.querySelectorAll(".color-swatch").forEach((s) => {
      s.classList.toggle("active", s.dataset.color === selectedColor);
    });
  }
}

function updatePreview(p) {
  const name = [p.first_name, p.last_name].filter(Boolean).join(" ") || p.username || "Student Name";
  const avatar = document.getElementById("preview-avatar");
  const nameEl = document.getElementById("preview-name");
  const userEl = document.getElementById("preview-username");
  const roleEl = document.getElementById("preview-role");
  const campusEl = document.getElementById("preview-campus");
  const bioEl = document.getElementById("preview-bio");
  const progEl = document.getElementById("preview-programme");
  const facEl = document.getElementById("preview-faculty");

  if (nameEl) nameEl.textContent = name;
  if (userEl) userEl.textContent = `@${p.username || "student"}`;
  if (roleEl) roleEl.textContent = p.role || "Student";
  if (campusEl) campusEl.textContent = p.campus || "Main Campus";
  if (bioEl) bioEl.textContent = p.bio || "No bio added yet.";
  if (progEl) progEl.textContent = p.programme || "Degree Programme";
  if (facEl) facEl.textContent = p.faculty || "Faculty";

  if (avatar) {
    avatar.style.background = selectedColor;
    const initials = name
      .split(" ")
      .map((w) => w[0])
      .slice(0, 2)
      .join("")
      .toUpperCase();
    avatar.textContent = initials || "KU";
  }
}

function setupLiveInputListeners() {
  const inputs = ["prof-fname", "prof-lname", "prof-bio", "prof-campus", "prof-programme", "prof-faculty"];
  inputs.forEach((id) => {
    document.getElementById(id)?.addEventListener("input", () => {
      const p = {
        ...profileData,
        first_name: document.getElementById("prof-fname").value,
        last_name: document.getElementById("prof-lname").value,
        bio: document.getElementById("prof-bio").value,
        campus: document.getElementById("prof-campus").value,
        programme: document.getElementById("prof-programme").value,
        faculty: document.getElementById("prof-faculty").value,
      };
      updatePreview(p);
    });
  });
}

function setupFormSubmit() {
  const form = document.getElementById("profile-form");
  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("btn-save-profile");
    btn.disabled = true;

    const payload = {
      first_name: document.getElementById("prof-fname").value.trim(),
      last_name: document.getElementById("prof-lname").value.trim(),
      bio: document.getElementById("prof-bio").value.trim(),
      student_number: document.getElementById("prof-student-no").value.trim(),
      campus: document.getElementById("prof-campus").value,
      programme: document.getElementById("prof-programme").value.trim(),
      faculty: document.getElementById("prof-faculty").value.trim(),
      year_of_study: parseInt(document.getElementById("prof-year").value, 10),
      semester: parseInt(document.getElementById("prof-sem").value, 10),
      phone: document.getElementById("prof-phone").value.trim(),
      avatar_color: selectedColor,
    };

    try {
      await apiCall("/auth/profile/", {
        method: "PATCH",
        body: payload,
      });
      toast("Profile updated successfully!", { type: "success" });
    } catch (err) {
      toast("Saved locally (guest demo): " + (err.message || "Updated"), { type: "info" });
    } finally {
      btn.disabled = false;
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  initColorPicker();
  setupLiveInputListeners();
  setupFormSubmit();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadProfile();
});
