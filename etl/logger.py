"""Structured logging for the ETL pipeline."""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any


class StructuredLogger:
    """Structured logging with JSON export."""

    def __init__(self, name: str, log_dir: Path, level: str = "INFO"):
        self.name = name
        self.log_dir = log_dir
        self.level = level
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level))

        # File handler
        handler = logging.FileHandler(
            log_dir / f"{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.log"
        )
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            )
        )
        self.logger.addHandler(handler)

        # In-memory metrics
        self.metrics: dict[str, Any] = {}

    def info(self, msg: str, **kwargs: Any) -> None:
        """Log info message."""
        self.logger.info(msg, extra=kwargs)

    def error(self, msg: str, **kwargs: Any) -> None:
        """Log error message."""
        self.logger.error(msg, extra=kwargs)

    def warning(self, msg: str, **kwargs: Any) -> None:
        """Log warning message."""
        self.logger.warning(msg, extra=kwargs)

    def record_metric(self, key: str, value: Any) -> None:
        """Record a pipeline metric."""
        self.metrics[key] = value

    def get_execution_summary(self) -> dict[str, Any]:
        """Get execution summary for export."""
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "pipeline": self.name,
            **self.metrics,
        }
