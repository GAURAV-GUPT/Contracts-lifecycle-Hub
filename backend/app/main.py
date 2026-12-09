import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .adapters import Notifier, make_esign, make_storage
from .config import Settings
from .db import Base, make_engine, make_session_factory
from .errors import DomainError
from .routers import auth, contracts, workflow
from .seed import ensure_demo_users

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app(settings: Settings | None = None) -> FastAPI:
    
    settings = settings or Settings()
    app = FastAPI(title="Contract Lifecycle Management API", version="0.1.0")

    engine = make_engine(settings.database_url, serverless=settings.serverless)
    if settings.create_tables_on_startup:
        Base.metadata.create_all(engine)
    session_factory = make_session_factory(engine)
    if settings.seed_demo_users:
        ensure_demo_users(session_factory)

    app.state.settings = settings
    app.state.engine = engine
    app.state.SessionLocal = session_factory
    app.state.storage = make_storage(settings, session_factory)
    app.state.esign = make_esign(settings)
    app.state.notifier = Notifier()

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @app.get("/healthz", tags=["ops"])
    def healthz():
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(contracts.router)
    app.include_router(workflow.router)
    return app
    
app = create_app()
# Run with:  uvicorn app.main:create_app --factory
