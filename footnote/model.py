"""Talk to any language model that offers the OpenAI chat API (Ollama, Cloudflare, OpenAI, ...)."""

import json
import os
from typing import Protocol

import httpx


class ModelError(Exception):
    """The model could not be reached, or its reply was not usable."""


class Model(Protocol):
    def ask(self, instructions: str, message: str, schema: dict) -> dict: ...


class ChatModel:
    def __init__(self, url: str, name: str, key: str = "", client: httpx.Client | None = None):
        self._url = url.rstrip("/") + "/chat/completions"
        self._name = name
        self._headers = {"Authorization": f"Bearer {key}"} if key else {}
        self._client = client or httpx.Client(timeout=120)

    @classmethod
    def from_environment(cls) -> "ChatModel":
        return cls(
            url=os.environ.get("MODEL_URL", "http://localhost:11434/v1"),
            name=os.environ.get("MODEL_NAME", "qwen3.5:9b-q4_K_M"),
            key=os.environ.get("MODEL_KEY", ""),
        )

    def ask(self, instructions: str, message: str, schema: dict) -> dict:
        """Send one message and return the reply as a dictionary that follows `schema`."""
        body = {
            "model": self._name,
            "temperature": 0,
            "reasoning_effort": "none",
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": message},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            },
        }
        try:
            response = self._client.post(self._url, json=body, headers=self._headers)
            response.raise_for_status()
            reply = json.loads(response.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            raise ModelError(str(error)) from error
        if not isinstance(reply, dict):
            raise ModelError("The reply was not a JSON object.")
        return reply
