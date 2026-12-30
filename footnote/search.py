"""Keyword search (Okapi BM25), written out so that every score can be explained."""

import math
import re
from collections import Counter

K1 = 1.5  # how quickly repeating a word stops adding to the score
B = 0.75  # how much long texts are penalised

STOP_WORDS = frozenset(
    "a an and any are as at be by can do does for from how i if in is it may me must my of on or "
    "that the their there they this to was what when where which who will with you your".split()
)


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [singular(word) for word in words if word not in STOP_WORDS]


def singular(word: str) -> str:
    """Fold simple plurals, so that "bags" finds "bag"."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and word[-2] != "s" else word


class SearchIndex:
    def __init__(self, texts: list[str]):
        self._counts = [Counter(tokenize(text)) for text in texts]
        self._lengths = [count.total() for count in self._counts]
        self._average_length = sum(self._lengths) / len(texts) if texts else 0
        appearances = Counter(word for count in self._counts for word in count)
        self._weights = {
            word: math.log(1 + (len(texts) - n + 0.5) / (n + 0.5))
            for word, n in appearances.items()
        }

    def search(self, query: str, limit: int) -> list[int]:
        """Return the positions of the texts that share a word with the query, best first."""
        words = {word for word in tokenize(query) if word in self._weights}
        scores = {i: self._score(i, words) for i in range(len(self._counts))}
        ranked = sorted(scores, key=lambda i: (-scores[i], i))
        return [i for i in ranked if scores[i] > 0][:limit]

    def _score(self, i: int, words: set[str]) -> float:
        score = 0.0
        for word in words:
            count = self._counts[i][word]
            length = 1 - B + B * self._lengths[i] / self._average_length
            score += self._weights[word] * count * (K1 + 1) / (count + K1 * length)
        return score
