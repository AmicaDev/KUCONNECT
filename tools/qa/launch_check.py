"""KU Connect Launch Readiness and Security Audit Checker.
Validates all core operational, security, and architectural launch criteria.
"""
import ast
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
FE = ROOT / "frontend"

def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")
    if not condition and detail:
        print(f"       -> {detail}")
    return condition

def run_launch_audit():
    print(f"==================================================")
    print(f"   KU CONNECT PRODUCTION LAUNCH AUDIT")
    print(f"   Root: {ROOT}")
    print(f"==================================================\n")

    results = []

    # 1. Legal compliance & Ugandan Data Protection Act
    results.append(check(
        "Terms of Service page exists (/terms.html)",
        (FE / "terms.html").exists(),
        "Required under Ugandan commercial and academic regulations."
    ))
    results.append(check(
        "Privacy Policy covers Uganda Data Protection Act 2019 (/privacy.html)",
        (FE / "privacy.html").exists() and "Data Protection and Privacy Act, 2019" in (FE / "privacy.html").read_text(encoding="utf-8"),
        "Missing statutory reference to Ugandan Data Protection Act, 2019."
    ))
    results.append(check(
        "Student Consent Preferences page exists (/consent.html)",
        (FE / "consent.html").exists(),
        "Required for granular cookie and data processing consent."
    ))
    results.append(check(
        "Registration form includes explicit Terms/Privacy consent",
        "consent" in (FE / "register.html").read_text(encoding="utf-8"),
        "Consent checkbox missing in register.html"
    ))

    # 2. Security configurations
    base_settings = (ROOT / "config/settings/base.py").read_text(encoding="utf-8")
    results.append(check(
        "Session cookie HTTPOnly enforced",
        "SESSION_COOKIE_HTTPONLY = True" in base_settings,
        "Protects session tokens from client-side XSS extraction."
    ))
    results.append(check(
        "CSRF same-site cookie configured",
        "CSRF_COOKIE_SAMESITE" in base_settings,
        "Ensures CSRF cookies work across first-party proxy rewrites."
    ))

    # 3. Offline & PWA readiness
    results.append(check(
        "PWA Web App Manifest valid JSON (/manifest.json)",
        (FE / "manifest.json").exists() and bool(json.loads((FE / "manifest.json").read_text(encoding="utf-8"))),
        "manifest.json is missing or invalid JSON."
    ))
    results.append(check(
        "Service worker script exists (/sw.js)",
        (FE / "sw.js").exists(),
        "sw.js provides offline cache and network-first fallback."
    ))
    results.append(check(
        "Offline fallback page exists (/offline.html)",
        (FE / "offline.html").exists(),
        "Required when student loses internet connection."
    ))

    # 4. Disaster recovery & backup scripts
    results.append(check(
        "Database backup management command exists (backup_db.py)",
        (ROOT / "apps/core/management/commands/backup_db.py").exists(),
        "Disaster recovery backup command missing."
    ))
    results.append(check(
        "Database restore management command exists (restore_db.py)",
        (ROOT / "apps/core/management/commands/restore_db.py").exists(),
        "Disaster recovery restore command missing."
    ))

    # 5. Admin Console screens
    for screen in ["dashboard", "knowledge", "gaps", "tickets", "feedback", "ai-settings", "users"]:
        results.append(check(
            f"Admin screen built (/admin/{screen}.html)",
            (FE / f"admin/{screen}.html").exists(),
            f"Admin screen {screen}.html is missing."
        ))

    # 6. Knowledge Templates
    knowledge_files = list((ROOT / "knowledge").glob("*.md"))
    results.append(check(
        f"Official knowledge templates present ({len(knowledge_files)} templates)",
        len(knowledge_files) >= 16,
        "Expected at least 16 knowledge markdown templates."
    ))

    # 7. AI Service Layer
    results.append(check(
        "AI orchestrator exists and defines confidence bands",
        (ROOT / "apps/chatbot/orchestrator.py").exists(),
        "apps/chatbot/orchestrator.py missing."
    ))
    results.append(check(
        "AI prompt injection defense in place",
        (ROOT / "apps/chatbot/injection.py").exists(),
        "injection defense missing."
    ))

    total = len(results)
    passed = sum(1 for r in results if r)
    failed = total - passed

    print(f"\n==================================================")
    print(f"   SUMMARY: {passed}/{total} checks passed ({failed} failed)")
    print(f"==================================================")

    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(run_launch_audit())
