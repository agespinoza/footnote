import asyncio

from footnote.limit import DailyLimit


class MemoryStore(dict):
    async def read(self, key):
        return self.get(key, 0)

    async def write(self, key, count):
        self[key] = count


def allowed(limit, *addresses):
    return [asyncio.run(limit.allow(address)) for address in addresses]


def test_each_visitor_has_its_own_limit():
    limit = DailyLimit(MemoryStore(), "salt", per_visitor=1, per_site=9)
    assert allowed(limit, "1.1.1.1", "1.1.1.1", "2.2.2.2") == [True, False, True]


def test_the_whole_site_has_a_limit():
    limit = DailyLimit(MemoryStore(), "salt", per_visitor=9, per_site=2)
    assert allowed(limit, "1.1.1.1", "2.2.2.2", "3.3.3.3") == [True, True, False]


def test_the_address_is_not_stored():
    store = MemoryStore()
    allowed(DailyLimit(store, "salt", 9, 9), "1.1.1.1")
    assert len(store) == 2 and not any("1.1.1.1" in key for key in store)
