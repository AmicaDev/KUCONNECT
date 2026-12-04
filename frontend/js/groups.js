import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";

const DEMO_GROUPS = [
  {
    id: 1,
    name: "BIT Year 2: Database Systems Revision",
    slug: "bit-year-2-database-systems-revision",
    description: "Collaborative study group for relational database design, SQL queries, normalization, and exam preparation with Dr. Okello.",
    category: "Computing & Tech",
    max_members: 40,
    member_count: 28,
    is_member: true,
    creator_name: "Sarah Nambi",
  },
  {
    id: 2,
    name: "Business Law & Ethics Cohort",
    slug: "business-law-ethics-cohort",
    description: "Case law discussions, mock moot preparation, and weekly reading outlines for Bachelor of Laws and BBA students.",
    category: "Law & Society",
    max_members: 20,
    member_count: 16,
    is_member: false,
    creator_name: "Paul Mukasa",
  },
  {
    id: 3,
    name: "Final Semester Examination Masterclass",
    slug: "final-semester-examination-masterclass",
    description: "Cross-faculty study group sharing past papers, revision techniques, and time management strategies for May 2025 exams.",
    category: "Exam Prep",
    max_members: 60,
    member_count: 52,
    is_member: false,
    creator_name: "Dr. Florence Nakanyike",
  },
];

const DEMO_POSTS = {
  1: [
    {
      id: 1,
      author_name: "Sarah Nambi",
      author_username: "sarah.n",
      author_avatar_color: "#12306b",
      content: "Welcome everyone! Please post questions regarding 3NF (Third Normal Form) and BCNF before tomorrow's revision session.",
      created_at: new Date(Date.now() - 1000 * 60 * 120).toISOString(),
    },
    {
      id: 2,
      author_name: "Alex Kateregga",
      author_username: "alex.k",
      author_avatar_color: "#0284c7",
      content: "@ai Could you summarize the key difference between 3NF and Boyce-Codd Normal Form (BCNF) in simple terms?",
      created_at: new Date(Date.now() - 1000 * 60 * 30).toISOString(),
    },
    {
      id: 3,
      author_name: "KU AI Assistant",
      author_username: "ku.ai",
      author_avatar_color: "#7c3aed",
      is_ai_response: true,
      content: "**KU AI Study Note:** In 3NF, every non-key attribute must depend directly on the primary key (no transitive dependencies). BCNF is stricter: for *every* functional dependency X -> Y, X must be a superkey. Therefore, every relation in BCNF is also in 3NF, but not all 3NF relations satisfy BCNF.",
      created_at: new Date(Date.now() - 1000 * 60 * 29).toISOString(),
    },
  ],
};

let groups = [];
let activeGroupId = null;
let myGroupsOnly = false;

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

async function loadGroups() {
  const cat = document.getElementById("group-cat-filter")?.value || "";
  let url = `/groups/?`;
  if (cat) url += `category=${encodeURIComponent(cat)}&`;
  if (myGroupsOnly) url += `my_groups=true&`;

  try {
    const res = await apiCall(url);
    groups = res.results || res.data || [];
    if (!groups.length && !cat && !myGroupsOnly) groups = DEMO_GROUPS;
  } catch (err) {
    groups = DEMO_GROUPS.filter((g) => {
      const matchCat = !cat || g.category === cat;
      const matchMy = !myGroupsOnly || g.is_member;
      return matchCat && matchMy;
    });
  }

  renderGroupsList(groups);
  if (groups.length && !activeGroupId) {
    selectGroup(groups[0].id);
  }
}

function renderGroupsList(items) {
  const container = document.getElementById("groups-list");
  if (!container) return;

  const q = document.getElementById("group-search")?.value.trim().toLowerCase() || "";
  const filtered = items.filter((g) => !q || g.name.toLowerCase().includes(q) || (g.description && g.description.toLowerCase().includes(q)));

  if (!filtered.length) {
    container.innerHTML = '<p class="muted" style="padding:var(--space-3); font-size:var(--text-sm);">No study groups match your filters.</p>';
    return;
  }

  container.innerHTML = filtered
    .map((g) => {
      const isActive = g.id === activeGroupId;
      const pct = Math.min(100, Math.round(((g.member_count || 1) / g.max_members) * 100));

      return `
      <div class="group-card-item ${isActive ? "active" : ""}" data-id="${g.id}">
        <div>
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:4px; margin-bottom:var(--space-1);">
            <strong style="font-size:var(--text-sm); line-height:1.3;">${g.name}</strong>
            <span class="badge badge-info" style="font-size:10px; flex:none;">${g.category}</span>
          </div>
          <p class="muted" style="margin:0 0 var(--space-2) 0; font-size:var(--text-xs); line-height:1.4;">
            ${(g.description || "").slice(0, 85)}...
          </p>
        </div>
        <div>
          <div style="display:flex; justify-content:space-between; align-items:center; font-size:var(--text-xs); margin-bottom:4px;">
            <span class="muted">${g.member_count || 1} / ${g.max_members} Members</span>
            ${g.is_member ? '<span class="badge badge-success" style="font-size:10px;">Joined</span>' : ""}
          </div>
          <div class="progress" style="height:4px;">
            <span style="width: ${pct}%;"></span>
          </div>
        </div>
      </div>
    `;
    })
    .join("");

  container.querySelectorAll(".group-card-item").forEach((card) => {
    card.addEventListener("click", () => {
      selectGroup(parseInt(card.dataset.id, 10));
    });
  });
}

