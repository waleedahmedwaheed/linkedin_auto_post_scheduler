"""Delete all posts and seed 10 trending AI posts with OpenAI images + videos.

Usage:
    venv\\Scripts\\python.exe scripts\\reset_and_seed_trending_posts.py
    venv\\Scripts\\python.exe scripts\\reset_and_seed_trending_posts.py --skip-video
    venv\\Scripts\\python.exe scripts\\reset_and_seed_trending_posts.py --dry-run
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

# Force OpenAI for media generation before app settings load
os.environ["IMAGE_PROVIDER"] = "openai"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_directories, settings
from app.database import SessionLocal, init_db
from app.models import PostStatus
from app.services.local_image_generator import generate_linkedin_image, make_slug_image_path
from app.services.openai_image_generator import generate_linkedin_image_openai
from app.services.openai_video_generator import generate_linkedin_video_openai
from app.exceptions import AppError
from app.services.post_service import PostService
from app.utils.media import make_slug_video_path
from app.utils.slug import slugify


@dataclass
class TrendingPostSpec:
    title: str
    content: str
    image_style: str
    image_concept: str
    generate_video: bool
    video_concept: str


TRENDING_POSTS: list[TrendingPostSpec] = [
    TrendingPostSpec(
        title="Agentic AI Is Entering Production",
        content="""Most teams are still demoing agents. The winners are shipping them with guardrails.

What changed in 2026:
→ Agents now plan multi-step workflows, not just one tool call
→ Human approval gates are standard for external actions
→ Observability tracks every tool invocation end-to-end

The pattern that works:
1. Narrow tool scope (read → draft → submit, not "do anything")
2. Explicit failure modes and retry limits
3. Eval suites for agent trajectories, not just final outputs

Agentic AI isn't about autonomy on day one. It's about earning trust in small, measurable steps.

What's your biggest blocker for shipping agents to production?

