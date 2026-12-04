import { ApiError, apiRequest } from "./api.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { setupDrawer, toast } from "./ui.js";

const ALLOWED = ["SUPERADMIN", "ADMIN", "KNOWLEDGE_ADMIN"];
const $ = (s) => document.querySelector(s);
const $$ = (s) => document.querySelectorAll(s);

let categories = [];
let currentType = "faqs"; // "faqs" | "articles" | "categories"
let currentRecord = null; // for modal actions

function statusBadge(status) {
  const map = {
    PUBLISHED: ["Published", "badge-published"],
    VERIFIED: ["Verified", "badge-verified-status"],
    PENDING_REVIEW: ["Pending Review", "badge-pending"],
    DRAFT: ["Draft", "badge-draft"],
    EXPIRED: ["Expired", "badge-expired"],
    ARCHIVED: ["Archived", "badge-archived"],
  };
  const [label, cls] = map[status] || [status, "badge-draft"];
  return `<span class="badge ${cls}">${label}</span>`;
}

async function loadCategories() {
  try {
    const res = await apiRequest("/knowledge/categories/");
    categories = Array.isArray(res) ? res : res.results || [];
    const filterCat = $("#filter-category");
    const recCat = $("#rec-category");
    filterCat.replaceChildren(new Option("All categories", ""));
    recCat.replaceChildren(new Option("Select category…", ""));
    categories.forEach((c) => {
      filterCat.add(new Option(c.name, c.slug));
      recCat.add(new Option(c.name, c.slug));
    });
  } catch (err) {
    console.error("Failed to load categories", err);
  }
}

