from django.core.management.base import BaseCommand
from django.db import transaction

from apps.quizzes.models import Course, CourseUnit, Department, Quiz, QuizQuestion

CS_QUIZZES = [
    {
        "course_code": "CSC1101",
        "title": "Data Structures & Algorithms",
        "campus": "Ggaba",
        "difficulty": "INTERMEDIATE",
        "time_limit_minutes": 15,
        "description": "Core algorithm complexity, trees, stacks, queues, and sorting analysis for Computer Science students.",
        "questions": [
            {
                "question_text": "What is the worst-case time complexity of binary search on a sorted array of n elements?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
                "correct_index": 1,
                "explanation": "Binary search halves the search space on every comparison, yielding O(log n) worst-case time.",
            },
            {
                "question_text": "Which data structure follows the Last-In, First-Out (LIFO) principle?",
                "options": ["Queue", "Linked List", "Stack", "Hash Table"],
                "correct_index": 2,
                "explanation": "A Stack pushes and pops elements from the top, enforcing LIFO order.",
            },
            {
                "question_text": "Which traversal of a Binary Search Tree (BST) yields nodes in non-decreasing sorted order?",
                "options": ["Pre-order", "In-order", "Post-order", "Level-order"],
                "correct_index": 1,
                "explanation": "In-order traversal visits Left -> Root -> Right, producing sorted keys in a BST.",
            },
            {
                "question_text": "What is the average-case lookup time complexity in a well-sized hash table?",
                "options": ["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                "correct_index": 0,
                "explanation": "With a good hash function and low load factor, hash table lookups take O(1) expected time.",
            },
        ],
    },
    {
        "course_code": "CSC1202",
        "title": "Python & Web Systems Engineering",
        "campus": "Luwero",
        "difficulty": "BEGINNER",
        "time_limit_minutes": 12,
        "description": "Python fundamentals, REST API HTTP semantics, and Django backend engineering concepts.",
        "questions": [
            {
                "question_text": "Which HTTP status code indicates a resource was successfully created by a POST request?",
                "options": ["200 OK", "201 Created", "204 No Content", "301 Moved Permanently"],
                "correct_index": 1,
                "explanation": "201 Created indicates that the request succeeded and led to the creation of a new resource.",
            },
            {
                "question_text": "In Python, which built-in data type is immutable?",
                "options": ["list", "dict", "set", "tuple"],
                "correct_index": 3,
                "explanation": "Tuples cannot be modified in place after creation, unlike lists, dicts, and sets.",
            },
            {
                "question_text": "In Django REST Framework, which method handles partial updates to an existing resource?",
                "options": ["GET", "POST", "PATCH", "DELETE"],
                "correct_index": 2,
                "explanation": "PATCH applies partial modifications to a resource, whereas PUT replaces it.",
            },
            {
                "question_text": "Which SQL/ORM operation prevents N+1 queries when fetching ForeignKey relations in Django?",
                "options": ["select_related()", "values_list()", "order_by()", "distinct()"],
                "correct_index": 0,
                "explanation": "select_related() performs a SQL JOIN to fetch related single-valued objects in one query.",
            },
        ],
    },
    {
        "course_code": "CSC2104",
        "title": "Database Systems & PostgreSQL",
        "campus": "Jinja",
        "difficulty": "INTERMEDIATE",
        "time_limit_minutes": 15,
        "description": "Relational normalization, ACID transactions, indexing, and SQL query optimization.",
        "questions": [
            {
                "question_text": "What does the 'I' in ACID database properties stand for?",
                "options": ["Integrity", "Isolation", "Indexing", "Inheritance"],
                "correct_index": 1,
                "explanation": "ACID stands for Atomicity, Consistency, Isolation, and Durability.",
            },
            {
                "question_text": "Which PostgreSQL index type is specifically optimized for full-text search and JSONB queries?",
                "options": ["B-Tree", "GIN", "BRIN", "Hash"],
                "correct_index": 1,
                "explanation": "Generalized Inverted Index (GIN) efficiently indexes composite values like tsvector and jsonb.",
            },
            {
                "question_text": "A table is in Third Normal Form (3NF) if it is in 2NF and has no:",
                "options": ["Primary keys", "Transitive dependencies", "Foreign keys", "Nullable columns"],
                "correct_index": 1,
                "explanation": "3NF eliminates transitive dependencies of non-key attributes on candidate keys.",
            },
        ],
    },
    {
        "course_code": "CSC2201",
        "title": "Computer Networks & Cybersecurity",
        "campus": "Masaka",
        "difficulty": "INTERMEDIATE",
        "time_limit_minutes": 15,
        "description": "OSI model, TCP/IP, TLS encryption, and web application security (CSRF, XSS, Auth).",
        "questions": [
            {
                "question_text": "Which OSI layer is responsible for logical addressing (IP) and packet routing?",
                "options": ["Data Link Layer", "Network Layer", "Transport Layer", "Session Layer"],
                "correct_index": 1,
                "explanation": "The Network Layer (Layer 3) handles IP addressing and routing across networks.",
            },
            {
                "question_text": "Which defense specifically protects session-authenticated endpoints against Cross-Site Request Forgery?",
                "options": ["Gzip compression", "CSRF token validation", "Base64 encoding", "DNS prefetching"],
                "correct_index": 1,
                "explanation": "Validating an unpredictable CSRF token on state-changing requests blocks forged cross-site submissions.",
            },
            {
                "question_text": "Which port is the standard default for HTTPS traffic?",
                "options": ["22", "80", "443", "5432"],
                "correct_index": 2,
                "explanation": "HTTPS uses TLS over TCP port 443 by default.",
            },
        ],
    },
    {
        "course_code": "CSC3103",
        "title": "Operating Systems & Concurrency",
        "campus": "Mutundwe",
        "difficulty": "ADVANCED",
        "time_limit_minutes": 15,
        "description": "Process scheduling, deadlocks, virtual memory paging, and synchronization primitives.",
        "questions": [
            {
                "question_text": "Which condition is NOT one of the four Coffman conditions required for a deadlock?",
                "options": ["Mutual exclusion", "Hold and wait", "Preemption allowed", "Circular wait"],
                "correct_index": 2,
                "explanation": "Deadlock requires NO preemption (resources cannot be forcibly taken away).",
            },
            {
                "question_text": "Which CPU scheduling algorithm minimizes average waiting time for a known set of burst times?",
                "options": ["First-Come First-Served", "Shortest Job First (SJF)", "Round Robin", "FIFO"],
                "correct_index": 1,
                "explanation": "Shortest Job First (SJF) is provably optimal for minimizing average waiting time.",
            },
            {
                "question_text": "What hardware component translates virtual memory addresses to physical RAM addresses?",
                "options": ["ALU", "MMU (Memory Management Unit)", "DMA Controller", "BIOS"],
                "correct_index": 1,
                "explanation": "The Memory Management Unit (MMU), assisted by the TLB, handles virtual-to-physical translation.",
            },
        ],
    },
]


class Command(BaseCommand):
    help = "Seed Computer Science Department quizzes across Kampala University campuses."

    def handle(self, *args, **options):
        created_quizzes = 0
        with transaction.atomic():
            cs_dept, _ = Department.objects.get_or_create(
                name="Computer Science and Information Technology",
                university="Kampala University",
                defaults={
                    "faculty": "School of Computer Science & IT",
                    "description": "Computer Science, Information Technology, Software Engineering, and AI studies.",
                    "is_active": True,
                },
            )
            default_courses = [
                (
                    "BCS",
                    "Bachelor of Science in Computer Science",
                    [
                        ("CS101", "Python Programming Fundamentals", 1, 1),
                        ("CS201", "Data Structures & Algorithms", 2, 1),
                        ("CS204", "Database Management Systems", 2, 2),
                        ("CS205", "Java & Object-Oriented Programming", 2, 2),
                        ("CS301", "Web Application Development", 3, 1),
                    ],
                ),
                (
                    "BIT",
                    "Bachelor of Science in Information Technology",
                    [
                        ("IT101", "Visual Basic .NET & Desktop Logic", 1, 1),
                        ("IT202", "Computer Networks & Cyber Security", 2, 1),
                    ],
                ),
            ]
            unit_lookup = {}
            for c_code, c_name, units in default_courses:
                course, _ = Course.objects.get_or_create(
                    department=cs_dept,
                    code=c_code,
                    defaults={"name": c_name, "level": "Undergraduate", "is_active": True},
                )
                for u_code, u_name, yr, sem in units:
                    unit, _ = CourseUnit.objects.get_or_create(
                        course=course,
                        code=u_code,
                        defaults={
                            "name": u_name,
                            "year_of_study": yr,
                            "semester": sem,
                            "is_active": True,
                        },
                    )
                    unit_lookup[u_code] = (course, unit)

            for qdata in CS_QUIZZES:
                linked = unit_lookup.get(qdata["course_code"])
                quiz, created = Quiz.objects.get_or_create(
                    course_code=qdata["course_code"],
                    campus=qdata["campus"],
                    defaults={
                        "title": qdata["title"],
                        "department": "Computer Science and Information Technology",
                        "course": linked[0] if linked else None,
                        "course_unit": linked[1] if linked else None,
                        "difficulty": qdata["difficulty"],
                        "time_limit_minutes": qdata["time_limit_minutes"],
                        "description": qdata["description"],
                        "is_active": True,
                    },
                )
                if created:
                    created_quizzes += 1
                    for idx, item in enumerate(qdata["questions"], start=1):
                        QuizQuestion.objects.create(
                            quiz=quiz,
                            order=idx,
                            question_text=item["question_text"],
                            options=item["options"],
                            correct_index=item["correct_index"],
                            explanation=item["explanation"],
                        )
        self.stdout.write(self.style.SUCCESS(f"Seeded {created_quizzes} Computer Science quizzes."))
