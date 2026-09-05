# Plan de acción — InvestmentOps

**Basado en:** `PLAN_VALOR_REAL.md` (contexto de producto).
**Fecha:** 2026-09-05.
**Estado del proyecto verificado:** 2026-09-05 (inspección real del código, no supuestos).

Este plan convierte los objetivos de `PLAN_VALOR_REAL.md` en pasos técnicos
ordenados y ejecutables. Cada fase indica archivos/funciones existentes,
cambios propuestos, configuración, tests cortos, riesgos, coste y criterio de
éxito. Las fases son aditivas y respetan las restricciones del documento de
origen (no fusionar con FinceptTerminal, no ejecutar órdenes, CONGELAR
`portfolio` y `portfolio-review` sin tocarlos, no recortar secciones de
`investigate`).

---

## 0. Reglas de oro para la IA ejecutora

1. **Trabaja UNA fase a la vez y en el orden indicado.** No adelantes fases
   que dependen de otras.
2. **Verifica antes de asumir.** El código real manda sobre este plan. Si un
   archivo/función ya no existe o cambió, ajústate y anótalo en la fase.
3. **Tests cortos y sin red.** Todos los tests nuevos usan clientes falsos
   (`unittest.mock.Mock`/`patch` sobre `requests.post` o proveedores falsos
   inyectados). NUNCA llaman a una API real (FMP, OpenRouter, Brevo,
   yfinance). Cada test debe correr en < 1 segundo y cubrir UN solo
   comportamiento. El patrón ya existe en el repo: ver
   `investmentops/tests/test_ai_providers_openrouter.py`.
4. **`portfolio` y `portfolio-review` están CONGELADOS.** NO se tocan en
   absoluto: ni su código, ni sus prompts, ni su salida, ni se les añade
   envoltura de correo o JSON. Ninguna fase del plan los modifica. Si una
   fase los necesita, solo los EJECUTA tal cual (sin cambiarlos). Cualquier
   cambio que altere su salida actual está prohibido.
5. **Nunca** introduzcas secretos (API keys) en código, docs, tests, reportes,
   correos ni logs. La API key de Brevo compartida antes está COMPROMETIDA:
   el usuario debe revocarla y generar una nueva (no se guarda en ningún sitio).
6. Al terminar una fase: marca su checkbox `- [x]`, añade una línea en
   `PROGRESS.md` y corre `pytest` para confirmar que nada se rompió.
7. El sistema **informa y contextualiza, no decide**. Ninguna fase debe emitir
   un veredicto binario de compra/venta sin evidencia, escenarios y
   condiciones de invalidación.

---

## 1. Estado verificado (hallazgos clave)

### Comandos de la CLI (`investmentops/cli/__init__.py`, `build_parser`/`dispatch`)

| Comando | Existe | Estado |
|---|---|---|
| `investigate TICKER [--format]` | Sí | Profundo ya (muchos motores; ver §8). |
| `compare TICKERS... [--format]` | Sí | Funcional. |
| `history` / `detail TICKER` | Sí | Solo datos normalizados cacheados, NO hallazgos de IA. |
| `watchlist add/remove/list/run` | Sí | Funcional. |
| `news-trading` | Sí | Funciona, pero coge noticias poco recientes y deja el `investigate` a mano (ver Fase 7B). |
| `earnings-screener` / `momentum-screener` | Sí | Funciona; a mejorar (ruido y recomendaciones, ver Fase 7). |
| `opportunity-screener` | Sí | Funciona; a mejorar (objetivos pequeños y ruido, ver Fase 7). |
| `expectations` | Sí | Emite `COMPRAR/NO COMPRAR` → comportamiento "yolo" a corregir. |
| `discover` | Sí | Funcional. |
| `portfolio` | Sí | CONGELADO — no se toca en absoluto. |
| `portfolio-review` | Sí | CONGELADO — no se toca en absoluto. |
| `monitor`/`watch` | **No** | Falta (Fase 5). |

### Proveedores de IA (`investmentops/ai_providers/`)

- `factory.py` (`build_ai_provider`, `_PROVIDER_FACTORIES`): registra
  `anthropic`, `openai`, `gemini`, `ollama`, `deepseek`, `openrouter`.
- `contracts.py`: `AIProvider` (protocol), `AIProviderResponse`,
  `AIProviderError` (sin subclases ni categoría de error).
- `openrouter_provider.py` (`OpenRouterAIProvider`): **una sola API key**,
  sin rotación; todos los fallos se traducen a `AIProviderError` genérico
  (no distingue cuota/rate-limit/auth/error permanente/temporal).

### Correo / vigilancia / JSON

- **No existe** integración de correo (Brevo u otro) en el código.
- **No existe** comando `monitor`/`watch` ni programación por horario.
- `data_layer/history.py` cachea **solo datos normalizados** (entrada), no
  resultados de análisis ni salida JSON por ejecución. No hay modelo
  `RunResult` tipo el ejemplo JSON de `PLAN_VALOR_REAL.md`.

