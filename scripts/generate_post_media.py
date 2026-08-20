"""Regenerate all LinkedIn post images locally (Pillow, no API).

Images are saved to linkedin/images/{slug}.png (1200x627) and replace any
existing file for the same post slug.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.services.image_service import ImageService
from app.services.local_image_generator import IMAGE_HEIGHT, IMAGE_WIDTH
from app.services.openai_image_generator import palette_for_title
from app.services.post_service import PostService
from app.utils.slug import slugify


def regenerate_all(style: str = "professional", post_ids: list[int] | None = None) -> int:
    ensure_directories()
    init_db()
    db = SessionLocal()
    generated = 0
    try:
        posts = PostService(db).list_posts(limit=500)
        if post_ids:
            posts = [p for p in posts if p.id in post_ids]
        svc = ImageService(db)
        print(f"Generating {len(posts)} LinkedIn images (style={style}, provider={'openai' if settings.use_openai_images else 'local'})...")
        print(f"Output directory: {settings.linkedin_images_dir}")
        for post in posts:
            slug = slugify(post.title, post_id=post.id)
            post_style = svc._validate_style(style)
            result = svc.generate_for_post(post, style=post_style, regenerate=True)
            img = Image.open(result["image_path"])
            assert img.size == (IMAGE_WIDTH, IMAGE_HEIGHT)
            print(f"  [{post.id}] {post.title} (palette: {palette_for_title(post.title)['id']})")
            print(f"       slug: {slug}.png -> {result['image_url']}")
            generated += 1
        print(f"Done. {generated} image(s) written to linkedin/images/.")
    finally:
        db.close()
    return generated


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate local LinkedIn post images.")
    parser.add_argument(
        "--style",
        default="professional",
        choices=sorted(ImageService.VALID_STYLES),
        help="Base style fallback; each post uses its own topic color theme",
    )
    parser.add_argument(
        "--post-id",
        type=int,
        action="append",
        dest="post_ids",
        help="Regenerate only specific post ID(s); repeatable",
    )
    args = parser.parse_args()
    regenerate_all(style=args.style, post_ids=args.post_ids)


if __name__ == "__main__":
    main()
