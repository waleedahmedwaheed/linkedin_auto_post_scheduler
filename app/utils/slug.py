"""Slug helpers for stable post-linked filenames."""

from __future__ import annotations

import re
import unicodedata


def slugify(title: str, post_id: int | None = None, max_length: int = 80) -> str:
    """Convert a post title into a filesystem-safe slug."""
    normalized = unicodedata.normalize("NFKD", title.strip())
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^\w\s-]", "", ascii_text)
    slug = re.sub(r"[-\s]+", "-", slug).strip("-")
    if not slug:
        slug = "post"
    if len(slug) > max_length:
        slug = slug[:max_length].rstrip("-")
    if post_id is not None:
        slug = f"{slug}-{post_id}"
    return slug