### Config (`investmentops/config/__init__.py`, `load_config`)

- `config.example.toml` NO tiene sección `[ai_providers.openrouter]`
  (el proveedor sí la lee) ni nada de Brevo/monitor. `config.local.toml`
  no se versiona (correcto).

### Tests

- ~200 archivos de test, todos unitarios con proveedores falsos y sin red.
  Patrón a copiar. Cubren bien `portfolio`/`portfolio-review`/`expectations`/
  `openrouter`/CLI/orquestador.

---

## 2. Fases (pasos ordenados)

### Fase 0 — Baseline de regresión (prerequisito, 30 min)

- [x] Ejecutar `pytest -q` y confirmar que la suite actual está verde.
- [x] Anotar el número de tests y el tiempo total (línea base).
- [x] Confirmar que existen tests de regresión para `portfolio` y
  `portfolio-review` (sí: `test_core_orchestrator_review_portfolio.py`,
  `test_portfolio_*.py`). Si falta alguno para una sección crítica del
  reporte, añadir UN test de regresión pequeño (render, sin red).
- Criterio de éxito: suite verde y baseline documentado en `PROGRESS.md`.

> Nota (2026-09-05): el baseline no es 100% verde; hay fallos preexistentes
> ajenos a este plan (ver `PROGRESS.md`): `test_ai_providers_gemini.py` y
> `test_ai_providers_factory.py`. No bloquean las fases que no tocan esos
> archivos.

---

### Fase 1 — Rotación de claves OpenRouter (aislada, bajo riesgo)

- [x] **COMPLETADA (2026-09-05).** `AIProviderError.kind`, rotación en
  `OpenRouterAIProvider` (cuota/rate-limit/transitorio), sección
  `[ai_providers.openrouter]` en `config.example.toml` y 7 tests nuevos
  (`test_ai_providers_openrouter_rotation.py`). Tests de la capa IA: 16/16.

**Objetivo:** usar una lista ordenada de claves; rotar solo ante cuota/rate
limit/agotamiento; reintentos limitados; sin fugas de secretos.

**Archivos/funciones:**
- `investmentops/ai_providers/contracts.py` — `AIProviderError`.
- `investmentops/ai_providers/openrouter_provider.py` — `OpenRouterAIProvider`.
- `investmentops/ai_providers/factory.py` — (sin cambios si se extiende el provider).
- `config.example.toml` — nueva sección `[ai_providers.openrouter]`.

**Cambios:**
1. Añadir a `AIProviderError` un atributo `kind` (str, opcional) con valores
   `"auth"`, `"quota"`, `"rate_limit"`, `"transient"`, `"permanent"`,
   `"unknown"`. No romper capturas existentes (`except AIProviderError`
   sigue funcionando). El mensaje nunca debe contener la clave.
2. En `OpenRouterAIProvider`: mapear errores OpenRouter a `kind`:
   - HTTP 401/403 → `auth` (permanente, NO rotar).
   - HTTP 402 / body con `insufficient_quota`/`insufficient credits` → `quota` (rotar).
   - HTTP 429 / body `rate_limit` → `rate_limit` (rotar).
   - HTTP 5xx / body upstream overloaded → `transient` (reintento; rotar si se agotan reintentos).
   - Error de payload/JSON/formato → `permanent` (NO rotar).
3. Aceptar `api_keys: Sequence[str]` (lista ordenada) además de `api_key`
   (compat). Resolver desde config `[ai_providers.openrouter].api_keys` y
   variables de entorno `OPENROUTER_API_KEY`, `OPENROUTER_API_KEY_1..N`.
   Guardar solo índice/alias en logs; nunca la clave.
4. Rotación: sobre `complete()`, iterar claves en orden; ante
   `quota`/`rate_limit` (y `transient` tras N reintentos) pasar a la
   siguiente clave; reintentos máximos configurables (`max_retries`,
   `max_rotations`). Ante `auth`/`permanent`/`unknown`, fallar directo.
5. Comportamiento con todas las claves agotadas: levantar `AIProviderError`
   con `kind="quota"` y mensaje sin claves.

**Configuración** (`config.example.toml`):
```toml
[ai_providers.openrouter]
api_keys = []          # lista ordenada; vacío = usar OPENROUTER_API_KEY
model = ""
base_url = ""
max_retries = 2
max_rotations = 3
```

**Tests (cortos, sin red, en `investmentops/tests/test_ai_providers_openrouter_rotation.py`):**
- `patch` de `requests.post` que devuelve 429 → se usa la siguiente clave.
- 402/quota → rota; 401/auth → NO rota y falla directo.
- JSON inválido/permanent → no rota.
- Todas las claves fallan → `AIProviderError` sin la clave en el mensaje.
- `str(exc)` no contiene `test-key-2` (redacción de secretos).

