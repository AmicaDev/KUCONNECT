import pytest

from apps.chatbot.grounding import band_for, check_answer, significant_terms, stem, support_score


def weighted(text, weight=1.0):
    return [(t, weight) for t in significant_terms(text)]


def test_significant_terms_drop_question_words_and_filler():
    assert significant_terms("I want to pay my fees, please") == ["pay", "fees"]
    assert significant_terms("How much does it cost?") == ["cost"]
    assert significant_terms("???") == []


def test_stemming_and_synonyms_line_up_cost_with_fees():
    assert stem("fees") == stem("cost") == stem("price") and stem("payment") == stem("paying") == "pay"


def test_full_coverage_scores_high_and_partial_coverage_scores_lower():
    title, body = "How do I pay my tuition fees?", "Pay through the bank listed by the finance office."
    full = support_score(weighted("pay school fees"), title, body, keywords="school fees")
    partial = support_score(weighted("tuition fees payment xylophone"), title, body)
    weak = support_score(weighted("tuition fees xylophone zebra"), title, body)
    nothing = support_score(weighted("xylophone zebra"), title, body)
    assert full >= 0.75 > partial >= 0.5 > weak >= 0.3 > nothing


def test_exact_title_match_adds_confidence():
    base = support_score(weighted("library hours"), "Library hours", "Open daily.", exact=False)
    assert support_score(weighted("library hours"), "Library hours", "Open daily.", exact=True) > base


def test_context_terms_count_less_than_the_current_question():
    terms = weighted("cost") + weighted("computer science", 0.4)
    tuition = support_score(terms, "Tuition fee for Computer Science", "See Finance.")
    requirements = support_score(terms, "Requirements for Computer Science", "Bring certificates.")
    assert tuition > requirements


def test_no_terms_scores_zero():
    assert support_score([], "Title", "Body") == 0.0


@pytest.mark.parametrize("score,band", [(0.9, "high"), (0.75, "high"), (0.6, "medium"), (0.5, "medium"),
                                        (0.4, "low"), (0.3, "low"), (0.29, "very_low"), (0.0, "very_low")])
def test_bands(score, band):
    assert band_for(score, 0.75, 0.5, 0.3) == band


SOURCE = "Tuition is UGX 1,500,000 per semester. Email finance@ku.example or visit https://ku.example/fees."


def test_answer_using_only_source_facts_passes():
    answer = "The fee is UGX 1500000 each semester. Write to Finance@KU.example or see https://www.ku.example/fees"
    assert check_answer(answer, [SOURCE]).ok


def test_invented_facts_are_caught():
    result = check_answer("Tuition is UGX 900,000. Call 0700123456 or email bursar@elsewhere.com or see https://evil.test/x",
                          [SOURCE])
    assert not result.ok
    joined = " ".join(result.unsupported)
    assert "900000" in joined and "700123456" in joined and "bursar@elsewhere.com" in joined and "evil.test" in joined


def test_list_numbers_and_small_numbers_are_not_flagged():
    answer = "1. Go to the office\n2. Pay within 14 days\n3. Collect your receipt"
    assert check_answer(answer, ["Pay at the office and collect a receipt."]).ok


def test_numbers_from_the_question_are_allowed():
    assert check_answer("For 2026 the process is the same.", ["The process is the same each year."], "What about 2026?").ok


def test_dates_reformatted_by_the_model_still_pass_when_the_year_matches():
    assert check_answer("Registration closes on 2026-12-01.", ["Registration closes on 1 December 2026."]).ok
