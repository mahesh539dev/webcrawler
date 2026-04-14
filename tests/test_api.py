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
