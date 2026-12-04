import { ApiError, apiCall, apiRequest } from "./api.js";
import { messageEl, typingEl, errorEl, formatDate } from "./chat-view.js";
import { icon } from "./icons.js";
import { registerServiceWorker } from "./pwa.js";
import { initTheme } from "./theme.js";
import { openTicketDialog } from "./support.js";
import { confirmDialog, setupDrawer, toast } from "./ui.js";
import {
  getIsListening,
  isSpeechRecognitionSupported,
  isSpeechSynthesisSupported,
  speak,
  startListening,
  stopListening,
  stopSpeaking,
} from "./voice.js";

const $ = (selector) => document.querySelector(selector);
const EMBED = document.body.dataset.mode === "embed";
const QUICK = [
  ["Admissions", "How do I apply?"],
  ["Fees & payments", "How do I pay my tuition fees?"],
  ["Programmes", "What programmes does Kampala University offer?"],
  ["Accommodation", "Does Kampala University provide accommodation?"],
  ["Academic calendar", "When does the semester begin?"],
  ["Campus information", "Where is Kampala University located?"],
  ["Contact KU", "How can I contact the university?"],
];
const state = { sessionId: null, busy: false, actor: null };
const log = $("#log"), input = $("#input"), sendButton = $("#send");

// ------------------------------------------------------------------ session (guest or signed in)
async function ensureActor(force = false) {
  if (state.actor && !force) return state.actor;
  const session = await apiRequest("/auth/session/");
  if (!session.authenticated && !session.guest) await apiRequest("/auth/guest/", { method: "POST" });
  state.actor = session.authenticated ? "user" : "guest";
  const link = $("#account-link");
  const mine = $("#support-link");
  if (mine) mine.hidden = !session.authenticated;
  if (link) {
    link.href = session.authenticated ? "/account" : "/login?next=/chat";
    link.textContent = session.authenticated ? "My account" : "Sign in to keep your chats";
  }
  return state.actor;
}

// ------------------------------------------------------------------ rendering
const scrollDown = () => { log.scrollTop = log.scrollHeight; };

