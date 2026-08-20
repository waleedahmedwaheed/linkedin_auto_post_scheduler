"""OpenAI image generation for LinkedIn post graphics."""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path

import httpx
from openai import OpenAI
from PIL import Image

from app.config import settings
from app.exceptions import AppError
from app.services.local_image_generator import IMAGE_HEIGHT, IMAGE_WIDTH

GPT_IMAGE_MODELS = {"gpt-image-1", "gpt-image-1-mini", "gpt-image-1.5", "gpt-image-2", "gpt-image-2-2026-04-21", "chatgpt-image-latest"}

# Unique color identity per topic — avoids all-purple / all-blue batches
TOPIC_COLOR_PALETTES: list[dict[str, str]] = [
    {
        "id": "cyan-coral",
        "background": "deep charcoal #0b1220",
        "primary": "electric cyan #06b6d4",
        "secondary": "coral #f97316",
        "mood": "agentic workflows, connected nodes",
    },
    {
        "id": "emerald-mint",
        "background": "dark forest #071a14",
        "primary": "emerald #10b981",
        "secondary": "mint #6ee7b7",
        "mood": "edge computing, on-device AI",
    },
    {
        "id": "violet-amber",
        "background": "midnight plum #1a1033",
        "primary": "soft violet #8b5cf6",
        "secondary": "warm amber #f59e0b",
        "mood": "multimodal data fusion",
    },
    {
        "id": "slate-lime",
        "background": "dark slate #111827",
        "primary": "lime green #84cc16",
        "secondary": "cool gray #94a3b8",
        "mood": "coding agents, developer tools",
    },
    {
        "id": "bronze-gold",
        "background": "espresso #1c1408",
        "primary": "burnt orange #ea580c",
        "secondary": "gold #fbbf24",
        "mood": "cost optimization, efficiency funnel",
    },
    {
        "id": "teal-lime",
        "background": "deep navy #0a1628",
        "primary": "teal #14b8a6",
        "secondary": "lime #a3e635",
        "mood": "safety guardrails, shields",
    },
    {
        "id": "sky-indigo",
        "background": "dark ocean #0c1929",
        "primary": "sky blue #38bdf8",
        "secondary": "indigo #6366f1",
        "mood": "voice AI, sound waves",
    },
    {
        "id": "rose-stone",
        "background": "warm charcoal #1c1917",
        "primary": "rose #f43f5e",
        "secondary": "stone beige #d6d3d1",
        "mood": "synthetic data, datasets",
    },
    {
        "id": "fuchsia-cyan",
        "background": "black-blue #0a0e1a",
        "primary": "fuchsia #d946ef",
        "secondary": "cyan #22d3ee",
        "mood": "MCP tool connectors, hubs",
    },
    {
        "id": "blue-green",
        "background": "dark pine #0f172a",
        "primary": "royal blue #3b82f6",
        "secondary": "green #22c55e",
        "mood": "real-time personalization streams",
    },
    {
        "id": "crimson-silver",
        "background": "graphite #18181b",
        "primary": "crimson #dc2626",
        "secondary": "silver #cbd5e1",
        "mood": "high-stakes production systems",
    },
    {
        "id": "sunset-teal",
        "background": "twilight #1e1b4b",
        "primary": "sunset pink #fb7185",
        "secondary": "teal #2dd4bf",
        "mood": "innovation, emerging tech",
    },
]

TITLE_PALETTE_HINTS: list[tuple[str, str]] = [
    ("agentic", "cyan-coral"),
    ("small language", "emerald-mint"),
    ("edge", "emerald-mint"),
    ("multimodal", "violet-amber"),
    ("rag", "violet-amber"),
    ("coding agent", "slate-lime"),
    ("cost", "bronze-gold"),
    ("inference", "bronze-gold"),
    ("guardrail", "teal-lime"),
    ("safety", "teal-lime"),
    ("voice", "sky-indigo"),
    ("synthetic", "rose-stone"),
    ("fine-tuning", "rose-stone"),
    ("mcp", "fuchsia-cyan"),
    ("personalization", "blue-green"),
    ("real-time", "blue-green"),
]

