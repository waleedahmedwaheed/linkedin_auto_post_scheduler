"""Local LinkedIn image generation — professional editorial style via Pillow."""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable

from PIL import Image, ImageDraw, ImageFont

IMAGE_WIDTH = 1200
IMAGE_HEIGHT = 627

MARGIN_X = 64
MARGIN_Y = 48
HEADER_MAX_W = 620
DIAGRAM_TOP = 168
DIAGRAM_BOTTOM = 580
CARD_RADIUS = 10


class VisualScene(str, Enum):
    RAG_VS_FINETUNE = "rag_vs_finetune"
    AI_AGENT_ORCHESTRATION = "ai_agent_orchestration"
    VECTOR_EMBEDDING_SPACE = "vector_embedding_space"
    PROMPT_LAYER_STACK = "prompt_layer_stack"
    LLM_EVAL_GAUGES = "llm_eval_gauges"
    COST_OPTIMIZATION_FUNNEL = "cost_optimization_funnel"
    DEMO_TO_PRODUCTION = "demo_to_production"
    REACT_PERFORMANCE = "react_performance"
    PLAYWRIGHT_AUTOMATION = "playwright_automation"
    ABSTRACT_NEURAL = "abstract_neural"


class LayoutType(str, Enum):
    TECH_ARCHITECTURE = "TECH_ARCHITECTURE"
    COMPARISON = "COMPARISON"
    PROCESS_FLOW = "PROCESS_FLOW"
    BIG_HEADLINE = "BIG_HEADLINE"
    THREE_POINTS = "THREE_POINTS"
    CODE_CONCEPT = "CODE_CONCEPT"
    AI_CONCEPT = "AI_CONCEPT"


# Unified professional base — accent only changes per topic
PRO_BASE: dict[str, str] = {
    "bg_top": "#080c14",
    "bg_bottom": "#111827",
    "text": "#f9fafb",
    "muted": "#9ca3af",
    "card": "#151c2c",
    "card_border": "#243044",
    "line": "#334155",
}

SCENE_ACCENTS: dict[VisualScene, dict[str, str]] = {
    VisualScene.RAG_VS_FINETUNE: {"accent": "#0a66c2", "accent2": "#f97316", "glow": "#0a66c2"},
    VisualScene.AI_AGENT_ORCHESTRATION: {"accent": "#06b6d4", "accent2": "#3b82f6", "glow": "#06b6d4"},
    VisualScene.VECTOR_EMBEDDING_SPACE: {"accent": "#10b981", "accent2": "#34d399", "glow": "#10b981"},
    VisualScene.PROMPT_LAYER_STACK: {"accent": "#6366f1", "accent2": "#818cf8", "glow": "#6366f1"},
    VisualScene.LLM_EVAL_GAUGES: {"accent": "#22c55e", "accent2": "#eab308", "glow": "#22c55e"},
    VisualScene.COST_OPTIMIZATION_FUNNEL: {"accent": "#f59e0b", "accent2": "#fbbf24", "glow": "#f59e0b"},
    VisualScene.DEMO_TO_PRODUCTION: {"accent": "#3b82f6", "accent2": "#22c55e", "glow": "#3b82f6"},
    VisualScene.REACT_PERFORMANCE: {"accent": "#38bdf8", "accent2": "#0ea5e9", "glow": "#38bdf8"},
    VisualScene.PLAYWRIGHT_AUTOMATION: {"accent": "#f97316", "accent2": "#22d3ee", "glow": "#f97316"},
    VisualScene.ABSTRACT_NEURAL: {"accent": "#0a66c2", "accent2": "#60a5fa", "glow": "#0a66c2"},
}

STYLE_PALETTES: dict[str, dict[str, str]] = {
    "professional": {**PRO_BASE, **SCENE_ACCENTS[VisualScene.ABSTRACT_NEURAL]},
    "ai": {**PRO_BASE, "accent": "#0ea5e9", "accent2": "#22d3ee", "glow": "#0ea5e9"},
    "technical": {**PRO_BASE, "accent": "#06b6d4", "accent2": "#22d3ee", "glow": "#06b6d4"},
    "minimal": {
        "bg_top": "#f8fafc", "bg_bottom": "#eef2f7",
        "text": "#0f172a", "muted": "#64748b",
        "card": "#ffffff", "card_border": "#e2e8f0", "line": "#cbd5e1",
        "accent": "#0a66c2", "accent2": "#2563eb", "glow": "#0a66c2",
    },
    "architecture": {**PRO_BASE, "accent": "#6366f1", "accent2": "#818cf8", "glow": "#6366f1"},
    "comparison": {**PRO_BASE, "accent": "#0a66c2", "accent2": "#f97316", "glow": "#0a66c2"},
    "3d": {**PRO_BASE, "accent": "#f97316", "accent2": "#22d3ee", "glow": "#f97316"},
}


