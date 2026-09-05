"""Notificaciones por correo transaccional (Brevo) con anti-ruido.

Fase 4 del plan `PLAN_ACCION.md`: un correo por comando, con dedup, cooldown,
ventana de silencio y umbrales. El envío es la EXCEPCIÓN, no la regla. Las
credenciales se resuelven desde variables de entorno o `config.local.toml`
(nunca desde código, logs ni excepciones).
"""

from __future__ import annotations

import html
import os
from typing import Any, Mapping, Sequence

import requests

from investmentops.config import load_config

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


class EmailSendError(RuntimeError):
    """Error al enviar un correo transaccional (sin exponer credenciales)."""


class TransactionalEmailSender:
    """Envía correos transaccionales con la API SMTP de Brevo."""

    def __init__(
        self,
        *,
        config: Mapping[str, Any] | None = None,
        dry_run: bool | None = None,
        timeout: float = 30.0,
    ) -> None:
        cfg = config if config is not None else load_config()
        notifications = cfg.get("notifications") or {}
        brevo = notifications.get("brevo") or {}
        self._api_key = os.environ.get("BREVO_API_KEY") or brevo.get("api_key") or ""
        self._sender_email = (
            os.environ.get("BREVO_SENDER_EMAIL") or brevo.get("sender_email") or ""
        )
        self._sender_name = (
            os.environ.get("BREVO_SENDER_NAME")
            or brevo.get("sender_name")
            or "InvestmentOps"
        )
        self._recipient = (
            os.environ.get("BREVO_ALERT_RECIPIENT")
            or notifications.get("recipient")
            or brevo.get("recipient")
            or ""
        )
        if dry_run is None:
            dry_run = bool(notifications.get("dry_run", True))
        self._dry_run = dry_run
        self._timeout = timeout

    @property
    def dry_run(self) -> bool:
        return self._dry_run

    def send(self, *, subject: str, html_body: str, text_body: str) -> dict[str, Any]:
        """Envía un correo (o lo registra en `dry_run`). Devuelve el estado.

        Nunca incluye la API key en el resultado ni en los errores.
        """
        if self._dry_run:
            return {
                "status": "dry_run",
                "subject": subject,
                "recipient": self._recipient or "(sin destinatario)",
            }
        if not self._api_key or not self._sender_email or not self._recipient:
            raise EmailSendError(
                "Faltan credenciales de Brevo (BREVO_API_KEY, "
                "BREVO_SENDER_EMAIL, BREVO_ALERT_RECIPIENT). Configúralas por "
                "entorno o en config.local.toml, sección [notifications.brevo]."
            )

        payload = {
            "sender": {"name": self._sender_name, "email": self._sender_email},
            "to": [{"email": self._recipient, "name": self._recipient}],
            "subject": subject,
            "htmlContent": html_body,
            "textContent": text_body,
        }
        headers = {"api-key": self._api_key, "Content-Type": "application/json"}

        last_error: Exception | None = None
        for _attempt in range(3):
            try:
                response = requests.post(
                    BREVO_API_URL, headers=headers, json=payload, timeout=self._timeout
                )
            except requests.RequestException as exc:
                last_error = exc
                continue
            if response.status_code in (200, 201, 202):
                return {
                    "status": "sent",
                    "message_id": str(response.status_code),
                    "recipient": self._recipient,
                }
            last_error = EmailSendError(f"Brevo respondió {response.status_code}.")
            if response.status_code >= 500:
                continue
            break
        raise EmailSendError(f"No se pudo enviar el correo: {last_error}") from last_error


def build_command_email(
    *,
    command: str,
    run_id: str,
    status: str,
    tickers: Sequence[str],
    results: Sequence[str],
    changes: Sequence[str],
    limitations: Sequence[str],
    report_path: str | None,
) -> tuple[str, str, str]:
    """Construye ``(asunto, html, texto plano)`` para el correo de un comando."""
    subject = f"InvestmentOps: resultado de {command}"
    lines = [
        f"Comando: {command}",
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

    text_body = "\n".join(lines)
    html_body = "<div>" + "".join(f"<p>{html.escape(line)}</p>" for line in lines) + "</div>"
    return subject, html_body, text_body