async function selectGroup(id) {
  activeGroupId = id;
  const group = groups.find((g) => g.id === id);
  if (!group) return;

  document.querySelectorAll(".group-card-item").forEach((el) => {
    el.classList.toggle("active", parseInt(el.dataset.id, 10) === id);
  });

  document.getElementById("room-title").textContent = group.name;
  document.getElementById("room-desc").textContent = group.description;
  document.getElementById("room-badge-category").textContent = group.category;
  document.getElementById("room-capacity").textContent = `${group.member_count || 1} / ${group.max_members} Members`;

  const btnJoin = document.getElementById("btn-join-leave");
  if (btnJoin) {
    btnJoin.textContent = group.is_member ? "Leave Group" : "Join Group";
    btnJoin.className = group.is_member ? "btn btn-ghost" : "btn btn-primary";
  }

  await loadGroupPosts(id);
}

async function loadGroupPosts(id) {
  const feed = document.getElementById("room-feed");
  feed.innerHTML = '<p class="muted" style="text-align:center; padding:var(--space-3); font-size:var(--text-xs);">Loading group discussion...</p>';

  let posts = [];
  try {
    const res = await apiCall(`/groups/${id}/posts/`);
    posts = res.results || res.data || [];
    if (!posts.length && DEMO_POSTS[id]) posts = DEMO_POSTS[id];
  } catch (err) {
    posts = DEMO_POSTS[id] || [];
  }

  renderPosts(posts);
}

function renderPosts(posts) {
  const feed = document.getElementById("room-feed");
  if (!feed) return;

  if (!posts.length) {
    feed.innerHTML = '<p class="muted" style="text-align:center; padding:var(--space-5);">No posts yet. Start the study discussion below or type <strong>@ai</strong>!</p>';
    return;
  }

  feed.innerHTML = posts
    .map((p) => {
      const isAi = p.is_ai_response || p.author_username === "ku.ai";
      const time = p.created_at ? new Date(p.created_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";

      return `
      <div class="post-card ${isAi ? "post-ai" : ""}">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:var(--space-2);">
          <div style="display:flex; align-items:center; gap:var(--space-2);">
            <div class="avatar" style="width:1.75rem; height:1.75rem; font-size:10px; background:${p.author_avatar_color || "#12306b"};">
              ${(p.author_name || "KU").slice(0, 2).toUpperCase()}
            </div>
            <strong>${p.author_name}</strong>
            ${isAi ? '<span class="badge badge-verified" style="font-size:9px;">KU AI</span>' : ""}
          </div>
          <span class="muted" style="font-size:10px;">${time}</span>
        </div>
        <div style="line-height:1.5;">${escapeHtml(p.content)}</div>
      </div>
    `;
    })
    .join("");

  feed.scrollTop = feed.scrollHeight;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function appendPost(post) {
  const feed = document.getElementById("room-feed");
  if (!feed) return;
  const temp = document.createElement("div");
  const isAi = post.is_ai_response || post.author_username === "ku.ai";
  const time = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

  temp.innerHTML = `
    <div class="post-card ${isAi ? "post-ai" : ""}">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:var(--space-2);">
        <div style="display:flex; align-items:center; gap:var(--space-2);">
          <div class="avatar" style="width:1.75rem; height:1.75rem; font-size:10px; background:${post.author_avatar_color || "#12306b"};">
            ${(post.author_name || "KU").slice(0, 2).toUpperCase()}
          </div>
          <strong>${post.author_name}</strong>
          ${isAi ? '<span class="badge badge-verified" style="font-size:9px;">KU AI</span>' : ""}
        </div>
        <span class="muted" style="font-size:10px;">${time}</span>
      </div>
      <div style="line-height:1.5;">${escapeHtml(post.content)}</div>
    </div>
  `;
  feed.appendChild(temp.firstElementChild);
  feed.scrollTop = feed.scrollHeight;
}

function setupPostForm() {
  const form = document.getElementById("room-post-form");
  const input = document.getElementById("group-post-input");

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const content = input.value.trim();
    if (!content || !activeGroupId) return;
    input.value = "";

    const userPost = {
      author_name: "You",
      author_username: "current_user",
      author_avatar_color: "#12306b",
      content,
      created_at: new Date().toISOString(),
    };
    appendPost(userPost);

    try {
      await apiCall(`/groups/${activeGroupId}/posts/`, {
        method: "POST",
        body: { content },
      });
      loadGroupPosts(activeGroupId);
    } catch (err) {
      // Local fallback simulation with Phase 21 KU AI response
      if (content.toLowerCase().includes("@ai") || content.toLowerCase().includes("@ku-ai")) {
        setTimeout(() => {
          appendPost({
            author_name: "KU AI Assistant",
            author_username: "ku.ai",
            author_avatar_color: "#7c3aed",
            is_ai_response: true,
            content: `**KU AI Study Note:** For your question "${content.replace(/@ai|@ku-ai/gi, "").trim()}", remember that university guidelines prioritize referencing verifiable sources and peer-reviewed material.`,
            created_at: new Date().toISOString(),
          });
        }, 700);
      }
    }
  });

  document.getElementById("btn-group-ask-ai")?.addEventListener("click", () => {
    if (input) {
      input.value = `@ai ${input.value}`;
      input.focus();
    }
  });
}