STYLE_LAYOUT_HINTS: dict[str, str] = {
    "professional": "clean corporate layout, structured grid",
    "technical": "developer dashboard layout, precise alignment",
    "minimal": "minimal flat layout, generous whitespace",
    "architecture": "system diagram layout, layered components",
    "comparison": "split-panel comparison layout",
    "ai": "modern infographic layout, visual flow arrows",
    "3d": "detailed 3D tech scene filling the frame with flat headline text above",
}


def _3d_design_block() -> str:
    return (
        "3D SCENE STYLE (mandatory — inspired by premium tech stock photography): "
        "Build a richly detailed 3D environment — hexagonal honeycomb grids, circuit-board surfaces, "
        "glowing PCB traces, microchip dies, data streams, glass panels, metallic connectors, "
        "and topic-relevant 3D models (servers, chips, neural nodes, documents, waveforms). "
        "Layer multiple depth planes: sharp mid-ground models, soft bokeh foreground/background. "
        "Cinematic lighting — volumetric glow, neon edge highlights, ambient occlusion, "
        "realistic shadows, specular reflections on chrome and glass. "
        "Octane/Cinema4D/Blender render quality with micro-detail texture on every surface. "
        "The 3D scene must feel dense, intricate, and photoreal — NOT sparse, NOT clip-art, "
        "NOT simple isometric blocks with flat colors. "
        "FORBIDDEN: extruded 3D letter typography, 3D text meshes, purple AI gradient clichés."
    )


def _3d_layout_rules(short_title: str) -> str:
    return (
        "LAYOUT RULES (critical): "
        "DO NOT put a large title or headline banner at the top of the image — "
        "the LinkedIn post already has the title in the caption. "
        "Fill the frame with the detailed 3D architecture / system scene only. "
        "Small pedestal or module labels are OK (e.g. Planner, Retriever). "
        "Keep all elements inside 8% safe padding on every side. "
        "FORBIDDEN: large white title text, headline overlays, extruded 3D letter titles. "
        "No dense paragraph text, watermarks, logos, or fake brand names."
    )


TITLE_3D_SCENE_HINTS: list[tuple[str, str]] = [
    (
        "agentic",
        "orchestration hub: chrome agent avatars on hex platforms, glowing tool API connectors, "
        "workflow cables, holographic task queues, approval gate panels, observability dashboards",
    ),
    (
        "small language",
        "edge processor close-up: tiny SLM chip die on hex motherboard, on-device RAM modules, "
        "minimal cloud link beam, green inference pulse paths, thermal vents, micro capacitors",
    ),
    (
        "edge",
        "edge processor close-up: tiny SLM chip die on hex motherboard, on-device RAM modules, "
        "minimal cloud link beam, green inference pulse paths, thermal vents, micro capacitors",
    ),
    (
        "multimodal",
        "RAG vault: PDF pages, chart shards, image tiles, and audio waveforms dissolving into "
        "glowing vector hex cells, cross-encoder re-ranker prism, embedding lattice structure",
    ),
    (
        "rag",
        "retrieval engine: hex storage vault with document stacks, vector index crystals, "
        "query beam through circuit paths, reranker gateway, semantic chunk tiles",
    ),
    (
        "coding agent",
        "dev environment in 3D: floating IDE glass panels, git branch tree, code bracket sculptures, "
        "terminal mesh, diff highlight cubes, CI pipeline conveyor on circuit board",
    ),
    (
        "cost",
        "optimization funnel: golden token coins flowing through compression gears, "
        "KV-cache cylinders, batching scheduler dial, cost meter hologram on hex grid",
    ),
    (
        "inference",
        "GPU cluster macro: H100 die with neon thermal paths, tensor core arrays, "
        "memory bandwidth rivers, quantization layer stacks in honeycomb rack",
    ),
    (
        "guardrail",
        "safety fortress: embossed shield in chrome hex cell, policy filter gates, "
        "red-team probe beams blocked by barrier walls, audit log scrolls, compliance seals",
    ),
    (
        "voice",
        "voice AI studio: 3D microphone mesh, soundwave ripples through hex channels, "
        "STT/TTS pipeline nodes, waveform spectrogram glass, latency timer rings",
    ),
    (
        "synthetic",
        "data foundry: synthetic data crystals growing from PCB hex tiles, "
        "generative model forge, label tag prisms, quality filter sieves, dataset conveyor",
    ),
    (
        "fine-tuning",
        "training lab: neural weight matrix as glowing 3D lattice, LoRA adapter modules, "
        "gradient descent spiral, checkpoint vault cylinders on circuit surface",
    ),
    (
        "mcp",
        "tool hub: USB-C style MCP connector as chrome centerpiece, tool plugin hex slots, "
        "protocol handshake beams, API endpoint nodes, standardized adapter bridges",
    ),
    (
        "personalization",
        "real-time pipeline: user profile orbs, feature store cylinders, recommendation engine core, "
        "A/B test split paths, live event streams racing through glowing hex channels",
    ),
    (
        "real-time",
        "live stream processor: pulsing data packets through hex channels, "
        "sub-100ms latency gauges, event bus architecture, personalization feedback loops",
    ),
]


