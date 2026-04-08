from __future__ import annotations

import logging
from typing import Optional

try:
    from rich.logging import RichHandler
except Exception:  # pragma: no cover - optional dependency fallback
    RichHandler = None


def configure_logging(level: str = "INFO", log_file: str = "", rich_output: bool = True) -> None:
    handlers = []
    if rich_output and RichHandler is not None:
        handlers.append(RichHandler(rich_tracebacks=True, show_time=True))
    else:
        handlers.append(logging.StreamHandler())

    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(message)s",
        handlers=handlers,
        force=True,
    )


def get_logger(name: Optional[str] = None) -> logging.Logger:
    return logging.getLogger(name or "kgb-rag")
