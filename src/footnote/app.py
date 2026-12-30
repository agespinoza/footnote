"""The web server: one page, and one endpoint that answers questions."""

import json
import logging
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from footnote.answer import Answerer
from footnote.documents import DATA_FILE, load_passages
from footnote.limit import DailyLimit
from footnote.model import ChatModel, Model, ModelError

WEB = Path(__file__).parents[2] / "web"
log = logging.getLogger("footnote")


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    language: Literal["en", "es", "fr", "it", "pt", "ja", "zh"] = "en"


def create_app(model: Model | None = None, limit: DailyLimit | None = None) -> FastAPI:
    """Without arguments: the local version, with the model from the environment and no limit."""
    app = FastAPI(title="Footnote")
    answerer = Answerer(load_passages(), model or ChatModel.from_environment())
    documents = [
        {key: document[key] for key in ("name", "citation", "url", "as_of")}
        for document in json.loads(DATA_FILE.read_text(encoding="utf-8"))["documents"]
    ]

    @app.get("/api/documents")
    async def list_documents() -> list[dict]:
        return documents

    @app.post("/api/ask")
    async def ask(body: Question, request: Request) -> dict:
        if limit and not await limit.allow(request.headers.get("cf-connecting-ip", "")):
            raise HTTPException(429, "The daily limit of questions has been reached.")
        try:
            answer = await answerer.answer(body.question, body.language)
        except ModelError as error:
            log.warning("model error: %s", error)
            raise HTTPException(503, "The language model is not available.") from error
        return {
            "found": answer.found,
            "rejected": answer.rejected,
            "statements": [
                {
                    "text": s.text,
                    "quote": s.quote,
                    "citation": s.passage.citation,
                    "heading": s.passage.heading,
                    "url": s.passage.url,
                    "passage": s.passage.text,
                }
                for s in answer.statements
            ],
        }

    if WEB.is_dir():  # on Cloudflare the page is served without going through Python
        app.mount("/", StaticFiles(directory=WEB, html=True))
    return app
