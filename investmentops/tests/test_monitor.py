"""Pruebas del comando `monitor` (Fase 5, sin red y sin esperas reales)."""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from investmentops.monitor import CommandOutcome, run_monitor
from investmentops.signals import SignalDecision


def _fixed_now():
    return datetime(2026, 9, 5, 9, 0, tzinfo=timezone.utc)


class _Clock:
    """Reloj inyectable que avanza manualmente (o vía `sleep`)."""

    def __init__(self, start: datetime):
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: float) -> None:
        self.current += timedelta(seconds=seconds)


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
                "max_notifications_per_day": 10,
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
                "max_notifications_per_day": 10,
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


def test_run_monitor_survives_telegram_send_failure(tmp_path, monkeypatch):
    import investmentops.monitor as monitor_mod

    class _BoomSender:
        def send(self, **kwargs):
            raise RuntimeError("telegram caido")

    monkeypatch.setattr(
        monitor_mod, "TelegramMessageSender", lambda config=None: _BoomSender()
    )

    def runner(name, cfg):
        return CommandOutcome(
            command=name,
            status="completed",
            tickers=["AAPL"],
            results=["COMPRAR AAPL"],
            decision=SignalDecision.SIGNAL,
        )

    results = run_monitor(
        _base_cfg(
            tmp_path,
            {
                "enabled": True,
                "dry_run": False,
                "min_interval_seconds": 0,
                "max_notifications_per_day": 10,
                "silence_window": "",
            },
        ),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    # El fallo de Telegram no crashea el monitor y queda registrado.
    assert results[0]["notified"] is False
    assert "fallo al enviar" in results[0]["notify_reason"]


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


def test_run_monitor_runs_commands_in_parallel(tmp_path):
    """Cada comando corre en su propio hilo: 'fast' arranca aunque 'slow' siga."""
    import threading as th

    slow_started = th.Event()
    fast_seen = th.Event()

    def runner(name, cfg):
        if name == "slow":
            slow_started.set()
            # Solo se desbloquea si "fast" corre A LA VEZ (paralelismo).
            fast_seen.wait(timeout=10)
        else:
            fast_seen.set()
        return CommandOutcome(command=name, status="completed")

    start = time.monotonic()
    run_monitor(
        {
            "monitor": {"commands": ["slow", "fast"], "interval_seconds": 0},
            "output": {"output_dir": str(tmp_path)},
            "notifications": {"enabled": False},
        },
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=2,
    )
    elapsed = time.monotonic() - start

    assert slow_started.is_set()
    assert fast_seen.is_set()
    # En secuencial "slow" bloquearía ~10 s; en paralelo termina casi al instante.
    assert elapsed < 5


def test_run_monitor_does_not_rerun_command_immediately_after_finishing(tmp_path):
    clock = _Clock(datetime(2026, 9, 5, 9, 0, tzinfo=timezone.utc))
    calls = []

    def runner(name, cfg):
        clock.advance(5)
        calls.append(name)
        return CommandOutcome(command=name, status="completed")

    run_monitor(
        {
            "monitor": {
                "commands": ["portfolio"],
                "interval_seconds": 60,  # 1 min tras terminar, no inmediato
            },
            "output": {"output_dir": str(tmp_path)},
            "notifications": {"enabled": False},
        },
        now=clock,
        sleep=lambda s: clock.advance(s),
        run_command=runner,
        max_cycles=2,
    )

    # La 2ª ejecución solo ocurre tras agotar el intervalo (fin + 60 s).
    assert calls == ["portfolio", "portfolio"]
    assert clock.current == datetime(2026, 9, 5, 9, 1, 10, tzinfo=timezone.utc)
