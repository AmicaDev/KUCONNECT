// DOM builders for the chat. Message text is only ever inserted with textContent / text nodes.
import { icon } from "./icons.js";

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
const timeFormat = new Intl.DateTimeFormat([], { hour: "numeric", minute: "2-digit" });
export const formatDate = (iso) => (iso ? dateFormat.format(new Date(iso)) : "");
export const formatTime = (iso) => timeFormat.format(new Date(iso));

function inline(parent, text) {
  text.split(/(\*\*[^*]+\*\*)/).forEach((part) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      const strong = document.createElement("strong");
      strong.textContent = part.slice(2, -2);
      parent.append(strong);
    } else if (part) parent.append(document.createTextNode(part));
  });
}

// A small, safe subset of Markdown: paragraphs, bullet lists, numbered lists, **bold**.
export function renderText(container, text) {
  container.replaceChildren();
  for (const block of text.split(/\n{2,}/)) {
    const lines = block.split("\n").filter((l) => l.trim());
    if (!lines.length) continue;
    const all = (re) => lines.every((l) => re.test(l));
    if (all(/^\s*[-*\u2022]\s+/) || all(/^\s*\d+[.)]\s+/)) {
      const list = document.createElement(all(/^\s*\d+[.)]\s+/) ? "ol" : "ul");
      lines.forEach((l) => { const li = document.createElement("li"); inline(li, l.replace(/^\s*([-*\u2022]|\d+[.)])\s+/, "")); list.append(li); });
      container.append(list);
    } else {
      const p = document.createElement("p");
      lines.forEach((l, i) => { if (i) p.append(document.createElement("br")); inline(p, l); });
      container.append(p);
    }
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function sourceCard(sources) {
  const first = sources[0];
  const card = el("div", "source-seal");
  card.append(el("strong", "", "\u2713 Based on KU Knowledge Base"));
  card.append(el("span", "", "Source: " + (first.source_name || first.title)));
  if (first.department) card.append(el("span", "", "Department: " + first.department));
  if (first.verified_date) card.append(el("span", "", "Verified: " + formatDate(first.verified_date)));
  const why = el("button", "why", "Why this answer?");
  why.type = "button";
  why.setAttribute("aria-expanded", "false");
  const panel = el("div", "why-panel");
  panel.hidden = true;
  panel.append(el("p", "", "This answer comes only from these verified, published university records:"));
  const list = el("ul");
  sources.forEach((s) => list.append(el("li", "", [s.title, s.source_name, s.department, s.verified_date && "verified " + formatDate(s.verified_date)].filter(Boolean).join(" \u00b7 "))));
  panel.append(list);
  why.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    why.setAttribute("aria-expanded", String(!panel.hidden));
  });
  card.append(why, panel);
  return card;
}

const REASONS = [["INCORRECT", "Incorrect"], ["OUTDATED", "Outdated"], ["INCOMPLETE", "Incomplete"],
  ["NOT_RELEVANT", "Not relevant"], ["NOT_UNDERSTOOD", "Didn't understand"], ["OTHER", "Other"]];

function feedbackRow(message, onFeedback, onSupport) {
  const row = el("div", "feedback");
  const ask = el("span", "muted", "Was this helpful?");
  const up = el("button", "icon-btn", "\ud83d\udc4d"); const down = el("button", "icon-btn", "\ud83d\udc4e");
  up.type = down.type = "button";
  up.setAttribute("aria-label", "Helpful"); down.setAttribute("aria-label", "Not helpful");
  const thanks = (text, withSupport) => {
    row.replaceChildren(el("span", "muted", text));
    if (withSupport && onSupport) { const b = el("button", "linklike", "Contact KU support"); b.type = "button"; b.addEventListener("click", onSupport); row.append(b); }
  };
  up.addEventListener("click", async () => { if (await onFeedback(message, "UP")) thanks("Thanks for your feedback.", false); });
  down.addEventListener("click", () => {
    const reasons = el("div", "reasons"); reasons.setAttribute("role", "group"); reasons.setAttribute("aria-label", "What was wrong?");
    reasons.append(el("span", "muted", "What was wrong?"));
    REASONS.forEach(([value, label]) => {
      const chip = el("button", "btn btn-ghost chip-sm", label); chip.type = "button";
      chip.addEventListener("click", async () => { if (await onFeedback(message, "DOWN", value)) thanks("Thanks. We review reported answers.", true); });
      reasons.append(chip);
    });
    row.replaceChildren(reasons);
    reasons.querySelector("button").focus();
  });
  row.append(ask, up, down);
  return row;
}

export function messageEl(message, { onCopy, onRegenerate, onFeedback, onSupport, onSpeak } = {}) {
  const isUser = message.sender === "USER";
  const wrap = el("article", "msg " + (isUser ? "msg-user" : "msg-ai"));
  wrap.setAttribute("aria-label", isUser ? "You" : "KU AI");
  const bubble = el("div", "bubble " + (isUser ? "bubble-user" : "bubble-ai"));
  renderText(bubble, message.content);
  wrap.append(bubble);
  if (!isUser && message.grounded && message.sources && message.sources.length) wrap.append(sourceCard(message.sources));
  const meta = el("div", "msg-meta");
  if (message.created_at) meta.append(el("time", "muted", formatTime(message.created_at)));
  if (!isUser) {
    const copy = el("button", "icon-btn"); copy.type = "button"; copy.setAttribute("aria-label", "Copy answer"); copy.append(icon("copy"));
    copy.addEventListener("click", () => onCopy && onCopy(message.content));
    meta.append(copy);
    if (onSpeak) {
      const spk = el("button", "icon-btn"); spk.type = "button"; spk.setAttribute("aria-label", "Read aloud"); spk.append(icon("speaker"));
      spk.addEventListener("click", () => onSpeak(message.content));
      meta.append(spk);
    }
    if (onRegenerate) {
      const again = el("button", "icon-btn regenerate"); again.type = "button"; again.setAttribute("aria-label", "Regenerate answer"); again.append(icon("refresh"));
      again.addEventListener("click", onRegenerate);
      meta.append(again);
    }
  }
  wrap.append(meta);
  if (!isUser && message.public_id && onFeedback) wrap.append(feedbackRow(message, onFeedback, onSupport));
  if (!isUser && message.escalation_offered && onSupport) {
    const help = el("button", "btn btn-ghost", "Contact KU support"); help.type = "button";
    help.addEventListener("click", onSupport);
    wrap.append(help);
  }
  return wrap;
}

export function typingEl() {
  const wrap = el("div", "msg msg-ai typing");
  wrap.setAttribute("aria-label", "KU AI is typing");
  const bubble = el("div", "bubble bubble-ai");
  for (let i = 0; i < 3; i++) bubble.append(el("span", "dot"));
  wrap.append(bubble);
  return wrap;
}

export function errorEl(message, onRetry) {
  const wrap = el("div", "msg msg-error");
  wrap.setAttribute("role", "alert");
  wrap.append(el("p", "", message));
  if (onRetry) {
    const retry = el("button", "btn btn-ghost", "Try again");
    retry.type = "button";
    retry.addEventListener("click", onRetry);
    wrap.append(retry);
  }
  return wrap;
}
