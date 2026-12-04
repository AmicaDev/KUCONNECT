import logging
import re
from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

_SENSITIVE = re.compile(
    r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|cookie)(\s*[=:]\s*)(\S+)"
)


class RequestIDFilter(logging.Filter):
    """Attach the current request id to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class RedactFilter(logging.Filter):
    """Mask values that look like credentials before they reach the log output."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = _SENSITIVE.sub(r"\1\2[REDACTED]", message)
        record.args = ()
        return True