def _palette_for_scene(scene: VisualScene, style: str) -> dict[str, str]:
    base = STYLE_PALETTES.get(style, STYLE_PALETTES["professional"])
    if style == "minimal":
        return base
    accents = SCENE_ACCENTS.get(scene, SCENE_ACCENTS[VisualScene.ABSTRACT_NEURAL])
    return {**PRO_BASE, **accents}


@dataclass
class StepSpec:
    label: str
    icon: str = ""


@dataclass
class SceneConfig:
    subtitle: str
    left_label: str = ""
    right_label: str = ""
    left_steps: list[StepSpec] = field(default_factory=list)
    right_steps: list[StepSpec] = field(default_factory=list)
    flow_steps: list[StepSpec] = field(default_factory=list)
    layer_steps: list[StepSpec] = field(default_factory=list)
    gauge_labels: list[str] = field(default_factory=list)
    funnel_labels: list[str] = field(default_factory=list)


SCENE_CONFIGS: dict[VisualScene, SceneConfig] = {
    VisualScene.PLAYWRIGHT_AUTOMATION: SceneConfig(
        subtitle="Scheduler → FastAPI → Playwright → LinkedIn → SQLite",
        flow_steps=[
            StepSpec("Scheduler"),
            StepSpec("FastAPI"),
            StepSpec("Playwright"),
            StepSpec("LinkedIn"),
            StepSpec("SQLite"),
        ],
    ),
    VisualScene.RAG_VS_FINETUNE: SceneConfig(
        subtitle="Retrieve external knowledge vs adapt model weights",
        left_label="RAG",
        right_label="Fine-Tuning",
        left_steps=[
            StepSpec("Knowledge base"),
            StepSpec("Vector retrieval"),
            StepSpec("Context injection"),
            StepSpec("LLM response"),
        ],
        right_steps=[
            StepSpec("Training dataset"),
            StepSpec("Weight adaptation"),
            StepSpec("Domain tuning"),
            StepSpec("Specialized LLM"),
        ],
    ),
    VisualScene.AI_AGENT_ORCHESTRATION: SceneConfig(
        subtitle="Plan, execute, and ship with autonomous AI workflows",
        flow_steps=[
            StepSpec("Define goal"),
            StepSpec("Agent plans"),
            StepSpec("Tool calls"),
            StepSpec("Validate"),
            StepSpec("Deploy"),
        ],
    ),
    VisualScene.VECTOR_EMBEDDING_SPACE: SceneConfig(
        subtitle="Chunk, embed, index, and retrieve similar vectors",
        flow_steps=[
            StepSpec("Documents"),
            StepSpec("Chunk"),
            StepSpec("Embed"),
            StepSpec("Index"),
            StepSpec("Retrieve"),
        ],
    ),
    VisualScene.PROMPT_LAYER_STACK: SceneConfig(
        subtitle="System role, context, task, and structured output",
        layer_steps=[
            StepSpec("System instructions"),
            StepSpec("Context / RAG"),
            StepSpec("User task"),
            StepSpec("Structured output"),
        ],
    ),
    VisualScene.LLM_EVAL_GAUGES: SceneConfig(
        subtitle="Measure accuracy, safety, and reliability before launch",
        gauge_labels=["Accuracy", "Safety", "Relevance"],
    ),
    VisualScene.COST_OPTIMIZATION_FUNNEL: SceneConfig(
        subtitle="Route, cache, trim, and monitor token spend",
        funnel_labels=["All requests", "Cache hit", "Smart routing", "Optimized spend"],
    ),
    VisualScene.DEMO_TO_PRODUCTION: SceneConfig(
        subtitle="From prototype to monitored production AI",
        flow_steps=[
            StepSpec("Prototype"),
            StepSpec("Eval suite"),
            StepSpec("Guardrails"),
            StepSpec("Observability"),
            StepSpec("Production"),
        ],
    ),
    VisualScene.REACT_PERFORMANCE: SceneConfig(
        subtitle="Profile, find bottlenecks, and optimize render speed",
        flow_steps=[
            StepSpec("Measure"),
            StepSpec("Profile"),
            StepSpec("Identify"),
            StepSpec("Optimize"),
            StepSpec("Ship"),
        ],
    ),
}


@dataclass
class VisualContent:
    main_topic: str
    headline: str
    subtitle: str = ""
    keywords: list[str] = field(default_factory=list)
    layout: LayoutType = LayoutType.BIG_HEADLINE
    visual_scene: VisualScene = VisualScene.ABSTRACT_NEURAL
    scene_config: SceneConfig | None = None
    seed: int = 42
    visual_concept: str = ""
    diagram_type: str = "graphic"
    flow_steps: list[str] = field(default_factory=list)
    comparison_left: list[str] = field(default_factory=list)
    comparison_right: list[str] = field(default_factory=list)
    comparison_left_label: str = ""
    comparison_right_label: str = ""
    points: list[str] = field(default_factory=list)
    code_snippet: str = ""