function setupJoinLeave() {
  const btn = document.getElementById("btn-join-leave");
  btn?.addEventListener("click", async () => {
    if (!activeGroupId) return;
    const g = groups.find((x) => x.id === activeGroupId);
    if (!g) return;

    const action = g.is_member ? "leave" : "join";
    btn.disabled = true;

    try {
      await apiCall(`/groups/${activeGroupId}/${action}/`, { method: "POST" });
      g.is_member = !g.is_member;
      g.member_count += g.is_member ? 1 : -1;
      toast(g.is_member ? `Joined ${g.name}` : `Left ${g.name}`, { type: "info" });
      selectGroup(activeGroupId);
      renderGroupsList(groups);
    } catch (err) {
      g.is_member = !g.is_member;
      g.member_count += g.is_member ? 1 : -1;
      toast(g.is_member ? `Joined (demo mode): ${g.name}` : `Left group`, { type: "info" });
      selectGroup(activeGroupId);
      renderGroupsList(groups);
    } finally {
      btn.disabled = false;
    }
  });
}

function setupCreateGroupModal() {
  const modal = document.getElementById("create-group-modal");
  const btnOpen = document.getElementById("btn-create-group");
  const btnCancel = document.getElementById("modal-grp-cancel");
  const form = document.getElementById("create-group-form");

  btnOpen?.addEventListener("click", () => modal.showModal());
  btnCancel?.addEventListener("click", () => modal.close());

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      name: document.getElementById("new-grp-name").value.trim(),
      category: document.getElementById("new-grp-category").value,
      max_members: parseInt(document.getElementById("new-grp-tier").value, 10),
      description: document.getElementById("new-grp-desc").value.trim(),
    };

    try {
      const res = await apiCall("/groups/", {
        method: "POST",
        body: payload,
      });
      modal.close();
      form.reset();
      toast("Study group created successfully!", { type: "success" });
      await loadGroups();
      if (res.data?.id) selectGroup(res.data.id);
    } catch (err) {
      modal.close();
      form.reset();
      const localGroup = {
        id: Date.now(),
        ...payload,
        member_count: 1,
        is_member: true,
        creator_name: "You",
      };
      groups.unshift(localGroup);
      DEMO_POSTS[localGroup.id] = [
        { author_name: "You", author_username: "current_user", content: `Welcome to ${localGroup.name}!`, created_at: new Date().toISOString() },
      ];
      renderGroupsList(groups);
      selectGroup(localGroup.id);
      toast("Created group: " + localGroup.name, { type: "info" });
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupPostForm();
  setupJoinLeave();
  setupCreateGroupModal();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));

  document.getElementById("group-search")?.addEventListener("input", () => renderGroupsList(groups));
  document.getElementById("group-cat-filter")?.addEventListener("change", loadGroups);

  const btnMy = document.getElementById("btn-my-groups-toggle");
  btnMy?.addEventListener("click", () => {
    myGroupsOnly = !myGroupsOnly;
    btnMy.classList.toggle("btn-primary", myGroupsOnly);
    btnMy.classList.toggle("btn-ghost", !myGroupsOnly);
    loadGroups();
  });

  loadGroups();
});
