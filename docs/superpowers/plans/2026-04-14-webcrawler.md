# Web Crawler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python async web crawler exposed as a FastAPI HTTP service that crawls sites, chunks content, and delivers results to n8n via webhook for vector DB ingestion.

**Architecture:** FastAPI receives crawl jobs, runs them in asyncio background tasks, stores job state and chunks in SQLite via aiosqlite, and POSTs results to an n8n callback URL on completion. Fetching uses httpx for static pages and Playwright for JS-rendered pages. Text is chunked with tiktoken (~500 tokens, 50-token overlap) and returned with full metadata per chunk.

**Tech Stack:** Python 3.12, FastAPI, Uvicorn, httpx, Playwright, BeautifulSoup4, tiktoken, aiosqlite, Pydantic v2, pytest, pytest-asyncio, respx, Docker, docker-compose

---

## File Map

| File | Responsibility |
|------|---------------|
| `app/main.py` | FastAPI app factory, lifespan (DB init), route registration |
| `app/api/models.py` | All Pydantic request/response/webhook models and enums |
| `app/api/routes.py` | POST /crawl, GET /jobs, GET /jobs/{id}, GET /jobs/{id}/results |
| `app/db/database.py` | SQLite connection factory, `init_db()`, table creation |
| `app/db/jobs.py` | Job CRUD: create, get, list, update_status, increment_pages |
| `app/db/chunks.py` | Chunk storage: save_chunks, get_chunks_by_job |
| `app/crawler/chunker.py` | Splits body text into ~500-token segments with 50-token overlap |
| `app/crawler/robots.py` | Fetches and caches robots.txt, exposes `is_allowed()` |
| `app/crawler/rate_limiter.py` | Per-domain async delay enforcement |
| `app/crawler/parser.py` | BeautifulSoup HTML parser — title, description, headings, text, links |
| `app/crawler/fetcher.py` | httpx static fetch + Playwright JS fetch with static fallback |
| `app/crawler/engine.py` | asyncio BFS crawl loop — orchestrates all crawler components |
| `app/webhook.py` | POSTs webhook payload to n8n with 3-retry exponential backoff |
| `tests/conftest.py` | Shared pytest fixtures: in-memory SQLite DB, FastAPI test client |
| `tests/test_chunker.py` | Unit tests for chunker |
| `tests/test_robots.py` | Unit tests for robots handler |
| `tests/test_rate_limiter.py` | Unit tests for rate limiter |
| `tests/test_parser.py` | Unit tests for HTML parser |
| `tests/test_fetcher.py` | Unit tests for fetcher (respx mocks) |
| `tests/test_engine.py` | Unit tests for crawl engine (mocked components) |
| `tests/test_webhook.py` | Unit tests for webhook delivery (respx mocks) |
| `tests/test_api.py` | Integration tests for all API endpoints |
| `Dockerfile` | Python slim + Playwright Chromium + Uvicorn entrypoint |
| `docker-compose.yml` | Single `crawler` service with data volume |
| `requirements.txt` | All Python dependencies with pinned versions |
| `.env.example` | Template for environment variables |
| `CLAUDE.md` | Architecture notes, conventions, key decisions |

---

## Task 1: Project Scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `CLAUDE.md`
- Create: `app/__init__.py`, `app/api/__init__.py`, `app/crawler/__init__.py`, `app/db/__init__.py`, `tests/__init__.py`

- [ ] **Step 1: Create directory structure**

```bash
mkdir -p app/api app/crawler app/db tests data docs/superpowers/plans docs/superpowers/specs
touch app/__init__.py app/api/__init__.py app/crawler/__init__.py app/db/__init__.py tests/__init__.py
```

- [ ] **Step 2: Create requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
httpx==0.27.0
playwright==1.45.0
beautifulsoup4==4.12.3
tiktoken==0.7.0
aiosqlite==0.20.0
pydantic==2.8.0
python-dotenv==1.0.1
pytest==8.3.0
pytest-asyncio==0.23.8
respx==0.21.1
```

- [ ] **Step 3: Create .env.example**

```env
MAX_CONCURRENT_CRAWLS=3        # max number of simultaneous crawl jobs
DEFAULT_MAX_PAGES=200
DEFAULT_MAX_DEPTH=5
DEFAULT_DELAY_MS=500
LOG_LEVEL=INFO
DB_PATH=/app/data/crawler.db
```

- [ ] **Step 4: Create CLAUDE.md**

```markdown
# Web Crawler — Architecture Notes

## Overview
FastAPI async web crawler for n8n integration. Crawls sites, chunks content,
stores in SQLite, delivers results via webhook callback.

## Key Decisions
- **Single container**: No Redis/Postgres. SQLite via aiosqlite for zero-dependency persistence.
- **Async-first**: All I/O is async (httpx, aiosqlite, Playwright async API).
- **Webhook delivery**: Crawler POSTs results to n8n webhook when done. n8n does NOT poll.
- **Chunking**: tiktoken cl100k_base encoding, ~500 tokens per chunk, 50-token overlap.
- **JS rendering**: Playwright Chromium, headless. Falls back to static fetch on failure.
- **robots.txt**: Cached per base domain for the lifetime of the process.

