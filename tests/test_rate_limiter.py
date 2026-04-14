import pytest
import time

pytestmark = pytest.mark.asyncio


async def test_wait_enforces_delay():
    from app.crawler.rate_limiter import RateLimiter
    limiter = RateLimiter()
    await limiter.wait("example.com", delay_ms=200)
    start = time.monotonic()
    await limiter.wait("example.com", delay_ms=200)
    elapsed = time.monotonic() - start
    assert elapsed >= 0.18  # allow slight timing tolerance


async def test_different_domains_do_not_block_each_other():
    from app.crawler.rate_limiter import RateLimiter
    limiter = RateLimiter()
    await limiter.wait("a.com", delay_ms=500)
    start = time.monotonic()
    await limiter.wait("b.com", delay_ms=500)  # different domain — should not wait
    elapsed = time.monotonic() - start
    assert elapsed < 0.1


async def test_first_request_is_not_delayed():
    from app.crawler.rate_limiter import RateLimiter
    limiter = RateLimiter()
    start = time.monotonic()
    await limiter.wait("example.com", delay_ms=500)
    elapsed = time.monotonic() - start
    assert elapsed < 0.1