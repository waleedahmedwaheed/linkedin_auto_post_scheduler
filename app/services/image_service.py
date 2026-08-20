"""Image generation service — OpenAI DALL-E or local Pillow."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import AppError
from app.logging_config import get_logger
from app.models import Post
from app.services.local_image_generator import generate_linkedin_image, make_output_path, make_slug_image_path
from app.services.openai_image_generator import generate_linkedin_image_openai
from app.utils.media import upload_url
from app.utils.slug import slugify

logger = get_logger("app.services.image_service")


class ImageService:
    VALID_STYLES = {"professional", "technical", "minimal", "architecture", "comparison", "ai", "3d"}

    def __init__(self, db: Session):
        self.db = db

    def _validate_style(self, style: str) -> str:
        style = (style or "professional").lower()
        if style not in self.VALID_STYLES:
            raise AppError(
                f"Invalid style: {style}",
                f"Style must be one of: {', '.join(sorted(self.VALID_STYLES))}",
            )
        return style

    def _remove_file(self, path: str | None) -> None:
        if not path:
            return
        file_path = Path(path)
        if file_path.is_file():
            try:
                file_path.unlink()
            except OSError:
                pass

    def _generate_image_file(
        self,
        title: str,
        content: str,
        output_path: Path,
        style: str,
        visual_concept: str | None = None,
    ) -> str:
        concept = visual_concept
        if settings.use_anthropic_image_prompts and not concept:
            try:
                from app.services.anthropic_service import craft_image_visual_concept

                concept = craft_image_visual_concept(title, content, style=style)
                logger.info("Claude crafted image concept for: %s", title[:60])
            except Exception as exc:
                logger.warning("Claude image prompt failed, using built-in prompts: %s", exc)

        if settings.use_openai_images:
            try:
                generate_linkedin_image_openai(
                    title, content, output_path, style=style, visual_concept=concept,
                )
                provider = "openai"
                if settings.use_anthropic_image_prompts:
                    provider = "anthropic+openai"
                return provider
            except AppError as exc:
                # OpenAI quota/credit failures should fall back locally even when
                # IMAGE_PROVIDER=anthropic (Claude only crafts prompts, not pixels).
                msg = str(exc).lower() + " " + str(getattr(exc, "detail", "")).lower()
                hard_fail = (settings.image_provider or "auto").lower() == "openai"
                if hard_fail and "credit" not in msg and "quota" not in msg and "429" not in msg:
                    raise
                logger.warning("OpenAI image failed, using local architecture render: %s", exc)
                generate_linkedin_image(title, content, output_path, style=style)
                return "anthropic+local" if settings.use_anthropic_image_prompts else "local"

        generate_linkedin_image(title, content, output_path, style=style)
        return "anthropic+local" if settings.use_anthropic_image_prompts else "local"

    def generate_for_post(self, post: Post, style: str = "professional", regenerate: bool = False) -> dict:
        style = self._validate_style(style)
        slug = slugify(post.title, post_id=post.id)
        output_path = make_slug_image_path(slug, settings.linkedin_images_dir)

        previous_path = post.image_path
        provider = self._generate_image_file(post.title, post.content, output_path, style)

        if previous_path and previous_path != str(output_path.resolve()):
            self._remove_file(previous_path)

        post.image_path = str(output_path.resolve())
        post.image_generated_at = datetime.now(timezone.utc)
        post.image_style = style
        self.db.commit()
        self.db.refresh(post)

        url = upload_url(post.image_path)
        return {
            "success": True,
            "image_path": post.image_path,
            "image_url": url,
            "image_style": style,
            "image_provider": provider,
            "slug": slug,
            "regenerated": regenerate,
        }

    def generate_preview(self, title: str, content: str, style: str = "professional") -> dict:
        style = self._validate_style(style)
        if not title.strip():
            raise AppError("Title required.", "Enter a title before generating an image.")
        output_path = make_output_path(None, settings.uploads_dir)
        provider = self._generate_image_file(title, content or title, output_path, style)
        url = upload_url(str(output_path))
        return {
            "success": True,
            "image_path": str(output_path.resolve()),
            "image_url": url,
            "image_style": style,
            "image_provider": provider,
        }

    def delete_image(self, post: Post) -> None:
        if post.image_path:
            path = Path(post.image_path)
            if path.is_file():
                try:
                    path.unlink()
                except OSError:
                    pass
        post.image_path = None
        post.image_generated_at = None
        post.image_style = None
        self.db.commit()

    def attach_preview_path(self, post: Post, preview_path: str) -> None:
        path = Path(preview_path)
        if not path.is_file():
            raise AppError("Preview image not found.", "Generated image file is missing.")
        post.image_path = str(path.resolve())
        post.image_generated_at = datetime.now(timezone.utc)
        self.db.commit()
