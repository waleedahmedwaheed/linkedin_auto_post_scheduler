"""Dashboard routes."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.linkedin import linkedin_service
from app.services.post_service import PostService, get_timezone
from app.templates_env import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, db: Session = Depends(get_db)):
    service = PostService(db)
    posts = service.list_posts()
    stats = service.get_stats()
    linkedin_status = linkedin_service.get_status()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "posts": posts,
            "stats": stats,
            "linkedin_status": linkedin_status,
            "timezone": str(get_timezone()),
        },
    )
