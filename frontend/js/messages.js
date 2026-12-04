import { apiCall } from "./api.js";
import { renderNav } from "./nav.js";
import { initTheme } from "./theme.js";
import { toast } from "./ui.js";
import { ChatWebSocketClient } from "./ws.js";

const DEMO_THREADS = [
  {
    id: 1,
    thread_type: "DIRECT",
    title: "Alex & Sarah",
    recipient: {
      id: 2,
      username: "alex.k",
      display_name: "Alex Kateregga",
      avatar_color: "#0284c7",
    },
    last_message: {
      sender_name: "Alex Kateregga",
      body: "Are we meeting in the library for the database assignment?",
      created_at: new Date(Date.now() - 1000 * 60 * 12).toISOString(),
    },
    unread_count: 1,
  },
  {
    id: 2,
    thread_type: "DIRECT",
    title: "Joan & Sarah",
    recipient: {
      id: 3,
      username: "joan.n",
      display_name: "Joan Nakafeero",
      avatar_color: "#16a34a",
    },
    last_message: {
      sender_name: "Joan Nakafeero",
      body: "Thanks for sharing the lecture slides!",
      created_at: new Date(Date.now() - 1000 * 60 * 180).toISOString(),
    },
    unread_count: 0,
  },
  {
    id: 3,
    thread_type: "DIRECT",
    title: "KU AI Assistant",
    recipient: {
      id: 4,
      username: "ku.ai",
      display_name: "KU AI Assistant",
      avatar_color: "#7c3aed",
    },
    last_message: {
      sender_name: "KU AI Assistant",
      body: "Tuition clearance requires at least 60% before midterms.",
      created_at: new Date(Date.now() - 1000 * 60 * 600).toISOString(),
    },
    unread_count: 0,
  },
];

const DEMO_MESSAGES = {
  1: [
    { id: 101, sender_name: "Sarah Nambi", sender_username: "sarah.n", body: "Hi Alex! Did you manage to install PostgreSQL for the project?", created_at: new Date(Date.now() - 1000 * 60 * 60).toISOString() },
    { id: 102, sender_name: "Alex Kateregga", sender_username: "alex.k", body: "Yes, got it working! Are we meeting in the library for the database assignment?", created_at: new Date(Date.now() - 1000 * 60 * 12).toISOString() },
  ],
  2: [
    { id: 201, sender_name: "Sarah Nambi", sender_username: "sarah.n", body: "Here are the notes from Dr. Okello's lecture.", created_at: new Date(Date.now() - 1000 * 60 * 240).toISOString() },
    { id: 202, sender_name: "Joan Nakafeero", sender_username: "joan.n", body: "Thanks for sharing the lecture slides!", created_at: new Date(Date.now() - 1000 * 60 * 180).toISOString() },
  ],
  3: [
    { id: 301, sender_name: "Sarah Nambi", sender_username: "sarah.n", body: "@ai When is the tuition clearance deadline for semester 2 exams?", created_at: new Date(Date.now() - 1000 * 60 * 610).toISOString() },
    { id: 302, sender_name: "KU AI Assistant", sender_username: "ku.ai", body: "Tuition clearance requires at least 60% before midterms. The final 100% clearance deadline to obtain your official examination permit is Friday, 2 May 2025.", is_ai_response: true, created_at: new Date(Date.now() - 1000 * 60 * 600).toISOString() },
  ],
};

let threads = [];
let activeThreadId = null;
let wsClient = null;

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

async function loadThreads() {
  try {
    const res = await apiCall("/messages/threads/");
    threads = res.data || [];
    if (!threads.length) throw new Error("Empty threads");
  } catch (err) {
    threads = DEMO_THREADS;
  }
  renderThreadsList(threads);
  if (threads.length && window.innerWidth >= 768 && !activeThreadId) {
    selectThread(threads[0].id);
  }
}

