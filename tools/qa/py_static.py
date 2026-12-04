"""Static checks for the Django project without importing Django."""
import ast, builtins, pathlib, symtable, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
files = [p for p in ROOT.rglob("*.py") if "migrations" not in p.parts and "scratch" not in p.parts and ".venv" not in p.parts]
mods = {}
for p in files:
    rel = p.relative_to(ROOT).with_suffix("")
    name = ".".join(rel.parts[:-1]) if rel.name == "__init__" else ".".join(rel.parts)
    mods[name] = p
def top_names(tree):
    names = set()
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)): names.add(n.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name): names.add(x.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names: names.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.If, ast.Try, ast.With, ast.For)):
            for x in ast.walk(n):
                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store): names.add(x.id)
                if isinstance(x, (ast.FunctionDef, ast.ClassDef)): names.add(x.name)
                if isinstance(x, (ast.Import, ast.ImportFrom)):
                    for a in x.names: names.add((a.asname or a.name).split(".")[0])
    return names
trees, tops = {}, {}
problems = []
for name, p in mods.items():
    try: trees[name] = ast.parse(p.read_text(encoding="utf-8"))
    except SyntaxError as e: problems.append(f"SYNTAX {p}: {e}"); continue
    tops[name] = top_names(trees[name])
# ---- 1. project imports resolve
def resolve(cur, node):
    if node.level:
        pkg = cur.split(".")
        if not (mods[cur].name == "__init__.py"): pkg = pkg[:-1]
        base = pkg[: len(pkg) - (node.level - 1)] if node.level > 1 else pkg
        return ".".join(base + ([node.module] if node.module else []))
    return node.module
for name, tree in trees.items():
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            target = resolve(name, node)
            if not target or not (target.startswith("apps") or target.startswith("config")): continue
            if target not in mods:
                problems.append(f"IMPORT {name}: module {target} not found"); continue
            for a in node.names:
                if a.name == "*": continue
                sub = f"{target}.{a.name}"
                if a.name not in tops[target] and sub not in mods:
                    problems.append(f"IMPORT {name}: {a.name} not defined in {target}")
        elif isinstance(node, ast.Import):
            for a in node.names:
                if (a.name.startswith("apps") or a.name.startswith("config")) and a.name not in mods:
                    problems.append(f"IMPORT {name}: {a.name} not found")
# ---- 2. undefined global names (typos, missing imports)
BUILTINS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__conditional_annotations__", "__annotate__"}
def check_table(tab, modnames, path):
    for sym in tab.get_symbols():
        if sym.is_global() and sym.is_referenced() and not sym.is_assigned() and not sym.is_imported():
            n = sym.get_name()
            if n not in modnames and n not in BUILTINS: problems.append(f"UNDEFINED {path}: name '{n}' in {tab.get_name()}")
    for ch in tab.get_children(): check_table(ch, modnames, path)
for name, p in mods.items():
    if name not in trees: continue
    try: st = symtable.symtable(p.read_text(encoding="utf-8"), str(p), "exec")
    except SyntaxError: continue
    modnames = {s.get_name() for s in st.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()} | tops[name]
    for s in st.get_symbols():  # module level references
        if s.is_referenced() and not (s.is_assigned() or s.is_imported() or s.is_namespace()) and s.get_name() not in BUILTINS and s.get_name() not in tops[name]:
            problems.append(f"UNDEFINED {p.relative_to(ROOT)}: module-level name '{s.get_name()}'")
    for ch in st.get_children(): check_table(ch, modnames, p.relative_to(ROOT))
# ---- 3. unused imports in non-test, non-__init__ files (noise reduction: report only)
unused = []
for name, tree in trees.items():
    if name.endswith(".__init__") or ".tests" in name or name.startswith("config.settings") or "conftest" in name: continue
    imported = {}
    for n in tree.body:
        if isinstance(n, ast.Import):
            for a in n.names: imported[(a.asname or a.name).split(".")[0]] = n.lineno
        elif isinstance(n, ast.ImportFrom):
            for a in n.names: imported[a.asname or a.name] = n.lineno
    used = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)} | {x.value.id for x in ast.walk(tree) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name)}
    src = mods[name].read_text()
    for imp, line in imported.items():
        if imp not in used and f"noqa" not in src.splitlines()[line - 1] and imp not in src.split("__all__")[-1] if "__all__" in src else imp not in used and "noqa" not in src.splitlines()[line - 1]:
            unused.append(f"{mods[name].relative_to(ROOT)}:{line} unused import {imp}")
print(f"{len(mods)} python modules checked")
print("PROBLEMS:", len(problems)); [print(" ", x) for x in problems]
print("UNUSED IMPORTS:", len(unused)); [print(" ", x) for x in unused]