**Riesgo:** bajo (aditivo; no toca `portfolio`). **Coste:** solo código +
tests, sin llamadas reales. **Criterio:** tests de rotación verdes y la suite
completa sigue verde.

---

### Fase 2 — Salida JSON estructurada + histórico de ejecuciones

- [x] **COMPLETADA (2026-09-05).** `RunResult`/`run_result_to_dict`/
  `run_result_from_dict` (`core/run_result.py`), `core/run_history.py`
  (guardar/leer índice + `compute_changes` + `build_run_result`), wrapper
  `investigate_and_generate_reports_with_run_result` en el orquestador, flag
  `--json` en `investigate` y `[output].save_json`. Tests: 6 nuevos
  (`test_core_run_result.py`).

**Objetivo:** cada ejecución produce reporte humano + JSON para automatización
y comparación entre ciclos (ejemplo `PLAN_VALOR_REAL.md`).

**Archivos:**
- Nuevo: `investmentops/core/run_result.py` (modelo `RunResult`).
- Nuevo: `investmentops/core/run_history.py` (guardar/leer índice de runs).
- `investmentops/core/orchestrator.py` — envolver los puntos de salida.

**Cambios:**
1. Definir `RunResult` (dataclass): `run_id`, `command`, `status`
   (`completed`/`partial`/`error`), `started_at`, `finished_at`, `items`,
   `changes`, `limitations`, `report_path`, `notification` (`{status}`).
   Serializar con función explícita (no `asdict` ciego; ver criterio ya usado
   en `data_layer/cache.py`).
2. `run_history.py`: guardar `<output>/runs/<run_id>.json` + índice
   `<output>/runs/index.json` (lista de run_id/command/fecha). Leer el run
   anterior del mismo comando para calcular `changes` (diff simple de
   items/tickers y campos clave).
3. Envolver de forma aditiva los retornos de `investigate_and_generate_reports`
   y los screeners (NO `recommend_portfolio` ni `review_portfolio`, que están
   congelados): añadir funciones `..._with_run_result(...)` que devuelven
   `(resultado_existente, RunResult)` **sin cambiar** los retornos actuales
   (compatibilidad total). El JSON se escribe solo si se pide explícitamente
   (flag `--json` o config `[output].save_json = true`), para no encarecer
   corridas manuales.
4. `changes` debe salir del diff contra la ejecución anterior del mismo
   comando (usa `run_history.py`).

**Tests (cortos):** serialización pura de `RunResult`; diff de `changes`
entre dos runs; guardar/leer índice en `tmp_path`; sin red.

**Riesgo:** medio (toca el orquestador, pero de forma aditiva). **Coste:**
bajo. **Criterio:** tests de serialización/diff verdes y regresión de
`portfolio` intacta.

---

### Fase 3 — `expectations` prudente (bull/base/bear + riesgos)

- [x] **COMPLETADA (2026-09-05).** `compute_scenarios`/`_gordon_ev`
  (escenarios alcista/base/bajista con pérdida potencial e incertidumbre),
  payload de IA sin `allowed_actions` (reglas de prudencia), prompt
  reescrito, y salida refraseada a «Candidatas a revisar» sin órdenes de
  compra. Tests: 5 nuevos (`test_expectations_scenarios.py`) + actualizados.

**Objetivo:** dejar de empujar compras optimistas; escenarios alcista/base/
bajista, supuestos, pérdida potencial, incertidumbre, condiciones de
invalidación y separar expectativa de recomendación.

**Archivos:**
- `investmentops/expectations.py` — `build_expectations_ai_payload`,
  `classify_expectations`, `classify_implied_expectations`,
  `_deterministic_reading`, `render_expectations_decision`,
  `summarize_expectations_with_ai`, `format_expectations_candidate`.
- `prompts/expectations.md`.
- `config.example.toml` — sección `[expectations]` (ya existe; añadir
  parámetros de escenario si hacen falta).

**Cambios:**
1. **Determinístico (sin IA):** para cada candidato calcular 3 escenarios de
   crecimiento implícito (base = `g` actual; bajista = `g` vuelve al CAGR
   realizado o inferior; alcista = `g` = tope sostenible), traducirlos a
   rango de precio/EV, y estimar **pérdida potencial** (caída si el mercado
   revaloriza hacia el escenario bajista) y **incertidumbre** (amplitud del
   rango base↔bajista).
2. **Reformular el payload de IA** (`build_expectations_ai_payload`):
   eliminar `allowed_actions: ["COMPRAR", "NO COMPRAR"]`. Enviar los 3
   escenarios con sus supuestos y pedir interpretación, riesgos y "qué
   tendría que ocurrir para invalidar el escenario". Prohibir en el prompt
   presentar el escenario optimista como probable sin evidencia.
