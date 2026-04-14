# Web Crawler Design Spec
**Date:** 2026-04-14
**Status:** Approved

---

## Overview

A Python-based async web crawler exposed as a FastAPI HTTP service, designed to integrate with n8n workflows. Given a seed URL and configuration, it crawls all publicly accessible pages within the domain, extracts text and metadata, chunks the content for vector DB ingestion, and POSTs results back to an n8n webhook when complete. Jobs and results are persisted in SQLite.

---

## Architecture

### Components

```
n8n
 └─ HTTP Request Node  ──POST /crawl──►  FastAPI (crawler service)
                                              │
                                         Job created in SQLite
                                              │
                                         asyncio crawl loop
                                              │
                                    ┌─────────┴─────────┐
                                    │                   │
                               httpx (static)     Playwright (JS)
                                    │                   │
                                    └─────────┬─────────┘
                                         HTML Parser
                                         (BeautifulSoup)
                                              │
                                         Text Chunker
                                         (~500 tokens, overlap)
                                              │
                                    Results saved to SQLite
                                              │
                                   POST results to n8n webhook
                                              │
                                        n8n Webhook Node
                                              │
                                     Vector DB Node (any)
```

### Containers (docker-compose)

- `crawler` — FastAPI + Playwright + all Python deps
- SQLite lives in a named Docker volume mounted at `./data/` (file: `crawler.db`)

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/crawl` | Submit a crawl job, returns `job_id` |
| `GET` | `/jobs/{job_id}` | Check job status and progress |
| `GET` | `/jobs/{job_id}/results` | Fetch all chunks for a completed job |
| `GET` | `/jobs` | List all jobs with status |

---

## Data Flow & Job Lifecycle

### 1. Submit

n8n POSTs to `/crawl`:

```json
{
  "url": "https://example.com",
  "max_depth": 3,
  "max_pages": 100,
  "delay_ms": 500,
  "url_patterns": ["*/blog/*"],
  "js_render": false,
  "callback_url": "https://n8n.yourdomain.com/webhook/abc123"
}
```

Response:
```json
{ "job_id": "uuid", "status": "queued" }
```

### 2. Crawl Loop (background asyncio task)

1. Fetch page via httpx (static) or Playwright (JS, when `js_render: true`)
2. Respect robots.txt — skip disallowed URLs silently
3. Enforce per-domain rate limit delay
4. Parse HTML with BeautifulSoup — extract title, URL, meta description, headings, body text
5. Filter discovered links: same domain only + optional `url_patterns` whitelist
6. Skip already-visited URLs (checked against SQLite visited set)
7. Chunk body text into ~500 token segments with 50 token overlap
8. Save chunks + metadata to SQLite
9. Enqueue new links, respecting `max_depth` and `max_pages` limits
10. Repeat until queue is empty or limits are hit

### 3. Callback

When the crawl completes, POST to `callback_url`:

```json
{
  "job_id": "uuid",
  "status": "completed",
  "pages_crawled": 42,
  "chunks": [
    {
      "chunk_id": "uuid",
      "url": "https://example.com/blog/post-1",
      "title": "Post Title",
      "description": "Meta description",
      "headings": ["H1 text", "H2 text"],
      "text": "chunked body content...",
      "chunk_index": 0,
      "token_count": 487
    }
  ]
}
```

Each chunk contains everything a vector DB embedding node needs: `text` for embedding, all other fields as metadata.

### 4. Persistence

All of the following are stored in SQLite:
- Job records (status, config, timestamps, error messages)
- Visited URLs (per job, to prevent re-crawling)
- All result chunks (queryable via `GET /jobs/{job_id}/results`)

---

## Job Statuses

```
queued → running → completed
                 → failed
                 → callback_failed
