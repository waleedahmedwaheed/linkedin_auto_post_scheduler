"""AI post generation — Anthropic Claude (preferred) or Cursor SDK."""

from __future__ import annotations

import json
import subprocess
import sys

from app.config import settings
from app.exceptions import AIError
from app.logging_config import get_logger
from app.services.anthropic_service import generate_text as anthropic_generate_text

logger = get_logger("app.services.ai_service")

TONE_DESCRIPTIONS = {
    "professional": "professional and authoritative",
    "conversational": "conversational and approachable",
    "inspirational": "inspirational and motivating",
    "technical": "technical and precise",
}

LENGTH_GUIDANCE = {
    "short": "Keep it under 150 words.",
    "medium": "Aim for 150-300 words.",
    "long": "Aim for 300-500 words.",
}


def _build_prompt(topic: str, tone: str, length: str) -> str:
    tone_desc = TONE_DESCRIPTIONS.get(tone, TONE_DESCRIPTIONS["professional"])
    length_guide = LENGTH_GUIDANCE.get(length, LENGTH_GUIDANCE["medium"])

    return f"""Write a LinkedIn post about: {topic}

Requirements:
- Start with a strong hook that grabs attention
- Provide useful, actionable information
- Use a {tone_desc} tone
- {length_guide}
- Write in a natural human voice — avoid generic AI phrasing
- Do NOT include fake statistics or fabricated personal experiences
- Do NOT make unsupported claims
- Use emojis sparingly (0-2 max)
- End with 3-5 relevant hashtags
- Suitable for a technical professional audience
- Do NOT use tools, read files, or run commands
- Return ONLY the post content, no preamble or explanation"""


def _generate_with_cursor_subprocess(prompt: str) -> str:
    """Run Cursor SDK in a separate process (avoids Windows socket conflicts with uvicorn)."""
    runner = f"""
import json, sys
from cursor_sdk import Agent, AgentOptions, CursorAgentError, LocalAgentOptions

prompt = json.loads(sys.argv[1])
api_key = json.loads(sys.argv[2])
model = json.loads(sys.argv[3])
cwd = json.loads(sys.argv[4])

try:
    result = Agent.prompt(
        prompt,
        AgentOptions(
            api_key=api_key,
            model=model,
            local=LocalAgentOptions(cwd=cwd),
        ),
    )
    if result.status == "error":
        print(json.dumps({{"error": result.result or "Cursor agent run failed."}}))
    else:
        print(json.dumps({{"content": (result.result or "").strip()}}))
except CursorAgentError as exc:
    print(json.dumps({{"error": exc.message}}))
except Exception as exc:
    print(json.dumps({{"error": str(exc)}}))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-c", runner, prompt, settings.cursor_api_key, settings.cursor_model, str(settings.base_dir)],
            capture_output=True,
            text=True,
            timeout=180,
            cwd=str(settings.base_dir),
        )
    except subprocess.TimeoutExpired as exc:
        raise AIError("Cursor generation timed out.", "AI generation timed out. Please try again.") from exc

    if proc.returncode != 0 and not proc.stdout.strip():
        stderr = (proc.stderr or "").strip() or "Unknown subprocess error"
        logger.error("Cursor subprocess failed: %s", stderr)
        raise AIError(stderr, "AI generation failed. Please try again later.")

    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError) as exc:
        logger.error("Cursor subprocess bad output: stdout=%s stderr=%s", proc.stdout, proc.stderr)
        raise AIError("Invalid Cursor response.", "AI generation failed. Please try again later.") from exc

    if "error" in data:
        raise AIError(data["error"], f"Cursor generation failed: {data['error']}")

    content = (data.get("content") or "").strip()
    if not content:
        raise AIError("Empty response from Cursor.", "Cursor returned no content. Please try again.")
    return content


class AIService:
    def is_available(self) -> bool:
        return settings.ai_enabled

    def provider_name(self) -> str:
        return settings.active_ai_provider

    async def generate_post(self, topic: str, tone: str = "professional", length: str = "medium") -> str:
        if not self.is_available():
            raise AIError(
                "No AI provider configured.",
                "Add ANTHROPIC_API_KEY or CURSOR_API_KEY to your .env file.",
            )

        prompt = _build_prompt(topic, tone, length)
        provider = settings.active_ai_provider

        if provider == "anthropic":
            logger.info("Generating LinkedIn post with Anthropic model %s", settings.anthropic_model)
            try:
                import asyncio

                content = await asyncio.to_thread(anthropic_generate_text, prompt)
                logger.info("Anthropic post generated successfully for topic: %s", topic[:50])
                return content
            except AIError:
                raise
            except Exception as exc:
                logger.error("Anthropic generation error: %s", exc)
                raise AIError(str(exc), "AI generation failed. Please try again later.") from exc

        if provider == "cursor":
            logger.info("Generating LinkedIn post with Cursor model %s", settings.cursor_model)
            try:
                import asyncio

                content = await asyncio.to_thread(_generate_with_cursor_subprocess, prompt)
                logger.info("Cursor post generated successfully for topic: %s", topic[:50])
                return content
            except AIError:
                raise
            except Exception as exc:
                logger.error("Cursor generation error: %s", exc)
                raise AIError(str(exc), "AI generation failed. Please try again later.") from exc

        raise AIError("No AI provider available.", "Configure ANTHROPIC_API_KEY or CURSOR_API_KEY.")


ai_service = AIService()
