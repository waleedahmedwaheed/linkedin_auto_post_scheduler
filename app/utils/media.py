"""Helpers for serving uploaded media in templates."""

from pathlib import Path

from app.config import settings


def upload_url(path: str | None) -> str | None:
    """Convert a stored filesystem path to a web URL."""
    if not path:
        return None
    file_path = Path(path)
    if not file_path.is_file():
        return None
    resolved = file_path.resolve()
    for base_dir, url_prefix in (
        (settings.linkedin_images_dir, "/linkedin/images"),
        (settings.uploads_dir, "/uploads"),
    ):
        try:
            rel = resolved.relative_to(base_dir.resolve())
            return f"{url_prefix}/{rel.as_posix()}"
        except ValueError:
            continue
    if path.replace("\\", "/").startswith("uploads/"):
        return "/" + path.replace("\\", "/").lstrip("/")
    if path.replace("\\", "/").startswith("linkedin/images/"):
        return "/" + path.replace("\\", "/").lstrip("/")
    name = file_path.name
    if (settings.linkedin_images_dir / name).is_file():
        return f"/linkedin/images/{name}"
    if (settings.uploads_dir / name).is_file():
        return f"/uploads/{name}"
    return None


def video_url_for_post(post_id: int, video_path: str | None = None) -> str | None:
    """Return URL for a post video from stored path or legacy glob pattern."""
    if video_path:
        return upload_url(video_path)
    videos_dir = settings.uploads_dir / "videos"
    if not videos_dir.is_dir():
        return None
    matches = sorted(videos_dir.glob(f"post_{post_id}_*.mp4"))
    if not matches:
        matches = sorted(videos_dir.glob(f"*-{post_id}.mp4"))
    if not matches:
        return None
    return f"/uploads/videos/{matches[0].name}"


def make_slug_video_path(slug: str, videos_dir: Path) -> Path:
    videos_dir.mkdir(parents=True, exist_ok=True)
    safe = slug.replace("/", "-").strip("-") or "post"
    return videos_dir / f"{safe}.mp4"