3. **Prompts** (`prompts/expectations.md`): reescribir con las reglas de
   prudencia de `PLAN_VALOR_REAL.md` (expectativa ≠ recomendación; escenarios
   con supuestos; pérdida potencial; incertidumbre; invalidación).
4. **Presentación** (`render_expectations_decision`,
   `format_expectations_candidate`): sustituir "Comprar / No comprar" por
   "Candidatos a revisión" con escenarios, riesgo y condiciones de
   invalidación. La decisión final siempre del usuario.

**Tests (cortos):** cálculo determinístico de los 3 escenarios y pérdida
potencial (sin IA); forma del payload de IA (no contiene `COMPRAR` como
acción permitida, sí contiene 3 escenarios); `format_expectations_candidate`
muestra riesgo/invalidación y no una orden de compra.

**Riesgo:** medio (cambia salida de un comando secundario). **Coste:** tokens
de IA solo en corridas reales. **Criterio:** tests verdes y el texto ya no
ordena "comprar".

---

### Fase 4 — Brevo Transactional Email + anti-ruido

- [x] **COMPLETADA (2026-09-05).** `investmentops/signals.py`
  (`SignalDecision`), `investmentops/notifications/__init__.py`
  (`TransactionalEmailSender` + `build_command_email`, sin exponer secretos) y
  `notifications/policy.py` (`NotificationPolicy`: umbral SIGNAL, dedup,
  cooldown por (comando, ticker), tope diario y ventana de silencio).
  Config `[notifications]`/`[notifications.brevo]`. Tests: 10 nuevos
  (`test_notifications.py`). El cableado de llamadas reales se hace en Fase 5
  (monitor).

**Objetivo:** un correo por comando, con dedup, cooldown, ventana de silencio
y umbrales; sin enviar correos por ruido.

**Archivos:**
- Nuevo: `investmentops/notifications/__init__.py` (o `email.py`).
- Nuevo: `investmentops/notifications/policy.py` (umbrales/cooldown/dedup).
- `config.example.toml` — sección `[notifications]`.

