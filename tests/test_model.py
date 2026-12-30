import asyncio

import httpx
import pytest

from footnote.model import ChatModel, ModelError


def model_replying(status=200, content='{"a": 1}'):
    def handler(request):
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ChatModel("http://model/v1/", "test", client=client)


def test_the_reply_is_parsed():
    assert asyncio.run(model_replying().ask("", "", {})) == {"a": 1}


@pytest.mark.parametrize("reply", [{"status": 500}, {"content": "not json"}, {"content": "[1]"}])
def test_unusable_replies_become_a_model_error(reply):
    with pytest.raises(ModelError):
        asyncio.run(model_replying(**reply).ask("", "", {}))
