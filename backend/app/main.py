from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.database import init_db, make_engine, make_session_factory
from app.routers import auth, host, public
from app.seed import seed_if_empty
from app.services.maintenance import expire_stale_called_tickets
from app.services.whatsapp import AllowAllWhatsAppChecker, HttpWhatsAppChecker

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)
    SessionLocal = make_session_factory(engine)

    async def _no_show_loop() -> None:
        while True:
            await asyncio.sleep(30)
            db = SessionLocal()
            try:
                expire_stale_called_tickets(db, settings.call_timeout_seconds)
            finally:
                db.close()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db(engine)
        db = SessionLocal()
        try:
            seed_if_empty(db, settings)
        finally:
            db.close()
        if settings.secret_key == "change-me-in-production":
            logger.warning("SECRET_KEY is the development default; set a real secret before deploying")
        task = asyncio.create_task(_no_show_loop())
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        engine.dispose()

    application = FastAPI(title="Waitlist", version="0.1.0", lifespan=lifespan)
    application.state.settings = settings
    application.state.engine = engine
    application.state.SessionLocal = SessionLocal
    application.state.whatsapp_checker = (
        HttpWhatsAppChecker() if settings.whatsapp_check_enabled else AllowAllWhatsAppChecker()
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(auth.router)
    application.include_router(public.router)
    application.include_router(host.router)

    @application.get("/health")
    def health() -> dict:
        return {"ok": True}

    return application


app = create_app()