**Cambios:**
1. `TransactionalEmailSender` usando la API transaccional de Brevo
   (`POST https://api.brevo.com/v3/smtp/email` con `requests`, SIN dependencia
   nueva). Config desde variables de entorno **y/o** `config.local.toml`:
   `BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, `BREVO_SENDER_NAME`,
   `BREVO_ALERT_RECIPIENT`. Soporte `dry_run` (no envía, solo registra).
   Reintentos limitados, manejo de errores y límites, registro del estado.
2. **Redacción de secretos:** nunca loguear la key; en logs usar alias.
3. `NotificationPolicy` (anti-ruido): decisión `NO_ACTION`/`WATCH`/`SIGNAL`/
   `INSUFFICIENT_DATA` como puerta; umbral de importancia, intervalo mínimo
   entre correos por (comando, ticker), ventana de silencio, agrupar cambios
   pequeños, y registro de por qué se suprimió una señal. Persistir el estado
   de cooldown en disco (archivo pequeño bajo `[notifications].state_path`).
4. Asunto por comando (ej. `InvestmentOps: resultado de portfolio`). Cuerpo
   con: comando, run_id, fecha/hora, estado, tickers, resultados importantes,
   cambios vs ciclo anterior, señales (con evidencia, horizonte, confianza,
   incertidumbre, condiciones de invalidación), datos faltantes, ruta del
   reporte y coste/llamadas si se puede calcular.
5. Integración aditiva: tras los screeners (NO `portfolio` ni
   `portfolio-review`, que están congelados), si `[notifications].enabled` y
   la política lo autoriza, enviar. NO enviar por defecto en corridas
   manuales sin señal fuerte.

**Configuración** (`config.example.toml`):
```toml
[notifications]
enabled = false            # OFF por defecto; activar solo cuando las señales estén afinadas
provider = "brevo"
dry_run = true             # nunca enviar de verdad hasta revisar el contenido
digest = true              # agrupar cambios menores en UN resumen diario, no 1 correo por señal
min_interval_seconds = 21600   # 6h mínimo entre correos del mismo (comando, ticker)
max_emails_per_day = 3         # tope diario global de correos
silence_window = "22:00-08:00" # ventana de silencio (no molestar de noche)
[notifications.brevo]      # credenciales SOLO vía env o config.local.toml
```

**Política conservadora estricta (anti-spam):** el correo es la EXCEPCIÓN,
no la regla. Por defecto NO se envía nada. Solo se envía un correo si se
cumplen TODAS estas condiciones:
1. La señal es `SIGNAL` (nunca `WATCH`/`OBSERVATION`/`INSUFFICIENT_DATA`).
2. Es NUEVA: no repetida (dedup contra el histórico de señales ya enviadas).
3. Está respaldada por MÚLTIPLES factores confirmados (no una métrica
   aislada; ver Fase 7, "barrera anti-basura").
4. No se ha enviado ya dentro del intervalo mínimo (`min_interval_seconds`)
   para ese (comando, ticker), y respeta `max_emails_per_day` y
   `silence_window`.
5. Si `digest=true`, los cambios menores se acumulan en UN resumen diario en
   vez de generar un correo por cada pequeña variación.

Todo lo demás se guarda en el histórico (Fase 2) sin enviar correo, y se
registra la razón por la que se suprimió.

**Tests (cortos):** sender falso (sin red) verifica payload/asunto/estado;
`NotificationPolicy` de dedup/cooldown/ventana con reloj inyectado; supresión
de ruido registrada; redacción de secretos (mensaje sin key). **Criterio:**
tests verdes; ningún correo real enviado en tests.

**Recordatorio de seguridad:** el usuario debe REVOCAR la key de Brevo ya
compartida y generar una nueva antes de habilitar envíos reales.

---

### Fase 5 — Comando `monitor` (vigilancia programada)

- [x] **NÚCLEO COMPLETADO (2026-09-05).** `investmentops/monitor.py`
  (`CommandOutcome` + `run_monitor` con reloj/sleep/runner inyectables),
  integración con Fase 2 (`build_run_result`/`save_run_result`) y Fase 4
  (`NotificationPolicy` + `TransactionalEmailSender`), y config `[monitor]`.
  Tests: 6 nuevos (`test_monitor.py`).
- [x] **INTEGRACIÓN COMPLETADA (2026-09-05).** subcomando CLI `monitor`,
  `default_command_runner` (interpreta specs CLI y delega en `dispatch`) y
  `outcome_from_dispatch` (adaptador de salidas a `CommandOutcome`).

**Objetivo:** ejecutar comandos seleccionados en un horario configurable,
guardar resultados, comparar, detectar cambios, enviar correos y esperar el
intervalo, hasta terminar el horario. Sin daemon complejo.

**Decisión (tras revisar el código):** implementar un comando CLI simple
`monitor` (loop dentro del proceso) que reutiliza las fases 2 y 4. Documentar
en `AUTOMATION.md` la alternativa con Programador de tareas de Windows como
opción equivalente sin daemon.

**Archivos:**
- `investmentops/cli/__init__.py` — nuevo subcomando `monitor`.
- Nuevo: `investmentops/monitor.py` (o `investmentops/core/monitor.py`).
- `config.example.toml` — sección `[monitor]`.

**Cambios:**
1. `monitor.py`: `run_monitor(config)` que itera: ejecutar comandos
   configurados (con sus flags) → guardar `RunResult` (Fase 2) → comparar con
   ciclo anterior → decidir señales (Fase 4) → enviar correos autorizados →
   dormir `interval` → repetir hasta `end`. El `sleep` debe ser inyectable
   para tests (nada de esperas reales en tests).
2. Evitar ejecuciones duplicadas (lock simple o run_id idempotente), respetar
   límites de proveedores, guardar fallos parciales y dejar historial por ciclo.
3. Config `[monitor]`: `start`, `end`, `interval`, `commands` (lista con flags).
4. `portfolio` y `portfolio-review` pueden EJECUTARSE en el ciclo si el
   usuario los incluye en `commands`, pero siempre tal cual, sin modificar su
   código ni su salida (están congelados).

**Tests (cortos):** loop con runners falsos y `sleep` fake (intervalos de 0);
duplicados evitados; historial por ciclo escrito en `tmp_path`; sin red.

**Riesgo:** medio. **Coste:** tiempo de ejecución real lo decide el usuario.
**Criterio:** tests de loop verdes; `monitor` no envía correos en modo
`dry_run`.

---

### Fase 6 — Aislamiento de contexto IA + trazabilidad (verificación, ligera)

**Objetivo:** no mezclar estadísticas de tickers; conservar procedencia en
cada resultado.

**Verificación primero:**
- [x] Confirmar que cada comando crea un proceso/request nuevo y no reutiliza
  memoria conversacional entre tickers (revisar `analysis_engines/prompts.py`
  y cada `*_invoke`). Si no hay memoria, NO crear un gestor de sesiones
  artificial (PLAN_VALOR_REAL lo permite). **Verificado: los agentes son sin
  estado (`load_prompt` lee el archivo en cada invocación; cada agente crea su
  proveedor y llama a `complete` una vez). No hay memoria compartida → no se
  crea gestor de sesiones.**
- [x] Confirmar que todo `AnalysisResult` lleva `provenance`
  (`ai_provider`/`ai_model`) y que los reportes la muestran
  (`investmentops/reports/markdown.py`, `_render_analysis_body`). Ya existe.

**Cambios (solo si se detecta mezcla de contexto):** aislar payload por
ticker en los motores que reutilicen estado; y añadir en `RunResult` los
campos `ticker`, `company`, `query_date`, `sources`, `provider`, `model`,
`data_used`, `limitations`.

**Tests (cortos):** 1 test que verifique que dos llamadas a un motor con
tickers distintos no comparten estado (si aplica). **Criterio:** verificación
documentada en `PROGRESS.md`; cambios solo si hay mezcla real.

---

### Fase 7 — Concisión y rigor en comandos secundarios (opportunity-screener, earnings-screener, momentum-screener, discover)

- [x] **NÚCLEO COMPLETADO (2026-09-05).** `decide_signal` (barrera multifactor:
  >= 3 factores → SIGNAL, 1-2 → WATCH, 0 → NO_ACTION, datos insuficientes →
  INSUFFICIENT_DATA) y `format_signal_summary` en `signals.py`;
  `minimum_favorable_categories` por defecto 2 → 3 en opportunity-screener y
  config. Tests: 4 nuevos (`test_signals_decision.py`). El cableado del resumen
  corto al inicio de cada reporte es refino opcional.

**Objetivo:** primero un resumen corto; señales solo con umbrales fuertes y
configurables; `NO_ACTION`/`WATCH`/`INSUFFICIENT_DATA` sin forzar.

**Comandos "basura" a mejorar y su problema concreto (verificado en código):**
- `opportunity-screener` (`investmentops/opportunity_screener.py`): devuelve
  una lista de setups de corto/mediano plazo; hoy solo distingue `BUY`/`WATCH`
  y puede emitir señales por variaciones pequeñas.
- `earnings-screener` / `momentum-screener` (`investmentops/earnings_screener.py`):
  mezcla momentum, volumen, sentimiento y noticias; ya tiene `WATCH`/`BUY`/
  `SELL` pero sin un resumen inicial estricto ni umbrales configurados finos.
- `discover` (`investmentops/discovery.py`): devuelve score sin un resumen de
  evidencia mínima ni motivo para actuar/no actuar.
- `news-trading` se trata aparte en la **Fase 7B** (frescura + auto-investigate).

**Archivos:**
- Nuevo: `investmentops/signals.py` (enum `SignalDecision` + formateador de
  resumen común).
- `investmentops/opportunity_screener.py`, `investmentops/earnings_screener.py`,
  `investmentops/discovery.py`, `investmentops/expectations.py` (Fase 3 ya
  cubre esta última).

**Cambios:**
1. `SignalDecision`: `NO_ACTION`, `WATCH`, `SIGNAL`, `INSUFFICIENT_DATA`,
   `REVIEW_REQUIRED`. Formateador que imprime **primero** un resumen corto:
   resultado principal, tickers afectados, evidencia mínima, calidad de datos,
   motivo exacto para actuar o no actuar, y enlace al reporte completo.
2. Migrar las salidas de los tres comandos para **empezar** por ese resumen y
   mostrar `NO_ACTION`/`WATCH`/`INSUFFICIENT_DATA` cuando no se alcanza el
   umbral. Umbrales configurables (secciones `[screening]`/
   `[earnings_screener]`/`[opportunity_screener]` en `config.example.toml`).
3. Una señal `SIGNAL` solo con condiciones fuertes y datos recientes y
   suficientes. Prohibido emitir compra/venta por una variación de redondeo,
   una noticia aislada o una métrica aislada.

**Barrera anti-basura (obligatoria antes de cualquier `SIGNAL`):**
4. **Confirmación multifactor:** una `SIGNAL` requiere al menos 3 señales
   independientes alineadas (p. ej. valoración + momentum + catalizador, o
   earnings + sentimiento + volumen), no una sola métrica o noticia.
5. **Umbral mínimo de calidad:** cada candidato debe superar un score
   compuesto configurable y conservador (subir los defaults actuales, p. ej.
   `minimum_favorable_categories`, `minimum_buy_confidence` en
   `[opportunity_screener]`). Si no lo supera, queda en `WATCH`/`NO_ACTION`,
   nunca en `SIGNAL`.
6. **Validación antes de recomendar:** donde exista backtest (como en
   `discover`), la señal debe superar un umbral histórico mínimo;
   si el setup no tiene respaldo histórico, se marca `INSUFFICIENT_DATA` y se
   explica qué falta. La salida muestra SIEMPRE la evidencia y por qué "vale
   la pena", no solo el ticker.

**Tests (cortos):** formateador con cada `SignalDecision`; umbrales (justo
por debajo → `WATCH`, por encima → `SIGNAL`); test de la barrera multifactor
(1-2 factores → `WATCH`, 3+ → `SIGNAL`); sin red. **Criterio:** ningún
comando secundario imprime una compra/venta ante variaciones de redondeo y
ninguna `SIGNAL` sale sin confirmación multifactor + evidencia.

---

### Fase 7B — `news-trading`: frescura real de noticias + encadenar `investigate` automático

- [x] **COMPLETADA (2026-09-05).** `max_news_age_days` (default 3) + filtro
  y orden por recencia en `_fetch_market_news_first`/`compress_news_events`,
  `--days` por defecto 3, `review_tickers` + `--investigate` (auto-investigate)
  y `[news_trading]` en config. Tests: 3 nuevos
  (`test_news_trading_freshness.py`).

**Objetivo:** que el radar solo use noticias recientes (no viejas) y que,
al terminar, ejecute `investigate` automáticamente sobre las empresas
recomendadas, sin que el usuario tenga que hacerlo a mano.

**Problema actual (verificado en `investmentops/news_trading.py`):**
- `screen_news_trading` usa `days=10` por defecto (la CLI también, `--days 10`),
  así que entran noticias de hasta 10 días atrás.
- `_fetch_market_news_first` no descarta por fecha en el fetch; el corte solo
  ocurre en `compress_news_events` (línea `cutoff`), y el orden final prioriza
  `positive_score` sobre `published_at`, así que una noticia antigua positiva
  puede quedar por delante de una reciente.
- La lista "Empresas a revisar" sale solo como texto libre de la IA
  (`summarize_news_for_trading`); no hay lista estructurada de tickers para
  encadenar con `investigate`.
- En el reporte adjunto, FMP devolvió `http_403` (key/permisos) y se usó el
  fallback Alpha Vantage: conviene revisar la key de FMP.

**Archivos:**
- `investmentops/news_trading.py` — `screen_news_trading`,
  `_fetch_market_news_first`, `compress_news_events`, `summarize_news_for_trading`.
- `investmentops/cli/__init__.py` — subparser `news-trading` y rama `dispatch`.
- `investmentops/core/orchestrator.py` — reutilizar `investigate_and_generate_reports`.

**Cambios (frescura):**
1. Añadir config `[news_trading].max_news_age_days` (por defecto **3**) en
   `config.example.toml`; bajar el `--days` por defecto de la CLI de 10 a 3.
2. En `_fetch_market_news_first`: descartar en el propio fetch los items con
   `published_at` anterior al corte, y ordenar por fecha descendente (más
   reciente primero), para que la IA nunca vea noticias viejas.
3. En `compress_news_events`: usar el corte configurable (no hardcode 10) y
   ordenar por `(relevancia, recencia)` en vez de `(positive_score, fecha)`.
4. Si no hay noticias dentro del corte, devolver `INSUFFICIENT_DATA` en vez de
   rellenar con noticias viejas.

**Cambios (auto-investigate):**
5. `screen_news_trading` debe devolver un campo estructurado `review_tickers`
   (lista determinista: los `event_tickers` ya filtrados por precio mínimo, o
   los tickers parseados del "## Empresas a revisar" de la IA, con prefijo del
   determinista como respaldo).
6. Añadir flag `--investigate` (alias `--auto-investigate`) al subcomando
   `news-trading`: tras el screener, llama a
   `investigate_and_generate_reports(ticker, config=..., output_dir=...)`
   para cada ticker de `review_tickers` (con un límite `--investigate-limit`,
   por defecto 5), y añade las rutas de los reportes a la salida.
7. La salida en consola imprime al final "Reportes generados:" con las rutas,
   igual que hace `investigate --format`.

**Tests (cortos):**
- `compress_news_events` con un item viejo y uno reciente: solo sobrevive el
  reciente (con `days` pequeño y `now` inyectado).
- Orden por recencia: una noticia reciente de menor score queda antes que una
  antigua de mayor score.
- `screen_news_trading` devuelve `review_tickers` correcto con un provider de
  noticias falso (sin red).
- CLI `news-trading --investigate`: con `investigate_and_generate_reports`
  mockeado, verificar que se invoca por cada `review_ticker` y que se listan
  las rutas.

**Riesgo:** bajo-medio (aditivo sobre un comando secundario). **Coste:** las
llamadas a `investigate` reales solo las dispara el usuario con el flag.
**Criterio:** el radar no muestra noticias de más de 3 días y, con
`--investigate`, genera los reportes de las empresas recomendadas sin pasos
manuales.

---

### Fase 8 — `investigate` con horizonte 1-2 años (aditivo)

- [x] **COMPLETADA (2026-09-05).** `analysis_engines/scenarios.py`
  (`build_scenarios` determinístico: base/bear/bull a 1 y 2 años),
  `run_scenarios_engine` en el orquestador (integrado en `investigate`), y
  sección `## Escenarios (1-2 años)` en Markdown y HTML (aditiva, sin recortar
  secciones). Tests: 3 de escenarios + 1 de regresión de secciones.

