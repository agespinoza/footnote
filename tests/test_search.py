import pytest

from footnote.search import SearchIndex, tokenize

TEXTS = [
    "Dogs must be kept on a leash in the park.",
    "The airline must refund the fare when the flight is cancelled.",
    "The park closes at night. The park opens at dawn.",
]


def test_tokenize_lowercases_and_drops_punctuation_and_stop_words():
    assert tokenize("The Fare, when CANCELLED!") == ["fare", "cancelled"]


def test_tokenize_folds_simple_plurals_but_not_double_s():
    assert tokenize("bags bag glass") == ["bag", "bag", "glass"]


def test_best_match_comes_first():
    assert SearchIndex(TEXTS).search("refund for a cancelled flight", 3)[0] == 1


def test_a_rare_word_weighs_more_than_a_common_one():
    assert SearchIndex(TEXTS).search("park leash", 3)[0] == 0


def test_texts_without_any_query_word_are_left_out():
    assert SearchIndex(TEXTS).search("leash", 3) == [0]


@pytest.mark.parametrize("query", ["", "the", "submarine"])
def test_nothing_to_find(query):
    assert SearchIndex(TEXTS).search(query, 3) == []


def test_limit():
    assert len(SearchIndex(TEXTS).search("park", 1)) == 1


def test_empty_index():
    assert SearchIndex([]).search("park", 3) == []
