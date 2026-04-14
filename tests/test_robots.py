import pytest
import respx
import httpx

pytestmark = pytest.mark.asyncio


@respx.mock
async def test_allowed_url_returns_true():
    respx.get("https://example.com/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")
    )
    from app.crawler.robots import get_robots_parser, is_allowed
    from app.crawler import robots as robots_mod
    robots_mod._cache.clear()

    parser = await get_robots_parser("https://example.com")
    assert is_allowed(parser, "https://example.com/blog/post") is True


@respx.mock
async def test_disallowed_url_returns_false():
    respx.get("https://example.com/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /admin/\n")
    )
    from app.crawler.robots import get_robots_parser, is_allowed
    from app.crawler import robots as robots_mod
    robots_mod._cache.clear()

    parser = await get_robots_parser("https://example.com")
    assert is_allowed(parser, "https://example.com/admin/secret") is False


@respx.mock
async def test_unreachable_robots_allows_all():
    respx.get("https://example.com/robots.txt").mock(
        side_effect=httpx.ConnectError("connection refused")
    )
    from app.crawler.robots import get_robots_parser, is_allowed
    from app.crawler import robots as robots_mod
    robots_mod._cache.clear()

    parser = await get_robots_parser("https://example.com")
    assert is_allowed(parser, "https://example.com/anything") is True


@respx.mock
async def test_robots_result_is_cached():
    route = respx.get("https://example.com/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow:\n")
    )
    from app.crawler.robots import get_robots_parser
    from app.crawler import robots as robots_mod
    robots_mod._cache.clear()

    await get_robots_parser("https://example.com")
    await get_robots_parser("https://example.com")
    assert route.call_count == 1  # only fetched once