**Objetivo:** profundizar sin recortar secciones. Añadir escenarios 1/2 años,
supuestos, invalidación y separar dato calculado / interpretación IA /
hipótesis / incertidumbre.

**Estado real:** `investigate` YA ejecuta salud financiera, valoración,
tendencia, noticias, trading corto, comparables, value/growth/quality,
estadísticas de precio y resumen ejecutivo (`investmentops/core/orchestrator.py`,
`investigate`). El reporte ya tiene secciones
(`investmentops/reports/markdown.py`, `render_markdown`). **No se elimina
ninguna.**

**Archivos:**
- `investmentops/core/orchestrator.py` — añadir motor de escenarios.
- Nuevo: `investmentops/analysis_engines/scenarios.py` (determinístico).
- `investmentops/reports/markdown.py`/`html.py` — nueva sección.
- `prompts/scenarios.md`.

**Cambios:**
1. Motor determinístico `scenarios.py`: a partir de `FinancialStatementSeries`
   y `MarketData`, proyectar escenarios base/bajista/alcista a 1 y 2 años
   (crecimiento de ingresos/beneficios y múltiplo), con supuestos explícitos
   y rango de incertidumbre. Nada de IA calculando números.
2. Agente opcional `scenarios` (prompt `prompts/scenarios.md`) que interprete
   esos números y liste condiciones que invalidarían cada escenario.
