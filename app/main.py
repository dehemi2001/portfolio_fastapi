from contextlib import asynccontextmanager

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from app.config import BASE_DIR, settings
from app.database import SessionLocal, engine
from app.file_utils import ensure_media_dirs
from app.routers.admin import router as admin_router
from app.routers.api import router as api_router
from app.routers.web import router as web_router
from app.seed import seed_if_empty


def _ensure_database_initialized() -> None:
    """
    If the database has not been initialized yet (fresh SQLite or PostgreSQL DB),
    run Alembic migrations to head so schema and alembic_version are in sync.
    """
    inspector = inspect(engine)
    if not inspector.has_table("alembic_version") and not inspector.has_table("users"):
        alembic_cfg = Config(str(BASE_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
        command.upgrade(alembic_cfg, "head")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_media_dirs()
    _ensure_database_initialized()
    db = SessionLocal()
    try:
        seed_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="Dynamic portfolio web application powered by FastAPI, SQLAlchemy, and Jinja2.",
    version="1.0.0",
    lifespan=lifespan,
)

ensure_media_dirs()
settings.STATIC_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(settings.STATIC_DIR)), name="static")
app.mount(settings.MEDIA_URL, StaticFiles(directory=str(settings.MEDIA_ROOT)), name="media")

app.include_router(admin_router)
app.include_router(api_router)
app.include_router(web_router)