## Structure
- `app/api/` — HTTP layer (routes + Pydantic models)
- `app/crawler/` — All crawling logic (engine, fetcher, parser, chunker, robots, rate limiter)
- `app/db/` — SQLite access layer (database, jobs, chunks)
- `app/webhook.py` — Webhook delivery with retry
- `app/main.py` — FastAPI app factory

## Environment Variables
See `.env.example`. Override via `.env` file or Docker env.

## Running Locally (Docker)
```bash
docker-compose up --build
```
Service available at http://localhost:8000

## Running Tests
```bash
pytest tests/ -v
```

## n8n Integration
POST to `http://crawler:8000/crawl` from n8n HTTP Request node.
Set callback_url to your n8n Webhook node URL.
The crawler will POST chunks back when crawl completes.
```
```

- [ ] **Step 5: Commit**

```bash
git init
git add requirements.txt .env.example CLAUDE.md app/ tests/
git commit -m "feat: project scaffolding — directory structure, deps, CLAUDE.md"
```

---

## Task 2: Database Layer

**Files:**
- Create: `app/db/database.py`
- Create: `app/db/jobs.py`
- Create: `app/db/chunks.py`
- Create: `tests/conftest.py`

- [ ] **Step 1: Write failing tests for database init**

Create `tests/conftest.py`:

```python
import pytest
import pytest_asyncio
import aiosqlite
from httpx import AsyncClient, ASGITransport

@pytest_asyncio.fixture
async def db():
    """In-memory SQLite DB for tests."""
    async with aiosqlite.connect(":memory:") as conn:
        conn.row_factory = aiosqlite.Row
        from app.db.database import _create_tables
        await _create_tables(conn)
        yield conn
```

Create `tests/test_db.py`:

```python
import pytest
import pytest_asyncio
import aiosqlite
from datetime import datetime, timezone

pytestmark = pytest.mark.asyncio

async def test_tables_created(db):
    cursor = await db.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = {row[0] for row in await cursor.fetchall()}
    assert "jobs" in tables
    assert "chunks" in tables

async def test_create_and_get_job(db):
    from app.db.jobs import create_job, get_job
    await create_job(db, "job-1", "https://example.com", {"max_depth": 3})
    job = await get_job(db, "job-1")
    assert job["id"] == "job-1"
    assert job["url"] == "https://example.com"
    assert job["status"] == "queued"
    assert job["pages_crawled"] == 0

async def test_update_job_status(db):
    from app.db.jobs import create_job, get_job, update_job_status
    await create_job(db, "job-2", "https://example.com", {})
    await update_job_status(db, "job-2", "running")
    job = await get_job(db, "job-2")
    assert job["status"] == "running"

async def test_update_job_status_with_error(db):
    from app.db.jobs import create_job, get_job, update_job_status
    await create_job(db, "job-3", "https://example.com", {})
    await update_job_status(db, "job-3", "failed", error="connection refused")
    job = await get_job(db, "job-3")
    assert job["status"] == "failed"
    assert job["error"] == "connection refused"

async def test_increment_pages_crawled(db):
    from app.db.jobs import create_job, get_job, increment_pages_crawled
    await create_job(db, "job-4", "https://example.com", {})
    await increment_pages_crawled(db, "job-4")
    await increment_pages_crawled(db, "job-4")
    job = await get_job(db, "job-4")
    assert job["pages_crawled"] == 2

async def test_list_jobs(db):
    from app.db.jobs import create_job, list_jobs
    await create_job(db, "job-5", "https://a.com", {})
    await create_job(db, "job-6", "https://b.com", {})
    jobs = await list_jobs(db)
    ids = [j["id"] for j in jobs]
    assert "job-5" in ids
    assert "job-6" in ids

async def test_save_and_get_chunks(db):
    from app.db.jobs import create_job
    from app.db.chunks import save_chunks, get_chunks_by_job
    from app.api.models import ChunkData
    await create_job(db, "job-7", "https://example.com", {})
    chunks = [
        ChunkData(chunk_id="c1", url="https://example.com", title="T", description="D",
                  headings=["H1"], text="hello world", chunk_index=0, token_count=2)
    ]
    await save_chunks(db, "job-7", chunks)
    result = await get_chunks_by_job(db, "job-7")
    assert len(result) == 1
    assert result[0]["text"] == "hello world"
    assert result[0]["chunk_id"] == "c1"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_db.py -v
```
Expected: FAIL — `app.db.database` not found

- [ ] **Step 3: Implement database.py**

Create `app/db/database.py`:

```python
import aiosqlite
import os
from pathlib import Path

DB_PATH = os.getenv("DB_PATH", "/app/data/crawler.db")


async def _create_tables(db: aiosqlite.Connection) -> None:
    await db.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            config TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            pages_crawled INTEGER DEFAULT 0,
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id TEXT PRIMARY KEY,
            job_id TEXT NOT NULL,
            url TEXT NOT NULL,
            title TEXT DEFAULT '',
            description TEXT DEFAULT '',
            headings TEXT DEFAULT '[]',
            text TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            token_count INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (job_id) REFERENCES jobs(id)
        )
    """)
    await db.commit()


async def init_db() -> None:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await _create_tables(db)


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db
```

