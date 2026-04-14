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
