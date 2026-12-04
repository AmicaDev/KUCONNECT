import ast, pathlib, re, collections
ROOT = pathlib.Path(__file__).resolve().parents[2]; problems = []; notes = []
def parse(p): return ast.parse(p.read_text(encoding="utf-8"))
# ---------- models: collect fields
FIELD_TYPES = {"CharField","TextField","IntegerField","PositiveIntegerField","PositiveSmallIntegerField","PositiveBigIntegerField","BooleanField","DateField","DateTimeField","UUIDField","JSONField","FloatField","EmailField","SlugField","URLField","ForeignKey","OneToOneField","ManyToManyField","GenericIPAddressField","BigAutoField"}
models = {}   # "app.Class" -> {fields:set, bases:[], abstract:bool, props:set, file}
for mf in ROOT.glob("apps/*/models.py"):
    app = mf.parent.name; tree = parse(mf)
    for c in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        info = {"fields": {"id", "pk"}, "bases": [b.id if isinstance(b, ast.Name) else getattr(b, "attr", "") for b in c.bases], "abstract": False, "props": set(), "file": mf, "fk": []}
        for n in c.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                fn = n.value.func; fname = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
                if fname in FIELD_TYPES:
                    for t in n.targets: info["fields"].add(t.id)
                    if fname in ("ForeignKey", "OneToOneField") and n.value.args: info["fk"].append((n.targets[0].id, n.value.args[0], n.value.keywords))
            if isinstance(n, (ast.FunctionDef,)): info["props"].add(n.name)
            if isinstance(n, ast.ClassDef) and n.name == "Meta":
                for m in n.body:
                    if isinstance(m, ast.Assign) and any(getattr(t, "id", "") == "abstract" for t in m.targets): info["abstract"] = True
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name): info["props"].add(t.id)
        models[f"{app}.{c.name}"] = info
def all_fields(key, seen=None):
    seen = seen or set()
    if key in seen or key not in models: return set()
    seen.add(key); info = models[key]; out = set(info["fields"]) | set(info["props"])
    app = key.split(".")[0]
    for b in info["bases"]:
        for k in (f"{app}.{b}", *[m for m in models if m.endswith("." + b)]): out |= all_fields(k, seen)
    if 'AbstractUser' in info['bases']: out |= {'username','first_name','last_name','email','is_active','is_staff','is_superuser','date_joined','last_login','password','groups','user_permissions'}
    for fk in [f for f in out]:  # FK attname
        out.add(fk + "_id")
    return out
print("models:", len(models))
# ---------- constraint / index names
names = collections.Counter()
for mf in ROOT.glob("apps/*/models.py"):
    src = mf.read_text(encoding="utf-8")
    for m in re.finditer(r'(?:models\.Index|GinIndex)\((?:.|\n)*?name="([^"]+)"', src):
        if len(m.group(1)) > 30: problems.append(f"INDEX name >30 chars: {m.group(1)} ({mf.parent.name})")
        names[m.group(1)] += 1
    for m in re.finditer(r'name=f?"([^"]+)"', src): names[m.group(1)] += 0
dups = [n for n, c in collections.Counter(re.findall(r'name="([^"]+)"', "".join(p.read_text(encoding="utf-8") for p in ROOT.glob("apps/*/models.py")))).items() if c > 1]
if dups: notes.append(f"names repeated (fine only if in different classes/tables): {dups}")
# ---------- related_name clashes
rel = collections.defaultdict(list)
for key, info in models.items():
    if info["abstract"]: continue
    for fname, target, kws in info["fk"]:
        rn = next((k.value.value for k in kws if k.arg == "related_name" and isinstance(k.value, ast.Constant)), None)
        t = target.value if isinstance(target, ast.Constant) else getattr(target, "id", getattr(target, "attr", "?"))
        if rn and rn != "+": rel[(str(t), rn)].append(key)
for k, v in rel.items():
    if len(v) > 1: problems.append(f"related_name clash {k}: {v}")
# ---------- serializers / admin referencing model fields
def lit_tuple(node):
    if isinstance(node, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.elts): return [e.value for e in node.elts]
    return None
def class_attrs(c): 
    out = set()
    for n in c.body:
        if isinstance(n, ast.Assign): out |= {t.id for t in n.targets if isinstance(t, ast.Name)}
        if isinstance(n, ast.FunctionDef): out.add(n.name)
    return out
