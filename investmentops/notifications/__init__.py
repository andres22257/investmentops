"""Notificaciones por Telegram con política anti-ruido."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import Any

import requests

from investmentops.config import load_config

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"
TELEGRAM_MESSAGE_LIMIT = 4096


class TelegramSendError(RuntimeError):
    """Error al enviar un mensaje a Telegram, sin exponer credenciales."""


class TelegramMessageSender:
    """Envía mensajes a Telegram o los registra en `dry_run`."""

    def __init__(
        self,
        *,
        config: Mapping[str, Any] | None = None,
        dry_run: bool | None = None,
        timeout: float = 30.0,
    ) -> None:
        cfg = config if config is not None else load_config()
        notifications = cfg.get("notifications") or {}
        telegram = notifications.get("telegram") or {}
        self._token = (
            os.environ.get("TOKEN_TELEGRAM")
            or os.environ.get("TELEGRAM_BOT_TOKEN")
            or telegram.get("TOKEN_TELEGRAM")
            or telegram.get("bot_token")
            or ""
        )
        self._chat_id = (
            os.environ.get("TOKEN_NUMBER")
            or os.environ.get("TELEGRAM_CHAT_ID")
            or telegram.get("TELEGRAM_CHAT_ID")
            or telegram.get("TOKEN_NUMBER")
            or telegram.get("TELEGRAM_NUMBER")
            or telegram.get("chat_id")
            or ""
        )
        if dry_run is None:
            dry_run = bool(notifications.get("dry_run", True))
        self._dry_run = dry_run
        self._timeout = timeout

    @property
    def dry_run(self) -> bool:
        return self._dry_run

    def send(self, *, text: str) -> dict[str, Any]:
        """Envía un mensaje (o lo registra en `dry_run`)."""
        if self._dry_run:
            return {"status": "dry_run"}
        if not self._token or not self._chat_id:
            raise TelegramSendError(
                "Faltan TOKEN_TELEGRAM y TOKEN_NUMBER. Configúralos por entorno o "
                "en config.local.toml, sección [notifications.telegram]."
            )

        message = (
            f"{text[:TELEGRAM_MESSAGE_LIMIT - 3]}..."
            if len(text) > TELEGRAM_MESSAGE_LIMIT
            else text
        )
        url = TELEGRAM_API_URL.format(token=self._token)
        last_error: str | None = None
        for _attempt in range(3):
            try:
                response = requests.post(
                    url,
                    json={"chat_id": self._chat_id, "text": message},
                    timeout=self._timeout,
                )
            except requests.RequestException as exc:
                last_error = type(exc).__name__
                continue

            if response.status_code == 200:
                try:
                    result = response.json()
                except ValueError:
                    result = {}
                if isinstance(result, dict) and result.get("ok") is True:
                    message_result = result.get("result")
                    message_id = (
                        message_result.get("message_id")
                        if isinstance(message_result, dict)
                        else None
                    )
                    return {
                        "status": "sent",
                        "message_id": message_id,
                    }
                last_error = "respuesta de Telegram inválida"
                break

            last_error = f"HTTP {response.status_code}"
            if response.status_code < 500:
                break

        raise TelegramSendError(f"No se pudo enviar el mensaje a Telegram: {last_error}")


def build_command_message(
    *,
    command: str,
    run_id: str,
    status: str,
    tickers: Sequence[str],
    results: Sequence[str],
    changes: Sequence[str],
    limitations: Sequence[str],
    report_path: str | None,
) -> str:
    """Construye el mensaje de Telegram para el resultado de un comando."""
    lines = [
        f"InvestmentOps: resultado de {command}",
        f"Ciclo: {run_id}",
        f"Estado: {status}",
        f"Tickers/posiciones: {', '.join(tickers) if tickers else 'n/d'}",
    ]
    if results:
        lines.append("Resultados importantes:")
        lines.extend(f"- {result}" for result in results)
    if changes:
        lines.append("Cambios frente al ciclo anterior:")
        lines.extend(f"- {change}" for change in changes)
    if limitations:
        lines.append("Datos faltantes / limitaciones:")
        lines.extend(f"- {limitation}" for limitation in limitations)
    if report_path:
        lines.append(f"Reporte completo: {report_path}")
    return "\n".join(lines)
