"""Download the four rules from the eCFR and save them as src/footnote/documents.json.

The eCFR is the U.S. government's public edition of the Code of Federal Regulations.
Run it again to refresh the text:  uv run python scripts/fetch_documents.py
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

API = "https://www.ecfr.gov/api/versioner/v1"
OUTPUT = Path(__file__).parents[1] / "src" / "footnote" / "documents.json"
RULES = [
    ("Airline refunds", 14, 260),
    ("Lost or damaged baggage", 14, 254),
    ("Small drones", 14, 107),
    ("National parks", 36, 2),
]


def clean(element: ET.Element) -> str:
    return " ".join("".join(element.itertext()).split())


def parse_sections(xml: str, title: int) -> list[dict]:
    sections = []
    for node in ET.fromstring(xml).iter("DIV8"):
        paragraphs = [clean(p) for p in node if p.tag in ("P", "FP")]
        if not paragraphs:  # sections marked [Reserved]
            continue
        number = node.attrib["N"]
        heading = clean(node.find("HEAD")).removeprefix(f"§ {number}").strip().rstrip(".")
        sections.append(
            {
                "citation": f"{title} CFR {number}",
                "heading": heading,
                "url": f"https://www.ecfr.gov/current/title-{title}/section-{number}",
                "paragraphs": paragraphs,
            }
        )
    return sections


def main() -> None:
    with httpx.Client(timeout=60) as client:
        titles = client.get(f"{API}/titles.json").raise_for_status().json()["titles"]
        dates = {t["number"]: t["up_to_date_as_of"] for t in titles}
        documents = []
        for name, title, part in RULES:
            url = f"{API}/full/{dates[title]}/title-{title}.xml"
            xml = client.get(url, params={"part": part}).raise_for_status().text
            documents.append(
                {
                    "name": name,
                    "citation": f"{title} CFR Part {part}",
                    "url": f"https://www.ecfr.gov/current/title-{title}/part-{part}",
                    "as_of": dates[title],
                    "sections": parse_sections(xml, title),
                }
            )
    text = json.dumps({"documents": documents}, ensure_ascii=False, indent=1)
    OUTPUT.write_text(text + "\n", encoding="utf-8")
    for document in documents:
        print(f"{document['citation']}: {len(document['sections'])} sections")


if __name__ == "__main__":
    main()
