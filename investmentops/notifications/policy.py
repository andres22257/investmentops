"""Política anti-ruido de notificaciones (Fase 4)."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from investmentops.signals import SignalDecision

#: Decisiones que SÍ pueden generar una notificación (el resto se guarda sin avisar).
_NOTIFY_DECISIONS = frozenset({SignalDecision.SIGNAL, SignalDecision.REVIEW_REQUIRED})


def _default_clock() -> float:
    return time.time()


class NotificationPolicy:
    """Decide si un evento merece aviso, con cooldown, dedup y ventana de silencio."""

    def __init__(
        self,
        *,
        min_interval_seconds: float = 21600.0,
        max_notifications_per_day: int = 3,
        silence_window: str = "22:00-08:00",
        state_path: str | Path | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.min_interval_seconds = float(min_interval_seconds)
        self.max_notifications_per_day = int(max_notifications_per_day)
        self.silence_window = silence_window or ""
        self.state_path = Path(state_path) if state_path else None
        self._clock = clock if clock is not None else _default_clock
        self._state = self._load_state()

    @classmethod
    def from_config(
        cls, config: Mapping[str, Any] | None, *, clock: Callable[[], float] | None = None
    ) -> NotificationPolicy:
        notifications = (config or {}).get("notifications") or {}
        # OJO: no usar `or` con el default: `0` es válido (sin cooldown / sin tope).
        raw_interval = notifications.get("min_interval_seconds", 21600)
        min_interval_seconds = (
            21600.0 if raw_interval in (None, "") else max(0.0, float(raw_interval))
        )
        raw_cap = notifications.get(
            "max_notifications_per_day",
            notifications.get("max_emails_per_day", 3),
        )
        max_notifications_per_day = 3 if raw_cap in (None, "") else int(raw_cap)
        return cls(
            min_interval_seconds=min_interval_seconds,
            max_notifications_per_day=max_notifications_per_day,
            silence_window=notifications.get("silence_window", "22:00-08:00") or "",
            state_path=notifications.get("state_path"),
            clock=clock,
        )

    def should_send(
        self,
        *,
        command: str,
        ticker: str,
        decision: SignalDecision | str,
        event_key: str | None = None,
    ) -> tuple[bool, str]:
        """Devuelve ``(autorizado, motivo)`` según la política."""
        if not isinstance(decision, SignalDecision):
            decision = SignalDecision(str(decision))
        if decision not in _NOTIFY_DECISIONS:
            return (
                False,
                f"señal {decision.value} no alcanza el umbral "
                "(solo SIGNAL/REVIEW_REQUIRED)",
            )

        now = self._clock()
        if self._in_silence_window(now):
            return False, "ventana de silencio"

        if event_key and event_key in self._state.get("seen_events", set()):
            return False, "evento ya notificado (dedup)"

        key = f"{command}:{ticker}"
        last = self._state.get("last_sent", {}).get(key)
        if last is not None and now - last < self.min_interval_seconds:
            return False, "cooldown por (comando, ticker)"

        day_key = self._day_key(now)
        if self._state.get("daily_counts", {}).get(day_key, 0) >= self.max_notifications_per_day:
            return False, "tope diario de notificaciones"

        return True, "autorizado"

    def record_sent(
        self,
        *,
        command: str,
        ticker: str,
        event_key: str | None = None,
        now: float | None = None,
    ) -> None:
        now = float(now if now is not None else self._clock())
        key = f"{command}:{ticker}"
        self._state.setdefault("last_sent", {})[key] = now
        day_key = self._day_key(now)
        counts = self._state.setdefault("daily_counts", {})
        counts[day_key] = counts.get(day_key, 0) + 1
        if event_key:
            self._state.setdefault("seen_events", set()).add(event_key)
        self._save_state()

    def _day_key(self, now: float) -> str:
        return datetime.fromtimestamp(now).date().isoformat()

    def _in_silence_window(self, now: float) -> bool:
        if not self.silence_window:
            return False
        try:
            start_str, end_str = self.silence_window.split("-")
            start = datetime.strptime(start_str.strip(), "%H:%M").time()
            end = datetime.strptime(end_str.strip(), "%H:%M").time()
        except ValueError:
            return False
        current = datetime.fromtimestamp(now).time()
        if start <= end:
            return start <= current <= end
        return current >= start or current <= end

    def _load_state(self) -> dict[str, Any]:
        if not self.state_path or not self.state_path.is_file():
            return {}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {}
            if "seen_events" in data:
                data["seen_events"] = set(data["seen_events"])
            return data
        except (ValueError, OSError):
            return {}

    def _save_state(self) -> None:
        if not self.state_path:
            return
        try:
            data = dict(self._state)
            if "seen_events" in data:
                data["seen_events"] = sorted(data["seen_events"])
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError:
            pass
