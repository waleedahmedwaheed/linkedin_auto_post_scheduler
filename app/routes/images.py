"""Image generation API routes."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.exceptions import AppError
from app.services.image_service import ImageService
from app.services.post_service import PostService

router = APIRouter(prefix="/api/images", tags=["images"])


class ImageGenerateRequest(BaseModel):
    style: str = Field(default="professional", description="Image style")
    title: str | None = None
    content: str | None = None


class ImagePreviewRequest(BaseModel):
    title: str = Field(..., min_length=1)
    content: str = ""
    style: str = "professional"


def _get_post_or_404(db: Session, post_id: int):
    post = PostService(db).get_post(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found.")
    return post


@router.post("/generate/{post_id}")
def generate_image(post_id: int, body: ImageGenerateRequest | None = None, db: Session = Depends(get_db)):
    post = _get_post_or_404(db, post_id)
    style = body.style if body else "professional"
    try:
        return ImageService(db).generate_for_post(post, style=style)
    except AppError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc


@router.post("/regenerate/{post_id}")
def regenerate_image(post_id: int, body: ImageGenerateRequest | None = None, db: Session = Depends(get_db)):
    post = _get_post_or_404(db, post_id)
    style = body.style if body else (post.image_style or "professional")
    try:
        return ImageService(db).generate_for_post(post, style=style, regenerate=True)
    except AppError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc


@router.delete("/{post_id}")
def delete_image(post_id: int, db: Session = Depends(get_db)):
    post = _get_post_or_404(db, post_id)
    ImageService(db).delete_image(post)
    return {"success": True, "message": "Image removed."}


@router.post("/preview")
def generate_preview(body: ImagePreviewRequest, db: Session = Depends(get_db)):
    try:
        return ImageService(db).generate_preview(body.title, body.content, body.style)
    except AppError as exc:
        raise HTTPException(status_code=400, detail=exc.user_message) from exc
