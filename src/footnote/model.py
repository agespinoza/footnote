"""Talk to any language model that offers the OpenAI chat API (Ollama, Cloudflare, OpenAI, ...)."""

import json
import os
from typing import Protocol

import httpx

MAX_TOKENS = 1500  # stops a model that repeats itself


class ModelError(Exception):
    """The model could not be reached, or its reply was not usable."""


class Model(Protocol):
    async def ask(self, instructions: str, message: str, schema: dict) -> dict: ...


def request_body(instructions: str, message: str, schema: dict, effort: str) -> dict:
    return {
        "max_tokens": MAX_TOKENS,
        "reasoning_effort": effort,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": message},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "reply", "strict": True, "schema": schema},
        },
    }


def parse_reply(response: dict) -> dict:
    try:
        reply = json.loads(response["choices"][0]["message"]["content"])
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise ModelError("The reply was not valid JSON.") from error
    if not isinstance(reply, dict):
        raise ModelError("The reply was not a JSON object.")
    return reply


class ChatModel:
    def __init__(
        self,
        url: str,
        name: str,
        key: str = "",
        effort: str = "none",
        client: httpx.AsyncClient | None = None,
    ):
        self._url = url.rstrip("/") + "/chat/completions"
        self._name = name
        self._effort = effort
        self._headers = {"Authorization": f"Bearer {key}"} if key else {}
        self._client = client or httpx.AsyncClient(timeout=120)

    @classmethod
    def from_environment(cls) -> "ChatModel":
        return cls(
            url=os.environ.get("MODEL_URL", "http://localhost:11434/v1"),
            name=os.environ.get("MODEL_NAME", "qwen3.5:9b-q4_K_M"),
            key=os.environ.get("MODEL_KEY", ""),
            effort=os.environ.get("MODEL_EFFORT", "none"),
        )

    async def ask(self, instructions: str, message: str, schema: dict) -> dict:
        """Send one message and return the reply as a dictionary that follows `schema`."""
        body = {"model": self._name, **request_body(instructions, message, schema, self._effort)}
        try:
            response = await self._client.post(self._url, json=body, headers=self._headers)
            response.raise_for_status()
            return parse_reply(response.json())
        except (httpx.HTTPError, ValueError) as error:
            raise ModelError(str(error)) from error
