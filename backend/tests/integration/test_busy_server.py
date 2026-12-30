"""A burst of requests must queue, not block each other (SC-004)."""

import asyncio
import time as real_time

import httpx


def test_a_burst_of_requests_all_finish(app, world):
    org = world.org()
    person = org.person("teacher", 0)

    async def burst() -> list[int]:
        transport = httpx.ASGITransport(app)
        cookies = {"session": person.token}
        base = f"http://{org.slug}.erp.test/api/v1"
        async with httpx.AsyncClient(transport=transport, base_url=base, cookies=cookies) as client:
            answers = await asyncio.gather(*(client.get("/schools") for _ in range(300)))
        return [a.status_code for a in answers]

    started = real_time.monotonic()
    assert asyncio.run(burst()) == [200] * 300
    # Requests that wait for each other take at least the 30-second connection timeout.
    assert real_time.monotonic() - started < 20
