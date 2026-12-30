import asyncio

import pytest

from footnote.answer import Answerer, find_source, is_quoted
from footnote.documents import Passage

LEASH = Passage(
    "Parks",
    "1 CFR 1",
    "Pets",
    "https://example.org",
    "Pets must be on a leash of six feet or less.",
)
NIGHT = Passage("Parks", "1 CFR 2", "Hours", "https://example.org", "The park “closes” at 10 p.m.")


class FakeModel:
    """Replies with prepared answers, so the tests need no language model."""

    def __init__(self, statements, words=("leash", "park"), passed=(1, 2, 3), headings=()):
        self.replies = [
            {"words": list(words), "headings": list(headings)},
            {"statements": statements},
            {"passed": list(passed)},
        ]
        self.messages = []

    async def ask(self, instructions, message, schema):
        self.messages.append((instructions, message))
        return self.replies[len(self.messages) - 1]


def statement(quote, text="Use a leash."):
    return {"quote": quote, "text": text}


def ask_model(model, question, language="en"):
    return asyncio.run(Answerer([LEASH, NIGHT], model).answer(question, language))


def answer(*statements, passed=(1, 2, 3)):
    model = FakeModel(list(statements), passed=passed)
    return ask_model(model, "Do pets need a leash?")


def test_a_statement_with_a_real_quote_is_kept():
    result = answer(statement("must be on a leash of six feet"))
    assert result.found
    assert result.statements[0].passage == LEASH


def test_an_invented_quote_is_rejected():
    result = answer(statement("must be on a leash of ten feet"))
    assert not result.found
    assert result.rejected == 1


def test_the_source_is_the_passage_that_holds_the_quote():
    assert answer(statement("closes at 10 p.m.")).found is False  # the original has quote marks
    assert answer(statement("“closes” at 10 p.m.")).statements[0].passage == NIGHT


def test_a_statement_that_fails_the_review_is_dropped():
    result = answer(statement("must be on a leash of six feet"), passed=[])
    assert (result.found, result.rejected) == (False, 1)


def test_only_the_bad_statement_is_dropped():
    result = answer(
        statement("must be on a leash of six feet"), statement("dogs are never allowed")
    )
    assert (len(result.statements), result.rejected) == (1, 1)


@pytest.mark.parametrize(
    "bad",
    [
        statement("must be on a leash of six feet", text="  "),
        {"text": "no quote"},
        "not an object",
    ],
)
def test_malformed_statements_are_rejected(bad):
    assert not answer(bad).found


def test_no_statements_means_not_found():
    result = answer()
    assert not result.found and result.rejected == 0


def test_the_model_is_not_asked_to_answer_when_no_passage_matches():
    model = FakeModel([], words=["submarine"])
    assert not ask_model(model, "submarine?").found
    assert len(model.messages) == 1


def test_a_question_in_another_language_uses_the_translated_search_words():
    model = FakeModel([statement("must be on a leash of six feet")])
    assert ask_model(model, "¿Mi perro necesita correa?", "es").found
    assert "in Spanish" in model.messages[1][0]


def test_quotes_ignore_case_spacing_and_curly_marks_but_not_words():
    assert is_quoted('the park  "closes"\nat 10 P.M.', NIGHT)
    assert not is_quoted('the park "opens" at 10 p.m.', NIGHT)


def test_a_quote_that_is_too_short_proves_nothing():
    assert not is_quoted("pets must", LEASH)


def test_a_quote_may_skip_words_if_it_shows_the_gap():
    assert is_quoted("Pets must be on a leash... six feet or less.", LEASH)
    assert is_quoted("Pets must be on a leash … six feet or less.", LEASH)
    assert not is_quoted("Pets must be on a leash six feet or less.", LEASH)
    assert not is_quoted("six feet or less... Pets must be on a leash", LEASH)


@pytest.mark.parametrize("empty", ["", "...", "   "])
def test_an_empty_quote_proves_nothing(empty):
    assert not is_quoted(empty, LEASH)


def test_sections_chosen_by_their_heading_come_first():
    for headings, first in [([], LEASH), (["Parks: Hours"], NIGHT), (["Parks: Invented"], LEASH)]:
        model = FakeModel([], words=["leash", "park"], headings=headings)
        assert ask_model(model, "leash?").searched[0] == first


def test_special_hyphens_and_spaces_are_undone():
    lights = Passage(
        "Drones", "1 CFR 3", "Lights", "https://example.org", "Use anti-collision lights."
    )
    copied = "Use anti\u2011collision\u202flights."
    assert is_quoted(copied, lights)
    result = find_source({"quote": copied, "text": "Use lights."}, [lights])
    assert result.quote == "Use anti-collision lights."
