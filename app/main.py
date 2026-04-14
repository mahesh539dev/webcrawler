from typing import Optional

import aiosqlite
from fastapi import FastAPI

from app.api.routes import router, set_db_override


def create_app(db_override: Optional[aiosqlite.Connection] = None) -> FastAPI:
    app = FastAPI(title="Web Crawler API")
    app.include_router(router)

    if db_override is not None:
        set_db_override(db_override)

    return app
