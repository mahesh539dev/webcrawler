import pytest
import pytest_asyncio
import aiosqlite

@pytest_asyncio.fixture
async def db():
    """In-memory SQLite DB for tests."""
    async with aiosqlite.connect(":memory:") as conn:
        conn.row_factory = aiosqlite.Row
        from app.db.database import _create_tables
        await _create_tables(conn)
        yield conn
