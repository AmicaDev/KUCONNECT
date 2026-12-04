import pytest

from apps.core.privacy import redact_personal, redact_secrets


@pytest.mark.parametrize("text,gone", [
    ("my password is hunter2 please help", "hunter2"),
    ("Password: Abc12345!", "Abc12345"),
    ("the pin 4821 for my card", "4821"),
    ("use token=abcdef123456 now", "abcdef123456"),
    ("key sk-abcdefghijklmnopqrstuvwx leaked", "sk-abcdefghijklmnopqrstuvwx"),
    ("OTP is 998877", "998877"),
])
def test_secrets_are_removed(text, gone):
    cleaned = redact_secrets(text)
    assert gone not in cleaned and "[removed]" in cleaned


def test_ordinary_questions_are_not_changed_by_secret_redaction():
    text = "How do I reset the portal password and what is the deadline?"
    assert "How do I reset the portal" in redact_secrets(text)


@pytest.mark.parametrize("text,gone", [
    ("email me at amina.n@example.com about fees", "amina.n@example.com"),
    ("call +256 700 123456 today", "700 123456"),
    ("call 0700123456 today", "0700123456"),
    ("my student number is 2019/BIT/0456 and I owe fees", "2019/BIT/0456"),
    ("reference 123456789 not found", "123456789"),
])
def test_personal_identifiers_are_removed(text, gone):
    assert gone not in redact_personal(text)


def test_meaning_survives_redaction():
    cleaned = redact_personal("Why is my fee balance wrong? my number is 2019/BIT/0456")
    assert cleaned.startswith("Why is my fee balance wrong?") and "[id]" in cleaned


def test_short_numbers_and_normal_words_are_kept():
    text = "Is semester 2 for year 3 starting in 2026?"
    assert redact_personal(text) == text