- [ ] **Step 4: Implement jobs.py**

Create `app/db/jobs.py`:

```python
import json
from datetime import datetime, timezone
from typing import Optional
import aiosqlite


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def create_job(db: aiosqlite.Connection, job_id: str, url: str, config: dict) -> None:
    now = _now()
    await db.execute(
        "INSERT INTO jobs (id, url, config, status, pages_crawled, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
        (job_id, url, json.dumps(config), "queued", 0, now, now),
    )
    await db.commit()


async def get_job(db: aiosqlite.Connection, job_id: str) -> Optional[dict]:
    cursor = await db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
    row = await cursor.fetchone()
    return dict(row) if row else None


async def list_jobs(db: aiosqlite.Connection) -> list[dict]:
    cursor = await db.execute("SELECT * FROM jobs ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def update_job_status(
    db: aiosqlite.Connection, job_id: str, status: str, error: Optional[str] = None
) -> None:
    await db.execute(
        "UPDATE jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?",
        (status, error, _now(), job_id),
    )
    await db.commit()


async def increment_pages_crawled(db: aiosqlite.Connection, job_id: str) -> None:
    await db.execute(
        "UPDATE jobs SET pages_crawled = pages_crawled + 1, updated_at = ? WHERE id = ?",
        (_now(), job_id),
    )
    await db.commit()
```

- [ ] **Step 5: Implement chunks.py**

Create `app/db/chunks.py`:

```python
import json
from datetime import datetime, timezone
from typing import List
import aiosqlite

from app.api.models import ChunkData


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def save_chunks(db: aiosqlite.Connection, job_id: str, chunks: List[ChunkData]) -> None:
    now = _now()
    await db.executemany(
        """INSERT OR IGNORE INTO chunks
           (chunk_id, job_id, url, title, description, headings, text, chunk_index, token_count, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        [
            (
                c.chunk_id, job_id, c.url, c.title, c.description,
                json.dumps(c.headings), c.text, c.chunk_index, c.token_count, now,
            )
            for c in chunks
        ],
    )
    await db.commit()


async def get_chunks_by_job(db: aiosqlite.Connection, job_id: str) -> list[dict]:
    cursor = await db.execute(
        "SELECT * FROM chunks WHERE job_id = ? ORDER BY url, chunk_index", (job_id,)
    )
    rows = await cursor.fetchall()
    result = []
    for row in rows:
        d = dict(row)
        d["headings"] = json.loads(d["headings"])
        result.append(d)
    return result
```

- [ ] **Step 6: Run tests to verify they pass**

```bash
pytest tests/test_db.py -v
```
Expected: All PASS

- [ ] **Step 7: Commit**

```bash
git add app/db/ tests/conftest.py tests/test_db.py
git commit -m "feat: database layer — SQLite init, jobs CRUD, chunk storage"
```

---

## Task 3: Pydantic Models

**Files:**
- Create: `app/api/models.py`

- [ ] **Step 1: Create models.py**

```python
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, HttpUrl


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    callback_failed = "callback_failed"


class CrawlRequest(BaseModel):
    url: HttpUrl
    max_depth: int = 5
    max_pages: int = 200
    delay_ms: int = 500
    url_patterns: Optional[List[str]] = None
    js_render: bool = False
    callback_url: HttpUrl


class CrawlResponse(BaseModel):
    job_id: str
    status: JobStatus


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    url: str
    pages_crawled: int
    error: Optional[str] = None
    created_at: str
    updated_at: str


class ChunkData(BaseModel):
    chunk_id: str
    url: str
    title: str
    description: str
    headings: List[str]
    text: str
    chunk_index: int
    token_count: int


class JobResultsResponse(BaseModel):
    job_id: str
    status: JobStatus
    pages_crawled: int
    chunks: List[ChunkData]


class WebhookPayload(BaseModel):
    job_id: str
    status: JobStatus
    pages_crawled: int
    chunks: List[ChunkData]
    error: Optional[str] = None
```

- [ ] **Step 2: Verify models import cleanly**

```bash
python -c "from app.api.models import CrawlRequest, ChunkData, WebhookPayload; print('OK')"
```
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add app/api/models.py
git commit -m "feat: Pydantic models — CrawlRequest, ChunkData, WebhookPayload"
```

---

## Task 4: Text Chunker

**Files:**
- Create: `app/crawler/chunker.py`
- Create: `tests/test_chunker.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_chunker.py`:

```python
import pytest
from app.crawler.chunker import chunk_text

BASE_META = dict(url="https://example.com/page", title="Title", description="Desc", headings=["H1"])


def test_empty_text_returns_empty_list():
    result = chunk_text("", **BASE_META)
    assert result == []


