"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import ensure_directories, settings
from app.database import init_db
from app.exceptions import AppError
from app.logging_config import setup_logging, get_logger
from app.routes import dashboard, images, posts, settings as settings_routes
from app.scheduler import start_scheduler, stop_scheduler

setup_logging()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_directories()
    init_db()
    logger.info("Database initialized")
    start_scheduler()
    yield
    stop_scheduler()
    from app.services.linkedin import linkedin_service

    await linkedin_service.close_browser()
    logger.info("Application shutdown complete")


app = FastAPI(
    title="LinkedIn Auto Poster",
    description="Schedule and publish LinkedIn posts with browser automation",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(dashboard.router)
app.include_router(posts.router)
app.include_router(images.router)
app.include_router(settings_routes.router)

uploads_path = settings.uploads_dir
uploads_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")

linkedin_images_path = settings.linkedin_images_dir
linkedin_images_path.mkdir(parents=True, exist_ok=True)
app.mount("/linkedin/images", StaticFiles(directory=str(linkedin_images_path)), name="linkedin_images")


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=400, content={"detail": exc.user_message})


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error: %s", exc)
    if request.url.path.startswith("/api") or "application/json" in request.headers.get("accept", ""):
        return JSONResponse(status_code=500, content={"detail": "An unexpected error occurred."})
    from fastapi.responses import HTMLResponse

    return HTMLResponse(
        content="<h1>Something went wrong</h1><p>Please try again later.</p>",
        status_code=500,
    )


@app.get("/health")
def health():
    return {"status": "ok", "timezone": settings.app_timezone}