function greeting() {
  const hour = new Date().getHours();
  return (hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening") + " \ud83d\udc4b";
}

function showWelcome() {
  state.sessionId = null;
  history.replaceState(null, "", location.pathname);
  const box = document.createElement("section");
  box.className = "welcome";
  box.id = "welcome";
  const h = document.createElement("h1"); h.textContent = greeting();
  const p = document.createElement("p"); p.textContent = "I'm KU AI, Kampala University's assistant. How can I help you today?";
  const chips = document.createElement("div"); chips.className = "chips";
  QUICK.forEach(([label, question]) => {
    const chip = document.createElement("button");
    chip.type = "button"; chip.className = "btn btn-ghost chip"; chip.textContent = label;
    chip.addEventListener("click", () => send(question));
    chips.append(chip);
  });
  box.append(h, p, chips);
  log.replaceChildren(box);
  markActive();
}

const copyText = async (text) => {
  try { await navigator.clipboard.writeText(text); toast("Copied.", { type: "success", timeout: 2000 }); }
  catch (error) { toast("Could not copy. Select the text and copy it manually.", { type: "error" }); }
};

async function rate(message, rating, reason) {
  try {
    await apiRequest("/feedback/", { method: "POST", body: { message_id: message.public_id, rating, reason } });
    return true;
  } catch (error) {
    toast(friendly(error), { type: "error" });
    return false;
  }
}

function openSupport() {
  const asked = [...log.querySelectorAll("article.msg-user")].pop();
  openTicketDialog({ sessionId: state.sessionId, subject: asked ? (asked.querySelector(".bubble")?.innerText || "").trim() : "", guest: state.actor !== "user" });
}

function addMessage(message) {
  $("#welcome")?.remove();
  const node = messageEl(message, {
    onCopy: copyText,
    onRegenerate: message.sender === "ASSISTANT" ? regenerate : null,
    onFeedback: rate,
    onSupport: openSupport,
    onSpeak: (text) => speak(text),
  });
  log.append(node);
  refreshRegenerate();
  return node;
}

// Only the most recent answer can be regenerated.
function refreshRegenerate() {
  const buttons = log.querySelectorAll(".regenerate");
  buttons.forEach((b, i) => { b.hidden = i !== buttons.length - 1; });
}

function setBusy(busy) {
  state.busy = busy;
  sendButton.disabled = busy || !input.value.trim();
  log.setAttribute("aria-busy", String(busy));
}

// ------------------------------------------------------------------ sending
function friendly(error) {
  if (error instanceof ApiError) {
    if (error.status === 429) return "You're sending messages too quickly. Please wait a moment and try again.";
    if (error.status === 400 && error.errors[0]) return error.errors[0].detail;
    if (error.status === 0) return error.message;
  }
  return "Something went wrong on our side. Please try again.";
}

async function send(text, { retry = false } = {}) {
  text = text.trim();
  if (!text || state.busy) return;
  setBusy(true);
  if (!retry) {
    addMessage({ sender: "USER", content: text, created_at: new Date().toISOString() });
    input.value = ""; autosize();
  }
  const typing = typingEl();
  log.append(typing); scrollDown();
  try {
    await ensureActor();
    let result;
    try {
      result = await apiRequest("/chat/message/", { method: "POST", body: { message: text, session_id: state.sessionId || undefined } });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 403)) throw error;
      await ensureActor(true);  // the guest session expired: start a new one and retry once
      result = await apiRequest("/chat/message/", { method: "POST", body: { message: text, session_id: state.sessionId || undefined } });
    }
    typing.remove();
    state.sessionId = result.session.public_id;
    if (!EMBED) history.replaceState(null, "", "?s=" + state.sessionId);
    addMessage(result.assistant_message);
    if (!EMBED) loadHistory($("#history-search")?.value || "");
  } catch (error) {
    typing.remove();
    log.append(errorEl(friendly(error), error.status === 400 ? null : () => { document.querySelector(".msg-error")?.remove(); send(text, { retry: true }); }));
  } finally {
    setBusy(false);
    scrollDown();
    input.focus();
  }
}

async function regenerate() {
  if (state.busy || !state.sessionId) return;
  setBusy(true);
  const typing = typingEl();
  const answers = log.querySelectorAll("article.msg-ai");
  answers[answers.length - 1]?.remove();
  log.append(typing); scrollDown();
  try {
    addMessage(await apiRequest(`/chat/sessions/${state.sessionId}/regenerate/`, { method: "POST" }));
  } catch (error) {
    log.append(errorEl(friendly(error), regenerate));
  } finally {
    typing.remove(); setBusy(false); scrollDown();
  }
}

// ------------------------------------------------------------------ history
function markActive() {
  document.querySelectorAll(".history-item").forEach((item) => item.classList.toggle("active", item.dataset.id === state.sessionId));
}

async function loadHistory(query = "") {
  const list = $("#history");
  if (!list) return;
  try {
    const data = await apiRequest("/chat/sessions/" + (query ? "?q=" + encodeURIComponent(query) : ""));
    list.replaceChildren();
    if (!data.results.length) {
      const empty = document.createElement("p");
      empty.className = "muted history-empty";
      empty.textContent = query ? "No chats match your search." : "Your chats will appear here.";
      list.append(empty);
    }
    data.results.forEach((session) => {
      const row = document.createElement("div"); row.className = "history-item"; row.dataset.id = session.public_id;
      const open = document.createElement("button"); open.type = "button"; open.className = "history-open";
      const title = document.createElement("span"); title.className = "history-title"; title.textContent = session.title || "New chat";
      const when = document.createElement("span"); when.className = "muted history-when"; when.textContent = formatDate(session.updated_at);
      open.append(title, when);
      open.addEventListener("click", () => { loadSession(session.public_id); document.querySelector("[data-drawer-close]")?.click(); });
      const del = document.createElement("button"); del.type = "button"; del.className = "icon-btn";
      del.setAttribute("aria-label", "Delete chat: " + (session.title || "New chat")); del.append(icon("trash"));
      del.addEventListener("click", () => removeSession(session));
      row.append(open, del); list.append(row);
    });
    markActive();
  } catch (error) {
    list.replaceChildren();
    const failed = document.createElement("p"); failed.className = "muted history-empty"; failed.textContent = "Could not load your chats.";
    list.append(failed);
  }
}

