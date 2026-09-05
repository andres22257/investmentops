"""Pruebas de `RunResult` y el histórico de ejecuciones (Fase 2).

Sin red: solo serialización, diff y persistencia en `tmp_path`.
"""

from datetime import datetime, timezone

from investmentops.core.run_history import (
    build_run_result,
    compute_changes,
    load_previous_run,
    save_run_result,
)
from investmentops.core.run_result import (
    RunResult,
    run_result_from_dict,
    run_result_to_dict,
)


def _run(command="investigate", items=None, finished_at=None):
    return RunResult(
        run_id=f"{command}-1",
        command=command,
        status="completed",
        started_at=datetime(2026, 9, 5, 9, 0, tzinfo=timezone.utc),
        finished_at=finished_at or datetime(2026, 9, 5, 9, 1, tzinfo=timezone.utc),
        items=items or [],
    )


def test_run_result_to_dict_serializes_datetime_and_nested():
    rr = _run(items=[{"ticker": "AAPL", "analyses": ["valuation"]}])
    rr.report_path = "reports/AAPL.md"
    rr.notification = {"status": "sent"}

    data = run_result_to_dict(rr)

    assert data["started_at"] == "2026-09-05T09:00:00+00:00"
    assert data["items"] == [{"ticker": "AAPL", "analyses": ["valuation"]}]
    assert data["report_path"] == "reports/AAPL.md"
    assert data["notification"] == {"status": "sent"}


def test_run_result_roundtrip():
    rr = _run(items=[{"ticker": "MSFT"}])
    rr.limitations = ["sin noticias"]

    data = run_result_to_dict(rr)
    restored = run_result_from_dict(data)

    assert restored.run_id == rr.run_id
    assert restored.command == rr.command
    assert restored.started_at == rr.started_at
    assert restored.items == rr.items
    assert restored.limitations == rr.limitations


def test_compute_changes_detects_added_and_removed():
    changes = compute_changes(
        [{"ticker": "AAPL"}, {"ticker": "MSFT"}],
        [{"ticker": "MSFT"}, {"ticker": "GOOGL"}],
    )

    added = {change["item"]["ticker"] for change in changes if change["type"] == "added"}
    removed = {change["item"]["ticker"] for change in changes if change["type"] == "removed"}
    assert added == {"GOOGL"}
    assert removed == {"AAPL"}


def test_save_run_result_writes_index_and_loads_previous(tmp_path):
    save_run_result(_run(items=[{"ticker": "AAPL"}]), tmp_path)

    second = RunResult(
        run_id="investigate-2",
        command="investigate",
        status="completed",
        started_at=datetime(2026, 9, 5, 10, 0, tzinfo=timezone.utc),
        finished_at=datetime(2026, 9, 5, 10, 1, tzinfo=timezone.utc),
        items=[{"ticker": "AAPL"}],
    )
    save_run_result(second, tmp_path)

    previous = load_previous_run("investigate", tmp_path)

    assert previous is not None
    assert previous.run_id == "investigate-2"
    assert (tmp_path / "runs" / "investigate-2.json").is_file()
    assert (tmp_path / "runs" / "index.json").is_file()


def test_load_previous_run_returns_none_when_empty(tmp_path):
    assert load_previous_run("investigate", tmp_path) is None


def test_build_run_result_computes_changes(tmp_path):
    save_run_result(_run(items=[{"ticker": "AAPL"}]), tmp_path)

    run = build_run_result(
        command="investigate",
        items=[{"ticker": "AAPL"}, {"ticker": "MSFT"}],
        limitations=[],
        report_paths=[],
        started_at=datetime(2026, 9, 5, 11, 0, tzinfo=timezone.utc),
        finished_at=datetime(2026, 9, 5, 11, 1, tzinfo=timezone.utc),
        output_dir=tmp_path,
    )

    added = {change["item"]["ticker"] for change in run.changes if change["type"] == "added"}
    assert added == {"MSFT"}
