/*! KU AI chat widget. Add to the university website:
    <script src="https://YOUR-CHAT-DOMAIN/widget.js" defer></script>
   The chat opens in an iframe (/embed). The chat domain must list the website in the frame-ancestors
   rule in vercel.json. For Safari and other browsers that block third-party cookies, host the chat on a
   subdomain of the university website (for example chat.example.ac.ug). */
(function () {
  if (window.__kuChatWidget) return;
  window.__kuChatWidget = true;
  var script = document.currentScript;
  var origin = script ? new URL(script.src, location.href).origin : "";
  var open = false, frame = null;

  var style = document.createElement("style");
  style.textContent =
    ".kuw-btn{position:fixed;right:1.25rem;bottom:calc(1.25rem + env(safe-area-inset-bottom,0px));z-index:2147483000;width:3.5rem;height:3.5rem;border:0;border-radius:50%;background:#12306b;color:#fff;box-shadow:0 8px 24px rgba(10,18,38,.35);cursor:pointer;display:grid;place-items:center;transition:transform .15s}" +
    ".kuw-btn:hover{transform:scale(1.06)}.kuw-btn:focus-visible{outline:3px solid #e3a71b;outline-offset:3px}" +
    ".kuw-btn svg{width:1.6rem;height:1.6rem;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}" +
    ".kuw-panel{position:fixed;right:1.25rem;bottom:calc(5.5rem + env(safe-area-inset-bottom,0px));z-index:2147483001;width:23.5rem;height:min(37.5rem,calc(100dvh - 7.5rem));border:0;border-radius:1.25rem;background:#fff;box-shadow:0 16px 48px rgba(10,18,38,.4);display:none}" +
    ".kuw-panel.kuw-open{display:block}" +
    "@media (max-width:30em){.kuw-panel{inset:0;width:100%;height:100dvh;border-radius:0}.kuw-btn.kuw-open{display:none}}" +
    "@media (prefers-reduced-motion:reduce){.kuw-btn{transition:none}}";
  document.head.appendChild(style);

  var button = document.createElement("button");
  button.type = "button";
  button.className = "kuw-btn";
  button.setAttribute("aria-label", "Open KU AI chat");
  button.setAttribute("aria-expanded", "false");
  button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H9l-5 4z"/></svg>';
  document.body.appendChild(button);

  function setOpen(next) {
    open = next;
    if (open && !frame) {
      frame = document.createElement("iframe");
      frame.className = "kuw-panel";
      frame.title = "KU AI chat";
      frame.src = origin + "/embed";
      frame.setAttribute("allow", "clipboard-write");
      document.body.appendChild(frame);
    }
    if (frame) frame.classList.toggle("kuw-open", open);
    button.classList.toggle("kuw-open", open);
    button.setAttribute("aria-expanded", String(open));
    button.setAttribute("aria-label", open ? "Close KU AI chat" : "Open KU AI chat");
    if (open && frame) frame.focus();
    else if (!open) button.focus();
  }

  button.addEventListener("click", function () { setOpen(!open); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && open) setOpen(false); });
  window.addEventListener("message", function (e) {
    if (e.origin === origin && e.data && e.data.type === "ku-chat-close") setOpen(false);
  });
})();
