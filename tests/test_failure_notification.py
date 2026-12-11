import logging
from types import SimpleNamespace

import requests

from orchestration.flows import notify_failure


def test_notify_failure_logs_delivery_error_without_webhook_url(monkeypatch, caplog):
    webhook = "https://discord.example/webhooks/private-token"
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", webhook)
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)

    def fail_post(url, **kwargs):
        raise requests.ConnectionError(f"Could not deliver to {url}")

    monkeypatch.setattr("orchestration.flows.requests.post", fail_post)

    with caplog.at_level(logging.WARNING):
        notify_failure(None, SimpleNamespace(name="controlled-test"), None)

    assert "Failure notification delivery failed" in caplog.text
    assert "controlled-test" in caplog.text
    assert webhook not in caplog.text
