"""Histórico de ejecuciones: guardar/leer `RunResult` y diff entre ciclos.

Fase 2 del plan `PLAN_ACCION.md`: guarda `<output>/runs/<run_id>.json` y un
índice `<output>/runs/index.json` con `(run_id, command, finished_at)`. La
serialización se delega en `investmentops.core.run_result.run_result_to_dict`.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

from investmentops.core.run_result import (
    RunResult,
    run_result_from_dict,
    run_result_to_dict,
)


def _safe_filename(run_id: str) -> str:
    """Convierte un run_id (ISO 8601, con ':') en un nombre de archivo válido."""
    return run_id.replace(":", "-").replace("/", "-").replace("\\", "-")


def _runs_dir(output_dir: str | Path) -> Path:
    return Path(output_dir) / "runs"


def _index_path(output_dir: str | Path) -> Path:
    return _runs_dir(output_dir) / "index.json"


def _read_index(output_dir: str | Path) -> list[dict[str, Any]]:
    path = _index_path(output_dir)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    return data if isinstance(data, list) else []


def _write_index(output_dir: str | Path, entries: list[dict[str, Any]]) -> None:
    path = _index_path(output_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def save_run_result(run_result: RunResult, output_dir: str | Path) -> Path:
    """Guarda `run_result` y actualiza el índice. Devuelve la ruta escrita."""
    runs_dir = _runs_dir(output_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    path = runs_dir / f"{_safe_filename(run_result.run_id)}.json"
    path.write_text(
        json.dumps(run_result_to_dict(run_result), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    entries = _read_index(output_dir)
    entries.append(
        {
            "run_id": run_result.run_id,
            "command": run_result.command,
            "finished_at": run_result.finished_at.isoformat(),
        }
    )
    _write_index(output_dir, entries)
    return path


def load_previous_run(command: str, output_dir: str | Path) -> RunResult | None:
    """Carga el `RunResult` más reciente ya guardado para `command`, o `None`."""
    entries = _read_index(output_dir)
    matching = [entry for entry in entries if entry.get("command") == command]
    if not matching:
        return None
    latest = max(matching, key=lambda entry: entry.get("finished_at", ""))
    path = _runs_dir(output_dir) / f"{_safe_filename(latest['run_id'])}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return run_result_from_dict(data)
    except (ValueError, OSError, KeyError, TypeError):
        return None


def _item_key(item: Any) -> str:
    try:
        return json.dumps(item, ensure_ascii=False, sort_keys=True, default=str)
    except (TypeError, ValueError):
        return repr(item)


def compute_changes(
    previous_items: Sequence[Any], current_items: Sequence[Any]
) -> list[dict[str, Any]]:
    """Diff simple entre dos listas de items (por representación JSON estable)."""
    previous = {_item_key(item): item for item in previous_items}
    current = {_item_key(item): item for item in current_items}
    changes: list[dict[str, Any]] = []
    for key in sorted(set(current) - set(previous)):
        changes.append({"type": "added", "item": current[key]})
    for key in sorted(set(previous) - set(current)):
        changes.append({"type": "removed", "item": previous[key]})
    return changes


def build_run_result(
    *,
    command: str,
    items: Sequence[Any],
    limitations: Sequence[str],
    report_paths: Sequence[Path],
    started_at: datetime,
    finished_at: datetime,
    output_dir: str | Path,
    run_id: str | None = None,
    status: str = "completed",
    notification: dict[str, Any] | None = None,
) -> RunResult:
    """Construye un `RunResult` y calcula `changes` contra la ejecución previa."""
    previous = load_previous_run(command, output_dir)
    changes = compute_changes(previous.items if previous else [], list(items))
    return RunResult(
        run_id=run_id or started_at.isoformat(),
        command=command,
        status=status,
        started_at=started_at,
        finished_at=finished_at,
        items=list(items),
        changes=changes,
        limitations=[str(limit) for limit in limitations],
        report_path=str(report_paths[0]) if report_paths else None,
        notification=dict(notification or {}),
    )
