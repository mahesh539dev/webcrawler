You are implementing a Python web crawler project from a fully written spec and implementation plan. Everything you need is already written — do not brainstorm or re-plan. Your job is to execute the plan.

**Project location:** `C:\web_crawler`

**Spec:** `docs/superpowers/specs/2026-04-14-webcrawler-design.md`

**Implementation plan:** `docs/superpowers/plans/2026-04-14-webcrawler.md`

**What you are building:**
A Python async web crawler exposed as a FastAPI HTTP service for use in n8n workflows. It crawls a site via BFS, extracts text + metadata, chunks content into ~500-token segments, stores jobs and chunks in SQLite, and POSTs results to an n8n webhook callback URL when done. Single Docker container, no external services.

**Tech stack:** Python 3.12, FastAPI, Uvicorn, httpx, Playwright, BeautifulSoup4, tiktoken, aiosqlite, Pydantic v2, pytest, pytest-asyncio, respx, Docker, docker-compose

**Your instructions:**
1. Read the implementation plan at `docs/superpowers/plans/2026-04-14-webcrawler.md` in full before doing anything
2. Use the `superpowers:subagent-driven-development` skill to execute the plan task by task
3. Follow TDD strictly — write the failing test first, verify it fails, implement, verify it passes, then commit, exactly as each task describes
4. Do not skip steps, combine tasks, or deviate from the plan
5. All 14 tasks must be completed and all tests must pass before you are done
6. The final deliverable is a working Docker container confirmed with `docker-compose up --build` and a passing `pytest tests/ -v`
