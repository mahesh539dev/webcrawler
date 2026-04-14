from typing import Optional
import logging

import httpx

logger = logging.getLogger(__name__)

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
    try:
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                await page.goto(url, wait_until="networkidle", timeout=int(TIMEOUT * 1000))
                content = await page.content()
                return content
            finally:
                await browser.close()
    except Exception as exc:
        logger.warning("Playwright fetch failed for %s: %s", url, exc)
        return None


async def fetch(url: str, js_render: bool = False) -> Optional[str]:
    if js_render:
        content = await fetch_js(url)
        if content is None:
            content = await fetch_static(url)
        return content
    return await fetch_static(url)