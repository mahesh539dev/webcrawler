import pytest
import respx
import httpx
from app.api.models import ChunkData, JobStatus

pytestmark = pytest.mark.asyncio

CHUNKS = [
    ChunkData(chunk_id="c1", url="https://example.com", title="T",
              description="D", headings=["H1"], text="hello", chunk_index=0, token_count=1)
]


@respx.mock
async def test_webhook_posts_payload_on_success():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        return_value=httpx.Response(200)
    )
    from app.webhook import send_webhook
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.completed, 1, CHUNKS)
    assert route.called
    payload = route.calls[0].request.content
    import json
    data = json.loads(payload)
    assert data["job_id"] == "job-1"
    assert data["status"] == "completed"
    assert len(data["chunks"]) == 1


@respx.mock
async def test_webhook_retries_on_failure_then_succeeds():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        side_effect=[
            httpx.ConnectError("refused"),
            httpx.Response(200),
        ]
    )
    from app.webhook import send_webhook
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.completed, 1, CHUNKS)
    assert route.call_count == 2


@respx.mock
async def test_webhook_raises_after_max_retries():
    respx.post("https://n8n.example.com/webhook/abc").mock(
        side_effect=httpx.ConnectError("refused")
    )
    from app.webhook import send_webhook
    with pytest.raises(Exception, match="Webhook failed"):
        await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                           JobStatus.completed, 1, CHUNKS)


@respx.mock
async def test_webhook_includes_error_field_when_provided():
    route = respx.post("https://n8n.example.com/webhook/abc").mock(
        return_value=httpx.Response(200)
    )
    from app.webhook import send_webhook
    await send_webhook("https://n8n.example.com/webhook/abc", "job-1",
                       JobStatus.failed, 0, [], error="seed URL unreachable")
    import json
    data = json.loads(route.calls[0].request.content)
    assert data["error"] == "seed URL unreachable"
    assert data["status"] == "failed"