"""Comando `monitor`: ciclos de comandos en horario configurable (Fase 5).

Ejecuta los comandos configurados en `[monitor].commands`, guarda el
`RunResult` de cada uno (Fase 2), detecta cambios frente al ciclo anterior y
envía correo solo cuando la política anti-ruido (Fase 4) lo autoriza. El
reloj, el `sleep` y el runner de comandos son inyectables para poder probar
el bucle sin esperas reales ni red.

`portfolio` y `portfolio-review` están CONGELADOS: el monitor puede
EJECUTARLOS tal cual (si el usuario los incluye en `commands`), pero nunca
modifica su código ni su salida.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from investmentops.config import load_config
from investmentops.core.run_history import build_run_result, save_run_result
from investmentops.notifications import TransactionalEmailSender, build_command_email
from investmentops.notifications.policy import NotificationPolicy
from investmentops.signals import SignalDecision


@dataclass
class CommandOutcome:
    """Resultado de ejecutar un comando en un ciclo del monitor."""

    command: str
    status: str = "completed"  # "completed" | "partial" | "error"
    tickers: list[str] = field(default_factory=list)
    results: list[str] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    report_paths: list[Path] = field(default_factory=list)
    decision: SignalDecision = SignalDecision.NO_ACTION
    event_key: str | None = None

    def to_items(self) -> list[dict[str, Any]]:
        return [
            {
                "command": self.command,
                "status": self.status,
                "tickers": self.tickers,
                "decision": self.decision.value,
            }
        ]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_end(value: Any, *, now: datetime | None = None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    # Hora del día "HH:MM" (o "HH:MM:SS"): se interpreta como hoy a esa hora
    # (o mañana si ya pasó), útil como hora de parada diaria del monitor.
    if re.fullmatch(r"\d{1,2}:\d{2}(:\d{2})?", text):
        reference = now or datetime.now(timezone.utc)
        parts = text.split(":")
        target = reference.replace(
            hour=int(parts[0]), minute=int(parts[1]), second=0, microsecond=0
        )
        if target <= reference:
            target += timedelta(days=1)
        return target
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def run_monitor(
    config: Mapping[str, Any] | None = None,
    *,
    now: Callable[[], datetime] | None = None,
    sleep: Callable[[float], None] | None = None,
    run_command: Callable[[str, Mapping[str, Any] | None], CommandOutcome],
    max_cycles: int | None = None,
) -> list[dict[str, Any]]:
    """Ejecuta cada comando con su propia cadencia hasta la hora `end`
    (o `max_cycles` ejecuciones totales).

    Parameters
    ----------
    config:
        Configuración ya cargada (o ``None`` para `load_config()`).
    now:
        Callable que devuelve el instante actual (inyectable para tests).
    sleep:
        Callable de espera entre ciclos (inyectable para tests).
    run_command:
        Callable ``(nombre_comando, config) -> CommandOutcome`` que ejecuta
        un comando. Requerido: el monitor no conoce las implementaciones
        concretas de cada comando.
    max_cycles:
        Límite de ejecuciones totales de comandos (para tests); si es
        ``None``, se repite hasta `end`.

    Returns
    -------
    list[dict]
        Un registro por (ciclo, comando) con estado, decisión y notificación.
    """
    cfg = config if config is not None else load_config()
    monitor_cfg = cfg.get("monitor") or {}
    commands = [
        str(command).strip()
        for command in (monitor_cfg.get("commands") or [])
        if str(command).strip()
    ]
    raw_default = monitor_cfg.get("interval_seconds")
    # OJO: no usar `or 1800`: `interval_seconds = 0` es válido (ejecución continua).
    default_interval = (
        1800.0 if raw_default in (None, "") else max(0.0, float(raw_default))
    )
    per_command = monitor_cfg.get("command_intervals") or {}
    _now = now or _utcnow
    end_at = _parse_end(monitor_cfg.get("end"), now=_now())

    _sleep = sleep or time.sleep

    notifications = cfg.get("notifications") or {}
    notifications_enabled = bool(notifications.get("enabled", False))
    policy = NotificationPolicy.from_config(cfg)
    sender = TransactionalEmailSender(config=cfg)

    output_dir = str((cfg.get("output") or {}).get("output_dir") or "reports")

    def _interval_for(spec: str) -> float:
        """Cadencia (segundos) de un comando: su valor propio o el default."""
        raw = per_command.get(spec, default_interval)
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return max(0.0, default_interval)
        return max(0.0, value)

    # Cadencia independiente por comando: al arrancar todos vencen de una
    # vez (primera pasada completa), y cada uno se reprograma a
    # "fin + su intervalo". Así un comando lento no atropella a los rápidos
    # ni se repite apenas termina.
    next_due: dict[str, datetime] = {spec: _now() for spec in commands}

    cycle_results: list[dict[str, Any]] = []
    runs = 0
    while commands:
        current = _now()
        if end_at is not None and current >= end_at:
            break
        if max_cycles is not None and runs >= max_cycles:
            break

        due = [spec for spec in commands if next_due[spec] <= current]
        if not due:
            earliest = min(next_due.values())
            wait = max(0.0, (earliest - current).total_seconds())
            if end_at is not None:
                wait = min(wait, max(0.0, (end_at - current).total_seconds()))
            if wait > 0:
                _sleep(wait)
            continue

        for spec in due:
            if max_cycles is not None and runs >= max_cycles:
                break
            started = _now()
            try:
                outcome = run_command(spec, cfg)
            except (Exception, SystemExit) as exc:  # noqa: BLE001 — fallo parcial, no detiene el ciclo
                outcome = CommandOutcome(
                    command=spec,
                    status="error",
                    limitations=[f"excepción al ejecutar: {type(exc).__name__}"],
                )
            finished = _now()

            run = build_run_result(
                command=spec,
                items=outcome.to_items(),
                limitations=outcome.limitations,
                report_paths=outcome.report_paths,
                started_at=started,
                finished_at=finished,
                output_dir=output_dir,
                run_id=f"{started.isoformat()}::{spec}",
                status=outcome.status,
            )
            save_run_result(run, output_dir)

            notified = False
            notify_reason = "notificaciones deshabilitadas"
            if notifications_enabled:
                primary_ticker = outcome.tickers[0] if outcome.tickers else "GENERAL"
                allowed, reason = policy.should_send(
                    command=spec,
                    ticker=primary_ticker,
                    decision=outcome.decision,
                    event_key=outcome.event_key,
                )
                notify_reason = reason
                if allowed:
                    subject, html_body, text_body = build_command_email(
                        command=spec,
                        run_id=run.run_id,
                        status=outcome.status,
                        tickers=outcome.tickers,
                        results=outcome.results,
                        changes=outcome.changes,
                        limitations=outcome.limitations,
                        report_path=run.report_path,
                    )
                    send_result = sender.send(
                        subject=subject, html_body=html_body, text_body=text_body
                    )
                    policy.record_sent(
                        command=spec,
                        ticker=primary_ticker,
                        event_key=outcome.event_key,
                    )
                    notified = send_result.get("status") in ("sent", "dry_run")

            cycle_results.append(
                {
                    "cycle": started.isoformat(),
                    "command": spec,
                    "status": outcome.status,
                    "decision": outcome.decision.value,
                    "notified": notified,
                    "notify_reason": notify_reason,
                    "run_id": run.run_id,
                }
            )
            runs += 1
            next_due[spec] = finished + timedelta(seconds=_interval_for(spec))

    return cycle_results


def _extract_tickers(value: Any) -> list[str]:
    """Extrae tickers de una estructura arbitraria (dict/list/objeto), sin duplicados."""
    found: list[str] = []
    seen: set[str] = set()

    def _add(raw: str) -> None:
        for part in raw.replace(";", ",").split(","):
            normalized = part.strip().upper()
            if normalized and normalized not in seen:
                seen.add(normalized)
                found.append(normalized)

    def _walk(item: Any) -> None:
        if isinstance(item, str):
            _add(item)
            return
        if isinstance(item, dict):
            for key in ("ticker", "tickers", "symbol"):
                if key in item:
                    raw = item[key]
                    values = raw if isinstance(raw, (list, tuple)) else [raw]
                    for value in values:
                        if isinstance(value, str):
                            _add(value)
            for nested in item.values():
                _walk(nested)
        elif isinstance(item, (list, tuple)):
            for nested in item:
                _walk(nested)
        else:
            ticker = getattr(item, "ticker", None)
            if isinstance(ticker, str):
                _add(ticker)
            for attr in ("portfolio_tickers", "holdings_tickers", "actions"):
                nested = getattr(item, attr, None)
                # Solo secuencias concretas: evita recursión infinita con MagicMock.
                if isinstance(nested, (list, tuple)):
                    _walk(nested)

    _walk(value)
    return found


_STRONG_CLASSIFICATIONS = frozenset(
    {"STRONG_OPPORTUNITY", "OPPORTUNITY", "BUY", "DESCUENTO_EXPECTATIVAS"}
)


def _derive_decision(payload: Any) -> SignalDecision:
    """Deriva una decisión conservadora del resultado de un comando.

    Solo produce `SIGNAL`/`REVIEW_REQUIRED` ante señales explícitas y fuertes;
    en cualquier otro caso devuelve `NO_ACTION` (el monitor no notifica ruido).
    """
    if isinstance(payload, dict):
        if payload.get("review_tickers"):
            return SignalDecision.REVIEW_REQUIRED
    if isinstance(payload, (list, tuple)):
        for item in payload:
            if getattr(item, "classification", None) in _STRONG_CLASSIFICATIONS:
                return SignalDecision.SIGNAL
            if getattr(item, "buy_eligible", False) is True:
                return SignalDecision.SIGNAL

    # Objetos tipo PortfolioRecommendation: acciones de compra explícitas.
    actions = getattr(payload, "actions", None)
    if actions:
        for action in actions:
            if str(getattr(action, "action", "")).lower() == "buy":
                return SignalDecision.SIGNAL

    # Recomendación agregada "buy" (PortfolioRecommendation.recommendation).
    recommendation = getattr(payload, "recommendation", None)
    if isinstance(recommendation, str) and recommendation.strip().lower() == "buy":
        return SignalDecision.SIGNAL

    return SignalDecision.NO_ACTION


def outcome_from_dispatch(command: str, result: Any) -> CommandOutcome:
    """Convierte el resultado de `cli.dispatch` en un `CommandOutcome`.

    La decisión queda en `NO_ACTION` por defecto: el monitor es conservador y
    solo notifica cuando un comando emita una señal fuerte explícita (mapeo
    que se refina en la Fase 7).
    """
    payload = result
    paths: list[Path] = []
    if isinstance(result, tuple) and len(result) >= 2:
        payload = result[0]
        if isinstance(result[1], list):
            paths = [Path(p) for p in result[1] if p]

    # ResearchResult (investigate)
    if hasattr(payload, "company") and hasattr(payload, "failures"):
        tickers = [getattr(payload.company, "ticker", command).upper()]
        failures = getattr(payload, "failures") or []
        status = "partial" if failures else "completed"
        return CommandOutcome(
            command=command,
            status=status,
            tickers=tickers,
            limitations=[str(failure.reason) for failure in failures],
            report_paths=paths,
        )

    if isinstance(payload, str):
        return CommandOutcome(
            command=command, status="completed", results=[payload], report_paths=paths
        )

    report_path = getattr(payload, "report_path", None)
    if report_path and not paths:
        paths = [Path(report_path)]

    return CommandOutcome(
        command=command,
        status="completed",
        tickers=_extract_tickers(payload),
        report_paths=paths,
        decision=_derive_decision(payload),
    )


def default_command_runner(spec: str, config: Mapping[str, Any] | None) -> CommandOutcome:
    """Runner real: interpreta `spec` como argumentos CLI y llama a `dispatch`."""
    from investmentops.cli import build_parser, dispatch

    argv = str(spec).split()
    args = build_parser().parse_args(argv)
    result = dispatch(args, config=config)
    return outcome_from_dispatch(args.command, result)


def format_monitor_results(results: Sequence[dict[str, Any]]) -> str:
    """Formatea el resumen de ciclos del monitor para consola."""
    if not results:
        return "Monitor: sin ciclos ejecutados."
    lines = ["Monitor: resumen de ciclos", ""]
    for entry in results:
        lines.append(
            f"[{entry['cycle']}] {entry['command']}: {entry['status']} · "
            f"decisión {entry['decision']} · correo "
            f"{'sí' if entry['notified'] else 'no'} ({entry['notify_reason']})"
        )
    return "\n".join(lines)
