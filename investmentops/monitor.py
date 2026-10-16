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
import threading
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
    """Ejecuta cada comando EN PARALELO (un hilo por comando) con su propia
    cadencia, hasta la hora `end` (o `max_cycles` ejecuciones totales).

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

    # Cada comando corre en SU PROPIO hilo con SU PROPIA cadencia (fin ->
    # siguiente arranque), independiente de los demás. Comparten un lock para
    # el historial de runs, la política anti-ruido y la lista de resultados.
    stop_event = threading.Event()
    state_lock = threading.Lock()
    cycle_results: list[dict[str, Any]] = []
    runs_counter = {"n": 0}

    def _worker(spec: str) -> None:
        interval = _interval_for(spec)
        while not stop_event.is_set():
            if end_at is not None and _now() >= end_at:
                break
            with state_lock:
                if max_cycles is not None and runs_counter["n"] >= max_cycles:
                    break
                runs_counter["n"] += 1

            started = _now()
            try:
                outcome = run_command(spec, cfg)
            except (Exception, SystemExit) as exc:  # noqa: BLE001 — fallo parcial, no detiene el hilo
                outcome = CommandOutcome(
                    command=spec,
                    status="error",
                    limitations=[f"excepción al ejecutar: {type(exc).__name__}"],
                )
            finished = _now()

            with state_lock:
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
                        try:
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
                            if not notified:
                                notify_reason = (
                                    f"envío no confirmado ({send_result.get('status')})"
                                )
                        except Exception as exc:  # noqa: BLE001 — un correo fallido no debe detener el monitor
                            notify_reason = f"fallo al enviar correo: {type(exc).__name__}"
                            notified = False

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

            # Si ya se alcanzó el límite, terminar sin esperar.
            with state_lock:
                reached = max_cycles is not None and runs_counter["n"] >= max_cycles
            if reached or stop_event.is_set():
                break

            # Esperar hasta el próximo arranque (fin + intervalo), interrumpible.
            due = finished + timedelta(seconds=interval)
            while not stop_event.is_set():
                wait = (due - _now()).total_seconds()
                if wait <= 0:
                    break
                _sleep(min(wait, 1.0))

    threads = [
        threading.Thread(
            target=_worker, args=(spec,), daemon=True, name=f"monitor:{spec}"
        )
        for spec in commands
    ]
    for thread in threads:
        thread.start()

    # El hilo principal espera: fin por `end`, por `max_cycles`, o Ctrl+C.
    try:
        while any(thread.is_alive() for thread in threads):
            if end_at is not None and _now() >= end_at:
                break
            if max_cycles is not None:
                with state_lock:
                    done = runs_counter["n"] >= max_cycles
                if done:
                    break
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()

    for thread in threads:
        thread.join(timeout=5)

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
            # Solo claves de ticker: NO recorrer `summary`/`news`/etc. como si
            # fueran tickers (evita listas falsas de "tickers" en el correo).
            for key in ("ticker", "tickers", "symbol", "review_tickers"):
                if key in item:
                    raw = item[key]
                    values = raw if isinstance(raw, (list, tuple)) else [raw]
                    for value in values:
                        if isinstance(value, str):
                            _add(value)
            return
        elif isinstance(item, (list, tuple)):
            for nested in item:
                _walk(nested)
        else:
            ticker = getattr(item, "ticker", None)
            if isinstance(ticker, str):
                _add(ticker)
            for attr in ("portfolio_tickers", "holdings_tickers", "actions", "buy"):
                nested = getattr(item, attr, None)
                # Solo secuencias concretas: evita recursión infinita con MagicMock.
                if isinstance(nested, (list, tuple)):
                    _walk(nested)

    _walk(value)
    return found


_STRONG_CLASSIFICATIONS = frozenset(
    {"STRONG_OPPORTUNITY", "OPPORTUNITY", "BUY", "DESCUENTO_EXPECTATIVAS"}
)

#: Acciones de portfolio que constituyen una decisión ejecutable (compra/venta).
_ACTIONABLE_ACTIONS = frozenset({"buy", "sell"})

#: Estados del review de cartera que implican una acción de venta/reducción.
_SELL_STATUSES = frozenset(
    {"VENDER", "VENDER COMPLETAMENTE", "VENDER PARCIALMENTE", "REDUCIR"}
)

#: Cabecera "### {emoji} {TICKER} - {ESTADO}" del reporte de portfolio-review.
_REVIEW_HEADER_RE = re.compile(
    r"^###\s+\S+\s+([A-Z0-9.\-]+)\s+-\s+(VENDER(?:\s+\w+)?|REDUCIR)\s*$"
)


def _format_portfolio_action(action: Any) -> str:
    """Convierte una `PortfolioAction` de compra/venta en una línea legible."""
    act = str(getattr(action, "action", "") or "").strip().lower()
    ticker = str(getattr(action, "ticker", "") or "").strip().upper()
    verb = "COMPRAR" if act == "buy" else "VENDER" if act == "sell" else act.upper()
    shares = getattr(action, "suggested_shares", None)
    price = (
        getattr(action, "buy_price", None)
        if act == "buy"
        else getattr(action, "sell_price", None)
    )
    reason = str(getattr(action, "reason", "") or "").strip()
    parts = [f"{verb} {ticker}"]
    if shares:
        parts.append(f"{shares} acc.")
    if isinstance(price, (int, float)):
        parts.append(f"~${price:,.2f}")
    if reason:
        parts.append(f"— {reason}")
    return " ".join(parts)


def _signal_action_tickers(actions: Any) -> list[str]:
    """Tickers de las acciones ejecutables (compra/venta), sin duplicados."""
    tickers: list[str] = []
    seen: set[str] = set()
    for action in actions:
        if str(getattr(action, "action", "") or "").strip().lower() not in _ACTIONABLE_ACTIONS:
            continue
        ticker = str(getattr(action, "ticker", "") or "").strip().upper()
        if ticker and ticker not in seen:
            seen.add(ticker)
            tickers.append(ticker)
    return tickers


def _format_candidate(item: Any) -> str:
    """Formatea un candidato de screener/expectations en una línea accionable."""
    ticker = str(getattr(item, "ticker", "") or "").strip().upper() or "?"
    cls = getattr(item, "classification", "") or ""
    parts = [f"{ticker}: {cls}"]
    score = getattr(item, "score", None)
    if isinstance(score, (int, float)):
        parts.append(f"(score {score:.0f})")
    price = getattr(item, "current_price", None)
    if isinstance(price, (int, float)) and price > 0:
        parts.append(f"~${price:,.2f}")
    entry = getattr(item, "entry_target", None)
    if entry is None:
        entry = getattr(item, "suggested_entry_price", None)
    exit_ = getattr(item, "exit_target", None)
    if exit_ is None:
        exit_ = getattr(item, "suggested_exit_price", None)
    if isinstance(entry, (int, float)) and entry > 0:
        parts.append(f"entrada ${entry:,.2f}")
    if isinstance(exit_, (int, float)) and exit_ > 0:
        parts.append(f"salida ${exit_:,.2f}")
    days = getattr(item, "days_to_earnings", None)
    if isinstance(days, int):
        parts.append(f"(earnings en {days} d)")
    return " ".join(parts)


def _expectations_buy_candidate(item: Any) -> bool:
    """Indica si un candidato de expectations está en la lista Comprar."""
    if getattr(item, "classification", None) != "DESCUENTO_EXPECTATIVAS":
        return False
    try:
        from investmentops.expectations import _buy_skip_reason

        return _buy_skip_reason(item) is None
    except (ImportError, TypeError, AttributeError):
        return False


def _sector_scan_global_decision(payload: Any) -> str | None:
    summary = getattr(payload, "ai_summary", None)
    if not isinstance(summary, str):
        return None
    match = re.search(r"(?im)^\s*Decisión global:\s*(BUY|WAIT)\s*$", summary)
    return match.group(1).upper() if match else None


def _sector_scan_ai_results(payload: Any) -> list[str]:
    decision = _sector_scan_global_decision(payload)
    confirmed = {
        str(getattr(candidate, "ticker", "") or "").strip().upper()
        for candidate in (getattr(payload, "buy", None) or ())
        if getattr(candidate, "ai_verified", False)
    }
    if decision != "BUY" or not confirmed:
        return []

    lines = ["Decisión IA: BUY"]
    summary = str(getattr(payload, "ai_summary", "") or "")
    pattern = re.compile(
        r"^\s*([A-Z][A-Z0-9.\-]{0,9})\s*:\s*BUY\s*\|\s*(.+?)\s*$",
        re.IGNORECASE,
    )
    included: set[str] = set()
    for raw_line in summary.splitlines():
        match = pattern.match(raw_line)
        if not match:
            continue
        ticker = match.group(1).upper()
        if ticker not in confirmed or ticker in included:
            continue
        detail = " ".join(match.group(2).split())
        if len(detail) > 180:
            detail = f"{detail[:177].rstrip()}..."
        lines.append(f"{ticker}: {detail}")
        included.add(ticker)
        if len(included) == 3:
            break

    if not included:
        lines.append(f"BUY confirmados: {', '.join(sorted(confirmed)[:3])}")
    elif len(confirmed) > len(included):
        lines.append(f"+{len(confirmed) - len(included)} BUY confirmados")
    return lines


def _format_expectations_buy(item: Any) -> str:
    """Formatea una compra final de expectations para el correo."""
    ticker = str(getattr(item, "ticker", "") or "").strip().upper()
    price = getattr(item, "current_price", None)
    entry = getattr(item, "entry_signal", None) or "N/D"
    gap = getattr(item, "gap_revenue", None)
    fcf_yield = getattr(item, "fcf_yield", None)
    parts = [f"COMPRAR {ticker}"]
    if isinstance(price, (int, float)) and price > 0:
        parts.append(f"~${price:,.2f}")
    if gap is not None:
        parts.append(f"gap ingresos {gap:.1%}")
    if fcf_yield is not None:
        parts.append(f"FCF yield {fcf_yield:.1%}")
    parts.append(f"entrada {entry}")
    return " — ".join([parts[0], " ".join(parts[1:])])


def _summarize_signal_results(payload: Any) -> list[str]:
    """Líneas legibles con la decisión a tomar (para el cuerpo del correo)."""
    if isinstance(payload, dict):
        review = payload.get("review_tickers")
        if review:
            return [f"Revisar: {', '.join(str(t) for t in review)}"]
        return []
    if isinstance(payload, (list, tuple)):
        lines: list[str] = []
        for item in payload:
            cls = getattr(item, "classification", None)
            if isinstance(getattr(item, "fcf_years_used", None), int):
                if _expectations_buy_candidate(item):
                    lines.append(_format_expectations_buy(item))
                continue
            if cls in _STRONG_CLASSIFICATIONS:
                lines.append(_format_candidate(item))
            elif getattr(item, "buy_eligible", False) is True:
                ticker = str(getattr(item, "ticker", "") or "").strip().upper() or "?"
                lines.append(f"{ticker}: compra elegible")
        return lines
    buy_candidates = getattr(payload, "buy", None)
    if buy_candidates and any(getattr(candidate, "ai_verified", False) for candidate in buy_candidates):
        ai_summary = getattr(payload, "ai_summary", None)
        if isinstance(ai_summary, str):
            return _sector_scan_ai_results(payload)
        lines = []
        for candidate in buy_candidates:
            if not getattr(candidate, "ai_verified", False):
                continue
            ticker = str(getattr(candidate, "ticker", "") or "").strip().upper() or "?"
            sector = getattr(candidate, "sector", None) or "N/D"
            industry = getattr(candidate, "industry", None) or "N/D"
            absolute = getattr(candidate, "absolute_score", None)
            relative = getattr(candidate, "relative_score", None)
            metrics = ", ".join(getattr(candidate, "metrics_used", ()) or ()) or "N/D"
            score_text = (
                f"score abs {absolute:.2f}, rel {relative:.2f}"
                if isinstance(absolute, (int, float)) and isinstance(relative, (int, float))
                else "scores N/D"
            )
            lines.append(
                f"COMPRAR {ticker} — {sector} / {industry}; {score_text}; métricas: {metrics}"
            )
        return lines

    actions = getattr(payload, "actions", None)
    if actions:
        return [
            _format_portfolio_action(action)
            for action in actions
            if str(getattr(action, "action", "") or "").strip().lower() in _ACTIONABLE_ACTIONS
        ]
    return []


def _opportunity_ai_results(
    candidates: Sequence[Any], config: Mapping[str, Any] | None
) -> tuple[list[str], list[str]]:
    """Obtiene solo acciones BUY validadas por la IA para opportunity-screener."""
    try:
        from investmentops.opportunity_screener import summarize_opportunities_with_ai

        summary = summarize_opportunities_with_ai(candidates, config=dict(config or {}))
    except Exception:
        return [], []
    if "**BUY**" not in summary or "## Acciones concretas" not in summary:
        return [], []

    tickers: list[str] = []
    results: list[str] = []
    for line in summary.splitlines():
        match = re.match(r"- \*\*([A-Z][A-Z0-9.\-]{0,15})\*\*:\s*(.+)$", line)
        if not match:
            continue
        ticker = match.group(1)
        tickers.append(ticker)
        results.append(f"{ticker}: BUY validado por IA — {match.group(2)}")
    return tickers, results


def _outcome_from_review_report(
    command: str, path: Path, paths: list[Path]
) -> CommandOutcome:
    """Interpreta el reporte de `portfolio-review` (ruta) buscando ventas/reducciones."""
    report = Path(path)
    text = ""
    if report.exists():
        try:
            text = report.read_text(encoding="utf-8")
        except OSError:
            text = ""

    tickers: list[str] = []
    decisions: list[str] = []
    seen: set[str] = set()
    for raw_line in text.splitlines():
        match = _REVIEW_HEADER_RE.match(raw_line.strip())
        if not match:
            continue
        ticker = match.group(1).upper()
        status = match.group(2)
        decisions.append(f"{ticker}: {status}")
        if ticker not in seen:
            seen.add(ticker)
            tickers.append(ticker)

    report_paths = paths if paths else ([report] if report.exists() else [])
    return CommandOutcome(
        command=command,
        status="completed",
        tickers=tickers,
        results=decisions,
        report_paths=report_paths,
        decision=SignalDecision.SIGNAL if decisions else SignalDecision.NO_ACTION,
    )


def _news_investigation_results(paths: Sequence[Path]) -> list[str]:
    """Extrae las decisiones concretas de los reportes de news-trading."""
    results: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        ticker = path.stem.upper()
        actions: list[str] = []
        reasons: list[str] = []
        current_section = ""
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line.startswith("## Decisión de corto plazo"):
                current_section = "corto plazo"
            elif line.startswith("## Decisión de inversión"):
                current_section = "inversión 1-2 años"
            elif line.startswith("## "):
                current_section = ""
            elif line.startswith("- **Acción:**") and current_section:
                action = line.split(":", 1)[1].replace("**", "").strip()
                actions.append(f"{current_section}: {action}")
            elif line.startswith("- **Motivo:**") and current_section:
                reason = line.split(":", 1)[1].replace("**", "").strip()
                reasons.append(reason)
        if actions:
            result = f"{ticker}: " + "; ".join(actions)
            if reasons:
                result += f" — {reasons[0]}"
            results.append(result)
    return results


def _news_actionable_results(paths: Sequence[Path]) -> tuple[list[str], list[str]]:
    """Devuelve solo acciones explícitas de la sección de trading."""
    results: list[str] = []
    tickers: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        trading_action = ""
        trading_reason = ""
        in_trading_section = False
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line.startswith("## Decisión de corto plazo"):
                in_trading_section = True
            elif line.startswith("## "):
                in_trading_section = False
            elif in_trading_section and line.startswith("- **Acción:**"):
                trading_action = line.split(":", 1)[1].replace("**", "").strip()
            elif in_trading_section and line.startswith("- **Motivo:**"):
                trading_reason = line.split(":", 1)[1].replace("**", "").strip()

        action_match = re.match(
            r"(?:COMPRAR|VENDER|INVERTIR|BUY|SELL)(?:\s|$)",
            trading_action,
            flags=re.IGNORECASE,
        )
        if not action_match:
            continue
        ticker = path.stem.upper()
        tickers.append(ticker)
        result = f"{ticker}: trading: {trading_action}"
        if trading_reason:
            result += f" — {trading_reason}"
        results.append(result)
    return tickers, results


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
            if isinstance(getattr(item, "fcf_years_used", None), int):
                if _expectations_buy_candidate(item):
                    return SignalDecision.SIGNAL
                continue
            if getattr(item, "classification", None) in _STRONG_CLASSIFICATIONS:
                return SignalDecision.SIGNAL
            if getattr(item, "buy_eligible", False) is True:
                return SignalDecision.SIGNAL

    # SectorScanResult: solo la lista BUY constituye una señal ejecutable.
    buy_candidates = getattr(payload, "buy", None)
    if isinstance(getattr(payload, "ai_summary", None), str):
        if _sector_scan_global_decision(payload) != "BUY":
            return SignalDecision.NO_ACTION
    if buy_candidates and any(getattr(candidate, "ai_verified", False) for candidate in buy_candidates):
        return SignalDecision.SIGNAL

    # Objetos tipo PortfolioRecommendation: acciones de compra/venta explícitas.
    actions = getattr(payload, "actions", None)
    if actions:
        for action in actions:
            if (
                str(getattr(action, "action", "") or "").strip().lower()
                in _ACTIONABLE_ACTIONS
            ):
                return SignalDecision.SIGNAL

    # Recomendación agregada "buy"/"sell" (PortfolioRecommendation.recommendation).
    recommendation = getattr(payload, "recommendation", None)
    if (
        isinstance(recommendation, str)
        and recommendation.strip().lower() in _ACTIONABLE_ACTIONS
    ):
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

    # `portfolio-review` devuelve la ruta del reporte: interpretar ventas.
    if isinstance(payload, Path):
        return _outcome_from_review_report(command, payload, paths)

    if isinstance(payload, str):
        return CommandOutcome(
            command=command, status="completed", results=[payload], report_paths=paths
        )

    # `news-trading` devuelve un dict: el correo solo debe listar los tickers
    # a revisar (`review_tickers`), no el universo completo ni el `summary`.
    if isinstance(payload, dict):
        review = payload.get("review_tickers") or []
        tickers: list[str] = []
        seen: set[str] = set()
        for raw in review:
            for part in str(raw).replace(";", ",").split(","):
                ticker = part.strip().upper()
                if ticker and ticker not in seen:
                    seen.add(ticker)
                    tickers.append(ticker)
        investigate_paths = [
            Path(path)
            for path in (payload.get("investigate_report_paths") or [])
            if path
        ]
        actionable_tickers, actionable_results = _news_actionable_results(
            investigate_paths
        )
        return CommandOutcome(
            command=command,
            status="completed",
            tickers=actionable_tickers,
            results=actionable_results,
            report_paths=investigate_paths or paths,
            decision=(
                SignalDecision.SIGNAL
                if actionable_tickers
                else SignalDecision.NO_ACTION
            ),
        )

    if command == "opportunity-screener" and isinstance(payload, (list, tuple)):
        return CommandOutcome(
            command=command,
            status="completed",
            report_paths=paths,
            decision=SignalDecision.NO_ACTION,
        )

    report_path = getattr(payload, "report_path", None)
    if report_path and not paths:
        paths = [Path(report_path)]

    # Objetos con acciones (PortfolioRecommendation): incluir la decisión.
    actions = getattr(payload, "actions", None)
    if actions:
        signal_tickers = _signal_action_tickers(actions)
        return CommandOutcome(
            command=command,
            status="completed",
            tickers=signal_tickers,
            results=_summarize_signal_results(payload),
            report_paths=paths,
            decision=(
                SignalDecision.SIGNAL if signal_tickers else _derive_decision(payload)
            ),
        )

    return CommandOutcome(
        command=command,
        status="completed",
        tickers=(
            [
                str(getattr(item, "ticker", "")).strip().upper()
                for item in payload
                if _expectations_buy_candidate(item)
            ]
            if isinstance(payload, (list, tuple))
            and any(
                isinstance(getattr(item, "fcf_years_used", None), int)
                for item in payload
            )
            else _extract_tickers(payload)
        ),
        results=_summarize_signal_results(payload),
        report_paths=paths,
        decision=_derive_decision(payload),
    )


def default_command_runner(spec: str, config: Mapping[str, Any] | None) -> CommandOutcome:
    """Runner real: interpreta `spec` como argumentos CLI y llama a `dispatch`."""
    from investmentops.cli import build_parser, dispatch

    argv = str(spec).split()
    args = build_parser().parse_args(argv)
    result = dispatch(args, config=config)
    if args.command == "opportunity-screener" and isinstance(result, list):
        tickers, results = _opportunity_ai_results(result, config)
        return CommandOutcome(
            command=args.command,
            status="completed",
            tickers=tickers,
            results=results,
            decision=SignalDecision.SIGNAL if tickers else SignalDecision.NO_ACTION,
        )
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
