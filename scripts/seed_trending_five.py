"""Add 5 trending-tech drafts with images. Does NOT delete existing posts.

Usage:
    venv\\Scripts\\python.exe scripts\\seed_trending_five.py
    venv\\Scripts\\python.exe scripts\\seed_trending_five.py --skip-images
    venv\\Scripts\\python.exe scripts\\seed_trending_five.py --dry-run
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
from app.exceptions import AppError
from app.models import PostStatus
from app.services.local_image_generator import generate_linkedin_image, make_slug_image_path
from app.services.openai_image_generator import generate_linkedin_image_openai
from app.services.post_service import PostService
from app.utils.slug import slugify
from scripts.trending_tech_posts import TRENDING_TECH_POSTS


def generate_post_image(title: str, content: str, path: Path, style: str, concept: str) -> str:
    try:
        generate_linkedin_image_openai(title, content, path, style=style, visual_concept=concept)
        return "openai"
    except (AppError, Exception) as exc:
        print(f"  WARN OpenAI image failed ({exc}), using local fallback...")
        generate_linkedin_image(title, content, path, style=style)
        return "local"


def seed_posts(*, skip_images: bool = False, dry_run: bool = False) -> list[int]:
    ensure_directories()
    init_db()
    posts = TRENDING_TECH_POSTS

    if dry_run:
        print(f"DRY RUN — would create {len(posts)} posts (existing posts kept)")
        for i, spec in enumerate(posts, 1):
            print(f"  [{i:02d}] {spec.title}")
        return []

    created_ids: list[int] = []
    db = SessionLocal()
    try:
        service = PostService(db)
        existing_titles = {p.title for p in service.list_posts(limit=500)}

        for idx, spec in enumerate(posts, 1):
            if spec.title in existing_titles:
                print(f"[{idx:02d}/{len(posts)}] SKIP already exists: {spec.title}")
                continue

            print(f"[{idx:02d}/{len(posts)}] {spec.title}")
            post = service.create_post(
                title=spec.title,
                content=spec.content,
                status=PostStatus.DRAFT.value,
            )
            post.image_style = spec.image_style
            created_ids.append(post.id)

            if skip_images:
                db.commit()
                print(f"  -> Draft #{post.id} (images skipped)")
                continue

            slug = slugify(post.title, post_id=post.id)
            image_path = make_slug_image_path(slug, settings.linkedin_images_dir)
            print("  -> Generating image...")
            provider = generate_post_image(
                post.title, post.content, image_path, spec.image_style, spec.image_concept,
            )
            post.image_path = str(image_path.resolve())
            post.image_generated_at = datetime.now(timezone.utc)
            db.commit()
            print(f"  OK #{post.id} Image ({provider}): {image_path.name}")

        print(f"\nDone — {len(created_ids)} new draft(s): {created_ids}")
        return created_ids
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed 5 trending-tech LinkedIn drafts.")
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_posts(skip_images=args.skip_images, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