#AgenticAI #AIEngineering #LLM #MLOps #GenAI #SoftwareArchitecture #Automation""",
        image_style="ai",
        image_concept="Autonomous AI agent orchestrating connected tool nodes in a dark command center, cyan workflow arrows",
        generate_video=True,
        video_concept="Animated network of AI agent nodes passing tasks between tools, smooth dolly shot",
    ),
    TrendingPostSpec(
        title="Small Language Models on the Edge",
        content="""Bigger isn't always better for production AI.

SLMs (1B–8B params) are having a moment because they:
→ Run on-device with low latency
→ Cost pennies per million tokens
→ Fine-tune fast on domain data
→ Pair well with cloud LLMs for routing

Smart architecture: SLM handles classification, extraction, and routing locally. Cloud LLM handles complex reasoning only when needed.

If your use case is structured and repetitive, you might not need GPT-class models at all.

Have you deployed an SLM in production yet?

#EdgeAI #SLM #LLM #OnDeviceAI #MLOps #AIEngineering #CostOptimization #Inference""",
        image_style="technical",
        image_concept="Tiny neural chip on edge device glowing green, data flowing to minimal cloud icon, split infographic",
        generate_video=True,
        video_concept="Microchip with pulsing neural network, data packets flowing to edge server rack",
    ),
    TrendingPostSpec(
        title="Multimodal RAG Changes the Game",
        content="""Text-only RAG is yesterday's baseline.

Multimodal RAG retrieves across:
→ PDFs and slides
→ Screenshots and diagrams
→ Tables and charts
→ Audio transcripts

The unlock: vision + embedding models that understand layout, not just raw text extraction.

Production tips:
• Chunk by semantic regions, not fixed token windows
• Store image/table captions alongside vectors
• Re-rank with a multimodal cross-encoder

When users ask about a chart in a 200-page report, text RAG fails silently. Multimodal RAG doesn't.

Are you indexing visuals yet, or still text-only?

#MultimodalAI #RAG #VectorDatabase #AIEngineering #LLM #GenAI #ComputerVision #Search""",
        image_style="architecture",
        image_concept="RAG pipeline with document, image, and chart icons merging into vector space, indigo palette",
        generate_video=True,
        video_concept="Documents and charts dissolving into glowing vector points, camera pan across retrieval flow",
    ),
    TrendingPostSpec(
        title="AI Coding Agents: Hype vs Reality",
        content="""AI coding agents can 10x your team — or create 10x the review debt.

What actually works today:
→ Scoped tasks: tests, refactors, migrations, boilerplate
→ Repo-aware context with explicit file boundaries
→ CI gates that block unreviewed agent commits

What still breaks:
→ Large architectural changes without human design
→ Silent dependency or security regressions
→ "It compiles" ≠ "it's correct"

Treat coding agents like junior engineers with infinite stamina: fast, helpful, needs supervision.

The best teams use agents for acceleration, not abdication.

How is your team using AI for code today?

#AICoding #DevTools #AIAgents #SoftwareEngineering #LLM #Copilot #DeveloperExperience #GenAI""",
        image_style="technical",
        image_concept="Split screen: AI robot arm writing code on one side, human reviewer approving on other, terminal aesthetic",
        generate_video=False,
        video_concept="",
    ),
    TrendingPostSpec(
        title="LLM Inference Cost Optimization",
        content="""Your LLM bill is a product design problem, not just an infra problem.

Levers that actually move spend:
1. Route by task complexity (small model first)
2. Semantic caching for repeat queries
3. Prompt compression and context trimming
4. Batch offline jobs vs real-time calls
5. Quantization (FP8/INT4) without quality loss on your eval set

Measure cost per successful outcome — not cost per token.

A "cheap" model with 35% retry rate is expensive.

What's one optimization that cut your AI costs meaningfully?

#MLOps #LLM #FinOps #CostOptimization #AIEngineering #Inference #CloudComputing #GenAI""",
        image_style="comparison",
        image_concept="Funnel diagram shrinking token spend from wide orange top to narrow gold bottom, cost metrics",
        generate_video=True,
        video_concept="Token stream funneling through optimization filters, numbers decreasing smoothly",
    ),
    TrendingPostSpec(
        title="AI Guardrails That Actually Work",
        content=""""Just add a system prompt" is not a safety strategy.

Production guardrails stack:
→ Input filters (PII, injection, jailbreak patterns)
→ Retrieval boundaries (only approved knowledge sources)
→ Output validators (schema, policy, toxicity)
→ Human review for high-risk actions

The goal isn't zero bad outputs — it's catching them before users or regulators do.

Log every blocked request. Review weekly. Update rules like you update code.

Safety is a loop, not a checkbox.

Which guardrail layer has saved you most in production?

#AISafety #LLM #ResponsibleAI #MLOps #AIEngineering #Guardrails #EnterpriseAI #Compliance""",
        image_style="professional",
        image_concept="Shield protecting LLM core with layered firewall rings, green safety indicators, corporate blue",
        generate_video=False,
        video_concept="",
    ),
    TrendingPostSpec(
        title="Voice AI Agents Go Mainstream",
        content="""Voice AI crossed the uncanny valley for customer workflows.

What's working in 2026:
→ Sub-second latency with streaming STT + TTS
→ Interruption handling ("actually, wait—")
→ Tool use mid-conversation (lookup, book, escalate)
→ Seamless handoff to human agents with full context

The hard part isn't speech quality anymore. It's state management across long, messy conversations.

If you're building voice AI, invest in conversation memory and escalation paths first.

Would you trust an AI agent for your own customer support call?

#VoiceAI #ConversationalAI #AIAgents #LLM #CustomerExperience #SpeechTech #GenAI #Product""",
        image_style="ai",
        image_concept="Sound wave orb surrounding conversational AI avatar, microphone and waveform UI, teal glow",
        generate_video=True,
        video_concept="Pulsing voice waveform orb morphing into AI assistant interface, cinematic lighting",
    ),
    TrendingPostSpec(
        title="Synthetic Data for Fine-Tuning",
        content="""Real data is gold. Synthetic data is the accelerator.

When synthetic data helps:
→ You need 10x more examples for a rare class
→ Privacy blocks sharing production records
→ Edge cases are too expensive to collect organically

When it hurts:
→ You amplify model biases from the generator
→ You train on patterns that don't exist in the wild
→ You skip human review of generated samples

Best practice: generate → filter → human spot-check → eval before training.

Synthetic data is a ingredient, not a replacement for domain truth.

Have you used synthetic data in a fine-tuning pipeline?

#SyntheticData #FineTuning #LLM #MachineLearning #DataEngineering #AIEngineering #MLOps #GenAI""",
        image_style="minimal",
        image_concept="Real data dots merging with generated holographic duplicates, clean white and slate palette",
        generate_video=False,
        video_concept="",
    ),
    TrendingPostSpec(
        title="MCP: The USB-C of AI Tools",
        content="""Model Context Protocol (MCP) is becoming the standard way LLMs talk to tools.

Why teams care:
→ One integration pattern for databases, APIs, and internal systems
→ Swap models without rewriting every connector
→ Cleaner security boundaries than ad-hoc function calling

Think of MCP as USB-C for AI: one port, many devices.

Early adopters are cutting agent integration time from weeks to days.

If you're building AI products with multiple backends, MCP is worth a serious look.

Are you standardizing on MCP or rolling custom tool layers?

#MCP #ModelContextProtocol #AIAgents #LLM #DeveloperTools #AIEngineering #APIs #GenAI""",
        image_style="architecture",
        image_concept="Central LLM hub with MCP ports connecting to database, API, and cloud icons, indigo connectors",
        generate_video=True,
        video_concept="Central hub with cables plugging into rotating service modules, clean tech animation",
    ),
    TrendingPostSpec(
        title="Real-Time AI Personalization",
        content="""Batch recommendations are legacy. Real-time AI personalization is the new bar.

Modern stack:
→ Event stream (clicks, views, purchases)
→ Feature store with low-latency lookups
→ Small model inference at the edge of the request path
→ Feedback loop updating preferences in seconds

The shift: from "what users like on average" to "what this user needs right now."

Latency budget matters. Personalization that arrives 3 seconds late feels broken.

Start with one surface (homepage, email, in-app). Measure lift. Then expand.

Where are you on the batch → real-time personalization journey?

#Personalization #RealTimeAI #MLOps #RecommendationSystems #AIEngineering #DataEngineering #LLM #Product""",
        image_style="professional",
        image_concept="Live user profile updating with streaming recommendation cards, blue dashboard, real-time charts",
        generate_video=True,
        video_concept="Dashboard tiles updating in real time with user preference streams, smooth UI motion",
    ),
]