def visual_concept_for_3d(title: str) -> str:
    """Cinematic 3D scene description tailored to the post topic."""
    lower = title.lower()
    for hint, scene in TITLE_3D_SCENE_HINTS:
        if hint in lower:
            return scene
    return "futuristic AI processor with glowing hexagonal grid and circuit board depth"


def palette_for_title(title: str) -> dict[str, str]:
    """Pick a distinct color palette for a post title."""
    lower = title.lower()
    by_id = {p["id"]: p for p in TOPIC_COLOR_PALETTES}
    for hint, palette_id in TITLE_PALETTE_HINTS:
        if hint in lower and palette_id in by_id:
            return by_id[palette_id]
    idx = sum(ord(c) for c in title) % len(TOPIC_COLOR_PALETTES)
    return TOPIC_COLOR_PALETTES[idx]


def _color_prompt_block(palette: dict[str, str]) -> str:
    return (
        f"COLOR PALETTE (mandatory — palette id: {palette['id']}): "
        f"Background {palette['background']}, primary accent {palette['primary']}, "
        f"secondary accent {palette['secondary']}. Mood: {palette['mood']}. "
        "Use these exact colors as the dominant scheme. "
        "Do NOT use generic purple AI gradients, do NOT use default LinkedIn blue for everything, "
        "do NOT repeat the same color scheme as a typical tech banner. "
        "Each graphic must feel visually unique."
    )


def _clean_snippet(text: str, max_chars: int = 280) -> str:
    text = re.sub(r"#\w+", "", text)
    text = re.sub(r"\s+", " ", text.strip())
    return text[:max_chars]


LINKEDIN_ASPECT = IMAGE_WIDTH / IMAGE_HEIGHT  # ~1.914


def build_openai_prompt(
    title: str,
    content: str,
    style: str = "professional",
    visual_concept: str | None = None,
) -> str:
    """Build an OpenAI prompt for a professional LinkedIn cover graphic."""
    layout_hint = STYLE_LAYOUT_HINTS.get(style, STYLE_LAYOUT_HINTS["professional"])
    palette = palette_for_title(title)
    snippet = _clean_snippet(content)
    concept = visual_concept or (visual_concept_for_3d(title) if style == "3d" else f"Visual metaphor for {title}")
    short_title = " ".join(title.split()[:6])

    if style == "3d":
        return (
            f"Ultra-premium LinkedIn post cover graphic, wide landscape banner (1.91:1). "
            f"Topic: \"{short_title}\". "
            f"3D scene concept: {concept}. "
            f"Context mood: {snippet}. "
            f"Layout: {layout_hint}. "
            f"{_3d_design_block()} "
            f"{_color_prompt_block(palette)} "
            f"{_3d_layout_rules(short_title)}"
        )

    return (
        f"Professional LinkedIn post cover graphic, wide landscape banner (1.91:1). "
        f"Topic: \"{short_title}\". "
        f"Visual concept: {concept}. "
        f"Context: {snippet}. "
        f"Layout: {layout_hint}. "
        f"{_color_prompt_block(palette)} "
        "LAYOUT RULES (critical): "
        f"Place the main headline \"{short_title}\" in the upper area with at least 12% empty margin from the top edge. "
        "Keep all text and icons inside a safe inner frame with 10% padding on every side — nothing clipped or touching borders. "
        "Title must be fully visible, not cut off. "
        "Main diagram/flow centered in the middle and lower two-thirds. "
        "Balanced whitespace, clean grid alignment. "
        "Short headline only (max 6 words), minimal labels. "
        "No watermarks, no logos, no fake brand names, no dense paragraphs."
    )


