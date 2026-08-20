"""Application configuration loaded from environment variables."""

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_timezone: str = "Asia/Karachi"

    cursor_api_key: str = ""
    cursor_model: str = "composer-2.5-fast"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-6"
    openai_assistant_model: str = "gpt-4o"
    # auto = anthropic if ANTHROPIC_API_KEY set, else cursor if CURSOR_API_KEY set
    ai_provider: str = "auto"

    openai_api_key: str = ""
    openai_image_model: str = "gpt-image-1.5"
    openai_image_size: str = "1536x1024"
    openai_image_quality: str = "high"
    openai_video_model: str = "sora-2"
    openai_video_seconds: str = "4"
    openai_video_size: str = "1280x720"
    # auto | openai | local | anthropic (Claude crafts prompt, then OpenAI/local renders)
    image_provider: str = "auto"

    linkedin_headless: bool = False

    app_playwright_browsers_path: str = r"E:\playwright-browsers"

    @property
    def base_dir(self) -> Path:
        return BASE_DIR

    @property
    def data_dir(self) -> Path:
        return BASE_DIR / "data"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.data_dir / 'linkedin.db'}"

    @property
    def browser_profile_dir(self) -> Path:
        return BASE_DIR / "browser" / "linkedin_profile"

    @property
    def playwright_browsers_dir(self) -> Path:
        if self.app_playwright_browsers_path.strip():
            return Path(self.app_playwright_browsers_path)
        return BASE_DIR / "playwright-browsers"

    @property
    def uploads_dir(self) -> Path:
        return BASE_DIR / "uploads"

    @property
    def linkedin_images_dir(self) -> Path:
        return BASE_DIR / "linkedin" / "images"

    @property
    def logs_dir(self) -> Path:
        return BASE_DIR / "logs"

    @property
    def screenshots_dir(self) -> Path:
        return BASE_DIR / "logs" / "screenshots"

    @property
    def ai_enabled(self) -> bool:
        return self.anthropic_enabled or bool(self.cursor_api_key.strip())

    @property
    def anthropic_enabled(self) -> bool:
        return bool(self.anthropic_api_key.strip())

    @property
    def active_ai_provider(self) -> str:
        provider = (self.ai_provider or "auto").lower()
        if provider == "anthropic":
            return "anthropic" if self.anthropic_enabled else "none"
        if provider == "cursor":
            return "cursor" if self.cursor_api_key.strip() else "none"
        if self.anthropic_enabled:
            return "anthropic"
        if self.cursor_api_key.strip():
            return "cursor"
        return "none"

    @property
    def openai_enabled(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def use_anthropic_image_prompts(self) -> bool:
        provider = (self.image_provider or "auto").lower()
        if provider == "anthropic":
            return self.anthropic_enabled
        if provider == "auto" and self.anthropic_enabled:
            return True
        return False

    @property
    def use_openai_images(self) -> bool:
        provider = (self.image_provider or "auto").lower()
        if provider == "local":
            return False
        if provider == "anthropic":
            return self.openai_enabled
        if provider == "openai":
            return self.openai_enabled
        return self.openai_enabled

    @property
    def openai_videos_enabled(self) -> bool:
        return self.openai_enabled


def ensure_directories() -> None:
    """Create required runtime directories."""
    for directory in (
        settings.data_dir,
        settings.uploads_dir,
        settings.uploads_dir / "generated",
        settings.uploads_dir / "videos",
        settings.linkedin_images_dir,
        settings.logs_dir,
        settings.screenshots_dir,
        settings.browser_profile_dir,
        settings.playwright_browsers_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def configure_playwright_path() -> None:
    """Point Playwright at the configured browser install directory."""
    # Always override PLAYWRIGHT_BROWSERS_PATH so IDE/sandbox env vars don't win.
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(settings.playwright_browsers_dir)


settings = Settings()
configure_playwright_path()
