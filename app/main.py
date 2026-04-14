import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

import aiosqlite
from dotenv import load_dotenv
from fastapi import FastAPI

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

_db_override: Optional[aiosqlite.Connection] = None


def create_app(db_override: Optional[aiosqlite.Connection] = None) -> FastAPI:
    from app.api.routes import set_db_override
    set_db_override(db_override)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if db_override is None:
            from app.db.database import init_db
            await init_db()
        yield

    app = FastAPI(
        title="Web Crawler",
        description="Async web crawler for n8n vector DB workflows",
        version="1.0.0",
        lifespan=lifespan,
    )

    from app.api.routes import router
    app.include_router(router)

    return app


app = create_app()
