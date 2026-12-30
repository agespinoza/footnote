"""The live version: the same app on Cloudflare Workers, with Workers AI and a daily limit."""

import asgi
from workers import WorkerEntrypoint

from footnote.app import create_app
from footnote.limit import DailyLimit
from footnote.model import ModelError, parse_reply, request_body

ATTEMPTS = 2  # now and then the model repeats itself until it is cut off
TWO_DAYS = 172_800


class WorkersAI:
    def __init__(self, binding, name: str):
        self._binding = binding
        self._name = name

    async def ask(self, instructions: str, message: str, schema: dict) -> dict:
        body = request_body(instructions, message, schema, effort="low")
        for attempt in range(1, ATTEMPTS + 1):
            try:
                reply = await self._binding.run(self._name, body)
            except Exception as error:  # JavaScript errors have no narrower Python type
                raise ModelError(str(error)) from error
            try:
                return parse_reply(reply)
            except ModelError:
                if attempt == ATTEMPTS:
                    raise


class KeyValueStore:
    def __init__(self, binding):
        self._binding = binding

    async def read(self, key: str) -> int:
        return int(await self._binding.get(key) or 0)

    async def write(self, key: str, count: int) -> None:
        await self._binding.put(key, str(count), {"expirationTtl": TWO_DAYS})


class Default(WorkerEntrypoint):
    app = None

    async def fetch(self, request):
        if Default.app is None:
            env = self.env
            limit = DailyLimit(
                KeyValueStore(env.LIMITS), env.SALT, int(env.PER_VISITOR), int(env.PER_SITE)
            )
            Default.app = create_app(WorkersAI(env.AI, env.MODEL_NAME), limit)
        return await asgi.fetch(Default.app, request.js_object, self.env)
