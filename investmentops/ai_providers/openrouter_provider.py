"""Integración con OpenRouter para NVIDIA Nemotron 3 Super (free).

OpenRouter expone una API OpenAI-compatible en `https://openrouter.ai/api/v1`,
por lo que esta implementación reutiliza el mismo patrón HTTP de `OpenAIAIProvider`.

Soporta una lista ordenada de API keys con rotación: si una clave agota su
cuota (HTTP 402) o alcanza el límite de tasa (HTTP 429), se pasa a la
siguiente clave. No rota ante errores de autenticación (401/403) ni ante
errores permanentes (payload/JSON/formato inválidos). La clave nunca aparece
en mensajes de error ni logs.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning:free"

#: Categorías de error para decidir la rotación de claves (ver
#: `investmentops.ai_providers.contracts.AIProviderError.kind`).
KIND_AUTH = "auth"
KIND_QUOTA = "quota"
KIND_RATE_LIMIT = "rate_limit"
KIND_TRANSIENT = "transient"
KIND_PERMANENT = "permanent"

#: Categorías ante las que NUNCA se rota de clave.
_NO_ROTATE_KINDS = frozenset({KIND_AUTH, KIND_PERMANENT})


class OpenRouterAIProvider:
    """Proveedor de IA compatible con la API OpenAI-compatible de OpenRouter."""

    def __init__(
        self,
        api_key: str | None = None,
        api_keys: Sequence[str] | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 600.0,  # 10 minutos
        max_retries: int | None = None,
        max_rotations: int | None = None,
    ) -> None:
        cfg = config if config is not None else load_config()
        ai_providers_cfg = cfg.get("ai_providers", {})
        openrouter_cfg = ai_providers_cfg.get("openrouter", {})
        base_url = base_url or openrouter_cfg.get("base_url")
        model = model or resolve_provider_model("openrouter", cfg)

        self._api_keys = self._resolve_api_keys(api_key, api_keys, openrouter_cfg)
        if not self._api_keys:
            raise AIProviderError(
                "Falta la API key de OpenRouter. Configúrala en "
                "config.local.toml, sección [ai_providers.openrouter] "
                "(campo api_key o api_keys), o vía la variable de entorno "
                "OPENROUTER_API_KEY.",
                kind=KIND_AUTH,
            )

        self._api_key = self._api_keys[0]
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._model = model or DEFAULT_MODEL
        self._timeout = timeout
        if max_retries is None:
            max_retries = int(openrouter_cfg.get("max_retries", 2) or 2)
        self._max_retries = max_retries
        if max_rotations is None:
            max_rotations = int(openrouter_cfg.get("max_rotations", 0) or 0)
        self._max_rotations = max_rotations

    def _resolve_api_keys(
        self,
        api_key: str | None,
        api_keys: Sequence[str] | None,
        openrouter_cfg: dict[str, Any],
    ) -> list[str]:
        """Resuelve la lista ordenada de claves sin exponerlas en errores."""
        if api_keys:
            keys = [str(k).strip() for k in api_keys if str(k).strip()]
            if keys:
                return keys

        configured = openrouter_cfg.get("api_keys") or []
        keys = [str(k).strip() for k in configured if str(k).strip()]
        if keys:
            return keys

        env_keys: list[str] = []
        for index in range(1, 101):
            env_key = os.environ.get(f"OPENROUTER_API_KEY_{index}")
            if not env_key:
                break
            env_keys.append(env_key.strip())
        if env_keys:
            return env_keys

        single = (
            api_key
            or openrouter_cfg.get("api_key")
            or os.environ.get("OPENROUTER_API_KEY")
        )
        if single:
            return [str(single).strip()]

        return []

    def complete(
        self,
        prompt: str,
        data: Mapping[str, Any] | None = None,
    ) -> AIProviderResponse:
        """Invoca a OpenRouter con rotación de claves ante cuota/rate-limit."""
        if not prompt or not prompt.strip():
            raise AIProviderError(
                "El prompt no puede estar vacío.", kind=KIND_PERMANENT
            )

        message_content = self._build_message_content(prompt, data)

        keys_to_try = self._api_keys
        if self._max_rotations:
            keys_to_try = self._api_keys[: self._max_rotations]

        last_error: AIProviderError | None = None
        for key in keys_to_try:
            attempts = 0
            while True:
                try:
                    return self._complete_once(message_content, key)
                except AIProviderError as exc:
                    last_error = exc
                    if exc.kind == KIND_TRANSIENT and attempts < self._max_retries:
                        attempts += 1
                        continue
                    break
            if last_error is not None and last_error.kind in _NO_ROTATE_KINDS:
                break

        if last_error is not None:
            raise last_error
        raise AIProviderError(
            "No se pudo completar la solicitud a OpenRouter: no hay claves disponibles.",
            kind=KIND_AUTH,
        )

    def _build_message_content(
        self, prompt: str, data: Mapping[str, Any] | None
    ) -> str:
        message_content = prompt
        if data:
            try:
                serialized_data = json.dumps(
                    data, ensure_ascii=False, indent=2, default=str
                )
            except TypeError as exc:
                raise AIProviderError(
                    f"Los datos proporcionados no se pudieron serializar a JSON: {exc}",
                    kind=KIND_PERMANENT,
                ) from exc
            message_content = f"{prompt}\n\nDatos:\n{serialized_data}"
        return message_content

    def _complete_once(
        self, message_content: str, api_key: str
    ) -> AIProviderResponse:
        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._model,
            "temperature": 0.0,
            "top_p": 1,
            "max_tokens": 8192,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres un analista financiero que responde ÚNICAMENTE con el "
                        "resultado final solicitado, en el formato exacto pedido. No "
                        "incluyas razonamiento paso a paso, deliberaciones internas "
                        "ni repitas las instrucciones. Empieza directamente con la "
                        "decisión o el resumen final."
                    ),
                },
                {"role": "user", "content": message_content},
            ],
        }

        try:
            response = requests.post(
                url, headers=headers, json=body, timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA OpenRouter: {exc}",
                kind=KIND_TRANSIENT,
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "OpenRouter rechazó la solicitud (API key inválida o sin permisos).",
                kind=KIND_AUTH,
            )
        if response.status_code == 402:
            raise AIProviderError(
                "OpenRouter respondió con cuota agotada o sin créditos (402).",
                kind=KIND_QUOTA,
            )
        if response.status_code == 429:
            raise AIProviderError(
                "OpenRouter respondió con un límite de tasa excedido (429).",
                kind=KIND_RATE_LIMIT,
            )
        if response.status_code >= 500:
            raise AIProviderError(
                f"OpenRouter respondió con un error de servidor ({response.status_code}).",
                kind=KIND_TRANSIENT,
            )
        if response.status_code >= 400:
            detail = ""
            try:
                error_payload = response.json().get("error")
                if isinstance(error_payload, dict):
                    message = error_payload.get("message")
                    code = error_payload.get("code")
                    detail = str(message or "")
                    if code is not None:
                        detail = f"{detail} (code={code})" if detail else f"code={code}"
            except (AttributeError, ValueError):
                pass
            detail = detail.replace(api_key, "[redacted]").strip()
            detail_suffix = f": {detail}" if detail else ""
            raise AIProviderError(
                f"OpenRouter respondió con un error ({response.status_code}){detail_suffix}.",
                kind=KIND_PERMANENT,
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "OpenRouter devolvió una respuesta que no se pudo interpretar como JSON.",
                kind=KIND_PERMANENT,
            ) from exc

        # OpenRouter puede responder con HTTP 200 pero con un cuerpo de error
        # cuando el proveedor aguas arriba falla (p. ej. un modelo gratuito
        # saturado). En ese caso no hay `choices`; reportamos el mensaje real
        # en lugar de un error genérico "sin contenido interpretable".
        if isinstance(response_json, dict):
            error_payload = response_json.get("error")
            if error_payload:
                message = error_payload.get("message") if isinstance(error_payload, dict) else str(error_payload)
                code = error_payload.get("code") if isinstance(error_payload, dict) else None
                suffix = f" (code={code!r})" if code is not None else ""
                kind = self._classify_error_payload(code, message)
                raise AIProviderError(
                    f"OpenRouter respondió con un error: {message}{suffix}",
                    kind=kind,
                )

        choices = response_json.get("choices")
        if not choices:
            raise AIProviderError(
                "OpenRouter devolvió una respuesta sin contenido interpretable.",
                kind=KIND_PERMANENT,
            )

        choice = choices[0] if isinstance(choices[0], dict) else {}
        message = choice.get("message") or {}
        content = message.get("content", "") if isinstance(message, dict) else ""
        if isinstance(content, list):
            content_text = "\n".join(
                str(block.get("text", ""))
                for block in content
                if isinstance(block, dict) and block.get("text")
            )
        else:
            content_text = str(content or "")

        # Some reasoning models return the useful text in `reasoning` while
        # leaving `content` empty. Preserve that response instead of turning
        # a valid HTTP response into a generic provider error.
        if not content_text.strip() and isinstance(message, dict):
            reasoning = message.get("reasoning", "")
            if isinstance(reasoning, list):
                content_text = "\n".join(
                    str(block.get("text", ""))
                    for block in reasoning
                    if isinstance(block, dict) and block.get("text")
                )
            else:
                content_text = str(reasoning or "")

        if not content_text.strip() and isinstance(message, dict):
            reasoning_details = message.get("reasoning_details", [])
            if isinstance(reasoning_details, list):
                content_text = "\n".join(
                    str(block.get("text", ""))
                    for block in reasoning_details
                    if isinstance(block, dict) and block.get("text")
                )

        if not content_text.strip():
            content_text = str(choice.get("text") or "")

        content_text = content_text.strip()
        if not content_text:
            finish_reason = choice.get("finish_reason")
            raise AIProviderError(
                "OpenRouter devolvió una respuesta sin texto interpretable"
                f" (finish_reason={finish_reason!r}).",
                kind=KIND_PERMANENT,
            )

        return AIProviderResponse(
            content=content_text,
            provider="openrouter",
            model=response_json.get("model", self._model),
            generated_at=datetime.now(timezone.utc),
        )

    def _classify_error_payload(self, code: Any, message: Any) -> str:
        """Clasifica el cuerpo de error de OpenRouter para decidir la rotación."""
        text = f"{code} {message}".lower()
        if code in (401, 403) or "unauthorized" in text or "invalid api key" in text:
            return KIND_AUTH
        if code == 402 or "insufficient_quota" in text or "insufficient credits" in text or "out of credits" in text:
            return KIND_QUOTA
        if code == 429 or "rate limit" in text or "rate_limit" in text:
            return KIND_RATE_LIMIT
        if (code is not None and code >= 500) or "overloaded" in text or "upstream" in text or "temporarily" in text:
            return KIND_TRANSIENT
        return KIND_PERMANENT