import logging

from apps.core.log_utils import RedactFilter


def test_redact_filter_masks_credentials():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "login password=hunter2 ok", (), None)
    RedactFilter().filter(record)
    assert "hunter2" not in record.msg
    assert "[REDACTED]" in record.msg


def test_redact_filter_masks_api_keys_and_tokens():
    msg = "calling api_key: sk-12345 with token=abcdef"
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, (), None)
    RedactFilter().filter(record)
    assert "sk-12345" not in record.msg and "abcdef" not in record.msg
