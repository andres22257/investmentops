# investmentops/ai_providers/gemini_provider.py
"""Integración concreta con Gemini — implementación de `AIProvider`.

Cubre la tarea "Implementar la integración concreta con Gemini
(`GeminiAIProvider`) en `investmentops/ai_providers/gemini_provider.py`,
mismo criterio que OpenAI" (TASKS.md, Fase 10, "Proveedores de IA
adicionales").

Sigue exactamente el mismo patrón ya usado por `AnthropicAIProvider`
(`investmentops/ai_providers/anthropic_provider.py`, Fase 1) y por
`OpenAIAIProvider` (`investmentops/ai_providers/openai_provider.py`,
Fase 10), adaptado al formato de la API de Gemini
(`POST /v1beta/models/{model}:generateContent`, con un arreglo
`contents` de `{parts: [{text}]}`, y la respuesta en
`candidates[0].content.parts[].text`), en vez del formato de mensajes de
Anthropic/OpenAI. A diferencia de ambos, Gemini no autentica con un
header (`x-api-key`/`Authorization`): la API key se envía como parámetro
de consulta (`?key=...`) en la URL.

Este módulo implementa el contrato `AIProvider`
(investmentops.ai_providers.contracts): recibe un prompt (texto) y datos
estructurados opcionales, invoca la API de Gemini, y devuelve una
`AIProviderResponse` con el texto de respuesta y los metadatos de
procedencia (proveedor, modelo, fecha). No interpreta ni parsea el
contenido de la respuesta más allá de extraer el texto: esa
interpretación (ej. a `AnalysisResult`) es responsabilidad de quien
invoca esta interfaz (un agente de investmentops.analysis_engines).

Conforme a `EXTENDING.md`:
- No se modifica `investmentops/ai_providers/contracts.py` ni
  `investmentops/ai_providers/selection.py`.
- No se modifica `AnthropicAIProvider`, `OpenAIAIProvider` ni ningún
  agente de análisis existente.
- Cualquier fallo (red, autenticación, límite de tasa, formato de
  respuesta inesperado) se traduce a `AIProviderError`, nunca se deja
  escapar una excepción específica de `requests` sin traducir.

Fuera de alcance de este módulo (tareas separadas y siguientes de esta
misma sección de `TASKS.md`):
- Registrar `"gemini"` en `investmentops/ai_providers/factory.py`
  (`_PROVIDER_FACTORIES`): tarea separada y siguiente.
- Escribir las pruebas de este proveedor (mockeando `requests.post`,
  mismo patrón que `investmentops/tests/test_ai_providers_anthropic.py`/
  `test_ai_providers_openai.py`): tarea separada y siguiente.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-pro"
PREFERRED_GEMINI_MODELS = (
    "gemini-flash-latest",
    "gemini-pro-latest",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash",
)


def _normalize_gemini_model(model: str) -> str:
    """Normalize Gemini model identifiers to API-compatible format."""
    model = model.strip()
    if model.startswith("models/"):
        model = model[len("models/"):]
    return re.sub(r"\s+", "-", model).lower()


def _normalize_text_tokens(value: str) -> tuple[str, ...]:
    """Normalize arbitrary text to a tuple of lowercase tokens."""
    normalized = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    return tuple(token for token in normalized.split() if token)


def _fetch_available_gemini_models(api_key: str, base_url: str) -> list[dict[str, str]]:
    """Devuelve el catálogo de modelos de Gemini, cacheado por credencial.

    El catálogo se consulta al resolver un nombre de modelo "para mostrar"
    (ej. ``"Gemini 2 Flash"``) y al buscar un modelo alternativo tras un
    404. Sin caché, cada agente de análisis construye su propio proveedor
    y repite la misma consulta, lo que suma una ida y vuelta HTTP por
    agente en cada ejecución. El catálogo cambia con muy poca frecuencia
    comparado con la duración de un proceso de la CLI, así que se cachea
    en memoria durante la vida del proceso.

    El resultado se copia antes de devolverlo para que nadie pueda mutar
    la entrada cacheada.
    """
    return [dict(model) for model in _fetch_available_gemini_models_cached(api_key, base_url)]


@lru_cache(maxsize=8)
def _fetch_available_gemini_models_cached(
    api_key: str, base_url: str
) -> tuple[dict[str, str], ...]:
    url = f"{base_url.rstrip('/')}/models"
    try:
        response = requests.get(url, params={"key": api_key}, timeout=30)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise AIProviderError(
            "No se pudo consultar la lista de modelos disponibles de Gemini: "
            f"{exc}"
        ) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise AIProviderError(
            "La lista de modelos de Gemini no se pudo interpretar como JSON."
        ) from exc

    return tuple(payload.get("models", []))


def _strip_gemini_model_prefix(model_name: str) -> str:
    if model_name.startswith("models/"):
        return model_name[len("models/"):]
    return model_name


def _select_fallback_gemini_model(
    current_model: str,
    api_key: str,
    base_url: str,
    *,
    excluded_models: frozenset[str] = frozenset(),
) -> str | None:
    available_models = _fetch_available_gemini_models(api_key, base_url)
    available_names = {
        _strip_gemini_model_prefix(model.get("name", ""))
        for model in available_models
    }

    for preferred_model in PREFERRED_GEMINI_MODELS:
        if (
            preferred_model in available_names
            and preferred_model != current_model
            and preferred_model not in excluded_models
        ):
            return preferred_model

    for model in available_models:
        model_name = _strip_gemini_model_prefix(model.get("name", ""))
        methods = model.get("supportedGenerationMethods") or []
        if (
            model_name != current_model
            and model_name not in excluded_models
            and "generateContent" in methods
        ):
            if "preview" not in model_name and "image" not in model_name:
                return model_name

    for model in available_models:
        model_name = _strip_gemini_model_prefix(model.get("name", ""))
        methods = model.get("supportedGenerationMethods") or []
        if (
            model_name != current_model
            and model_name not in excluded_models
            and "generateContent" in methods
        ):
            return model_name

    return None


def _resolve_gemini_model(
    requested_model: str,
    api_key: str,
    base_url: str,
) -> str:
    """Resolve the actual Gemini model name used by the API."""
    normalized_requested = _normalize_gemini_model(requested_model)

    # Fast-path: if the requested name already looks like an API model name,
    # use it directly.
    if normalized_requested and not any(char.isupper() for char in requested_model):
        return normalized_requested

    available_models = _fetch_available_gemini_models(api_key, base_url)
    available_names = {
        _strip_gemini_model_prefix(model.get("name", ""))
        for model in available_models
    }
    requested_tokens = set(_normalize_text_tokens(requested_model))

    # Legacy display names such as "Gemini 2 Flash" should resolve to the
    # latest production equivalent if available.
    if {"gemini", "flash"}.issubset(requested_tokens):
        if "gemini-flash-latest" in available_names:
            return "gemini-flash-latest"
    if {"gemini", "pro"}.issubset(requested_tokens):
        if "gemini-pro-latest" in available_names:
            return "gemini-pro-latest"

    best_match = None
    best_score = 0
    best_preference = -1
    for model in available_models:
        model_name = model.get("name", "")
        display_name = model.get("displayName", "")
        candidate_names = [model_name, display_name]
        for candidate in candidate_names:
            candidate_tokens = set(_normalize_text_tokens(candidate))
            score = len(requested_tokens & candidate_tokens)
            if score == 0:
                continue

            preference = 0
            if "preview" not in candidate_tokens:
                preference += 1
            if "latest" in candidate_tokens:
                preference += 2
            if candidate == model_name and model_name in PREFERRED_GEMINI_MODELS:
                preference += 2

            if score > best_score or (score == best_score and preference > best_preference):
                best_score = score
                best_preference = preference
                best_match = model_name

    if best_match and best_score >= max(1, len(requested_tokens) - 1):
        if best_match.startswith("models/"):
            return best_match[len("models/"):]
        return best_match

    if "flash" in requested_tokens:
        for preferred_model in ("gemini-flash-latest", "gemini-pro-latest"):
            if preferred_model in available_names:
                return preferred_model

    if "pro" in requested_tokens:
        for preferred_model in ("gemini-pro-latest", "gemini-flash-latest"):
            if preferred_model in available_names:
                return preferred_model

    return normalized_requested


class GeminiAIProvider:
    """Proveedor de IA que cumple el contrato `AIProvider` usando Gemini.

    Ver investmentops.ai_providers.contracts.AIProvider: cualquier objeto
    con un método `complete(prompt, data=None) -> AIProviderResponse`
    cumple el contrato de forma estructural (`Protocol`), sin necesidad de
    heredar de una clase base. Esta clase es una implementación concreta
    de ese contrato para Gemini, mismo patrón ya usado por
    `AnthropicAIProvider`/`OpenAIAIProvider`.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> None:
        """Crea el proveedor, resolviendo credenciales desde argumentos o config.

        Parameters
        ----------
        api_key:
            API key de Gemini. Si no se indica, se intenta leer desde
            `config.local.toml`, sección `[ai_providers.gemini]` (ver
            CONFIGURATION.md).
        model:
            Identificador del modelo a usar (ej. ``"gemini-pro"``). Si no
            se indica, se intenta leer desde `[ai_providers.default]` en
            la configuración; si tampoco está ahí, se usa
            `DEFAULT_MODEL`. La selección de modelo por agente
            (`[agents]`) sigue siendo responsabilidad de
            `investmentops.ai_providers.selection`, no de esta clase.
        base_url:
            URL base de la API de Gemini. Si no se indica, se intenta
            leer desde `[ai_providers.gemini]`; si tampoco está ahí, se
            usa `DEFAULT_BASE_URL`.
        config:
            Diccionario de configuración ya cargado (como el que devuelve
            `investmentops.config.load_config`). Útil para pruebas, para
            no depender de un `config.local.toml` real en disco. Si no se
            indica y falta algún dato, se llama a `load_config()`.
        timeout:
            Tiempo máximo (segundos) de espera por solicitud HTTP.
        """
        if api_key is None:
            cfg = config if config is not None else load_config()
            ai_providers_cfg = cfg.get("ai_providers", {})
            gemini_cfg = ai_providers_cfg.get("gemini", {})
            api_key = api_key or gemini_cfg.get("api_key")
            base_url = base_url or gemini_cfg.get("base_url")
            model = model or resolve_provider_model("gemini", cfg)

        if not api_key:
            raise AIProviderError(
                "Falta la API key de Gemini. Configúrala en "
                "config.local.toml, sección [ai_providers.gemini] "
                "(ver CONFIGURATION.md)."
            )

        if model:
            model = _resolve_gemini_model(model, api_key, base_url or DEFAULT_BASE_URL)

        self._api_key = api_key
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._model = model or DEFAULT_MODEL
        self._timeout = timeout
        #: Modelos ya intentados por `complete` en este proveedor. Evita
        #: que el fallback por 404 entre en un ciclo infinito volviendo a
        #: un modelo que ya falló.
        self._attempted_models: frozenset[str] = frozenset()

    def complete(
        self,
        prompt: str,
        data: Mapping[str, Any] | None = None,
    ) -> AIProviderResponse:
        """Invoca a Gemini con un prompt y datos estructurados opcionales.

        Los datos estructurados (`data`), si se entregan, se serializan a
        JSON y se anexan al texto del prompt como parte del único bloque
        de texto enviado al modelo: la API de Gemini no tiene un campo
        separado para "datos estructurados", mismo criterio ya aplicado
        por `AnthropicAIProvider.complete`/`OpenAIAIProvider.complete`.

        Raises
        ------
        AIProviderError
            Si el prompt está vacío, los datos no se pueden serializar,
            Gemini no responde (error de red), la API key es inválida, se
            excede el límite de tasa, o la respuesta no se puede
            interpretar. Nunca devuelve una respuesta vacía o inventada
            como si fuera válida.
        """
        if not prompt or not prompt.strip():
            raise AIProviderError("El prompt no puede estar vacío.")

        message_content = prompt
        if data:
            try:
                serialized_data = json.dumps(
                    data, ensure_ascii=False, indent=2, default=str
                )
            except TypeError as exc:
                raise AIProviderError(
                    f"Los datos proporcionados no se pudieron serializar a "
                    f"JSON: {exc}"
                ) from exc
            message_content = f"{prompt}\n\nDatos:\n{serialized_data}"

        url = f"{self._base_url}/models/{self._model}:generateContent"
        params = {"key": self._api_key}
        headers = {"content-type": "application/json"}
        body = {
            "temperature": 0.0,
            "top_p": 1,
            "contents": [{"parts": [{"text": message_content}]}],
        }

        try:
            response = requests.post(
                url,
                params=params,
                headers=headers,
                json=body,
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA Gemini: {exc}"
            ) from exc

        if response.status_code >= 400:
            # Un 404 significa que *este modelo concreto* no existe o no
            # soporta `generateContent` en esta API key: cambiar de modelo
            # sí puede resolverlo. Un 429 (límite de tasa) y un 503
            # (servicio saturado) son condiciones de *cuota/carga de la
            # cuenta*, no del modelo: reintentar con otro modelo no las
            # arregla, consume una llamada HTTP extra a `/models` y
            # enmascara el error real ante quien invoca. Por eso solo el
            # 404 dispara el fallback (ver también el test
            # `test_complete_raises_on_rate_limit`).
            if response.status_code == 404:
                fallback_model = _select_fallback_gemini_model(
                    self._model,
                    self._api_key,
                    self._base_url,
                    excluded_models=self._attempted_models,
                )
                if fallback_model:
                    self._attempted_models = self._attempted_models | {
                        self._model,
                        fallback_model,
                    }
                    self._model = fallback_model
                    return self.complete(prompt, data)

            if response.status_code in (401, 403):
                raise AIProviderError(
                    "Gemini rechazó la solicitud (API key inválida o sin "
                    "permisos)."
                )
            if response.status_code == 429:
                raise AIProviderError(
                    "Gemini respondió con un límite de tasa excedido (429). "
                    "Espera unos segundos y reintenta, o configura otro "
                    "proveedor para este agente en config.local.toml, "
                    "sección [agents] (ver CONFIGURATION.md)."
                )
            if response.status_code == 503:
                raise AIProviderError(
                    "Gemini respondió que el servicio no está disponible "
                    "temporalmente (503). Reintenta más tarde."
                )
            if response.status_code == 404:
                raise AIProviderError(
                    f"Gemini no reconoce el modelo '{self._model}' (404) y no "
                    "hay ningún modelo alternativo disponible con esta API "
                    "key. Revisa [ai_providers.default].model en "
                    "config.local.toml (ver CONFIGURATION.md)."
                )

            raise AIProviderError(
                f"Gemini respondió con un error ({response.status_code})."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "Gemini devolvió una respuesta que no se pudo interpretar "
                "como JSON."
            ) from exc

        candidates = response_json.get("candidates")
        if not candidates:
            raise AIProviderError(
                "Gemini devolvió una respuesta sin contenido interpretable."
            )

        content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
        parts = (content or {}).get("parts") or []
        text_parts = [
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
        ]
        content_text = "".join(text_parts).strip()
        if not content_text:
            raise AIProviderError(
                "Gemini devolvió una respuesta sin texto interpretable."
            )

        return AIProviderResponse(
            content=content_text,
            provider="gemini",
            model=response_json.get("modelVersion", self._model),
            generated_at=datetime.now(timezone.utc),
        )