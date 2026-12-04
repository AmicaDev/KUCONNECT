from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.knowledge_base.models import FAQ, KnowledgeArticle, KnowledgeSource
from apps.knowledge_base.retrieval import search_public

pytestmark = pytest.mark.django_db


def seed():
    out = StringIO()
    call_command("seed_demo_knowledge", stdout=out)
    return out.getvalue()


def test_demo_records_are_clearly_labelled_and_public_in_development():
    seed()
    assert FAQ.objects.count() == 9 and KnowledgeArticle.objects.count() == 2
    for record in [*FAQ.objects.all(), *KnowledgeArticle.objects.all()]:
        assert record.is_demo
        assert record.display_title.startswith("DEMO:")
        body = getattr(record, "answer", None) or record.content
        assert "demo" in body.lower()
    assert FAQ.objects.public().count() == 9
    source = KnowledgeSource.objects.get(name="KU Connect demo data")
    assert source.department == "Demo"


def test_demo_content_answers_a_natural_question_in_development():
    seed()
    hit = search_public("how do I pay my fees")[0]
    assert hit.record.question.startswith("DEMO:")


def test_seeding_twice_creates_nothing_new():
    seed()
    assert "0 demo record(s) created" in seed()
    assert FAQ.objects.count() == 9


def test_demo_data_is_refused_when_demo_content_is_not_allowed(settings):
    settings.KNOWLEDGE_ALLOW_DEMO = False
    with pytest.raises(CommandError):
        seed()
    assert FAQ.objects.count() == 0


def test_demo_records_are_hidden_from_the_public_when_not_allowed(settings):
    seed()
    settings.KNOWLEDGE_ALLOW_DEMO = False
    assert not FAQ.objects.public().exists()
    assert search_public("pay fees") == []


def test_remove_deletes_only_demo_records(make_faq):
    real = make_faq()
    seed()
    call_command("seed_demo_knowledge", remove=True, stdout=StringIO())
    assert list(FAQ.objects.all()) == [real] and KnowledgeArticle.objects.count() == 0
    assert not KnowledgeSource.objects.filter(name="KU Connect demo data").exists()
