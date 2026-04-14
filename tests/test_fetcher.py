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


async def test_fetch_js_raises_not_implemented():
    from app.crawler.fetcher import fetch
    with pytest.raises(NotImplementedError):
        await fetch("https://example.com/", js_render=True)