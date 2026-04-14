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

    async with httpx.AsyncClient(timeout=30.0) as client:
        for attempt, delay in enumerate(_RETRY_DELAYS, start=1):
            try:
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