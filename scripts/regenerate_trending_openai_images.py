"""Regenerate posts 16-20 with OpenAI 3D images (no local Pillow fallback).

Usage:
    venv\\Scripts\\python.exe scripts\\regenerate_trending_openai_images.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ["IMAGE_PROVIDER"] = "openai"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.exceptions import AppError
from app.services.local_image_generator import make_slug_image_path
from app.services.openai_image_generator import generate_linkedin_image_openai
from app.services.post_service import PostService
from app.utils.slug import slugify
from scripts.trending_tech_posts import TRENDING_TECH_POSTS

POST_IDS = [16, 17, 18, 19, 20]


def main() -> None:
    ensure_directories()
    init_db()
    print(f"model={settings.openai_image_model} size={settings.openai_image_size} quality={settings.openai_image_quality}")
    print(f"openai_key_set={bool(settings.openai_api_key.strip())}")

    db = SessionLocal()
    try:
        svc = PostService(db)
        for post_id in POST_IDS:
            post = svc.get_post(post_id)
            if not post:
                print(f"[{post_id}] MISSING")
                continue
            spec = next((s for s in TRENDING_TECH_POSTS if s.title[:48] == post.title[:48] or s.title in post.title or post.title in s.title), None)
            if spec is None:
                spec = TRENDING_TECH_POSTS[POST_IDS.index(post_id)]
            slug = slugify(post.title, post_id=post.id)
            image_path = make_slug_image_path(slug, settings.linkedin_images_dir)
            print(f"\n[{post.id}] {post.title}")
            print(f"  style={spec.image_style} -> {image_path.name}")
            try:
                generate_linkedin_image_openai(
                    post.title,
                    post.content,
                    image_path,
                    style=spec.image_style,
                    visual_concept=spec.image_concept,
                )
            except AppError as exc:
                detail = exc.user_message or str(exc)
                print(f"  FAIL OpenAI: {detail[:700]}")
                raise SystemExit(1) from exc
            post.image_path = str(image_path.resolve())
            post.image_generated_at = datetime.now(timezone.utc)
            post.image_style = spec.image_style
            db.commit()
            size_kb = image_path.stat().st_size // 1024
            print(f"  OK openai {size_kb} KB")
        print("\nDone — regenerated 5 OpenAI images.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
