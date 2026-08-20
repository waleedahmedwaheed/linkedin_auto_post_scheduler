"""Centralized logging configuration."""

import logging
from logging.handlers import RotatingFileHandler

from app.config import settings


def setup_logging() -> None:
    settings.logs_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not root.handlers:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        root.addHandler(console)

    app_log = settings.logs_dir / "app.log"
    linkedin_log = settings.logs_dir / "linkedin.log"

    for logger_name, log_file in (("app", app_log), ("app.services.linkedin", linkedin_log)):
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(formatter)
        if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
            logger.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
