from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.knowledge_base.models import FAQ, Category, KnowledgeArticle, KnowledgeSource, Status

NOTICE = "This is demo content for testing, not official Kampala University information."
NOTICE_SW = "Hili ni jibu la mfano kwa majaribio tu, si taarifa rasmi ya Chuo Kikuu cha Kampala."

# (category, question, answer, keywords, language)
FAQS = [
    ("Admissions", "How do I apply?",
     "Demo answer: the real application steps will come from the Admissions Office once they are verified and published.",
     "apply, application, admission", "en"),
    ("Admissions", "What are the admission requirements?",
     "Demo answer: the real requirements for each programme will be added by Admissions after verification.",
     "requirements, entry, documents", "en"),
    ("Fees", "How do I pay my tuition fees?",
     "Demo answer: the real payment procedure will be provided by the Finance office once verified.",
     "pay, payment, school fees, tuition", "en"),
    ("Campus", "Where is the admissions office?",
     "Demo answer: the real office location will be added after the university verifies it.",
     "office, location, where", "en"),
    ("Academics", "When does the semester begin?",
     "Demo answer: real semester dates come from the verified academic calendar, not from this demo.",
     "semester, dates, calendar, begin", "en"),
    ("Accommodation", "Does the university provide accommodation?",
     "Demo answer: accommodation information will be added once verified by the responsible office.",
     "hostel, accommodation, housing", "en"),
    ("ICT", "How do I reset my student portal password?",
     "Demo answer: the real reset procedure will come from ICT Support once verified.",
     "password, portal, reset, login", "en"),
    ("Library", "What time does the library open?",
     "Demo answer: real opening hours will be added by the Library after verification.",
     "library, hours, opening", "en"),
    ("Fees", "Ninalipaje ada ya masomo?",
     "Jibu la mfano (demo): utaratibu halisi wa malipo utatolewa na ofisi ya fedha baada ya kuthibitishwa.",
     "ada, malipo, kulipa", "sw"),
]

ARTICLES = [
    ("Student Affairs", "Student journey checklist",
     "Demo article. It shows how a longer guide appears in answers. The real checklist for new students "
     "will be written from verified university processes."),
    ("General", "Campus services overview",
     "Demo article. Real information about campus services will be added by the departments that run "
     "them, after it has been verified and published."),
]


class Command(BaseCommand):
    help = "Create clearly labelled DEMO knowledge for development. Refused in production."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete all demo records and exit.")

    def handle(self, *args, **options):
        if options["remove"]:
            faqs = FAQ.objects.filter(is_demo=True).delete()[0]
            articles = KnowledgeArticle.objects.filter(is_demo=True).delete()[0]
            KnowledgeSource.objects.filter(department="Demo", name="KU Connect demo data").delete()
            self.stdout.write(self.style.SUCCESS(f"Removed {faqs + articles} demo record(s)."))
            return
        if not settings.KNOWLEDGE_ALLOW_DEMO:
            raise CommandError(
                "Demo data can only be created when KNOWLEDGE_ALLOW_DEMO is enabled (development)."
            )
        today = timezone.localdate()
        created = 0
        with transaction.atomic():
            source, _ = KnowledgeSource.objects.get_or_create(
                name="KU Connect demo data", department="Demo",
                defaults={"reference": "Sample content for development"},
            )
            live = dict(status=Status.PUBLISHED, verified_date=today, review_date=today + timedelta(days=365),
                        published_at=timezone.now(), is_demo=True, source=source)
            for category_name, question, answer, keywords, language in FAQS:
                category, _ = Category.objects.get_or_create(name=category_name)
                notice = NOTICE_SW if language == "sw" else NOTICE
                faq = FAQ(question=f"DEMO: {question}", answer=f"{answer} {notice}", keywords=keywords,
                          category=category, language=language, **live)
                faq.prepare()
                if not FAQ.objects.filter(language=language, question_normalized=faq.question_normalized).exists():
                    faq.save()
                    created += 1
            for category_name, title, content in ARTICLES:
                category, _ = Category.objects.get_or_create(name=category_name)
                article = KnowledgeArticle(title=f"DEMO: {title}", content=f"{content} {NOTICE}",
                                           summary="Demo article.", category=category, language="en", **live)
                article.prepare()
                if not KnowledgeArticle.objects.filter(title=article.title, language="en").exists():
                    article.save()
                    created += 1
        self.stdout.write(self.style.SUCCESS(f"{created} demo record(s) created."))
        self.stdout.write("All demo records are flagged is_demo and hidden when KNOWLEDGE_ALLOW_DEMO is off.")
