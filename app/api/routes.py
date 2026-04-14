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