async function loadSession(id) {
  try {
    const data = await apiRequest(`/chat/sessions/${id}/messages/`);
    state.sessionId = id;
    history.replaceState(null, "", "?s=" + id);
    log.replaceChildren();
    data.results.forEach(addMessage);
    markActive(); scrollDown();
  } catch (error) {
    toast(error.status === 404 ? "That chat is no longer available." : friendly(error), { type: "error" });
    showWelcome();
  }
}

async function removeSession(session) {
  const yes = await confirmDialog({ title: "Delete this chat?", message: "The conversation and its messages will be permanently removed.", confirmLabel: "Delete chat", danger: true });
  if (!yes) return;
  try {
    await apiRequest(`/chat/sessions/${session.public_id}/`, { method: "DELETE" });
    if (state.sessionId === session.public_id) showWelcome();
    loadHistory($("#history-search")?.value || "");
    toast("Chat deleted.", { type: "success", timeout: 2500 });
  } catch (error) { toast(friendly(error), { type: "error" }); }
}

// ------------------------------------------------------------------ composer
function autosize() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 144) + "px";
  sendButton.disabled = state.busy || !input.value.trim();
}

function init() {
  initTheme($("[data-theme-toggle]"));
  document.querySelectorAll("[data-icon]").forEach((node) => node.prepend(icon(node.dataset.icon)));
  registerServiceWorker();
  if (!EMBED) setupDrawer();
  $("#composer").addEventListener("submit", (event) => { event.preventDefault(); send(input.value); });
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(input.value); }
  });
  document.querySelectorAll("[data-new-chat]").forEach((b) => b.addEventListener("click", () => { showWelcome(); input.focus(); document.querySelector("[data-drawer-close]")?.click(); }));
  const closeWidget = () => parent.postMessage({ type: "ku-chat-close" }, "*");
  document.querySelectorAll("[data-support]").forEach((b) => b.addEventListener("click", openSupport));
  $("[data-close-widget]")?.addEventListener("click", closeWidget);

  const micBtn = $("#mic-btn");
  if (micBtn) {
    if (!isSpeechRecognitionSupported()) {
      micBtn.title = "Voice input is not supported in this browser";
      micBtn.style.opacity = "0.5";
    }
    micBtn.addEventListener("click", () => {
      if (getIsListening()) {
        stopListening();
        micBtn.classList.remove("btn-primary");
        micBtn.classList.add("btn-ghost");
        return;
      }
      micBtn.classList.remove("btn-ghost");
      micBtn.classList.add("btn-primary");
      toast("Listening... speak your question now", { type: "info" });
      startListening({
        onResult: (transcript, isFinal) => {
          input.value = transcript;
          autosize();
          if (isFinal) {
            micBtn.classList.remove("btn-primary");
            micBtn.classList.add("btn-ghost");
            input.focus();
          }
        },
        onError: (err) => {
          micBtn.classList.remove("btn-primary");
          micBtn.classList.add("btn-ghost");
          toast("Voice input error: " + (err.message || err), { type: "danger" });
        },
        onEnd: () => {
          micBtn.classList.remove("btn-primary");
          micBtn.classList.add("btn-ghost");
        },
      });
    });
  }

  // Focus is inside the iframe, so Escape never reaches the host page: ask the widget to close.
  if (EMBED && window.parent !== window) document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeWidget(); });
  let timer;
  $("#history-search")?.addEventListener("input", (e) => { clearTimeout(timer); timer = setTimeout(() => loadHistory(e.target.value.trim()), 250); });

  const id = EMBED ? null : new URLSearchParams(location.search).get("s");
  ensureActor().catch(() => {}).then(() => {
    if (!EMBED) loadHistory();
    return id ? loadSession(id) : showWelcome();
  });
}
init();
