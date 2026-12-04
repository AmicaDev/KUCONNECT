"""Tiny pytest stand-in so Django-free tests can run in this sandbox."""
import contextlib, importlib, inspect, sys, traceback, types, pathlib

class _Raises:
    def __init__(self, exc): self.exc = exc; self.value = None
    def __enter__(self): return self
    def __exit__(self, t, v, tb):
        if t is None: raise AssertionError(f"DID NOT RAISE {self.exc}")
        if issubclass(t, self.exc): self.value = v; return True
        return False
pt = types.ModuleType("pytest")
class _Mark:
    def parametrize(self, names, values):
        def deco(f): f._params = (names, values); return f
        return deco
    def __getattr__(self, name): return lambda *a, **k: (lambda f: f)
pt.mark = _Mark(); pt.raises = lambda exc: _Raises(exc)
sys.modules["pytest"] = pt
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
passed = failed = skipped = 0
for path in sys.argv[1:]:
    mod = importlib.import_module(path.replace("\\", ".").replace("/", ".").removesuffix(".py"))
    for name, fn in inspect.getmembers(mod, inspect.isfunction):
        if not name.startswith("test_"): continue
        names, values = getattr(fn, "_params", (None, [None]))
        cases = values if names else [None]
        arg_names = [n.strip() for n in names.split(",")] if names else []
        sig = [p for p in inspect.signature(fn).parameters]
        if [s for s in sig if s not in arg_names]:
            skipped += 1; print("SKIP (needs fixtures):", name); continue
        for case in cases:
            try:
                if names:
                    args = case if len(arg_names) > 1 else (case,)
                    fn(*args)
                else: fn()
                passed += 1
            except Exception:
                failed += 1; print("FAIL", name, case if names else ""); traceback.print_exc(limit=3)
print(f"passed {passed}, failed {failed}, skipped {skipped}")
sys.exit(1 if failed else 0)
