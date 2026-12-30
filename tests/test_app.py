import pytest
from fastapi.testclient import TestClient

from footnote.app import create_app
from footnote.limit import DailyLimit
from footnote.model import ModelError
from tests.test_limit import MemoryStore


class LeashModel:
    async def ask(self, instructions, message, schema):
        if "words" in schema["properties"]:
            return {"words": ["pets", "leash", "six", "feet", "crate", "cage"]}
        if "passed" in schema["properties"]:
            return {"passed": [1]}
        quote = "on a leash which shall not exceed six feet in length"
        return {"statements": [{"quote": quote, "text": "Six feet."}]}


class BrokenModel:
    async def ask(self, instructions, message, schema):
        raise ModelError("secret internal detail")


def test_ask_returns_the_statement_with_its_source():
    reply = TestClient(create_app(LeashModel())).post("/api/ask", json={"question": "Leash?"})
    body = reply.json()
    assert reply.status_code == 200 and body["found"]
    assert body["statements"][0]["citation"] == "36 CFR 2.15"
    assert body["statements"][0]["quote"] in body["statements"][0]["passage"]


@pytest.mark.parametrize(
    "body",
    [{}, {"question": "  "}, {"question": "x" * 301}, {"question": "Leash?", "language": "de"}],
)
def test_bad_requests_never_reach_the_model(body):
    assert TestClient(create_app(BrokenModel())).post("/api/ask", json=body).status_code == 422


def test_a_model_failure_is_reported_without_details():
    reply = TestClient(create_app(BrokenModel())).post("/api/ask", json={"question": "Leash?"})
    assert reply.status_code == 503
    assert "secret" not in reply.text


def test_page_and_documents_are_served():
    client = TestClient(create_app(BrokenModel()))
    assert "Footnote" in client.get("/").text
    assert len(client.get("/api/documents").json()) == 4


def test_a_visitor_over_the_limit_is_told_so():
    client = TestClient(create_app(LeashModel(), DailyLimit(MemoryStore(), "salt", 1, 100)))
    assert client.post("/api/ask", json={"question": "Leash?"}).status_code == 200
    assert client.post("/api/ask", json={"question": "Leash?"}).status_code == 429