def generate_post_image(title: str, content: str, path: Path, style: str, concept: str) -> str:
    """Return provider label: openai or local."""
    try:
        generate_linkedin_image_openai(
            title, content, path, style=style, visual_concept=concept,
        )
        return "openai"
    except AppError as exc:
        print(f"  WARN OpenAI image failed ({exc}), using local fallback...")
        generate_linkedin_image(title, content, path, style=style)
        return "local"
    except Exception as exc:
        print(f"  WARN OpenAI image failed ({exc}), using local fallback...")
        generate_linkedin_image(title, content, path, style=style)
        return "local"


def clear_media_files() -> tuple[int, int]:
    images_removed = 0
    videos_removed = 0
    if settings.linkedin_images_dir.is_dir():
        for f in settings.linkedin_images_dir.glob("*.png"):
            f.unlink(missing_ok=True)
            images_removed += 1
    videos_dir = settings.uploads_dir / "videos"
    if videos_dir.is_dir():
        for f in videos_dir.glob("*.mp4"):
            f.unlink(missing_ok=True)
            videos_removed += 1
    return images_removed, videos_removed


def verify_openai_config(skip_video: bool) -> None:
    if not settings.openai_api_key.strip():
        print("ERROR: OPENAI_API_KEY is not set in .env")
        print("Required:")
        print("  OPENAI_API_KEY=sk-...")
        print("  OPENAI_IMAGE_MODEL=dall-e-3")
        print("  IMAGE_PROVIDER=auto  (or openai)")
        if not skip_video:
            print("  OPENAI_VIDEO_MODEL=sora-2")
            print("  OPENAI_VIDEO_SECONDS=4  (allowed: 4, 8, 12)")
            print("  OPENAI_VIDEO_SIZE=1280x720")
        sys.exit(1)
    print(f"OpenAI configured — images: {settings.openai_image_model}, videos: {settings.openai_video_model if not skip_video else 'skipped'}")


