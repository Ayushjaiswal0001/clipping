"""Logging setup with a final pass that masks common credential patterns."""

from __future__ import annotations

import logging
import re

_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(token|password|secret|api[_-]?key)\b(\s*[:=]\s*)([^\s,;&]+)"
)
_URL_CREDENTIAL = re.compile(r"(?i)(https?://[^\s?]+\?[^\s#]*?(?:token|key)=)([^&#\s]+)")


class RedactingFilter(logging.Filter):
    """Mask credential-like values in formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _SECRET_ASSIGNMENT.sub(r"\1\2[REDACTED]", message)
        redacted = _URL_CREDENTIAL.sub(r"\1[REDACTED]", redacted)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure one consistent console handler without duplicate handlers."""
    root = logging.getLogger()
    root.setLevel(level.upper())
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S")
        )
        root.addHandler(handler)
    for handler in root.handlers:
        if not any(isinstance(item, RedactingFilter) for item in handler.filters):
            handler.addFilter(RedactingFilter())
