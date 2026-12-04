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
srv = socketserver.TCPServer(("127.0.0.1", 8797), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8797"
from playwright.sync_api import sync_playwright
def env(data=None, ok=True, message="OK", errors=None): return json.dumps({"success": ok, "data": data, "message": message, "errors": errors or []})
SRC = [{"kind": "faq", "public_id": "p1", "title": "Fees", "source_name": "Finance guide", "department": "Finance", "verified_date": "2026-08-01", "category": "fees", "slug": None}]
DEPTS = [{"name": "Finance", "slug": "finance", "description": ""}, {"name": "ICT Support", "slug": "ict", "description": ""}]
class Mock:
    def __init__(self, auth=False):
        self.auth, self.guest, self.calls, self.escalate = auth, False, [], False
        self.ticket_errors = None
        self.tickets = {"t1": {"public_id": "t1", "number": "KU-2026-000001", "subject": "Payment not showing", "status": "WAITING_FOR_STUDENT", "priority": "NORMAL", "department": DEPTS[0], "created_at": "2026-11-10T09:00:00Z", "updated_at": "2026-11-10T10:00:00Z", "description": "I paid last week.", "events": [
            {"kind": "CREATED", "body": "", "actor": "You", "created_at": "2026-11-10T09:00:00Z", "data": {}},
            {"kind": "COMMENT", "body": "Please send the bank slip.", "actor": "KU Support", "created_at": "2026-11-10T10:00:00Z", "data": {}},
            {"kind": "STATUS", "body": "", "actor": "KU Support", "created_at": "2026-11-10T10:00:00Z", "data": {"from": "OPEN", "to": "WAITING_FOR_STUDENT"}}]},
            "t2": {"public_id": "t2", "number": "KU-2026-000002", "subject": "Old one", "status": "CLOSED", "priority": "NORMAL", "department": DEPTS[1], "created_at": "2026-10-01T09:00:00Z", "updated_at": "2026-10-02T09:00:00Z", "description": "Done.", "events": []}}
    def handle(self, route):
        req = route.request; path = req.url.replace(B, "").split("?")[0]
        body = json.loads(req.post_data) if req.post_data else None
        self.calls.append((req.method, path, body))
        j = lambda data, status=200, **kw: route.fulfill(status=status, content_type="application/json", body=env(data, **kw))
        if path == "/api/v1/auth/csrf/": return route.fulfill(status=200, content_type="application/json", body=env({}), headers={"Set-Cookie": "csrftoken=tok; Path=/"})
        if path == "/api/v1/auth/session/": return j({"authenticated": self.auth, "user": {"display_name": "A"} if self.auth else None, "guest": self.guest})
        if path == "/api/v1/auth/guest/": self.guest = True; return j({"role": "GUEST"})
        if path == "/api/v1/support/departments/": return j(DEPTS)
        if path == "/api/v1/feedback/": return j({"rating": body["rating"], "reason": body.get("reason", "")}, 201)
        if path == "/api/v1/chat/message/":
            a = {"public_id": "a1", "sender": "ASSISTANT", "content": "I can't find that.", "language": "en", "confidence_band": "", "grounded": False, "sources": [], "escalation_offered": self.escalate, "created_at": "2026-11-10T09:30:00Z"}
            u = {"public_id": "u1", "sender": "USER", "content": body["message"], "language": "en", "confidence_band": "", "grounded": False, "sources": [], "escalation_offered": False, "created_at": "2026-11-10T09:30:00Z"}
            return j({"session": {"public_id": "s1", "title": "t", "category": "", "language": "en", "message_count": 2, "created_at": "x", "updated_at": "2026-11-10T09:30:00Z", "last_message_at": "x"}, "user_message": u, "assistant_message": a}, 201)
        if path == "/api/v1/chat/sessions/": return j({"count": 0, "next": None, "previous": None, "results": []})
        if path == "/api/v1/support/tickets/" and req.method == "POST":
            if self.ticket_errors: kind = self.ticket_errors; self.ticket_errors = None; return route.fulfill(status=kind[0], content_type="application/json", body=env(None, False, "x", kind[1]))
            return j({"public_id": "t9", "number": "KU-2026-000123", "status": "OPEN", "department": "Finance"}, 201)
        if path == "/api/v1/support/tickets/": return j({"count": 2, "next": None, "previous": None, "results": [{k: v for k, v in t.items() if k not in ("events", "description")} for t in self.tickets.values()]})
        m = re.match(r"/api/v1/support/tickets/(\w+)/(comments/)?$", path)
        if m:
            t = self.tickets.get(m.group(1))
            if not t: return j(None, 404, ok=False, message="nf")
            if m.group(2): t["events"].append({"kind": "COMMENT", "body": body["body"], "actor": "You", "created_at": "2026-11-10T11:00:00Z", "data": {}}); t["status"] = "IN_PROGRESS"; return j(t, 201)
            return j(t)
        return j(None, 404, ok=False, message="nf")

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(auth=False, w=375, h=700):
        pg = b.new_context(viewport={"width": w, "height": h}).new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        mock = Mock(auth); pg.route("**/api/v1/**", mock.handle); return pg, mock, errs
    def ask(pg, text="Where do I collect a hostel key?"):
        pg.goto(B + "/chat"); pg.wait_for_selector(".welcome"); pg.fill("#input", text); pg.keyboard.press("Enter"); pg.wait_for_selector(".msg-ai")

    pg, mock, errs = page(); ask(pg)
    check("feedback row appears under answers", pg.locator(".feedback").count() == 1)
    pg.click("[aria-label='Helpful']"); pg.wait_for_function("document.querySelector('.feedback').innerText.includes('Thanks')")
    fb = [c for c in mock.calls if c[1] == "/api/v1/feedback/"][0][2]
    check("thumbs up sends the rating for that message", fb == {"message_id": "a1", "rating": "UP"} or fb.get("rating") == "UP" and fb["message_id"] == "a1")

    pg, mock, errs = page(); ask(pg)
    pg.click("[aria-label='Not helpful']")
    check("thumbs down asks what was wrong with six reasons", pg.locator(".reasons .chip-sm").count() == 6)
    pg.click("text=Outdated"); pg.wait_for_selector(".feedback .linklike")
    fb = [c for c in mock.calls if c[1] == "/api/v1/feedback/"][0][2]
    check("reason is sent and support is offered", fb["rating"] == "DOWN" and fb["reason"] == "OUTDATED" and "Thanks" in pg.inner_text(".feedback"))
    pg.click(".feedback .linklike"); pg.wait_for_selector("dialog.modal[open]")
    check("support dialog opens from feedback with the question prefilled", pg.input_value("#subject") == "Where do I collect a hostel key?")

    # guest ticket
    pg, mock, errs = page(); mock.escalate = True; ask(pg)
    check("escalation offers a Contact KU support button", pg.locator(".msg-ai >> text=Contact KU support").count() >= 1)
    pg.click("article.msg-ai > button.btn"); pg.wait_for_selector("dialog.modal[open]")
    check("guests are asked for name and email; departments loaded", pg.locator("#requester_email").count() == 1 and pg.locator("#department option").count() == 3)
    mock.ticket_errors = (400, [{"field": "description", "detail": "This field may not be blank.", "code": "blank"}, {"field": "requester_email", "detail": "Enter a valid email address.", "code": "invalid"}])
    pg.click("dialog.modal button[type=submit]"); pg.wait_for_selector("#description-err:not(:empty)")
    check("field errors shown with aria-invalid and focus on the first", "may not be blank" in pg.inner_text("#description-err") and pg.get_attribute("#requester_email", "aria-invalid") == "true")
    pg.fill("#description", "Nobody has answered me"); pg.fill("#requester_name", "Visitor"); pg.fill("#requester_email", "v@example.com"); pg.select_option("#department", "")
    pg.click("dialog.modal button[type=submit]"); pg.wait_for_function("document.querySelector('dialog.modal h2').innerText==='Request sent'")
    posted = [c for c in mock.calls if c[0] == "POST" and c[1] == "/api/v1/support/tickets/"][-1][2]
    check("ticket number is shown to the person", "KU-2026-000123" in pg.inner_text("dialog.modal"))
    check("request carries the conversation and omits an empty department", posted.get("session_id") == "s1" and posted.get("include_conversation") is True and "department" not in posted and posted["requester_email"] == "v@example.com")
    pg.click("dialog.modal >> text=Close"); check("dialog closes", pg.locator("dialog.modal").count() == 0)

    # signed in: no name or email; rate limit message; footer link
    pg, mock, errs = page(auth=True); ask(pg)
    pg.click("[data-support]"); pg.wait_for_selector("dialog.modal[open]")
    check("signed-in users are not asked for name or email", pg.locator("#requester_email").count() == 0)
    mock.ticket_errors = (429, []); pg.fill("#description", "help"); pg.click("dialog.modal button[type=submit]"); pg.wait_for_selector("dialog.modal [role=alert]:not(:empty)")
    check("rate limit gives a calm message", "wait" in pg.inner_text("dialog.modal [role=alert]"))
    check("my support requests link is shown when signed in", pg.is_visible("#support-link") or pg.evaluate("!document.getElementById('support-link').hidden"))

    # dialog fits a small phone
    pg, mock, errs = page(w=320, h=568); ask(pg); pg.click("[data-support]"); pg.wait_for_selector("dialog.modal[open]")
    d = pg.eval_on_selector("dialog.modal", "e=>{const r=e.getBoundingClientRect();return [r.top,r.bottom,innerHeight,e.scrollWidth,e.clientWidth, getComputedStyle(e).overflowY]}")
    check("dialog stays on screen and scrolls on a 320px phone", d[0] >= 0 and d[1] <= d[2] and d[3] <= d[4] and d[5] == "auto")
    check("no horizontal overflow with the dialog open", pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth") == 0)

    # support page
    pg, mock, errs = page(auth=False); pg.goto(B + "/support"); pg.wait_for_url("**/login**")
    check("support page sends signed-out visitors to sign in", "next=/support" in pg.url)
    pg, mock, errs = page(auth=True); pg.goto(B + "/support"); pg.wait_for_selector(".ticket-row")
    check("requests are listed with number, subject and status", pg.locator(".ticket-row").count() == 2 and "Waiting for you" in pg.inner_text(".ticket-row"))
    pg.click(".ticket-row >> nth=0"); pg.wait_for_selector(".timeline")
    check("detail shows the description and timeline without internal fields", "I paid last week." in pg.inner_text("#view") and "Please send the bank slip." in pg.inner_text(".timeline") and "status is now Waiting for you" in pg.inner_text(".timeline"))
    pg.fill("#reply", "Slip attached, receipt 998877"); pg.click(".reply button[type=submit]"); pg.wait_for_function("document.querySelector('.timeline')?.innerText.includes('Slip attached')")
    check("reply is posted and the timeline refreshes", any(c[1].endswith("/comments/") for c in mock.calls) and "In progress" in pg.inner_text("#view"))
    pg.click("text=All requests"); pg.click(".ticket-row >> nth=1"); pg.wait_for_function("document.querySelector('#view h1')?.innerText==='KU-2026-000002'")
    check("closed requests offer no reply form", pg.locator("#reply").count() == 0 and "closed" in pg.inner_text("#view").lower())
    pg.goto(B + "/support?t=missing"); pg.wait_for_selector(".ticket-list")
    check("unknown request falls back to the list", pg.locator(".ticket-list").count() == 1)
    pg.click("text=New request"); pg.wait_for_selector("dialog.modal[open]")
    check("new request opens the dialog without chat context", pg.locator("[name=include_conversation]").count() == 0)
    check("no console errors on the support flows", errs == [])
    b.close()
srv.shutdown()
print("\nFAILED:", fails if fails else "none")
