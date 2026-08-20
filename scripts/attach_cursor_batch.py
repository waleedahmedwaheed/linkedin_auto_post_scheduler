"""Attach Cursor-generated assets to posts (crop title band, LinkedIn size)."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.services.local_image_generator import IMAGE_HEIGHT, IMAGE_WIDTH, make_slug_image_path
from app.services.post_service import PostService
from app.utils.slug import slugify

ASSETS = Path(r"C:\Users\ASUS\.cursor\projects\e-projects-octa-linkedin-post\assets")

JOBS = [
    (9, "cursor-rwa-gateway.png", 0.16),
    (10, "cursor-hybrid-web2-web3.png", 0.14),
    (11, "cursor-solana-marketplace.png", 0.16),
    (12, "cursor-nestjs-marketplace.png", 0.14),
    (13, "cursor-onchain-verify.png", 0.16),
    (14, "cursor-cicd-aws.png", 0.16),
    (15, "cursor-realtime-websockets.png", 0.12),
]


def to_linkedin(src: Path, crop_top: float) -> Image.Image:
    img = Image.open(src).convert("RGB")
    w, h = img.size
    top = int(h * crop_top)
    cropped = img.crop((0, top, w, h))
    cw, ch = cropped.size
    scale = IMAGE_WIDTH / cw
    nw, nh = IMAGE_WIDTH, int(ch * scale)
    scaled = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
    if nh >= IMAGE_HEIGHT:
        y0 = max(0, (nh - IMAGE_HEIGHT) // 4)
        return scaled.crop((0, y0, IMAGE_WIDTH, y0 + IMAGE_HEIGHT))
    bg = Image.new("RGB", (IMAGE_WIDTH, IMAGE_HEIGHT), (8, 12, 20))
    bg.paste(scaled, (0, (IMAGE_HEIGHT - nh) // 2))
    return bg


def main() -> None:
    init_db()
    ensure_directories()
    db = SessionLocal()
    try:
        svc = PostService(db)
        for pid, fname, crop in JOBS:
            src = ASSETS / fname
            post = svc.get_post(pid)
            if not post or not src.is_file():
                print("SKIP", pid, fname)
                continue
            out = to_linkedin(src, crop)
            path = make_slug_image_path(slugify(post.title, post_id=post.id), settings.linkedin_images_dir)
            out.save(path, "PNG", optimize=True)
            post.image_path = str(path.resolve())
            post.image_generated_at = datetime.now(timezone.utc)
            post.image_style = "3d"
            print(f"OK [{pid}] {post.title[:55]}")
        db.commit()
        posts = svc.list_posts(limit=500)
        print(f"\nTotal drafts: {len(posts)}")
        for p in sorted(posts, key=lambda x: x.id):
            flag = "img" if p.image_path else "NOIMG"
            print(f"  [{p.id}] {flag} {p.title[:55]}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
