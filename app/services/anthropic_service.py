"""Anthropic Claude API — post generation and image prompt crafting."""

from __future__ import annotations

from anthropic import Anthropic

from app.config import settings
from app.exceptions import AppError
from app.logging_config import get_logger

logger = get_logger("app.services.anthropic_service")


def _client() -> Anthropic:
    if not settings.anthropic_enabled:
        raise AppError(
            "Anthropic API key not configured.",
            "Add ANTHROPIC_API_KEY to your .env file.",
        )
    return Anthropic(api_key=settings.anthropic_api_key)


def generate_text(prompt: str, *, max_tokens: int = 4096) -> str:
    """Generate text with Claude."""
    client = _client()
    model = settings.anthropic_model
    logger.info("Anthropic request model=%s", model)
    try:
        message = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:
        raise AppError("Anthropic generation failed.", str(exc)) from exc

    parts: list[str] = []
    for block in message.content:
        if block.type == "text":
            parts.append(block.text)
    text = "\n".join(parts).strip()
    if not text:
        raise AppError("Anthropic returned empty content.", "Try again with a different prompt.")
    return text


def craft_image_visual_concept(
    title: str,
    content: str,
    style: str = "3d",
    hints: str | None = None,
) -> str:
    """Use Claude to craft a detailed visual concept for LinkedIn cover graphics."""
    hint_block = f"\nAdditional direction: {hints}" if hints else ""
    prompt = f"""You are a senior technical art director for LinkedIn post cover graphics.

Post title: "{title}"
Style: {style}
Post context (excerpt): {content[:900]}
{hint_block}

Write ONE detailed visual concept (120-180 words) for a wide landscape LinkedIn banner (1.91:1).

Rules:
- Describe a conceptual architecture/system diagram scene — NOT a fake product screenshot
- Flat readable headline text at top with the full title
- Detailed 3D tech environment below (circuit boards, hex grids, pipelines, modules)
- Match the actual technology in the post — no generic AI robots
- NEVER suggest CAPTCHA bypass, MFA bypass, hacking, or security evasion imagery
- No extruded 3D letter typography — headline is flat 2D text only
- No watermarks or fake brand logos

Return ONLY the visual concept description, no preamble."""

    return generate_text(prompt, max_tokens=512)
