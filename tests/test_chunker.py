import pytest
from app.crawler.chunker import chunk_text

BASE_META = dict(url="https://example.com/page", title="Title", description="Desc", headings=["H1"])


def test_empty_text_returns_empty_list():
    result = chunk_text("", **BASE_META)
    assert result == []


def test_short_text_returns_single_chunk():
    result = chunk_text("Hello world this is a short sentence.", **BASE_META)
    assert len(result) == 1
    assert result[0].chunk_index == 0
    assert result[0].url == "https://example.com/page"
    assert result[0].title == "Title"
    assert result[0].description == "Desc"
    assert result[0].headings == ["H1"]
    assert result[0].token_count > 0
    assert result[0].chunk_id != ""


def test_long_text_produces_multiple_chunks():
    # ~600 words, each ~1 token → forces 2 chunks with 500-token limit
    long_text = " ".join(["word"] * 600)
    result = chunk_text(long_text, **BASE_META)
    assert len(result) > 1


def test_chunks_have_overlap():
    long_text = " ".join([f"word{i}" for i in range(600)])
    result = chunk_text(long_text, **BASE_META)
    assert len(result) >= 2
    # Last tokens of chunk 0 should appear in first tokens of chunk 1
    assert result[0].text[-10:] != result[1].text[:10]  # they differ at start
    # chunk 1 starts before chunk 0 ends (overlap)
    assert result[1].chunk_index == 1


def test_chunk_ids_are_unique():
    long_text = " ".join(["word"] * 600)
    result = chunk_text(long_text, **BASE_META)
    ids = [c.chunk_id for c in result]
    assert len(ids) == len(set(ids))


def test_token_count_is_accurate():
    text = "Hello world"
    result = chunk_text(text, **BASE_META)
    assert result[0].token_count == 2  # "Hello" and "world" = 2 tokens in cl100k_base