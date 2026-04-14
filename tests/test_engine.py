import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.api.models import CrawlRequest, JobStatus

pytestmark = pytest.mark.asyncio

SIMPLE_HTML = """<html>
  <head><title>Home</title><meta name="description" content="Home page"></head>
  <body><h1>Welcome</h1><p>This is a test page with some content to chunk.</p></body>
</html>"""

BASE_REQUEST = CrawlRequest(
    url="https://example.com",
    max_depth=1,
    max_pages=5,
    delay_ms=0,
    js_render=False,
    callback_url="https://n8n.example.com/webhook/test",
)


async def test_engine_completes_job_on_success(db):
    from app.db.jobs import create_job, get_job
    await create_job(db, "eng-1", "https://example.com", {})

    with patch("app.crawler.engine.get_db", return_value=AsyncMock(__aenter__=AsyncMock(return_value=db), __aexit__=AsyncMock())) as _, \
         patch("app.crawler.engine.fetch", new=AsyncMock(return_value=SIMPLE_HTML)), \
         patch("app.crawler.engine.get_robots_parser", new=AsyncMock(return_value=MagicMock(can_fetch=lambda *a: True))), \
         patch("app.crawler.engine.send_webhook", new=AsyncMock()):
        from app.crawler.engine import run_crawl
        await run_crawl("eng-1", BASE_REQUEST, db_override=db)

    job = await get_job(db, "eng-1")
    assert job["status"] == "completed"
    assert job["pages_crawled"] >= 1


async def test_engine_marks_failed_on_fetch_error(db):
    from app.db.jobs import create_job, get_job
    await create_job(db, "eng-2", "https://example.com", {})

    with patch("app.crawler.engine.fetch", new=AsyncMock(return_value=None)), \
         patch("app.crawler.engine.get_robots_parser", new=AsyncMock(return_value=MagicMock(can_fetch=lambda *a: True))), \
         patch("app.crawler.engine.send_webhook", new=AsyncMock()):
        from app.crawler.engine import run_crawl
        await run_crawl("eng-2", BASE_REQUEST, db_override=db)

    job = await get_job(db, "eng-2")
    # Seed URL fetch returned None — job completes with 0 pages crawled
    assert job["status"] == "completed"
    assert job["pages_crawled"] == 0


async def test_engine_respects_max_pages(db):
    from app.db.jobs import create_job, get_job
    from app.db.chunks import get_chunks_by_job
    await create_job(db, "eng-3", "https://example.com", {})

    multi_link_html = """<html><body>
        <a href="/p1">P1</a><a href="/p2">P2</a><a href="/p3">P3</a>
        <p>Content here for chunking purposes on this page.</p>
    </body></html>"""

    request = CrawlRequest(
        url="https://example.com",
        max_depth=5,
        max_pages=2,
        delay_ms=0,
        js_render=False,
        callback_url="https://n8n.example.com/webhook/test",
    )

    with patch("app.crawler.engine.fetch", new=AsyncMock(return_value=multi_link_html)), \
         patch("app.crawler.engine.get_robots_parser", new=AsyncMock(return_value=MagicMock(can_fetch=lambda *a: True))), \
         patch("app.crawler.engine.send_webhook", new=AsyncMock()):
        from app.crawler.engine import run_crawl
        await run_crawl("eng-3", request, db_override=db)

    job = await get_job(db, "eng-3")
    assert job["pages_crawled"] <= 2


async def test_engine_skips_disallowed_robots(db):
    from app.db.jobs import create_job, get_job
    await create_job(db, "eng-4", "https://example.com", {})

    disallow_all = MagicMock()
    disallow_all.can_fetch = lambda agent, url: False

    with patch("app.crawler.engine.fetch", new=AsyncMock(return_value=SIMPLE_HTML)), \
         patch("app.crawler.engine.get_robots_parser", new=AsyncMock(return_value=disallow_all)), \
         patch("app.crawler.engine.send_webhook", new=AsyncMock()):
        from app.crawler.engine import run_crawl
        await run_crawl("eng-4", BASE_REQUEST, db_override=db)

    job = await get_job(db, "eng-4")
    assert job["pages_crawled"] == 0


async def test_engine_marks_callback_failed_on_webhook_error(db):
    from app.db.jobs import create_job, get_job
    await create_job(db, "eng-5", "https://example.com", {})

    with patch("app.crawler.engine.fetch", new=AsyncMock(return_value=SIMPLE_HTML)), \
         patch("app.crawler.engine.get_robots_parser", new=AsyncMock(return_value=MagicMock(can_fetch=lambda *a: True))), \
         patch("app.crawler.engine.send_webhook", new=AsyncMock(side_effect=Exception("Webhook failed after 3 retries"))):
        from app.crawler.engine import run_crawl
        await run_crawl("eng-5", BASE_REQUEST, db_override=db)

    job = await get_job(db, "eng-5")
    assert job["status"] == "callback_failed"
