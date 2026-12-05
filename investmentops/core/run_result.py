"""Modelo `RunResult`: salida estructurada y serializable de una ejecución.

Fase 2 del plan `PLAN_ACCION.md`: cada ejecución produce, además del reporte
humano, una salida JSON para automatización, comparación entre ciclos y
notificaciones. `RunResult` no reutiliza `ResearchResult`: es el registro de UNA
ejecución de un comando (no el resultado de una investigación puntual), y se
serializa con una función explícita (no `dataclasses.asdict`) para controlar
`datetime`, `Path` y estructuras anidadas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class RunResult:
    """Registro de una ejecución de comando, serializable a JSON."""

    run_id: str
    command: str
    status: str  # "completed" | "partial" | "error"
    started_at: datetime
    finished_at: datetime
    items: list[Any] = field(default_factory=list)
    changes: list[Any] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    report_path: str | None = None
    notification: dict[str, Any] = field(default_factory=dict)


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_safe(val) for key, val in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(val) for val in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return value


def run_result_to_dict(run_result: RunResult) -> dict[str, Any]:
    """Serializa un `RunResult` a un dict apto para `json.dumps`."""
    return {
        "run_id": run_result.run_id,
        "command": run_result.command,
        "status": run_result.status,
        "started_at": run_result.started_at.isoformat(),
        "finished_at": run_result.finished_at.isoformat(),
        "items": _json_safe(run_result.items),
        "changes": _json_safe(run_result.changes),
        "limitations": list(run_result.limitations),
        "report_path": run_result.report_path,
        "notification": _json_safe(run_result.notification),
    }


def run_result_from_dict(data: dict[str, Any]) -> RunResult:
    """Reconstruye un `RunResult` desde su representación serializada."""
    return RunResult(
        run_id=str(data["run_id"]),
        command=str(data["command"]),
        status=str(data["status"]),
        started_at=datetime.fromisoformat(data["started_at"]),
        finished_at=datetime.fromisoformat(data["finished_at"]),
        items=list(data.get("items") or []),
        changes=list(data.get("changes") or []),
        limitations=[str(value) for value in (data.get("limitations") or [])],
        report_path=data.get("report_path"),
        notification=dict(data.get("notification") or {}),
    )
