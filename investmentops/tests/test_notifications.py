"""Pruebas de notificaciones (Brevo) y política anti-ruido (Fase 4, sin red)."""

from unittest.mock import Mock, patch

import pytest

from investmentops.notifications import (
    EmailSendError,
    TransactionalEmailSender,
    build_command_email,
)
from investmentops.notifications.policy import NotificationPolicy
from investmentops.signals import SignalDecision


# --- Sender ---

def test_sender_dry_run_does_not_call_network():
    sender = TransactionalEmailSender(config={"notifications": {"dry_run": True}})

    result = sender.send(subject="s", html_body="<p>h</p>", text_body="t")

    assert result["status"] == "dry_run"


def test_sender_sends_payload_via_brevo(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "secret-key")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "me@example.com")
    monkeypatch.setenv("BREVO_ALERT_RECIPIENT", "to@example.com")
    sender = TransactionalEmailSender(
        config={"notifications": {"dry_run": False, "brevo": {}}}
    )
    response = Mock()
    response.status_code = 201

    with patch(
        "investmentops.notifications.requests.post", return_value=response
    ) as post:
        result = sender.send(subject="Alerta", html_body="<p>h</p>", text_body="t")

    assert result["status"] == "sent"
    call = post.call_args
    assert call.kwargs["headers"]["api-key"] == "secret-key"
    assert call.kwargs["json"]["subject"] == "Alerta"
    assert call.kwargs["json"]["to"] == [{"email": "to@example.com", "name": "to@example.com"}]


def test_sender_error_does_not_leak_secret(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "super-secret-123")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "me@example.com")
    monkeypatch.setenv("BREVO_ALERT_RECIPIENT", "to@example.com")
    sender = TransactionalEmailSender(
        config={"notifications": {"dry_run": False, "brevo": {}}}
    )
    response = Mock()
    response.status_code = 401

    with patch("investmentops.notifications.requests.post", return_value=response):
        with pytest.raises(EmailSendError) as excinfo:
            sender.send(subject="s", html_body="h", text_body="t")

    assert "super-secret-123" not in str(excinfo.value)


def test_build_command_email_includes_fields():
    subject, html_body, text = build_command_email(
        command="portfolio",
        run_id="2026-09-05T09:00:00Z",
        status="completed",
        tickers=["AAPL", "MSFT"],
        results=["AAPL: descuento"],
        changes=["nuevo: MSFT"],
        limitations=["sin noticias"],
        report_path="reports/portfolio.md",
    )

    assert subject == "InvestmentOps: resultado de portfolio"
    for field in ("portfolio", "AAPL", "MSFT", "nuevo: MSFT", "reports/portfolio.md"):
        assert field in text
    assert "<p>" in html_body


# --- Política anti-ruido ---

def test_policy_blocks_non_signal_decisions():
    policy = NotificationPolicy(state_path=None, silence_window="", clock=lambda: 1_000_000.0)

    for decision in (SignalDecision.NO_ACTION, SignalDecision.WATCH, SignalDecision.INSUFFICIENT_DATA):
        allowed, reason = policy.should_send(command="screener", ticker="AAPL", decision=decision)
        assert allowed is False
        assert "umbral" in reason


def test_policy_authorizes_signal():
    policy = NotificationPolicy(state_path=None, silence_window="", clock=lambda: 1_000_000.0)

    allowed, _reason = policy.should_send(
        command="screener", ticker="AAPL", decision=SignalDecision.SIGNAL
    )

    assert allowed is True


def test_policy_cooldown_blocks_second_signal():
    clock = {"now": 1_000_000.0}
    policy = NotificationPolicy(
        state_path=None, silence_window="", min_interval_seconds=3600.0, clock=lambda: clock["now"]
    )

    assert policy.should_send(command="screener", ticker="AAPL", decision=SignalDecision.SIGNAL)[0] is True
    policy.record_sent(command="screener", ticker="AAPL", now=clock["now"])

    allowed, reason = policy.should_send(command="screener", ticker="AAPL", decision=SignalDecision.SIGNAL)
    assert allowed is False
    assert "cooldown" in reason


def test_policy_from_config_respects_zero_interval():
    policy = NotificationPolicy.from_config(
        {"notifications": {"min_interval_seconds": 0, "max_emails_per_day": 500, "silence_window": ""}}
    )

    assert policy.min_interval_seconds == 0.0
    assert policy.max_emails_per_day == 500

    # Sin cooldown, la misma señal se vuelve a autorizar de inmediato.
    assert policy.should_send(
        command="portfolio", ticker="AAPL", decision=SignalDecision.SIGNAL
    )[0] is True
    policy.record_sent(command="portfolio", ticker="AAPL")
    assert policy.should_send(
        command="portfolio", ticker="AAPL", decision=SignalDecision.SIGNAL
    )[0] is True


def test_policy_daily_cap_blocks():
    clock = {"now": 1_000_000.0}
    policy = NotificationPolicy(
        state_path=None, silence_window="", max_emails_per_day=2, clock=lambda: clock["now"]
    )
    policy.record_sent(command="screener", ticker="A", now=clock["now"])
    policy.record_sent(command="screener", ticker="B", now=clock["now"])

    allowed, reason = policy.should_send(command="screener", ticker="C", decision=SignalDecision.SIGNAL)
    assert allowed is False
    assert "tope diario" in reason


def test_policy_dedup_blocks_repeat_event():
    policy = NotificationPolicy(state_path=None, silence_window="", clock=lambda: 1_000_000.0)

    policy.record_sent(
        command="screener", ticker="AAPL", event_key="aapl-earnings", now=1_000_000.0
    )
    allowed, reason = policy.should_send(
        command="screener", ticker="AAPL", decision=SignalDecision.SIGNAL, event_key="aapl-earnings"
    )
    assert allowed is False
    assert "dedup" in reason


def test_policy_silence_window_blocks():
    # 00:00-23:59 cubre cualquier hora local: siempre en silencio.
    policy = NotificationPolicy(
        state_path=None, silence_window="00:00-23:59", clock=lambda: 1_000_000.0
    )

    allowed, reason = policy.should_send(
        command="screener", ticker="AAPL", decision=SignalDecision.SIGNAL
    )
    assert allowed is False
    assert "silencio" in reason