def _crop_resize_linkedin(img: Image.Image) -> Image.Image:
    """Fit to LinkedIn 1200x627 — top-align when cropping height so titles stay visible."""
    target_ratio = LINKEDIN_ASPECT
    w, h = img.size
    current = w / h

    if current > target_ratio:
        # Too wide — trim sides, keep full height
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    else:
        # Too tall — keep the TOP (headline zone), trim from bottom only
        new_h = int(w / target_ratio)
        new_h = min(new_h, h)
        img = img.crop((0, 0, w, new_h))

    return img.resize((IMAGE_WIDTH, IMAGE_HEIGHT), Image.Resampling.LANCZOS)


def _is_gpt_image_model(model: str) -> bool:
    return model.startswith("gpt-image") or model == "chatgpt-image-latest"


def _image_request_kwargs(model: str) -> dict:
    """Build model-specific API kwargs."""
    if _is_gpt_image_model(model):
        size = settings.openai_image_size
        gpt2_sizes = {"1024x1024", "1024x1536", "1536x1024", "2000x1000", "2000x667", "auto"}
        gpt15_sizes = {"1024x1024", "1024x1536", "1536x1024", "auto"}
        allowed = gpt2_sizes if model.startswith("gpt-image-2") else gpt15_sizes
        if size not in allowed:
            size = "2000x1000" if model.startswith("gpt-image-2") else "1536x1024"
        quality = settings.openai_image_quality
        if quality not in {"low", "medium", "high"}:
            quality = "high"
        return {"model": model, "size": size, "quality": quality}
    return {
        "model": model,
        "size": settings.openai_image_size,
        "quality": settings.openai_image_quality,
        "response_format": "url",
    }


def _download_image(url: str) -> bytes:
    with httpx.Client(timeout=120.0) as client:
        response = client.get(url)
        response.raise_for_status()
        return response.content


def _extract_image_bytes(result) -> bytes:
    if not result.data:
        raise AppError("OpenAI returned no image.", "Try again or check your API quota.")
    item = result.data[0]
    if item.b64_json:
        return base64.b64decode(item.b64_json)
    if item.url:
        return _download_image(item.url)
    raise AppError("OpenAI returned no image data.", "Try again or check your API quota.")


def generate_linkedin_image_openai(
    title: str,
    content: str,
    output_path: str | Path,
    style: str = "professional",
    visual_concept: str | None = None,
) -> Path:
    """Generate a LinkedIn image via OpenAI and save as 1200x627 PNG."""
    if not settings.openai_api_key.strip():
        raise AppError(
            "OpenAI API key not configured.",
            "Add OPENAI_API_KEY to your .env file.",
        )

    client = OpenAI(api_key=settings.openai_api_key)
    prompt = build_openai_prompt(title, content, style, visual_concept=visual_concept)
    model = settings.openai_image_model
    kwargs = _image_request_kwargs(model)

    try:
        result = client.images.generate(prompt=prompt, n=1, **kwargs)
    except Exception as exc:
        raise AppError(
            "OpenAI image generation failed.",
            str(exc),
        ) from exc

    raw = _extract_image_bytes(result)
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    img = _crop_resize_linkedin(img)

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)
    return path