function renderThreadsList(items) {
  const container = document.getElementById("threads-list");
  if (!container) return;

  if (!items.length) {
    container.innerHTML = '<p class="muted" style="padding:var(--space-3); font-size:var(--text-xs);">No conversations yet. Click "+ New" to message a peer.</p>';
    return;
  }

  container.innerHTML = items
    .map((t) => {
      const rec = t.recipient || { display_name: "Chat", avatar_color: "#12306b" };
      const initials = (rec.display_name || "KU").split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
      const isActive = t.id === activeThreadId;
      const lastMsgText = t.last_message ? t.last_message.body : "No messages yet";

      return `
      <button type="button" class="thread-item ${isActive ? "active" : ""}" data-id="${t.id}">
        <div class="avatar" style="width:2.5rem; height:2.5rem; font-size:12px; background:${rec.avatar_color || "#12306b"};">
          ${initials}
        </div>
        <div style="flex:1; min-width:0;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong style="font-size:var(--text-sm); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">${rec.display_name}</strong>
            ${t.unread_count > 0 ? `<span class="badge badge-primary" style="font-size:10px; padding:1px 5px;">${t.unread_count}</span>` : ""}
          </div>
          <p class="muted" style="margin:2px 0 0 0; font-size:var(--text-xs); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
            ${lastMsgText}
          </p>
        </div>
      </button>
    `;
    })
    .join("");

  container.querySelectorAll(".thread-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectThread(parseInt(btn.dataset.id, 10));
    });
  });
}

async function selectThread(id) {
  activeThreadId = id;
  const thread = threads.find((t) => t.id === id);
  if (!thread) return;

  // Update UI selection state
  document.querySelectorAll(".thread-item").forEach((el) => {
    el.classList.toggle("active", parseInt(el.dataset.id, 10) === id);
  });

  // Mobile viewport toggle
  if (window.innerWidth < 768) {
    document.getElementById("threads-pane").classList.add("mobile-hidden");
    const chatPane = document.getElementById("chat-pane");
    chatPane.classList.remove("mobile-hidden");
    const backBtn = document.getElementById("btn-back-to-threads");
    if (backBtn) backBtn.style.display = "inline-flex";
  }

  // Update chat header
  const rec = thread.recipient || { display_name: "Classmate", avatar_color: "#12306b" };
  const initials = (rec.display_name || "KU").split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase();
  const avatarEl = document.getElementById("chat-avatar");
  if (avatarEl) {
    avatarEl.style.background = rec.avatar_color || "#12306b";
    avatarEl.textContent = initials;
  }
  document.getElementById("chat-recipient-name").textContent = rec.display_name;
  document.getElementById("chat-recipient-status").textContent = `@${rec.username || "student"} • Kampala University Peer`;

  // Connect WebSocket for real-time messages
  if (wsClient) wsClient.close();
  wsClient = new ChatWebSocketClient(id, {
    onMessage: (msg) => {
      appendMessageToStream(msg);
    },
    onTyping: (data) => {
      const ind = document.getElementById("typing-indicator");
      if (ind) {
        ind.hidden = !data.is_typing;
        document.getElementById("typing-text").textContent = `${data.display_name} is typing...`;
      }
    },
  });

  // Load message history
  await loadMessages(id);

  // Mark read
  try {
    await apiCall(`/messages/threads/${id}/mark-read/`, { method: "POST" });
    thread.unread_count = 0;
    renderThreadsList(threads);
  } catch (e) {}
}

async function loadMessages(id) {
  const stream = document.getElementById("chat-stream");
  stream.innerHTML = '<p class="muted" style="text-align:center; padding:var(--space-3); font-size:var(--text-xs);">Loading messages...</p>';

  let msgs = [];
  try {
    const res = await apiCall(`/messages/threads/${id}/`);
    msgs = res.data?.results || res.results || res.data || [];
    if (!Array.isArray(msgs)) msgs = [];
    if (!msgs.length && DEMO_MESSAGES[id]) msgs = DEMO_MESSAGES[id];
  } catch (err) {
    msgs = DEMO_MESSAGES[id] || [];
  }

  renderMessages(msgs);
}

function renderMessages(msgs) {
  const stream = document.getElementById("chat-stream");
  if (!stream) return;

  if (!msgs.length) {
    stream.innerHTML = '<p class="muted" style="text-align:center; padding:var(--space-5); font-size:var(--text-xs);">No messages yet. Send a greeting to start the conversation!</p>';
    return;
  }

  stream.innerHTML = msgs.map((m) => formatMessageHtml(m)).join("");
  stream.scrollTop = stream.scrollHeight;
}

