"""Settings and LinkedIn connection routes."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.config import settings
from app.exceptions import AppError
from app.services.ai_service import ai_service
from app.services.linkedin import linkedin_service
from app.templates_env import templates

router = APIRouter()


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    status = linkedin_service.get_status()
    return templates.TemplateResponse(
        request,
        "settings.html",
        {
            "linkedin_status": status,
            "ai_enabled": ai_service.is_available(),
            "ai_provider_name": settings.active_ai_provider,
            "anthropic_enabled": settings.anthropic_enabled,
            "anthropic_model": settings.anthropic_model,
            "cursor_model": settings.cursor_model,
            "timezone": settings.app_timezone,
            "linkedin_headless": settings.linkedin_headless,
        },
    )


@router.post("/linkedin/connect")
async def connect_linkedin():
    try:
        result = await linkedin_service.connect_linkedin()
        return JSONResponse(result)
    except AppError as exc:
        return JSONResponse({"status": "error", "message": exc.user_message}, status_code=400)


@router.get("/linkedin/status")
async def linkedin_status():
    logged_in = await linkedin_service.is_logged_in()
    status = linkedin_service.get_status()
    return {"status": status, "logged_in": logged_in}