for sf in ROOT.glob("apps/*/serializers.py"):
    app = sf.parent.name; tree = parse(sf)
    for c in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        meta = next((n for n in c.body if isinstance(n, ast.ClassDef) and n.name == "Meta"), None)
        if not meta: continue
        mdl = next((m.value.id for m in meta.body if isinstance(m, ast.Assign) and any(getattr(t, "id", "") == "model" for t in m.targets) and isinstance(m.value, ast.Name)), None)
        fields = next((lit_tuple(m.value) for m in meta.body if isinstance(m, ast.Assign) and any(getattr(t, "id", "") == "fields" for t in m.targets)), None)
        if not mdl or not fields: continue
        key = f"{app}.{mdl}" if f"{app}.{mdl}" in models else next((k for k in models if k.endswith("." + mdl)), None)
        if not key: continue
        known = all_fields(key) | class_attrs(c)
        # inherited serializer attrs
        for b in c.bases:
            bn = b.id if isinstance(b, ast.Name) else None
            for oc in [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == bn]: known |= class_attrs(oc)
        for f in fields:
            if f not in known: problems.append(f"SERIALIZER {app}.{c.name}: field '{f}' not on {mdl}")
for af in ROOT.glob("apps/*/admin.py"):
    app = af.parent.name; tree = parse(af); src = af.read_text(encoding="utf-8")
    for c in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        reg = [d for d in c.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "register"]
        mdl = reg[0].args[0].id if reg and reg[0].args and isinstance(reg[0].args[0], ast.Name) else None
        if not mdl: continue
        key = f"{app}.{mdl}" if f"{app}.{mdl}" in models else next((k for k in models if k.endswith("." + mdl)), None)
        if not key: continue
        known = all_fields(key) | class_attrs(c)
        for b in c.bases:
            bn = b.id if isinstance(b, ast.Name) else None
            for oc in [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == bn]: known |= class_attrs(oc)
        for n in c.body:
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") in ("list_display", "list_filter", "search_fields", "readonly_fields", "autocomplete_fields", "ordering", "fields") for t in n.targets):
                vals = lit_tuple(n.value) if not isinstance(n.value, ast.BinOp) else None
                for v in vals or []:
                    base = v.lstrip("-^=@").split("__")[0]
                    if base not in known: problems.append(f"ADMIN {app}.{c.name}: '{v}' not a field/method")
# ---------- urls: includes resolve
for uf in [ROOT / "config/urls.py", *ROOT.glob("apps/*/urls.py"), *ROOT.glob("apps/*/*_urls.py")]:
    for m in re.finditer(r'include\("([\w.]+)"\)', uf.read_text(encoding="utf-8")):
        p = ROOT / (m.group(1).replace(".", "/") + ".py")
        if not p.exists(): problems.append(f"URL include {m.group(1)} missing (in {uf.name})")
# ---------- INSTALLED_APPS vs app dirs
base = (ROOT / "config/settings/base.py").read_text(encoding="utf-8")
installed = set(re.findall(r'"apps\.(\w+)"', base))
dirs = {p.name for p in ROOT.glob("apps/*") if p.is_dir() and (p / "__init__.py").exists()}
print("apps not installed:", sorted(dirs - installed), "| installed but missing:", sorted(installed - dirs))
# ---------- test fixtures
builtin = {"monkeypatch", "settings", "mailoutbox", "tmp_path", "db", "client", "rf", "admin_client", "request", "capsys", "transactional_db", "django_assert_num_queries", "django_assert_max_num_queries"}
fixtures = set(); 
def fixtures_in(p):
    out = set()
    for n in parse(p).body:
        if isinstance(n, ast.FunctionDef) and any((isinstance(d, ast.Attribute) and d.attr == "fixture") or (isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "fixture") for d in n.decorator_list): out.add(n.name)
        if isinstance(n, ast.ImportFrom) and n.module and n.module.endswith("conftest"):
            for a in n.names: out.add(a.asname or a.name)
    return out
conf = {p: fixtures_in(p) for p in ROOT.rglob("conftest.py")}
for tf in ROOT.rglob("test_*.py"):
    avail = set(builtin)
    for cp, fx in conf.items():
        if cp.parent in tf.parents or cp.parent == ROOT: avail |= fx
    avail |= fixtures_in(tf)
    for n in ast.walk(parse(tf)):
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
            params = [a.arg for a in n.args.args]
            pm = [d for d in n.decorator_list if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "parametrize"]
            pnames = set()
            for d in pm:
                if d.args and isinstance(d.args[0], ast.Constant): pnames |= {x.strip() for x in d.args[0].value.split(",")}
            for a in params:
                if a not in avail and a not in pnames and a != "self": problems.append(f"FIXTURE {tf.relative_to(ROOT)}::{n.name}: '{a}' not available")
print("PROBLEMS:", len(problems)); [print(" ", x) for x in problems]
print("NOTES:"); [print(" ", x) for x in notes]
