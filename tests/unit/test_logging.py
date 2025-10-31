import json
import logging

from mcp_serp_scraper.logging import RedactingJsonFormatter


def test_redaction_applies_to_message_and_extra() -> None:
    formatter = RedactingJsonFormatter()

    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="api_key=ABCD1234EFGH5678",
        args=(),
        exc_info=None,
    )
    record.extra_data = {"auth": "Bearer secret-token-abc"}

    payload = json.loads(formatter.format(record))
    assert payload["msg"].endswith("***redacted***")
    assert payload["extra"]["auth"].endswith("***redacted***")
