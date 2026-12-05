from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.file_utils import ensure_media_dirs
from app.routers.admin import router as admin_router
from app.routers.api import router as api_router
from app.routers.web import router as web_router
from app.seed import seed_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_media_dirs()
    Base.metadata.create_all(bind=engine)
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
