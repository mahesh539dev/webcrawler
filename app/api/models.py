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
