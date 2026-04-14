import uuid
from typing import List

import tiktoken

from app.api.models import ChunkData

CHUNK_SIZE = 500
OVERLAP = 50
_enc = tiktoken.get_encoding("cl100k_base")


def chunk_text(
    text: str,
    url: str,
    title: str,
    description: str,
    headings: List[str],
) -> List[ChunkData]:
    if not text.strip():
        return []

    tokens = _enc.encode(text)
    chunks: List[ChunkData] = []
    start = 0
    chunk_index = 0

    while start < len(tokens):
        end = min(start + CHUNK_SIZE, len(tokens))
        chunk_tokens = tokens[start:end]
        chunks.append(
            ChunkData(
                chunk_id=str(uuid.uuid4()),
                url=url,
                title=title,
                description=description,
                headings=headings,
                text=_enc.decode(chunk_tokens),
                chunk_index=chunk_index,
                token_count=len(chunk_tokens),
            )
        )
        if end == len(tokens):
            break
        start += CHUNK_SIZE - OVERLAP
        chunk_index += 1

    return chunks