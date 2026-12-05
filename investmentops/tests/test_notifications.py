"""Pruebas de notificaciones por Telegram y política anti-ruido (sin red)."""

from unittest.mock import Mock, patch

import pytest

from investmentops.notifications import (
    TelegramMessageSender,
    TelegramSendError,
    build_command_message,
)
from investmentops.notifications.policy import NotificationPolicy
from investmentops.signals import SignalDecision

# --- Sender ---

def test_sender_dry_run_does_not_call_network():
    sender = TelegramMessageSender(config={"notifications": {"dry_run": True}})

    with patch("investmentops.notifications.requests.post") as post:
        result = sender.send(text="mensaje")

    assert result["status"] == "dry_run"
    post.assert_not_called()


def test_sender_sends_payload_via_telegram(monkeypatch):
    monkeypatch.setenv("TOKEN_TELEGRAM", "secret-token")
    monkeypatch.setenv("TOKEN_NUMBER", "123456")
    sender = TelegramMessageSender(
        config={"notifications": {"dry_run": False, "telegram": {}}}
    )
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"ok": True, "result": {"message_id": 42}}

    with patch(
        "investmentops.notifications.requests.post", return_value=response
    ) as post:
        result = sender.send(text="Alerta")

    assert result["status"] == "sent"
    assert result["message_id"] == 42
    post.assert_called_once()
    url = post.call_args.args[0]
    assert url.endswith("/botsecret-token/sendMessage")
    assert post.call_args.kwargs["json"] == {"chat_id": "123456", "text": "Alerta"}


def test_sender_error_does_not_leak_secret(monkeypatch):
    monkeypatch.setenv("TOKEN_TELEGRAM", "super-secret-123")
    monkeypatch.setenv("TOKEN_NUMBER", "123456")
    sender = TelegramMessageSender(
        config={"notifications": {"dry_run": False, "telegram": {}}}
    )
    response = Mock()
    response.status_code = 401

    with (
        patch("investmentops.notifications.requests.post", return_value=response),
        pytest.raises(TelegramSendError) as excinfo,
    ):
        sender.send(text="mensaje")

    assert "super-secret-123" not in str(excinfo.value)


def test_sender_network_error_does_not_leak_token(monkeypatch):
    import requests

    monkeypatch.setenv("TOKEN_TELEGRAM", "super-secret-123")
    monkeypatch.setenv("TOKEN_NUMBER", "123456")
    sender = TelegramMessageSender(
        config={"notifications": {"dry_run": False, "telegram": {}}}
    )

    with patch(
        "investmentops.notifications.requests.post",
        side_effect=requests.ConnectionError("failed https://api.telegram.org/botsecret"),
    ), pytest.raises(TelegramSendError) as excinfo:
        sender.send(text="mensaje")

    assert "super-secret-123" not in str(excinfo.value)


@pytest.mark.parametrize(
    ("chat_key", "chat_value"),
    [
        ("TOKEN_NUMBER", "config-chat"),
        ("TELEGRAM_CHAT_ID", "configured-chat-id"),
        ("TELEGRAM_NUMBER", "legacy-chat"),
    ],
)
def test_sender_accepts_attached_config_key_names(chat_key, chat_value):
    sender = TelegramMessageSender(
        config={
            "notifications": {
                "dry_run": False,
                "telegram": {
                    "TOKEN_TELEGRAM": "config-token",
                    chat_key: chat_value,
                },
            }
        }
    )
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"ok": True, "result": {}}

    with patch("investmentops.notifications.requests.post", return_value=response) as post:
        sender.send(text="mensaje")

    assert post.call_args.kwargs["json"]["chat_id"] == chat_value


def test_sender_prefers_chat_id_over_legacy_number_key():
    sender = TelegramMessageSender(
        config={
            "notifications": {
                "dry_run": False,
                "telegram": {
                    "TOKEN_TELEGRAM": "config-token",
                    "TELEGRAM_NUMBER": "old-phone-number",
                    "TELEGRAM_CHAT_ID": "actual-chat-id",
                },
            }
        }
    )
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"ok": True, "result": {}}

    with patch("investmentops.notifications.requests.post", return_value=response) as post:
        sender.send(text="mensaje")

    assert post.call_args.kwargs["json"]["chat_id"] == "actual-chat-id"


def test_sender_truncates_to_telegram_limit(monkeypatch):
    monkeypatch.setenv("TOKEN_TELEGRAM", "token")
    monkeypatch.setenv("TOKEN_NUMBER", "123456")
    sender = TelegramMessageSender(
        config={"notifications": {"dry_run": False, "telegram": {}}}
    )
    response = Mock()
    response.status_code = 200
    response.json.return_value = {"ok": True, "result": {}}

    with patch("investmentops.notifications.requests.post", return_value=response) as post:
        sender.send(text="x" * 5000)

    sent_message = post.call_args.kwargs["json"]["text"]
    assert len(sent_message) == 4096
    assert sent_message.endswith("...")


def test_build_command_message_includes_fields():
    text = build_command_message(
        command="portfolio",
        run_id="2026-09-05T09:00:00Z",
        status="completed",
        tickers=["AAPL", "MSFT"],
        results=["AAPL: descuento"],
        changes=["nuevo: MSFT"],
        limitations=["sin noticias"],
        report_path="reports/portfolio.md",
    )

    assert "InvestmentOps: resultado de portfolio" in text
    for field in ("portfolio", "AAPL", "MSFT", "nuevo: MSFT", "reports/portfolio.md"):
        assert field in text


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
        {"notifications": {"min_interval_seconds": 0, "max_notifications_per_day": 500, "silence_window": ""}}
    )

    assert policy.min_interval_seconds == 0.0
    assert policy.max_notifications_per_day == 500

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
        state_path=None, silence_window="", max_notifications_per_day=2, clock=lambda: clock["now"]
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
