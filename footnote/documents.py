"""Load the documents and split them into passages small enough to quote."""

import json
from dataclasses import dataclass
from pathlib import Path

DATA_FILE = Path(__file__).parent.parent / "data" / "documents.json"
MAX_PASSAGE_CHARS = 1600  # most sections fit whole, so lists keep their opening line


@dataclass(frozen=True)
class Passage:
    document: str  # "Airline refunds"
    citation: str  # "14 CFR 260.6"
    heading: str  # "Refunding fare for flights cancelled ..."
    url: str
    text: str

    @property
    def title(self) -> str:
        return f"{self.document}: {self.heading}"

    @property
    def searchable(self) -> str:
        """The heading often holds the word people use, so it is searched too."""
        return f"{self.title} {self.text}"


def split_paragraphs(paragraphs: list[str], limit: int = MAX_PASSAGE_CHARS) -> list[str]:
    """Group whole paragraphs up to `limit` characters. A paragraph is never cut."""
    groups: list[str] = []
    for paragraph in paragraphs:
        if groups and len(groups[-1]) + 1 + len(paragraph) <= limit:
            groups[-1] += "\n" + paragraph
        else:
            groups.append(paragraph)
    return groups


def load_passages(path: Path = DATA_FILE) -> list[Passage]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        Passage(document["name"], section["citation"], section["heading"], section["url"], text)
        for document in data["documents"]
        for section in document["sections"]
        for text in split_paragraphs(section["paragraphs"])
    ]
