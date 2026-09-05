# PROGRESS.md

**Última actualización:** 2026-09-05

## Última tarea completada

Corrección de tests preexistentes obsoletos y configuración final:

- `test_ai_providers_gemini.py`: actualizado a la autenticación por header
  `X-goog-api-key` (antes esperaba el query param `?key=`).
- `test_ai_providers_factory.py`: los tests de "proveedor no soportado" usaban
  `"finnhub"`, que ya es soportado; ahora usan un nombre inexistente.
- `monitor.py`: `_parse_end` acepta hora del día (`"16:00"`) como parada diaria,
  y `outcome_from_dispatch` deriva `SignalDecision` (SIGNAL/REVIEW_REQUIRED)
  de resultados fuertes para que el correo solo se dispare ante señales reales.
- `config.local.toml`: Brevo configurado (api_key, sender_name, recipient),
  `[notifications].enabled=true` (dry_run=true), `[monitor].commands` con los
  8 comandos periódicos y `[monitor].end="16:00"`.

Nota de suite: los tests que dependen de red (yfinance/FMP/DeepSeek en vivo)
se cuelgan o tardan mucho en este entorno; el resto de la suite está verde.

- `investmentops/analysis_engines/scenarios.py`: `build_scenarios` (proyección
  determinística base/bajista/alcista de ingresos/beneficios a 1 y 2 años, con
  supuestos y ±5pp de incertidumbre).
- `investmentops/core/orchestrator.py`: `run_scenarios_engine` (motor
  determinístico con procedencia centinela) integrado en `investigate` en su
  propio try/except.
- `investmentops/reports/markdown.py` + `html.py`: sección
  `Escenarios (1-2 años)` (aditiva).
- Tests: `test_analysis_engines_scenarios.py` (3) y
  `test_reports_markdown_scenarios.py` (1 regresión de secciones).
- Corregido un test obsoleto preexistente (`test_reports_markdown_trend.py`).

Fase 7 del plan `PLAN_ACCION.md` (barrera anti-basura en screeners):

- `investmentops/signals.py`: `decide_signal` (confirmación multifactor: >= 3
  factores → SIGNAL, 1-2 → WATCH, 0 → NO_ACTION, datos insuficientes →
  INSUFFICIENT_DATA) y `format_signal_summary` (resumen corto).
- `investmentops/opportunity_screener.py` + `config.example.toml`:
  `minimum_favorable_categories` por defecto 2 → 3 (confirmación multifactor).
- Tests: `test_signals_decision.py` (4).

Fase 6 del plan `PLAN_ACCION.md` (aislamiento de contexto IA + trazabilidad):

- Verificado: los agentes son sin estado (`load_prompt` lee el archivo en cada
  invocación; cada agente construye su proveedor y llama a `complete` una vez).
  No hay memoria conversacional compartida entre tickers → NO se crea gestor de
  sesiones. La procedencia (`AnalysisProvenance`) ya existe en cada
  `AnalysisResult`. Sin cambios de código.

Fase 7B del plan `PLAN_ACCION.md` (`news-trading` frescura + auto-investigate):

- `investmentops/news_trading.py`: `max_news_age_days` (default 3) con filtro
  y orden por recencia en `_fetch_market_news_first`/`compress_news_events`;
  `review_tickers` determinista y flag `--investigate` (auto-investigate vía
  `_auto_investigate`).
- `investmentops/cli/__init__.py` + `__main__.py`: `--days` por defecto 3,
  flag `--investigate` y listado de reportes de investigate generados.
- `config.example.toml`: `[news_trading]`.
- Tests: `test_news_trading_freshness.py` (3).

Fase 5 del plan `PLAN_ACCION.md` (integración del `monitor`):

- subcomando CLI `monitor`, `default_command_runner` (interpreta specs CLI y
  delega en `dispatch`) y `outcome_from_dispatch` (adaptador de salidas).
- Tests: `test_monitor_runner.py` (3).

Fase 5 del plan `PLAN_ACCION.md` (núcleo del `monitor`):

- `investmentops/monitor.py`: `CommandOutcome` y `run_monitor` (bucle de
  ciclos con reloj, `sleep` y `run_command` inyectables; captura fallos
  parciales sin detener el ciclo).
- Integra Fase 2 (`build_run_result`/`save_run_result` → histórico por ciclo)
  y Fase 4 (`NotificationPolicy` + `TransactionalEmailSender` → un correo por
  comando solo si la política lo autoriza).
- `config.example.toml`: sección `[monitor]` (`interval_seconds`, `end`,
  `commands`).
- Tests: `investmentops/tests/test_monitor.py` (6 tests, sin red ni esperas).
- Pendiente (integración): subcomando CLI `monitor` + registro de runners
  reales por comando.

Fase 4 del plan `PLAN_ACCION.md` (Brevo + anti-ruido):

- `investmentops/signals.py`: enum `SignalDecision` (`NO_ACTION`, `WATCH`,
  `SIGNAL`, `INSUFFICIENT_DATA`, `REVIEW_REQUIRED`).
- `investmentops/notifications/__init__.py`: `TransactionalEmailSender`
  (API SMTP de Brevo, `dry_run`, reintentos, sin exponer la API key) y
  `build_command_email` (asunto + HTML + texto plano por comando).
- `investmentops/notifications/policy.py`: `NotificationPolicy` con umbral
  (solo `SIGNAL`/`REVIEW_REQUIRED`), dedup por `event_key`, cooldown por
  (comando, ticker), tope diario y ventana de silencio, con estado persistido.
- `config.example.toml`: secciones `[notifications]` y `[notifications.brevo]`.
- Tests: `investmentops/tests/test_notifications.py` (10 tests, sin red).
- El cableado de llamadas reales (tras los screeners/monitor) se hace en Fase 5.

