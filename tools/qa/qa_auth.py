import json, subprocess, sys, time, threading, http.server, socketserver, os, re
ROOT = "/home/claude/ku-connect/frontend"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def translate_path(self, path):
        path = path.split("?")[0].split("#")[0]
        if "." not in os.path.basename(path) and path != "/": path += ".html"
        return super().translate_path(path)
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 8771), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:8771"
from playwright.sync_api import sync_playwright
def env(data=None, ok=True, message="OK", errors=None): return json.dumps({"success": ok, "data": data, "message": message, "errors": errors or []})
def err(status, message, errors): return dict(status=status, content_type="application/json", body=env(None, False, message, errors))
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

with sync_playwright() as p:
    b = p.chromium.launch()
    def new(width=375, state=None):
        ctx = b.new_context(viewport={"width": width, "height": 800})
        pg = ctx.new_page(); log = {"errors": [], "reqs": []}
        pg.on("pageerror", lambda e: log["errors"].append(str(e)))
        pg.on("console", lambda m: log["errors"].append(m.text) if m.type == "error" else None)
        def route(r):
            req = r.request; url = req.url.replace(B, ""); log["reqs"].append((req.method, url, req.headers.get("x-csrftoken")))
            h = (state or {}).get(url.split("?")[0])
            if url.startswith("/api/v1/auth/csrf/"):
                return r.fulfill(status=200, content_type="application/json", body=env({"csrf": "x"}), headers={"Set-Cookie": "csrftoken=tok123; Path=/"})
            if callable(h): return r.fulfill(**h(req))
            return r.fulfill(status=404, content_type="application/json", body=env(None, False, "nf"))
        pg.route("**/api/v1/**", route)
        return pg, log

    # login: wrong credentials
    pg, log = new(state={"/api/v1/auth/login/": lambda q: err(401, "Invalid email, username or password.", [{"field": "detail", "detail": "Invalid email, username or password.", "code": "invalid_credentials"}])})
    pg.goto(B + "/login"); pg.fill("#identifier", "amina"); pg.fill("#password", "x"); pg.click("button[type=submit]"); pg.wait_for_timeout(400)
    check("login shows invalid-credentials alert", "Invalid email" in pg.inner_text("[data-form-alert]") and pg.is_visible("[data-form-alert]"))
    post = [r for r in log["reqs"] if r[0] == "POST"][0]
    check("CSRF header sent from fetched cookie", post[2] == "tok123")
    check("login no console errors besides expected 401", all("401" in e or "Failed to load" in e for e in log["errors"]))

    # login: unverified
    pg, log = new(state={"/api/v1/auth/login/": lambda q: err(403, "Verify your email address before signing in.", [{"field": "detail", "detail": "Verify your email address before signing in.", "code": "email_not_verified"}])})
    pg.goto(B + "/login"); pg.fill("#identifier", "amina"); pg.fill("#password", "x"); pg.click("button[type=submit]"); pg.wait_for_timeout(400)
    check("unverified alert links to resend page", pg.get_attribute("[data-form-alert] a", "href") == "/verify-email")

    # login success -> /account (with next sanitising)
    ok_user = {"authenticated": True, "user": {"username": "amina", "email": "amina@example.com", "display_name": "Amina N", "role": "STUDENT", "email_verified": True}, "guest": False}
    st = {"/api/v1/auth/login/": lambda q: dict(status=200, content_type="application/json", body=env({"user": {}})),
          "/api/v1/auth/session/": lambda q: dict(status=200, content_type="application/json", body=env(ok_user))}
    pg, log = new(state=st); pg.goto(B + "/login?next=//evil.example"); pg.fill("#identifier", "a"); pg.fill("#password", "x"); pg.click("button[type=submit]"); pg.wait_for_timeout(800)
    check("open-redirect blocked, lands on /account", pg.url.startswith(B + "/account"))
    check("account page shows user details", "amina@example.com" in pg.inner_text("#account-panel") and pg.is_visible("#account-panel"))

    # register field errors
    st = {"/api/v1/auth/register/": lambda q: err(400, "Unable to process your request", [{"field": "email", "detail": "An account with this email already exists.", "code": "invalid"}, {"field": "password", "detail": "This password is too common.", "code": "password_too_common"}])}
    pg, log = new(state=st); pg.goto(B + "/register")
    for k, v in dict(email="a@b.co", username="amina", password="x", password_confirm="x").items(): pg.fill("#" + k, v)
    pg.click("button[type=submit]"); pg.wait_for_timeout(400)
    check("register inline email error", "already exists" in pg.inner_text("#email-err") and pg.get_attribute("#email", "aria-invalid") == "true")
    check("register focus moves to first invalid field", pg.evaluate("document.activeElement.id") == "email")
    check("submit button re-enabled", pg.is_enabled("button[type=submit]"))

    # register success -> verify page
    st = {"/api/v1/auth/register/": lambda q: dict(status=201, content_type="application/json", body=env({"email": "a@b.co", "verification_required": True}))}
    pg, log = new(state=st); pg.goto(B + "/register")
    for k, v in dict(email="a@b.co", username="amina", password="x", password_confirm="x").items(): pg.fill("#" + k, v)
    pg.click("button[type=submit]"); pg.wait_for_timeout(700)
    check("register success goes to verify page with notice", "verify-email" in pg.url and "Check your email" in pg.inner_text("#verify-status"))

    # forgot
    st = {"/api/v1/auth/password-reset/": lambda q: dict(status=200, content_type="application/json", body=env(None, True, "If an account exists for that email, we have sent reset instructions."))}
    pg, log = new(state=st); pg.goto(B + "/forgot-password"); pg.fill("#email", "a@b.co"); pg.click("button[type=submit]"); pg.wait_for_timeout(400)
    check("forgot shows generic success and hides form", "If an account exists" in pg.inner_text("[data-form-alert]") and not pg.is_visible("#forgot-form"))

    # reset incomplete link
    pg, log = new(); pg.goto(B + "/reset-password")
    check("reset with no token shows error", "incomplete" in pg.inner_text("[data-form-alert]") and not pg.is_visible("#reset-form"))

    # verify success and failure
    st = {"/api/v1/auth/verify-email/": lambda q: dict(status=200, content_type="application/json", body=env(None, True, "ok"))}
    pg, log = new(state=st); pg.goto(B + "/verify-email?token=abc"); pg.wait_for_timeout(800)
    check("verify success redirects to login banner", "/login?verified=1" in pg.url and "Email verified" in pg.inner_text("[data-form-alert]"))
    st = {"/api/v1/auth/verify-email/": lambda q: err(400, "Unable to process your request", [{"field": "token", "detail": "This verification link is invalid or has expired.", "code": "invalid"}])}
    pg, log = new(state=st); pg.goto(B + "/verify-email?token=bad"); pg.wait_for_timeout(500)
    check("verify failure shows reason and resend form", "invalid or has expired" in pg.inner_text("#verify-status") and pg.is_visible("#resend-form"))

    # account when signed out redirects
    st = {"/api/v1/auth/session/": lambda q: dict(status=200, content_type="application/json", body=env({"authenticated": False, "user": None, "guest": False}))}
    pg, log = new(state=st); pg.goto(B + "/account"); pg.wait_for_timeout(700)
    check("signed-out account redirects to login with next", "/login?next=/account" in pg.url)

    # backend unreachable
    pg, log = new(); pg.route("**/api/v1/**", lambda r: r.abort()); pg.goto(B + "/login"); pg.fill("#identifier", "a"); pg.fill("#password", "x"); pg.click("button[type=submit]"); pg.wait_for_timeout(500)
    check("network failure shows friendly message", "Cannot reach KU Connect" in pg.inner_text("[data-form-alert]"))

    # layout: overflow and screenshots, both themes
    for scheme in ("light", "dark"):
        for width in (320, 375, 820, 1440):
            ctx = b.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme); pg = ctx.new_page()
            pg.route("**/api/v1/**", lambda r: r.fulfill(status=200, content_type="application/json", body=env({"authenticated": False, "user": None, "guest": False, "status": "ok", "version": "x"})))
            for u in ["/", "/login", "/register", "/forgot-password", "/reset-password?uid=a&token=b", "/verify-email"]:
                pg.goto(B + u); pg.wait_for_timeout(150)
                o = pg.evaluate("document.documentElement.scrollWidth-document.documentElement.clientWidth")
                if o > 0: fails.append(f"overflow {u} {width} {scheme}"); print("FAIL overflow", u, width, scheme, o)
            if scheme == "light" and width in (375, 1440):
                pg.goto(B + "/register"); pg.wait_for_timeout(200); pg.screenshot(path=f"/tmp/shots/register_{width}.png", full_page=True)
    b.close()
srv.shutdown()
print("\nFAILED:", fails if fails else "none")