async function loadRecords() {
  const tbody = $("#records-body");
  tbody.innerHTML = '<tr><td colspan="7" class="muted">Loading records…</td></tr>';

  const params = new URLSearchParams();
  const q = $("#filter-q").value.trim();
  const status = $("#filter-status").value;
  const category = $("#filter-category").value;
  const lang = $("#filter-lang").value;
  const due = $("#filter-due").checked;

  if (q) params.set("q", q);
  if (status) params.set("status", status);
  if (category) params.set("category", category);
  if (lang) params.set("language", lang);
  if (due) params.set("due_for_review", "1");

  const endpoint = `/knowledge/${currentType}/?${params.toString()}`;
  try {
    const res = await apiRequest(endpoint);
    const records = Array.isArray(res) ? res : res.results || [];
    if (!records.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="muted">No records found matching filters.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    records.forEach((rec) => {
      const tr = document.createElement("tr");
      const title = rec.question || rec.title || "Untitled";
      const catName = rec.category ? rec.category.name : "—";
      const verified = rec.verified_date ? new Date(rec.verified_date).toLocaleDateString() : "—";
      const reviewDue = rec.review_date ? new Date(rec.review_date).toLocaleDateString() : "—";

      tr.innerHTML = `
        <td><strong>${escapeHtml(title)}</strong></td>
        <td>${escapeHtml(catName)}</td>
        <td>${rec.language.toUpperCase()}</td>
        <td>${statusBadge(rec.status)}</td>
        <td>${verified}</td>
        <td>${reviewDue}</td>
        <td class="actions">
          <button class="btn btn-ghost btn-sm" data-action="edit">Edit</button>
          <button class="btn btn-ghost btn-sm" data-action="transition">Status</button>
          <button class="btn btn-ghost btn-sm" data-action="versions">Versions</button>
          ${rec.status === "DRAFT" || rec.status === "ARCHIVED" ? '<button class="btn btn-ghost btn-sm text-danger" data-action="delete">Delete</button>' : ""}
        </td>
      `;

      tr.querySelector('[data-action="edit"]').addEventListener("click", () => openEditModal(rec));
      tr.querySelector('[data-action="transition"]').addEventListener("click", () => openTransitionModal(rec));
      tr.querySelector('[data-action="versions"]').addEventListener("click", () => openVersionsModal(rec));
      const delBtn = tr.querySelector('[data-action="delete"]');
      if (delBtn) {
        delBtn.addEventListener("click", () => deleteRecord(rec));
      }
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="text-danger">Failed to load records: ${err.message}</td></tr>`;
  }
}

async function loadCategoriesView() {
  const tbody = $("#categories-body");
  tbody.innerHTML = '<tr><td colspan="5" class="muted">Loading categories…</td></tr>';
  try {
    const res = await apiRequest("/knowledge/categories/");
    const list = Array.isArray(res) ? res : res.results || [];
    if (!list.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="muted">No categories created yet.</td></tr>';
      return;
    }
    tbody.innerHTML = "";
    list.forEach((c) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><strong>${escapeHtml(c.name)}</strong></td>
        <td><code>${escapeHtml(c.slug)}</code></td>
        <td>${escapeHtml(c.description || "—")}</td>
        <td>${c.is_active ? '<span class="badge badge-published">Active</span>' : '<span class="badge badge-draft">Inactive</span>'}</td>
        <td class="actions">
          <button class="btn btn-ghost btn-sm" data-action="edit">Edit</button>
          <button class="btn btn-ghost btn-sm" data-action="toggle">${c.is_active ? "Deactivate" : "Activate"}</button>
        </td>
      `;
      tr.querySelector('[data-action="edit"]').addEventListener("click", () => openCategoryModal(c));
      tr.querySelector('[data-action="toggle"]').addEventListener("click", async () => {
        try {
          await apiRequest(`/knowledge/categories/${c.slug}/`, {
            method: "PATCH",
            body: { is_active: !c.is_active },
          });
          toast(`Category ${c.name} updated.`, { type: "success" });
          loadCategories();
          loadCategoriesView();
        } catch (err) {
          toast(err.message, { type: "error" });
        }
      });
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-danger">${err.message}</td></tr>`;
  }
}

function openEditModal(rec = null) {
  currentRecord = rec;
  const isFAQ = currentType === "faqs";
  $("#modal-record-title").textContent = rec ? `Edit ${isFAQ ? "FAQ" : "Article"}` : `New ${isFAQ ? "FAQ" : "Article"}`;
  $("#lbl-title").textContent = isFAQ ? "Question" : "Article Title";
  $("#lbl-content").textContent = isFAQ ? "Answer" : "Article Content";
  $("#field-summary").hidden = isFAQ;

  $("#rec-title").value = rec ? (rec.question || rec.title || "") : "";
  $("#rec-summary").value = rec && rec.summary ? rec.summary : "";
  $("#rec-content").value = rec ? (rec.answer || rec.content || "") : "";
  $("#rec-category").value = rec && rec.category ? rec.category.slug : "";
  $("#rec-language").value = rec ? rec.language : "en";
  $("#rec-keywords").value = rec && rec.keywords ? rec.keywords : "";
  $("#rec-priority").value = rec ? rec.priority : 0;
  $("#rec-effective").value = rec && rec.effective_date ? rec.effective_date : "";

  $("#modal-record").showModal();
}

async function saveRecord(e) {
  e.preventDefault();
  const isFAQ = currentType === "faqs";
  const body = {
    category: $("#rec-category").value,
    language: $("#rec-language").value,
    keywords: $("#rec-keywords").value.trim(),
    priority: parseInt($("#rec-priority").value || "0", 10),
    effective_date: $("#rec-effective").value || null,
  };
  if (isFAQ) {
    body.question = $("#rec-title").value.trim();
    body.answer = $("#rec-content").value.trim();
  } else {
    body.title = $("#rec-title").value.trim();
    body.summary = $("#rec-summary").value.trim();
    body.content = $("#rec-content").value.trim();
  }

  const btn = $("#btn-save-record");
  btn.disabled = true;
  try {
    if (currentRecord) {
      await apiRequest(`/knowledge/${currentType}/${currentRecord.public_id}/`, {
        method: "PATCH",
        body,
      });
      toast("Record saved successfully.", { type: "success" });
    } else {
      await apiRequest(`/knowledge/${currentType}/`, {
        method: "POST",
        body,
      });
      toast("Draft record created.", { type: "success" });
    }
    $("#modal-record").close();
    loadRecords();
  } catch (err) {
    toast(err.message, { type: "error" });
  } finally {
    btn.disabled = false;
  }
}

function openTransitionModal(rec) {
  currentRecord = rec;
  $("#trans-current-status").textContent = `Current status: ${rec.status}`;
  $("#trans-reason").value = "";
  const dateInput = $("#trans-date");
  const today = new Date().toISOString().split("T")[0];
  dateInput.min = today;
  dateInput.value = rec.review_date || "";
  $("#modal-transition").showModal();
}

async function applyTransition(e) {
  e.preventDefault();
  const action = $("#trans-action").value;
  const reason = $("#trans-reason").value.trim();
  const review_date = $("#trans-date").value || null;

  try {
    await apiRequest(`/knowledge/${currentType}/${currentRecord.public_id}/transition/`, {
      method: "POST",
      body: { action, reason, review_date },
    });
    toast(`Status transitioned with '${action}'.`, { type: "success" });
    $("#modal-transition").close();
    loadRecords();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function openVersionsModal(rec) {
  const list = $("#versions-list");
  list.innerHTML = '<p class="muted">Loading version history…</p>';
  $("#modal-versions").showModal();

  try {
    const versions = await apiRequest(`/knowledge/${currentType}/${rec.public_id}/versions/`);
    if (!versions.length) {
      list.innerHTML = '<p class="muted">No earlier versions found.</p>';
      return;
    }
    list.innerHTML = "";
    versions.forEach((v) => {
      const item = document.createElement("div");
      item.className = "timeline-item";
      const date = new Date(v.created_at).toLocaleString();
      const changedBy = v.changed_by_name || "System";
      item.innerHTML = `
        <div class="timeline-meta">
          <strong>Version ${v.version}</strong>
          <span>${date} by ${escapeHtml(changedBy)}</span>
        </div>
        <p><strong>Reason:</strong> ${escapeHtml(v.change_reason || "Content update")}</p>
        <pre class="code-preview">${escapeHtml(v.question || v.title || "")}\n\n${escapeHtml(v.answer || v.content || "")}</pre>
      `;
      list.appendChild(item);
    });
  } catch (err) {
    list.innerHTML = `<p class="text-danger">${err.message}</p>`;
  }
}

async function deleteRecord(rec) {
  if (!confirm(`Are you sure you want to delete '${rec.question || rec.title}'?`)) return;
  try {
    await apiRequest(`/knowledge/${currentType}/${rec.public_id}/`, { method: "DELETE" });
    toast("Record deleted.", { type: "info" });
    loadRecords();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

function openCategoryModal(cat = null) {
  currentRecord = cat;
  $("#modal-cat-title").textContent = cat ? "Edit Category" : "New Category";
  $("#cat-name").value = cat ? cat.name : "";
  $("#cat-slug").value = cat ? cat.slug : "";
  $("#cat-slug").disabled = Boolean(cat);
  $("#cat-desc").value = cat ? (cat.description || "") : "";
  $("#cat-active").checked = cat ? cat.is_active : true;
  $("#modal-cat").showModal();
}

async function saveCategory(e) {
  e.preventDefault();
  const slug = $("#cat-slug").value.trim().toLowerCase();
  const body = {
    name: $("#cat-name").value.trim(),
    description: $("#cat-desc").value.trim(),
    is_active: $("#cat-active").checked,
  };
  try {
    if (currentRecord) {
      await apiRequest(`/knowledge/categories/${currentRecord.slug}/`, {
        method: "PATCH",
        body,
      });
      toast("Category updated.", { type: "success" });
    } else {
      body.slug = slug;
      await apiRequest("/knowledge/categories/", {
        method: "POST",
        body,
      });
      toast("Category created.", { type: "success" });
    }
    $("#modal-cat").close();
    loadCategories();
    loadCategoriesView();
  } catch (err) {
    toast(err.message, { type: "error" });
  }
}

async function submitImport(e) {
  e.preventDefault();
  const file = $("#import-file").files[0];
  if (!file) return;

  const dryRun = $("#import-dryrun").checked;
  const partial = $("#import-partial").checked;
  const formData = new FormData();
  formData.append("file", file);
  formData.append("dry_run", dryRun ? "1" : "0");
  formData.append("partial", partial ? "1" : "0");

  const btn = $("#btn-submit-import");
  const resDiv = $("#import-results");
  btn.disabled = true;
  resDiv.innerHTML = '<p class="muted">Processing CSV file…</p>';

  try {
    const res = await apiRequest("/knowledge/faqs/import/", {
      method: "POST",
      body: formData,
    });
    resDiv.innerHTML = `
      <div class="state ${res.errors && res.errors.length ? "state-error" : ""}">
        <p><strong>Processed:</strong> ${res.total_rows || 0} rows</p>
        <p><strong>Imported / Valid:</strong> ${res.created_count || 0}</p>
        <p><strong>Skipped:</strong> ${res.skipped_count || 0}</p>
        ${res.errors && res.errors.length ? `<div class="code-preview">${res.errors.join("\n")}</div>` : ""}
      </div>
    `;
    toast(dryRun ? "Dry run complete." : "Import completed.", { type: "success" });
    if (!dryRun) loadRecords();
  } catch (err) {
    resDiv.innerHTML = `<p class="text-danger">${err.message}</p>`;
  } finally {
    btn.disabled = false;
  }
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function switchTab(type) {
  currentType = type;
  $("#tab-faqs").setAttribute("aria-selected", type === "faqs");
  $("#tab-articles").setAttribute("aria-selected", type === "articles");
  $("#tab-categories").setAttribute("aria-selected", type === "categories");

  if (type === "categories") {
    $("#panel-records").hidden = true;
    $("#panel-categories").hidden = false;
    $("#btn-new").hidden = true;
    $("#btn-import").hidden = true;
    $("#btn-export").hidden = true;
    loadCategoriesView();
  } else {
    $("#panel-records").hidden = false;
    $("#panel-categories").hidden = true;
    $("#btn-new").hidden = false;
    $("#btn-import").hidden = type !== "faqs";
    $("#btn-export").hidden = type !== "faqs";
    loadRecords();
  }
}

async function init() {
  initTheme($("[data-theme-toggle]"));
  $$("[data-icon]").forEach((n) => n.prepend(icon(n.dataset.icon)));
  setupDrawer();
  registerServiceWorker();

  const gate = $("#gate");
  let session;
  try {
    session = await apiRequest("/auth/session/");
  } catch (err) {
    gate.textContent = err.message;
    return;
  }
  if (!session.authenticated) {
    location.replace("/login?next=/admin/knowledge");
    return;
  }
  if (!ALLOWED.includes(session.user.role)) {
    gate.textContent = "You do not have access to Knowledge Base management. It is restricted to knowledge managers.";
    return;
  }
  gate.hidden = true;
  $("#view").hidden = false;

  await loadCategories();
  loadRecords();

  $("#tab-faqs").addEventListener("click", () => switchTab("faqs"));
  $("#tab-articles").addEventListener("click", () => switchTab("articles"));
  $("#tab-categories").addEventListener("click", () => switchTab("categories"));

  $("#filter-q").addEventListener("input", debounce(loadRecords, 300));
  $("#filter-status").addEventListener("change", loadRecords);
  $("#filter-category").addEventListener("change", loadRecords);
  $("#filter-lang").addEventListener("change", loadRecords);
  $("#filter-due").addEventListener("change", loadRecords);
  $("#btn-refresh").addEventListener("click", loadRecords);

  $("#btn-new").addEventListener("click", () => openEditModal());
  $("#form-record").addEventListener("submit", saveRecord);
  $("#form-transition").addEventListener("submit", applyTransition);
  $("#btn-new-category").addEventListener("click", () => openCategoryModal());
  $("#form-cat").addEventListener("submit", saveCategory);
  $("#btn-import").addEventListener("click", () => {
    $("#import-results").innerHTML = "";
    $("#form-import").reset();
    $("#modal-import").showModal();
  });
  $("#form-import").addEventListener("submit", submitImport);

  $$("[data-close-modal]").forEach((b) => {
    b.addEventListener("click", () => b.closest("dialog").close());
  });
}

function debounce(fn, ms) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

init();
