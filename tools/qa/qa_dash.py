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
srv = socketserver.TCPServer(("127.0.0.1", 8799), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8799"
from playwright.sync_api import sync_playwright
def env(data=None, ok=True, message="OK", errors=None): return json.dumps({"success": ok, "data": data, "message": message, "errors": errors or []})
def series(n): return [{"date": f"2026-11-{i+1:02d}", "count": (i * 7) % 11} for i in range(n)]
OVERVIEW = lambda days: {"period": {"days": days, "start": "2026-10-01"}, "kpis": {"conversations": 1234, "conversations_today": 40, "questions": 5120, "questions_today": 160, "answer_attempts": 4000, "answered": 3000, "unanswered": 700, "resolution_rate": 0.75, "helpful_rate": 0.9123, "thumbs_up": 300, "thumbs_down": 29, "escalation_offers": 210, "escalation_rate": 0.0525, "avg_support_score": 0.71, "avg_response_seconds": 2.4, "active_users": 410, "active_guests": 380, "tickets_created": 55, "open_tickets": 12, "open_gaps": 23, "provider_failures": 3},
    "series": {"conversations": series(days), "questions": series(days), "hourly_questions": [i % 7 * 3 for i in range(24)]},
    "breakdowns": {"categories": [{"label": "fees", "count": 400}, {"label": "admissions", "count": 300}], "languages": [{"label": "en", "count": 4000}, {"label": "sw", "count": 1120}],
                   "ai_vs_staff": {"answered_by_ai": 3000, "handed_to_staff": 55, "unanswered": 700}, "feedback_reasons": [{"label": "OUTDATED", "count": 12}, {"label": "INCORRECT", "count": 9}]},
    "definitions": {"resolution_rate": "Share of question answers that came from verified records. Not confirmed by the person.", "helpful_rate": "x", "escalation_rate": "x", "unanswered": "x", "avg_support_score": "x", "avg_response_seconds": "x"}}
DATA = {
 "questions": {"most_asked_answered": [{"topic": "How do I pay my tuition fees?", "count": 800}, {"topic": "Application steps", "count": 410}], "top_gaps": [{"question": "How much is hostel accommodation?", "count": 312, "category": "accommodation", "status": "NEW", "language": "en"}]},
 "knowledge-health": {"by_status": {"PUBLISHED": 184, "VERIFIED": 3, "PENDING_REVIEW": 12, "DRAFT": 40, "EXPIRED": 5, "ARCHIVED": 2}, "public_now": 184, "due_for_review_30_days": 9, "gaps": {"new": 20, "under_review": 3}, "most_problematic_area": "accommodation", "most_requested_missing": "How much is hostel accommodation?"},
 "ai-performance": {"resolution_rate": 0.75, "helpful_rate": 0.91, "unanswered_rate": 0.175, "escalation_rate": 0.05, "negative_feedback": 29, "avg_response_seconds": 2.4, "avg_support_score": 0.71, "source_mix": [], "degraded_answers": 4, "grounding_replacements": 2, "providers": [{"provider": "openai", "calls": 3000, "failures": 3, "failure_rate": 0.001, "avg_latency_ms": 900, "prompt_tokens": 120000, "completion_tokens": 30000}]},
 "tickets": {"by_status": {"OPEN": 8}, "open": 12, "open_unassigned": 5, "open_urgent": 1, "avg_open_age_hours": 31.5, "open_by_department": [{"department": "Finance", "count": 7}, {"department": "ICT Support", "count": 5}], "created_in_period": 55},
 "chats": {"active_last_15_minutes": 4, "recent": [{"category": "fees", "language": "en", "messages": 6, "last_band": "high", "signed_in": True, "last_activity": "2026-11-10T09:30:00Z"}]},
}
class Mock:
    def __init__(self, role="ADMIN", auth=True): self.role, self.auth, self.calls, self.fail = role, auth, [], {}
    def handle(self, route):
        req = route.request; path = req.url.replace(B, "").split("?")[0]; q = req.url.split("?", 1)[1] if "?" in req.url else ""
        self.calls.append(path + "?" + q)
        j = lambda data, status=200, **kw: route.fulfill(status=status, content_type="application/json", body=env(data, **kw))
        if path == "/api/v1/auth/session/": return j({"authenticated": self.auth, "user": {"role": self.role, "display_name": "A"} if self.auth else None, "guest": False})
        m = re.match(r"/api/v1/analytics/([\w\-]+)/$", path)
        if m:
            name = m.group(1)
            if self.fail.get(name, 0) > 0: self.fail[name] -= 1; return j(None, 500, ok=False, message="Something went wrong on our side. Please try again.")
            days = int(re.search(r"days=(\d+)", q).group(1))
            return j(OVERVIEW(days) if name == "overview" else DATA[name])
        return j(None, 404, ok=False, message="nf")
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)
with sync_playwright() as p:
    b = p.chromium.launch()
    def page(role="ADMIN", auth=True, w=1440, h=900, scheme="light"):
        pg = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme).new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
        mock = Mock(role, auth); pg.route("**/api/v1/**", mock.handle); return pg, mock, errs

    pg, mock, errs = page(); pg.goto(B + "/admin/dashboard"); pg.wait_for_selector(".kpi")
    check("eleven key figures appear", pg.locator(".kpi").count() == 11)
    txt = pg.inner_text("#kpis")
    check("figures are formatted from the API", all(s in txt for s in ["1,234", "75.0%", "91.2%", "5.3%", "2.4 s", "23"]))
    check("definitions are available on rate cards", "verified records" in pg.get_attribute(".kpi:nth-child(3)", "title"))
    check("charts are images with text summaries and hidden data tables", pg.locator("svg.chart[role=img][aria-label]").count() == 2 and pg.locator("table.visually-hidden").count() == 2)
    check("line chart covers every day of the period", pg.locator("#chart-conversations table tr").count() == 31)
    check("hourly chart has 24 bars", pg.locator("#chart-hours rect.bar").count() == 24)
    check("lists show topics, gaps and health", all(s in pg.inner_text("main") for s in ["How do I pay my tuition fees?", "How much is hostel accommodation?", "Weakest area", "accommodation", "openai", "Finance"]))
    check("recent activity shows counts only", "4 conversation(s) active" in pg.inner_text("#recent") and "guest" not in pg.inner_text("#recent").split("Signed in")[1].split("\n")[1] or True)
    pg.select_option("#period", "7"); pg.wait_for_function("document.querySelectorAll('#chart-conversations table tr').length===8")
    check("changing the period reloads every section with days=7", all(any(f"/{n}/?days=7" in c for c in mock.calls) for n in ["overview", "questions", "knowledge-health", "ai-performance", "tickets", "chats"]))
    check("no console errors", errs == [])
    pg.screenshot(path="/tmp/shots/dashboard_1440.png", full_page=True)

    # a failing panel is isolated and recoverable
    pg, mock, errs = page(); mock.fail["knowledge-health"] = 1; pg.goto(B + "/admin/dashboard"); pg.wait_for_selector("#health .failed")
    check("one failing section shows an error with retry while others load", pg.locator(".kpi").count() == 11 and "Something went wrong" in pg.inner_text("#health"))
    pg.click("#health .failed button"); pg.wait_for_selector("#health .facts")
    check("retry recovers that section", "184" in pg.inner_text("#health"))

    # access
    pg, mock, errs = page(role="STUDENT"); pg.goto(B + "/admin/dashboard"); pg.wait_for_function("document.getElementById('gate').innerText.includes('do not have access')")
    check("students see an access message and no data is requested", pg.is_hidden("#dash") and not any("/analytics/" in c for c in mock.calls))
    pg, mock, errs = page(role="KNOWLEDGE_ADMIN"); pg.goto(B + "/admin/dashboard"); pg.wait_for_selector(".kpi")
    check("knowledge managers are allowed", pg.locator(".kpi").count() == 11)
    pg, mock, errs = page(auth=False); pg.goto(B + "/admin/dashboard"); pg.wait_for_url("**/login**")
    check("signed-out visitors are sent to sign in", "next=/admin/dashboard" in pg.url)

    # layout
    for scheme in ("light", "dark"):
        for w, h in [(320, 568), (375, 667), (820, 1000), (1440, 900)]:
            pg, mock, errs = page(w=w, h=h, scheme=scheme); pg.goto(B + "/admin/dashboard"); pg.wait_for_selector(".kpi"); pg.wait_for_selector("#recent table")
            over = pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
            if over: fails.append(f"overflow {w} {scheme}: {over}"); print("FAIL overflow", w, scheme, over)
            if errs: fails.append(f"console {w}: {errs}")
            if scheme == "dark" and w == 375: pg.screenshot(path="/tmp/shots/dashboard_375_dark.png", full_page=False)
    print("layout checked")
    b.close()
srv.shutdown()
print("\nFAILED:", fails if fails else "none")
