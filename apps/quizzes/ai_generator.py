import json
import re
from django.db import transaction
from django.utils import timezone

from apps.chatbot.models import AISettings
from apps.chatbot.orchestrator import get_provider
from apps.chatbot.providers import FallbackProvider, ProviderError

from .models import CourseUnit, Quiz, QuizQuestion


def _extract_json_array(raw_text):
    if not raw_text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", raw_text, flags=re.IGNORECASE).replace("```", "").strip()
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None


def _normalize_questions(items):
    valid = []
    if not isinstance(items, list):
        return valid
    for item in items:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question_text") or item.get("question") or "").strip()
        raw_opts = item.get("options") or []
        if not isinstance(raw_opts, list):
            continue
        options = [str(o).strip() for o in raw_opts if str(o).strip()][:4]
        if not q_text or len(options) < 4:
            continue
        try:
            correct_idx = int(item.get("correct_index", 0))
        except (TypeError, ValueError):
            correct_idx = 0
        if correct_idx < 0 or correct_idx >= len(options):
            correct_idx = 0
        explanation = str(item.get("explanation") or "").strip()
        if not explanation:
            explanation = (
                f"The correct answer is '{options[correct_idx]}' because it directly applies the core principle for this unit."
            )
        valid.append(
            {
                "question_text": q_text,
                "options": options,
                "correct_index": correct_idx,
                "explanation": explanation,
            }
        )
        if len(valid) == 5:
            break
    return valid


def _fallback_unit_questions(course_unit, target_date):
    code = course_unit.code
    name = course_unit.name
    course_name = course_unit.course.name
    dept_name = course_unit.course.department.name
    lower_name = f"{code} {name} {course_unit.description}".lower()

    if any(k in lower_name for k in ("python", "vb", "program", "java", "code", "algorithm")):
        bank = [
            {
                "question_text": f"[{code}] Which practice keeps problem-solving code in {name} easiest to test and debug?",
                "options": [
                    "Breaking logic into small, single-purpose functions",
                    "Putting all statements in one long global block",
                    "Repeating identical calculations across five loops",
                    "Using unnamed numeric constants everywhere",
                ],
                "correct_index": 0,
                "explanation": f"Modular functions isolate inputs and outputs in {name}, making unit testing and tracing bugs straightforward.",
            },
            {
                "question_text": f"[{code}] Before writing a loop in {name}, what must you verify to prevent infinite execution?",
                "options": [
                    "That the termination condition eventually becomes false",
                    "That every variable uses floating-point arithmetic",
                    "That the file has fewer than 50 lines",
                    "That comments are omitted inside the loop",
                ],
                "correct_index": 0,
                "explanation": "A loop requires progress toward a base/termination condition on every iteration so execution completes cleanly.",
            },
            {
                "question_text": f"[{code}] When selecting a data structure in {name}, which gives O(1) average lookup by key?",
                "options": [
                    "Dictionary / Hash Map",
                    "Unsorted Linked List",
                    "Sequential Array Scan",
                    "Plain Text File",
                ],
                "correct_index": 0,
                "explanation": "Hash maps / dictionaries compute an index from the key hash, yielding constant O(1) average lookup time.",
            },
            {
                "question_text": f"[{code}] In {course_name}, what does validating user input before processing prevent?",
                "options": [
                    "Runtime crashes, wrong calculations, and injection flaws",
                    "Compiling the source code cleanly",
                    "Reducing memory bandwidth usage",
                    "Saving records to secondary storage",
                ],
                "correct_index": 0,
                "explanation": "Input validation rejects unexpected types, empty strings, or out-of-range values before business logic runs.",
            },
            {
                "question_text": f"[{code}] Why do {dept_name} students trace sample test cases by hand for {name}?",
                "options": [
                    "To verify edge cases like empty input, zero, and boundary values",
                    "To slow down program compilation",
                    "To bypass syntax checking",
                    "To remove all error handling",
                ],
                "correct_index": 0,
                "explanation": "Dry-running boundary and empty inputs catches off-by-one bugs early.",
            },
        ]
    elif any(k in lower_name for k in ("database", "sql", "data", "db")):
        bank = [
            {
                "question_text": f"[{code}] In {name}, what is the primary role of a Primary Key in a relational table?",
                "options": [
                    "Uniquely identify every row and prevent NULL duplicates",
                    "Store large binary images inside SQL views",
                    "Sort query outputs alphabetically without an ORDER BY",
                    "Disable foreign key constraints",
                ],
                "correct_index": 0,
                "explanation": "A primary key enforces entity integrity: each row has a unique, non-null identifier.",
            },
            {
                "question_text": f"[{code}] Which SQL clause filters grouped aggregate rows (such as COUNT(*) > 3) in {name}?",
                "options": [
                    "HAVING",
                    "WHERE",
                    "INSERT",
                    "ORDER BY",
                ],
                "correct_index": 0,
                "explanation": "WHERE filters individual rows before grouping, whereas HAVING filters groups produced by GROUP BY.",
            },
            {
                "question_text": f"[{code}] What problem does Third Normal Form (3NF) solve in {course_name} database design?",
                "options": [
                    "Eliminates transitive dependencies and update anomalies",
                    "Removes all indexes from a table",
                    "Encrypts table rows automatically",
                    "Converts SQL tables into HTML forms",
                ],
                "correct_index": 0,
                "explanation": "3NF ensures non-key columns depend strictly on the primary key ('the key, the whole key, and nothing but the key').",
            },
            {
                "question_text": f"[{code}] When querying two related tables on a Foreign Key in {name}, which join returns matching pairs only?",
                "options": [
                    "INNER JOIN",
                    "CROSS JOIN",
                    "DROP JOIN",
                    "UNION ALL",
                ],
                "correct_index": 0,
                "explanation": "INNER JOIN returns only rows where the join predicate matches across both tables.",
            },
            {
                "question_text": f"[{code}] Why are database indexes created on frequently filtered columns in {name}?",
                "options": [
                    "To speed up SELECT lookups without scanning every row",
                    "To shrink all text columns to 1 character",
                    "To replace database backups",
                    "To bypass user authentication",
                ],
                "correct_index": 0,
                "explanation": "Indexes maintain fast B-tree (or hash) structures so lookups jump straight to matching rows.",
            },
        ]
    elif any(k in lower_name for k in ("web", "html", "css", "js", "react", "network", "security")):
        bank = [
            {
                "question_text": f"[{code}] In {name}, why should sensitive user passwords NEVER be stored or returned in plain text?",
                "options": [
                    "Password hashing (e.g. Argon2/PBKDF2) protects credentials even if storage is exposed",
                    "Plain text passwords run too slowly in CSS",
                    "Browsers only support 4-digit PINs",
                    "HTTP GET automatically hashes every URL",
                ],
                "correct_index": 0,
                "explanation": "One-way salted password hashing ensures plaintext passwords cannot be reconstructed from database dumps or logs.",
            },
            {
                "question_text": f"[{code}] Which HTTP status code indicates a resource was successfully created by a POST API call in {name}?",
                "options": [
                    "201 Created",
                    "404 Not Found",
                    "401 Unauthorized",
                    "500 Internal Server Error",
                ],
                "correct_index": 0,
                "explanation": "HTTP 201 indicates the request succeeded and created one or more new server resources.",
            },
            {
                "question_text": f"[{code}] In {course_name} client-server apps, why do we validate permissions on the backend server as well as the UI?",
                "options": [
                    "Client JavaScript can be bypassed, so server enforcement is mandatory",
                    "CSS hides buttons permanently from network requests",
                    "Databases ignore all HTTP headers",
                    "React automatically blocks unauthorized API calls",
                ],
                "correct_index": 0,
                "explanation": "Security checks belong on the server because attackers can call API endpoints directly outside the browser UI.",
            },
            {
                "question_text": f"[{code}] Which practice prevents Cross-Site Scripting (XSS) when rendering user messages in {name}?",
                "options": [
                    "Escaping untrusted HTML or rendering via safe text nodes",
                    "Passing raw input directly into eval()",
                    "Storing tokens in global window alerts",
                    "Disabling HTTPS on localhost",
                ],
                "correct_index": 0,
                "explanation": "Escaping text ensures browser parsers treat message characters as text rather than executable scripts.",
            },
            {
                "question_text": f"[{code}] Why is responsive layout design emphasized in {name} for {dept_name}?",
                "options": [
                    "To keep content readable across phones, tablets, and desktops",
                    "To prevent images from loading",
                    "To force horizontal scrolling",
                    "To remove accessibility contrast",
                ],
                "correct_index": 0,
                "explanation": "Responsive layouts ensure students on phones or laptops can read quizzes and chat cleanly without clipped controls.",
            },
        ]
    else:
        bank = [
            {
                "question_text": f"[{code}] What is the primary learning outcome of applying core concepts in {name} ({target_date.isoformat()})?",
                "options": [
                    f"Solving structured academic and real-world problems in {course_name}",
                    "Memorizing unrelated file names without understanding logic",
                    "Skipping requirements analysis completely",
                    "Avoiding peer review and documentation",
                ],
                "correct_index": 0,
                "explanation": f"{name} builds applied problem-solving foundations essential to {course_name} in {dept_name}.",
            },
            {
                "question_text": f"[{code}] When preparing for continuous assessments in {name}, which strategy yields the strongest retention?",
                "options": [
                    "Daily active recall practice and reviewing mistakes immediately",
                    "Reading notes passively once right before the exam",
                    "Ignoring feedback on incorrect answers",
                    "Skipping foundational definitions",
                ],
                "correct_index": 0,
                "explanation": "Active recall paired with immediate explanation of mistakes strengthens long-term conceptual mastery.",
            },
            {
                "question_text": f"[{code}] In {dept_name}, why is documenting assumptions before solving a {name} case study important?",
                "options": [
                    "It clarifies scope, constraints, and evaluation criteria",
                    "It increases ambiguity for teammates",
                    "It prevents grading consistency",
                    "It removes the need for evidence",
                ],
                "correct_index": 0,
                "explanation": "Explicit assumptions keep solutions focused, verifiable, and aligned with course rubrics.",
            },
            {
                "question_text": f"[{code}] How does {name} connect to higher-level modules in {course_name}?",
                "options": [
                    "By establishing terminology, workflows, and analytical frameworks",
                    "It has zero connection to any other unit",
                    "It only applies outside academic study",
                    "It replaces all practical coursework",
                ],
                "correct_index": 0,
                "explanation": f"Foundational mastery of {code} supports advanced projects and capstone work in {course_name}.",
            },
            {
                "question_text": f"[{code}] When a team collaborates on a {name} assignment, what keeps everyone aligned?",
                "options": [
                    "Clear division of responsibilities, milestones, and review checkpoints",
                    "Working silently without sharing progress",
                    "Submitting conflicting versions without testing",
                    "Skipping group communication",
                ],
                "correct_index": 0,
                "explanation": "Clear milestones and peer verification ensure consistent, high-quality group deliverables.",
            },
        ]
    return bank


def generate_daily_quiz_for_unit(course_unit, target_date=None, campus="Kampala University"):
    target_date = target_date or timezone.localdate()
    existing = (
        Quiz.objects.filter(
            course_unit=course_unit,
            quiz_date=target_date,
            is_ai_generated=True,
            is_active=True,
        )
        .prefetch_related("questions")
        .first()
    )
    if existing and existing.questions.count() >= 5:
        return existing, False

    dept_name = course_unit.course.department.name
    course_name = course_unit.course.name
    questions = None

    try:
        ai_settings = AISettings.load()
        provider = get_provider(ai_settings)
        if not isinstance(provider, FallbackProvider):
            prompt = (
                f"Generate exactly 5 university-level multiple-choice quiz questions for today ({target_date.isoformat()}).\n"
                f"Department: {dept_name}\n"
                f"Course: {course_unit.course.code} - {course_name}\n"
                f"Course Unit: {course_unit.code} - {course_unit.name}\n"
                f"Unit Context: {course_unit.description or course_unit.name}\n\n"
                "Return ONLY a valid JSON array of 5 objects with keys:\n"
                '  "question_text" (string),\n'
                '  "options" (array of 4 concise strings),\n'
                '  "correct_index" (integer 0-3),\n'
                '  "explanation" (1-2 clear sentences explaining WHY the correct answer is right and why wrong options fail).\n'
                "Keep solutions practical, accurate, and student-friendly."
            )
            resp = provider.generate_response(
                messages=[{"role": "user", "content": prompt}],
                context={
                    "system_prompt": (
                        "You are KUCONNECT AI Quiz Author for Kampala University. "
                        "Always output strictly valid JSON matching the requested schema."
                    ),
                    "sources": [],
                    "language": "en",
                    "temperature": 0.35,
                    "max_tokens": 1100,
                },
            )
            parsed = _extract_json_array(getattr(resp, "text", ""))
            normalized = _normalize_questions(parsed)
            if len(normalized) == 5:
                questions = normalized
    except (ProviderError, Exception):
        questions = None

    if not questions or len(questions) < 5:
        questions = _fallback_unit_questions(course_unit, target_date)

    campus_value = (campus or "Kampala University")[:60]
    title = f"Daily AI Quiz: {course_unit.code} - {course_unit.name} ({target_date.isoformat()})"[:180]
    with transaction.atomic():
        if existing:
            existing.questions.all().delete()
            quiz = existing
            quiz.title = title
            quiz.department = dept_name[:120]
            quiz.course = course_unit.course
            quiz.campus = campus_value
            quiz.save()
        else:
            quiz = Quiz.objects.create(
                title=title,
                course_code=course_unit.code[:32],
                department=dept_name[:120],
                course=course_unit.course,
                course_unit=course_unit,
                campus=campus_value,
                difficulty="INTERMEDIATE",
                description=(
                    f"AI-generated daily 5-question practice for {dept_name} • "
                    f"{course_unit.course.code} ({course_name}) • {course_unit.code} ({course_unit.name})."
                ),
                time_limit_minutes=15,
                is_ai_generated=True,
                quiz_date=target_date,
                is_active=True,
            )
        for idx, item in enumerate(questions[:5], start=1):
            QuizQuestion.objects.create(
                quiz=quiz,
                order=idx,
                question_text=item["question_text"],
                options=item["options"],
                correct_index=item["correct_index"],
                explanation=item["explanation"],
            )
    return quiz, True


def generate_daily_quizzes_all(target_date=None, campus="Kampala University", department_id=None, course_id=None):
    target_date = target_date or timezone.localdate()
    units = CourseUnit.objects.select_related("course", "course__department").filter(
        is_active=True,
        course__is_active=True,
        course__department__is_active=True,
    )
    if department_id:
        units = units.filter(course__department_id=department_id)
    if course_id:
        units = units.filter(course_id=course_id)

    created_count = 0
    existing_count = 0
    quizzes = []
    for unit in units:
        quiz, created = generate_daily_quiz_for_unit(unit, target_date=target_date, campus=campus)
        quizzes.append(quiz)
        if created:
            created_count += 1
        else:
            existing_count += 1
    return {
        "date": target_date.isoformat(),
        "total_units": len(quizzes),
        "created": created_count,
        "existing": existing_count,
        "quizzes": quizzes,
    }


def build_failure_explanation(question, chosen_index):
    options = question.options or []
    correct_idx = question.correct_index if 0 <= question.correct_index < len(options) else 0
    correct_text = options[correct_idx] if options else ""
    if isinstance(chosen_index, int) and 0 <= chosen_index < len(options):
        chosen_text = options[chosen_index]
    else:
        chosen_text = "No option selected"

    base_exp = (question.explanation or "").strip()
    if not base_exp:
        base_exp = (
            f"The correct answer is '{correct_text}'. Review the core rule tested in this question "
            f"instead of '{chosen_text}'."
        )
    else:
        base_exp = (
            f"Correct Answer: {correct_text}. Your choice was '{chosen_text}'. {base_exp}"
        )
    return {
        "chosen_answer": chosen_text,
        "correct_answer": correct_text,
        "explanation": base_exp,
    }
