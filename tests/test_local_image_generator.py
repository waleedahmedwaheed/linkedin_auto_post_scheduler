"""Tests for local Pillow image generation."""

import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.local_image_generator import (
    IMAGE_HEIGHT,
    IMAGE_WIDTH,
    LayoutType,
    VisualScene,
    extract_visual_content,
    generate_linkedin_image,
    make_output_path,
)
from app.services.image_service import ImageService
from app.database import SessionLocal, init_db
from app.models import PostStatus
from app.services.post_service import PostService


@pytest.fixture
def tmp_output(tmp_path):
    return tmp_path / "test_image.png"


def test_image_dimensions(tmp_output):
    generate_linkedin_image("RAG vs Fine-Tuning", "Compare RAG and fine-tuning approaches.", tmp_output)
    img = Image.open(tmp_output)
    assert img.size == (1200, 627)
    assert img.mode in ("RGB", "RGBA")


def test_topic_detection_comparison():
    vc = extract_visual_content("RAG vs Fine-Tuning", "When to use each approach.")
    assert vc.layout == LayoutType.COMPARISON
    assert vc.visual_scene == VisualScene.RAG_VS_FINETUNE


def test_topic_detection_ai_agents():
    vc = extract_visual_content(
        "Why AI Agents Are Changing Software Development",
        "Agents use tools to automate workflows.",
    )
    assert vc.visual_scene == VisualScene.AI_AGENT_ORCHESTRATION
    assert vc.headline == "AI Agents"


def test_headline_word_limit():
    vc = extract_visual_content(
        "This Is A Very Long Title That Should Be Truncated To Fit Properly",
        "Content here.",
    )
    assert len(vc.headline.split()) <= 5


def test_layout_process_flow():
    vc = extract_visual_content("React Performance Optimization", "Measure and optimize your app.")
    assert vc.visual_scene == VisualScene.REACT_PERFORMANCE


def test_unique_output_paths(tmp_path):
    p1 = make_output_path(1, tmp_path)
    p2 = make_output_path(1, tmp_path)
    assert p1 != p2
    assert "generated" in str(p1)


def test_all_styles_generate(tmp_output):
    for style in ("professional", "technical", "minimal", "architecture", "comparison", "ai"):
        out = tmp_output.parent / f"style_{style}.png"
        generate_linkedin_image("Test Title", "Test content for image.", out, style=style)
        img = Image.open(out)
        assert img.size == (IMAGE_WIDTH, IMAGE_HEIGHT)


def test_font_fallback_generates_without_crash(tmp_output):
    generate_linkedin_image("Short", "Body", tmp_output)
    assert tmp_output.exists()
    assert tmp_output.stat().st_size > 1000


def test_db_image_generation(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.image_service.settings.openai_api_key", "")
    monkeypatch.setattr(
        "app.services.image_service.make_slug_image_path",
        lambda slug, _dir: tmp_path / f"{slug}.png",
    )
    init_db()
    service = PostService(db_session)
    post = service.create_post(title="LLM Evals", content="Testing before launch.", status=PostStatus.DRAFT.value)
    result = ImageService(db_session).generate_for_post(post, style="professional")
    assert result["success"] is True
    assert Path(result["image_path"]).exists()
    assert post.image_generated_at is not None
    assert post.image_style == "professional"


def test_regenerate_overwrites_slug_file(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.image_service.settings.openai_api_key", "")
    monkeypatch.setattr(
        "app.services.image_service.make_slug_image_path",
        lambda slug, _dir: tmp_path / f"{slug}.png",
    )
    service = PostService(db_session)
    post = service.create_post(title="RAG", content="Retrieval content", status=PostStatus.DRAFT.value)
    img_svc = ImageService(db_session)
    r1 = img_svc.generate_for_post(post)
    r2 = img_svc.generate_for_post(post, regenerate=True)
    assert r1["image_path"] == r2["image_path"]
    assert Path(r2["image_path"]).exists()
    assert post.image_generated_at is not None


def test_delete_image(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.image_service.settings.openai_api_key", "")
    monkeypatch.setattr(
        "app.services.image_service.make_slug_image_path",
        lambda slug, _dir: tmp_path / f"{slug}.png",
    )
    service = PostService(db_session)
    post = service.create_post(title="Delete Test", content="Content", status=PostStatus.DRAFT.value)
    img_svc = ImageService(db_session)
    result = img_svc.generate_for_post(post)
    path = Path(result["image_path"])
    assert path.exists()
    img_svc.delete_image(post)
    assert post.image_path is None
    assert post.image_generated_at is None
