"""OpenAI Sora video generation for LinkedIn post clips."""

from __future__ import annotations

from pathlib import Path

from openai import OpenAI

from app.config import settings
from app.exceptions import AppError


def build_video_prompt(title: str, visual_concept: str) -> str:
    """Build a Sora prompt for a short professional LinkedIn clip."""
    return (
        f"Cinematic professional tech B-roll for LinkedIn, topic: {title}. "
        f"{visual_concept} "
        "Smooth camera motion, modern dark UI aesthetic, subtle blue and teal accents, "
        "clean corporate look, no text overlays, no logos, no watermarks, "
        "high production value, abstract data visualization."
    )


def generate_linkedin_video_openai(
    title: str,
    visual_concept: str,
    output_path: str | Path,
    *,
    seconds: str | None = None,
    size: str | None = None,
    model: str | None = None,
    poll_interval_ms: int = 5000,
) -> Path:
    """Generate a short MP4 via OpenAI Sora and save to disk."""
    if not settings.openai_api_key.strip():
        raise AppError(
            "OpenAI API key not configured.",
            "Add OPENAI_API_KEY to your .env file.",
        )

    client = OpenAI(api_key=settings.openai_api_key, timeout=600.0)
    prompt = build_video_prompt(title, visual_concept)
    vid_seconds = seconds or settings.openai_video_seconds
    vid_size = size or settings.openai_video_size
    vid_model = model or settings.openai_video_model

    try:
        video = client.videos.create_and_poll(
            prompt=prompt,
            model=vid_model,
            seconds=vid_seconds,  # type: ignore[arg-type]
            size=vid_size,  # type: ignore[arg-type]
            poll_interval_ms=poll_interval_ms,
        )
    except Exception as exc:
        raise AppError("OpenAI video generation failed.", str(exc)) from exc

    if video.status != "completed":
        err = getattr(getattr(video, "error", None), "message", None) or video.status
        raise AppError("OpenAI video job did not complete.", str(err))

    try:
        content = client.videos.download_content(video.id, variant="video")
    except Exception as exc:
        raise AppError("Failed to download OpenAI video.", str(exc)) from exc

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content.write_to_file(str(path))
    return path