def seed_trending_posts(*, skip_video: bool = False, dry_run: bool = False) -> None:
    ensure_directories()
    init_db()
    verify_openai_config(skip_video)

    if dry_run:
        print(f"DRY RUN — would create {len(TRENDING_POSTS)} posts")
        for i, spec in enumerate(TRENDING_POSTS, 1):
            vid = "video" if spec.generate_video and not skip_video else "no video"
            print(f"  [{i}] {spec.title} ({vid})")
        return

    img_removed, vid_removed = clear_media_files()
    print(f"Cleared {img_removed} image(s) and {vid_removed} video(s)")

    db = SessionLocal()
    try:
        service = PostService(db)
        deleted = service.delete_all_posts()
        print(f"Deleted {deleted} post(s) from database")

        for idx, spec in enumerate(TRENDING_POSTS, 1):
            print(f"\n[{idx}/{len(TRENDING_POSTS)}] {spec.title}")

            post = service.create_post(
                title=spec.title,
                content=spec.content,
                status=PostStatus.DRAFT.value,
            )
            slug = slugify(post.title, post_id=post.id)
            image_path = make_slug_image_path(slug, settings.linkedin_images_dir)

            print("  -> Generating image...")
            provider = generate_post_image(
                post.title, post.content, image_path, spec.image_style, spec.image_concept,
            )
            post.image_path = str(image_path.resolve())
            post.image_generated_at = datetime.now(timezone.utc)
            post.image_style = spec.image_style
            print(f"  OK Image ({provider}): {image_path.name}")

            if spec.generate_video and not skip_video:
                video_path = make_slug_video_path(slug, settings.uploads_dir / "videos")
                print("  -> Generating OpenAI video (Sora, may take several minutes)...")
                try:
                    generate_linkedin_video_openai(
                        post.title,
                        spec.video_concept,
                        video_path,
                    )
                    post.video_path = str(video_path.resolve())
                    post.video_generated_at = datetime.now(timezone.utc)
                    print(f"  OK Video: {video_path.name}")
                except AppError as exc:
                    print(f"  WARN Video skipped: {exc}")
                except Exception as exc:
                    print(f"  WARN Video skipped: {exc}")

            db.commit()
            db.refresh(post)

        total = len(TRENDING_POSTS)
        print(f"\nDone - {total} draft posts created.")
        print("Open http://127.0.0.1:8000 to review, schedule, or publish.")
        if not settings.openai_api_key.strip():
            print("\nNOTE: Set a valid OPENAI_API_KEY in .env to use DALL-E images and Sora videos.")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset DB and seed 10 trending AI posts with OpenAI media.")
    parser.add_argument("--skip-video", action="store_true", help="Generate images only (faster, cheaper)")
    parser.add_argument("--dry-run", action="store_true", help="Preview without deleting or generating")
    args = parser.parse_args()
    seed_trending_posts(skip_video=args.skip_video, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
