"""Shared Jinja2 template environment."""

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.utils.media import upload_url, video_url_for_post

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def _image_provider_label() -> str:
    if settings.use_anthropic_image_prompts and settings.use_openai_images:
        return "Claude prompt + OpenAI images (local fallback)"
    if settings.use_anthropic_image_prompts:
        return "Claude prompt + local Pillow (OpenAI credits unavailable)"
    if settings.use_openai_images:
        return "OpenAI images (local fallback)"
    return "Local Pillow"


def _template_context(_request: Request) -> dict:
    return {
        "openai_images_enabled": settings.use_openai_images or settings.use_anthropic_image_prompts,
        "image_provider_label": _image_provider_label(),
        "ai_provider_name": settings.active_ai_provider,
        "anthropic_enabled": settings.anthropic_enabled,
    }


templates = Jinja2Templates(
    directory=str(TEMPLATES_DIR),
    context_processors=[_template_context],
)

templates.env.filters["upload_url"] = upload_url
templates.env.globals["video_url_for_post"] = video_url_for_post
