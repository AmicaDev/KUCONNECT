from io import StringIO
from django.core.management import call_command
from django.test import TestCase
from apps.knowledge_base.models import Category, FAQ, KnowledgeArticle, KnowledgeSource, Status
from apps.knowledge_base.retrieval import search_public


class OfficialKnowledgeTestCase(TestCase):
    def test_seed_official_ku_knowledge_creates_published_records(self):
        out = StringIO()
        call_command("seed_official_ku_knowledge", stdout=out)
        self.assertIn("Successfully seeded official Kampala University knowledge", out.getvalue())

        # Sources check
        sources = KnowledgeSource.objects.filter(name__icontains="Kampala University")
        self.assertGreaterEqual(sources.count(), 4)

        # Articles check
        articles = KnowledgeArticle.objects.filter(is_demo=False, status=Status.PUBLISHED)
        self.assertGreaterEqual(articles.count(), 5)
        fee_art = articles.filter(slug="kampala-university-undergraduate-diploma-fees-structure").first()
        self.assertIsNotNone(fee_art)
        self.assertIn("Computer Science", fee_art.content)

        # FAQs check
        faqs = FAQ.objects.filter(is_demo=False, status=Status.PUBLISHED)
        self.assertGreaterEqual(faqs.count(), 10)

        # Idempotency check: running twice should not fail or create duplicate slugs/questions
        call_command("seed_official_ku_knowledge", stdout=StringIO())
        self.assertEqual(
            KnowledgeArticle.objects.filter(is_demo=False, status=Status.PUBLISHED).count(),
            articles.count(),
        )

    def test_official_knowledge_retrieval(self):
        call_command("seed_official_ku_knowledge", stdout=StringIO())

        # 1. Computer Science tuition query
        cs_hits = search_public("Computer Science tuition fee", language="en")
        self.assertGreater(len(cs_hits), 0)
        self.assertTrue(
            any("Computer Science" in getattr(h.record, "question", "") or "Computer Science" in getattr(h.record, "title", "") for h in cs_hits)
        )

        # 2. Bank accounts query
        bank_hits = search_public("official bank account DFCU", language="en")
        self.assertGreater(len(bank_hits), 0)
        self.assertTrue(
            any("bank" in getattr(h.record, "title", "").lower() or "bank" in getattr(h.record, "question", "").lower() for h in bank_hits)
        )

        # 3. Nursing requirements query
        nursing_hits = search_public("Nursing and Midwifery admission requirements", language="en")
        self.assertGreater(len(nursing_hits), 0)
        self.assertTrue(
            any("nursing" in getattr(h.record, "title", "").lower() or "nursing" in getattr(h.record, "question", "").lower() for h in nursing_hits)
        )
