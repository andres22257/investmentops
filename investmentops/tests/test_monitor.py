"""Pruebas del comando `monitor` (Fase 5, sin red y sin esperas reales)."""

from datetime import datetime, timezone
from pathlib import Path

from investmentops.monitor import CommandOutcome, run_monitor
from investmentops.signals import SignalDecision


def _fixed_now():
    return datetime(2026, 9, 5, 9, 0, tzinfo=timezone.utc)


def _base_cfg(tmp_path, notifications):
    return {
        "monitor": {"commands": ["portfolio"], "interval_seconds": 0},
        "output": {"output_dir": str(tmp_path)},
        "notifications": notifications,
    }


def test_run_monitor_executes_configured_commands_and_saves_history(tmp_path):
    calls = []

    def runner(name, cfg):
        calls.append(name)
        return CommandOutcome(command=name, status="completed", tickers=["AAPL"])

    results = run_monitor(
        _base_cfg(tmp_path, {"enabled": False}),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    assert calls == ["portfolio"]
    assert results[0]["status"] == "completed"
    assert (tmp_path / "runs" / "index.json").is_file()


def test_run_monitor_respects_max_cycles(tmp_path):
    def runner(name, cfg):
        return CommandOutcome(command=name, status="completed")

    results = run_monitor(
        {"monitor": {"commands": ["portfolio"], "interval_seconds": 0},
         "output": {"output_dir": str(tmp_path)},
         "notifications": {"enabled": False}},
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=3,
    )

    assert len(results) == 3


def test_run_monitor_notifies_signal_when_enabled(tmp_path):
    def runner(name, cfg):
        return CommandOutcome(
            command=name,
            status="completed",
            tickers=["AAPL"],
            results=["AAPL: descuento"],
            decision=SignalDecision.SIGNAL,
        )

    results = run_monitor(
        _base_cfg(
            tmp_path,
            {
                "enabled": True,
                "dry_run": True,
                "min_interval_seconds": 0,
                "max_emails_per_day": 10,
                "silence_window": "",
            },
        ),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    assert results[0]["notified"] is True


def test_run_monitor_does_not_notify_non_signal(tmp_path):
    def runner(name, cfg):
        return CommandOutcome(
            command=name, status="completed", tickers=["AAPL"], decision=SignalDecision.WATCH
        )

    results = run_monitor(
        _base_cfg(
            tmp_path,
            {
                "enabled": True,
                "dry_run": True,
                "min_interval_seconds": 0,
                "max_emails_per_day": 10,
                "silence_window": "",
            },
        ),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    assert results[0]["notified"] is False
    assert "umbral" in results[0]["notify_reason"]


def test_run_monitor_captures_runner_error(tmp_path):
    def runner(name, cfg):
        raise RuntimeError("boom")

    results = run_monitor(
        _base_cfg(tmp_path, {"enabled": False}),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    assert results[0]["status"] == "error"
    assert results[0]["notified"] is False


def test_command_outcome_to_items():
    outcome = CommandOutcome(
        command="portfolio",
        tickers=["AAPL"],
        decision=SignalDecision.SIGNAL,
    )

    items = outcome.to_items()

    assert items == [
        {"command": "portfolio", "status": "completed", "tickers": ["AAPL"], "decision": "SIGNAL"}
    ]
