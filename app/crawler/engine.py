import logging
from collections import deque
from fnmatch import fnmatch
from typing import List, Optional
from urllib.parse import urlparse

import aiosqlite

from app.api.models import ChunkData, CrawlRequest, JobStatus
from app.crawler.chunker import chunk_text
from app.crawler.fetcher import fetch
from app.crawler.parser import parse_page
from app.crawler.rate_limiter import RateLimiter
from app.crawler.robots import get_robots_parser, is_allowed
from app.db.chunks import save_chunks
from app.db.database import get_db
from app.db.jobs import increment_pages_crawled, update_job_status
from app.webhook import send_webhook

logger = logging.getLogger(__name__)
_rate_limiter = RateLimiter()


async def run_crawl(
    job_id: str,
    request: CrawlRequest,
    db_override: Optional[aiosqlite.Connection] = None,
) -> None:
    """BFS crawl loop. db_override is used in tests to inject an in-memory DB."""
    db = db_override if db_override is not None else await get_db()
    close_db = db_override is None

    try:
        await update_job_status(db, job_id, JobStatus.running)

        base_url = str(request.url).rstrip("/")
        parsed_base = urlparse(base_url)
        base_domain = parsed_base.netloc
        base_origin = f"{parsed_base.scheme}://{base_domain}"

        robots = await get_robots_parser(base_origin)

        queue: deque = deque([(base_url, 0)])
        visited: set = set()
        pages_crawled = 0
        all_chunks: List[ChunkData] = []

        while queue and pages_crawled < request.max_pages:
            url, depth = queue.popleft()

            if url in visited:
                continue
            visited.add(url)

            if not is_allowed(robots, url):
                logger.info("[%s] robots.txt disallows %s", job_id, url)
                continue

            if request.url_patterns:
                if not any(fnmatch(url, p) for p in request.url_patterns):
                    continue

            await _rate_limiter.wait(base_domain, request.delay_ms)

            logger.info("[%s] Fetching %s (depth=%d)", job_id, url, depth)
            html = await fetch(url, js_render=request.js_render)

            if html is None:
                logger.warning("[%s] Failed to fetch %s — skipping", job_id, url)
                continue

            title, description, headings, body_text, links = parse_page(html, base_url)
            chunks = chunk_text(body_text, url, title, description, headings)
            all_chunks.extend(chunks)
            await save_chunks(db, job_id, chunks)

            pages_crawled += 1
            await increment_pages_crawled(db, job_id)

            if depth < request.max_depth:
                for link in links:
                    if link not in visited:
                        queue.append((link, depth + 1))

        await update_job_status(db, job_id, JobStatus.completed)

        try:
            await send_webhook(
                str(request.callback_url), job_id, JobStatus.completed,
                pages_crawled, all_chunks,
            )
        except Exception as exc:
            logger.error("[%s] Webhook permanently failed: %s", job_id, exc)
            await update_job_status(db, job_id, JobStatus.callback_failed)

    except Exception as exc:
        logger.error("[%s] Fatal crawl error: %s", job_id, exc)
        await update_job_status(db, job_id, JobStatus.failed, error=str(exc))
        try:
            await send_webhook(
                str(request.callback_url), job_id, JobStatus.failed,
                0, [], error=str(exc),
            )
        except Exception:
            pass
    finally:
        if close_db:
            await db.close()
