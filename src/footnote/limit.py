"""A daily limit of questions, per visitor and for the whole site: every answer costs money."""

import hashlib
from datetime import UTC, datetime
from typing import Protocol


class Store(Protocol):
    async def read(self, key: str) -> int: ...
    async def write(self, key: str, count: int) -> None: ...


class DailyLimit:
    def __init__(self, store: Store, salt: str, per_visitor: int, per_site: int):
        self._store = store
        self._salt = salt
        self._per_visitor = per_visitor
        self._per_site = per_site

    async def allow(self, address: str) -> bool:
        """Count one question. The visitor's address is hashed with a secret and never stored.

        Questions sent at the same moment may go slightly over the limit. That is acceptable here.
        """
        day = datetime.now(UTC).date().isoformat()
        visitor = hashlib.sha256(f"{self._salt}|{day}|{address}".encode()).hexdigest()[:24]
        limits = {f"{day}:site": self._per_site, f"{day}:{visitor}": self._per_visitor}
        counts = {key: await self._store.read(key) for key in limits}
        if any(counts[key] >= limits[key] for key in limits):
            return False
        for key, count in counts.items():
            await self._store.write(key, count + 1)
        return True