3. `investigate`: invocar el motor en su propio try/except (fallo parcial).
4. `render_markdown`/`render_html`: añadir `## Escenarios (1-2 años)` al final
   (aditivo), con marcado claro de qué es dato calculado, qué es interpretación
   IA, qué es hipótesis y cuál es la incertidumbre.
5. Regresión: test que afirme que las secciones actuales del reporte siguen
   presentes (lista fija de encabezados).

**Tests (cortos):** cálculo de escenarios (sin IA) con serie sintética; forma
del payload; test de regresión de secciones del reporte. **Criterio:** secciones
antiguas intactas + sección nueva presente.

---

## 3. Orden recomendado y dependencias

```
Fase 0 (baseline)
  → Fase 1 (rotación OpenRouter)          [independiente]
  → Fase 2 (JSON/histórico)               [base para 5]
  → Fase 3 (expectations prudente)        [independiente]
  → Fase 4 (Brevo + anti-ruido)           [base para 5]
  → Fase 5 (monitor)                      [depende de 2 y 4]
  → Fase 6 (aislamiento/trazabilidad)     [verificación ligera, en paralelo]
  → Fase 7 (concisión secundarios)        [independiente, tras Fase 3]
  → Fase 7B (news-trading frescura + auto-investigate) [independiente]
  → Fase 8 (investigate 1-2 años)         [aditivo, al final]
```

