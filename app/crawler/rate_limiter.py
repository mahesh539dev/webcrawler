import asyncio
import time
from typing import Dict


class RateLimiter:
    def __init__(self) -> None:
        self._last_request: Dict[str, float] = {}
        self._locks: Dict[str, asyncio.Lock] = {}

    def _get_lock(self, domain: str) -> asyncio.Lock:
        if domain not in self._locks:
            self._locks[domain] = asyncio.Lock()
        return self._locks[domain]

    async def wait(self, domain: str, delay_ms: int) -> None:
        lock = self._get_lock(domain)
        async with lock:
            now = time.monotonic()
            last = self._last_request.get(domain, 0.0)
            wait_seconds = (delay_ms / 1000.0) - (now - last)
            if wait_seconds > 0:
                await asyncio.sleep(wait_seconds)
            self._last_request[domain] = time.monotonic()