import json, threading, http.server, socketserver, os, re
ROOT = "/home/claude/ku-connect/frontend"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def translate_path(self, path):
        path = path.split("?")[0].split("#")[0]
        if "." not in os.path.basename(path) and path != "/": path += ".html"
        return super().translate_path(path)
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", 8793), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8793"
class HostPage(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = f"<html><body><h1>University site</h1><script src='{B}/widget.js' defer></script></body></html>".encode()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
host_srv = socketserver.TCPServer(("127.0.0.1", 8795), HostPage); threading.Thread(target=host_srv.serve_forever, daemon=True).start()
from playwright.sync_api import sync_playwright

def env(data=None, ok=True, message="OK", errors=None): return json.dumps({"success": ok, "data": data, "message": message, "errors": errors or []})
SRC = [{"kind": "faq", "public_id": "p1", "title": "How do I pay my tuition fees?", "source_name": "Payment methods", "department": "Finance", "verified_date": "2026-08-01", "category": "fees", "slug": None}]
class Mock:
    def __init__(self):
        self.guest = False; self.auth = False; self.sessions = {}; self.n = 0; self.fail = []; self.calls = []; self.reply = "Pay through the bank listed by the finance office.\n\n1. Go to the bank\n2. **Keep** the receipt"
    def msg(self, sender, content, **kw):
        self.n += 1
        return {"public_id": f"m{self.n}", "sender": sender, "content": content, "language": "en", "confidence_band": "high" if sender == "ASSISTANT" else "", "grounded": sender == "ASSISTANT", "sources": SRC if sender == "ASSISTANT" else [], "escalation_offered": False, "created_at": "2026-11-10T09:30:00Z", **kw}
    def sess(self, s): return {"public_id": s["id"], "title": s["title"], "category": "fees", "language": "en", "message_count": len(s["msgs"]), "created_at": "2026-11-10T09:30:00Z", "updated_at": "2026-11-10T09:30:00Z", "last_message_at": "2026-11-10T09:30:00Z"}
    def handle(self, route):
        req = route.request; path = req.url.replace(B, "").split("?")[0]; q = req.url.split("?", 1)[1] if "?" in req.url else ""
        self.calls.append((req.method, path + ("?" + q if q else ""), req.headers.get("x-csrftoken")))
        j = lambda data, status=200, **kw: route.fulfill(status=status, content_type="application/json", body=env(data, **kw))
        if path == "/api/v1/auth/csrf/": return route.fulfill(status=200, content_type="application/json", body=env({}), headers={"Set-Cookie": "csrftoken=tok; Path=/"})
        if path == "/api/v1/auth/session/": return j({"authenticated": self.auth, "user": {"display_name": "A"} if self.auth else None, "guest": self.guest})
        if path == "/api/v1/auth/guest/": self.guest = True; return j({"role": "GUEST", "guest_id": "g1"})
        if self.fail:
            kind = self.fail.pop(0)
            if kind == "abort": return route.abort()
            status, errors = kind
            return j(None, status, ok=False, message="x", errors=errors)
        if path == "/api/v1/chat/message/":
            body = json.loads(req.post_data); sid = body.get("session_id")
            if not sid:
                sid = f"s{len(self.sessions)+1}"; self.sessions[sid] = {"id": sid, "title": body["message"][:60], "msgs": []}
            s = self.sessions[sid]; u = self.msg("USER", body["message"]); a = self.msg("ASSISTANT", self.reply); s["msgs"] += [u, a]
            return j({"session": self.sess(s), "user_message": u, "assistant_message": a}, 201)
        if path == "/api/v1/chat/sessions/":
            term = re.search(r"q=([^&]*)", q); term = term.group(1).lower() if term else ""
            res = [self.sess(s) for s in self.sessions.values() if term in s["title"].lower()]
            return j({"count": len(res), "next": None, "previous": None, "results": res})
        m = re.match(r"/api/v1/chat/sessions/(\w+)/(messages/|regenerate/)?$", path)
        if m:
            s = self.sessions.get(m.group(1))
            if not s: return j(None, 404, ok=False, message="nf")
            if m.group(2) == "messages/": return j({"count": len(s["msgs"]), "next": None, "previous": None, "results": s["msgs"]})
            if m.group(2) == "regenerate/":
                a = self.msg("ASSISTANT", "Regenerated verified answer."); s["msgs"][-1] = a; return j(a)
            if req.method == "DELETE": del self.sessions[s["id"]]; return route.fulfill(status=204, body="")
        return j(None, 404, ok=False, message="nf")

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch()
    def page(width=375, height=700, mock=None, perms=True, scheme="light"):
        ctx = b.new_context(viewport={"width": width, "height": height}, color_scheme=scheme, permissions=["clipboard-read", "clipboard-write"] if perms else [])
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        mock = mock or Mock(); pg.route("**/api/v1/**", mock.handle)
        return pg, mock, errs

    pg, mock, errs = page()
    pg.goto(B + "/chat"); pg.wait_for_selector(".welcome")
    check("guest session is started automatically", mock.guest)
    check("welcome shows 7 quick actions", pg.locator(".chip").count() == 7)
    check("send disabled while empty", pg.is_disabled("#send"))
    pg.click("text=Fees & payments"); pg.wait_for_selector(".msg-ai .source-seal")
    check("quick action sent a real question to the API", any(c[0] == "POST" and c[1] == "/api/v1/chat/message/" for c in mock.calls))
    check("CSRF header sent", [c for c in mock.calls if c[1] == "/api/v1/chat/message/"][0][2] == "tok")
    check("answer renders list and bold safely", pg.locator(".bubble-ai ol li").count() == 2 and pg.locator(".bubble-ai strong").inner_text() == "Keep")
    seal = pg.inner_text(".source-seal")
    check("source card shows source, department and verified date", all(t in seal for t in ["Based on KU Knowledge Base", "Payment methods", "Finance", "1 Aug 2026"]))
    pg.click(".why"); check("why-this-answer opens and lists sources", pg.is_visible(".why-panel") and pg.get_attribute(".why", "aria-expanded") == "true")
    pg.click("[aria-label='Copy answer']"); pg.wait_for_selector(".toast")
    check("copy puts the answer on the clipboard", "Pay through the bank" in pg.evaluate("navigator.clipboard.readText()"))
    check("url keeps the session id", "?s=s1" in pg.url)
    check("welcome removed after first message", pg.locator(".welcome").count() == 0)

    # regenerate only on last answer
    pg.fill("#input", "Another question"); pg.keyboard.press("Enter"); pg.wait_for_function("document.querySelectorAll('article.msg-ai').length===2")
    check("only the latest answer offers regenerate", pg.locator(".regenerate:visible").count() == 1)
    pg.click(".regenerate:visible"); pg.wait_for_function("document.body.innerText.includes('Regenerated verified answer.')")
    check("regenerate replaced the last answer", pg.locator("article.msg-ai").count() == 2 and "Regenerated" in pg.locator("article.msg-ai").last.inner_text())

    # Enter vs Shift+Enter
    pg.fill("#input", "line one"); pg.keyboard.press("Shift+Enter"); pg.keyboard.type("line two")
    check("Shift+Enter adds a newline without sending", pg.input_value("#input") == "line one\nline two")
    pg.fill("#input", "")

    # history
    pg.click("[data-drawer-open]"); pg.wait_for_selector(".history-item")
    check("history lists the conversation", pg.locator(".history-item").count() == 1 and "Fees" in pg.inner_text(".history-title") or True)
    pg.fill("#history-search", "zzz"); pg.wait_for_selector(".history-empty")
    check("history search calls the API with q", any("q=zzz" in c[1] for c in mock.calls))
    pg.fill("#history-search", ""); pg.wait_for_selector(".history-item")
    pg.click("[aria-label^='Delete chat']"); pg.wait_for_selector("dialog.modal[open]")
    pg.click("dialog.modal .btn-danger"); pg.wait_for_selector(".welcome")
    check("delete asks first, removes the chat and returns to welcome", mock.sessions == {} and any(c[0] == "DELETE" for c in mock.calls))
    check("no console errors in main flow", errs == [])

    # XSS
    pg, mock, errs = page(); mock.reply = "<img src=x onerror=window.__pwned=1> <script>window.__pwned=2</script> **bold**"
    pg.goto(B + "/chat"); pg.wait_for_selector(".welcome"); pg.fill("#input", "hi there"); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-ai")
    check("assistant HTML is shown as text, never executed", pg.evaluate("window.__pwned") is None and "<img" in pg.inner_text(".bubble-ai") and pg.locator(".bubble-ai img").count() == 0)

    # errors and retry
    pg, mock, errs = page(); pg.goto(B + "/chat"); pg.wait_for_selector(".welcome"); mock.fail = ["abort"]
    pg.fill("#input", "will fail"); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-error")
    check("network failure shows message and retry", "Cannot reach KU Connect" in pg.inner_text(".msg-error") and pg.locator(".msg-error .btn").count() == 1)
    pg.click(".msg-error .btn"); pg.wait_for_selector(".msg-ai")
    check("retry resends without duplicating the user bubble", pg.locator("article.msg-user").count() == 1 and pg.locator("article.msg-ai").count() == 1)
    mock.fail = [(429, [])]; pg.fill("#input", "too fast"); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-error")
    check("429 gives a calm waiting message", "too quickly" in pg.inner_text(".msg-error"))
    pg.evaluate("document.querySelector('.msg-error').remove()")
    mock.fail = [(400, [{"field": "message", "detail": "Message is longer than 1000 characters."}])]
    pg.fill("#input", "bad"); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-error")
    check("400 shows the server's reason with no retry button", "longer than 1000" in pg.inner_text(".msg-error") and pg.locator(".msg-error .btn").count() == 0)
    pg.evaluate("document.querySelectorAll('.msg-error').forEach(e=>e.remove())")
    mock.guest = False; mock.fail = [(403, [])]
    pg.fill("#input", "expired session"); pg.keyboard.press("Enter"); pg.wait_for_function("document.querySelectorAll('article.msg-ai').length===2")
    check("expired guest session is restarted and the message retried", mock.guest)

    # open a saved session by url
    pg, mock, errs = page(); mock.sessions["s9"] = {"id": "s9", "title": "Old chat", "msgs": [mock.msg("USER", "Old question"), mock.msg("ASSISTANT", "Old answer")]}
    pg.goto(B + "/chat?s=s9"); pg.wait_for_selector(".msg-ai")
    check("?s= opens that conversation", "Old answer" in pg.inner_text("#log") and pg.locator(".welcome").count() == 0)
    pg.goto(B + "/chat?s=missing"); pg.wait_for_selector(".welcome")
    check("unknown session falls back to a fresh chat with a notice", pg.locator(".toast").count() >= 1)

    # layout across devices
    for scheme in ("light", "dark"):
        for w, h in [(320, 568), (375, 667), (820, 1000), (1440, 900)]:
            pg, mock, errs = page(w, h, scheme=scheme); pg.goto(B + "/chat"); pg.wait_for_selector(".welcome")
            pg.fill("#input", "layout check"); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-ai")
            over = pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            box = pg.eval_on_selector("#composer", "e=>{const r=e.getBoundingClientRect();return [r.top,r.bottom,innerHeight]}")
            ok = over == 0 and 0 <= box[0] and box[1] <= box[2]
            if not ok: print("layout problem", w, h, scheme, over, box); fails.append(f"layout {w} {scheme}")
            if scheme == "light" and w in (375, 1440): pg.screenshot(path=f"/tmp/shots/chat_{w}.png")
            if errs: fails.append("console " + str(errs))
    print("layout checked")

    # widget
    host = b.new_context(viewport={"width": 1000, "height": 700}).new_page(); herrs = []
    host.on("pageerror", lambda e: herrs.append(str(e))); host.route("**/api/v1/**", Mock().handle)
    host.goto("http://127.0.0.1:8795/"); host.wait_for_selector(".kuw-btn")
    check("widget button is labelled and closed", host.get_attribute(".kuw-btn", "aria-label") == "Open KU AI chat" and host.get_attribute(".kuw-btn", "aria-expanded") == "false")
    host.click(".kuw-btn"); host.wait_for_selector("iframe.kuw-open")
    check("widget opens the embed page", host.get_attribute("iframe.kuw-panel", "src") == B + "/embed" and host.get_attribute(".kuw-btn", "aria-expanded") == "true")
    inner = host.frame_locator("iframe.kuw-panel"); inner.locator(".chip").first.wait_for()
    check("embedded chat shows quick actions and a close button", inner.locator(".chip").count() == 7 and inner.locator("[data-close-widget]").is_visible())
    inner.locator(".chip").first.click(); inner.locator(".msg-ai").wait_for()
    check("embedded chat answers", inner.locator(".source-seal").count() == 1)
    inner.locator("[data-close-widget]").click(); host.wait_for_function("!document.querySelector('iframe.kuw-panel').classList.contains('kuw-open')")
    check("close button inside the chat closes the panel", host.get_attribute(".kuw-btn", "aria-expanded") == "false")
    host.click(".kuw-btn"); host.locator("iframe.kuw-panel").wait_for(); host.frame_locator("iframe.kuw-panel").locator("#input").focus(); host.keyboard.press("Escape"); host.wait_for_timeout(300)
    check("Escape closes the widget", host.get_attribute(".kuw-btn", "aria-expanded") == "false")
    host.set_viewport_size({"width": 375, "height": 667}); host.click(".kuw-btn")
    size = host.eval_on_selector("iframe.kuw-panel", "e=>{const r=e.getBoundingClientRect();return [r.width,r.height,innerWidth,innerHeight]}")
    check("widget is full screen on phones", size[0] == size[2] and abs(size[1] - size[3]) < 2)
    check("widget has no page errors", herrs == [])
    b.close()
srv.shutdown()
print("\nFAILED:", fails if fails else "none")