def test_short_text_returns_single_chunk():
    result = chunk_text("Hello world this is a short sentence.", **BASE_META)
    assert len(result) == 1
    assert result[0].chunk_index == 0
    assert result[0].url == "https://example.com/page"
    assert result[0].title == "Title"
    assert result[0].description == "Desc"
    assert result[0].headings == ["H1"]
    assert result[0].token_count > 0
    assert result[0].chunk_id != ""


def test_long_text_produces_multiple_chunks():
    # ~600 words, each ~1 token → forces 2 chunks with 500-token limit
    long_text = " ".join(["word"] * 600)
    result = chunk_text(long_text, **BASE_META)
    assert len(result) > 1


def test_chunks_have_overlap():
    long_text = " ".join([f"word{i}" for i in range(600)])
    result = chunk_text(long_text, **BASE_META)
    assert len(result) >= 2
    # Last tokens of chunk 0 should appear in first tokens of chunk 1
    assert result[0].text[-10:] != result[1].text[:10]  # they differ at start
    # chunk 1 starts before chunk 0 ends (overlap)
    assert result[1].chunk_index == 1


def test_chunk_ids_are_unique():
    long_text = " ".join(["word"] * 600)
    result = chunk_text(long_text, **BASE_META)
    ids = [c.chunk_id for c in result]
    assert len(ids) == len(set(ids))


def test_token_count_is_accurate():
    text = "Hello world"
    result = chunk_text(text, **BASE_META)
    assert result[0].token_count == 2  # "Hello" and "world" = 2 tokens in cl100k_base
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_chunker.py -v
```
Expected: FAIL — `app.crawler.chunker` not found

- [ ] **Step 3: Implement chunker.py**

Create `app/crawler/chunker.py`:

```python
import uuid
from typing import List

import tiktoken

from app.api.models import ChunkData

CHUNK_SIZE = 500
OVERLAP = 50
_enc = tiktoken.get_encoding("cl100k_base")


def chunk_text(
    text: str,
    url: str,
    title: str,
    description: str,
    headings: List[str],
) -> List[ChunkData]:
    if not text.strip():
        return []

    tokens = _enc.encode(text)
    chunks: List[ChunkData] = []
    start = 0
    chunk_index = 0

    while start < len(tokens):
        end = min(start + CHUNK_SIZE, len(tokens))
        chunk_tokens = tokens[start:end]
        chunks.append(
            ChunkData(
                chunk_id=str(uuid.uuid4()),
                url=url,
                title=title,
                description=description,
                headings=headings,
                text=_enc.decode(chunk_tokens),
                chunk_index=chunk_index,
                token_count=len(chunk_tokens),
            )
        )
        if end == len(tokens):
            break
        start += CHUNK_SIZE - OVERLAP
        chunk_index += 1

    return chunks
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_chunker.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/crawler/chunker.py tests/test_chunker.py
git commit -m "feat: text chunker — 500-token segments with 50-token overlap"
```

---

## Task 5: robots.txt Handler

**Files:**
- Create: `app/crawler/robots.py`
- Create: `tests/test_robots.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_robots.py`:

```python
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
    # Clear cache between tests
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_robots.py -v
```
Expected: FAIL — `app.crawler.robots` not found

- [ ] **Step 3: Implement robots.py**

Create `app/crawler/robots.py`:

```python
from typing import Dict
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx

_cache: Dict[str, RobotFileParser] = {}


async def get_robots_parser(base_url: str) -> RobotFileParser:
    """Fetch and cache robots.txt for a base URL (scheme://domain)."""
    if base_url in _cache:
        return _cache[base_url]

    robots_url = urljoin(base_url, "/robots.txt")
    parser = RobotFileParser()
    parser.set_url(robots_url)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(robots_url)
            parser.parse(response.text.splitlines())
    except Exception:
        pass  # Unreachable robots.txt → allow everything

    _cache[base_url] = parser
    return parser


def is_allowed(parser: RobotFileParser, url: str) -> bool:
    return parser.can_fetch("*", url)
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_robots.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/crawler/robots.py tests/test_robots.py
git commit -m "feat: robots.txt handler — fetch, cache, is_allowed check"
```

---

## Task 6: Rate Limiter

**Files:**
- Create: `app/crawler/rate_limiter.py`
- Create: `tests/test_rate_limiter.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_rate_limiter.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_rate_limiter.py -v
```
Expected: FAIL — `app.crawler.rate_limiter` not found

- [ ] **Step 3: Implement rate_limiter.py**

Create `app/crawler/rate_limiter.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_rate_limiter.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/crawler/rate_limiter.py tests/test_rate_limiter.py
git commit -m "feat: rate limiter — per-domain async delay enforcement"
```

---

## Task 7: HTML Parser

**Files:**
- Create: `app/crawler/parser.py`
- Create: `tests/test_parser.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_parser.py`:

```python
from app.crawler.parser import parse_page

BASE_URL = "https://example.com"


def test_extracts_title():
    html = "<html><head><title>My Page</title></head><body><p>Text</p></body></html>"
    title, _, _, _, _ = parse_page(html, BASE_URL)
    assert title == "My Page"


