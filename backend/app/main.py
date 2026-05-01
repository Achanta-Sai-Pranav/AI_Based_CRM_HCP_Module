from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.chat import router as chat_router
from app.api.routes.interactions import router as interactions_router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.models import sqlalchemy_models  # noqa: F401


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Keep local dev simple; production should use migrations in backend/migrations.
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(chat_router, prefix=settings.api_prefix)
    app.include_router(interactions_router, prefix=settings.api_prefix)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "timestamp_utc": datetime.utcnow().isoformat()}

    return app


app = create_app()
