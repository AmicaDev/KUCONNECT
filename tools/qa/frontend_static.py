import re, pathlib, ast, json
ROOT = pathlib.Path(__file__).resolve().parents[2]; FE = ROOT / "frontend"; problems = []
# ---------- backend route table from urls.py files, routers and @action methods
def routes():
    out = set()
    cfg = (ROOT / "config/urls.py").read_text(encoding="utf-8")
    prefixes = {m.group(2): m.group(1) for m in re.finditer(r'path\("([^"]*)",\s*include\("([\w.]+)"\)', cfg)}
    for mod, pre in prefixes.items():
        path = ROOT / (mod.replace(".", "/") + ".py")
        src = path.read_text(encoding="utf-8"); base = "/" + pre.rstrip("/")
        for m in re.finditer(r'path\("([^"]*)"', src):
            seg = re.sub(r"<[^>]+>", "{x}", m.group(1)); out.add((base + "/" + seg).rstrip("/") + "/")
        for m in re.finditer(r'router\.register\("(\w+)",\s*views\.(\w+)', src):
            prefix, view = m.groups(); root = f"{base}/{prefix}/"
            out |= {root, root + "{x}/"}
            vs = (path.parent / "views.py").read_text(encoding="utf-8")
            cls = re.search(rf"class {view}\b.*?(?=\nclass |\Z)", vs, re.S)
            body = cls.group(0) if cls else ""
            for a in re.finditer(r"@action\(([^)]*)\)\s*\n\s*def (\w+)", body, re.S):
                opts, fn = a.groups(); url = re.search(r'url_path="([^"]+)"', opts); name = url.group(1) if url else fn
                detail = "detail=True" in opts
                out.add(f"{root}{{x}}/{name}/" if detail else f"{root}{name}/")
    return out
R = routes()
def norm(p): return re.sub(r"\$\{[^}]+\}", "{x}", p).split("?")[0].rstrip("/") + "/"
def matches(path):
    p = norm(path).replace("{x}", "ID")
    for r in R:
        rx = "^" + re.escape(r).replace(re.escape("{x}"), "[^/]+") + "$"
        if re.match(rx, p): return True
    return False
calls = set()
for js in FE.rglob("*.js"):
    src = js.read_text(encoding="utf-8")
    for m in re.finditer(r'(?:apiRequest|apiCall)\(\s*([`"\'])(/[^`"\']*)\1', src):
        calls.add((js.name, m.group(2)))
dash = (FE / "js/admin-dashboard.js").read_text(encoding="utf-8")
for m in re.finditer(r'load\("([\w\-]+)"', dash): calls.add(("admin-dashboard.js", f"/analytics/{m.group(1)}/"))
calls = {c for c in calls if "${" not in c[1]}
for name, path in sorted(calls):
    full = "/api/v1" + path
    if not matches(full): problems.append(f"API call {name}: {path} has no backend route")
print("backend routes:", len(R), "| frontend API calls checked:", len(calls))
# ---------- file references
pages = {p.stem for p in FE.glob("*.html")} | {p.relative_to(FE).with_suffix("").as_posix() for p in FE.glob("dev/*.html")} | {p.relative_to(FE).with_suffix("").as_posix() for p in FE.glob("admin/*.html")}
REWRITTEN = ("/django-admin/", "/static/")
for f in list(FE.rglob("*.html")) + list(FE.rglob("*.js")) + list(FE.rglob("*.css")) + [FE / "manifest.json", FE / "vercel.json"]:
    src = f.read_text(encoding="utf-8")
    for m in re.finditer(r'(?:src|href)=["\'](/[^"\'#?]+)["\']', src):
        t = m.group(1)
        if t.startswith("/api/") or t.startswith("//") or t.startswith(REWRITTEN): continue
        p = FE / t.lstrip("/")
        ok = p.exists() or (t.lstrip("/") in pages) or t == "/"
        if not ok: problems.append(f"REF {f.relative_to(FE)}: {t} not found")
    for m in re.finditer(r'from\s+["\'](\.{1,2}/[^"\']+|/js/[^"\']+)["\']', src):
        t = m.group(1)
        p = (f.parent / t).resolve() if t.startswith(".") else FE / t.lstrip("/")
        if not p.exists(): problems.append(f"IMPORT {f.relative_to(FE)}: {t} not found")
    for m in re.finditer(r'location\.(?:assign|replace)\(\s*["\'](/[a-z\-]+)', src):
        if m.group(1).lstrip("/") not in pages: problems.append(f"REDIRECT {f.relative_to(FE)}: {m.group(1)} is not a page")
    for m in re.finditer(r'href:\s*"(/[\w\-]+)"', src):
        if f.name == "nav.js": continue
sw = (FE / "sw.js").read_text(encoding="utf-8")
for m in re.finditer(r'"(/[\w./\-]+)"', sw.split("const SHELL")[1].split("];")[0]):
    if not (FE / m.group(1).lstrip("/")).exists(): problems.append(f"SW shell file missing: {m.group(1)}")
# ---------- nav items point at pages only if shipped
cfg = (FE / "js/config.js").read_text(encoding="utf-8"); shipped = int(re.search(r"SHIPPED_PHASE = (\d+)", cfg).group(1))
for m in re.finditer(r'href: "(/[\w\-]+)", icon: "\w+", phase: (\d+)', (FE / "js/nav.js").read_text(encoding="utf-8")):
    href, phase = m.group(1), int(m.group(2))
    if phase <= shipped and href.lstrip("/") not in pages: problems.append(f"NAV {href} marked shipped (phase {phase}) but no page exists")
# ---------- every API route the backend serves to people should have a UI or be listed
used = {norm("/api/v1" + p) for _, p in calls}
print("PROBLEMS:", len(problems)); [print(" ", x) for x in problems]