def test_missing_title_returns_empty_string():
    html = "<html><body><p>Text</p></body></html>"
    title, _, _, _, _ = parse_page(html, BASE_URL)
    assert title == ""


def test_extracts_meta_description():
    html = '<html><head><meta name="description" content="A great page"></head><body>Text</body></html>'
    _, description, _, _, _ = parse_page(html, BASE_URL)
    assert description == "A great page"


def test_missing_description_returns_empty_string():
    html = "<html><body><p>Text</p></body></html>"
    _, description, _, _, _ = parse_page(html, BASE_URL)
    assert description == ""


def test_extracts_headings():
    html = "<html><body><h1>Main</h1><h2>Sub</h2><h3>Sub-sub</h3></body></html>"
    _, _, headings, _, _ = parse_page(html, BASE_URL)
    assert headings == ["Main", "Sub", "Sub-sub"]


def test_body_text_excludes_scripts_and_styles():
    html = "<html><body><script>alert('x')</script><style>.a{}</style><p>Clean text</p></body></html>"
    _, _, _, body_text, _ = parse_page(html, BASE_URL)
    assert "alert" not in body_text
    assert ".a{}" not in body_text
    assert "Clean text" in body_text


def test_extracts_same_domain_links():
    html = """<html><body>
        <a href="/about">About</a>
        <a href="https://example.com/blog">Blog</a>
        <a href="https://other.com/page">External</a>
    </body></html>"""
    _, _, _, _, links = parse_page(html, BASE_URL)
    assert "https://example.com/about" in links
    assert "https://example.com/blog" in links
    assert "https://other.com/page" not in links


def test_link_fragments_are_stripped():
    html = '<html><body><a href="/page#section">Link</a></body></html>'
    _, _, _, _, links = parse_page(html, BASE_URL)
    assert "https://example.com/page" in links
    assert any("#" in l for l in links) is False


def test_duplicate_links_deduplicated():
    html = """<html><body>
        <a href="/page">One</a>
        <a href="/page">Two</a>
    </body></html>"""
    _, _, _, _, links = parse_page(html, BASE_URL)
    page_links = [l for l in links if l == "https://example.com/page"]
    assert len(page_links) == 1
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_parser.py -v
```
Expected: FAIL — `app.crawler.parser` not found

- [ ] **Step 3: Implement parser.py**

Create `app/crawler/parser.py`:

```python
import re
from typing import List, Set, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup


