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
