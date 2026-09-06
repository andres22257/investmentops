"""Pruebas del comando `monitor` (Fase 5, sin red y sin esperas reales)."""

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


def test_run_monitor_survives_email_send_failure(tmp_path, monkeypatch):
    import investmentops.monitor as monitor_mod

    class _BoomSender:
        def send(self, **kwargs):
            raise RuntimeError("smtp caido")

    monkeypatch.setattr(
        monitor_mod, "TransactionalEmailSender", lambda config=None: _BoomSender()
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
                "max_emails_per_day": 10,
                "silence_window": "",
            },
        ),
        now=_fixed_now,
        sleep=lambda s: None,
        run_command=runner,
        max_cycles=1,
    )

    # El correo falla, pero el monitor NO crashea y deja registrado el motivo.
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


def test_run_monitor_schedules_each_command_on_its_own_cadence(tmp_path):
    clock = _Clock(datetime(2026, 9, 5, 9, 0, tzinfo=timezone.utc))
    calls = []

    def runner(name, cfg):
        clock.advance(5)  # simula el tiempo de ejecución del comando
        calls.append(name)
        return CommandOutcome(command=name, status="completed")

    results = run_monitor(
        {
            "monitor": {
                "commands": ["fast", "slow"],
                "interval_seconds": 100,
                "command_intervals": {"fast": 10, "slow": 50},
            },
            "output": {"output_dir": str(tmp_path)},
            "notifications": {"enabled": False},
        },
        now=clock,
        sleep=lambda s: clock.advance(s),
        run_command=runner,
        max_cycles=5,
    )

    # "fast" (cadencia 10 s) se repite; "slow" (cadencia 50 s) solo 1 vez.
    assert calls == ["fast", "slow", "fast", "fast", "fast"]
    assert [r["command"] for r in results] == calls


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