Fases 1, 3, 6, 7 y 7B no dependen entre sí y pueden ejecutarse en cualquier
orden. Fase 5 requiere 2 y 4. Fase 8 es aditiva y conviene al final para no
interferir con las demás. La Fase 7B es una de las que más valor inmediato
aporta al usuario (arregla `news-trading` y le ahorra el `investigate` manual).

---

## 4. Criterios globales de éxito

- `pytest -q` verde al final de cada fase (baseline de Fase 0 intacto).
- `portfolio` y `portfolio-review` NO se tocan: ni código, ni prompts, ni
  salida. Se conservan exactamente como están hoy.
- `expectations` ya no ordena comprar; muestra escenarios, riesgo, pérdida
  potencial e invalidación.
- `investigate` conserva todas sus secciones y añade horizonte 1-2 años.
- OpenRouter rota claves solo ante cuota/rate-limit, sin fugas de secretos.
- Existe un correo por comando con dedup/cooldown/ventana de silencio.
- `monitor` ejecuta ciclos en horario configurable y guarda historial JSON.
- Ninguna señal de compra/venta sin evidencia, horizonte, confianza,
  incertidumbre y condiciones de invalidación.
- El correo es la EXCEPCIÓN: solo `SIGNAL` nuevas, multifactor y respaldadas;
  el resto va al histórico sin molestar (tope diario y ventana de silencio).
- Las oportunidades recomendadas pasan la barrera anti-basura (confirmación
  multifactor + umbral mínimo + evidencia), no son listas de ruido.
- La medida de éxito es utilidad y confiabilidad de la información, no más
  automatización.

---

## 5. Riesgos y costes transversales

- **Riesgo de regresión:** mitigado con Fase 0 y tests de regresión en cada
  fase que toque el orquestador. `portfolio`/`portfolio-review` quedan fuera
  de todo cambio (congelados).
- **Coste de APIs/tokens:** todos los tests usan clientes falsos; las corridas
  reales solo las lanza el usuario. El `monitor` respeta intervalos y umbrales.
- **Seguridad:** claves solo vía entorno/`config.local.toml` no versionado;
  redacción en logs/excepciones; revocar la key de Brevo comprometida.
- **Alcance:** no se fusiona con FinceptTerminal, no se crea CLI intermedio,
  no se ejecutan órdenes reales.