@dataclass(frozen=True)
class PostTemplate:
    match: Callable[[str, str], bool]
    headline: str
    topic: str
    scene: VisualScene
    layout: LayoutType = LayoutType.BIG_HEADLINE


POST_TEMPLATES: list[PostTemplate] = [
    PostTemplate(
        lambda t, c: any(k in (t + " " + c).lower() for k in ("playwright", "auto-poster", "autoposter", "linkedin auto")),
        "LinkedIn Auto-Poster",
        "Automation",
        VisualScene.PLAYWRIGHT_AUTOMATION,
        LayoutType.PROCESS_FLOW,
    ),
    PostTemplate(lambda t, c: "rag" in t.lower() and ("fine" in t.lower() or "tun" in t.lower()),
                 "RAG vs Fine-Tuning", "LLM", VisualScene.RAG_VS_FINETUNE, LayoutType.COMPARISON),
    PostTemplate(lambda t, c: "eval" in t.lower() and "llm" in t.lower(),
                 "LLM Evals", "LLM", VisualScene.LLM_EVAL_GAUGES, LayoutType.PROCESS_FLOW),
    PostTemplate(lambda t, c: "prompt" in t.lower() and "design" in t.lower(),
                 "Prompt Design", "LLM", VisualScene.PROMPT_LAYER_STACK, LayoutType.TECH_ARCHITECTURE),
    PostTemplate(lambda t, c: "agent" in t.lower() or "agentic" in t.lower(),
                 "AI Agents", "AI Engineering", VisualScene.AI_AGENT_ORCHESTRATION, LayoutType.PROCESS_FLOW),
    PostTemplate(lambda t, c: "vector" in t.lower(),
                 "Vector Databases", "RAG", VisualScene.VECTOR_EMBEDDING_SPACE, LayoutType.PROCESS_FLOW),
    PostTemplate(lambda t, c: "cost" in t.lower() and "llm" in t.lower(),
                 "LLM Cost Control", "MLOps", VisualScene.COST_OPTIMIZATION_FUNNEL, LayoutType.PROCESS_FLOW),
    PostTemplate(lambda t, c: "demo" in t.lower() and "production" in t.lower(),
                 "Demo → Production", "AI Engineering", VisualScene.DEMO_TO_PRODUCTION, LayoutType.PROCESS_FLOW),
    PostTemplate(lambda t, c: "react" in t.lower() and "performance" in t.lower(),
                 "React Performance", "Frontend", VisualScene.REACT_PERFORMANCE, LayoutType.PROCESS_FLOW),
]


def _truncate_words(text: str, max_words: int) -> str:
    words = text.split()
    return text if len(words) <= max_words else " ".join(words[:max_words])


def _title_seed(title: str) -> int:
    return sum(ord(c) for c in title) % 10000


def extract_visual_content(title: str, content: str, style: str = "professional") -> VisualContent:
    seed = _title_seed(title)
    for tmpl in POST_TEMPLATES:
        if tmpl.match(title, content):
            cfg = SCENE_CONFIGS[tmpl.scene]
            return VisualContent(
                main_topic=tmpl.topic,
                headline=tmpl.headline,
                subtitle=cfg.subtitle,
                keywords=[tmpl.topic],
                layout=tmpl.layout,
                visual_scene=tmpl.scene,
                scene_config=cfg,
                seed=seed,
                visual_concept=tmpl.scene.value,
            )
    return VisualContent(
        main_topic="Tech",
        headline=_truncate_words(re.sub(r"\s+", " ", title.strip()), 5),
        subtitle="Engineering insights",
        layout=LayoutType.BIG_HEADLINE,
        visual_scene=VisualScene.ABSTRACT_NEURAL,
        scene_config=SCENE_CONFIGS.get(VisualScene.ABSTRACT_NEURAL),
        seed=seed,
    )


class FontLoader:
    PATHS = {
        "bold": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "regular": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"],
        "semibold": ["C:/Windows/Fonts/segoeuisb.ttf", "C:/Windows/Fonts/segoeuib.ttf"],
    }

    @classmethod
    def load(cls, size: int, weight: str = "regular"):
        for path in cls.PATHS.get(weight, cls.PATHS["regular"]):
            if Path(path).exists():
                return ImageFont.truetype(path, size)
        return ImageFont.load_default()