```

- `failed` — seed URL unreachable or fatal crawl error
- `callback_failed` — crawl succeeded but n8n webhook could not be reached after 3 retries; results still available via API

---

## Crawl Controls

| Parameter | Description | Default |
|-----------|-------------|---------|
| `max_depth` | Max link depth from seed URL | 5 |
| `max_pages` | Max pages to crawl per job | 200 |
| `delay_ms` | Delay between requests (ms) | 500 |
| `url_patterns` | Optional URL glob whitelist patterns (e.g. `*/blog/*`) | none |
| `js_render` | Use Playwright for JS-rendered pages | false |

Additional guards:
- robots.txt respected for all URLs
- Strict same-domain enforcement (no external links followed)
- Visited URL deduplication prevents infinite loops

---

## Error Handling

### Per-page (non-fatal)
- HTTP 4xx/5xx — log and skip, continue crawl
- Timeout — retry once with backoff, then skip
- Parse error — skip page, record error against URL in SQLite
- Playwright crash — automatic fallback to static fetch

### Job-level (fatal)
- Seed URL unreachable — immediately mark `failed`, callback n8n with error
- Callback URL unreachable — retry 3× with exponential backoff, mark `callback_failed`

---

## Folder Structure

```
web_crawler/
├── app/
│   ├── main.py              # FastAPI app, route registration
│   ├── api/
│   │   ├── routes.py        # POST /crawl, GET /jobs, GET /jobs/{id}
│   │   └── models.py        # Pydantic request/response models
│   ├── crawler/
│   │   ├── engine.py        # asyncio crawl loop, orchestration
│   │   ├── fetcher.py       # httpx (static) + Playwright (JS) fetching
│   │   ├── parser.py        # BeautifulSoup HTML parsing, metadata extraction
│   │   ├── chunker.py       # text chunking (~500 tokens, overlap)
│   │   ├── robots.py        # robots.txt fetching + rule enforcement
│   │   └── rate_limiter.py  # per-domain delay enforcement
│   ├── db/
│   │   ├── database.py      # SQLite connection, table init
│   │   ├── jobs.py          # job CRUD operations
│   │   └── chunks.py        # chunk storage + retrieval
│   └── webhook.py           # POST results back to n8n callback URL
├── data/                    # Docker volume mount — SQLite lives here
│   └── crawler.db
├── docs/
│   └── superpowers/
│       └── specs/
├── tests/
│   ├── test_api.py
│   ├── test_crawler.py
│   └── test_chunker.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── CLAUDE.md
└── .env.example
```

---

## Environment Variables

```env
MAX_CONCURRENT_CRAWLS=3        # max number of simultaneous crawl jobs
DEFAULT_MAX_PAGES=200
DEFAULT_MAX_DEPTH=5
DEFAULT_DELAY_MS=500
LOG_LEVEL=INFO
```

---

## Tech Stack

| Concern | Library |
|---------|---------|
| HTTP API | FastAPI + Uvicorn |
| Static fetching | httpx (async) |
| JS rendering | Playwright (async) |
| HTML parsing | BeautifulSoup4 |
| Text chunking | tiktoken (token counting) |
| Database | SQLite via aiosqlite |
| Validation | Pydantic v2 |
| Webhook delivery | httpx (async) |
| Containerisation | Docker + docker-compose |

---

## Docker Compose Setup

The `docker-compose.yml` will define the full local stack:

```yaml
services:
  crawler:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data      # SQLite persistence
    env_file:
      - .env
    restart: unless-stopped
```

**Key decisions:**
- Single service — no Redis, no separate DB container
- `./data` bind-mounted so `crawler.db` survives container restarts
- Port `8000` exposed for n8n HTTP Request nodes to call
- `.env` file drives all runtime config

The `Dockerfile` will use a Python slim base image, install Playwright's Chromium browser (for JS rendering), and run Uvicorn as the entrypoint.

---

## n8n Integration Pattern

```
[Webhook Trigger or Schedule] 
  → [HTTP Request: POST /crawl] 
  → (job runs in background)
  → [Webhook Node receives callback]
  → [Split chunks into items]
  → [Vector DB Node: embed + upsert]
```

The `chunks` array in the callback maps directly to n8n's item-per-chunk pattern. Each item has `text` for embedding and metadata fields for the vector DB payload.