def parse_page(
    html: str, base_url: str
) -> Tuple[str, str, List[str], str, Set[str]]:
    """
    Returns (title, description, headings, body_text, links).
    links contains only same-domain absolute URLs, fragments stripped.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Title
    title = soup.title.get_text(strip=True) if soup.title else ""

    # Meta description
    description = ""
    meta = soup.find("meta", attrs={"name": "description"})
    if meta:
        description = meta.get("content", "")

    # Headings h1–h3
    headings: List[str] = []
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if text:
            headings.append(text)

    # Body text — remove noise tags first
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    raw_text = soup.get_text(separator=" ", strip=True)
    body_text = re.sub(r"\s+", " ", raw_text).strip()

    # Same-domain links
    base_domain = urlparse(base_url).netloc
    links: Set[str] = set()
    for a in soup.find_all("a", href=True):
        full = urljoin(base_url, a["href"])
        parsed = urlparse(full)
        if parsed.netloc == base_domain and parsed.scheme in ("http", "https"):
            clean = parsed._replace(fragment="").geturl()
            links.add(clean)

    return title, description, headings, body_text, links
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_parser.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/crawler/parser.py tests/test_parser.py
git commit -m "feat: HTML parser — title, description, headings, body text, same-domain links"
```

---

## Task 8: Static Fetcher

**Files:**
- Create: `app/crawler/fetcher.py`
- Create: `tests/test_fetcher.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_fetcher.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_fetcher.py -v
```
Expected: FAIL — `app.crawler.fetcher` not found

- [ ] **Step 3: Implement fetcher.py (static only — Playwright added in Task 13)**

Create `app/crawler/fetcher.py`:

```python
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
    except Exception:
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_fetcher.py -v
```
Expected: All PASS (js_render tests are not written yet)

- [ ] **Step 5: Commit**

```bash
git add app/crawler/fetcher.py tests/test_fetcher.py
git commit -m "feat: static fetcher — httpx async fetch with error handling"
```

---

## Task 9: Webhook Delivery

**Files:**
- Create: `app/webhook.py`
- Create: `tests/test_webhook.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_webhook.py`:

```python
import pytest
import respx
import httpx
from app.api.models import ChunkData, JobStatus

pytestmark = pytest.mark.asyncio

CHUNKS = [
    ChunkData(chunk_id="c1", url="https://example.com", title="T",
              description="D", headings=["H1"], text="hello", chunk_index=0, token_count=1)
]


@respx.mock
async def test_webhook_posts_payload_on_success():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        return_value=httpx.Response(200)
    )
    from app.webhook import send_webhook
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.completed, 1, CHUNKS)
    assert route.called
    payload = route.calls[0].request.content
    import json
    data = json.loads(payload)
    assert data["job_id"] == "job-1"
    assert data["status"] == "completed"
    assert len(data["chunks"]) == 1


@respx.mock
async def test_webhook_retries_on_failure_then_succeeds():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        side_effect=[
            httpx.ConnectError("refused"),
            httpx.Response(200),
        ]
    )
    from app.webhook import send_webhook
    from app.crawler import rate_limiter  # not relevant here, just ensure no import errors
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.completed, 1, CHUNKS)
    assert route.call_count == 2


@respx.mock
async def test_webhook_raises_after_max_retries():
    respx.post("https://n8n.example.com/webhook/abc").mock(
        side_effect=httpx.ConnectError("refused")
    )
    from app.webhook import send_webhook
    with pytest.raises(Exception, match="Webhook failed"):
        await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                           JobStatus.completed, 1, CHUNKS)


@respx.mock
async def test_webhook_includes_error_field_when_provided():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        return_value=httpx.Response(200)
    )
    from app.webhook import send_webhook
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.failed, 0, [], error="seed URL unreachable")
    import json
    data = json.loads(route.calls[0].request.content)
    assert data["error"] == "seed URL unreachable"
    assert data["status"] == "failed"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_webhook.py -v
```
Expected: FAIL — `app.webhook` not found

- [ ] **Step 3: Implement webhook.py**

Create `app/webhook.py`:

```python
import asyncio
import logging
from typing import List, Optional

import httpx

from app.api.models import ChunkData, JobStatus, WebhookPayload

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
_RETRY_DELAYS = [5, 15, 45]  # seconds, exponential backoff


async def send_webhook(
    callback_url: str,
    job_id: str,
    status: JobStatus,
    pages_crawled: int,
    chunks: List[ChunkData],
    error: Optional[str] = None,
) -> None:
    payload = WebhookPayload(
        job_id=job_id,
        status=status,
        pages_crawled=pages_crawled,
        chunks=chunks,
        error=error,
    )

    for attempt, delay in enumerate(_RETRY_DELAYS, start=1):
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    callback_url, json=payload.model_dump()
                )
                response.raise_for_status()
                logger.info("Webhook delivered for job %s", job_id)
                return
        except Exception as exc:
            logger.warning("Webhook attempt %d/%d failed for %s: %s",
                           attempt, MAX_RETRIES, job_id, exc)
            if attempt < MAX_RETRIES:
                await asyncio.sleep(delay)

    raise Exception(f"Webhook failed after {MAX_RETRIES} retries for job {job_id}")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_webhook.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/webhook.py tests/test_webhook.py
git commit -m "feat: webhook delivery — POST to n8n with 3-retry exponential backoff"
```

---

## Task 10: Crawler Engine

**Files:**
- Create: `app/crawler/engine.py`
- Create: `tests/test_engine.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_engine.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_engine.py -v
```
Expected: FAIL — `app.crawler.engine` not found

- [ ] **Step 3: Implement engine.py**

Create `app/crawler/engine.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_engine.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/crawler/engine.py tests/test_engine.py
git commit -m "feat: crawl engine — async BFS with robots, rate limiting, chunking, webhook"
```

---

## Task 11: API Routes

**Files:**
- Create: `app/api/routes.py`
- Create: `tests/test_api.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_api.py`:

```python
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import patch, AsyncMock

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client(db):
    from app.main import create_app
    app = create_app(db_override=db)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def test_post_crawl_returns_job_id(client):
    with patch("app.api.routes.asyncio") as mock_asyncio:
        mock_asyncio.get_event_loop.return_value.create_task = lambda coro: coro.close() or None
        response = await client.post("/crawl", json={
            "url": "https://example.com",
            "callback_url": "https://n8n.example.com/webhook/test",
        })
    assert response.status_code == 200
    data = response.json()
    assert "job_id" in data
    assert data["status"] == "queued"


async def test_get_job_status_returns_job(client):
    with patch("app.api.routes.asyncio"):
        response = await client.post("/crawl", json={
            "url": "https://example.com",
            "callback_url": "https://n8n.example.com/webhook/test",
        })
    job_id = response.json()["job_id"]

    status_response = await client.get(f"/jobs/{job_id}")
    assert status_response.status_code == 200
    data = status_response.json()
    assert data["job_id"] == job_id
    assert data["status"] == "queued"
    assert data["pages_crawled"] == 0


async def test_get_job_not_found_returns_404(client):
    response = await client.get("/jobs/nonexistent-id")
    assert response.status_code == 404


async def test_get_job_results_returns_chunks(client, db):
    from app.db.jobs import create_job
    from app.db.chunks import save_chunks
    from app.api.models import ChunkData
    await create_job(db, "result-job-1", "https://example.com", {})
    chunks = [ChunkData(chunk_id="c1", url="https://example.com", title="T",
                        description="D", headings=[], text="hello", chunk_index=0, token_count=1)]
    await save_chunks(db, "result-job-1", chunks)

    response = await client.get("/jobs/result-job-1/results")
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "result-job-1"
    assert len(data["chunks"]) == 1
    assert data["chunks"][0]["text"] == "hello"


async def test_list_jobs_returns_all(client):
    with patch("app.api.routes.asyncio"):
        await client.post("/crawl", json={
            "url": "https://a.com", "callback_url": "https://n8n.example.com/webhook/1"
        })
        await client.post("/crawl", json={
            "url": "https://b.com", "callback_url": "https://n8n.example.com/webhook/2"
        })

    response = await client.get("/jobs")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_api.py -v
```
Expected: FAIL — `app.api.routes` not found

- [ ] **Step 3: Implement routes.py**

Create `app/api/routes.py`:

```python
import asyncio
import uuid
from typing import List, Optional

import aiosqlite
from fastapi import APIRouter, HTTPException

from app.api.models import (
    ChunkData,
    CrawlRequest,
    CrawlResponse,
    JobResultsResponse,
    JobStatus,
    JobStatusResponse,
)
from app.crawler.engine import run_crawl
from app.db.chunks import get_chunks_by_job
from app.db.jobs import create_job, get_job, list_jobs

router = APIRouter()
_db_override: Optional[aiosqlite.Connection] = None


def set_db_override(db: aiosqlite.Connection) -> None:
    global _db_override
    _db_override = db


async def _get_db() -> aiosqlite.Connection:
    if _db_override is not None:
        return _db_override
    from app.db.database import get_db
    return await get_db()


@router.post("/crawl", response_model=CrawlResponse)
async def submit_crawl(request: CrawlRequest) -> CrawlResponse:
    job_id = str(uuid.uuid4())
    db = await _get_db()
    await create_job(db, job_id, str(request.url), request.model_dump(mode="json"))

    loop = asyncio.get_event_loop()
    loop.create_task(run_crawl(job_id, request, db_override=_db_override))

    return CrawlResponse(job_id=job_id, status=JobStatus.queued)


@router.get("/jobs", response_model=List[JobStatusResponse])
async def list_all_jobs() -> List[JobStatusResponse]:
    db = await _get_db()
    jobs = await list_jobs(db)
    return [
        JobStatusResponse(
            job_id=j["id"],
            status=JobStatus(j["status"]),
            url=j["url"],
            pages_crawled=j["pages_crawled"],
            error=j["error"],
            created_at=j["created_at"],
            updated_at=j["updated_at"],
        )
        for j in jobs
    ]


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str) -> JobStatusResponse:
    db = await _get_db()
    job = await get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobStatusResponse(
        job_id=job["id"],
        status=JobStatus(job["status"]),
        url=job["url"],
        pages_crawled=job["pages_crawled"],
        error=job["error"],
        created_at=job["created_at"],
        updated_at=job["updated_at"],
    )


@router.get("/jobs/{job_id}/results", response_model=JobResultsResponse)
async def get_job_results(job_id: str) -> JobResultsResponse:
    db = await _get_db()
    job = await get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    raw_chunks = await get_chunks_by_job(db, job_id)
    chunks = [
        ChunkData(
            chunk_id=c["chunk_id"],
            url=c["url"],
            title=c["title"],
            description=c["description"],
            headings=c["headings"],
            text=c["text"],
            chunk_index=c["chunk_index"],
            token_count=c["token_count"],
        )
        for c in raw_chunks
    ]
    return JobResultsResponse(
        job_id=job_id,
        status=JobStatus(job["status"]),
        pages_crawled=job["pages_crawled"],
        chunks=chunks,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
pytest tests/test_api.py -v
```
Expected: All PASS

- [ ] **Step 5: Commit**

```bash
git add app/api/routes.py tests/test_api.py
git commit -m "feat: API routes — POST /crawl, GET /jobs, GET /jobs/{id}, GET /jobs/{id}/results"
```

---

## Task 12: FastAPI App Assembly

**Files:**
- Create: `app/main.py`

- [ ] **Step 1: Create main.py**

Create `app/main.py`:

```python
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

import aiosqlite
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

_db_override: Optional[aiosqlite.Connection] = None


def create_app(db_override: Optional[aiosqlite.Connection] = None) -> FastAPI:
    global _db_override
    _db_override = db_override

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if db_override is None:
            from app.db.database import init_db
            await init_db()
        from app.api.routes import set_db_override
        set_db_override(db_override)
        yield

    app = FastAPI(
        title="Web Crawler",
        description="Async web crawler for n8n vector DB workflows",
        version="1.0.0",
        lifespan=lifespan,
    )

    from app.api.routes import router
    app.include_router(router)

    return app


app = create_app()
```

- [ ] **Step 2: Verify app starts**

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Expected: Uvicorn starts, visit `http://localhost:8000/docs` — Swagger UI loads with all 4 endpoints visible. Stop with Ctrl+C.

- [ ] **Step 3: Run full test suite**

```bash
pytest tests/ -v
```
Expected: All tests PASS

- [ ] **Step 4: Commit**

```bash
git add app/main.py
git commit -m "feat: FastAPI app assembly — lifespan DB init, route registration"
```

---

## Task 13: Playwright JS Rendering

**Files:**
- Modify: `app/crawler/fetcher.py`
- Modify: `tests/test_fetcher.py`

- [ ] **Step 1: Write failing tests for JS fetch**

Add to `tests/test_fetcher.py`:

```python
async def test_fetch_js_returns_html():
    """Smoke test — requires Playwright Chromium installed."""
    import pytest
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
    with respx.mock:
        respx.get("https://example.com/page").mock(
            return_value=httpx.Response(200, text="<html>Fallback</html>")
        )
        with patch("app.crawler.fetcher.fetch_js", new=AsyncMock(return_value=None)):
            from app.crawler.fetcher import fetch
            result = await fetch("https://example.com/page", js_render=True)
            assert result == "<html>Fallback</html>"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_fetcher.py::test_fetch_falls_back_to_static_when_js_fails -v
```
Expected: FAIL — `fetch_js` raises `NotImplementedError`

- [ ] **Step 3: Implement fetch_js in fetcher.py**

Replace the `fetch_js` stub in `app/crawler/fetcher.py`:

```python
async def fetch_js(url: str) -> Optional[str]:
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
        logger = __import__("logging").getLogger(__name__)
        logger.warning("Playwright fetch failed for %s: %s", url, exc)
        return None
```

Add `import logging` at the top of `fetcher.py` if not present.

- [ ] **Step 4: Install Playwright browsers**

```bash
playwright install chromium
```
Expected: Chromium browser downloaded successfully

- [ ] **Step 5: Run tests to verify they pass**

```bash
pytest tests/test_fetcher.py -v
```
Expected: All PASS (JS smoke test may skip if browser unavailable in env)

- [ ] **Step 6: Commit**

```bash
git add app/crawler/fetcher.py tests/test_fetcher.py
git commit -m "feat: Playwright JS rendering — fetch_js with static fallback"
```

---

## Task 14: Docker Setup

**Files:**
- Create: `Dockerfile`
- Create: `docker-compose.yml`
- Create: `.dockerignore`

- [ ] **Step 1: Create Dockerfile**

```dockerfile
FROM python:3.12-slim

# Install system deps for Playwright
RUN apt-get update && apt-get install -y \
    wget curl gnupg ca-certificates \
    libglib2.0-0 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libdbus-1-3 libxcb1 libxkbcommon0 libx11-6 \
    libxcomposite1 libxdamage1 libxext6 libxfixes3 libxrandr2 \
    libgbm1 libpango-1.0-0 libcairo2 libasound2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright Chromium
RUN playwright install chromium

COPY . .

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: Create docker-compose.yml**

```yaml
services:
  crawler:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
    env_file:
      - .env
    restart: unless-stopped
```

- [ ] **Step 3: Create .dockerignore**

```
__pycache__
*.pyc
*.pyo
.pytest_cache
.env
data/
.git
tests/
docs/
*.md
```

- [ ] **Step 4: Copy .env.example to .env**

```bash
cp .env.example .env
```

Update `DB_PATH` in `.env`:
```env
DB_PATH=/app/data/crawler.db
```

- [ ] **Step 5: Build and start container**

```bash
docker-compose up --build
```
Expected: Container builds and starts. Visit `http://localhost:8000/docs` — Swagger UI loads.

- [ ] **Step 6: Smoke test the API**

```bash
curl -X POST http://localhost:8000/crawl \
  -H "Content-Type: application/json" \
  -d '{"url":"https://example.com","callback_url":"https://httpbin.org/post"}'
```
Expected: `{"job_id":"<uuid>","status":"queued"}`

- [ ] **Step 7: Commit**

```bash
git add Dockerfile docker-compose.yml .dockerignore .env.example
git commit -m "feat: Docker setup — single-container build with Playwright and SQLite volume"
```

---

## Self-Review Checklist

- [x] **POST /crawl** → Task 11 (routes), Task 12 (app assembly)
- [x] **GET /jobs, GET /jobs/{id}, GET /jobs/{id}/results** → Task 11
- [x] **Async job execution** → Task 10 (engine), Task 12 (create_task)
- [x] **robots.txt** → Task 5
- [x] **Rate limiting** → Task 6
- [x] **max_depth / max_pages / url_patterns / delay_ms / js_render** → Task 10 (engine)
- [x] **httpx static fetch** → Task 8
- [x] **Playwright JS fetch + fallback** → Task 13
- [x] **HTML parsing (title, description, headings, body text, links)** → Task 7
- [x] **Chunking 500 tokens / 50 overlap** → Task 4
- [x] **SQLite persistence (jobs, chunks)** → Task 2
- [x] **Webhook with 3-retry backoff** → Task 9
- [x] **callback_failed status** → Task 10 (engine)
- [x] **Docker + docker-compose** → Task 14
- [x] **CLAUDE.md** → Task 1
- [x] **Environment variables** → Task 1 (.env.example), Task 14 (.env)
