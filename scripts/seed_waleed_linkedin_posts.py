"""Seed 30 CV-grounded LinkedIn posts for Waleed Waheed.

Usage:
    venv\\Scripts\\python.exe scripts\\seed_waleed_linkedin_posts.py
    venv\\Scripts\\python.exe scripts\\seed_waleed_linkedin_posts.py --skip-images
    venv\\Scripts\\python.exe scripts\\seed_waleed_linkedin_posts.py --dry-run
    venv\\Scripts\\python.exe scripts\\seed_waleed_linkedin_posts.py --limit 10
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("IMAGE_PROVIDER", "openai")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.models import PostStatus
from app.services.local_image_generator import generate_linkedin_image, make_slug_image_path
from app.services.openai_image_generator import generate_linkedin_image_openai
from app.exceptions import AppError
from app.services.post_service import PostService
from app.utils.slug import slugify
from scripts.waleed_linkedin_posts import WALEED_LINKEDIN_POSTS


def generate_post_image(title: str, content: str, path: Path, style: str, concept: str) -> str:
    try:
        generate_linkedin_image_openai(title, content, path, style=style, visual_concept=concept)
        return "openai"
    except (AppError, Exception) as exc:
        print(f"  WARN OpenAI image failed ({exc}), using local fallback...")
        generate_linkedin_image(title, content, path, style=style)
        return "local"


def clear_media_files() -> int:
    removed = 0
    if settings.linkedin_images_dir.is_dir():
        for f in settings.linkedin_images_dir.glob("*.png"):
            f.unlink(missing_ok=True)
            removed += 1
    return removed


def seed_posts(*, skip_images: bool = False, dry_run: bool = False, limit: int | None = None) -> None:
    ensure_directories()
    init_db()

    posts = WALEED_LINKEDIN_POSTS[:limit] if limit else WALEED_LINKEDIN_POSTS

    if dry_run:
        print(f"DRY RUN — would create {len(posts)} posts")
        for i, spec in enumerate(posts, 1):
            print(f"  [{i:02d}] [{spec.category}] {spec.title}")
            print(f"       source: {spec.source_project}")
        return

    if not skip_images and not settings.openai_api_key.strip():
        print("WARN: OPENAI_API_KEY not set — images will use local Pillow fallback")

    img_removed = clear_media_files()
    print(f"Cleared {img_removed} existing image(s)")

    db = SessionLocal()
    try:
        service = PostService(db)
        deleted = service.delete_all_posts()
        print(f"Deleted {deleted} post(s) from database\n")

        for idx, spec in enumerate(posts, 1):
            print(f"[{idx:02d}/{len(posts)}] {spec.title}")

            post = service.create_post(
                title=spec.title,
                content=spec.content,
                status=PostStatus.DRAFT.value,
            )
            post.image_style = spec.image_style
            slug = slugify(post.title, post_id=post.id)

            if skip_images:
                db.commit()
                print("  -> Content only (images skipped)")
                continue

            image_path = make_slug_image_path(slug, settings.linkedin_images_dir)
            print("  -> Generating image...")
            provider = generate_post_image(
                post.title, post.content, image_path, spec.image_style, spec.image_concept,
            )
            post.image_path = str(image_path.resolve())
            post.image_generated_at = datetime.now(timezone.utc)
            db.commit()
            print(f"  OK Image ({provider}): {image_path.name}")

        print(f"\nDone — {len(posts)} draft posts created.")
        print("Review at http://127.0.0.1:8000")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Waleed Waheed LinkedIn posts from CV/projects.")
    parser.add_argument("--skip-images", action="store_true", help="Seed content only, no image generation")
    parser.add_argument("--dry-run", action="store_true", help="Print post list without DB changes")
    parser.add_argument("--limit", type=int, help="Seed only first N posts")
    args = parser.parse_args()
    seed_posts(skip_images=args.skip_images, dry_run=args.dry_run, limit=args.limit)


if __name__ == "__main__":
    main()
