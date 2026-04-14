from typing import Optional

import httpx

TIMEOUT = 30.0
HEADERS = {"User-Agent": "WebCrawler/1.0 (compatible; Python httpx)"}


async def fetch_static(url: str) -> Optional[str]:
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, follow_redirects=True, timeout=TIMEOUT
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text
    except httpx.HTTPStatusError:
        return None
    except httpx.RequestError:
        return None


async def fetch_js(url: str) -> Optional[str]:
    """Fetch JS-rendered page via Playwright (added in Task 13)."""
    raise NotImplementedError("Playwright support added in Task 13")


async def fetch(url: str, js_render: bool = False) -> Optional[str]:
    if js_render:
        content = await fetch_js(url)
        if content is None:
            content = await fetch_static(url)
        return content
    return await fetch_static(url)