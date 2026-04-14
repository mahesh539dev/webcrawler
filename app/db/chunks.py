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
