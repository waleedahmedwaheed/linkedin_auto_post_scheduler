"""Posts API and form routes."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.exceptions import AppError, PostPublishError
from app.models import PostStatus
from app.schemas import AIGenerateRequest, AIGenerateResponse, PostCreate, PostResponse, PostUpdate
from app.services.ai_service import ai_service
from app.services.post_service import PostService, get_timezone, now_tz
from app.templates_env import templates

router = APIRouter()


def _save_upload(file: UploadFile) -> str:
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "image.png").suffix or ".png"
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = settings.uploads_dir / filename
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return str(dest)


def _parse_scheduled_datetime(date_str: str | None, time_str: str | None) -> datetime | None:
    if not date_str or not time_str:
        return None
    dt_str = f"{date_str}T{time_str}"
    naive = datetime.fromisoformat(dt_str)
    return naive.replace(tzinfo=get_timezone())


# --- JSON API ---

@router.get("/posts", response_model=list[PostResponse])
def api_list_posts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    service = PostService(db)
    return service.list_posts(skip=skip, limit=limit)


@router.get("/posts/{post_id}", response_model=PostResponse)
def api_get_post(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    return post


@router.post("/posts", response_model=PostResponse, status_code=201)
def api_create_post(body: PostCreate, db: Session = Depends(get_db)):
    service = PostService(db)
    return service.create_post(
        title=body.title,
        content=body.content,
        scheduled_at=body.scheduled_at,
        status=body.status,
    )


@router.put("/posts/{post_id}", response_model=PostResponse)
def api_update_post(post_id: int, body: PostUpdate, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        post = service.update_post(
            post_id,
            title=body.title,
            content=body.content,
            scheduled_at=body.scheduled_at,
            status=body.status,
        )
    except PostPublishError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    return post


@router.delete("/posts/{post_id}")
def api_delete_post(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        deleted = service.delete_post(post_id)
    except PostPublishError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Post not found.")
    return {"message": "Post deleted."}


@router.post("/posts/{post_id}/publish")
async def api_publish_post(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        post = await service.publish_post(post_id)
        return PostResponse.model_validate(post)
    except AppError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc


@router.post("/posts/{post_id}/cancel")
def api_cancel_post(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        post = service.cancel_post(post_id)
    except PostPublishError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    return PostResponse.model_validate(post)


@router.post("/api/ai/generate", response_model=AIGenerateResponse)
async def api_ai_generate(body: AIGenerateRequest):
    try:
        content = await ai_service.generate_post(body.topic, body.tone, body.length)
        return AIGenerateResponse(content=content)
    except AppError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc


# --- HTML form routes ---

@router.get("/posts/page/list", response_class=HTMLResponse)
def posts_page(request: Request, db: Session = Depends(get_db)):
    service = PostService(db)
    posts = service.list_posts()
    return templates.TemplateResponse(request, "posts.html", {"posts": posts})


@router.get("/posts/page/create", response_class=HTMLResponse)
def create_post_page(request: Request):
    return templates.TemplateResponse(
        request,
        "create_post.html",
        {"ai_enabled": ai_service.is_available(), "post_id": None},
    )


@router.post("/posts/page/create")
async def create_post_form(
    request: Request,
    title: str = Form(...),
    content: str = Form(...),
    scheduled_date: str = Form(""),
    scheduled_time: str = Form(""),
    action: str = Form("draft"),
    image: UploadFile | None = File(None),
    image_preview_path: str = Form(""),
    db: Session = Depends(get_db),
):
    service = PostService(db)
    image_path = None
    if image and image.filename:
        image_path = _save_upload(image)
    elif image_preview_path.strip():
        image_path = image_preview_path.strip()

    scheduled_at = _parse_scheduled_datetime(scheduled_date or None, scheduled_time or None)

    if action == "schedule":
        if not scheduled_at:
            return templates.TemplateResponse(
                request,
                "create_post.html",
                {
                    "error": "Scheduled date and time are required to schedule a post.",
                    "ai_enabled": ai_service.is_available(),
                    "post_id": None,
                    "form": {"title": title, "content": content},
                },
                status_code=400,
            )
        status = PostStatus.SCHEDULED.value
    elif action == "publish":
        status = PostStatus.DRAFT.value
    else:
        status = PostStatus.DRAFT.value
        scheduled_at = None

    post = service.create_post(
        title=title,
        content=content,
        image_path=image_path,
        scheduled_at=scheduled_at,
        status=status,
    )

    if action == "publish":
        try:
            await service.publish_post(post.id)
        except AppError as exc:
            return RedirectResponse(f"/posts/page/edit/{post.id}?error={exc.user_message}", status_code=303)

    return RedirectResponse("/", status_code=303)


@router.get("/posts/page/edit/{post_id}", response_class=HTMLResponse)
def edit_post_page(post_id: int, request: Request, db: Session = Depends(get_db)):
    service = PostService(db)
    post = service.get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    scheduled_date = ""
    scheduled_time = ""
    if post.scheduled_at:
        local = post.scheduled_at.astimezone(get_timezone())
        scheduled_date = local.strftime("%Y-%m-%d")
        scheduled_time = local.strftime("%H:%M")
    error = request.query_params.get("error")
    return templates.TemplateResponse(
        request,
        "edit_post.html",
        {
            "post": post,
            "post_id": post.id,
            "scheduled_date": scheduled_date,
            "scheduled_time": scheduled_time,
            "ai_enabled": ai_service.is_available(),
            "error": error,
        },
    )


@router.post("/posts/page/edit/{post_id}")
async def edit_post_form(
    post_id: int,
    request: Request,
    title: str = Form(...),
    content: str = Form(...),
    scheduled_date: str = Form(""),
    scheduled_time: str = Form(""),
    action: str = Form("save"),
    image: UploadFile | None = File(None),
    image_preview_path: str = Form(""),
    db: Session = Depends(get_db),
):
    service = PostService(db)
    image_path = None
    if image and image.filename:
        image_path = _save_upload(image)
    elif image_preview_path.strip():
        image_path = image_preview_path.strip()

    scheduled_at = _parse_scheduled_datetime(scheduled_date or None, scheduled_time or None)

    try:
        if action == "schedule":
            if not scheduled_at:
                raise PostPublishError("Scheduled date and time are required.")
            service.update_post(post_id, title=title, content=content, image_path=image_path, scheduled_at=scheduled_at)
            service.schedule_post(post_id, scheduled_at)
        elif action == "publish":
            service.update_post(post_id, title=title, content=content, image_path=image_path)
            await service.publish_post(post_id)
        else:
            service.update_post(
                post_id,
                title=title,
                content=content,
                image_path=image_path,
                scheduled_at=scheduled_at,
                status=PostStatus.DRAFT.value if not scheduled_at else PostStatus.SCHEDULED.value,
            )
    except AppError as exc:
        return RedirectResponse(f"/posts/page/edit/{post_id}?error={exc.user_message}", status_code=303)

    return RedirectResponse("/", status_code=303)


@router.post("/posts/page/{post_id}/delete")
def delete_post_form(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        service.delete_post(post_id)
    except PostPublishError:
        pass
    return RedirectResponse("/", status_code=303)


@router.post("/posts/page/{post_id}/publish")
async def publish_post_form(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        await service.publish_post(post_id)
    except AppError:
        pass
    return RedirectResponse("/", status_code=303)


@router.post("/posts/page/{post_id}/cancel")
def cancel_post_form(post_id: int, db: Session = Depends(get_db)):
    service = PostService(db)
    try:
        service.cancel_post(post_id)
    except PostPublishError:
        pass
    return RedirectResponse("/", status_code=303)
