import pytest

from apps.chatbot.language import detect_language


@pytest.mark.parametrize("text", [
    "Ada ya masomo ni kiasi gani?", "Habari, naweza kulipa wapi?", "Ninawezaje kuomba kozi ya shahada?",
    "Habari", "Ada?", "Maktaba inafunguliwa lini?",
])
def test_swahili_is_detected(text):
    assert detect_language(text) == "sw"


@pytest.mark.parametrize("text", [
    "How do I pay my tuition fees?", "Where is the admissions office?", "hello", "", "???",
    "What are the requirements for Computer Science?", "Can I apply for the diploma in ICT?",
])
def test_english_and_unclear_text_default_to_english(text):
    assert detect_language(text) == "en"