Fase 3 del plan `PLAN_ACCION.md` (`expectations` prudente):

- `investmentops/expectations.py`: `compute_scenarios`/`_gordon_ev` calculan
  escenarios alcista/base/bajista deterministas (crecimiento implícito →
  revertir al sostenible → techo sostenible) con pérdida potencial,
  ganancia potencial e incertidumbre.
- `build_expectations_ai_payload`: eliminados `allowed_actions`/
  `buy_requires`; reglas de prudencia (`expectation_not_recommendation`,
  `scenario_based`, `require_risks_and_invalidation`, etc.) y campo
  `scenarios` por candidato.
- `render_expectations_decision`/`_deterministic_reading`/
  `format_expectations_candidate`/`render_expectations_report`: refraseadas a
  «Candidatas a revisar» con escenarios, pérdida potencial e invalidación,
  sin órdenes de compra/venta.
- `prompts/expectations.md`: reescrito con reglas de prudencia.
- Tests: `investmentops/tests/test_expectations_scenarios.py` (5 nuevos) y
  `test_expectations.py` actualizado.

Fase 2 del plan `PLAN_ACCION.md` (salida JSON estructurada + histórico):

- `investmentops/core/run_result.py`: `RunResult` (run_id, command, status,
  started_at/finished_at, items, changes, limitations, report_path,
  notification) con `run_result_to_dict`/`run_result_from_dict` (serialización
  explícita de datetime/Path).
- `investmentops/core/run_history.py`: `save_run_result` (guarda
  `<output>/runs/<run_id>.json` e índice `index.json`), `load_previous_run`,
  `compute_changes` (diff de items) y `build_run_result`.
- `investmentops/core/orchestrator.py`:
  `investigate_and_generate_reports_with_run_result` (wrapper aditivo; no
  cambia `investigate` ni `investigate_and_generate_reports`).
- `investmentops/cli/__init__.py`: flag `--json` en `investigate` (guarda el
  RunResult como efecto secundario, sin cambiar el formato de salida).
- `config.example.toml`: `[output].save_json = false`.
- Tests: `investmentops/tests/test_core_run_result.py` (6 tests, sin red).

Fase 1 del plan `PLAN_ACCION.md` (rotación de claves OpenRouter):

- `AIProviderError` (`investmentops/ai_providers/contracts.py`) ahora lleva
  un atributo opcional `kind` (`auth`/`quota`/`rate_limit`/`transient`/
  `permanent`) para decidir la rotación de claves. Compatible con todas las
  llamadas existentes (`AIProviderError("msg")`).
- `OpenRouterAIProvider` (`investmentops/ai_providers/openrouter_provider.py`)
  acepta una lista ordenada de claves (`api_keys`) además de `api_key`, y rota
  a la siguiente clave ante cuota (HTTP 402) o límite de tasa (HTTP 429);
  reintenta errores transitorios (5xx) en la misma clave y NO rota ante
  autenticación (401/403) ni errores permanentes (JSON/formato inválidos). Las
  claves se resuelven desde config (`[ai_providers.openrouter].api_keys`/
  `api_key`) o variables de entorno (`OPENROUTER_API_KEY_1..N`,
  `OPENROUTER_API_KEY`), y nunca aparecen en mensajes de error.
- `config.example.toml`: nueva sección `[ai_providers.openrouter]`.
- Tests: `investmentops/tests/test_ai_providers_openrouter_rotation.py`
  (7 tests nuevos con clientes falsos, sin red).

## Archivos creados o modificados

Modificados:
- `investmentops/ai_providers/contracts.py`
- `investmentops/ai_providers/openrouter_provider.py`
- `investmentops/core/orchestrator.py`
- `investmentops/cli/__init__.py`
- `investmentops/__main__.py`
- `investmentops/expectations.py`
- `investmentops/news_trading.py`
- `investmentops/opportunity_screener.py`
- `investmentops/reports/markdown.py`
- `investmentops/reports/html.py`
- `investmentops/tests/test_reports_markdown_trend.py`
- `prompts/expectations.md`
- `investmentops/tests/test_expectations.py`
- `config.example.toml`
- `PLAN_ACCION.md`

Creados:
- `investmentops/tests/test_ai_providers_openrouter_rotation.py`
- `investmentops/core/run_result.py`
- `investmentops/core/run_history.py`
- `investmentops/tests/test_core_run_result.py`
- `investmentops/tests/test_expectations_scenarios.py`
- `investmentops/signals.py`
- `investmentops/notifications/__init__.py`
- `investmentops/notifications/policy.py`
- `investmentops/tests/test_notifications.py`
- `investmentops/monitor.py`
- `investmentops/tests/test_monitor.py`
- `investmentops/tests/test_monitor_runner.py`
- `investmentops/tests/test_news_trading_freshness.py`
- `investmentops/tests/test_signals_decision.py`
- `investmentops/analysis_engines/scenarios.py`
- `investmentops/tests/test_analysis_engines_scenarios.py`
- `investmentops/tests/test_reports_markdown_scenarios.py`

## Nota sobre el estado de la suite

Al ejecutar `pytest -q` se detectaron fallos PREEXISTENTES, ajenos a la Fase
1 (archivos no tocados por esta fase): `test_ai_providers_gemini.py` (assert
`params` en la llamada a requests) y `test_ai_providers_factory.py` (mensaje
de la fábrica de proveedores de datos, hoy resuelve Finnhub). Los tests de la
Fase 1 (OpenRouter + contrato) pasan 16/16.

## Próxima tarea recomendada

Plan `PLAN_ACCION.md` completado (Fases 1-8 y 7B). Pendiente opcional: cablear
`format_signal_summary` al inicio de cada reporte de screener, y diagnosticar
los fallos preexistentes restantes de la suite completa.