def _hex(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _text_size(draw, text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0], b[3] - b[1]


def _alpha_composite(base: Image.Image, overlay: Image.Image) -> Image.Image:
    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def _with_alpha(color: tuple[int, int, int], alpha: float) -> tuple[int, int, int, int]:
    return color[0], color[1], color[2], int(255 * alpha)


class ProfessionalRenderer:
    """Clean editorial LinkedIn graphics — typography + minimal geometry."""

    def __init__(self, palette: dict[str, str]):
        self.p = palette
        self.img = Image.new("RGB", (IMAGE_WIDTH, IMAGE_HEIGHT))
        self.draw = ImageDraw.Draw(self.img)
        self._is_light = _hex(self.p["bg_top"])[0] > 200

    def _background(self, seed: int):
        top, bot = _hex(self.p["bg_top"]), _hex(self.p["bg_bottom"])
        for y in range(IMAGE_HEIGHT):
            t = y / IMAGE_HEIGHT
            self.draw.line([(0, y), (IMAGE_WIDTH, y)], fill=_lerp(top, bot, t ** 0.9))

        accent = _hex(self.p.get("glow", self.p["accent"]))
        layer = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse([780, -120, 1280, 380], fill=_with_alpha(accent, 0.12))
        ld.ellipse([900, 380, 1300, 720], fill=_with_alpha(accent, 0.06))
        self.img = _alpha_composite(self.img, layer)
        self.draw = ImageDraw.Draw(self.img)

        rng = random.Random(seed)
        dot_color = _lerp(_hex(self.p["line"]), top, 0.35)
        for _ in range(90):
            x, y = rng.randint(0, IMAGE_WIDTH), rng.randint(0, IMAGE_HEIGHT)
            if rng.random() > 0.65:
                s = 1
                self.draw.ellipse([x, y, x + s, y + s], fill=dot_color)

        self.draw.line([(MARGIN_X, DIAGRAM_TOP - 18), (IMAGE_WIDTH - MARGIN_X, DIAGRAM_TOP - 18)],
                       fill=self.p["line"], width=1)

    def _header(self, topic: str, headline: str, subtitle: str):
        badge_font = FontLoader.load(10, "bold")
        topic_text = topic.upper()[:18]
        tw, th = _text_size(self.draw, topic_text, badge_font)
        badge_w = tw + 24
        self.draw.rounded_rectangle(
            [MARGIN_X, MARGIN_Y, MARGIN_X + badge_w, MARGIN_Y + 28],
            radius=14, fill=self.p["accent"],
        )
        self.draw.text((MARGIN_X + 12, MARGIN_Y + 7), topic_text, fill="#ffffff", font=badge_font)

        hf = FontLoader.load(42, "bold")
        y = MARGIN_Y + 40
        self.draw.text((MARGIN_X, y), headline, fill=self.p["text"], font=hf)

        sf = FontLoader.load(17, "regular")
        sub = _truncate_words(subtitle, 16)
        self.draw.text((MARGIN_X, y + 52), sub, fill=self.p["muted"], font=sf)

        accent_w = min(120, max(80, len(headline) * 4))
        self.draw.rounded_rectangle(
            [MARGIN_X, y + 88, MARGIN_X + accent_w, y + 92],
            radius=2, fill=self.p["accent"],
        )

    def _panel(self, x: int, y: int, w: int, h: int, border: str | None = None):
        border = border or self.p["card_border"]
        self.draw.rounded_rectangle([x, y, x + w, y + h], radius=CARD_RADIUS,
                                    fill=self.p["card"], outline=border, width=1)
        self.draw.line([(x + 1, y + 1), (x + w - 1, y + 1)], fill="#ffffff0a" if not self._is_light else "#00000008")

    def _centered_text(self, text: str, cx: int, y: int, font, color: str):
        w, _ = _text_size(self.draw, text, font)
        self.draw.text((cx - w // 2, y), text, fill=color, font=font)

    def _step_node(self, cx: int, cy: int, index: int, label: str, accent: str, radius: int = 28):
        self.draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                          fill=self.p["card"], outline=accent, width=2)
        nf = FontLoader.load(16, "bold")
        self._centered_text(str(index), cx, cy - 10, nf, accent)
        lf = FontLoader.load(12, "semibold")
        lw, _ = _text_size(self.draw, label, lf)
        max_w = 110
        if lw > max_w:
            words = label.split()
            line1, line2 = words[0], " ".join(words[1:]) if len(words) > 1 else ""
            self._centered_text(line1, cx, cy + radius + 10, lf, self.p["text"])
            if line2:
                self._centered_text(line2, cx, cy + radius + 26, lf, self.p["muted"])
        else:
            self._centered_text(label, cx, cy + radius + 12, lf, self.p["text"])

    def _connector_h(self, x1: int, x2: int, y: int, color: str):
        self.draw.line([(x1, y), (x2 - 8, y)], fill=color, width=2)
        self.draw.polygon([(x2, y), (x2 - 8, y - 5), (x2 - 8, y + 5)], fill=color)

    def _connector_v(self, cx: int, y1: int, y2: int, color: str):
        self.draw.line([(cx, y1), (cx, y2 - 8)], fill=color, width=2)
        self.draw.polygon([(cx, y2), (cx - 5, y2 - 8), (cx + 5, y2 - 8)], fill=color)

    def _circuit_floor(self, seed: int):
        """Dense motherboard / hex-grid atmosphere under architecture diagrams."""
        layer = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        accent = _hex(self.p["accent"])
        accent2 = _hex(self.p["accent2"])
        rng = random.Random(seed + 7)

        # Hex grid
        size = 28
        h = size * math.sqrt(3)
        for row in range(-1, int(IMAGE_HEIGHT / (h * 0.75)) + 2):
            for col in range(-1, int(IMAGE_WIDTH / (size * 1.5)) + 2):
                cx = col * size * 1.5 + (size * 0.75 if row % 2 else 0)
                cy = DIAGRAM_TOP + 20 + row * h * 0.75
                if cy < DIAGRAM_TOP - 10 or cy > DIAGRAM_BOTTOM + 40:
                    continue
                pts = [
                    (cx + size * math.cos(math.radians(a)), cy + size * math.sin(math.radians(a)))
                    for a in range(0, 360, 60)
                ]
                alpha = 0.05 if (row + col) % 3 else 0.09
                ld.polygon(pts, outline=_with_alpha(accent2 if (row + col) % 2 else accent, alpha))

        # Circuit traces
        for _ in range(18):
            x1 = rng.randint(MARGIN_X, IMAGE_WIDTH - MARGIN_X)
            y1 = rng.randint(DIAGRAM_TOP, DIAGRAM_BOTTOM)
            x2 = x1 + rng.choice([-1, 1]) * rng.randint(40, 160)
            y2 = y1 + rng.choice([-1, 0, 1]) * rng.randint(0, 50)
            col = accent if rng.random() > 0.45 else accent2
            ld.line([(x1, y1), (x2, y1), (x2, y2)], fill=_with_alpha(col, 0.22), width=2)
            ld.ellipse([x2 - 3, y2 - 3, x2 + 3, y2 + 3], fill=_with_alpha(col, 0.45))

        # Soft platform glow under the pipeline
        ld.ellipse(
            [120, DIAGRAM_BOTTOM - 40, IMAGE_WIDTH - 120, DIAGRAM_BOTTOM + 90],
            fill=_with_alpha(accent, 0.10),
        )
        self.img = _alpha_composite(self.img, layer)
        self.draw = ImageDraw.Draw(self.img)

    def _icon_clock(self, cx: int, cy: int, color: str, r: int = 18):
        self.draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=2)
        self.draw.line([(cx, cy), (cx, cy - r + 5)], fill=color, width=2)
        self.draw.line([(cx, cy), (cx + r - 7, cy + 2)], fill=color, width=2)

    def _icon_server(self, cx: int, cy: int, color: str):
        self.draw.rounded_rectangle([cx - 20, cy - 16, cx + 20, cy + 16], radius=4, outline=color, width=2)
        for dy in (-6, 0, 6):
            self.draw.line([(cx - 12, cy + dy), (cx + 8, cy + dy)], fill=color, width=2)
            self.draw.ellipse([cx + 11, cy + dy - 2, cx + 15, cy + dy + 2], fill=color)

    def _icon_browser(self, cx: int, cy: int, color: str):
        self.draw.rounded_rectangle([cx - 22, cy - 16, cx + 22, cy + 16], radius=4, outline=color, width=2)
        self.draw.line([(cx - 22, cy - 6), (cx + 22, cy - 6)], fill=color, width=2)
        for dx in (-14, -6, 2):
            self.draw.ellipse([cx + dx, cy - 12, cx + dx + 4, cy - 8], fill=color)

    def _icon_feed(self, cx: int, cy: int, color: str):
        self.draw.rounded_rectangle([cx - 18, cy - 18, cx + 18, cy + 18], radius=5, outline=color, width=2)
        self.draw.ellipse([cx - 8, cy - 10, cx + 8, cy + 6], outline=color, width=2)
        self.draw.rounded_rectangle([cx - 10, cy + 8, cx + 10, cy + 13], radius=2, fill=color)

    def _icon_db(self, cx: int, cy: int, color: str):
        self.draw.ellipse([cx - 18, cy - 16, cx + 18, cy - 6], outline=color, width=2)
        self.draw.line([(cx - 18, cy - 11), (cx - 18, cy + 10)], fill=color, width=2)
        self.draw.line([(cx + 18, cy - 11), (cx + 18, cy + 10)], fill=color, width=2)
        self.draw.arc([cx - 18, cy + 4, cx + 18, cy + 16], 0, 180, fill=color, width=2)
        self.draw.ellipse([cx - 18, cy + 2, cx + 18, cy + 12], outline=color, width=2)

    def _draw_module_icon(self, label: str, cx: int, cy: int, color: str):
        key = label.lower()
        if "schedul" in key:
            self._icon_clock(cx, cy, color)
        elif "fastapi" in key or "api" in key:
            self._icon_server(cx, cy, color)
        elif "playwright" in key or "browser" in key:
            self._icon_browser(cx, cy, color)
        elif "linkedin" in key or "feed" in key:
            self._icon_feed(cx, cy, color)
        else:
            self._icon_db(cx, cy, color)

    def _architecture_modules(self, steps: list[StepSpec]):
        """Rich system pipeline — circuit floor, glowing modules, icons, data hops."""
        self._circuit_floor(42)
        n = len(steps)
        usable = IMAGE_WIDTH - MARGIN_X * 2
        gap = 28
        card_w = min(188, (usable - gap * (n - 1)) // n)
        card_h = 168
        total = n * card_w + gap * (n - 1)
        x0 = MARGIN_X + (usable - total) // 2
        y0 = DIAGRAM_TOP + (DIAGRAM_BOTTOM - DIAGRAM_TOP - card_h) // 2 + 8
        title_f = FontLoader.load(15, "bold")
        sub_f = FontLoader.load(11, "regular")
        captions = {
            "Scheduler": "APScheduler 30s",
            "FastAPI": "Dashboard + API",
            "Playwright": "Browser session",
            "LinkedIn": "Composer + media",
            "SQLite": "Drafts + status",
        }

        for i, step in enumerate(steps):
            x = x0 + i * (card_w + gap)
            accent = self.p["accent"] if i % 2 == 0 else self.p["accent2"]
            accent_rgb = _hex(accent)

            # Drop shadow
            shadow = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
            ImageDraw.Draw(shadow).rounded_rectangle(
                [x + 6, y0 + 10, x + card_w + 6, y0 + card_h + 10],
                radius=16,
                fill=(0, 0, 0, 90),
            )
            self.img = _alpha_composite(self.img, shadow)

            # Outer glow
            glow = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
            ImageDraw.Draw(glow).rounded_rectangle(
                [x - 6, y0 - 6, x + card_w + 6, y0 + card_h + 6],
                radius=18,
                fill=_with_alpha(accent_rgb, 0.22),
            )
            self.img = _alpha_composite(self.img, glow)
            self.draw = ImageDraw.Draw(self.img)

            # Isometric-ish stacked panels
            self.draw.rounded_rectangle(
                [x + 8, y0 - 8, x + card_w + 8, y0 + card_h - 8],
                radius=14,
                fill="#0f172a",
                outline=accent,
                width=1,
            )
            self.draw.rounded_rectangle(
                [x, y0, x + card_w, y0 + card_h],
                radius=14,
                fill="#151c2c",
                outline=accent,
                width=2,
            )
            # Top beam
            self.draw.rounded_rectangle([x + 2, y0 + 2, x + card_w - 2, y0 + 10], radius=4, fill=accent)

            # Icon plate
            ix, iy = x + card_w // 2, y0 + 58
            self.draw.rounded_rectangle(
                [ix - 34, iy - 28, ix + 34, iy + 28],
                radius=12,
                fill="#0b1220",
                outline=accent,
                width=2,
            )
            self._draw_module_icon(step.label, ix, iy, accent)

            self._centered_text(step.label, x + card_w // 2, y0 + 102, title_f, self.p["text"])
            caption = captions.get(step.label, "Pipeline stage")
            self._centered_text(caption, x + card_w // 2, y0 + 128, sub_f, self.p["muted"])

            if i < n - 1:
                cx1 = x + card_w + 2
                cx2 = x + card_w + gap - 2
                cy = y0 + card_h // 2
                # Thick glow connector
                conn = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
                cd = ImageDraw.Draw(conn)
                cd.line([(cx1, cy), (cx2 - 10, cy)], fill=_with_alpha(accent_rgb, 0.55), width=5)
                cd.polygon(
                    [(cx2, cy), (cx2 - 12, cy - 7), (cx2 - 12, cy + 7)],
                    fill=_with_alpha(accent_rgb, 0.85),
                )
                # Data packet dots
                mid = (cx1 + cx2) // 2
                cd.ellipse([mid - 4, cy - 4, mid + 4, cy + 4], fill=_with_alpha(accent_rgb, 0.95))
                self.img = _alpha_composite(self.img, conn)
                self.draw = ImageDraw.Draw(self.img)

    def _horizontal_flow(self, steps: list[StepSpec]):
        n = len(steps)
        usable = IMAGE_WIDTH - MARGIN_X * 2
        node_r = 26
        label_space = 44
        cy = DIAGRAM_TOP + (DIAGRAM_BOTTOM - DIAGRAM_TOP - label_space) // 2 + 8
        gap = max(28, (usable - n * node_r * 2) // max(n - 1, 1))
        total = n * node_r * 2 + gap * (n - 1)
        x0 = MARGIN_X + (usable - total) // 2 + node_r

        for i, step in enumerate(steps):
            cx = x0 + i * (node_r * 2 + gap)
            accent = self.p["accent"] if i % 2 == 0 else self.p["accent2"]
            self._step_node(cx, cy, i + 1, step.label, accent, node_r)
            if i < n - 1:
                nx = x0 + (i + 1) * (node_r * 2 + gap)
                self._connector_h(cx + node_r + 4, nx - node_r - 4, cy, self.p["line"])

    def _comparison(self, cfg: SceneConfig):
        gap = 48
        col_w = (IMAGE_WIDTH - MARGIN_X * 2 - gap) // 2
        panel_h = DIAGRAM_BOTTOM - DIAGRAM_TOP
        lx, rx = MARGIN_X, MARGIN_X + col_w + gap

        for x, label, steps, accent in (
            (lx, cfg.left_label, cfg.left_steps, self.p["accent"]),
            (rx, cfg.right_label, cfg.right_steps, self.p["accent2"]),
        ):
            self._panel(x, DIAGRAM_TOP, col_w, panel_h, accent)
            tf = FontLoader.load(20, "bold")
            self._centered_text(label, x + col_w // 2, DIAGRAM_TOP + 18, tf, self.p["text"])
            self.draw.line([(x + 24, DIAGRAM_TOP + 50), (x + col_w - 24, DIAGRAM_TOP + 50)],
                           fill=self.p["line"], width=1)

            lf = FontLoader.load(14, "regular")
            y = DIAGRAM_TOP + 68
            for j, step in enumerate(steps):
                bx, by = x + 28, y + 6
                self.draw.rounded_rectangle([bx, by, bx + 6, by + 6], radius=2, fill=accent)
                self.draw.text((x + 44, y), step.label, fill=self.p["text"], font=lf)
                if j < len(steps) - 1:
                    self._connector_v(x + col_w // 2, y + 28, y + 44, self.p["line"])
                y += 52

        mx = IMAGE_WIDTH // 2
        my = DIAGRAM_TOP + panel_h // 2
        self.draw.ellipse([mx - 22, my - 22, mx + 22, my + 22], fill=self.p["card"], outline=self.p["accent"], width=2)
        self._centered_text("vs", mx, my - 8, FontLoader.load(13, "bold"), self.p["muted"])

    def _layer_stack(self, steps: list[StepSpec]):
        n = len(steps)
        cx = IMAGE_WIDTH // 2
        gap = 8
        inner_h = DIAGRAM_BOTTOM - DIAGRAM_TOP - 12
        layer_h = (inner_h - gap * (n - 1)) // n
        y = DIAGRAM_TOP + 6
        lf = FontLoader.load(14, "semibold")

        for i, step in enumerate(steps):
            w = 520 - i * 32
            x = cx - w // 2
            accent = self.p["accent"] if i % 2 == 0 else self.p["accent2"]
            self._panel(x, y, w, layer_h, accent)
            self.draw.rounded_rectangle([x + 16, y + layer_h // 2 - 8, x + 24, y + layer_h // 2 + 8],
                                          radius=2, fill=accent)
            self.draw.text((x + 36, y + layer_h // 2 - 10), step.label, fill=self.p["text"], font=lf)
            pct = int((1 - i / max(n - 1, 1)) * 100)
            pf = FontLoader.load(12, "bold")
            self._centered_text(f"Layer {i + 1}", cx, y + layer_h - 22, pf, self.p["muted"])
            if i < n - 1:
                self._connector_v(cx, y + layer_h, y + layer_h + gap, self.p["line"])
            y += layer_h + gap

    def _progress_bars(self, labels: list[str], values: list[float]):
        cols = len(labels)
        usable = IMAGE_WIDTH - MARGIN_X * 2
        col_w = usable // cols
        card_h = 200
        y0 = DIAGRAM_TOP + (DIAGRAM_BOTTOM - DIAGRAM_TOP - card_h) // 2

        bar_colors = [self.p["accent"], self.p["accent2"], "#f97316"]
        for i, (lbl, val) in enumerate(zip(labels, values)):
            cx = MARGIN_X + col_w * i + col_w // 2
            card_w = min(240, col_w - 32)
            x = cx - card_w // 2
            self._panel(x, y0, card_w, card_h, bar_colors[i % 3])

            pf = FontLoader.load(28, "bold")
            self._centered_text(f"{int(val * 100)}%", cx, y0 + 28, pf, self.p["text"])

            lf = FontLoader.load(14, "semibold")
            self._centered_text(lbl, cx, y0 + 72, lf, self.p["muted"])

            bar_x, bar_y = x + 24, y0 + 110
            bar_w, bar_h = card_w - 48, 10
            self.draw.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], radius=5,
                                        fill=self.p["line"])
            fill_w = int(bar_w * val)
            self.draw.rounded_rectangle([bar_x, bar_y, bar_x + fill_w, bar_y + bar_h], radius=5,
                                        fill=bar_colors[i % 3])

    def _funnel(self, labels: list[str]):
        cx = IMAGE_WIDTH // 2
        widths = [400, 320, 240, 168]
        y = DIAGRAM_TOP + 16
        h = min(68, (DIAGRAM_BOTTOM - DIAGRAM_TOP - 32) // len(labels) - 6)
        lf = FontLoader.load(15, "semibold")

        for i, (lbl, w) in enumerate(zip(labels, widths)):
            color = _lerp(_hex(self.p["accent"]), _hex(self.p["accent2"]), i / max(len(labels) - 1, 1))
            x = cx - w // 2
            self.draw.rounded_rectangle([x, y, x + w, y + h], radius=8, fill=color)
            self._centered_text(lbl, cx, y + h // 2 - 9, lf, "#ffffff")
            y += h + 8

    def _ascending_steps(self, steps: list[StepSpec]):
        n = len(steps)
        usable = IMAGE_WIDTH - MARGIN_X * 2
        spacing = usable // n
        base_y = DIAGRAM_BOTTOM - 28
        bar_w = min(100, spacing - 36)
        lf = FontLoader.load(12, "semibold")

        for i, step in enumerate(steps):
            cx = MARGIN_X + spacing * i + spacing // 2
            rise = 40 + i * 32
            top_y = base_y - rise
            accent = _lerp(_hex(self.p["accent"]), _hex(self.p["accent2"]), i / max(n - 1, 1))
            accent_hex = "#{:02x}{:02x}{:02x}".format(*accent)

            self.draw.rounded_rectangle([cx - 3, top_y + 36, cx + 3, base_y], radius=2, fill=accent_hex)
            self._panel(cx - bar_w // 2, top_y, bar_w, 40, accent_hex)
            self._centered_text(step.label, cx, top_y + 12, lf, self.p["text"])

            if i > 0:
                prev_cx = MARGIN_X + spacing * (i - 1) + spacing // 2
                prev_rise = 40 + (i - 1) * 32
                prev_top = base_y - prev_rise
                self.draw.line([(prev_cx, prev_top + 20), (cx, top_y + 20)], fill=self.p["line"], width=2)

    def _abstract_hero(self, seed: int):
        cx, cy = IMAGE_WIDTH - 280, DIAGRAM_TOP + (DIAGRAM_BOTTOM - DIAGRAM_TOP) // 2
        accent, accent2 = _hex(self.p["accent"]), _hex(self.p["accent2"])

        for r, col, alpha in [(120, accent, 0.15), (88, accent2, 0.2), (52, accent, 0.35)]:
            layer = Image.new("RGBA", (IMAGE_WIDTH, IMAGE_HEIGHT), (0, 0, 0, 0))
            ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=_with_alpha(col, alpha))
            self.img = _alpha_composite(self.img, layer)
            self.draw = ImageDraw.Draw(self.img)

        self.draw.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], outline=self.p["accent"], width=2)
        rng = random.Random(seed)
        for _ in range(6):
            ang = rng.uniform(0, 2 * math.pi)
            d = rng.uniform(70, 130)
            px, py = cx + int(math.cos(ang) * d), cy + int(math.sin(ang) * d)
            self.draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=self.p["accent2"])
            self.draw.line([(cx, cy), (px, py)], fill=self.p["line"], width=1)

    def render(self, vc: VisualContent):
        self._background(vc.seed)
        cfg = vc.scene_config or SceneConfig(subtitle=vc.subtitle)
        self._header(vc.main_topic, vc.headline, vc.subtitle or cfg.subtitle)

        match vc.visual_scene:
            case VisualScene.RAG_VS_FINETUNE:
                self._comparison(cfg)
            case VisualScene.PLAYWRIGHT_AUTOMATION:
                self._architecture_modules(cfg.flow_steps)
            case (
                VisualScene.AI_AGENT_ORCHESTRATION
                | VisualScene.VECTOR_EMBEDDING_SPACE
                | VisualScene.REACT_PERFORMANCE
            ):
                self._horizontal_flow(cfg.flow_steps)
            case VisualScene.PROMPT_LAYER_STACK:
                self._layer_stack(cfg.layer_steps)
            case VisualScene.LLM_EVAL_GAUGES:
                self._progress_bars(cfg.gauge_labels or ["Accuracy", "Safety", "Relevance"], [0.92, 0.84, 0.76])
            case VisualScene.COST_OPTIMIZATION_FUNNEL:
                self._funnel(cfg.funnel_labels)
            case VisualScene.DEMO_TO_PRODUCTION:
                self._ascending_steps(cfg.flow_steps)
            case _:
                self._abstract_hero(vc.seed)

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.img.save(path, "PNG", optimize=True)
        return path


# Backward-compatible alias
BalancedRenderer = ProfessionalRenderer


def generate_linkedin_image(title: str, content: str, output_path: str | Path, style: str = "professional") -> Path:
    vc = extract_visual_content(title, content, style)
    palette = _palette_for_scene(vc.visual_scene, style)
    renderer = ProfessionalRenderer(palette=palette)
    renderer.render(vc)
    return renderer.save(Path(output_path))


def make_output_path(post_id: int | None, base_dir: Path) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    d = base_dir / "generated"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{'post_' + str(post_id) if post_id else 'preview'}_{ts}.png"


def make_slug_image_path(slug: str, images_dir: Path) -> Path:
    images_dir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w-]", "", slug).strip("-") or "post"
    return images_dir / f"{safe}.png"
