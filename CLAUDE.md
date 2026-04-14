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