function formatMessageHtml(m) {
  const isSent = m.sender_username === "sarah.n" || m.sender_username === "current_user";
  const isAi = m.is_ai_response || m.sender_username === "ku.ai";
  const wrapCls = isAi ? "chat-bubble-wrap bubble-received bubble-ai" : isSent ? "chat-bubble-wrap bubble-sent" : "chat-bubble-wrap bubble-received";
  const time = m.created_at ? new Date(m.created_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "";

  return `
    <div class="${wrapCls}">
      ${isAi ? '<span class="badge badge-info" style="font-size:9px; padding:1px 4px; margin-bottom:2px;">KU AI Assistant</span>' : ""}
      <div class="bubble-body">${escapeHtml(m.body)}</div>
      <span class="muted" style="font-size:9px; margin-top:2px;">${time}</span>
    </div>
  `;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function appendMessageToStream(m) {
  const stream = document.getElementById("chat-stream");
  if (!stream) return;
  const temp = document.createElement("div");
  temp.innerHTML = formatMessageHtml(m);
  stream.appendChild(temp.firstElementChild);
  stream.scrollTop = stream.scrollHeight;
}

function setupComposer() {
  const form = document.getElementById("msg-composer");
  const input = document.getElementById("msg-input");

  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit();
    }
  });

  input?.addEventListener("input", () => {
    wsClient?.sendTyping(input.value.length > 0);
  });

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || !activeThreadId) return;
    input.value = "";
    wsClient?.sendTyping(false);

    // Optimistically render sent message
    const optimisticMsg = {
      sender_name: "You",
      sender_username: "current_user",
      body: text,
      created_at: new Date().toISOString(),
    };
    appendMessageToStream(optimisticMsg);

    // Broadcast via WS
    wsClient?.sendMessage(text);

    // Persist via API
    try {
      const res = await apiCall(`/messages/threads/${activeThreadId}/send/`, {
        method: "POST",
        body: { body: text },
      });
      if (res.data?.ai_reply) {
        appendMessageToStream(res.data.ai_reply);
      }
    } catch (err) {
      // Local fallback simulation
      if (text.toLowerCase().includes("@ai") || text.toLowerCase().includes("@ku-ai")) {
        setTimeout(() => {
          appendMessageToStream({
            sender_name: "KU AI Assistant",
            sender_username: "ku.ai",
            is_ai_response: true,
            body: `Hello! I received your inquiry: "${text.replace(/@ai|@ku-ai/gi, "").trim()}". You can confirm official guidelines with the academic registrar or in the university catalogue.`,
            created_at: new Date().toISOString(),
          });
        }, 600);
      }
    }
  });

  document.getElementById("btn-mention-ai")?.addEventListener("click", () => {
    if (input) {
      input.value = `@ai ${input.value}`;
      input.focus();
    }
  });
}

function setupNewThreadModal() {
  const modal = document.getElementById("new-thread-modal");
  const btnOpen = document.getElementById("btn-new-thread");
  const btnCancel = document.getElementById("modal-new-cancel");
  const form = document.getElementById("new-thread-form");

  btnOpen?.addEventListener("click", () => modal.showModal());
  btnCancel?.addEventListener("click", () => modal.close());

  form?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const username = document.getElementById("new-recipient").value.trim();
    const message = document.getElementById("new-msg-body").value.trim();

    try {
      const res = await apiCall("/messages/start/", {
        method: "POST",
        body: { recipient_username: username, message },
      });
      modal.close();
      form.reset();
      toast("Conversation started!", { type: "success" });
      await loadThreads();
      if (res.data?.thread_id) selectThread(res.data.thread_id);
    } catch (err) {
      // Create local simulated thread
      modal.close();
      form.reset();
      const newThread = {
        id: Date.now(),
        thread_type: "DIRECT",
        title: `Chat with ${username}`,
        recipient: { username, display_name: username, avatar_color: "#0d9488" },
        last_message: { sender_name: "You", body: message, created_at: new Date().toISOString() },
        unread_count: 0,
      };
      threads.unshift(newThread);
      DEMO_MESSAGES[newThread.id] = [
        { id: Date.now(), sender_name: "You", sender_username: "current_user", body: message, created_at: new Date().toISOString() },
      ];
      renderThreadsList(threads);
      selectThread(newThread.id);
      toast("Direct conversation started with @" + username, { type: "info" });
    }
  });
}

function setupMobileBack() {
  document.getElementById("btn-back-to-threads")?.addEventListener("click", () => {
    document.getElementById("chat-pane").classList.add("mobile-hidden");
    document.getElementById("threads-pane").classList.remove("mobile-hidden");
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  initDrawer();
  setupComposer();
  setupNewThreadModal();
  setupMobileBack();
  renderNav(document.getElementById("sidebar-nav"), document.getElementById("bottom-nav"));
  loadThreads();
});
