import pytest
import respx
import httpx

pytestmark = pytest.mark.asyncio


@respx.mock
async def test_fetch_static_returns_html_on_success():
    respx.get("https://example.com/page").mock(
        return_value=httpx.Response(200, text="<html><body>Hello</body></html>")
    )
    from app.crawler.fetcher import fetch_static
    result = await fetch_static("https://example.com/page")
    assert result is not None
    assert "Hello" in result


@respx.mock
async def test_fetch_static_returns_none_on_404():
    respx.get("https://example.com/missing").mock(
        return_value=httpx.Response(404)
    )
    from app.crawler.fetcher import fetch_static
    result = await fetch_static("https://example.com/missing")
    assert result is None


@respx.mock
async def test_fetch_static_returns_none_on_connection_error():
    respx.get("https://example.com/broken").mock(
        side_effect=httpx.ConnectError("refused")
    )
    from app.crawler.fetcher import fetch_static
    result = await fetch_static("https://example.com/broken")
    assert result is None


@respx.mock
async def test_fetch_uses_static_by_default():
    respx.get("https://example.com/").mock(
        return_value=httpx.Response(200, text="<html>Static</html>")
    )
    from app.crawler.fetcher import fetch
    result = await fetch("https://example.com/", js_render=False)
    assert result == "<html>Static</html>"


async def test_fetch_js_returns_html():
    """Smoke test — requires Playwright Chromium installed."""
    pytest.importorskip("playwright")
    from app.crawler.fetcher import fetch_js
    # Use a simple static URL — Playwright renders it fine
    result = await fetch_js("https://example.com")
    # If Playwright unavailable in CI, skip rather than fail
    if result is None:
        pytest.skip("Playwright fetch returned None — browser may not be available")
    assert "<html" in result.lower()


async def test_fetch_falls_back_to_static_when_js_fails():
    import respx, httpx
    from unittest.mock import patch, AsyncMock
    with respx.mock:
        respx.get("https://example.com/page").mock(
            return_value=httpx.Response(200, text="<html>Fallback</html>")
        )
        with patch("app.crawler.fetcher.fetch_js", new=AsyncMock(return_value=None)):
            from app.crawler.fetcher import fetch
            result = await fetch("https://example.com/page", js_render=True)
            assert result == "<html>Fallback</html>"