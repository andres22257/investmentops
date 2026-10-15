# investmentops/core/orchestrator.py
# investmentops/core/orchestrator.py
"""Orquestador mínimo — disparo de la consulta al proveedor de datos, paso
de esos datos crudos a la capa de normalización, invocación secuencial de
los agentes de análisis, ensamblado del "Resultado de investigación"
final, manejo de fallos parciales sin detener el resto del flujo,
generación de reportes (Markdown/HTML) tras ensamblar ese resultado,
obtención/normalización de la serie histórica de ingresos y beneficios,
registro de la invocación del motor de evolución de ingresos y beneficios,
su inclusión en el "Resultado de investigación" ensamblado (Fase 3),
obtención/normalización de noticias recientes de una empresa, registro
de la invocación del motor de noticias relevantes, y su inclusión en el
"Resultado de investigación" ensamblado (Fase 4).

Cubre trece tareas:

Fase 1, "Orquestador mínimo" (TASKS.md):
- "Implementar la función que recibe un ticker y dispara la consulta al
  proveedor de Fase 1." (`fetch_raw_data`, ya completada, ver PROGRESS.md).
- "Implementar el paso de datos crudos a la capa de normalización."
  (`fetch_and_normalize`, ya completada, ver PROGRESS.md).
- "Implementar la invocación secuencial de los dos agentes de análisis
  (salud financiera, valoración) sobre el modelo normalizado."
  (`run_analysis_engines`, ya completada, ver PROGRESS.md).
- "Implementar el ensamblado de ambos resultados en un 'Resultado de
  investigación' único." (`assemble_research_result`, ya completada, ver
  PROGRESS.md).
- "Implementar el manejo de fallo del proveedor de datos o del proveedor
  de IA sin detener el resto del flujo, dejándolo explícito en el
  resultado." (`investigate`, ya completada, ver PROGRESS.md).

Fase 2, "Orquestador y CLI" (TASKS.md):
- "Extender el orquestador para invocar los generadores de reporte tras
  ensamblar el resultado de investigación." (`generate_reports`,
  `investigate_and_generate_reports`, ya completada, ver PROGRESS.md).
- "Añadir al comando CLI la opción de formato de salida (markdown, html,
  o ambos)." — Esta tarea extiende `generate_reports`/
  `investigate_and_generate_reports` con un parámetro `formats` opcional,
  consumido por `investmentops.cli.dispatch` (ver ese módulo) para
  generar solo el/los formato(s) que el usuario pidió por CLI.

Fase 3, "Orquestador" (TASKS.md):
- "Implementar en el orquestador la función que obtiene y normaliza la
  serie histórica de una empresa para un ticker (encadenando
  `FMPFundamentalsProvider.fetch_historical` con
  `financial_statement_series_from_raw`), como pieza reutilizable
  análoga a `fetch_and_normalize`." (`fetch_raw_historical_data`,
  `fetch_and_normalize_historical`, ya completada, ver PROGRESS.md).
- "Registrar la invocación de `assemble_trend_analysis` en el flujo de
  análisis del orquestador, conforme a la decisión de integración ya
  tomada, sin modificar los motores existentes (salud financiera,
  valoración)." (`run_trend_analysis_engine`,
  `_trend_analysis_result_to_analysis_result`, ya completada, ver
  PROGRESS.md).
- "Incluir el resultado de evolución de ingresos y beneficios en el
  `ResearchResult` ensamblado, incluyendo el manejo de fallos parciales
  (serie histórica no disponible, error de normalización) sin detener
  el resto del flujo, siguiendo el mismo criterio ya usado por
  `investigate` para los demás agentes." (`investigate` ahora también
  invoca `run_trend_analysis_engine`, ya completada, ver PROGRESS.md).

Fase 4, "Orquestador" (TASKS.md):
- "Registrar el nuevo proveedor de noticias sin modificar los
  proveedores existentes." (`fetch_raw_news_data`,
  `fetch_and_normalize_news`, ya completada, ver PROGRESS.md).
- "Registrar el nuevo motor de análisis sin modificar los motores
  existentes." (`run_news_relevance_engine`,
  `_news_relevance_result_to_analysis_result`, ya completada, ver
  PROGRESS.md). Sigue exactamente el mismo patrón ya usado por
  `run_trend_analysis_engine`/`_trend_analysis_result_to_analysis_result`
  (Fase 3): `investmentops.analysis_engines.news_relevance.NewsRelevanceResult`
  tampoco lleva `provenance` (este motor no invoca ningún proveedor de
  IA, ver docstring de `news_relevance.py`), por lo que se envuelve en
  un `AnalysisResult` normal con una `AnalysisProvenance` centinela
  (`ai_provider="none"`, `ai_model="deterministic"`) — mismo criterio ya
  documentado y justificado en `investmentops/core/TREND_INTEGRATION.md`
  para el motor de tendencia, reutilizado aquí sin necesidad de una
  nueva decisión de diseño (el problema y su solución ya son idénticos).
  `run_news_relevance_engine` encadena `fetch_and_normalize_news`
  (Fase 4, ya implementada) → `assemble_news_relevance_analysis`
  (Fase 4, ya implementada) → la conversión centinela.
- "Incluir el nuevo resultado en el 'Resultado de investigación'."
  (esta tarea). `investigate` ahora también invoca
  `run_news_relevance_engine(ticker, config=config,
  provider=news_provider)` en su propio `try`/`except` independiente,
  capturando `DataProviderError`/`NormalizationError` y traduciéndolas a
  `ResearchFailure(stage="data_provider",
  identifier="news_relevance", ...)`, sin detener el resto del flujo.
  A diferencia del motor de tendencia (que reutiliza el mismo `provider`
  de datos fundamentales ya inyectado en `investigate`, verificando
  `hasattr(provider, "fetch_historical")`), el motor de noticias usa un
  proveedor de un tipo distinto (`FMPNewsProvider`, no
  `FMPFundamentalsProvider`), por lo que `investigate` gana un parámetro
  nuevo y separado, `news_provider`, en vez de reutilizar `provider`. Ver
  "Inclusión del motor de noticias relevantes en `investigate`" más
  abajo para el criterio completo.

Las funciones de Fase 1-3 viven en el mismo módulo porque son piezas
consecutivas del mismo pipeline descrito en ARCHITECTURE.md ("Resumen
del flujo de una investigación", pasos 3-8). Las de Fase 4 se suman al
mismo módulo por el mismo motivo.

## Manejo de fallos parciales (`investigate`)

`fetch_and_normalize` y `run_analysis_engines` documentan explícitamente
que **no** capturan las excepciones de sus propias piezas (`DataProviderError`,
`NormalizationError`, `PromptError`, `AgentProviderSelectionError`,
`AIProviderError`): las propagan tal cual, y `run_analysis_engines` en
particular detiene el flujo si el primer agente (salud financiera)
falla, sin llegar a invocar el segundo (valoración). Esa fue una decisión
deliberada de esas tareas, dejando explícitamente esta tarea (la última
de "Orquestador mínimo") como la responsable de envolver el flujo
completo y decidir qué pasa ante cada tipo de fallo sin detener el
resto (ver ARCHITECTURE.md, "Manejo de errores y limitaciones").

`investigate(ticker, ...)` es esa función de flujo completo:

1. **Consulta y normalización** (`fetch_and_normalize`): si falla con
   `DataProviderError` (la fuente de datos no respondió, el ticker no
   existe) o `NormalizationError` (el payload crudo no trae los campos
   imprescindibles), **no tiene sentido invocar ningún agente** — ambos
   agentes de análisis necesitan el modelo normalizado como entrada. En
   este caso se devuelve de inmediato un `ResearchResult` con
   `analysis_results=[]` y un único `ResearchFailure(stage="data_provider",
   identifier=<ticker normalizado>, reason=<mensaje del error>)`.
2. **Agentes de análisis, uno por uno**: si la normalización tuvo éxito,
   se invoca `analyze_financial_health` y, en un `try/except` **separado**,
   `analyze_valuation`. Un fallo de cualquiera de los dos
   (`PromptError`, `AgentProviderSelectionError` o `AIProviderError`) se
   captura y se traduce a `ResearchFailure(stage="analysis_engine",
   identifier=<AGENT_ID del agente que falló>, reason=<mensaje>)`, sin
   impedir que el otro agente se ejecute — a diferencia de
   `run_analysis_engines`, que se detiene ante el primer fallo. Los
   resultados exitosos (puede haber cero, uno o dos) se recolectan en
   orden.
3. **Motor de evolución de ingresos y beneficios** (ver "Inclusión del
   motor de tendencia" más abajo): se intenta a continuación, también en
   su propio `try/except` independiente, sin afectar a los dos agentes
   anteriores ni ser afectado por sus fallos.
4. **Motor de noticias relevantes** (ver "Inclusión del motor de
   noticias relevantes en `investigate`" más abajo): se intenta a
   continuación, también en su propio `try/except` independiente.
5. **Ensamblado final**: se llama a `assemble_research_result(ticker,
   <resultados exitosos>, failures=<fallos capturados>)`, reutilizando
   la función ya existente sin modificarla.

`investigate` no reemplaza a `run_analysis_engines` ni a
`fetch_and_normalize`: ambas se mantienen sin cambios.

## Inclusión del motor de tendencia en `investigate`

Cubre la tarea "Incluir el resultado de evolución de ingresos y
beneficios en el `ResearchResult` ensamblado, incluyendo el manejo de
fallos parciales (serie histórica no disponible, error de
normalización) sin detener el resto del flujo, siguiendo el mismo
criterio ya usado por `investigate` para los demás agentes" (TASKS.md,
Fase 3, "Orquestador").

`investigate` ahora invoca también `run_trend_analysis_engine(ticker,
config=config, provider=provider)` (ya implementada en la tarea
anterior de esta misma sección), en un `try/except` independiente de los
dos ya existentes para salud financiera y valoración, capturando
`DataProviderError`/`NormalizationError` (las mismas excepciones que ya
puede levantar `fetch_and_normalize_historical`, encadenada dentro de
`run_trend_analysis_engine`) y traduciéndolas a
`ResearchFailure(stage="data_provider", identifier="trend_analysis",
reason=<mensaje>)`, sin detener el resto del flujo ya ensamblado.

### Por qué esta invocación es condicional a la capacidad del proveedor

El parámetro `provider` de `investigate` está tipado como `DataProvider`
(`investmentops.data_providers.contracts`), cuyo contrato solo exige un
método `fetch(ticker)`. `run_trend_analysis_engine`, en cambio, necesita
un proveedor que también exponga `fetch_historical(ticker, period=...,
limit=...)` (hoy, únicamente `FMPFundamentalsProvider` lo implementa).
No todo objeto que cumple `DataProvider` cumple también esa capacidad
adicional — de hecho, varios proveedores mínimos de prueba ya existentes
en el proyecto (ver `investmentops/tests/test_core_orchestrator.py`,
`test_cli_dispatch.py`, etc.) solo implementan `fetch`.

Para no romper ese uso ya establecido del contrato `DataProvider` (un
proveedor mínimo con solo `fetch` sigue siendo, por diseño, un
`DataProvider` válido, ver `investmentops/data_providers/contracts.py`),
`investigate` solo intenta el motor de tendencia cuando:

- **`provider is None`**: no se inyectó ningún proveedor, por lo que
  tanto el flujo principal como `run_trend_analysis_engine` construyen,
  cada uno por su cuenta, el mismo proveedor real por defecto
  (`FMPFundamentalsProvider`, que sí implementa `fetch_historical`).
- **`hasattr(provider, "fetch_historical")`**: el proveedor inyectado sí
  expone esa capacidad adicional (ej. `FMPFundamentalsProvider`, o un
  proveedor de prueba que implemente ambos métodos deliberadamente).

Si el proveedor inyectado **no** expone `fetch_historical`, `investigate`
simplemente **no incluye** ningún análisis de tendencia para esa
investigación, sin registrarlo como `ResearchFailure`: es una limitación
de capacidad del proveedor usado (una decisión de quien construye ese
proveedor de prueba/alternativo), no un fallo en tiempo de ejecución de
una consulta real. Esto es distinto de una `DataProviderError` real (ej.
el ticker no tiene datos históricos, o la fuente no respondió), que sí
se captura y se refleja como fallo parcial, tal como exige esta tarea.

## Generación de reportes (`generate_reports` / `investigate_and_generate_reports`)

Conecta el orquestador con los generadores de reporte ya implementados
en Fase 2 (`investmentops.reports`: `render_markdown` /
`save_markdown_report` y `render_html` / `save_html_report`), sin
modificar el contrato ya existente de `investigate(ticker, ...) ->
ResearchResult`: muchas piezas del sistema (CLI, pruebas de Fase 1) ya
dependen de que `investigate` devuelva únicamente un `ResearchResult`,
sin efectos secundarios de E/S. Reescribir esa función para que también
escriba archivos habría sido un cambio de contrato innecesario.

En su lugar, existen dos funciones separadas:

- **`generate_reports(result, ...)`**: recibe un `ResearchResult` ya
  ensamblado (típicamente la salida de `investigate`) y genera + guarda
  los formatos de reporte solicitados, reutilizando sin modificarlas las
  funciones ya existentes de `investmentops.reports`. Devuelve las rutas
  de los archivos escritos, siempre en el orden `[markdown_path,
  html_path]` cuando ambos se solicitan (el orden nunca depende del
  orden en que se pidan los formatos, ver parámetro `formats` abajo).
- **`investigate_and_generate_reports(ticker, ...)`**: función de
  conveniencia que encadena `investigate(ticker, ...)` →
  `generate_reports(result, ...)`, devolviendo la tupla `(result,
  report_paths)`.

### Parámetro `formats`

Ambas funciones aceptan un parámetro opcional `formats: Sequence[str]
| None`, con valores válidos `"markdown"` y `"html"`:

- **`formats=None` (por defecto):** genera **ambos** formatos, en el
  mismo orden `[markdown_path, html_path]` ya usado desde que estas
  funciones existen.
- **`formats=("markdown",)` / `("html",)`:** genera únicamente ese
  formato, devolviendo una lista de un solo elemento.
- **`formats=("html", "markdown")` (o cualquier orden):** el orden de
  salida de `generate_reports` sigue siendo `[markdown_path, html_path]`
  si ambos están presentes en `formats` — el orden de la lista de
  entrada no determina el orden de salida, solo qué formatos se
  incluyen.
- Un valor desconocido en `formats` o una lista vacía levantan
  `ValueError`.

## Obtención y normalización de la serie histórica (`fetch_raw_historical_data` / `fetch_and_normalize_historical`)

Siguen exactamente el mismo patrón de dos capas ya usado por
`fetch_raw_data`/`fetch_and_normalize` (Fase 1), aplicado a la variante
histórica:

- **`fetch_raw_historical_data(ticker, ...)`**: dispara la consulta al
  proveedor de datos fundamentales, pero invocando
  `fetch_historical(ticker, period=..., limit=...)` (ver
  `investmentops.data_providers.fundamentals.FMPFundamentalsProvider.fetch_historical`)
  en vez de `fetch(ticker)`. Por defecto construye un
  `FMPFundamentalsProvider` (mismo proveedor ya elegido para el MVP),
  pero acepta un `provider` inyectado.
- **`fetch_and_normalize_historical(ticker, ...)`**: encadena
  `fetch_raw_historical_data(ticker, ...)` con
  `investmentops.data_layer.normalization.financial_statement_series_from_raw`,
  devolviendo un `FinancialStatementSeries` ya listo para el motor de
  análisis de evolución de ingresos y beneficios
  (`investmentops.analysis_engines.trends.assemble_trend_analysis`).

Ninguna de las dos captura `DataProviderError` ni `NormalizationError`:
las propagan tal cual, mismo criterio que `fetch_raw_data`/
`fetch_and_normalize`.

## Registro de la invocación del motor de evolución de ingresos y beneficios (`run_trend_analysis_engine`)

Cubre la tarea "Registrar la invocación de `assemble_trend_analysis` en
el flujo de análisis del orquestador, conforme a la decisión de
integración ya tomada, sin modificar los motores existentes" (TASKS.md,
Fase 3, "Orquestador"), sobre la decisión ya documentada en
`investmentops/core/TREND_INTEGRATION.md`.

`investmentops.analysis_engines.trends.TrendAnalysisResult` (a
diferencia de `AnalysisResult`, usado por los motores de salud
financiera y valoración) no lleva `provenance`: ese motor no invoca
ningún proveedor de IA, sus hallazgos se generan por plantilla
determinista. `TREND_INTEGRATION.md` decidió, para no tener que
modificar `AnalysisResult`/`ResearchResult` ni los consumidores ya
estables (`render_markdown`, `render_html`, `format_research_result`),
envolver el resultado del motor en un `AnalysisResult` normal con una
`AnalysisProvenance` **centinela** explícita:

- `ai_provider = "none"`
- `ai_model = "deterministic"`
- `generated_at`: el momento en que se ensambló *este* análisis (mismo
  criterio ya usado por los demás agentes).

`_trend_analysis_result_to_analysis_result` implementa esa conversión, y
`run_trend_analysis_engine` es la pieza que "registra la invocación" del
motor dentro del flujo de análisis del orquestador, análoga en espíritu
a `analyze_financial_health`/`analyze_valuation` (calcula → produce
resultado), pero encadenando en su lugar
`fetch_and_normalize_historical` (obtención + normalización de la serie)
→ `assemble_trend_analysis` (cálculo determinístico + síntesis de
tendencia, ya implementado en `investmentops.analysis_engines.trends`)
→ la conversión centinela.

`run_trend_analysis_engine` **no captura** ninguna excepción de las
piezas que invoca (`DataProviderError`, `NormalizationError`): las
propaga tal cual, mismo criterio ya aplicado por
`fetch_and_normalize`/`fetch_and_normalize_historical`. Es `investigate`
(ver "Inclusión del motor de tendencia en `investigate`" arriba) quien
captura esas excepciones para reflejarlas como `ResearchFailure` sin
detener el resto del flujo.

Esta tarea tampoco modifica `run_analysis_engines`, `analyze_financial_health`
ni `analyze_valuation`: ninguno de los motores existentes cambia.

## Obtención y normalización de noticias (`fetch_raw_news_data` / `fetch_and_normalize_news`)

Cubre la tarea "Registrar el nuevo proveedor de noticias sin modificar
los proveedores existentes" (TASKS.md, Fase 4, "Orquestador"). Sigue
exactamente el mismo patrón de dos capas ya usado por
`fetch_raw_data`/`fetch_and_normalize` (Fase 1) y
`fetch_raw_historical_data`/`fetch_and_normalize_historical` (Fase 3):

- **`fetch_raw_news_data(ticker, ...)`**: dispara la consulta al
  proveedor de noticias (ver
  `investmentops.data_providers.news.FMPNewsProvider.fetch`). Por
  defecto construye un `FMPNewsProvider` (el proveedor ya elegido en
  `investmentops/data_providers/NEWS_PROVIDER.md`), pero acepta un
  `provider` inyectado para pruebas.
- **`fetch_and_normalize_news(ticker, ...)`**: encadena
  `fetch_raw_news_data(ticker, ...)` con
  `investmentops.data_layer.normalization.news_from_raw`, devolviendo
  una `list[News]` (lista vacía si la empresa no tiene noticias
  recientes: no es un error, ver `investmentops.data_providers.news`).

Ninguna de las dos captura `DataProviderError` ni `NormalizationError`:
las propagan tal cual, mismo criterio ya aplicado por las funciones
equivalentes de Fase 1 y Fase 3. No se modifica `FMPFundamentalsProvider`
ni ninguna función ya existente de este módulo: es un cambio puramente
aditivo.

## Registro de la invocación del motor de noticias relevantes (`run_news_relevance_engine`)

Cubre la tarea "Registrar el nuevo motor de análisis sin modificar los
motores existentes" (TASKS.md, Fase 4, "Orquestador"). Mismo problema y
misma solución ya resueltos para el motor de tendencias (ver "Registro
de la invocación del motor de evolución de ingresos y beneficios"
arriba y `investmentops/core/TREND_INTEGRATION.md`, cuya justificación
aplica aquí sin cambios): `investmentops.analysis_engines.news_relevance.NewsRelevanceResult`
tampoco lleva `provenance` (este motor no invoca ningún proveedor de
IA), por lo que se envuelve en un `AnalysisResult` normal con la misma
procedencia centinela (`ai_provider="none"`, `ai_model="deterministic"`).

`_news_relevance_result_to_analysis_result` implementa esa conversión
(misma forma que `_trend_analysis_result_to_analysis_result`), y
`run_news_relevance_engine` "registra la invocación" del motor,
encadenando `fetch_and_normalize_news` (obtención + normalización de las
noticias, ya implementada) → `assemble_news_relevance_analysis` (filtrado
por ventana de tiempo + resumen breve + ensamblado, ya implementado en
`investmentops.analysis_engines.news_relevance`) → la conversión
centinela.

`run_news_relevance_engine` **no captura** ninguna excepción de las
piezas que invoca (`DataProviderError`, `NormalizationError`): las
propaga tal cual, mismo criterio ya aplicado por `run_trend_analysis_engine`.
Es `investigate` (ver "Inclusión del motor de noticias relevantes en
`investigate`" más abajo) quien captura esas excepciones para
reflejarlas como `ResearchFailure` sin detener el resto del flujo.

Esta tarea no modifica `run_analysis_engines`, `analyze_financial_health`,
`analyze_valuation` ni `run_trend_analysis_engine`: ningún motor
existente cambia.

## Inclusión del motor de noticias relevantes en `investigate`

Cubre la tarea "Incluir el nuevo resultado en el 'Resultado de
investigación'" (TASKS.md, Fase 4, "Orquestador"), mismo criterio ya
aplicado para el motor de tendencia (ver "Inclusión del motor de
tendencia en `investigate`" arriba): `investigate` invoca también
`run_news_relevance_engine(ticker, config=config,
provider=news_provider)`, en un `try`/`except` independiente de los ya
existentes para salud financiera, valoración y tendencia, capturando
`DataProviderError`/`NormalizationError` (las mismas excepciones que
puede levantar `fetch_and_normalize_news`, encadenada dentro de
`run_news_relevance_engine`) y traduciéndolas a
`ResearchFailure(stage="data_provider", identifier="news_relevance",
reason=<mensaje>)`, sin detener el resto del flujo ya ensamblado.

### Por qué esta invocación usa un parámetro separado (`news_provider`)

A diferencia del motor de tendencia, que reutiliza el mismo `provider`
de datos fundamentales ya recibido por `investigate` (verificando
`hasattr(provider, "fetch_historical")`, ver "Por qué esta invocación es
condicional a la capacidad del proveedor" arriba), el motor de noticias
relevantes necesita un proveedor de un **tipo distinto**:
`FMPNewsProvider` (`investmentops.data_providers.news`), no
`FMPFundamentalsProvider`. No tiene sentido verificar `hasattr(provider,
"fetch")` sobre el `provider` de datos fundamentales para decidir si
también sirve como proveedor de noticias: ambos implementan `fetch`,
pero con formas de payload y proveedores externos completamente
distintos.

Por eso `investigate` gana un parámetro nuevo y opcional,
`news_provider: FMPNewsProvider | None = None`, independiente de
`provider`. La invocación al motor de noticias relevantes es
condicional:

- **`provider is None`**: no se inyectó ningún proveedor de datos
  fundamentales, es decir, todo el flujo usa los proveedores reales por
  defecto. En ese caso también se intenta el motor de noticias,
  dejando que `run_news_relevance_engine` construya su propio
  `FMPNewsProvider` real por defecto (`provider=news_provider=None`).
- **`news_provider is not None`**: se inyectó explícitamente un
  proveedor de noticias (típicamente en pruebas), independientemente de
  si también se inyectó un `provider` de datos fundamentales.

Si ninguna de las dos condiciones se cumple (se inyectó un `provider` de
datos fundamentales de prueba, pero no un `news_provider`), `investigate`
**no intenta** el motor de noticias relevantes, sin registrarlo como
`ResearchFailure`: es, igual que en el caso del motor de tendencia, una
limitación de qué proveedores están disponibles para esa investigación
concreta, no un fallo en tiempo de ejecución de una consulta real. Esto
preserva sin cambios el comportamiento (y las aserciones sobre
`analysis_results`/`failures`) de todas las pruebas de `investigate` ya
existentes que inyectan un `provider` mínimo de datos fundamentales sin
capacidad de noticias.

## Inclusión de las lecturas por estrategia de inversión en `investigate`

Cubre la tarea "Incluir los resultados de cada estrategia en el
'Resultado de investigación' como entradas independientes y
contrastables" (TASKS.md, Fase 6, "Orquestador"). `investigate` invoca
también `run_value_engine`/`run_growth_engine`/`run_quality_engine`
(Fase 6, ya implementados), cada uno en su propio `try/except`
independiente. A diferencia de los motores de tendencia/noticias
relevantes/comparables (que devuelven una `AnalysisProvenance`
centinela), estos tres ya invocan un proveedor de IA real: sus
`AnalysisResult` se agregan tal cual, sin ninguna conversión adicional.

"value"/"quality" solo se intentan cuando `provider is None` (uso real,
sin un `DataProvider` de prueba inyectado), ya que ambos reutilizan
`fetch_and_normalize` sin necesitar ninguna capacidad especial del
proveedor — mismo criterio de "solo en uso real" ya aplicado al motor de
noticias relevantes, para no alterar el comportamiento de las
numerosas pruebas ya existentes que inyectan un `DataProvider` mínimo.
"growth" necesita series históricas (`fetch_historical`), por lo que
sigue la misma condición ya usada por el motor de tendencia
(`provider is None or hasattr(provider, "fetch_historical")`).

Un fallo de cualquiera de las tres estrategias (`DataProviderError`,
`NormalizationError`, `PromptError`, `AgentProviderSelectionError`,
`AIProviderError`) se captura y se traduce a un `ResearchFailure`, con
`stage="data_provider"` para los dos primeros tipos de error y
`stage="analysis_engine"` para el resto, sin detener las demás
estrategias ni el resto del flujo ya ensamblado.

## Selección de proveedor de datos fundamentales (Fase 10)

Cubre la tarea "Modificar `fetch_raw_data` (`investmentops/core/orchestrator.py`)
para que, cuando no se inyecta un `provider` explícito, construya el
proveedor por defecto vía `build_fundamentals_provider(resolve_fundamentals_provider(config),
config=config)` en vez de instanciar `FMPFundamentalsProvider(config=config)`
directamente" (TASKS.md, Fase 10, "Conexión del factory de datos con el
orquestador"), sobre las piezas ya implementadas en
`investmentops.data_providers.selection.resolve_fundamentals_provider` y
`investmentops.data_providers.factory.build_fundamentals_provider`.

`fetch_raw_data` ya no instancia `FMPFundamentalsProvider` directamente
cuando no se inyecta un `provider`: en su lugar, resuelve la
configuración (`config` recibido, o `load_config()` si no se indicó —
mismo momento en que antes se resolvía implícitamente dentro del
constructor de `FMPFundamentalsProvider`), resuelve el nombre del
proveedor con `resolve_fundamentals_provider(cfg)` (por defecto `"fmp"`
si `[data_providers.fundamentals].provider` está vacío/ausente, ver
`PROVIDER_SELECTION.md`), y construye la instancia concreta con
`build_fundamentals_provider(provider_name, config=cfg)`. El
comportamiento por defecto (FMP, sin nada configurado) no cambia: sigue
resolviendo a `FMPFundamentalsProvider`. La firma pública de
`fetch_raw_data` no cambió, y un `provider` inyectado explícitamente
sigue teniendo prioridad absoluta, sin pasar por esta rama nueva —
preservando sin cambios el comportamiento de todas las pruebas
existentes que inyectan un `DataProvider` de prueba.

No se modificó `fetch_raw_historical_data`: ese cambio, con el mismo
criterio, es la tarea siguiente y separada de esta misma sección de
`TASKS.md`.

Fuera de alcance de este módulo (aún):
- Completar `Company.name`/`sector`/`market` con datos reales: no hay
  hoy una fuente de datos que los provea (ver docstring de
  `assemble_research_result`).
- Leer o escribir la caché de datos normalizados
  (investmentops.data_layer.cache): fuera de alcance.
- La presentación del resultado de tendencia o de noticias relevantes
  en los reportes Markdown/HTML: tareas separadas y posteriores (ver
  TASKS.md, Fase 3/Fase 4, "Reportes").
"""
from __future__ import annotations

import json
import logging
import re
import requests
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, Sequence

if TYPE_CHECKING:
    from investmentops.discovery import DiscoveryEntry
else:
    DiscoveryEntry = Any

from investmentops.ai_providers import (
    AgentProviderSelectionError,
    AIProviderError,
    build_ai_provider,
    resolve_agent_provider,
)
from investmentops.analysis_engines.comparables import (
    AGENT_ID as COMPARABLES_AGENT_ID,
    ComparablesAnalysisResult,
    assemble_comparables_analysis,
    calculate_relative_positioning,
)
from investmentops.analysis_engines.contracts import AnalysisProvenance, AnalysisResult
from investmentops.analysis_engines.data_context import build_analysis_context
from investmentops.analysis_engines.financial_health import (
    AGENT_ID as FINANCIAL_HEALTH_AGENT_ID,
    analyze_financial_health,
)
from investmentops.analysis_engines.growth import AGENT_ID as GROWTH_AGENT_ID, analyze_growth
from investmentops.analysis_engines.news_relevance import (
    AGENT_ID as NEWS_RELEVANCE_AGENT_ID,
    DEFAULT_RELEVANCE_WINDOW_DAYS,
    DEFAULT_SUMMARY_MAX_LENGTH,
    NewsRelevanceResult,
    assemble_news_relevance_analysis,
)
from investmentops.analysis_engines.prompts import PromptError, load_prompt
from investmentops.analysis_engines.price_statistics import calculate_price_statistics
from investmentops.analysis_engines.quality import AGENT_ID as QUALITY_AGENT_ID, analyze_quality
from investmentops.analysis_engines.trends import (
    AGENT_ID as TREND_AGENT_ID,
    TrendAnalysisResult,
    assemble_trend_analysis,
)
from investmentops.analysis_engines.scenarios import (
    AGENT_ID as SCENARIOS_AGENT_ID,
    build_scenarios,
)
from investmentops.analysis_engines.valuation import (
    AGENT_ID as VALUATION_AGENT_ID,
    analyze_valuation,
)
from investmentops.analysis_engines.value import AGENT_ID as VALUE_AGENT_ID, analyze_value
from investmentops.config import ConfigError, load_config
from investmentops.core.change_detection import ChangeSummary, detect_changes, mark_changes
from investmentops.core.research_result import ResearchFailure, ResearchResult
from investmentops.core.run_history import build_run_result, save_run_result
from investmentops.core.run_result import RunResult
from investmentops.data_layer.cache import (
    save_financial_statement,
    save_market_data,
    save_news,
)
from investmentops.data_layer.comparables import Comparables
from investmentops.data_layer.domain import Company
from investmentops.data_layer.financial_statement_series import (
    FinancialStatementSeries,
)
from investmentops.data_layer.financial_statements import FinancialStatement
from investmentops.data_layer.market_data import MarketData
from investmentops.data_layer.portfolio import (
    calculate_per_z_score,
    calculate_erp_inverse,
    calculate_ev_ebitda_vs_sector,
    calculate_price_margin_divergence,
    calculate_roic_vs_wacc,
    PortfolioPosition,
    PortfolioProfile,
)
from investmentops.earnings_screener import (
    _calculate_rsi,
    _calculate_ema,
    _calculate_bollinger_bands,
    _interpret_rsi,
    _interpret_ema_signal,
    _interpret_bollinger_position,
    analyze_ticker_earnings_opportunity,
)
from investmentops.data_providers.comparables import FMPComparablesProvider
from investmentops.data_layer.news import News
from investmentops.data_layer.normalization import (
    NormalizationError,
    comparables_from_raw,
    financial_statement_from_raw,
    financial_statement_series_from_raw,
    market_data_from_raw,
    news_from_raw,
)
from investmentops.data_layer.watchlist import list_watchlist
from investmentops.data_providers.comparables import FMPComparablesProvider
from investmentops.data_providers.contracts import (
    DataProvider,
    DataProviderError,
    RawProviderData,
)
from investmentops.data_providers.factory import build_fundamentals_provider
from investmentops.data_providers.fundamentals import FMPFundamentalsProvider
from investmentops.data_providers.news import (
    FMPNewsProvider,
    build_news_provider,
    resolve_news_provider,
)
from investmentops.data_providers.selection import resolve_fundamentals_provider
from investmentops.reports import (
    render_html,
    render_html_comparison,
    render_markdown,
    render_markdown_comparison,
    save_html_report,
    save_markdown_report,
)
from investmentops.screening import passes_min_price
#: Formatos de reporte soportados por `generate_reports`/
#: `investigate_and_generate_reports`, en el orden en que deben aparecer
#: en la lista de rutas devuelta cuando se solicita más de uno. Añadir un
#: formato nuevo (ej. JSON, ver ROADMAP.md) implica sumar una entrada aquí
#: y su correspondiente rama en `generate_reports`, sin modificar el
#: orden ya establecido para markdown/html.
ALL_REPORT_FORMATS: tuple[str, ...] = ("markdown", "html")

#: Procedencia centinela usada para el `AnalysisResult` que envuelve el
#: resultado del motor de evolución de ingresos y beneficios (ver
#: "Registro de la invocación del motor..." en el docstring del módulo, y
#: la decisión completa en `investmentops/core/TREND_INTEGRATION.md`).
#: Etiqueta honestamente que esta interpretación NO fue generada por un
#: modelo de lenguaje, a diferencia de salud financiera/valoración.
TREND_ANALYSIS_AI_PROVIDER = "none"
TREND_ANALYSIS_AI_MODEL = "deterministic"

#: Procedencia centinela usada para el `AnalysisResult` que envuelve el
#: resultado del motor de noticias relevantes (ver "Registro de la
#: invocación del motor de noticias relevantes" en el docstring del
#: módulo). Mismos valores y misma justificación que
#: `TREND_ANALYSIS_AI_PROVIDER`/`TREND_ANALYSIS_AI_MODEL`: este motor
#: tampoco invoca ningún proveedor de IA.
NEWS_RELEVANCE_AI_PROVIDER = "none"
NEWS_RELEVANCE_AI_MODEL = "deterministic"
SHORT_TERM_TRADING_AGENT_ID = "short_term_trading"


#: Procedencia centinela usada para el `AnalysisResult` que envuelve el
#: resultado del motor de posicionamiento relativo (Fase 5). Mismos
#: valores y misma justificación que `TREND_ANALYSIS_AI_PROVIDER`/
#: `NEWS_RELEVANCE_AI_PROVIDER`: este motor tampoco invoca ningún
#: proveedor de IA (ver `investmentops.analysis_engines.comparables`,
#: "Por qué no se usa AnalysisResult/AnalysisProvenance").
COMPARABLES_AI_PROVIDER = "none"
COMPARABLES_AI_MODEL = "deterministic"
RESEARCH_SUMMARY_AGENT_ID = "research_summary"
SCENARIOS_AI_PROVIDER = "none"
SCENARIOS_AI_MODEL = "deterministic"


def _has_usable_fundamentals_payload(raw_data: RawProviderData) -> bool:
    """Comprueba que el payload tiene las tres secciones del corte actual."""
    payload = getattr(raw_data, "payload", None)
    if not isinstance(payload, dict):
        return False
    return all(payload.get(section) for section in ("income_statement", "balance_sheet_statement", "quote"))

def fetch_raw_data(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> RawProviderData:
    """Consulta al proveedor de datos fundamentales de Fase 1 para `ticker`.

    Cuando no se inyecta un `provider` explícito, el proveedor por
    defecto ya no se instancia directamente
    (`FMPFundamentalsProvider(config=config)`): se resuelve vía el
    mecanismo de selección/factory de la Fase 10
    (`investmentops.data_providers.selection.resolve_fundamentals_provider`
    + `investmentops.data_providers.factory.build_fundamentals_provider`),
    de forma que el proveedor de datos fundamentales activo pueda
    configurarse desde `config.local.toml`
    (`[data_providers.fundamentals].provider`) sin modificar este
    módulo. El comportamiento por defecto no cambia: si esa clave está
    vacía o ausente, se sigue resolviendo a FMP (ver
    `investmentops/data_providers/PROVIDER_SELECTION.md`).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``). Se pasa
        tal cual al proveedor, que es quien valida/normaliza su formato
        (ver `FMPFundamentalsProvider.fetch`).
    config:
        Configuración ya cargada (como la que devuelve
        `investmentops.config.load_config`), usada para resolver y
        construir el proveedor por defecto si no se indica `provider`
        explícitamente. Si no se indica ningún `config` y tampoco se
        inyecta `provider`, se llama a `load_config()` para leer
        `config.local.toml` (mismo momento en que antes se resolvía,
        implícitamente, dentro del constructor de
        `FMPFundamentalsProvider`). Se ignora por completo si `provider`
        ya se indica.
    provider:
        Proveedor de datos ya construido a usar en vez del proveedor por
        defecto. Cumple el contrato `DataProvider`
        (investmentops.data_providers.contracts). Si no se indica, se
        resuelve el nombre del proveedor configurado (por defecto,
        ``"fmp"``) y se construye la instancia concreta correspondiente.

    Returns
    -------
    RawProviderData
        Los datos crudos obtenidos, junto con sus metadatos de
        procedencia (ver `investmentops.data_providers.contracts`).

    Raises
    ------
    DataProviderError
        Si el proveedor no responde, el ticker no existe, o la respuesta
        no se puede interpretar (ver `DataProvider.fetch`), o si el
        proveedor configurado no tiene una integración concreta
        implementada (ver `build_fundamentals_provider`). Esta función
        no captura ni traduce esa excepción; ver `investigate` para el
        manejo de fallos sin detener el resto del flujo.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    if provider is not None:
        data_provider = provider
        try:
            return data_provider.fetch(ticker)
        except DataProviderError:
            raise
        except Exception as exc:
            raise DataProviderError(str(exc)) from exc
    else:
        cfg = config if config is not None else load_config()
        configured_provider = resolve_fundamentals_provider(cfg)
        provider_order = ["fmp", "yfinance", "alpha_vantage"]
        if configured_provider not in provider_order:
            provider_order.append(configured_provider)
        provider_errors: list[str] = []

        for provider_name in provider_order:
            try:
                if provider_name == "alpha_vantage":
                    from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider

                    data_provider: Any = AlphaVantageEarningsProvider(config=cfg)
                else:
                    data_provider = build_fundamentals_provider(provider_name, config=cfg)
                raw_data = data_provider.fetch(ticker)
                if _has_usable_fundamentals_payload(raw_data):
                    return raw_data
                provider_errors.append(f"{provider_name}: payload fundamental incompleto")
            except Exception as exc:
                provider_errors.append(f"{provider_name}: {exc}")

        raise DataProviderError(
            f"No se obtuvieron datos fundamentales completos para {ticker}. "
            f"Intentos: {'; '.join(provider_errors)}"
        )


@dataclass(frozen=True)
class NormalizedCompanyData:
    """Datos normalizados de una empresa, listos para los agentes de análisis.

    Attributes
    ----------
    financial_statement:
        Estados financieros normalizados de la empresa (ver
        `investmentops.data_layer.FinancialStatement`).
    market_data:
        Datos de mercado normalizados de la misma empresa (ver
        `investmentops.data_layer.MarketData`).
    """

    financial_statement: FinancialStatement | None
    market_data: MarketData | None


def fetch_and_normalize_partial(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> tuple[NormalizedCompanyData, list[tuple[str, str]]]:
    """Consulta al proveedor y normaliza cada sección por separado.

    A diferencia de `fetch_and_normalize`, esta variante es tolerante a
    payloads parciales: intenta convertir cada sección (`financial_statement`
    y `market_data`) de forma independiente y devuelve lo que sí se pudo
    normalizar, junto con la lista de fallos de normalización por sección.
    Lo usa `investigate` para continuar con las secciones disponibles
    cuando el proveedor de datos entrega un payload incompleto.
    """
    raw = fetch_raw_data(ticker, config=config, provider=provider)
    financial_statement = None
    market_data = None
    failures: list[tuple[str, str]] = []

    try:
        financial_statement = financial_statement_from_raw(raw)
    except NormalizationError as exc:
        failures.append(("financial_statement", str(exc)))

    try:
        market_data = market_data_from_raw(raw)
    except NormalizationError as exc:
        failures.append(("market_data", str(exc)))

    return (
        NormalizedCompanyData(
            financial_statement=financial_statement,
            market_data=market_data,
        ),
        failures,
    )


def fetch_and_normalize(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> NormalizedCompanyData:
    """Consulta al proveedor de datos y normaliza el resultado para `ticker`.

    Encadena `fetch_raw_data(ticker, ...)` con
    `investmentops.data_layer.normalization.financial_statement_from_raw`
    y `...market_data_from_raw`.

    Raises
    ------
    DataProviderError
        Ver `fetch_raw_data`.
    NormalizationError
        Si los datos crudos obtenidos no traen los campos imprescindibles
        para construir `FinancialStatement` o `MarketData`. Esta función
        no captura ni traduce esa excepción; ver `investigate` para el
        manejo de fallos sin detener el resto del flujo.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    raw = fetch_raw_data(ticker, config=config, provider=provider)

    financial_statement = financial_statement_from_raw(raw)
    market_data = market_data_from_raw(raw)

    return NormalizedCompanyData(
        financial_statement=financial_statement,
        market_data=market_data,
    )

def fetch_raw_historical_data(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPFundamentalsProvider | None = None,
    period: str = "annual",
    limit: int = 5,
) -> RawProviderData:
    """Consulta al proveedor de datos fundamentales la serie histórica de `ticker`.

    Equivalente histórico de `fetch_raw_data`: en vez de invocar
    `DataProvider.fetch(ticker)` (un único corte, el más reciente),
    invoca `fetch_historical(ticker, period=..., limit=...)` (ver
    `investmentops.data_providers.fundamentals.FMPFundamentalsProvider.fetch_historical`),
    que conserva varios periodos históricos.

    Cuando no se inyecta un `provider` explícito, el proveedor por
    defecto ya no se instancia directamente
    (`FMPFundamentalsProvider(config=config)`): se resuelve vía el mismo
    mecanismo de selección/factory de la Fase 10 ya usado por
    `fetch_raw_data`
    (`investmentops.data_providers.selection.resolve_fundamentals_provider`
    + `investmentops.data_providers.factory.build_fundamentals_provider`),
    de forma que el proveedor de datos fundamentales activo pueda
    configurarse desde `config.local.toml`
    (`[data_providers.fundamentals].provider`) sin modificar este
    módulo. El comportamiento por defecto no cambia: si esa clave está
    vacía o ausente, se sigue resolviendo a FMP (ver
    `investmentops/data_providers/PROVIDER_SELECTION.md`).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``). Se pasa
        tal cual al proveedor, que es quien valida/normaliza su formato.
    config:
        Configuración ya cargada (como la que devuelve
        `investmentops.config.load_config`), usada para resolver y
        construir el proveedor por defecto si no se indica `provider`
        explícitamente. Útil para pruebas, para no depender de un
        `config.local.toml` real en disco. Se ignora si `provider` ya se
        indica.
    provider:
        Proveedor de datos ya construido a usar en vez del proveedor por
        defecto. Se requiere un objeto con un método `fetch_historical(
        ticker, period=..., limit=...)` — hoy solo `FMPFundamentalsProvider`
        lo implementa. Si no se indica, se resuelve el nombre del
        proveedor configurado (por defecto, ``"fmp"``) y se construye la
        instancia concreta correspondiente.
    period:
        Granularidad de los periodos a solicitar (``"annual"`` o
        ``"quarter"``), propagada tal cual a `fetch_historical`. Por
        defecto, ``"annual"``.
    limit:
        Número máximo de periodos históricos a solicitar, propagado tal
        cual a `fetch_historical`. Por defecto, ``5``.

    Returns
    -------
    RawProviderData
        Los datos crudos históricos obtenidos (varios periodos en
        `payload["income_statement"]`/`payload["balance_sheet_statement"]`,
        cada punto ya con su propia procedencia), junto con los
        metadatos de procedencia de la consulta completa.

    Raises
    ------
    DataProviderError
        Si el proveedor no responde, el ticker no existe, `period`/
        `limit` son inválidos, o la respuesta no se puede interpretar
        (ver `FMPFundamentalsProvider.fetch_historical`), o si el
        proveedor configurado no tiene una integración concreta
        implementada (ver `build_fundamentals_provider`). Esta función no
        captura ni traduce esa excepción.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    if not ticker or not ticker.strip():
        raise DataProviderError("El ticker no puede estar vacío.")

    if provider is not None:
        return provider.fetch_historical(ticker, period=period, limit=limit)  # type: ignore[attr-defined]

    cfg = config if config is not None else load_config()
    configured_provider = resolve_fundamentals_provider(cfg)
    provider_order = ["fmp", "yfinance"]
    if configured_provider not in provider_order:
        provider_order.append(configured_provider)
    errors: list[str] = []
    for provider_name in provider_order:
        try:
            data_provider = build_fundamentals_provider(provider_name, config=cfg)
            return data_provider.fetch_historical(ticker, period=period, limit=limit)  # type: ignore[attr-defined]
        except Exception as exc:
            errors.append(f"{provider_name}: {exc}")
    raise DataProviderError(
        f"No se obtuvieron datos históricos completos para {ticker}. "
        f"Intentos: {'; '.join(errors)}"
    )

def fetch_and_normalize_historical(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPFundamentalsProvider | None = None,
    period: str = "annual",
    limit: int = 5,
) -> FinancialStatementSeries:
    """Consulta al proveedor de datos y normaliza la serie histórica de `ticker`.

    Equivalente histórico de `fetch_and_normalize`: encadena
    `fetch_raw_historical_data(ticker, ...)` con
    `investmentops.data_layer.normalization.financial_statement_series_from_raw`,
    devolviendo un `FinancialStatementSeries` (ver
    `investmentops.data_layer.FinancialStatementSeries`) listo para el
    motor de análisis de evolución de ingresos y beneficios
    (`investmentops.analysis_engines.trends.assemble_trend_analysis`).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_raw_historical_data`.
        Útil para pruebas, para no depender de un `config.local.toml`
        real en disco.
    provider:
        Proveedor de datos ya construido, propagado a
        `fetch_raw_historical_data`. Pensado sobre todo para pruebas.
    period:
        Granularidad de los periodos a solicitar, propagada tal cual a
        `fetch_raw_historical_data`.
    limit:
        Número máximo de periodos históricos a solicitar, propagado tal
        cual a `fetch_raw_historical_data`.

    Returns
    -------
    FinancialStatementSeries
        La serie normalizada de estados financieros, ordenada del
        periodo más reciente al más antiguo (mismo orden que ya entrega
        FMP y que ya asume `FinancialStatementSeries`).

    Raises
    ------
    DataProviderError
        Ver `fetch_raw_historical_data`.
    NormalizationError
        Si los datos crudos obtenidos no traen los campos imprescindibles
        para construir cada `FinancialStatement` de la serie (ver
        `financial_statement_series_from_raw`). Esta función no captura
        ni traduce esa excepción: el manejo de fallos parciales sin
        detener el resto del flujo es responsabilidad de `investigate`
        (ver docstring del módulo).
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    raw = fetch_raw_historical_data(
        ticker, config=config, provider=provider, period=period, limit=limit
    )
    return financial_statement_series_from_raw(raw)


def fetch_raw_news_data(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> RawProviderData:
    """Consulta al proveedor de noticias (Fase 4) para `ticker`.

    Análoga a `fetch_raw_data` (Fase 1) y `fetch_raw_historical_data`
    (Fase 3), aplicada al proveedor de noticias registrado en esta tarea
    (TASKS.md, Fase 4, "Orquestador" > "Registrar el nuevo proveedor de
    noticias sin modificar los proveedores existentes"): el orquestador
    aprende a invocar `FMPNewsProvider.fetch(ticker)` sin tocar
    `FMPFundamentalsProvider` ni ninguna de las funciones ya existentes
    de este módulo, un cambio puramente aditivo (ver ARCHITECTURE.md,
    "Extensibilidad sin reescritura").

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``). Se pasa
        tal cual al proveedor, que es quien valida/normaliza su formato
        (ver `FMPNewsProvider.fetch`).
    config:
        Configuración ya cargada, usada para construir el proveedor por
        defecto si no se indica `provider` explícitamente. Útil para
        pruebas, para no depender de un `config.local.toml` real en
        disco. Se ignora si `provider` ya se indica.
    provider:
        Proveedor de noticias ya construido a usar en vez del proveedor
        por defecto. Si no se indica, se construye el proveedor configurado
        en `[data_providers.news]` (por defecto, `FinnhubNewsProvider`).

    Returns
    -------
    RawProviderData
        Los datos crudos de noticias obtenidos (lista de noticias, cada
        una ya con su propia procedencia), junto con los metadatos de
        procedencia de la consulta completa.

    Raises
    ------
    DataProviderError
        Si el proveedor no responde, el ticker está vacío, o la
        respuesta no tiene la forma esperada (ver `FMPNewsProvider.fetch`).
        Esta función no captura ni traduce esa excepción.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    news_provider = (
        provider
        if provider is not None
        else build_news_provider(resolve_news_provider(config), config=config)
    )
    return news_provider.fetch(ticker)


def fetch_and_normalize_news(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> list[News]:
    """Consulta al proveedor de noticias y normaliza el resultado para `ticker`.

    Encadena `fetch_raw_news_data(ticker, ...)` con
    `investmentops.data_layer.normalization.news_from_raw`, mismo patrón
    de dos capas ya usado por `fetch_and_normalize`/
    `fetch_and_normalize_historical`.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar.
    config:
        Configuración ya cargada, propagada a `fetch_raw_news_data`.
        Útil para pruebas, para no depender de un `config.local.toml`
        real en disco.
    provider:
        Proveedor de noticias ya construido, propagado a
        `fetch_raw_news_data`. Pensado sobre todo para pruebas.

    Returns
    -------
    list[News]
        Las noticias normalizadas de la empresa, en el mismo orden en
        que las entrega el proveedor. Lista vacía si la empresa no tiene
        noticias recientes (no es un error, ver
        `investmentops.data_providers.news`).

    Raises
    ------
    DataProviderError
        Ver `fetch_raw_news_data`.
    NormalizationError
        Si alguna noticia cruda no trae los campos imprescindibles o su
        fecha de publicación no es interpretable (ver
        `investmentops.data_layer.normalization.news_from_raw`). Esta
        función no captura ni traduce esa excepción: el manejo de
        fallos parciales sin detener el resto del flujo es
        responsabilidad de `investigate` (ver docstring del módulo).
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    # If a concrete provider was passed, use it directly.
    if provider is not None:
        raw = fetch_raw_news_data(ticker, config=config, provider=provider)
        return news_from_raw(raw)

    # No explicit provider: query every available source. A failure in one
    # source must not prevent event-driven scanning from using the others.
    primary_name = resolve_news_provider(config)
    news_items: list[News] = []
    try:
        raw = fetch_raw_news_data(ticker, config=config, provider=None)
        news_items.extend(news_from_raw(raw))
    except Exception:
        pass

    # Complementary sources increase recall and corroboration.
    for fallback_name in ("fmp", "finnhub"):
        if fallback_name == primary_name:
            continue
        try:
            fallback_provider = build_news_provider(fallback_name, config=config)
            raw_fb = fetch_raw_news_data(ticker, config=config, provider=fallback_provider)
            news_fb = news_from_raw(raw_fb)
            if news_fb:
                news_items.extend(news_fb)
        except Exception:
            continue
    
    # Alpha Vantage provides a separate news/sentiment feed when configured.
    try:
        news_items.extend(_fetch_alpha_vantage_news(ticker, config=config))
    except Exception:
        pass

    if primary_name != "yfinance":
        try:
            yfinance_provider = build_news_provider("yfinance", config=config)
            raw_yf = fetch_raw_news_data(
                ticker, config=config, provider=yfinance_provider
            )
            news_items.extend(news_from_raw(raw_yf))
        except Exception:
            pass
    
    # Deduplicate by URL and sort by date
    seen_urls = set()
    unique_news = []
    seen_keys: set[str] = set()
    for news in news_items:
        key = news.url.strip() if news.url else f"{news.title}|{news.published_at.isoformat()}"
        if key not in seen_keys:
            seen_keys.add(key)
            unique_news.append(news)
    
    # Sort by date (most recent first)
    unique_news.sort(
        key=lambda n: (
            n.published_at.replace(tzinfo=timezone.utc)
            if n.published_at.tzinfo is None
            else n.published_at.astimezone(timezone.utc)
        ),
        reverse=True,
    )
    
    return unique_news[:20]  # Return max 20 news combined from all sources


def _fetch_alpha_vantage_news(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    limit: int = 20,
) -> list[News]:
    """Obtiene noticias de Alpha Vantage como fuente complementaria."""
    cfg = config if config is not None else load_config()
    api_key = cfg.get("data_providers", {}).get("alpha_vantage", {}).get("api_key", "")
    if not api_key:
        return []

    response = requests.get(
        "https://www.alphavantage.co/query",
        params={
            "function": "NEWS_SENTIMENT",
            "tickers": ticker.upper(),
            "limit": limit,
            "apikey": api_key,
        },
        timeout=10,
    )
    if response.status_code != 200:
        return []
    payload = response.json()
    feed = payload.get("feed", []) if isinstance(payload, dict) else []
    if not isinstance(feed, list):
        return []

    items: list[News] = []
    for item in feed:
        if not isinstance(item, dict):
            continue
        published = item.get("time_published")
        try:
            published_at = datetime.strptime(str(published), "%Y%m%dT%H%M%S").replace(
                tzinfo=timezone.utc
            )
        except (TypeError, ValueError):
            continue
        items.append(
            News(
                title=str(item.get("title") or "Sin título"),
                summary=str(item.get("summary") or ""),
                source="alpha_vantage",
                published_at=published_at,
                url=str(item.get("url") or ""),
            )
        )
    return items


def _fetch_yfinance_news(ticker: str) -> list[News]:
    """Obtiene noticias de yfinance para un ticker."""
    from investmentops.data_layer.news import News
    from datetime import datetime
    
    try:
        import yfinance as yf
    except Exception:
        return []
    
    try:
        ticker_obj = yf.Ticker(ticker)
        news_data = ticker_obj.news
        
        if not news_data:
            return []
        
        news_list = []
        for news_item in news_data:
            try:
                # yfinance devuelve un dict con campos: title, link, providerPublishTime, etc.
                title = news_item.get("title", "Sin título")
                link = news_item.get("link", "")
                provider_publish_time = news_item.get("providerPublishTime")
                
                if provider_publish_time:
                    # Convertir timestamp Unix a datetime
                    published_at = datetime.fromtimestamp(provider_publish_time, timezone.utc)
                else:
                    continue
                
                # Extraer source si está disponible
                source = news_item.get("publisher", "yfinance") or "yfinance"
                
                news = News(
                    title=title,
                    summary=news_item.get("summary", "") or "",
                    source=source,
                    published_at=published_at,
                    url=link,
                )
                news_list.append(news)
            except Exception:
                continue
        
        return news_list
    except Exception:
        return []


def _fetch_sector_news(ticker: str, max_news: int = 5) -> list[dict[str, Any]]:
    """Obtiene noticias del sector de un ticker usando Google News RSS.
    
    Parameters
    ----------
    ticker:
        Ticker de la empresa para obtener su sector.
    max_news:
        Máximo número de noticias del sector a retornar.
        
    Returns
    -------
    list[dict[str, Any]]
        Lista de noticias del sector con title, link, published_date, source.
    """
    import yfinance as yf
    import requests
    from datetime import datetime
    import xml.etree.ElementTree as ET
    from html.parser import HTMLParser
    
    try:
        # Obtener sector e industria del ticker
        ticker_obj = yf.Ticker(ticker)
        info = ticker_obj.info
        sector = info.get("sector", "")
        industry = info.get("industry", "")
        
        if not sector and not industry:
            return []
        
        # Construir keywords de búsqueda
        # Ej: "Basic Materials gold mining stocks"
        keywords = []
        if sector:
            keywords.append(sector)
        if industry:
            keywords.append(industry)
        keywords.append("stocks")
        
        search_query = " ".join(keywords).replace(" ", "+")
        
        # Usar Google News RSS
        url = f"https://news.google.com/rss/search?q={search_query}&hl=en-US&gl=US&ceid=US:en"
        
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        
        # Parsear RSS feed manualmente
        root = ET.fromstring(response.content)
        
        # Google News RSS namespace
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        
        sector_news = []
        for item in root.findall(".//item")[:max_news]:
            try:
                title_elem = item.find("title")
                title = title_elem.text if title_elem is not None else "Sin título"
                
                link_elem = item.find("link")
                link = link_elem.text if link_elem is not None else ""
                
                pub_date_elem = item.find("pubDate")
                published_date = None
                if pub_date_elem is not None and pub_date_elem.text:
                    try:
                        # Parsear RFC 2822 date
                        from email.utils import parsedate_to_datetime
                        published_date = parsedate_to_datetime(pub_date_elem.text)
                    except Exception:
                        published_date = datetime.now()
                else:
                    published_date = datetime.now()
                
                source_elem = item.find("source")
                source = source_elem.text if source_elem is not None else "Google News"
                
                description_elem = item.find("description")
                summary = ""
                if description_elem is not None and description_elem.text:
                    # Remover tags HTML del summary
                    class HTMLStripper(HTMLParser):
                        def __init__(self):
                            super().__init__()
                            self.reset()
                            self.strict = False
                            self.convert_charrefs = True
                            self.text = []
                        def handle_data(self, d):
                            self.text.append(d)
                        def get_data(self):
                            return ''.join(self.text)
                    
                    stripper = HTMLStripper()
                    stripper.feed(description_elem.text)
                    summary = stripper.get_data()[:200]
                
                sector_news.append({
                    "title": title,
                    "link": link,
                    "published_date": published_date,
                    "source": source,
                    "summary": summary,
                })
            except Exception:
                continue
        
        return sector_news
    except Exception:
        return []


# Losses at or beyond this threshold require thesis review, not an automatic sale.
PORTFOLIO_REVIEW_LOSS_THRESHOLD_PCT = -10.0


def _fetch_analyst_ratings(ticker: str, *, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Obtiene ratings de analistas de FMP, yfinance o Alpha Vantage (en orden de prioridad).
    
    Orden de prioridad:
    1. FMP (proveedor principal cuando hay API key)
    2. yfinance (primer fallback, datos muy completos)
    3. Alpha Vantage (último fallback, cuando FMP/yfinance no tienen datos)
    
    Parameters
    ----------
    ticker:
        Ticker de la empresa.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    dict[str, Any]
        Diccionario con rating, ratingDetails, targetPrice, etc.
    """
    from investmentops.config import load_config
    
    try:
        cfg = config if config is not None else load_config()
        
        # 1. FMP primero (proveedor principal)
        fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        if fmp_api_key:
            try:
                # Usar el nuevo endpoint /stable/grades-consensus (el antiguo /analyst-ratings ya no está soportado)
                url = f"https://financialmodelingprep.com/stable/grades-consensus?symbol={ticker}&apikey={fmp_api_key}"
                
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, list) and len(data) > 0:
                        consensus = data[0]
                        # Mapear datos del nuevo endpoint al formato esperado
                        strong_buy = consensus.get("strongBuy", 0)
                        buy = consensus.get("buy", 0)
                        hold = consensus.get("hold", 0)
                        sell = consensus.get("sell", 0)
                        strong_sell = consensus.get("strongSell", 0)
                        
                        total = strong_buy + buy + hold + sell + strong_sell
                        if total > 0:
                            # Determinar rating basado en consenso
                            buy_weight = strong_buy + buy
                            sell_weight = sell + strong_sell
                            
                            if buy_weight >= total * 0.6:
                                rating = "Buy"
                            elif sell_weight >= total * 0.6:
                                rating = "Sell"
                            else:
                                rating = "Hold"
                        else:
                            rating = "Hold"
                        
                        return {
                            "source": "fmp",
                            "rating": rating,
                            "ratingRecommended": consensus.get("consensus", rating),
                            "ratingDetails": {
                                "strongBuy": strong_buy,
                                "buy": buy,
                                "hold": hold,
                                "sell": sell,
                                "strongSell": strong_sell,
                            },
                            "targetPrice": None,  # El nuevo endpoint no tiene target price
                            "targetPriceUp": None,
                            "targetPriceDown": None,
                            "numberOfAnalysts": total,
                        }
            except Exception:
                pass  # Fallback a yfinance
        
        # 2. yfinance como fallback (tiene target prices completos)
        try:
            import yfinance as yf
            ticker_obj = yf.Ticker(ticker)
            info = ticker_obj.info
            
            if info and 'recommendationKey' in info:
                # Mapear datos de yfinance al formato esperado
                def to_float(val):
                    if val is None:
                        return None
                    try:
                        return float(val)
                    except (ValueError, TypeError):
                        return None
                
                recommendation_key = info.get("recommendationKey", "").lower()
                # Mapear recommendationKey a rating estándar
                rating_map = {
                    "strong buy": "Strong Buy",
                    "buy": "Buy",
                    "hold": "Hold",
                    "sell": "Sell",
                    "strong sell": "Strong Sell",
                }
                rating = rating_map.get(recommendation_key, "Hold")
                
                # Crear ratingDetails basado en recommendationMean.
                # Escala yfinance: 1 = Strong Buy, 5 = Strong Sell.
                recommendation_mean = to_float(info.get("recommendationMean"))
                if recommendation_mean is not None:
                    if recommendation_mean <= 1.5:
                        rating_details = {"strongBuy": 5, "buy": 0, "hold": 0, "sell": 0, "strongSell": 0}
                    elif recommendation_mean <= 2.5:
                        rating_details = {"strongBuy": 0, "buy": 5, "hold": 0, "sell": 0, "strongSell": 0}
                    elif recommendation_mean <= 3.5:
                        rating_details = {"strongBuy": 0, "buy": 0, "hold": 5, "sell": 0, "strongSell": 0}
                    elif recommendation_mean <= 4.5:
                        rating_details = {"strongBuy": 0, "buy": 0, "hold": 0, "sell": 5, "strongSell": 0}
                    else:
                        rating_details = {"strongBuy": 0, "buy": 0, "hold": 0, "sell": 0, "strongSell": 5}
                else:
                    rating_details = {}
                
                return {
                    "source": "yfinance",
                    "rating": rating,
                    "ratingRecommended": rating,
                    "ratingDetails": rating_details,
                    "targetPrice": to_float(info.get("targetMeanPrice")),
                    "targetPriceUp": to_float(info.get("targetHighPrice")),
                    "targetPriceDown": to_float(info.get("targetLowPrice")),
                    "numberOfAnalysts": to_float(info.get("numberOfAnalystOpinions")),
                }
        except Exception:
            pass  # Fallback a Alpha Vantage
        
        # 3. Fallback a Alpha Vantage (último recurso)
        try:
            from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider
            av_provider = AlphaVantageEarningsProvider(config=config)
            av_data = av_provider.fetch_analyst_ratings(ticker)
            
            if av_data and av_data.payload:
                payload = av_data.payload
                # Función local para convertir a float
                def to_float(val):
                    if val is None:
                        return None
                    try:
                        return float(val)
                    except (ValueError, TypeError):
                        return None
                
                # Extraer datos de analyst ratings del payload completo
                strong_buy = to_float(payload.get("AnalystRatingStrongBuy"))
                buy = to_float(payload.get("AnalystRatingBuy"))
                hold = to_float(payload.get("AnalystRatingHold"))
                sell = to_float(payload.get("AnalystRatingSell"))
                strong_sell = to_float(payload.get("AnalystRatingStrongSell"))
                
                strong_buy = int(strong_buy) if strong_buy is not None else 0
                buy = int(buy) if buy is not None else 0
                hold = int(hold) if hold is not None else 0
                sell = int(sell) if sell is not None else 0
                strong_sell = int(strong_sell) if strong_sell is not None else 0
                
                total = strong_buy + buy + hold + sell + strong_sell
                if total > 0:
                    # Determinar rating basado en consenso
                    buy_weight = strong_buy + buy
                    sell_weight = sell + strong_sell
                    
                    if buy_weight >= total * 0.6:
                        rating = "Buy"
                    elif sell_weight >= total * 0.6:
                        rating = "Sell"
                    else:
                        rating = "Hold"
                else:
                    rating = "Hold"
                
                return {
                    "source": "alpha_vantage",
                    "rating": rating,
                    "ratingRecommended": rating,
                    "ratingDetails": {
                        "strongBuy": strong_buy,
                        "buy": buy,
                        "hold": hold,
                        "sell": sell,
                        "strongSell": strong_sell,
                    },
                    "targetPrice": to_float(payload.get("AnalystTargetPrice")),
                    "targetPriceUp": None,
                    "targetPriceDown": None,
                    "numberOfAnalysts": total,
                }
        except Exception:
            pass
        
        return {}
    except Exception:
        return {}


def _fetch_yfinance_target_momentum(ticker: str) -> dict[str, Any]:
    """Obtiene momentum de expectativas de analistas (target price changes) de yfinance.
    
    Si yfinance falla, intenta fallback a Alpha Vantage (si disponible).

    Parameters
    ----------
    ticker:
        Ticker de la empresa.
        
    Returns
    -------
    dict[str, Any]
        Diccionario con target_momentum: target_mean_price, target_high_price, target_low_price, etc.
    """
    try:
        import yfinance as yf
        
        ticker_obj = yf.Ticker(ticker)
        info = ticker_obj.info
        
        if not info:
            return {}
        
        def to_float(val):
            if val is None:
                return None
            try:
                return float(val)
            except (ValueError, TypeError):
                return None
        
        result = {
            "target_mean_price": to_float(info.get("targetMeanPrice")),
            "target_high_price": to_float(info.get("targetHighPrice")),
            "target_low_price": to_float(info.get("targetLowPrice")),
            "current_price": to_float(info.get("currentPrice")),
            "number_of_analysts": to_float(info.get("numberOfAnalystOpinions")),
        }
        
        # Calcular momentum de expectativas (upside/downside vs current price)
        if result["target_mean_price"] and result["current_price"]:
            upside = (result["target_mean_price"] - result["current_price"]) / result["current_price"]
            result["target_upside_pct"] = upside
        
        if result and result.get("target_mean_price"):
            result["source"] = "yfinance"
            return result
        
        # Fallback: Si yfinance no tiene target prices, intentar Alpha Vantage
        # Alpha Vantage tiene analyst rating data con target prices
        from investmentops.config import load_config
        cfg = load_config()
        av_api_key = cfg.get("data_providers", {}).get("technical", {}).get("api_key", "")
        
        if av_api_key:
            try:
                import requests
                url = f"https://www.alphavantage.co/query?function=ANALYST_RATINGS&symbol={ticker}&apikey={av_api_key}"
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("AnalystRatings"):
                        ratings = data["AnalystRatings"]
                        # Alpha Vantage analyst ratings have target price info
                        if isinstance(ratings, list) and len(ratings) > 0:
                            latest = ratings[0]
                            result["target_mean_price"] = to_float(latest.get("targetPrice"))
                            result["number_of_analysts"] = to_float(latest.get("numberOfAnalysts"))
                            if result.get("target_mean_price") and result.get("current_price"):
                                upside = (result["target_mean_price"] - result["current_price"]) / result["current_price"]
                                result["target_upside_pct"] = upside
                            if result.get("target_mean_price"):
                                result["source"] = "alpha_vantage"
                                return result
            except Exception:
                pass
        
        return {}  # No data available from any provider
    except Exception:
        return {}


def _fetch_fmp_estimates(ticker: str, *, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Obtiene earnings estimates y revenue estimates de FMP como complemento.
    
    Si FMP falla, intenta fallback a yfinance.

    Parameters
    ----------
    ticker:
        Ticker de la empresa.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    dict[str, Any]
        Diccionario con estimates: earnings_estimate, revenue_estimate, etc.
    """
    from investmentops.config import load_config
    import requests
    
    try:
        cfg = config if config is not None else load_config()
        api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        
        result = {}
        result_source = "yfinance"
        
        # 1. Try FMP first (has detailed estimates)
        if api_key:
            try:
                # Earnings Estimates (EPS estimates)
                url = f"https://financialmodelingprep.com/stable/analyst-earnings-estimates?symbol={ticker}&apikey={api_key}"
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, list) and len(data) > 0:
                        latest = data[0]
                        result["earnings_estimate"] = latest.get("estimatedEPS")
                        result["earnings_estimate_date"] = latest.get("date")
                        result_source = "fmp"
            except Exception:
                pass
            
            # Revenue Estimates
            try:
                url = f"https://financialmodelingprep.com/stable/analyst-revenue-estimates?symbol={ticker}&apikey={api_key}"
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, list) and len(data) > 0:
                        latest = data[0]
                        result["revenue_estimate"] = latest.get("estimatedRevenue")
                        result["revenue_estimate_date"] = latest.get("date")
                        result_source = "fmp"
            except Exception:
                pass
        
        # 2. Fallback to yfinance if FMP didn't return results
        if not result:
            try:
                import yfinance as yf
                ticker_obj = yf.Ticker(ticker)
                info = ticker_obj.info
                
                if info:
                    # yfinance has earnings estimates in different fields
                    result["earnings_estimate"] = info.get("earningsEstimate")
                    result["revenue_estimate"] = info.get("revenueEstimate")
            except Exception:
                pass
        
        if result:
            result["source"] = result_source
        
        return result
    except Exception:
        return {}


def _fetch_fmp_basic_data(ticker: str, *, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Obtiene datos básicos de FMP como fallback cuando yfinance falla.
    
    Parameters
    ----------
    ticker:
        Ticker de la empresa.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    dict[str, Any]
        Diccionario con datos básicos: current_price, market_cap, sector, etc.
    """
    from investmentops.data_providers.fundamentals import FMPFundamentalsProvider
    from investmentops.config import load_config
    
    try:
        cfg = config if config is not None else load_config()
        api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        if not api_key:
            return {}
        
        provider = FMPFundamentalsProvider(api_key=api_key)
        raw_data = provider.fetch(ticker)
        
        payload = getattr(raw_data, "payload", {}) or {}
        if not isinstance(payload, dict):
            return {}

        quote = (payload.get("quote") or [{}])[0]
        income = (payload.get("income_statement") or [{}])[0]
        balance = (payload.get("balance_sheet_statement") or [{}])[0]
        
        result = {
            "current_price": quote.get("price"),
            "market_cap": quote.get("marketCap") or quote.get("mktCap"),
            "company_name": quote.get("name") or quote.get("companyName"),
            "sector": quote.get("sector"),
            "source": "fmp",
        }
        result["revenue"] = income.get("revenue")
        result["net_income"] = income.get("netIncome")
        result["total_debt"] = balance.get("totalDebt")
        result["total_assets"] = balance.get("totalAssets")
        
        return result
    except Exception:
        return {}

# --- Nuevo bloque, insertado después de fetch_and_normalize_news
#     y antes de _news_relevance_result_to_analysis_result ---


@dataclass(frozen=True)
class PeerMetrics:
    """Métricas clave ya normalizadas de una empresa par (comparable).

    Es el tipo de salida de `fetch_peer_key_metrics`: agrupa, para un
    ticker par concreto, los mismos modelos de dominio normalizados ya
    usados por el resto del sistema desde la Fase 1
    (`FinancialStatement`, `MarketData`), sin introducir ningún modelo de
    dominio "Comparables" nuevo (esa definición es una tarea separada y
    posterior, ver TASKS.md, Fase 5, "Normalización" > "Definir el
    modelo de dominio 'Comparables'").

    Attributes
    ----------
    ticker:
        Identificador de la empresa par (ej. ``"MSFT"``), tal como lo
        devuelve `FMPComparablesProvider.fetch` dentro de `"peersList"`.
    financial_statement:
        Estados financieros normalizados de la empresa par (ver
        `investmentops.data_layer.FinancialStatement`), obtenidos y
        normalizados reutilizando `fetch_and_normalize`.
    market_data:
        Datos de mercado normalizados de la misma empresa par (ver
        `investmentops.data_layer.MarketData`).
    """

    ticker: str
    financial_statement: FinancialStatement
    market_data: MarketData


def fetch_peer_tickers(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPComparablesProvider | None = None,
) -> list[str]:
    """Obtiene la lista de tickers de empresas pares (comparables) de `ticker`.

    Consulta `FMPComparablesProvider.fetch(ticker)` (ver
    `investmentops.data_providers.comparables`, Fase 5,
    `COMPARABLES_PROVIDER.md`) y extrae los tickers pares del payload
    crudo tal como lo entrega FMP: una lista con, a lo sumo, un único
    elemento que incluye la clave ``"peersList"`` (ej.
    ``[{"symbol": "AAPL", "peersList": ["MSFT", "GOOG"]}]``). Esta
    extracción es una lectura directa de una forma ya conocida y
    documentada del payload, no una transformación al modelo de dominio
    "Comparables" (esa definición es una tarea separada y posterior, ver
    TASKS.md, Fase 5, "Normalización").

    Parameters
    ----------
    ticker:
        Identificador de la empresa para la que se buscan pares (ej.
        ``"AAPL"``). Se pasa tal cual al proveedor, que es quien
        valida/normaliza su formato (ver `FMPComparablesProvider.fetch`).
    config:
        Configuración ya cargada, usada para construir el proveedor por
        defecto si no se indica `provider` explícitamente. Útil para
        pruebas, para no depender de un `config.local.toml` real en
        disco. Se ignora si `provider` ya se indica.
    provider:
        Proveedor de comparables ya construido a usar en vez del
        proveedor por defecto. Si no se indica, se construye un
        `FMPComparablesProvider` (el proveedor ya elegido para
        comparables, ver `COMPARABLES_PROVIDER.md`).

    Returns
    -------
    list[str]
        Los tickers de las empresas pares, en el mismo orden en que
        aparecen en `"peersList"`. Lista vacía si FMP no devolvió ningún
        elemento para `ticker`, o si el elemento devuelto no trae
        `"peersList"` (ambos casos válidos, no un error: FMP puede no
        encontrar pares para un ticker, ver
        `FMPComparablesProvider.fetch`, "Una lista vacía es una
        respuesta válida").

    Raises
    ------
    DataProviderError
        Si el proveedor no responde, el ticker está vacío, o la
        respuesta no se puede interpretar (ver
        `FMPComparablesProvider.fetch`). Esta función no captura ni
        traduce esa excepción.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    if provider is not None:
        comparables_provider = provider
    else:
        comparables_cfg = (config or {}).get("data_providers", {}).get("comparables", {}) or {}
        provider_name = comparables_cfg.get("provider") or "fmp"
        if str(provider_name).strip() == "yfinance":
            from investmentops.data_providers.comparables import YahooFinanceComparablesProvider

            comparables_provider = YahooFinanceComparablesProvider(config=config)
        else:
            comparables_provider = FMPComparablesProvider(config=config)
    raw = comparables_provider.fetch(ticker)

    payload = raw.payload or []
    if not payload:
        return []

    peers_list = payload[0].get("peersList") or []
    return [str(peer) for peer in peers_list]


def fetch_peer_key_metrics(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    comparables_provider: FMPComparablesProvider | None = None,
    fundamentals_provider: DataProvider | None = None,
) -> list[PeerMetrics]:
    """Obtiene y normaliza las métricas clave de cada empresa par de `ticker`.

    Encadena, para cada ticker par devuelto por `fetch_peer_tickers`, una
    llamada a `fetch_and_normalize` (ya existente desde la Fase 1): no
    duplica ningún cliente HTTP ni ninguna transformación de
    normalización, reutilizando exactamente el mismo pipeline
    proveedor -> `financial_statement_from_raw`/`market_data_from_raw`
    ya usado para la propia empresa investigada (ver
    `COMPARABLES_PROVIDER.md`, "Las métricas de cada par ya son las que
    el sistema ya sabe obtener y normalizar").

    Parameters
    ----------
    ticker:
        Identificador de la empresa para la que se buscan y consultan
        pares (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada tanto a `fetch_peer_tickers`
        como a cada llamada de `fetch_and_normalize`. Útil para pruebas,
        para no depender de un `config.local.toml` real en disco.
    comparables_provider:
        Proveedor de comparables ya construido, propagado a
        `fetch_peer_tickers`. Pensado sobre todo para pruebas.
    fundamentals_provider:
        Proveedor de datos fundamentales ya construido, propagado a cada
        llamada de `fetch_and_normalize` para consultar las cifras de
        cada empresa par. Cumple el contrato `DataProvider` (mismo tipo
        ya usado por `fetch_and_normalize`/`investigate`). Si no se
        indica, cada llamada construye su propio `FMPFundamentalsProvider`
        por defecto.

    Returns
    -------
    list[PeerMetrics]
        Una entrada por cada ticker par, en el mismo orden devuelto por
        `fetch_peer_tickers`, con sus `FinancialStatement`/`MarketData`
        ya normalizados. Lista vacía si `ticker` no tiene empresas pares
        según el proveedor de comparables.

    Raises
    ------
    DataProviderError
        Ver `fetch_peer_tickers` y `fetch_and_normalize`. Esta función no
        captura ni traduce esa excepción: si la consulta o normalización
        de cualquier empresa par falla, la excepción se propaga tal
        cual, deteniendo el resto de la consulta (mismo criterio "todo o
        nada" ya usado por `run_analysis_engines`; el manejo de fallos
        parciales por par, si se necesita, es una decisión de una tarea
        posterior).
    NormalizationError
        Ver `fetch_and_normalize`.
    ConfigError
        Si algún proveedor no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    peer_tickers = fetch_peer_tickers(
        ticker, config=config, provider=comparables_provider
    )

    peer_metrics: list[PeerMetrics] = []
    for peer_ticker in peer_tickers:
        company_data = fetch_and_normalize(
            peer_ticker, config=config, provider=fundamentals_provider
        )
        peer_metrics.append(
            PeerMetrics(
                ticker=peer_ticker,
                financial_statement=company_data.financial_statement,
                market_data=company_data.market_data,
            )
        )

    return peer_metrics

# --- Nuevo bloque, insertado inmediatamente después de fetch_peer_key_metrics
#     y antes de _news_relevance_result_to_analysis_result ---


def fetch_raw_comparables_data(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPComparablesProvider | None = None,
) -> RawProviderData:
    """Consulta al proveedor de comparables (Fase 5) para `ticker`.

    Análoga a `fetch_raw_data` (Fase 1), `fetch_raw_historical_data`
    (Fase 3) y `fetch_raw_news_data` (Fase 4), aplicada al proveedor de
    comparables registrado en esta tarea (TASKS.md, Fase 5, "Orquestador
    y CLI" > "Registrar el nuevo proveedor de comparables sin modificar
    los proveedores existentes"): el orquestador aprende a invocar
    `FMPComparablesProvider.fetch(ticker)` sin tocar
    `FMPFundamentalsProvider`, `FMPNewsProvider` ni ninguna de las
    funciones ya existentes de este módulo, un cambio puramente aditivo
    (ver ARCHITECTURE.md, "Extensibilidad sin reescritura").

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``). Se pasa
        tal cual al proveedor, que es quien valida/normaliza su formato
        (ver `FMPComparablesProvider.fetch`).
    config:
        Configuración ya cargada, usada para construir el proveedor por
        defecto si no se indica `provider` explícitamente. Útil para
        pruebas, para no depender de un `config.local.toml` real en
        disco. Se ignora si `provider` ya se indica.
    provider:
        Proveedor de comparables ya construido a usar en vez del
        proveedor por defecto. Si no se indica, se construye un
        `FMPComparablesProvider` (el proveedor ya elegido para
        comparables, ver `COMPARABLES_PROVIDER.md`).

    Returns
    -------
    RawProviderData
        Los datos crudos de comparables obtenidos (típicamente un único
        elemento con `"peersList"`, cada uno ya con su propia
        procedencia), junto con los metadatos de procedencia de la
        consulta completa.

    Raises
    ------
    DataProviderError
        Si el proveedor no responde, el ticker está vacío, o la
        respuesta no se puede interpretar (ver
        `FMPComparablesProvider.fetch`). Esta función no captura ni
        traduce esa excepción.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    data_provider = provider if provider is not None else FMPComparablesProvider(config=config)
    return data_provider.fetch(ticker)


def fetch_and_normalize_comparables(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    comparables_provider: FMPComparablesProvider | None = None,
    fundamentals_provider: DataProvider | None = None,
) -> Comparables:
    """Consulta al proveedor de comparables y normaliza el resultado para `ticker`.

    Encadena `fetch_raw_comparables_data(ticker, ...)` con
    `investmentops.data_layer.normalization.comparables_from_raw`, mismo
    patrón de dos capas ya usado por `fetch_and_normalize`/
    `fetch_and_normalize_historical`/`fetch_and_normalize_news`.

    A diferencia de esas funciones, `comparables_from_raw` necesita,
    además de los datos crudos, las cifras ya normalizadas de cada
    empresa par (`peer_data`, ver ese docstring): esta función las
    obtiene reutilizando, sin modificarlas, `fetch_peer_tickers`/
    `fetch_peer_key_metrics` (ya implementadas en la tarea "Fuente de
    datos de comparables" de esta misma fase), en vez de duplicar la
    lógica de extracción de tickers pares o de composición de métricas
    ya existente en ese par de funciones.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a consultar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada tanto a
        `fetch_raw_comparables_data` como a `fetch_peer_key_metrics`.
        Útil para pruebas, para no depender de un `config.local.toml`
        real en disco.
    comparables_provider:
        Proveedor de comparables ya construido, propagado a
        `fetch_raw_comparables_data` y a `fetch_peer_key_metrics`.
        Pensado sobre todo para pruebas.
    fundamentals_provider:
        Proveedor de datos fundamentales ya construido, propagado a
        `fetch_peer_key_metrics` para consultar las cifras de cada
        empresa par. Si no se indica, cada consulta de par construye su
        propio `FMPFundamentalsProvider` por defecto.

    Returns
    -------
    Comparables
        El modelo de dominio normalizado (ver
        `investmentops.data_layer.Comparables`), con `ticker=ticker` (tal
        como lo devuelve el proveedor) y un `PeerComparable` por cada
        empresa par, en el mismo orden en que aparecen en `"peersList"`.
        `peers` es una lista vacía si la empresa no tiene pares según el
        proveedor (caso válido, no un error).

    Raises
    ------
    DataProviderError
        Ver `fetch_raw_comparables_data` y `fetch_peer_key_metrics`. Esta
        función no captura ni traduce esa excepción: el manejo de fallos
        parciales sin detener el resto del flujo es responsabilidad de
        `investigate` (mismo criterio ya aplicado por
        `fetch_and_normalize_news`/`run_news_relevance_engine`, ver
        docstring del módulo).
    NormalizationError
        Si algún ticker par de `"peersList"` no tiene una entrada
        correspondiente entre las métricas obtenidas (ver
        `comparables_from_raw`), señalando explícitamente qué ticker par
        falló, en vez de omitirlo en silencio.
    ConfigError
        Si algún proveedor no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    raw = fetch_raw_comparables_data(ticker, config=config, provider=comparables_provider)

    peer_metrics = fetch_peer_key_metrics(
        ticker,
        config=config,
        comparables_provider=comparables_provider,
        fundamentals_provider=fundamentals_provider,
    )
    peer_data = {
        peer.ticker: (peer.financial_statement, peer.market_data) for peer in peer_metrics
    }

    return comparables_from_raw(raw, peer_data)
def _comparables_analysis_result_to_analysis_result(
    comparables_result: ComparablesAnalysisResult,
    *,
    generated_at: datetime | None = None,
) -> AnalysisResult:
    """Convierte un `ComparablesAnalysisResult` en un `AnalysisResult` normal.

    Mismo adaptador ya usado por `_trend_analysis_result_to_analysis_result`
    (Fase 3) y `_news_relevance_result_to_analysis_result` (Fase 4): el
    motor de posicionamiento relativo
    (`investmentops.analysis_engines.comparables`) tampoco invoca ningún
    proveedor de IA, por lo que su resultado (`ComparablesAnalysisResult`)
    no lleva `provenance`. Esta función lo envuelve en un `AnalysisResult`
    con una `AnalysisProvenance` **centinela** (`ai_provider="none"`,
    `ai_model="deterministic"`), misma justificación completa ya
    documentada en `investmentops/core/TREND_INTEGRATION.md`.

    No modifica `ComparablesAnalysisResult` ni `AnalysisResult`/
    `AnalysisProvenance`: es puramente un adaptador entre ambos tipos ya
    existentes.

    Parameters
    ----------
    comparables_result:
        El `ComparablesAnalysisResult` ya producido por
        `investmentops.analysis_engines.comparables.assemble_comparables_analysis`.
    generated_at:
        Momento en que se generó esta interpretación. Si no se indica,
        se usa el momento de la llamada (mismo criterio ya usado por
        `_trend_analysis_result_to_analysis_result`/
        `_news_relevance_result_to_analysis_result`).

    Returns
    -------
    AnalysisResult
        - `analysis_id`: `comparables_result.analysis_id` (siempre
          `COMPARABLES_AGENT_ID`, ``"comparables"``).
        - `findings`, `supporting_metrics`, `limitations`: tomados
          directamente de `comparables_result`, sin transformarlos.
        - `provenance`: `AnalysisProvenance(ai_provider="none",
          ai_model="deterministic", generated_at=...)`.
    """
    provenance = AnalysisProvenance(
        ai_provider=COMPARABLES_AI_PROVIDER,
        ai_model=COMPARABLES_AI_MODEL,
        generated_at=generated_at if generated_at is not None else datetime.now(timezone.utc),
    )

    return AnalysisResult(
        analysis_id=comparables_result.analysis_id,
        findings=list(comparables_result.findings),
        supporting_metrics=comparables_result.supporting_metrics,
        limitations=list(comparables_result.limitations),
        provenance=provenance,
    )


def run_comparables_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    comparables_provider: FMPComparablesProvider | None = None,
) -> AnalysisResult:
    """Registra la invocación del motor de posicionamiento relativo.

    Encadena, para `ticker`:

    1. `fetch_and_normalize(ticker, ...)`: obtiene y normaliza los datos
       fundamentales de la empresa investigada (mismo modelo ya usado por
       los agentes de salud financiera y valoración, Fase 1).
    2. `fetch_and_normalize_comparables(ticker, ...)`: obtiene y normaliza
       el conjunto de empresas pares y sus cifras equivalentes (ya
       implementada en la tarea anterior de esta misma sección, Fase 5).
    3. `investmentops.analysis_engines.comparables.calculate_relative_positioning(...)`:
       calcula, de forma determinística, las cuatro métricas clave (ver
       `COMPARABLES_METRICS.md`) para la empresa investigada y cada par,
       y las compara entre sí.
    4. `investmentops.analysis_engines.comparables.assemble_comparables_analysis(...)`:
       ensambla el resultado del motor (hallazgos, tabla comparativa,
       advertencias).
    5. `_comparables_analysis_result_to_analysis_result(...)`: envuelve
       ese resultado en un `AnalysisResult` con procedencia centinela.

    No modifica `run_analysis_engines`, `run_trend_analysis_engine` ni
    `run_news_relevance_engine`: ningún motor existente cambia. Todavía
    no se invoca desde `investigate`: incorporar el posicionamiento
    relativo al flujo de investigación de una sola empresa (o al futuro
    comando de comparación) es una decisión de las tareas siguientes de
    esta misma sección de `TASKS.md` ("Orquestador y CLI"), no de esta.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_and_normalize` y a
        `fetch_and_normalize_comparables`. Útil para pruebas, para no
        depender de un `config.local.toml` real en disco.
    provider:
        Proveedor de datos fundamentales ya construido, propagado tanto a
        `fetch_and_normalize` (para la empresa investigada) como a
        `fetch_and_normalize_comparables` (para las cifras de cada
        empresa par, vía su parámetro `fundamentals_provider`). Pensado
        sobre todo para pruebas.
    comparables_provider:
        Proveedor de comparables ya construido, propagado a
        `fetch_and_normalize_comparables`. Pensado sobre todo para
        pruebas.

    Returns
    -------
    AnalysisResult
        El resultado del motor de posicionamiento relativo, ya envuelto
        en el contrato común (ver
        `_comparables_analysis_result_to_analysis_result`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize`/`fetch_and_normalize_comparables`. Esta
        función no captura ni traduce esa excepción: el manejo de fallos
        parciales, si aplica, es responsabilidad de quien la invoque
        (mismo criterio ya usado por `run_trend_analysis_engine`/
        `run_news_relevance_engine` respecto a `investigate`).
    NormalizationError
        Ver `fetch_and_normalize`/`fetch_and_normalize_comparables`.
    ConfigError
        Si algún proveedor no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    company_data = fetch_and_normalize(ticker, config=config, provider=provider)
    comparables = fetch_and_normalize_comparables(
        ticker,
        config=config,
        comparables_provider=comparables_provider,
        fundamentals_provider=provider,
    )
    positioning = calculate_relative_positioning(
        ticker,
        company_data.financial_statement,
        company_data.market_data,
        comparables,
    )
    comparables_result = assemble_comparables_analysis(positioning)
    return _comparables_analysis_result_to_analysis_result(comparables_result)

def run_value_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> AnalysisResult:
    """Registra la invocación del agente de estrategia 'value' (Fase 6).

    Encadena, para `ticker`:

    1. `fetch_and_normalize(ticker, ...)`: obtiene y normaliza los datos
       fundamentales de la empresa (mismo modelo ya usado por los
       agentes de salud financiera y valoración, Fase 1).
    2. `investmentops.analysis_engines.value.analyze_value(...)`: calcula
       (si hace falta) `ValuationMetrics`/`FinancialHealthMetrics` ya
       existentes, invoca al proveedor de IA configurado para el agente
       ``"value"`` y parsea su respuesta a un `AnalysisResult` completo
       (ya implementado en Fase 6, sin modificar aquí).

    A diferencia de `run_trend_analysis_engine`/`run_news_relevance_engine`/
    `run_comparables_engine` (que envuelven un resultado sin
    `AnalysisProvenance` real en una procedencia centinela), este motor
    ya invoca un proveedor de IA de verdad: `analyze_value` devuelve un
    `AnalysisResult` con procedencia genuina (`ai_provider`/`ai_model`
    del proveedor configurado), por lo que no requiere ninguna
    conversión ni adaptador adicional.

    No modifica `run_analysis_engines`, `run_trend_analysis_engine`,
    `run_news_relevance_engine` ni `run_comparables_engine`: ningún
    motor existente cambia. Todavía no se invoca desde `investigate`:
    incorporar las lecturas por estrategia al flujo de investigación es
    la tarea siguiente y separada de esta misma sección ("Incluir los
    resultados de cada estrategia en el 'Resultado de investigación'
    como entradas independientes y contrastables").

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_and_normalize` y a
        `analyze_value`. Útil para pruebas, para no depender de un
        `config.local.toml` real en disco.
    provider:
        Proveedor de datos fundamentales ya construido, propagado a
        `fetch_and_normalize`. Pensado sobre todo para pruebas.

    Returns
    -------
    AnalysisResult
        El resultado del agente de estrategia 'value', con procedencia
        de IA real (ver `analyze_value`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize`. Esta función no captura ni traduce
        esa excepción: el manejo de fallos parciales, si aplica, es
        responsabilidad de quien la invoque (mismo criterio ya usado
        por los demás `run_*_engine` respecto a `investigate`).
    NormalizationError
        Ver `fetch_and_normalize`.
    PromptError, AgentProviderSelectionError, AIProviderError
        Ver `investmentops.analysis_engines.value.analyze_value`.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    company_data = fetch_and_normalize(ticker, config=config, provider=provider)
    if company_data.market_data is None or company_data.financial_statement is None:
        raise NormalizationError(
            "No se puede ejecutar 'value' porque faltan datos normalizados "
            f"(market_data={'present' if company_data.market_data is not None else 'missing'}, "
            f"financial_statement={'present' if company_data.financial_statement is not None else 'missing'}) "
            f"para '{ticker}'."
        )
    return analyze_value(
        company_data.market_data,
        company_data.financial_statement,
        config=config,
    )


def run_growth_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPFundamentalsProvider | None = None,
    period: str = "annual",
    limit: int = 5,
) -> AnalysisResult:
    """Registra la invocación del agente de estrategia 'growth' (Fase 6).

    Encadena, para `ticker`:

    1. `fetch_and_normalize_historical(ticker, ...)`: obtiene y
       normaliza la serie histórica de estados financieros (misma
       función ya usada por `run_trend_analysis_engine`, Fase 3).
    2. `investmentops.analysis_engines.growth.analyze_growth(series,
       ...)`: calcula (si hace falta) el `TrendAnalysisResult` a partir
       de la serie, invoca al proveedor de IA configurado para el
       agente ``"growth"`` y parsea su respuesta a un `AnalysisResult`
       completo (ya implementado en Fase 6, sin modificar aquí).

    Mismo criterio que `run_value_engine`: `analyze_growth` ya invoca un
    proveedor de IA real, por lo que su resultado no requiere ninguna
    conversión de procedencia centinela.

    No modifica ningún motor existente. Todavía no se invoca desde
    `investigate` (tarea siguiente de esta misma sección).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a
        `fetch_and_normalize_historical` y a `analyze_growth`.
    provider:
        Proveedor de datos fundamentales ya construido, propagado a
        `fetch_and_normalize_historical`. Pensado sobre todo para
        pruebas.
    period:
        Granularidad de los periodos a solicitar, propagada tal cual a
        `fetch_and_normalize_historical`. Por defecto, ``"annual"``.
    limit:
        Número máximo de periodos históricos a solicitar, propagado tal
        cual a `fetch_and_normalize_historical`. Por defecto, ``5``.

    Returns
    -------
    AnalysisResult
        El resultado del agente de estrategia 'growth', con procedencia
        de IA real (ver `analyze_growth`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize_historical`. Esta función no captura
        ni traduce esa excepción: el manejo de fallos parciales, si
        aplica, es responsabilidad de quien la invoque.
    NormalizationError
        Ver `fetch_and_normalize_historical`.
    PromptError, AgentProviderSelectionError, AIProviderError
        Ver `investmentops.analysis_engines.growth.analyze_growth`.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    series = fetch_and_normalize_historical(
        ticker, config=config, provider=provider, period=period, limit=limit
    )
    return analyze_growth(series, config=config)


def run_quality_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
) -> AnalysisResult:
    """Registra la invocación del agente de estrategia 'calidad' (Fase 6).

    Encadena, para `ticker`:

    1. `fetch_and_normalize(ticker, ...)`: obtiene y normaliza los datos
       fundamentales de la empresa.
    2. `investmentops.analysis_engines.quality.analyze_quality(...)`:
       calcula (si hace falta) `FinancialHealthMetrics` ya existentes,
       invoca al proveedor de IA configurado para el agente
       ``"quality"`` y parsea su respuesta a un `AnalysisResult`
       completo (ya implementado en Fase 6, sin modificar aquí).

    Mismo criterio que `run_value_engine`/`run_growth_engine`:
    `analyze_quality` ya invoca un proveedor de IA real, por lo que su
    resultado no requiere ninguna conversión de procedencia centinela.
    A diferencia de `run_value_engine`, no usa `MarketData` (el agente
    de calidad no la necesita, ver `STRATEGY_DATA_MAPPING.md`).

    No modifica ningún motor existente. Todavía no se invoca desde
    `investigate` (tarea siguiente de esta misma sección).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_and_normalize` y a
        `analyze_quality`.
    provider:
        Proveedor de datos fundamentales ya construido, propagado a
        `fetch_and_normalize`. Pensado sobre todo para pruebas.

    Returns
    -------
    AnalysisResult
        El resultado del agente de estrategia 'calidad', con
        procedencia de IA real (ver `analyze_quality`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize`. Esta función no captura ni traduce
        esa excepción.
    NormalizationError
        Ver `fetch_and_normalize`.
    PromptError, AgentProviderSelectionError, AIProviderError
        Ver `investmentops.analysis_engines.quality.analyze_quality`.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    company_data = fetch_and_normalize(ticker, config=config, provider=provider)
    return analyze_quality(company_data.financial_statement, config=config)


def _news_relevance_result_to_analysis_result(
    news_result: NewsRelevanceResult,
    *,
    generated_at: datetime | None = None,
) -> AnalysisResult:
    """Convierte un `NewsRelevanceResult` en un `AnalysisResult` normal.

    Mismo adaptador ya usado por `_trend_analysis_result_to_analysis_result`
    para el motor de tendencias (ver ese docstring y
    `investmentops/core/TREND_INTEGRATION.md` para la justificación
    completa, reutilizada aquí sin cambios): el motor de noticias
    relevantes (`investmentops.analysis_engines.news_relevance`) tampoco
    invoca ningún proveedor de IA, por lo que su resultado
    (`NewsRelevanceResult`) no lleva `provenance`. Esta función lo
    envuelve en un `AnalysisResult` con una `AnalysisProvenance`
    **centinela** (`ai_provider="none"`, `ai_model="deterministic"`).

    No modifica `NewsRelevanceResult` ni `AnalysisResult`/
    `AnalysisProvenance`: es puramente un adaptador entre ambos tipos ya
    existentes.

    Parameters
    ----------
    news_result:
        El `NewsRelevanceResult` ya producido por
        `investmentops.analysis_engines.news_relevance.assemble_news_relevance_analysis`.
    generated_at:
        Momento en que se generó esta interpretación. Si no se indica,
        se usa el momento de la llamada (mismo criterio ya usado por
        `_trend_analysis_result_to_analysis_result`).

    Returns
    -------
    AnalysisResult
        - `analysis_id`: `news_result.analysis_id` (siempre
          `NEWS_RELEVANCE_AGENT_ID`, ``"news_relevance"``).
        - `findings`, `supporting_metrics`, `limitations`: tomados
          directamente de `news_result`, sin transformarlos.
        - `provenance`: `AnalysisProvenance(ai_provider="none",
          ai_model="deterministic", generated_at=...)`.
    """
    provenance = AnalysisProvenance(
        ai_provider=NEWS_RELEVANCE_AI_PROVIDER,
        ai_model=NEWS_RELEVANCE_AI_MODEL,
        generated_at=generated_at if generated_at is not None else datetime.now(timezone.utc),
    )

    return AnalysisResult(
        analysis_id=news_result.analysis_id,
        findings=list(news_result.findings),
        supporting_metrics=news_result.supporting_metrics,
        limitations=list(news_result.limitations),
        provenance=provenance,
    )


def run_news_relevance_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPNewsProvider | None = None,
    days: int = DEFAULT_RELEVANCE_WINDOW_DAYS,
    now: datetime | None = None,
    summary_max_length: int = DEFAULT_SUMMARY_MAX_LENGTH,
) -> AnalysisResult:
    """Registra la invocación del motor de noticias relevantes.

    Encadena, para `ticker`:

    1. `fetch_and_normalize_news(ticker, ...)`: obtiene y normaliza las
       noticias recientes de la empresa.
    2. `investmentops.analysis_engines.news_relevance.assemble_news_relevance_analysis(...)`:
       filtra por ventana de tiempo reciente, selecciona un resumen breve
       por noticia relevante, y ensambla el resultado del motor (ya
       implementado, sin modificar).
    3. `_news_relevance_result_to_analysis_result(...)`: envuelve ese
       resultado en un `AnalysisResult` con procedencia centinela (ver
       docstring de esa función).

    No modifica `run_analysis_engines`, `analyze_financial_health`,
    `analyze_valuation` ni `run_trend_analysis_engine`: ningún motor
    existente cambia.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_and_normalize_news`.
        Útil para pruebas, para no depender de un `config.local.toml`
        real en disco.
    provider:
        Proveedor de noticias ya construido, propagado a
        `fetch_and_normalize_news`. Pensado sobre todo para pruebas.
    days:
        Tamaño de la ventana de relevancia, en días, propagado tal cual a
        `assemble_news_relevance_analysis`. Por defecto,
        `DEFAULT_RELEVANCE_WINDOW_DAYS` (7).
    now:
        Momento de referencia contra el que se calcula la ventana,
        propagado tal cual a `assemble_news_relevance_analysis`. Si no se
        indica, se usa el reloj real. Pensado sobre todo para pruebas.
    summary_max_length:
        Longitud máxima del resumen breve de cada noticia relevante,
        propagada tal cual a `assemble_news_relevance_analysis`. Por
        defecto, `DEFAULT_SUMMARY_MAX_LENGTH` (280).

    Returns
    -------
    AnalysisResult
        El resultado del motor de noticias relevantes, ya envuelto en el
        contrato común (ver `_news_relevance_result_to_analysis_result`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize_news`. Esta función no captura ni
        traduce esa excepción: el manejo de fallos parciales es
        responsabilidad de `investigate` (ver docstring del módulo).
    NormalizationError
        Ver `fetch_and_normalize_news`.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    news_items = fetch_and_normalize_news(ticker, config=config, provider=provider)
    news_result = assemble_news_relevance_analysis(
        news_items, days=days, now=now, summary_max_length=summary_max_length
    )
    return _news_relevance_result_to_analysis_result(news_result)


def _trend_analysis_result_to_analysis_result(
    trend_result: TrendAnalysisResult,
    *,
    generated_at: datetime | None = None,
) -> AnalysisResult:
    """Convierte un `TrendAnalysisResult` en un `AnalysisResult` normal.

    Implementa el adaptador decidido en
    `investmentops/core/TREND_INTEGRATION.md`: el motor de evolución de
    ingresos y beneficios (`investmentops.analysis_engines.trends`) no
    invoca ningún proveedor de IA, por lo que su resultado
    (`TrendAnalysisResult`) no lleva `provenance`. Esta función lo
    envuelve en un `AnalysisResult` (el contrato común de
    `investmentops.analysis_engines.contracts`, ya usado por salud
    financiera y valoración) con una `AnalysisProvenance` **centinela**
    (`ai_provider="none"`, `ai_model="deterministic"`) que etiqueta
    honestamente que esta interpretación es determinística, no generada
    por un modelo de lenguaje.

    No modifica `TrendAnalysisResult` ni `AnalysisResult`/
    `AnalysisProvenance`: es puramente un adaptador entre ambos tipos ya
    existentes.

    Parameters
    ----------
    trend_result:
        El `TrendAnalysisResult` ya producido por
        `investmentops.analysis_engines.trends.assemble_trend_analysis`.
    generated_at:
        Momento en que se generó esta interpretación. Si no se indica,
        se usa el momento de la llamada (mismo criterio ya usado por
        `assemble_research_result` para su propio `generated_at`).

    Returns
    -------
    AnalysisResult
        - `analysis_id`: `trend_result.analysis_id` (siempre
          `TREND_AGENT_ID`, ``"trend_analysis"``).
        - `findings`, `supporting_metrics`, `limitations`: tomados
          directamente de `trend_result`, sin transformarlos.
        - `provenance`: `AnalysisProvenance(ai_provider="none",
          ai_model="deterministic", generated_at=...)`.
    """
    provenance = AnalysisProvenance(
        ai_provider=TREND_ANALYSIS_AI_PROVIDER,
        ai_model=TREND_ANALYSIS_AI_MODEL,
        generated_at=generated_at if generated_at is not None else datetime.now(timezone.utc),
    )

    return AnalysisResult(
        analysis_id=trend_result.analysis_id,
        findings=list(trend_result.findings),
        supporting_metrics=trend_result.supporting_metrics,
        limitations=list(trend_result.limitations),
        provenance=provenance,
    )


def run_trend_analysis_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPFundamentalsProvider | None = None,
    period: str = "annual",
    limit: int = 5,
) -> AnalysisResult:
    """Registra la invocación del motor de evolución de ingresos y beneficios.

    Encadena, para `ticker`:

    1. `fetch_and_normalize_historical(ticker, ...)`: obtiene y normaliza
       la serie histórica de estados financieros.
    2. `investmentops.analysis_engines.trends.assemble_trend_analysis(series)`:
       calcula la variación periodo a periodo y sintetiza la tendencia
       agregada de ingresos y beneficios (motor ya implementado, sin
       modificar).
    3. `_trend_analysis_result_to_analysis_result(...)`: envuelve ese
       resultado en un `AnalysisResult` con procedencia centinela (ver
       docstring de esa función y `TREND_INTEGRATION.md`).

    No modifica `run_analysis_engines`, `analyze_financial_health` ni
    `analyze_valuation`: ningún motor existente cambia.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a analizar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a
        `fetch_and_normalize_historical`. Útil para pruebas, para no
        depender de un `config.local.toml` real en disco.
    provider:
        Proveedor de datos ya construido, propagado a
        `fetch_and_normalize_historical`. Pensado sobre todo para
        pruebas.
    period:
        Granularidad de los periodos a solicitar, propagada tal cual a
        `fetch_and_normalize_historical`. Por defecto, ``"annual"``.
    limit:
        Número máximo de periodos históricos a solicitar, propagado tal
        cual a `fetch_and_normalize_historical`. Por defecto, ``5``.

    Returns
    -------
    AnalysisResult
        El resultado del motor de evolución de ingresos y beneficios,
        ya envuelto en el contrato común (ver
        `_trend_analysis_result_to_analysis_result`).

    Raises
    ------
    DataProviderError
        Ver `fetch_and_normalize_historical`. Esta función no captura ni
        traduce esa excepción: el manejo de fallos parciales es
        responsabilidad de `investigate` (ver docstring del módulo).
    NormalizationError
        Ver `fetch_and_normalize_historical`.
    ConfigError
        Si `provider` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    series = fetch_and_normalize_historical(
        ticker, config=config, provider=provider, period=period, limit=limit
    )
    trend_result = assemble_trend_analysis(series)
    return _trend_analysis_result_to_analysis_result(trend_result)


def run_scenarios_engine(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: FMPFundamentalsProvider | None = None,
) -> AnalysisResult:
    """Registra la invocación del motor de escenarios a 1-2 años (Fase 8).

    Encadena `fetch_and_normalize_historical` con
    `investmentops.analysis_engines.scenarios.build_scenarios` y envuelve el
    resultado en un `AnalysisResult` con procedencia centinela
    (``ai_provider="none"``, ``ai_model="deterministic"``), igual que el motor
    de tendencia: la proyección es determinística, no generada por IA.
    """
    series = fetch_and_normalize_historical(ticker, config=config, provider=provider)
    scenarios = build_scenarios(series)
    provenance = AnalysisProvenance(
        ai_provider=SCENARIOS_AI_PROVIDER,
        ai_model=SCENARIOS_AI_MODEL,
        generated_at=datetime.now(timezone.utc),
    )
    if scenarios is None:
        return AnalysisResult(
            analysis_id=SCENARIOS_AGENT_ID,
            findings=[],
            supporting_metrics={},
            limitations=[
                "Serie histórica insuficiente para proyectar escenarios a 1-2 años."
            ],
            provenance=provenance,
        )

    def _money(value: float | None) -> str:
        return "n/d" if value is None else f"${value:,.0f}"

    findings = [
        "Proyección determinista (sin IA) de ingresos/beneficios a 1 y 2 años, "
        "con múltiplo constante y ±5pp de incertidumbre sobre el crecimiento "
        "del último año.",
        (
            f"Base: ingresos +{scenarios['base']['revenue_growth']:.1%} → "
            f"{_money(scenarios['base']['revenue_1y'])} (1a) / "
            f"{_money(scenarios['base']['revenue_2y'])} (2a)."
        ),
        (
            f"Bajista: ingresos +{scenarios['bear']['revenue_growth']:.1%}; "
            f"alcista: +{scenarios['bull']['revenue_growth']:.1%}."
        ),
        (
            "Invalidación: el escenario deja de ser válido si el crecimiento "
            "realizado cae por debajo del bajista o el margen/múltiplo se "
            "deteriora."
        ),
    ]
    return AnalysisResult(
        analysis_id=SCENARIOS_AGENT_ID,
        findings=findings,
        supporting_metrics=scenarios,
        limitations=[],
        provenance=provenance,
    )


def run_analysis_engines(
    company_data: NormalizedCompanyData,
    *,
    config: dict[str, Any] | None = None,
) -> list[AnalysisResult]:
    """Invoca secuencialmente los agentes de salud financiera y valoración.

    Notes
    -----
    Esta función no captura ninguna excepción de los agentes: si el
    agente de salud financiera falla, el agente de valoración no llega a
    invocarse. Ese comportamiento "todo o nada" se mantiene intacto para
    quien lo necesite explícitamente; `investigate` (en este mismo
    módulo) ofrece en cambio manejo de fallos parciales, invocando cada
    agente por separado en vez de usar esta función. No incluye el motor
    de evolución de ingresos y beneficios (`run_trend_analysis_engine`)
    ni el de noticias relevantes (`run_news_relevance_engine`): ninguno
    de los dos se invoca desde esta función (ver docstring del módulo).
    """
    financial_health_result = analyze_financial_health(
        company_data.financial_statement, config=config
    )
    valuation_result = analyze_valuation(
        company_data.market_data,
        company_data.financial_statement,
        config=config,
    )

    return [financial_health_result, valuation_result]


def assemble_research_result(
    ticker: str,
    analysis_results: Sequence[AnalysisResult],
    *,
    failures: Sequence[ResearchFailure] = (),
    generated_at: datetime | None = None,
    price_statistics: Any = None,
) -> ResearchResult:
    """Ensambla los resultados de análisis de una empresa en un `ResearchResult`.

    La `Company` incluida en el resultado es **mínima**: solo lleva el
    `ticker` recibido (normalizado a mayúsculas), con `name`, `sector` y
    `market` vacíos, porque ningún dato normalizado disponible en la Fase
    1 (`FinancialStatement`, `MarketData`) expone esos campos.
    """
    company = Company(ticker=ticker.strip().upper(), name="", sector="", market="")

    return ResearchResult(
        company=company,
        analysis_results=list(analysis_results),
        failures=list(failures),
        generated_at=generated_at if generated_at is not None else datetime.now(timezone.utc),
        price_statistics=price_statistics,
    )


def run_research_summary_engine(
    result: ResearchResult,
    *,
    config: dict[str, Any] | None = None,
) -> AnalysisResult:
    """Pide a la IA una síntesis final basada solo en datos del resultado."""
    cfg = config if config is not None else load_config()
    prompt = load_prompt("report")
    selection = resolve_agent_provider("report", cfg)
    provider = build_ai_provider(selection.provider, config=cfg)
    try:
        portfolio_metrics, portfolio_score, portfolio_reason = _portfolio_preanalysis_from_yfinance(
            result.company.ticker,
            config=cfg,
        )
    except Exception as exc:
        portfolio_metrics = {}
        portfolio_score = 0.0
        portfolio_reason = f"No se pudo ejecutar el preanálisis de portfolio: {exc}"
    data = {
        "company": asdict(result.company),
        "analysis_results": [
            {
                "analysis_id": analysis.analysis_id,
                "findings": list(analysis.findings),
                "supporting_metrics": analysis.supporting_metrics,
                "limitations": list(analysis.limitations),
            }
            for analysis in result.analysis_results
            if analysis.analysis_id != RESEARCH_SUMMARY_AGENT_ID
        ],
        "price_statistics": asdict(result.price_statistics) if result.price_statistics else None,
        "portfolio_style_1_to_2_year_context": {
            "investment_horizon": PORTFOLIO_INVESTMENT_HORIZON,
            "metrics": portfolio_metrics,
            "preanalysis_score": portfolio_score,
            "reason": portfolio_reason,
            "interpretation_rules": {
                "fundamentals_and_valuation": "primary",
                "entry_quality_and_risk": "primary",
                "momentum_30d_90d": "trend_for_the_next_12_to_24_months_only",
                "momentum_7d_news_and_analyst_estimates": "timing_only",
                "missing_metrics": "reduce_confidence_and_prefer_waiting",
            },
        },
        "portfolio_style_long_term_context": {
            "investment_horizon": PORTFOLIO_INVESTMENT_HORIZON,
            "metrics": portfolio_metrics,
            "preanalysis_score": portfolio_score,
            "reason": portfolio_reason,
            "interpretation_rules": {
                "fundamentals_and_valuation": "primary",
                "entry_quality_and_risk": "primary",
                "momentum_30d_90d": "trend_for_the_next_12_to_24_months_only",
                "momentum_7d_news_and_analyst_estimates": "timing_only",
                "missing_metrics": "reduce_confidence_and_prefer_waiting",
            },
        },
        "failures": [asdict(failure) for failure in result.failures],
    }
    response = provider.complete(prompt, data=data)
    return AnalysisResult(
        analysis_id=RESEARCH_SUMMARY_AGENT_ID,
        findings=[response.content],
        supporting_metrics={},
        limitations=(),
        provenance=AnalysisProvenance(
            ai_provider=response.provider,
            ai_model=response.model,
            generated_at=response.generated_at,
        ),
    )


def run_short_term_trading_engine(ticker: str) -> AnalysisResult:
    """Prepara evidencia cuantitativa para evaluar trading de corto plazo."""
    candidate = analyze_ticker_earnings_opportunity(ticker)
    generated_at = datetime.now(timezone.utc)
    if candidate is None:
        return AnalysisResult(
            analysis_id=SHORT_TERM_TRADING_AGENT_ID,
            findings=["No se pudo construir un contexto cuantitativo de trading corto plazo."],
            supporting_metrics={},
            limitations=["No se obtuvieron datos suficientes del screener de momentum."],
            provenance=AnalysisProvenance(
                ai_provider="none", ai_model="deterministic", generated_at=generated_at
            ),
        )

    metrics = {
        "score": candidate.score,
        "classification": candidate.classification,
        "current_price": candidate.current_price,
        "momentum": candidate.momentum,
        "volatility": candidate.volatility,
        "rsi_14": candidate.rsi_14,
        "ema_9": candidate.ema_9,
        "ema_21": candidate.ema_21,
        "ema_signal": candidate.ema_signal,
        "bollinger_position": candidate.bollinger_position,
        "rvol": candidate.rvol,
        "rvol_signal": candidate.rvol_signal,
        "order_flow_signal": candidate.order_flow_signal,
        "bid_ask_ratio": getattr(candidate, "bid_ask_ratio", None),
        "bollinger_upper": getattr(candidate, "bollinger_upper", None),
        "bollinger_lower": getattr(candidate, "bollinger_lower", None),
        "short_interest": getattr(candidate, "short_interest", None),
        "short_interest_signal": getattr(candidate, "short_interest_signal", None),
        "days_to_cover": getattr(candidate, "days_to_cover", None),
        "put_call_ratio": getattr(candidate, "put_call_ratio", None),
        "put_call_signal": getattr(candidate, "put_call_signal", None),
        "implied_volatility": getattr(candidate, "implied_volatility", None),
        "iv_signal": getattr(candidate, "iv_signal", None),
        "sector_etf_correlation": getattr(candidate, "sector_etf_correlation", None),
        "sector_etf_ticker": getattr(candidate, "sector_etf_ticker", None),
        "sector_etf_momentum": getattr(candidate, "sector_etf_momentum", None),
        "recent_news_count": candidate.recent_news_count,
        "news_sentiment_score": candidate.news_sentiment_score,
        "news_sentiment_label": candidate.news_sentiment_label,
        "recent_news": candidate.recent_news_items or [],
        "suggested_entry_price": getattr(candidate, "suggested_entry_price", None),
        "suggested_exit_price": getattr(candidate, "suggested_exit_price", None),
        "suggested_stop_loss": getattr(candidate, "suggested_stop_loss", None),
    }
    return AnalysisResult(
        analysis_id=SHORT_TERM_TRADING_AGENT_ID,
        findings=[
            "Este bloque reúne evidencia técnica, liquidez, noticias y flujo actual para evaluar una operación de corto plazo.",
        ],
        supporting_metrics=metrics,
        limitations=[
            "La señal de trading es puntual: momentum, volumen y sentimiento actuales pueden revertirse sin previo aviso.",
            "La conclusión de trading debe considerar la fecha de los datos y la disponibilidad de una entrada ejecutable.",
        ],
        provenance=AnalysisProvenance(
            ai_provider="none", ai_model="deterministic", generated_at=generated_at
        ),
    )


def investigate(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: DataProvider | None = None,
) -> ResearchResult:
    """Ejecuta el flujo completo de investigación para `ticker`, sin que un
    fallo parcial (fuente de datos o proveedor de IA de un agente) detenga
    el resto del flujo.

    Ver el docstring del módulo, secciones "Manejo de fallos parciales
    (`investigate`)", "Inclusión del motor de tendencia en
    `investigate`" e "Inclusión del motor de noticias relevantes en
    `investigate`", para la explicación completa de las etapas
    (consulta+normalización, agentes por separado, motor de tendencia,
    motor de noticias relevantes, ensamblado) y de por qué un fallo en la
    primera etapa impide continuar (ningún agente tiene datos con los que
    trabajar) mientras que un fallo en un agente o en cualquiera de los
    dos motores no impide que los demás se ejecuten.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a investigar (ej. ``"AAPL"``).
    config:
        Configuración ya cargada, propagada a `fetch_and_normalize`, a
        cada agente de análisis, al motor de tendencia y al motor de
        noticias relevantes. Útil para pruebas, para no depender de un
        `config.local.toml` real en disco.
    provider:
        Proveedor de datos ya construido, propagado a
        `fetch_and_normalize`. Si además expone `fetch_historical` (o si
        no se indica ninguno), también se propaga al motor de evolución
        de ingresos y beneficios (ver "Inclusión del motor de tendencia
        en `investigate`" en el docstring del módulo); si no la expone,
        el motor de tendencia simplemente no se intenta para esta
        investigación.
    news_provider:
        Proveedor de noticias ya construido, propagado al motor de
        noticias relevantes. El motor de noticias relevantes se intenta
        si `news_provider` no es ``None``, o si `provider` (el de datos
        fundamentales) tampoco se indicó (uso real, sin proveedores de
        prueba); en cualquier otro caso, no se intenta.

    Returns
    -------
    ResearchResult
        - Si `fetch_and_normalize` falla (`DataProviderError` o
          `NormalizationError`): `analysis_results=[]` y un único
          `ResearchFailure(stage="data_provider", identifier=<ticker
          normalizado>, reason=<mensaje del error>)`.
        - Si la normalización tiene éxito: `analysis_results` contiene
          los resultados de los agentes/motores que sí completaron su
          análisis (salud financiera, valoración, evolución de
          ingresos/beneficios y noticias relevantes, cuando los
          proveedores lo permiten), en ese orden, y `failures` contiene
          un `ResearchFailure(stage="analysis_engine",
          identifier=<analysis_id>, ...)` por cada agente que falló
          (`PromptError`, `AgentProviderSelectionError` o
          `AIProviderError`), o un `ResearchFailure(stage="data_provider",
          identifier="trend_analysis"|"news_relevance", ...)` si el
          motor de tendencia o el de noticias relevantes falló
          (`DataProviderError` o `NormalizationError` al obtener/
          normalizar la serie histórica o las noticias, respectivamente).

    Notes
    -----
    Esta función nunca deja escapar `DataProviderError`,
    `NormalizationError`, `PromptError`, `AgentProviderSelectionError` ni
    `AIProviderError`: todas se capturan y se traducen a
    `ResearchFailure`. Otras excepciones (ej. `ConfigError` si no se
    puede cargar `config.local.toml` en absoluto) sí se propagan, ya que
    representan un problema de configuración del entorno, no un fallo
    parcial de una fuente o un agente concretos.
    """
    try:
        company_data, partial_normalization_failures = fetch_and_normalize_partial(
            ticker, config=config, provider=provider
        )
    except (DataProviderError, NormalizationError) as exc:
        failure = ResearchFailure(
            stage="data_provider",
            identifier=ticker.strip().upper() if ticker else ticker,
            reason=str(exc),
        )
        return assemble_research_result(ticker, [], failures=[failure])

    analysis_results: list[AnalysisResult] = []
    failures: list[ResearchFailure] = [
        ResearchFailure(
            stage="data_provider",
            identifier=(
                f"{section.strip().upper()}_NORMALIZATION"
                if section
                else ticker.strip().upper() if ticker else ticker
            ),
            reason=reason,
        )
        for section, reason in partial_normalization_failures
    ]

    # If neither financial statement nor market data could be
    # normalized, treat it as a data-provider level failure for this
    # ticker (no analysis can run without any data).
    if company_data.financial_statement is None and company_data.market_data is None:
        failure = ResearchFailure(
            stage="data_provider",
            identifier=ticker.strip().upper() if ticker else ticker,
            reason=(
                "No se pudo normalizar ningún dato imprescindible para "
                f"{ticker.strip().upper() if ticker else ticker}."
            ),
        )
        return assemble_research_result(
            ticker,
            [],
            failures=[failure, *failures],
        )

    # Run financial health only if we have a normalized financial statement.
    if company_data.financial_statement is not None:
        try:
            analysis_results.append(
                analyze_financial_health(company_data.financial_statement, config=config)
            )
        except (PromptError, AgentProviderSelectionError, AIProviderError) as exc:
            failures.append(
                ResearchFailure(
                    stage="analysis_engine",
                    identifier=FINANCIAL_HEALTH_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Run valuation only if we have both market data and financial statement.
    if company_data.market_data is not None and company_data.financial_statement is not None:
        try:
            analysis_results.append(
                analyze_valuation(
                    company_data.market_data,
                    company_data.financial_statement,
                    config=config,
                )
            )
        except (PromptError, AgentProviderSelectionError, AIProviderError) as exc:
            failures.append(
                ResearchFailure(
                    stage="analysis_engine",
                    identifier=VALUATION_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Motor de evolución de ingresos y beneficios (Fase 3): solo se intenta
    # si el proveedor inyectado expone `fetch_historical` (o si no se
    # inyectó ninguno, en cuyo caso `run_trend_analysis_engine` construye
    # su propio `FMPFundamentalsProvider` por defecto, el mismo proveedor
    # real ya usado para el resto del flujo). Un proveedor de prueba
    # mínimo que solo cumple el contrato `DataProvider.fetch` (sin
    # `fetch_historical`) no rompe `investigate`: simplemente no se
    # incluye ningún análisis de tendencia para esa investigación, sin
    # registrarlo como fallo (ver "Inclusión del motor de tendencia en
    # investigate" en el docstring del módulo). Si el proveedor sí
    # soporta series históricas pero la consulta o la normalización
    # fallan (serie histórica no disponible para el ticker, datos
    # incompletos), se captura como
    # `ResearchFailure(stage="data_provider", identifier="trend_analysis")`,
    # sin detener el resto del flujo ya ensamblado.
    if provider is None or hasattr(provider, "fetch_historical"):
        try:
            analysis_results.append(
                run_trend_analysis_engine(ticker, config=config, provider=provider)
            )
        except (DataProviderError, NormalizationError) as exc:
            failures.append(
                ResearchFailure(
                    stage="data_provider",
                    identifier=TREND_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Motor de escenarios a 1-2 años (Fase 8): determinístico, se intenta
    # bajo la misma condición que el motor de tendencia (proveedor con series
    # históricas o uso real). Un fallo de datos no detiene el resto del flujo.
    if provider is None or hasattr(provider, "fetch_historical"):
        try:
            analysis_results.append(
                run_scenarios_engine(ticker, config=config, provider=provider)
            )
        except (DataProviderError, NormalizationError) as exc:
            failures.append(
                ResearchFailure(
                    stage="data_provider",
                    identifier=SCENARIOS_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Motor de noticias relevantes (Fase 4): a diferencia del motor de
    # tendencia (que reutiliza el mismo `provider` de datos
    # fundamentales), este motor necesita un proveedor de un tipo
    # distinto (`FMPNewsProvider`, no `FMPFundamentalsProvider`), por lo
    # que se controla con su propio parámetro, `news_provider`. Se
    # intenta si se inyectó explícitamente un `news_provider`, o si no
    # se inyectó ningún `provider` de datos fundamentales (uso real, sin
    # proveedores de prueba), en cuyo caso `run_news_relevance_engine`
    # construye su propio `FMPNewsProvider` real por defecto (ver
    # "Inclusión del motor de noticias relevantes en investigate" en el
    # docstring del módulo). Un fallo al obtener o normalizar las
    # noticias (`DataProviderError`/`NormalizationError`) se captura y
    # se refleja como `ResearchFailure`, sin detener el resto del flujo.
    if provider is None or news_provider is not None:
        try:
            analysis_results.append(
                run_news_relevance_engine(
                    ticker, config=config, provider=news_provider
                )
            )
        except (DataProviderError, NormalizationError) as exc:
            failures.append(
                ResearchFailure(
                    stage="data_provider",
                    identifier=NEWS_RELEVANCE_AGENT_ID,
                    reason=str(exc),
                )
            )

    if provider is None:
        try:
            analysis_results.append(run_short_term_trading_engine(ticker))
        except Exception as exc:
            failures.append(
                ResearchFailure(
                    stage="data_provider",
                    identifier=SHORT_TERM_TRADING_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Lecturas por estrategia de inversión (Fase 6: value, growth,
    # calidad). "value"/"quality" reutilizan fetch_and_normalize, igual
    # que salud financiera/valoración, sin ninguna capacidad especial
    # del proveedor; por eso solo se intentan cuando no se inyectó un
    # `provider` de datos fundamentales de prueba (`provider is None`,
    # uso real), mismo criterio de "solo en uso real" ya aplicado al
    # motor de noticias relevantes. "growth" necesita series históricas
    # (`fetch_historical`), por lo que sigue la misma condición ya usada
    # por el motor de tendencia. Cada estrategia se intenta en su propio
    # try/except, capturando tanto los fallos de obtención/normalización
    # de datos (`DataProviderError`/`NormalizationError`, stage
    # "data_provider") como los del proveedor de IA
    # (`PromptError`/`AgentProviderSelectionError`/`AIProviderError`,
    # stage "analysis_engine"), sin detener el resto del flujo.
    strategy_exceptions = (
        DataProviderError,
        NormalizationError,
        PromptError,
        AgentProviderSelectionError,
        AIProviderError,
    )


    # Comparables: the deterministic relative-positioning engine is part of
    # the individual investigation and uses the same provider priority.
    if provider is None:
        try:
            analysis_results.append(
                run_comparables_engine(ticker, config=config, provider=provider)
            )
        except (DataProviderError, NormalizationError) as exc:
            failures.append(
                ResearchFailure(
                    stage="data_provider",
                    identifier=COMPARABLES_AGENT_ID,
                    reason=str(exc),
                )
            )
    def _strategy_failure_stage(exc: Exception) -> str:
        if isinstance(exc, (DataProviderError, NormalizationError)):
            return "data_provider"
        return "analysis_engine"

    if provider is None:
        try:
            analysis_results.append(
                run_value_engine(ticker, config=config, provider=provider)
            )
        except strategy_exceptions as exc:
            failures.append(
                ResearchFailure(
                    stage=_strategy_failure_stage(exc),
                    identifier=VALUE_AGENT_ID,
                    reason=str(exc),
                )
            )

        try:
            analysis_results.append(
                run_quality_engine(ticker, config=config, provider=provider)
            )
        except strategy_exceptions as exc:
            failures.append(
                ResearchFailure(
                    stage=_strategy_failure_stage(exc),
                    identifier=QUALITY_AGENT_ID,
                    reason=str(exc),
                )
            )

    if provider is None or hasattr(provider, "fetch_historical"):
        try:
            analysis_results.append(
                run_growth_engine(ticker, config=config, provider=provider)
            )
        except strategy_exceptions as exc:
            failures.append(
                ResearchFailure(
                    stage=_strategy_failure_stage(exc),
                    identifier=GROWTH_AGENT_ID,
                    reason=str(exc),
                )
            )

    # Calcular estadísticas de precio (capa informativa, no modifica scores)
    price_statistics = None
    try:
        from investmentops.analysis_engines.price_statistics import calculate_price_statistics

        price_statistics = calculate_price_statistics(
            ticker, years=PORTFOLIO_PRICE_HISTORY_YEARS
        )
    except Exception:
        # Si falla el cálculo de estadísticas, no romper el flujo
        pass

    result = assemble_research_result(
        ticker, analysis_results, failures=failures, price_statistics=price_statistics
    )
    if provider is None:
        try:
            summary = run_research_summary_engine(result, config=config)
            result = assemble_research_result(
                ticker,
                [*result.analysis_results, summary],
                failures=result.failures,
                price_statistics=result.price_statistics,
                generated_at=result.generated_at,
            )
        except (PromptError, AgentProviderSelectionError, AIProviderError) as exc:
            failures.append(
                ResearchFailure(
                    stage="analysis_engine",
                    identifier=RESEARCH_SUMMARY_AGENT_ID,
                    reason=str(exc),
                )
            )
            result = assemble_research_result(
                ticker,
                result.analysis_results,
                failures=failures,
                price_statistics=price_statistics,
                generated_at=result.generated_at,
            )
    return result


def generate_reports(
    result: ResearchResult,
    *,
    output_dir: str | Path | None = None,
    config: dict[str, Any] | None = None,
    formats: Sequence[str] | None = None,
    concise: bool = False,
) -> list[Path]:
    """Genera y guarda los reportes de un `ResearchResult`, en el/los
    formato(s) solicitado(s).

    Reutiliza, sin modificarlas, las funciones ya implementadas en Fase 2
    (`investmentops.reports`): `render_markdown`/`save_markdown_report` y
    `render_html`/`save_html_report`. Esta función es solo el punto de
    conexión entre el orquestador y los generadores de reporte ya
    existentes (ver docstring del módulo, "Generación de reportes").

    Parameters
    ----------
    result:
        El `ResearchResult` ya ensamblado (típicamente la salida de
        `investigate(...)`), a partir del cual se renderizan los reportes.
    output_dir:
        Ruta al directorio donde guardar los reportes. Si no se indica,
        cada generador la resuelve por su cuenta desde `config.local.toml`
        (sección `[output].output_dir`, ver CONFIGURATION.md), igual
        criterio ya usado por `save_markdown_report`/`save_html_report`.
    config:
        Configuración ya cargada, propagada a los generadores que se
        invoquen. Útil para pruebas, para no depender de un
        `config.local.toml` real en disco.
    formats:
        Qué formato(s) generar: cualquier subconjunto no vacío de
        ``{"markdown", "html"}``. Si no se indica (``None``, valor por
        defecto), se generan **ambos**, preservando el comportamiento
        histórico de esta función. El orden de la lista devuelta siempre
        es `[markdown_path, html_path]` cuando ambos formatos están
        presentes, sin importar el orden en que aparezcan en `formats`.

    Returns
    -------
    list[Path]
        Las rutas de los archivos escritos, uno por formato solicitado,
        en el orden fijo `[markdown_path, html_path]` cuando ambos se
        piden (o una lista de un solo elemento si solo se pide uno).

    Raises
    ------
    ValueError
        Si `formats` es una secuencia vacía, o si contiene algún valor
        que no sea `"markdown"` ni `"html"`.
    ReportError
        Si el ticker de `result.company` está vacío, o si ocurre un
        fallo de E/S al crear el directorio de salida o al escribir
        alguno de los archivos (ver
        `investmentops.reports.markdown.ReportError`).
    ConfigError
        Si `output_dir` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    selected_formats = tuple(formats) if formats is not None else ALL_REPORT_FORMATS

    if not selected_formats:
        raise ValueError(
            "Debe indicarse al menos un formato de reporte "
            f"(valores admitidos: {', '.join(ALL_REPORT_FORMATS)})."
        )

    unknown_formats = sorted(set(selected_formats) - set(ALL_REPORT_FORMATS))
    if unknown_formats:
        raise ValueError(
            f"Formato(s) de reporte desconocido(s): {unknown_formats}. "
            f"Valores admitidos: {', '.join(ALL_REPORT_FORMATS)}."
        )

    ticker = result.company.ticker
    paths: list[Path] = []

    if "markdown" in selected_formats:
        markdown_content = render_markdown(result, concise=concise)
        paths.append(
            save_markdown_report(ticker, markdown_content, output_dir=output_dir, config=config)
        )

    if "html" in selected_formats:
        html_content = render_html(result, concise=concise)
        paths.append(
            save_html_report(ticker, html_content, output_dir=output_dir, config=config)
        )

    return paths


def investigate_and_generate_reports(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: FMPNewsProvider | None = None,
    output_dir: str | Path | None = None,
    formats: Sequence[str] | None = None,
    concise: bool = True,
) -> tuple[ResearchResult, list[Path]]:
    """Ejecuta `investigate(...)` y genera+guarda sus reportes.

    Función de conveniencia que encadena `investigate(ticker, ...)` con
    `generate_reports(result, ...)`, pensada para que la use la CLI (ver
    `investmentops.cli.dispatch`). No modifica el comportamiento de
    `investigate(...)` en sí mismo: quien ya depende de esa función (ej.
    otras llamadas a `investigate` en este mismo módulo) sigue recibiendo
    únicamente un `ResearchResult`, sin efectos secundarios de E/S.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a investigar, propagado tal cual a
        `investigate(...)`.
    config:
        Configuración ya cargada, propagada tanto a `investigate(...)`
        como a `generate_reports(...)`.
    provider:
        Proveedor de datos ya construido, propagado a `investigate(...)`.
    news_provider:
        Proveedor de noticias ya construido, propagado a
        `investigate(...)` (ver "Inclusión del motor de noticias
        relevantes en `investigate`" en el docstring del módulo).
    output_dir:
        Ruta al directorio donde guardar los reportes, propagada a
        `generate_reports(...)`.
    formats:
        Qué formato(s) generar, propagado tal cual a `generate_reports(...)`
        (ver ese docstring). Si no se indica, se generan ambos formatos
        (comportamiento histórico, sin cambios para llamadores existentes).

    Returns
    -------
    tuple[ResearchResult, list[Path]]
        El `ResearchResult` ensamblado (incluyendo cualquier
        `ResearchFailure` parcial, ver `investigate`) y las rutas de los
        reportes generados a partir de él (ver `generate_reports`).

    Raises
    ------
    ValueError, ReportError, ConfigError
        Ver `generate_reports`. `investigate(...)` en sí mismo no deja
        escapar `DataProviderError`, `NormalizationError`, `PromptError`,
        `AgentProviderSelectionError` ni `AIProviderError` (ver su propio
        docstring).
    """
    result = investigate(
        ticker, config=config, provider=provider, news_provider=news_provider
    )
    report_paths = generate_reports(
        result, output_dir=output_dir, config=config, formats=formats, concise=concise
    )
    return result, report_paths


def investigate_and_generate_reports_with_run_result(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: FMPNewsProvider | None = None,
    output_dir: str | Path | None = None,
    formats: Sequence[str] | None = None,
    concise: bool = True,
    save_json: bool = False,
    run_id: str | None = None,
) -> tuple[ResearchResult, list[Path], RunResult]:
    """Ejecuta `investigate_and_generate_reports` y registra un `RunResult`.

    Fase 2 del plan `PLAN_ACCION.md`: devuelve el resultado y las rutas de
    reporte sin cambios, más el `RunResult` construido (con `changes` frente
    a la ejecución previa). Si `save_json` es verdadero, además lo persiste
    en `<output_dir>/runs/<run_id>.json`. No modifica
    `investigate_and_generate_reports` ni `investigate`.
    """
    started_at = datetime.now(timezone.utc)
    result, report_paths = investigate_and_generate_reports(
        ticker,
        config=config,
        provider=provider,
        news_provider=news_provider,
        output_dir=output_dir,
        formats=formats,
        concise=concise,
    )
    finished_at = datetime.now(timezone.utc)

    resolved_output_dir = (
        output_dir
        or ((config or {}).get("output") or {}).get("output_dir")
        or "reports"
    )

    items = [
        {
            "ticker": ticker.strip().upper() if ticker else ticker,
            "analyses": sorted(
                analysis.analysis_id for analysis in result.analysis_results
            ),
            "failure_count": len(result.failures),
        }
    ]
    limitations = [failure.reason for failure in result.failures]

    run = build_run_result(
        command="investigate",
        items=items,
        limitations=limitations,
        report_paths=report_paths,
        started_at=started_at,
        finished_at=finished_at,
        output_dir=resolved_output_dir,
        run_id=run_id,
    )
    if save_json:
        save_run_result(run, resolved_output_dir)
    return result, report_paths, run
# --- Bloque nuevo, insertado al final del archivo, después de
#     investigate_and_generate_reports ---


@dataclass(frozen=True)
class ComparisonResult:
    """Resultado de comparar dos o más empresas (`investmentops.cli`,
    subcomando `compare`, ver `investmentops/cli/COMPARE_CLI.md`).

    Cubre la tarea "Implementar en el orquestador la función que ejecuta
    la investigación de cada empresa involucrada en una comparación y
    ensambla sus resultados individuales en un resultado comparativo,
    reutilizando el flujo de investigación ya existente" (TASKS.md, Fase
    5, "Orquestador y CLI").

    Es, deliberadamente, un contenedor simple: una lista de
    `ResearchResult` (uno por empresa, cada uno ya producido por
    `investigate(...)` sin modificarla), sin ningún cálculo comparativo
    adicional en esta tarea (eso corresponde al motor de posicionamiento
    relativo, `investmentops.analysis_engines.comparables`, ya
    implementado por separado en la sección "Motor de análisis:
    posicionamiento relativo" de esta misma fase, y todavía no conectado
    con este flujo de `compare`). No se define en
    `investmentops.core.research_result` junto a `ResearchResult`/
    `ResearchFailure`: a diferencia de esos dos tipos (definidos en la
    tarea "Contratos e interfaces" de la Fase 1, como parte del modelo de
    dominio interno que consumen los generadores de reportes), este tipo
    es una agregación puntual del *orquestador* para un flujo de CLI
    concreto (`compare`), mismo criterio de ubicación ya aplicado a
    `NormalizedCompanyData`/`PeerMetrics` (también definidos aquí, en
    `investmentops.core.orchestrator`, no en `investmentops.core.research_result`).

    Attributes
    ----------
    tickers:
        Los tickers solicitados, en el mismo orden recibido (sin
        normalizar ni deduplicar: mismo criterio ya aplicado por la CLI
        en `COMPARE_CLI.md`, "Sin normalización ni deduplicación de
        tickers en esta capa").
    results:
        Un `ResearchResult` por cada ticker de `tickers`, en el mismo
        orden, cada uno producido de forma independiente por
        `investigate(...)`. Un ticker inválido o sin datos no detiene la
        comparación de los demás: su propio `ResearchResult` refleja el
        fallo parcial correspondiente en su campo `failures`, tal como
        ya garantiza `investigate` para una investigación individual.
    """

    tickers: Sequence[str]
    results: Sequence[ResearchResult]


def compare(
    tickers: Sequence[str],
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: FMPNewsProvider | None = None,
) -> ComparisonResult:
    """Investiga cada empresa de `tickers` y ensambla un resultado comparativo.

    Reutiliza, sin modificarla, `investigate(ticker, ...)` (ver su propio
    docstring para el detalle completo de su manejo de fallos parciales)
    una vez por cada ticker de `tickers`, en el mismo orden recibido, y
    agrupa los `ResearchResult` obtenidos en un `ComparisonResult`.

    No introduce ningún manejo de fallos adicional: como `investigate`
    nunca deja escapar `DataProviderError`, `NormalizationError`,
    `PromptError`, `AgentProviderSelectionError` ni `AIProviderError` (los
    traduce a `ResearchFailure` dentro del propio `ResearchResult` de esa
    empresa), un ticker problemático no impide que se investiguen los
    demás: su `ResearchResult` individual simplemente refleja sus propios
    `failures`, visibles luego en `ComparisonResult.results`.

    Esta función no calcula ningún posicionamiento relativo entre las
    empresas comparadas (eso ya vive, por separado, en
    `investmentops.analysis_engines.comparables`/`run_comparables_engine`,
    de la sección "Motor de análisis: posicionamiento relativo" de esta
    misma fase): `compare` solo ejecuta el flujo de investigación
    completo para cada empresa involucrada, reutilizándolo tal cual.

    Parameters
    ----------
    tickers:
        Los tickers de las empresas a comparar (ej. ``["AAPL", "MSFT"]``),
        tal como los entrega la CLI (`investmentops.cli.parse_args`,
        subcomando `compare`, ya validado como mínimo dos tickers no
        vacíos, pero sin normalizar). No se exige aquí ningún mínimo:
        esa validación ya ocurrió en la capa CLI; esta función acepta
        cualquier secuencia no vacía de tickers.
    config:
        Configuración ya cargada, propagada tal cual a cada llamada de
        `investigate(...)`. Útil para pruebas, para no depender de un
        `config.local.toml` real en disco.
    provider:
        Proveedor de datos ya construido, propagado tal cual a cada
        llamada de `investigate(...)`.
    news_provider:
        Proveedor de noticias ya construido, propagado tal cual a cada
        llamada de `investigate(...)` (ver "Inclusión del motor de
        noticias relevantes en `investigate`" en el docstring del
        módulo).

    Returns
    -------
    ComparisonResult
        `tickers` (los mismos recibidos, en el mismo orden) y `results`
        (un `ResearchResult` por ticker, en ese mismo orden).

    Raises
    ------
    ConfigError
        Si algún proveedor no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml` (ver `investigate`).
    """
    results = [
        investigate(ticker, config=config, provider=provider, news_provider=news_provider)
        for ticker in tickers
    ]

    return ComparisonResult(tickers=list(tickers), results=results)


def generate_comparison_reports(
    comparison_result: ComparisonResult,
    *,
    output_dir: str | Path | None = None,
    config: dict[str, Any] | None = None,
    formats: Sequence[str] | None = None,
) -> list[Path]:
    """Genera y guarda reportes de comparación para un `ComparisonResult`.

    Reutiliza los renderers de comparación ya implementados en
    `investmentops.reports` y guarda cada archivo con un nombre derivado
    de los tickers comparados, manteniendo la convención de salida ya
    usada por la CLI (`markdown`/`html` cuando se solicita ambos).
    """
    selected_formats = tuple(formats) if formats is not None else ALL_REPORT_FORMATS

    if not selected_formats:
        raise ValueError(
            "Debe indicarse al menos un formato de reporte "
            f"(valores admitidos: {', '.join(ALL_REPORT_FORMATS)})."
        )

    unknown_formats = sorted(set(selected_formats) - set(ALL_REPORT_FORMATS))
    if unknown_formats:
        raise ValueError(
            f"Formato(s) de reporte desconocido(s): {unknown_formats}. "
            f"Valores admitidos: {', '.join(ALL_REPORT_FORMATS)}."
        )

    filename_stem = "COMPARE_" + "_".join(c.strip().upper() for c in comparison_result.tickers)
    paths: list[Path] = []

    if "markdown" in selected_formats:
        markdown_content = render_markdown_comparison(
            comparison_result.tickers, comparison_result.results
        )
        paths.append(
            save_markdown_report(
                filename_stem,
                markdown_content,
                output_dir=output_dir,
                config=config,
            )
        )

    if "html" in selected_formats:
        html_content = render_html_comparison(
            comparison_result.tickers, comparison_result.results
        )
        paths.append(
            save_html_report(
                filename_stem,
                html_content,
                output_dir=output_dir,
                config=config,
            )
        )

    return paths


def compare_and_generate_reports(
    tickers: Sequence[str],
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: FMPNewsProvider | None = None,
    output_dir: str | Path | None = None,
    formats: Sequence[str] | None = None,
) -> tuple[ComparisonResult, list[Path]]:
    """Ejecuta `compare(...)` y genera+guarda sus reportes de comparación."""
    comparison_result = compare(
        tickers,
        config=config,
        provider=provider,
        news_provider=news_provider,
    )
    report_paths = generate_comparison_reports(
        comparison_result,
        output_dir=output_dir,
        config=config,
        formats=formats,
    )
    return comparison_result, report_paths


@dataclass(frozen=True)
class WatchlistRunResult:
    """Resultado de re-investigar todas las empresas de la watchlist local
    de una sola vez (`investmentops.cli`, subcomando `watchlist run`, ver
    `investmentops/cli/WATCHLIST_RUN_CLI.md`).

    Cubre las tareas "Implementar ese comando, reutilizando el orquestador
    existente para cada ticker de la lista" (Fase 8) e "Implementar ese
    comando reutilizando el flujo de la Fase 8, incorporando la detección
    de cambios" (Fase 9, "Orquestador y CLI"), sobre la decisión ya
    documentada en `investmentops/cli/AUTOMATED_RUN_CLI.md`: no se
    introduce ningún comando ni flag nuevo — `watchlist run` se extiende
    para incorporar, por cada ticker, la comparación contra el histórico
    cacheado (`investmentops.core.change_detection.detect_changes`/
    `mark_changes`, Fase 9, ya implementados) antes de sobrescribir ese
    histórico.

    Para cada ticker, en orden: (1) se obtienen los datos normalizados
    actuales (`FinancialStatement`/`MarketData` vía `fetch_and_normalize`,
    `News` vía `fetch_and_normalize_news`), sin detener la ejecución si
    alguno falla (`DataProviderError`/`NormalizationError` se tratan como
    "sin dato disponible para comparar", no como fallo de todo el
    comando); (2) se comparan esos datos contra el histórico cacheado
    (`detect_changes`) y se traduce el resultado a un resumen legible
    (`mark_changes`); (3) los datos obtenidos con éxito se guardan en la
    caché local (`save_financial_statement`/`save_market_data`/
    `save_news`), de forma que la próxima ejecución tenga con qué
    comparar; (4) se ejecuta `investigate_and_generate_reports` tal cual
    ya existía en la Fase 8, sin modificarla.

    Nota de implementación: esto implica que los datos normalizados de
    cada ticker se consultan dos veces (una para la detección de
    cambios, otra dentro de `investigate`), ya que `investigate(...)` no
    expone los datos normalizados que consume internamente. Se acepta
    esta duplicación en vez de modificar el contrato de `investigate`
    (que ya usan múltiples piezas del sistema): es preferible a un
    cambio de mayor alcance no pedido por esta tarea.

    Attributes
    ----------
    tickers:
        Los tickers de la watchlist en el momento de la ejecución (ver
        `investmentops.data_layer.watchlist.list_watchlist`), en su mismo
        orden de inserción. Lista vacía si la watchlist no tiene ninguna
        empresa.
    results:
        Un `ResearchResult` por cada ticker de `tickers`, en el mismo
        orden, cada uno producido de forma independiente por
        `investigate_and_generate_reports`. Un ticker con datos
        incompletos o sin datos no detiene la re-investigación de los
        demás: su propio `ResearchResult` refleja el fallo parcial
        correspondiente en su campo `failures`.
    report_paths:
        Las rutas de los reportes generados para cada ticker (mismo
        orden que `tickers`/`results`), una lista por empresa.
    change_summaries:
        Un `ChangeSummary` (ver `investmentops.core.change_detection`)
        por cada ticker, en el mismo orden, con el resumen de qué cambió
        desde la última ejecución (noticias nuevas, variación de
        valoración relevante), o la ausencia explícita de cambios/base de
        comparación.
    """

    tickers: Sequence[str]
    results: Sequence[ResearchResult]
    report_paths: Sequence[list[Path]]
    change_summaries: Sequence[ChangeSummary]


@dataclass(frozen=True)
class PortfolioRecommendation:
    """Conclusión sintetizada de un universo de empresas.

    El resultado conserva una recomendación agregada (buy/hold/sell), un
    ranking de los candidatos más atractivos y un resumen final que el
    usuario puede consultar directamente desde la CLI o reutilizar para
    otro canal de salida.

    La nueva propiedad `shortlist_evidence` deja un registro explícito,
    por ticker, con las puntuaciones por categoría y las evidencias
    deterministas que sustentan el shortlist antes de llegar al resumen
    de IA. Esto permite producir un artefacto independiente de análisis
    sin mezclar los hallazgos detallados con la síntesis ejecutiva.
    """

    portfolio_tickers: Sequence[str]
    ranked_candidates: Sequence[tuple[str, float]]
    recommendation: str
    rationale: str
    cash: float = 0.0
    risk_profile: str = "balanced"
    holdings_tickers: Sequence[str] = ()
    ai_summary: str | None = None
    report_path: Path | None = None
    actions: Sequence[PortfolioAction] = ()
    shortlist_evidence: Sequence[dict[str, Any]] = ()


@dataclass(frozen=True)
class PortfolioAction:
    """Acción sugerida para un ticker dentro del portafolio o universo."""

    ticker: str
    held_shares: float | None = None
    average_cost: float | None = None
    market_value: float | None = None
    unrealized_pnl: float | None = None
    unrealized_pnl_pct: float | None = None
    action: str = ""
    current_price: float | None = None
    target_price: float | None = None
    buy_price: float | None = None
    sell_price: float | None = None
    suggested_shares: int | None = None
    reason: str = ""
    price_statistics: Any = None
    allocation_value: float | None = None


def _risk_defaults(risk_profile: str) -> tuple[float, float]:
    profile = risk_profile.strip().lower()
    if profile == "conservative":
        return 0.08, 0.25
    if profile == "aggressive":
        return 0.18, 0.05
    return 0.12, 0.15


def _portfolio_config_section(
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if config is not None:
        cfg = config
    else:
        try:
            cfg = load_config()
        except ConfigError:
            cfg = {}
    return dict(cfg.get("portfolio", {}) or {})


def _portfolio_candidate_percent(
    config: dict[str, Any] | None = None,
) -> float:
    portfolio_cfg = _portfolio_config_section(config)
    pct = float(portfolio_cfg.get("candidate_percent", portfolio_cfg.get("universe_slice_pct", 0.15)) or 0.15)
    return max(0.0, min(1.0, pct))


def _calculate_portfolio_prefilter_size(
    total_tickers: int,
    *,
    config: dict[str, Any] | None = None,
) -> int:
    if total_tickers <= 0:
        return 0

    portfolio_cfg = _portfolio_config_section(config)
    pct = _portfolio_candidate_percent(config)
    minimum = int(portfolio_cfg.get("candidate_min", portfolio_cfg.get("universe_slice_min", 30)) or 30)
    maximum = int(portfolio_cfg.get("candidate_max", portfolio_cfg.get("universe_slice_max", 30)) or 30)

    size = int(total_tickers * pct)
    size = max(size, minimum)
    size = min(size, maximum)
    return min(size, total_tickers)


def _safe_portfolio_metric(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            normalized = float(value)
        except (TypeError, ValueError):
            return None
        return normalized if isfinite(normalized) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            normalized = float(text)
        except ValueError:
            return None
        return normalized if isfinite(normalized) else None
    return None


def _is_price_entry_ok(metrics: dict[str, Any] | None) -> bool:
    """Determina si la calidad de entrada es aceptable según métricas de precio.

    Reglas simples:
    - Si `current_percentile` >= 90 => no OK
    - Si `position_classification` indica EXPENSIVE/VERY_EXPENSIVE => no OK
    - Si existe `valuation_score` y es muy bajo (<0.15) => no OK

    Devuelve True si no hay señales de sobrevaloración claras.
    """
    if not metrics:
        return True
    try:
        cp = metrics.get("current_percentile")
        if isinstance(cp, (int, float)) and cp >= 90:
            return False
        pc = metrics.get("position_classification")
        if isinstance(pc, str) and pc.upper() in ("VERY_EXPENSIVE", "EXPENSIVE"):
            return False
        val = metrics.get("valuation_score") if metrics is not None else None
        if val is None:
            val = metrics.get("valuation") if metrics is not None else None
        if val is not None:
            try:
                if float(val) < 0.15:
                    return False
            except Exception:
                pass
    except Exception:
        return True
    return True


def _portfolio_metric_from_info(metrics: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        if key in metrics:
            value = _safe_portfolio_metric(metrics[key])
            if value is not None:
                return value
    return None


def _build_portfolio_category_scores(
    entry: DiscoveryEntry,
    normalized: NormalizedCompanyData | None = None,
) -> dict[str, float]:
    metrics = entry.metrics or {}
    if metrics.get("growth_score") is not None and metrics.get("valuation_score") is not None:
        required_metrics = (
            metrics.get("current_price"),
            metrics.get("growth_score"),
            metrics.get("valuation_score"),
            metrics.get("quality_score"),
            metrics.get("momentum_score"),
            metrics.get("consistency_score"),
            metrics.get("revenue"),
            metrics.get("net_income"),
        )
        current_price = _safe_portfolio_metric(metrics.get("current_price"))
        target_price = _safe_portfolio_metric(
            metrics.get("target_mean_price") or metrics.get("target_price")
        )
        target_upside = None
        if current_price is not None and current_price > 0 and target_price is not None:
            target_upside = (target_price / current_price) - 1.0
        backtest_return = _safe_portfolio_metric(getattr(entry, "backtest_return", None))
        expected_returns = [value for value in (target_upside, backtest_return) if value is not None]
        expected_return = (
            max(0.0, min(1.0, (sum(expected_returns) / len(expected_returns) + 0.20) / 0.70))
            if expected_returns
            else 0.5
        )
        risk_score = _safe_portfolio_metric(metrics.get("risk_score"))
        consistency_score = _safe_portfolio_metric(metrics.get("consistency_score"))
        return {
            "momentum": _safe_portfolio_metric(metrics.get("momentum_score")) or 0.0,
            "valuation": _safe_portfolio_metric(metrics.get("valuation_score")) or 0.0,
            "growth": _safe_portfolio_metric(metrics.get("growth_score")) or 0.0,
            "quality": _safe_portfolio_metric(metrics.get("quality_score")) or 0.0,
            "risk": risk_score if risk_score is not None else 0.5,
            "dividend": _safe_portfolio_metric(metrics.get("dividend_score")) or 0.0,
            "consistency": consistency_score if consistency_score is not None else 0.5,  # Neutral cuando no hay datos
            "expected_return": expected_return,
            "data_quality": sum(value is not None for value in required_metrics) / len(required_metrics),
        }
    market_data = normalized.market_data if normalized is not None else None
    statement = normalized.financial_statement if normalized is not None else None

    momentum_90d = _safe_portfolio_metric(metrics.get("momentum_90d"))
    momentum_30d = _safe_portfolio_metric(metrics.get("momentum_30d"))
    momentum_7d = _safe_portfolio_metric(metrics.get("momentum_7d"))
    score_based = _safe_portfolio_metric(entry.score) or 0.0

    # momentum_90d/30d for long-term trend (primary ranking factor), momentum_7d for timing (used in prompt)
    momentum_value = (
        momentum_90d
        if momentum_90d is not None
        else momentum_30d
        if momentum_30d is not None
        else momentum_7d
        if momentum_7d is not None
        else score_based
    )
    momentum_score = max(0.0, min(1.0, (momentum_value + 0.25) / 0.50))

    volume_spike = _safe_portfolio_metric(metrics.get("volume_spike"))
    if volume_spike is not None:
        volume_score = max(0.0, min(1.0, (volume_spike - 1.0) / 0.50))
        momentum_score = max(momentum_score, 0.65 * momentum_score + 0.35 * volume_score)

    forward_pe = _portfolio_metric_from_info(
        metrics,
        "forward_pe",
        "forwardPE",
    ) or _portfolio_metric_from_info(
        market_data.multiples if market_data is not None else {},
        "forward_pe",
        "forwardPE",
    )
    price_to_book = _portfolio_metric_from_info(
        metrics,
        "price_to_book",
        "priceToBook",
        "pb",
    ) or _portfolio_metric_from_info(
        market_data.multiples if market_data is not None else {},
        "price_to_book",
        "priceToBook",
        "pb",
    )
    pe = None
    ps = None
    if market_data is not None and statement is not None:
        if statement.net_income > 0 and market_data.market_cap > 0:
            pe = market_data.market_cap / statement.net_income
        if statement.revenue > 0 and market_data.market_cap > 0:
            ps = market_data.market_cap / statement.revenue

    valuation_components: list[float] = []
    if forward_pe is not None and forward_pe > 0:
        valuation_components.append(1.0 / (1.0 + forward_pe))
    if price_to_book is not None and price_to_book > 0:
        valuation_components.append(1.0 / (1.0 + price_to_book))
    if pe is not None and pe > 0:
        valuation_components.append(1.0 / (1.0 + pe))
    if ps is not None and ps > 0:
        valuation_components.append(1.0 / (1.0 + ps))
    valuation_score = (
        sum(valuation_components) / len(valuation_components)
        if valuation_components
        else 0.5
    )

    earnings_growth = _portfolio_metric_from_info(
        metrics,
        "earnings_quarterly_growth",
        "earningsQuarterlyGrowth",
        "revenue_growth_annual",
    )
    if earnings_growth is None:
        earnings_growth = _portfolio_metric_from_info(
            market_data.multiples if market_data is not None else {},
            "earnings_quarterly_growth",
            "earningsQuarterlyGrowth",
        )
    growth_score = _normalize_growth_rate(earnings_growth)
    dividend_yield = _portfolio_metric_from_info(
        metrics,
        "dividend_yield",
        "dividendYield",
        "trailingAnnualDividendYield",
        "trailing_annual_dividend_yield",
    )
    if dividend_yield is None:
        dividend_yield = _portfolio_metric_from_info(
            market_data.multiples if market_data is not None else {},
            "dividend_yield",
            "dividendYield",
            "trailingAnnualDividendYield",
            "trailing_annual_dividend_yield",
        )
    dividend_score = (
        max(0.0, min(1.0, dividend_yield / 0.08))
        if dividend_yield is not None
        else 0.0
    )

    current_price = _safe_portfolio_metric(metrics.get("current_price"))
    target_price = _safe_portfolio_metric(metrics.get("target_mean_price") or metrics.get("target_price"))
    target_upside = None
    if current_price and current_price > 0 and target_price is not None:
        target_upside = (target_price / current_price) - 1.0
    backtest_return = _safe_portfolio_metric(getattr(entry, "backtest_return", None))
    expected_return_values = [value for value in (target_upside, backtest_return) if value is not None]
    expected_return = (
        max(0.0, min(1.0, (sum(expected_return_values) / len(expected_return_values) + 0.20) / 0.70))
        if expected_return_values
        else 0.5
    )

    net_margin_score = 0.0
    debt_score = 0.0
    if statement is not None and statement.revenue != 0:
        net_margin = statement.net_income / statement.revenue
        debt_to_revenue = statement.debt / statement.revenue
        net_margin_score = max(0.0, min(1.0, (net_margin + 0.15) / 0.30))
        debt_score = max(0.0, min(1.0, 1.0 - min(debt_to_revenue, 3.0) / 3.0))
    quality_components: list[float] = [value for value in (net_margin_score, debt_score) if value is not None]
    quality_score = (
        sum(quality_components) / len(quality_components)
        if quality_components
        else 0.5
    )

    revenue_value = (
        statement.revenue if statement is not None else _safe_portfolio_metric(metrics.get("revenue"))
    )
    net_income_value = (
        statement.net_income if statement is not None else _safe_portfolio_metric(metrics.get("net_income"))
    )
    debt_value = (
        statement.debt if statement is not None else _safe_portfolio_metric(metrics.get("debt"))
    )
    data_quality_fields = (
        current_price,
        target_price,
        forward_pe or price_to_book or pe or ps,
        earnings_growth,
        revenue_value,
        net_income_value,
        debt_value,
        momentum_value,
        metrics.get("consistency_score"),
        metrics.get("volatility") or metrics.get("beta"),
    )
    data_quality = sum(value is not None for value in data_quality_fields) / len(data_quality_fields)

    beta = _portfolio_metric_from_info(
        market_data.multiples if market_data is not None else {},
        "beta",
    )
    if beta is None and statement is not None and statement.revenue != 0:
        debt_to_revenue = statement.debt / statement.revenue
        beta_score = max(0.0, min(1.0, 1.0 - min(debt_to_revenue, 3.0) / 3.0))
        risk_score = beta_score
    elif beta is not None:
        risk_score = max(0.0, min(1.0, 1.0 - min(beta, 3.0) / 3.0))
    else:
        risk_score = 0.5

    # REMOVED: market_cap bias in quality_score - now evaluates companies impartially regardless of size
    # if market_data is not None and market_data.market_cap > 0:
    #     market_cap_score = max(0.0, min(1.0, (market_data.market_cap / 1_000_000_000.0) / 100.0))
    #     quality_score = min(1.0, quality_score + 0.10 * market_cap_score)

    consistency_value = _safe_portfolio_metric(metrics.get("consistency_score"))
    return {
        "momentum": momentum_score,
        "valuation": valuation_score,
        "growth": growth_score,
        "dividend": dividend_score,
        "quality": quality_score,
        "risk": risk_score,
        "consistency": consistency_value if consistency_value is not None else 0.5,
        "expected_return": expected_return,
        "data_quality": data_quality,
    }


def _format_numeric_usd(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and isfinite(float(value)):
        return f"{float(value):.2f}"
    return None


def _build_portfolio_shortlist_evidence(
    selected: Sequence[DiscoveryEntry],
    normalized_candidates: dict[str, tuple[NormalizedCompanyData | None, list[tuple[str, str]]]],
) -> list[dict[str, Any]]:
    evidence_entries: list[dict[str, Any]] = []
    for entry in selected:
        normalized, _ = normalized_candidates.get(entry.ticker, (None, []))
        category_scores = _build_portfolio_category_scores(entry, normalized)
        market_data = normalized.market_data if normalized is not None else None
        statement = normalized.financial_statement if normalized is not None else None
        metrics = entry.metrics or {}
        price = _safe_portfolio_metric(metrics.get("current_price"))
        market_cap_from_data = _safe_portfolio_metric(
            getattr(market_data, "market_cap", None)
        )
        market_cap_from_metrics = _safe_portfolio_metric(metrics.get("market_cap"))
        market_cap = market_cap_from_data or market_cap_from_metrics
        # Determine source: if from market_data, it's reported; otherwise use metrics source
        if market_cap_from_data is not None:
            market_cap_source = "reported"
        elif market_cap_from_metrics is not None:
            market_cap_source = metrics.get("market_cap_source", "reported")
        else:
            market_cap_source = "unavailable"
        revenue = _safe_portfolio_metric(
            getattr(statement, "revenue", None)
        ) or _safe_portfolio_metric(metrics.get("revenue"))
        net_income = _safe_portfolio_metric(
            getattr(statement, "net_income", None)
        ) or _safe_portfolio_metric(metrics.get("net_income"))
        debt = _safe_portfolio_metric(
            getattr(statement, "debt", None)
        ) or _safe_portfolio_metric(metrics.get("debt"))
        forward_pe = _portfolio_metric_from_info(metrics, "forward_pe", "forwardPE")
        if forward_pe is None and market_data is not None:
            forward_pe = _portfolio_metric_from_info(
                market_data.multiples if market_data is not None else {},
                "forward_pe",
                "forwardPE",
            )
        price_to_book = _portfolio_metric_from_info(metrics, "price_to_book", "priceToBook", "pb")
        if price_to_book is None and market_data is not None:
            price_to_book = _portfolio_metric_from_info(
                market_data.multiples if market_data is not None else {},
                "price_to_book",
                "priceToBook",
                "pb",
            )
        earnings_growth = _portfolio_metric_from_info(
            metrics,
            "earnings_quarterly_growth",
            "earningsQuarterlyGrowth",
            "revenue_growth_annual",
        )
        if earnings_growth is None and market_data is not None:
            earnings_growth = _portfolio_metric_from_info(
                market_data.multiples if market_data is not None else {},
                "earnings_quarterly_growth",
                "earningsQuarterlyGrowth",
            )
        dividend_yield = _portfolio_metric_from_info(
            metrics,
            "dividend_yield",
            "dividendYield",
            "trailingAnnualDividendYield",
            "trailing_annual_dividend_yield",
        )
        if dividend_yield is None and market_data is not None:
            dividend_yield = _portfolio_metric_from_info(
                market_data.multiples if market_data is not None else {},
                "dividend_yield",
                "dividendYield",
                "trailingAnnualDividendYield",
                "trailing_annual_dividend_yield",
            )
        
        # Agregar momentum y volume_spike desde metrics
        momentum_7d = _safe_portfolio_metric(metrics.get("momentum_7d"))
        momentum_30d = _safe_portfolio_metric(metrics.get("momentum_30d"))
        volume_spike = _safe_portfolio_metric(metrics.get("volume_spike"))
        
        # Agregar estimates de analistas (earnings, revenue) como complemento
        earnings_estimate = _safe_portfolio_metric(metrics.get("earnings_estimate"))
        revenue_estimate = _safe_portfolio_metric(metrics.get("revenue_estimate"))
        
        # Agregar momentum de expectativas de analistas (target price changes)
        target_upside_pct = _safe_portfolio_metric(metrics.get("target_upside_pct"))
        
        # Agregar nuevas métricas calculadas
        current_ratio = _safe_portfolio_metric(metrics.get("current_ratio"))
        liquidity_score = _safe_portfolio_metric(metrics.get("liquidity_score"))
        free_cashflow = _safe_portfolio_metric(metrics.get("free_cashflow"))
        operating_cashflow = _safe_portfolio_metric(metrics.get("operating_cashflow"))
        profit_margins = _safe_portfolio_metric(metrics.get("profit_margins"))
        operating_margins = _safe_portfolio_metric(metrics.get("operating_margins"))
        return_on_assets = _safe_portfolio_metric(metrics.get("return_on_assets"))
        quality_score = _safe_portfolio_metric(metrics.get("quality_score"))
        profitability_score = _safe_portfolio_metric(metrics.get("profitability_score"))
        consistency_score = _safe_portfolio_metric(metrics.get("consistency_score"))
        revenue_growth = _safe_portfolio_metric(metrics.get("revenue_growth"))
        if earnings_growth is None:
            earnings_growth = _safe_portfolio_metric(metrics.get("earnings_growth"))
        debt_to_equity = _safe_portfolio_metric(metrics.get("debt_to_equity"))
        institutional_percent = _safe_portfolio_metric(metrics.get("institutional_percent"))
        institutional_score = _safe_portfolio_metric(metrics.get("institutional_score"))
        price_to_sales = _safe_portfolio_metric(metrics.get("price_to_sales"))
        
        # Agregar métricas de price_statistics si están disponibles (solo datos útiles, NO señales binarias)
        recommended_buy_price = metrics.get("recommended_buy_price")
        recommended_sell_price = metrics.get("recommended_sell_price")
        current_percentile = metrics.get("current_percentile")
        position_classification = metrics.get("position_classification")
        volatility = metrics.get("volatility")
        drawdown = metrics.get("drawdown")
        
        # Agregar métricas adicionales para mejor análisis de la IA
        beta = _safe_portfolio_metric(metrics.get("beta"))
        gross_margin = _safe_portfolio_metric(metrics.get("gross_margin"))
        ebitda = _safe_portfolio_metric(metrics.get("ebitda"))
        ebitda_margin = _safe_portfolio_metric(metrics.get("ebitda_margin"))
        operating_income = _safe_portfolio_metric(metrics.get("operating_income"))
        book_value_per_share = _safe_portfolio_metric(metrics.get("book_value_per_share"))
        tangible_book_value = _safe_portfolio_metric(metrics.get("tangible_book_value"))
        peg_ratio = _safe_portfolio_metric(metrics.get("peg_ratio"))
        fcf_yield = _safe_portfolio_metric(metrics.get("fcf_yield"))
        roic = _safe_portfolio_metric(metrics.get("roic"))
        quick_ratio = _safe_portfolio_metric(metrics.get("quick_ratio"))
        ev_ebitda = _safe_portfolio_metric(metrics.get("ev_ebitda"))
        ev_sales = _safe_portfolio_metric(metrics.get("ev_sales"))
        
        try:
            score = float(getattr(entry, "category_global_score", entry.score))
        except Exception:
            score = None
        try:
            absolute_score = float(getattr(entry, "category_absolute_score", None))
        except (TypeError, ValueError):
            absolute_score = None
        try:
            preanalysis_score = float(metrics.get("preanalysis_score"))
        except (TypeError, ValueError):
            preanalysis_score = None
        evidence_entries.append(
            {
                "ticker": entry.ticker,
                "score": score,
                "relative_score": score,
                "absolute_score": absolute_score,
                "preanalysis_score": preanalysis_score,
                "score_semantics": "relative_percentile" if score is not None else "unavailable",
                "category_scores": category_scores,
                "current_price_usd": price,
                "market_cap_usd": market_cap,
                "market_cap_source": market_cap_source,
                "revenue_usd": revenue,
                "net_income_usd": net_income,
                "debt_usd": debt,
                "forward_pe": forward_pe,
                "price_to_book": price_to_book,
                "earnings_growth": earnings_growth,
                "dividend_yield": dividend_yield,
                "momentum_7d": momentum_7d,
                "momentum_30d": momentum_30d,
                "volume_spike": volume_spike,
                # Nuevas métricas de liquidez
                "current_ratio": current_ratio,
                "liquidity_score": liquidity_score,
                # Nuevas métricas de flujo de caja
                "free_cashflow": free_cashflow,
                "operating_cashflow": operating_cashflow,
                # Nuevas métricas de rentabilidad
                "profit_margins": profit_margins,
                "operating_margins": operating_margins,
                "return_on_assets": return_on_assets,
                # Nuevas métricas de calidad calculadas
                "quality_score": quality_score,
                "profitability_score": profitability_score,
                "consistency_score": consistency_score,
                "margin_consistency": metrics.get("margin_consistency"),
                "roe_consistency": metrics.get("roe_consistency"),
                "cashflow_consistency": metrics.get("cashflow_consistency"),
                # Sector y screeners (contexto para la IA y disponibilidad de datos)
                "sector": metrics.get("sector"),
                "industry": metrics.get("industry"),
                "screener_score": metrics.get("screener_score"),
                "screeners": metrics.get("screener_names") or metrics.get("screeners") or [],
                # Nuevas métricas de crecimiento
                "revenue_growth": revenue_growth,
                "earnings_growth": earnings_growth,
                # Nuevas métricas de deuda
                "debt_to_equity": debt_to_equity,
                # Nuevas métricas institucionales
                "institutional_percent": institutional_percent,
                "institutional_score": institutional_score,
                # Nuevas métricas de valoración
                "price_to_sales": price_to_sales,
                # Métricas de price_statistics (solo datos útiles, NO señales binarias)
                "recommended_buy_price": recommended_buy_price,
                "recommended_sell_price": recommended_sell_price,
                "current_percentile": current_percentile,
                "position_classification": position_classification,
                "volatility": volatility,
                "drawdown": drawdown,
                # NEW: Add analyst ratings for confidence (FMP provides high-quality analyst data)
                "target_mean_price": metrics.get("target_mean_price"),
                "analyst_count": metrics.get("analyst_count"),
                # NEW: Add analyst estimates (earnings, revenue) as COMPLEMENTARY
                "earnings_estimate": earnings_estimate,
                "revenue_estimate": revenue_estimate,
                # NEW: Add target momentum (expectations momentum) as COMPLEMENTARY
                "target_upside_pct": target_upside_pct,
                # NEW: Additional metrics for better AI analysis
                "beta": beta,
                "gross_margin": gross_margin,
                "ebitda": ebitda,
                "ebitda_margin": ebitda_margin,
                "operating_income": operating_income,
                "book_value_per_share": book_value_per_share,
                "tangible_book_value": tangible_book_value,
                "peg_ratio": peg_ratio,
                "fcf_yield": fcf_yield,
                "roic": roic,
                "quick_ratio": quick_ratio,
                "ev_ebitda": ev_ebitda,
                "ev_sales": ev_sales,
            }
        )
    return evidence_entries


def _percentile_rank(values: Sequence[float]) -> list[float]:
    unique_values = sorted({value for value in values if value is not None}, reverse=True)
    if not unique_values:
        return [0.0 for _ in values]
    if len(unique_values) == 1:
        return [1.0 if value == unique_values[0] else 0.0 for value in values]
    rank_map = {
        value: 1.0 - index / (len(unique_values) - 1)
        for index, value in enumerate(unique_values)
    }
    return [rank_map.get(value, 0.0) for value in values]


def _portfolio_financial_frame_value(frame: Any, *row_names: str) -> float | None:
    if frame is None or getattr(frame, "empty", True):
        return None
    for row_name in row_names:
        if row_name not in frame.index:
            continue
        for col in sorted(frame.columns, reverse=True):
            value = _safe_portfolio_metric(frame.loc[row_name, col])
            if value is not None:
                return value
    return None


def _portfolio_financial_series(frame: Any, *row_names: str) -> list[float]:
    if frame is None or getattr(frame, "empty", True):
        return []
    row_name = next((name for name in row_names if name in frame.index), None)
    if row_name is None:
        return []
    values: list[float] = []
    for col in sorted(frame.columns, reverse=True):
        value = _safe_portfolio_metric(frame.loc[row_name, col])
        if value is not None:
            values.append(value)
    return list(reversed(values))


def _portfolio_metric_stability(values: Sequence[float]) -> float | None:
    if len(values) < 3:
        return None
    deltas: list[float] = []
    for index in range(1, len(values)):
        previous = values[index - 1]
        current = values[index]
        if previous > 0:
            deltas.append((current - previous) / previous)
    if len(deltas) < 2:
        return None
    mean_delta = sum(deltas) / len(deltas)
    variance = sum((delta - mean_delta) ** 2 for delta in deltas) / len(deltas)
    volatility = variance ** 0.5
    stability = max(0.0, 1.0 - min(volatility / 0.40, 1.0))
    if mean_delta > 0:
        stability = min(1.0, stability * (0.65 + min(mean_delta / 0.20, 0.35)))
    else:
        stability *= max(0.0, 0.50 + mean_delta)
    return max(0.0, min(1.0, stability))


def _portfolio_price_momentum(asset: Any) -> tuple[float | None, float | None, float | None, float]:
    try:
        history = asset.history(period="6mo", auto_adjust=True)
    except Exception:
        return None, None, None, 0.0
    if history is None or getattr(history, "empty", True):
        return None, None, None, 0.0
    closes = history["Close"].dropna()
    if len(closes) < 2:
        return None, None, None, 0.0

    def _return_over(trading_days: int) -> float | None:
        if len(closes) <= trading_days:
            return None
        start = float(closes.iloc[-1 - trading_days])
        end = float(closes.iloc[-1])
        if start <= 0:
            return None
        return (end / start) - 1.0

    momentum_7d = _return_over(5)
    momentum_30d = _return_over(21)
    momentum_90d = _return_over(min(63, len(closes) - 1))
    momentum_values = [value for value in (momentum_90d, momentum_30d, momentum_7d) if value is not None]
    if not momentum_values:
        return momentum_7d, momentum_30d, momentum_90d, 0.0
    average = sum(momentum_values) / len(momentum_values)
    momentum_score = max(0.0, min(1.0, (average + 0.12) / 0.35))
    return momentum_7d, momentum_30d, momentum_90d, momentum_score


def _portfolio_preanalysis_from_fmp(
    ticker: str,
    *,
    screener_score: float = 0.0,
    screener_names: Sequence[str] = (),
    config: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], float, str]:
    """Obtiene métricas de preanálisis desde FMP como fallback de yfinance."""
    from investmentops.data_providers.fundamentals import FMPFundamentalsProvider
    from investmentops.config import load_config
    
    try:
        cfg = config if config is not None else load_config()
        api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        if not api_key:
            return {}, 0.0, "No se pudo obtener API key de FMP."
        
        provider = FMPFundamentalsProvider(api_key=api_key)
        raw_data = provider.fetch(ticker)
        
        payload = getattr(raw_data, "payload", {}) or {}
        if not isinstance(payload, dict):
            return {}, 0.0, "No se encontraron datos en FMP."

        quote = (payload.get("quote") or [{}])[0]
        income = (payload.get("income_statement") or [{}])[0]
        balance = (payload.get("balance_sheet_statement") or [{}])[0]
        
        # Extraer métricas básicas del profile
        current_price = _safe_portfolio_metric(quote.get("price"))
        market_cap = _safe_portfolio_metric(quote.get("marketCap"))
        sector = ""
        industry = ""
        
        # Usar sistema de fallback para maximizar coverage de estadísticas
        try:
            from investmentops.data_providers.statistics_fallback import (
                fetch_company_statistics,
                get_statistics_value,
                get_statistics_source,
            )
            
            fallback_stats = fetch_company_statistics(ticker, config=config)
            
            # Usar datos del sistema de fallback si los datos originales no están disponibles
            revenue = _safe_portfolio_metric(income.get("revenue")) or get_statistics_value(fallback_stats, "revenue")
            net_income = _safe_portfolio_metric(income.get("netIncome")) or get_statistics_value(fallback_stats, "net_income")
            debt = _safe_portfolio_metric(balance.get("totalDebt")) or get_statistics_value(fallback_stats, "total_debt")
            equity = _safe_portfolio_metric(balance.get("totalStockholdersEquity")) or get_statistics_value(fallback_stats, "total_equity")
            forward_pe = get_statistics_value(fallback_stats, "forward_pe")
            return_on_equity = get_statistics_value(fallback_stats, "return_on_equity")
            profit_margins = get_statistics_value(fallback_stats, "profit_margins")
            operating_margins = get_statistics_value(fallback_stats, "operating_margins")
            revenue_growth = get_statistics_value(fallback_stats, "revenue_growth")
            earnings_growth = get_statistics_value(fallback_stats, "earnings_growth")
            dividend_yield = get_statistics_value(fallback_stats, "dividend_yield")
            beta = get_statistics_value(fallback_stats, "beta")
            price_to_book = get_statistics_value(fallback_stats, "price_to_book")
            free_cashflow = get_statistics_value(fallback_stats, "free_cashflow")
            operating_cashflow = get_statistics_value(fallback_stats, "operating_cashflow")
            
            # Actualizar market_cap si no está disponible
            if market_cap is None:
                market_cap = get_statistics_value(fallback_stats, "market_cap")
            
        except Exception:
            revenue = _safe_portfolio_metric(income.get("revenue"))
            net_income = _safe_portfolio_metric(income.get("netIncome"))
            debt = _safe_portfolio_metric(balance.get("totalDebt"))
            equity = _safe_portfolio_metric(balance.get("totalStockholdersEquity"))
            free_cashflow = None
            operating_cashflow = None
            forward_pe = None
            return_on_equity = None
            profit_margins = None
            operating_margins = None
            revenue_growth = None
            earnings_growth = None
            dividend_yield = None
            beta = None
            price_to_book = None
        
        # Calcular métricas derivadas si no están disponibles
        if profit_margins is None and revenue and revenue > 0 and net_income is not None:
            profit_margins = net_income / revenue
        
        # Debt-to-equity requires balance-sheet equity; debt-to-revenue is separate.
        debt_to_equity = None
        if equity and equity > 0 and debt is not None:
            debt_to_equity = debt / equity
        
        # Construir métricas de consistencia (limitado porque FMP no tiene series históricas en el mismo formato)
        revenue_consistency = None
        margin_consistency = None
        roe_consistency = None
        cashflow_consistency = None
        
        # Calcular score básico
        score = screener_score
        if profit_margins and profit_margins > 0.15:
            score += 1.0
        if debt_to_equity and debt_to_equity < 0.5:
            score += 0.5
        if free_cashflow and free_cashflow > 0:
            score += 0.5
        
        metrics = {
            "current_price": current_price,
            "target_mean_price": None,  # FMP no tiene target prices
            "market_cap": market_cap,
            "market_cap_source": "fmp" if market_cap else None,
            "revenue_growth": revenue_growth,
            "earnings_growth": earnings_growth,
            "profit_margins": profit_margins,
            "operating_margins": operating_margins,
            "return_on_assets": None,
            "return_on_equity": return_on_equity,
            "debt_to_equity": debt_to_equity,
            "current_ratio": None,
            "forward_pe": forward_pe,
            "price_to_book": price_to_book,
            "price_to_sales": None,
            "dividend_yield": dividend_yield,
            "institutional_percent": None,
            "beta": beta,
            "free_cashflow": free_cashflow,
            "operating_cashflow": operating_cashflow,
            "revenue": revenue,
            "net_income": net_income,
            "debt": debt,
            "revenue_consistency": revenue_consistency,
            "margin_consistency": margin_consistency,
            "roe_consistency": roe_consistency,
            "cashflow_consistency": cashflow_consistency,
            "sector": sector,
            "industry": industry,
            "source": "fmp",
        }
        
        reason = f"Datos obtenidos desde FMP (fallback de yfinance). Screener score: {screener_score:.2f}"
        
        return metrics, score, reason
    except Exception as exc:
        return {}, 0.0, f"Error obteniendo datos de FMP: {str(exc)}"


def _portfolio_preanalysis_from_yfinance(
    ticker: str,
    *,
    screener_score: float = 0.0,
    screener_names: Sequence[str] = (),
    config: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], float, str]:
    try:
        import yfinance as yf
    except Exception:
        # Fallback to FMP if yfinance is not available
        return _portfolio_preanalysis_from_fmp(ticker, screener_score=screener_score, screener_names=screener_names, config=config)

    try:
        asset = yf.Ticker(ticker)
        info = getattr(asset, "info", None) or {}
        if not isinstance(info, dict):
            info = {}
    except Exception:
        # Fallback to FMP if yfinance fails
        return _portfolio_preanalysis_from_fmp(ticker, screener_score=screener_score, screener_names=screener_names, config=config)

    current_price = _safe_portfolio_metric(info.get("currentPrice") or info.get("regularMarketPrice"))
    target_mean_price = _safe_portfolio_metric(info.get("targetMeanPrice"))
    market_cap = _safe_portfolio_metric(info.get("marketCap"))
    market_cap_source = "reported" if market_cap is not None else None
    company_name = info.get("shortName") or info.get("longName") or None
    statement_currency = info.get("financialCurrency") or info.get("currency") or None
    quote_currency = info.get("currency") or None
    
    # Fallback: estimate market_cap from shares_outstanding * current_price if not available
    if market_cap is None:
        shares_outstanding = _safe_portfolio_metric(info.get("sharesOutstanding"))
        if shares_outstanding is not None and current_price is not None:
            market_cap = shares_outstanding * current_price
            market_cap_source = "estimated"
    
    if market_cap is None:
        market_cap_source = "unavailable"
    
    revenue_growth = _safe_portfolio_metric(info.get("revenueGrowth"))
    earnings_growth = _safe_portfolio_metric(info.get("earningsGrowth"))
    earnings_quarterly_growth = _safe_portfolio_metric(info.get("earningsQuarterlyGrowth"))
    profit_margins = _safe_portfolio_metric(info.get("profitMargins"))
    operating_margins = _safe_portfolio_metric(info.get("operatingMargins"))
    return_on_assets = _safe_portfolio_metric(info.get("returnOnAssets"))
    return_on_equity = _safe_portfolio_metric(info.get("returnOnEquity"))
    debt_to_equity = _safe_portfolio_metric(info.get("debtToEquity"))
    current_ratio = _safe_portfolio_metric(info.get("currentRatio"))
    forward_pe = _safe_portfolio_metric(info.get("forwardPE"))
    price_to_book = _safe_portfolio_metric(info.get("priceToBook"))
    price_to_sales = _safe_portfolio_metric(info.get("priceToSalesTrailing12Months"))
    dividend_yield = _safe_portfolio_metric(info.get("dividendYield"))
    institutional_percent = _safe_portfolio_metric(info.get("heldPercentInstitutions"))
    beta = _safe_portfolio_metric(info.get("beta"))
    free_cashflow = _safe_portfolio_metric(info.get("freeCashflow"))
    operating_cashflow = _safe_portfolio_metric(info.get("operatingCashflow"))

    try:
        financials = asset.financials
        balance_sheet = asset.balance_sheet
        cashflow = asset.cashflow
    except Exception:
        financials = balance_sheet = cashflow = None

    revenue = _portfolio_financial_frame_value(financials, "Total Revenue", "Revenue")
    net_income = _portfolio_financial_frame_value(financials, "Net Income", "Net Income Common Stockholders")
    debt = _portfolio_financial_frame_value(
        balance_sheet,
        "Total Debt",
        "Long Term Debt",
        "Short Long Term Debt",
    )
    # Preferir el "Free Cash Flow" anual del estado de flujos sobre el TTM de
    # `info["freeCashflow"]`: yfinance a veces distorsiona este último (p. ej.
    # TUYA reporta $436K en info frente a $73.9M anual en el estado de flujos).
    # Además así queda consistente con revenue/net_income/debt, que también
    # vienen de los estados anuales.
    statement_fcf = _portfolio_financial_frame_value(cashflow, "Free Cash Flow")
    if statement_fcf is not None:
        free_cashflow = statement_fcf
    if operating_cashflow is None:
        operating_cashflow = _portfolio_financial_frame_value(cashflow, "Operating Cash Flow", "Total Cash From Operating Activities")

    # yfinance entrega `marketCap`/`currentPrice` en USD pero los estados
    # financieros en la moneda de reporte (p. ej. BRL para ADRs como INTR).
    # Convertir las cifras de los estados a USD evita mezclar unidades y que
    # una empresa en moneda local parezca absurdamente barata (P/E falso).
    if statement_currency and str(statement_currency).strip().upper() != "USD":
        try:
            from investmentops.data_layer.normalization import _convert_amount_to_usd

            revenue = _convert_amount_to_usd(revenue, statement_currency)
            net_income = _convert_amount_to_usd(net_income, statement_currency)
            debt = _convert_amount_to_usd(debt, statement_currency)
            free_cashflow = _convert_amount_to_usd(free_cashflow, statement_currency)
            operating_cashflow = _convert_amount_to_usd(operating_cashflow, statement_currency)
        except Exception:
            pass

    # yfinance entrega `currentPrice`/`marketCap` en la moneda de cotización
    # del ticker: USD para ADRs, pero EUR/HUF/etc. para listados locales
    # (ZTOB.F, ZWACK.BD, ZP1.F, ...). Convertirlos a USD evita mostrar precios
    # y capitalizaciones en moneda local como si fueran dólares.
    if quote_currency and str(quote_currency).strip().upper() != "USD":
        try:
            from investmentops.data_layer.normalization import _convert_amount_to_usd

            current_price = _convert_amount_to_usd(current_price, quote_currency)
            target_mean_price = _convert_amount_to_usd(target_mean_price, quote_currency)
            market_cap = _convert_amount_to_usd(market_cap, quote_currency)
        except Exception:
            pass

    # Complete missing fields individually. A successful yfinance response
    # can still omit market cap, statements, or ratios; do not skip the
    # project's FMP -> yfinance -> Alpha Vantage fallback in that case.
    try:
        from investmentops.data_providers.statistics_fallback import (
            fetch_company_statistics,
            get_statistics_value,
        )

        fallback_stats = fetch_company_statistics(ticker, config=config)
        fallback_fields = {
            "market_cap": "market_cap",
            "revenue": "revenue",
            "net_income": "net_income",
            "debt": "total_debt",
            "free_cashflow": "free_cashflow",
            "operating_cashflow": "operating_cashflow",
            "forward_pe": "forward_pe",
            "price_to_book": "price_to_book",
            "return_on_equity": "return_on_equity",
            "profit_margins": "profit_margins",
            "operating_margins": "operating_margins",
            "revenue_growth": "revenue_growth",
            "earnings_growth": "earnings_growth",
            "dividend_yield": "dividend_yield",
            "beta": "beta",
        }
        local_values = {
            "market_cap": market_cap,
            "revenue": revenue,
            "net_income": net_income,
            "debt": debt,
            "free_cashflow": free_cashflow,
            "operating_cashflow": operating_cashflow,
            "forward_pe": forward_pe,
            "price_to_book": price_to_book,
            "return_on_equity": return_on_equity,
            "profit_margins": profit_margins,
            "operating_margins": operating_margins,
            "revenue_growth": revenue_growth,
            "earnings_growth": earnings_growth,
            "dividend_yield": dividend_yield,
            "beta": beta,
        }
        for variable_name, statistic_name in fallback_fields.items():
            if local_values[variable_name] is None:
                fallback_value = get_statistics_value(fallback_stats, statistic_name)
                if fallback_value is not None:
                    local_values[variable_name] = fallback_value
        market_cap = local_values["market_cap"]
        revenue = local_values["revenue"]
        net_income = local_values["net_income"]
        debt = local_values["debt"]
        free_cashflow = local_values["free_cashflow"]
        operating_cashflow = local_values["operating_cashflow"]
        forward_pe = local_values["forward_pe"]
        price_to_book = local_values["price_to_book"]
        return_on_equity = local_values["return_on_equity"]
        profit_margins = local_values["profit_margins"]
        operating_margins = local_values["operating_margins"]
        revenue_growth = local_values["revenue_growth"]
        earnings_growth = local_values["earnings_growth"]
        dividend_yield = local_values["dividend_yield"]
        beta = local_values["beta"]
    except Exception:
        pass

    revenue_series = _portfolio_financial_series(financials, "Total Revenue", "Revenue")
    net_income_series = _portfolio_financial_series(financials, "Net Income", "Net Income Common Stockholders")
    equity_series = _portfolio_financial_series(
        balance_sheet,
        "Total Stockholder Equity",
        "Common Stock Equity",
        "Stockholders Equity",
    )
    margin_series = [
        net_income_series[index] / revenue_series[index]
        for index in range(min(len(revenue_series), len(net_income_series)))
        if revenue_series[index] > 0
    ]
    roe_series = [
        net_income_series[index] / equity_series[index]
        for index in range(min(len(equity_series), len(net_income_series)))
        if equity_series[index] > 0
    ]
    revenue_consistency = _portfolio_metric_stability(revenue_series)
    margin_consistency = _portfolio_metric_stability(margin_series)
    roe_consistency = _portfolio_metric_stability(roe_series)
    cashflow_series = _portfolio_financial_series(cashflow, "Free Cash Flow", "Operating Cash Flow")
    cashflow_consistency = _portfolio_metric_stability(cashflow_series)

    consistency_components = [
        value
        for value in (revenue_consistency, margin_consistency, roe_consistency, cashflow_consistency)
        if value is not None
    ]
    # Requerir mínimo 2 componentes válidos para calcular consistency (evitar penalizar datos parciales)
    # Si hay solo 1 componente, es insuficiente para calcular volatilidad confiable
    consistency_data_missing = len(consistency_components) < 2
    consistency_score = (
        sum(consistency_components) / len(consistency_components)
        if consistency_components and not consistency_data_missing
        else 0.5  # Neutral cuando no hay datos suficientes, no penalización por falta de datos
    )
    
    momentum_7d, momentum_30d, momentum_90d, momentum_score = _portfolio_price_momentum(asset)

    def _scale(value: float | None, *, scale: float, ceiling: float = 1.0) -> float:
        if value is None:
            return 0.0
        normalized = max(0.0, min(1.0, value / scale))
        return min(ceiling, normalized)

    growth_values: list[float] = []
    for value in (revenue_growth, earnings_growth, earnings_quarterly_growth):
        if value is not None:
            growth_values.append(_normalize_growth_rate(value))
    growth_score = sum(growth_values) / len(growth_values) if growth_values else 0.0

    profitability_values: list[float] = []
    for value in (profit_margins, operating_margins, return_on_assets, return_on_equity):
        if value is not None:
            profitability_values.append(_scale(value, scale=0.20))
    if margin_consistency is not None:
        profitability_values.append(margin_consistency)
    profitability_score = sum(profitability_values) / len(profitability_values) if profitability_values else 0.0

    quality_values: list[float] = []
    if net_income is not None:
        quality_values.append(1.0 if net_income >= 0 else 0.0)
    if debt_to_equity is not None:
        quality_values.append(max(0.0, min(1.0, 1.0 - min(debt_to_equity, 3.0) / 3.0)))
    if current_ratio is not None:
        quality_values.append(max(0.0, min(1.0, min(current_ratio / 2.0, 1.0))))
    if free_cashflow is not None and revenue is not None and revenue > 0:
        quality_values.append(max(0.0, min(1.0, free_cashflow / revenue)))
    elif operating_cashflow is not None and revenue is not None and revenue > 0:
        quality_values.append(max(0.0, min(1.0, operating_cashflow / revenue)))
    quality_score = sum(quality_values) / len(quality_values) if quality_values else profitability_score * 0.50
    if net_income is not None and net_income < 0:
        quality_score *= 0.50
    if free_cashflow is not None and free_cashflow < 0:
        quality_score *= 0.75

    valuation_values: list[float] = []
    if forward_pe is not None and forward_pe > 0:
        # Permitir PE más alto si hay growth sólido (hasta 40 con growth > 30%)
        pe_ceiling = 40.0 if revenue_growth and revenue_growth > 0.30 else 20.0
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + forward_pe / pe_ceiling))))
    if price_to_book is not None and price_to_book > 0:
        # Permitir P/B más alto si hay profitability sólido (hasta 6 con ROE > 20%)
        pb_ceiling = 6.0 if return_on_equity and return_on_equity > 0.20 else 2.0
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + price_to_book / pb_ceiling))))
    if price_to_sales is not None and price_to_sales > 0:
        # Permitir P/S más alto si hay growth sólido (hasta 15 con growth > 40%)
        ps_ceiling = 15.0 if revenue_growth and revenue_growth > 0.40 else 5.0
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + price_to_sales / ps_ceiling))))
    valuation_score = sum(valuation_values) / len(valuation_values) if valuation_values else 0.0

    liquidity_score = max(0.0, min(1.0, current_ratio / 2.0)) if current_ratio is not None else 0.0
    institutional_score = (
        max(0.0, min(1.0, institutional_percent / 0.15)) if institutional_percent is not None else 0.0
    )
    dividend_score = max(0.0, min(1.0, dividend_yield / 0.08)) if dividend_yield is not None else 0.0
    if beta is not None:
        risk_score = max(0.0, min(1.0, 1.0 - min(beta, 2.5) / 2.5))
    elif debt_to_equity is not None:
        risk_score = max(0.0, min(1.0, 1.0 - min(debt_to_equity, 3.0) / 3.0))
    else:
        risk_score = 0.5

    # Screener bonus para screeners de calidad
    screener_bonus = min(1.0, screener_score / 12.0) if screener_score else 0.0

    # NO penalizar empresas pequeñas por falta de datos institucionales
    # Las empresas pequeñas pueden tener institutional_percent bajo pero ser buenas oportunidades
    # Usar solo si está disponible, no penalizar ausencia
    institutional_weight = 0.03 if institutional_percent is not None else 0.0

    score_components = (
        (0.18, growth_score),
        (0.16, profitability_score),
        (0.16, quality_score),
        (0.14, valuation_score),
        (0.12, consistency_score),
        (0.08, momentum_score),
        (0.07, risk_score),
        (0.04, liquidity_score),
        (institutional_weight, institutional_score),
        (0.02, screener_bonus),
    )
    score_weight_total = sum(weight for weight, _ in score_components)
    final_score = (
        sum(weight * value for weight, value in score_components) / score_weight_total
        if score_weight_total > 0
        else 0.0
    )
    # NO penalizar momentum alto con valoración baja para empresas pequeñas
    # Las empresas pequeñas pueden tener growth alto y valuation baja simultáneamente
    # Solo penalizar si es extremadamente sobrevalorado PE > 50 y momentum muy alto

    reasons: list[str] = []
    warnings: list[str] = []
    
    if growth_score >= 0.55:
        reasons.append("crecimiento sólido")
    if profitability_score >= 0.55:
        reasons.append("rentabilidad saludable")
    if quality_score >= 0.55:
        reasons.append("fortaleza financiera")
    if valuation_score >= 0.55:
        reasons.append("valoración razonable")
    if consistency_score >= 0.55:
        reasons.append("consistencia histórica")
    if momentum_score >= 0.55 and valuation_score >= 0.45:
        reasons.append("momentum favorable sin sobrevaloración extrema")
    if institutional_score >= 0.50:
        reasons.append("interés institucional")
    if screener_bonus > 0.0:
        reasons.append("presencia en screeners de calidad")
    if dividend_yield is not None and dividend_yield > 0:
        reasons.append("rendimiento por dividendo")
    
    # Warnings for negative fundamentals
    if net_income is not None and net_income < 0:
        warnings.append("pérdidas operativas (net income negativo)")
    if consistency_score < 0.2 and consistency_score > 0:  # Very low but not zero
        warnings.append("consistencia histórica muy baja")
    if momentum_score < 0.1:
        warnings.append("momentum extremadamente bajo")

    metrics = {
        "current_price": current_price,
        "target_mean_price": target_mean_price,
        "company_name": company_name,
        "market_cap": market_cap,
        "market_cap_source": market_cap_source,
        "revenue": revenue,
        "net_income": net_income,
        "debt": debt,
        "free_cashflow": free_cashflow,
        "operating_cashflow": operating_cashflow,
        "revenue_growth": revenue_growth,
        "earnings_growth": earnings_growth,
        "earnings_quarterly_growth": earnings_quarterly_growth,
        "profit_margins": profit_margins,
        "operating_margins": operating_margins,
        "return_on_assets": return_on_assets,
        "return_on_equity": return_on_equity,
        "debt_to_equity": debt_to_equity,
        "current_ratio": current_ratio,
        "forward_pe": forward_pe,
        "price_to_book": price_to_book,
        "price_to_sales": price_to_sales,
        "dividend_yield": dividend_yield,
        "institutional_percent": institutional_percent,
        "beta": beta,
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "margin_consistency": margin_consistency,
        "roe_consistency": roe_consistency,
        "cashflow_consistency": cashflow_consistency,
        "revenue_consistency": revenue_consistency,
        "momentum_7d": momentum_7d,
        "momentum_30d": momentum_30d,
        "momentum_90d": momentum_90d,
        "screener_score": screener_score,
        "screener_names": list(screener_names),
        "growth_score": growth_score,
        "profitability_score": profitability_score,
        "quality_score": quality_score,
        "valuation_score": valuation_score,
        "consistency_score": consistency_score,
        "momentum_score": momentum_score,
        "risk_score": risk_score,
        "liquidity_score": liquidity_score,
        "institutional_score": institutional_score,
        "dividend_score": dividend_score,
        "preanalysis_score": final_score,
        "warnings": warnings,
    }
    reason = "; ".join(reasons) if reasons else "sin señales de fortaleza de largo plazo suficientes"
    if warnings:
        reason += f" [Alertas: {', '.join(warnings)}]"
    return metrics, final_score, reason


def _deduplicate_economic_equivalents(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove economically equivalent tickers from the ranking.

    Dos señales:
    1. Clases de acción conocidas (GOOG/GOOGL, BRK-A/BRK-B, PBR-A/PBR, ...):
       se conserva la clase más líquida.
    2. Nombre normalizado de empresa (shortName/longName de yfinance): los
       cross-listings del mismo negocio (ZTO/ZTOB.F/ZTOEF, ZURN/ZURVY, ...)
       se cuentan una sola vez.

    `rows` llega ordenado por preanalysis_score, por lo que se conserva la
    primera aparición (la de mayor score) de cada equivalente económico.
    """
    # Claves = tickers NO preferidos (se descartan); se conserva su par más líquido.
    share_class_skip = {
        "GOOG": "GOOGL",
        "BRK-A": "BRK-B",
        "PBR-A": "PBR",
        "BF-A": "BF-B",
        "HEI-A": "HEI",
    }
    skip_tickers = set(share_class_skip)

    def _normalize_company_name(value: Any) -> str | None:
        if not value:
            return None
        text = str(value).lower()
        text = re.sub(r"[^a-z0-9]+", " ", text)
        text = " ".join(text.split())
        # Sufijos corporativos y de clase accionaria que no identifican negocio.
        # yfinance a veces añade una letra residual de clase ("... Inc.     R")
        # o "Right"; se eliminan de forma iterativa para que cross-listings del
        # mismo emisor (ZTOB.F/ZTOEF, PBR-A/PBR, BF-A/BF-B) normalicen igual.
        suffixes = (
            " sponsored adr",
            " adr",
            " right",
            " inc",
            " corp",
            " corporation",
            " ltd",
            " limited",
            " plc",
            " sa",
            " s a",
            " ag",
            " r",
            " b",
            " a",
        )
        changed = True
        while changed:
            changed = False
            for suffix in suffixes:
                if text.endswith(suffix):
                    text = text[: -len(suffix)].rstrip()
                    changed = True
                    break
        return text or None

    seen_tickers: set[str] = set()
    seen_companies: set[str] = set()
    deduplicated: list[dict[str, Any]] = []
    for row in rows:
        ticker = row["ticker"]

        if ticker in skip_tickers:
            continue
        if ticker in seen_tickers:
            continue

        metrics = row.get("metrics") or {}
        normalized_name = _normalize_company_name(metrics.get("company_name"))
        if normalized_name is not None:
            if normalized_name in seen_companies:
                continue
            seen_companies.add(normalized_name)

        seen_tickers.add(ticker)
        deduplicated.append(row)

    # Verify uniqueness invariant
    assert len(deduplicated) == len({row["ticker"] for row in deduplicated}), \
        "Deduplication failed: duplicate tickers in result"

    return deduplicated


def _build_portfolio_preanalysis_rows(
    tickers: Sequence[str],
    *,
    preanalysis_context: dict[str, dict[str, Any]] | None = None,
    config: dict[str, Any] | None = None,
    holdings_tickers: set[str] | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    held_tickers = holdings_tickers or set()
    for ticker in tickers:
        context = (preanalysis_context or {}).get(ticker, {}) or {}
        screener_names = list(context.get("screeners") or [])
        screener_score = _safe_portfolio_metric(context.get("screener_score")) or 0.0
        metrics, final_score, reason = _portfolio_preanalysis_from_yfinance(
            ticker,
            screener_score=screener_score,
            screener_names=screener_names,
            config=config,
        )
        # Filtro de precio mínimo: descarta penny stocks que no se poseen en
        # cartera. Las posiciones ya existentes se conservan para poder
        # evaluar mantener/vender, no se les aplica el filtro de compra.
        if ticker not in held_tickers and not passes_min_price(
            metrics.get("current_price"), config
        ):
            continue
        # IMPORTANT: Ensure screeners are included in metrics for later use
        metrics["screeners"] = screener_names
        metrics["screener_score"] = screener_score
        
        rows.append(
            {
                "ticker": ticker,
                "screeners": screener_names,
                "screener_score": screener_score,
                "metrics": metrics,
                "preanalysis_score": final_score,
                "reason": reason,
            }
        )
    rows.sort(key=lambda row: (row["preanalysis_score"], row["screener_score"]), reverse=True)
    rows = _deduplicate_economic_equivalents(rows)
    
    # Verify uniqueness invariant
    tickers = [row["ticker"] for row in rows]
    assert len(tickers) == len(set(tickers)), \
        f"Duplicate tickers found in preanalysis rows: {tickers}"
    
    return rows


def _write_portfolio_preanalysis_audit(
    rows: Sequence[dict[str, Any]],
    *,
    output_dir: str | Path | None = None,
    selected_count: int | None = None,
) -> Path | None:
    if not rows:
        return None
    target_dir = Path(output_dir) if output_dir is not None else Path.cwd()
    target_dir.mkdir(parents=True, exist_ok=True)
    audit_path = target_dir / "portfolio_preanalysis_audit.json"
    prefilter_limit = selected_count if selected_count is not None else max(1, len(rows) // 3)
    payload: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        payload.append(
            {
                "rank": index,
                "ticker": row["ticker"],
                "screeners": row["screeners"],
                "screener_score": row["screener_score"],
                "metrics": row["metrics"],
                "preanalysis_score": row["preanalysis_score"],
                "reason": row["reason"],
                "selected": index <= prefilter_limit,
            }
        )
    audit_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return audit_path


def _normalize_growth_rate(value: float | None) -> float:
    """Convierte crecimiento YoY a 0-1 con rendimientos decrecientes.

    Un techo lineal en 20% igualaba a un minero de oro con +80% y a un
    compounder con +20%. Eso, junto a múltiplos bajos de cíclicas y bancos,
    empujaba el shortlist hacia financieros, tecnológicas y minería.
    """
    if value is None:
        return 0.0
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    if numeric <= 0:
        return 0.0
    return min(1.0, numeric / (numeric + 0.20))


def _portfolio_config_int(config: dict[str, Any] | None, name: str, default: int) -> int:
    raw_value = ((config or {}).get("portfolio") or {}).get(name, default)
    try:
        return int(default if raw_value is None else raw_value)
    except (TypeError, ValueError):
        return default


def _slice_portfolio_shortlist(
    entries: Sequence[Any],
    top_n: int | None,
    *,
    config: dict[str, Any] | None = None,
) -> list[Any]:
    """Toma los mejores `top_n` sin dejar que un sector o industria monopolice.

    No elimina candidatos del ranking completo: solo recorta lo que se envía
    a la IA / al reporte. Si no hay suficiente diversidad, rellena con el
    orden original para no acortar el shortlist.
    """
    ranked = list(entries)
    if top_n is None:
        return ranked
    limit = max(0, int(top_n))
    if limit == 0:
        return []
    max_sector = _portfolio_config_int(config, "max_shortlist_per_sector", 4)
    max_industry = _portfolio_config_int(config, "max_shortlist_per_industry", 2)
    if max_sector <= 0 and max_industry <= 0:
        return ranked[:limit]

    def entry_groups(entry: Any) -> tuple[str, str]:
        metrics = getattr(entry, "metrics", None) or {}
        return (
            str(metrics.get("sector") or "").strip().casefold(),
            str(metrics.get("industry") or "").strip().casefold(),
        )

    def sector_priority(sector: str) -> tuple[int, str]:
        # Keep room for sectors that were historically underrepresented in
        # portfolio results when candidates are otherwise tied by rank.
        return (
            1 if sector in {"financial services", "technology"} else 0,
            sector,
        )

    selected: list[Any] = []
    remaining = list(ranked)
    sector_counts: dict[str, int] = {}
    industry_counts: dict[str, int] = {}
    while remaining and len(selected) < limit:
        eligible = []
        for index, entry in enumerate(remaining):
            sector, industry = entry_groups(entry)
            sector_ok = max_sector <= 0 or not sector or sector_counts.get(sector, 0) < max_sector
            industry_ok = (
                max_industry <= 0
                or not industry
                or industry_counts.get(industry, 0) < max_industry
            )
            if sector_ok and industry_ok:
                eligible.append((index, entry, sector, industry))
        if not eligible:
            # A homogeneous universe may exhaust its caps before top_n; keep
            # the documented fallback and fill from the original ranking.
            selected.extend(remaining[: limit - len(selected)])
            break

        unseen_sectors = {sector for _, _, sector, _ in eligible if sector and not sector_counts.get(sector)}
        if unseen_sectors:
            initial_sector = entry_groups(ranked[0])[0]
            initial_sector_candidate = next(
                (
                    item
                    for item in eligible
                    if item[2] == initial_sector and sector_counts.get(initial_sector, 0) == 1
                ),
                None,
            )
            if initial_sector_candidate and sector_priority(initial_sector)[0] == 0:
                eligible = [initial_sector_candidate]
            else:
                eligible = [item for item in eligible if item[2] in unseen_sectors]
                eligible.sort(key=lambda item: (sector_priority(item[2]), item[0]))
        else:
            eligible.sort(key=lambda item: item[0])

        index, entry, sector, industry = eligible[0]
        selected.append(entry)
        remaining.pop(index)
        if sector:
            sector_counts[sector] = sector_counts.get(sector, 0) + 1
        if industry:
            industry_counts[industry] = industry_counts.get(industry, 0) + 1

    return selected


def _rank_portfolio_candidates(
    entries: Sequence[DiscoveryEntry],
    normalized_candidates: dict[str, tuple[NormalizedCompanyData, list[tuple[str, str]]]] | None = None,
    *,
    config: dict[str, Any] | None = None,
) -> list[DiscoveryEntry]:
    if not entries:
        return []

    normalized_candidates = normalized_candidates or {}
    has_category_signal = False
    for entry in entries:
        metrics = entry.metrics or {}
        if any(
            key in metrics
            for key in (
                "momentum_7d",
                "momentum_30d",
                "momentum_90d",
                "volume_spike",
                "forward_pe",
                "forwardPE",
                "price_to_book",
                "priceToBook",
                "pb",
                "earnings_quarterly_growth",
                "earningsQuarterlyGrowth",
                "revenue_growth_annual",
                "dividend_yield",
                "dividendYield",
                "trailingAnnualDividendYield",
                "trailing_annual_dividend_yield",
                "beta",
                "profit_margins",
                "debt_to_equity",
                "growth_score",
                "valuation_score",
                "quality_score",
            )
        ):
            has_category_signal = True
            break

        normalized, _ = normalized_candidates.get(entry.ticker, (None, []))
        if normalized is not None:
            market_data = getattr(normalized, "market_data", None)
            statement = getattr(normalized, "financial_statement", None)
            has_market_signal = bool(
                getattr(market_data, "multiples", None)
                or getattr(market_data, "market_cap", None) is not None
            )
            has_statement_signal = bool(
                getattr(statement, "revenue", None) is not None
                or getattr(statement, "net_income", None) is not None
                or getattr(statement, "debt", None) is not None
            )
            if has_market_signal or has_statement_signal:
                has_category_signal = True
                break

    if not has_category_signal:
        return sorted(
            entries,
            key=lambda entry: (
                entry.score if isinstance(entry.score, (int, float)) else 0.0,
                entry.ticker,
            ),
            reverse=True,
        )

    portfolio_cfg = _portfolio_config_section(config)
    # Default weights tuned to prioritize fundamentals/statistics.
    # Momentum and dividend are complementary signals (lower default weight).
    weights = {
        "quality": float(portfolio_cfg.get("weight_quality", portfolio_cfg.get("quality_weight", 0.26)) or 0.26),
        "growth": float(portfolio_cfg.get("weight_growth", portfolio_cfg.get("growth_weight", 0.24)) or 0.24),
        "valuation": float(portfolio_cfg.get("weight_valuation", portfolio_cfg.get("valuation_weight", 0.18)) or 0.18),
        "risk": float(portfolio_cfg.get("weight_risk", portfolio_cfg.get("risk_weight", 0.05)) or 0.05),
        "momentum": float(portfolio_cfg.get("weight_momentum", 0.03) or 0.03),
        "dividend": float(portfolio_cfg.get("weight_dividend", 0.02) or 0.02),
        "consistency": float(portfolio_cfg.get("weight_consistency", 0.04) or 0.04),
        "expected_return": float(portfolio_cfg.get("weight_expected_return", 0.06) or 0.06),
        "data_quality": float(portfolio_cfg.get("weight_data_quality", 0.12) or 0.12),
    }
    weight_total = sum(weights.values())
    if weight_total > 0:
        weights = {key: value / weight_total for key, value in weights.items()}

    normalized_candidates = normalized_candidates or {}
    scored_candidates: list[dict[str, Any]] = []
    for entry in entries:
        normalized, _ = normalized_candidates.get(entry.ticker, (None, []))
        category_scores = _build_portfolio_category_scores(entry, normalized)
        if entry.metrics is None:
            entry.metrics = {}
        entry.metrics["data_quality"] = category_scores["data_quality"]
        scored_candidates.append({
            "entry": entry,
            **category_scores,
        })

    categories = ["momentum", "valuation", "growth", "dividend", "quality", "risk", "consistency", "expected_return", "data_quality"]
    for category in categories:
        values = [candidate[category] for candidate in scored_candidates]
        percentiles = _percentile_rank(values)
        for candidate, percentile in zip(scored_candidates, percentiles):
            candidate[f"{category}_rank"] = percentile

    for candidate in scored_candidates:
        absolute_base_score = sum(
            weights.get(category, 0.0) * candidate[category]
            for category in categories
            if category in weights
        )
        base_score = sum(
            weights.get(category, 0.0) * candidate[f"{category}_rank"]
            for category in categories
            if category in weights
        )
        bonus = 0.0
        for category in categories:
            rank = candidate[f"{category}_rank"]
            if rank >= 0.98:
                bonus += 0.04
            elif rank >= 0.95:
                bonus += 0.02
        confidence_factor = 0.55 + (0.45 * candidate["data_quality"])
        candidate["absolute_score"] = min(1.0, absolute_base_score * confidence_factor)
        candidate["global_score"] = min(1.0, (base_score + bonus) * confidence_factor)

    scored_candidates.sort(
        key=lambda candidate: (
            candidate["global_score"],
            candidate["quality"],
            candidate["growth"],
            candidate["entry"].score if isinstance(candidate["entry"].score, (int, float)) else 0.0,
            candidate["entry"].ticker,
        ),
        reverse=True,
    )

    def _non_negative_config_float(name: str, default: float) -> float:
        raw_value = portfolio_cfg.get(name, default)
        try:
            return max(0.0, float(default if raw_value is None else raw_value))
        except (TypeError, ValueError):
            return default

    sector_penalty = _non_negative_config_float("sector_diversification_penalty", 0.06)
    industry_penalty = _non_negative_config_float("industry_diversification_penalty", 0.02)
    if sector_penalty or industry_penalty:
        remaining = list(scored_candidates)
        ordered_candidates: list[dict[str, Any]] = []
        sector_counts: dict[str, int] = {}
        industry_counts: dict[str, int] = {}
        while remaining:
            def selection_key(candidate: dict[str, Any]) -> tuple[float, float, float, float, str]:
                metrics = candidate["entry"].metrics or {}
                sector = str(metrics.get("sector") or "").strip().casefold()
                industry = str(metrics.get("industry") or "").strip().casefold()
                penalty = (
                    sector_penalty * sector_counts.get(sector, 0) if sector else 0.0
                ) + (
                    industry_penalty * industry_counts.get(industry, 0) if industry else 0.0
                )
                candidate["diversification_penalty"] = penalty
                return (
                    candidate["global_score"] - penalty,
                    candidate["global_score"],
                    candidate["quality"],
                    candidate["growth"],
                    candidate["entry"].ticker,
                )

            chosen = max(remaining, key=selection_key)
            remaining.remove(chosen)
            metrics = chosen["entry"].metrics or {}
            sector = str(metrics.get("sector") or "").strip().casefold()
            industry = str(metrics.get("industry") or "").strip().casefold()
            if sector:
                sector_counts[sector] = sector_counts.get(sector, 0) + 1
            if industry:
                industry_counts[industry] = industry_counts.get(industry, 0) + 1
            ordered_candidates.append(chosen)
        scored_candidates = ordered_candidates

    # Attach the computed global/category score to each entry so callers
    # can prefer it over the raw `entry.score` when assembling results.
    for candidate in scored_candidates:
        try:
            setattr(candidate["entry"], "category_global_score", float(candidate["global_score"]))
            setattr(candidate["entry"], "category_relative_score", float(candidate["global_score"]))
            setattr(candidate["entry"], "category_absolute_score", float(candidate["absolute_score"]))
            setattr(
                candidate["entry"],
                "diversification_penalty",
                float(candidate.get("diversification_penalty", 0.0)),
            )
        except Exception:
            pass

    return [candidate["entry"] for candidate in scored_candidates]


def _build_portfolio_summary_data(
    selected: Sequence[DiscoveryEntry],
    ranked_candidates: Sequence[tuple[str, float]],
    actions: Sequence[PortfolioAction],
    portfolio_cash: float,
    risk_profile: str,
    cash_buffer: float,
    portfolio_value: float,
    positions: Sequence[PortfolioPosition],
    holdings_list: Sequence[str],
    *,
    all_entries: Sequence[DiscoveryEntry] | None = None,
    universe_size: int | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    selected_by_ticker = {entry.ticker: entry for entry in selected}
    full_entries = all_entries if all_entries is not None else selected

    # Obtener noticias por sector y analyst ratings para los top candidatos
    from investmentops.core.orchestrator import _fetch_sector_news, _fetch_analyst_ratings
    sector_news_cache: dict[str, list[dict[str, Any]]] = {}
    company_news_cache: dict[str, list[dict[str, Any]]] = {}
    analyst_ratings_cache: dict[str, dict[str, Any]] = {}
    
    # Limitar a top 10 candidatos para no saturar
    top_tickers = [ticker for ticker, _ in ranked_candidates[:10]]
    for ticker in top_tickers:
        try:
            # Noticias del sector (máximo 3 por ticker)
            sector_news_cache[ticker] = _fetch_sector_news(ticker, max_news=3)
            company_news_cache[ticker] = [
                {
                    "title": news.title,
                    "summary": news.summary,
                    "source": news.source,
                    "published_at": news.published_at.isoformat(),
                    "url": news.url,
                }
                for news in fetch_and_normalize_news(ticker, config=config)[:5]
            ]
            # Analyst ratings
            analyst_ratings_cache[ticker] = _fetch_analyst_ratings(ticker, config=config)
        except Exception:
            continue

    candidates: list[dict[str, Any]] = []
    has_target_prices = False
    has_backtest_returns = False
    has_momentum = False
    has_volume_spike = False
    has_current_prices = False
    for ticker, score in ranked_candidates:
        entry = selected_by_ticker.get(ticker)
        metrics = entry.metrics if entry is not None else {}
        current_price = metrics.get("current_price")
        target_price = metrics.get("target_mean_price") or metrics.get("target_price")
        backtest_return = getattr(entry, "backtest_return", None)
        momentum_7d = metrics.get("momentum_7d")
        momentum_30d = metrics.get("momentum_30d")
        momentum_90d = metrics.get("momentum_90d")
        volume_spike = metrics.get("volume_spike")
        momentum_reversal = metrics.get("momentum_reversal")
        if momentum_reversal is None and momentum_7d is not None and momentum_30d is not None:
            # Señal determinista: el impulso semanal ya se revirtió aunque el mensual siga positivo.
            momentum_reversal = momentum_7d < 0 < momentum_30d

        if target_price is not None:
            has_target_prices = True
        if backtest_return is not None:
            has_backtest_returns = True
        if current_price is not None:
            has_current_prices = True
        if momentum_7d is not None or momentum_30d is not None or momentum_90d is not None:
            has_momentum = True
        if volume_spike is not None:
            has_volume_spike = True

        available_metrics: list[str] = []
        missing_metrics: list[str] = []
        for metric_name, metric_value in (
            ("current_price", current_price),
            ("target_price", target_price),
            ("backtest_return", backtest_return),
            ("momentum_7d", momentum_7d),
            ("momentum_30d", momentum_30d),
            ("momentum_90d", momentum_90d),
            ("momentum_reversal", momentum_reversal),
            ("volume_spike", volume_spike),
            ("margin_consistency", metrics.get("margin_consistency")),
            ("roe_consistency", metrics.get("roe_consistency")),
            ("cashflow_consistency", metrics.get("cashflow_consistency")),
        ):
            # Skip explanatory notes (they are not true metrics)
            if metric_name.endswith("_note"):
                continue
            if metric_value is not None:
                available_metrics.append(metric_name)
            else:
                missing_metrics.append(metric_name)

        # Agregar noticias de sector y analyst ratings
        ticker_sector_news = sector_news_cache.get(ticker, [])
        ticker_analyst_ratings = analyst_ratings_cache.get(ticker, {})
        
        # NEW: Get volatility, sector, beta directly from yfinance if not in DiscoveryEntry
        volatility = getattr(entry, "volatility", None)
        sector = getattr(entry, "sector", None)
        beta = getattr(entry, "beta", None)
        
        # Fallback: Get directly from yfinance if missing
        if volatility is None or sector is None or beta is None:
            try:
                import yfinance as yf
                ticker_obj = yf.Ticker(ticker)
                info = ticker_obj.info
                
                if volatility is None:
                    # Calculate volatility from price history
                    hist = ticker_obj.history(period="1y")
                    if not hist.empty:
                        returns = hist['Close'].pct_change().dropna()
                        if len(returns) > 10:
                            volatility = returns.std() * (252 ** 0.5)
                
                if sector is None:
                    sector = info.get('sector')
                
                if beta is None:
                    beta = info.get('beta')
                    
            except Exception:
                pass
        
        # NEW: Get screeners from preanalysis data
        screeners = metrics.get("screeners", [])
        screener_score = metrics.get("screener_score", 0)

        candidates.append(
            {
                "ticker": ticker,
                "score": score,
                "current_price": current_price,
                "target_price": target_price,
                "rsi_14": metrics.get("rsi_14"),
                "ema_9": metrics.get("ema_9"),
                "ema_21": metrics.get("ema_21"),
                "ema_signal": metrics.get("ema_signal"),
                "bollinger_upper": metrics.get("bollinger_upper"),
                "bollinger_lower": metrics.get("bollinger_lower"),
                "bollinger_position": metrics.get("bollinger_position"),
                "rvol": metrics.get("rvol"),
                "rvol_signal": metrics.get("rvol_signal"),
                "current_volume": metrics.get("current_volume"),
                "average_volume": metrics.get("average_volume"),
                "liquidity_score": metrics.get("liquidity_score"),
                "eps_beat_rate": metrics.get("eps_beat_rate"),
                "revenue_beat_rate": metrics.get("revenue_beat_rate"),
                "num_earnings_observations": metrics.get("num_earnings_observations"),
                "avg_next_day_return": metrics.get("avg_next_day_return"),
                "median_next_day_return": metrics.get("median_next_day_return"),
                "earnings_reaction_volatility": metrics.get("earnings_reaction_volatility"),
                "backtest_return": backtest_return,
                "recommendation_key": metrics.get("recommendation_key"),
                "momentum_7d": momentum_7d,
                "momentum_30d": momentum_30d,
                "momentum_90d": momentum_90d,
                "momentum_reversal": momentum_reversal,
                "volume_spike": volume_spike,
                "margin_consistency": metrics.get("margin_consistency"),
                "roe_consistency": metrics.get("roe_consistency"),
                "cashflow_consistency": metrics.get("cashflow_consistency"),
                "preanalysis_reason": metrics.get("preanalysis_reason"),
                "category_scores": {
                    "growth": metrics.get("growth_score"),
                    "quality": metrics.get("quality_score"),
                    "valuation": metrics.get("valuation_score"),
                    "momentum": metrics.get("momentum_score"),
                    "risk": metrics.get("risk_score"),
                    "consistency": metrics.get("consistency_score"),
                    "data_quality": metrics.get("data_quality"),
                },
                "market_cap": metrics.get("market_cap"),
                "revenue": metrics.get("revenue"),
                "net_income": metrics.get("net_income"),
                "debt": metrics.get("debt"),
                "forward_pe": metrics.get("forward_pe"),
                "return_on_equity": metrics.get("return_on_equity"),
                "price_to_book": metrics.get("price_to_book"),
                "price_to_sales": metrics.get("price_to_sales"),
                "revenue_growth": metrics.get("revenue_growth"),
                "earnings_growth": metrics.get("earnings_growth"),
                "profit_margins": metrics.get("profit_margins"),
                "operating_margins": metrics.get("operating_margins"),
                "free_cashflow": metrics.get("free_cashflow"),
                "fcf_yield": metrics.get("fcf_yield"),
                "debt_to_equity": metrics.get("debt_to_equity"),
                "roic": metrics.get("roic"),
                "peg_ratio": metrics.get("peg_ratio"),
                "ev_ebitda": metrics.get("ev_ebitda"),
                "ev_sales": metrics.get("ev_sales"),
                "per_z_score": metrics.get("per_z_score"),
                "erp_inverse": metrics.get("erp_inverse"),
                "ev_ebitda_vs_sector": metrics.get("ev_ebitda_vs_sector"),
                "price_margin_divergence": metrics.get("price_margin_divergence"),
                "roic_vs_wacc": metrics.get("roic_vs_wacc"),
                "rsi_20": metrics.get("rsi_20"),
                "ema_breakdown": metrics.get("ema_breakdown"),
                "current_percentile": metrics.get("current_percentile"),
                "position_classification": metrics.get("position_classification"),
                "drawdown": metrics.get("drawdown"),
                "warnings": metrics.get("warnings"),
                "available_metrics": available_metrics,
                "missing_metrics": missing_metrics,
                # Nuevos: noticias de sector y analyst ratings
                "sector_news": {
                    "count": len(ticker_sector_news),
                    "headlines": [n["title"] for n in ticker_sector_news[:2]],
                    "context": "Noticias del sector para análisis macro"
                },
                "company_news": company_news_cache.get(ticker, []),
                "analyst_ratings": ticker_analyst_ratings,
                "target_mean_price": metrics.get("target_mean_price"),
                "analyst_count": metrics.get("analyst_count"),
                "data_quality": metrics.get("data_quality"),
                # NEW: volatility, sector, beta, screeners
                "volatility": volatility,
                "sector": sector,
                "beta": beta,
                "screeners": screeners,
                "screener_score": screener_score,
            }
        )

    action_items: list[dict[str, Any]] = []
    for action in actions:
        action_items.append(
            {
                "ticker": action.ticker,
                "action": action.action,
                "held_shares": action.held_shares,
                "average_cost": action.average_cost,
                "market_value": action.market_value,
                "unrealized_pnl": action.unrealized_pnl,
                "unrealized_pnl_pct": action.unrealized_pnl_pct,
                "current_price": action.current_price,
                "target_price": action.target_price,
                "buy_price": action.buy_price,
                "sell_price": action.sell_price,
                "suggested_shares": action.suggested_shares,
                "reason": action.reason,
            }
        )

    portfolio_positions: list[dict[str, Any]] = []
    for position in positions:
        position_price = None
        selected_entry = selected_by_ticker.get(position.ticker)
        if selected_entry is not None:
            position_price = selected_entry.metrics.get("current_price")
        market_value = (
            float(position_price) * float(position.shares)
            if isinstance(position_price, (int, float))
            else None
        )
        portfolio_positions.append(
            {
                "ticker": position.ticker,
                "shares": position.shares,
                "average_cost": position.average_cost,
                "market_value": market_value,
            }
        )

    available_sections = [
        "portfolio_profile",
        "positions",
        "universe",
        "ranked_candidates",
        "candidate_actions",
        "cash_buffer",
    ]
    missing_sections: list[str] = []
    if not has_current_prices:
        missing_sections.append("current prices")
    if not has_target_prices:
        missing_sections.append("target prices")
    if not has_backtest_returns:
        missing_sections.append("backtest returns")
    if not has_momentum:
        missing_sections.append("momentum data")
    if not has_volume_spike:
        missing_sections.append("volume spike data")
    universe: list[dict[str, Any]] = []
    for entry in full_entries:
        metrics = entry.metrics
        if metrics.get("current_percentile") is None or metrics.get("position_classification") is None:
            try:
                price_stats = calculate_price_statistics(
                    entry.ticker, years=PORTFOLIO_PRICE_HISTORY_YEARS
                )
                for metric_name in (
                    "recommended_buy_price",
                    "recommended_sell_price",
                    "current_percentile",
                    "position_classification",
                    "drawdown",
                ):
                    if metrics.get(metric_name) is None:
                        metrics[metric_name] = getattr(price_stats, metric_name, None)
            except Exception:
                pass
        current_price = metrics.get("current_price")
        target_price = metrics.get("target_mean_price") or metrics.get("target_price")
        backtest_return = getattr(entry, "backtest_return", None)
        momentum_7d = metrics.get("momentum_7d")
        momentum_30d = metrics.get("momentum_30d")
        momentum_90d = metrics.get("momentum_90d")
        volume_spike = metrics.get("volume_spike")
        dividend_yield = metrics.get("dividend_yield") or metrics.get("trailing_annual_dividend_yield") or metrics.get("trailingAnnualDividendYield")
        screener_info = metrics.get("screener_score")
        screeners = metrics.get("screeners", [])
        
        # NEW: Get volatility, sector, beta from DiscoveryEntry
        volatility = getattr(entry, "volatility", None)
        sector = getattr(entry, "sector", None)
        beta = getattr(entry, "beta", None)
        
        # Si screeners está vacío, agregar nota explicativa
        if not screeners:
            screeners_note = "Los screeners no están disponibles en el universo de discover(). El universo de 244 tickers viene de filtros de Yahoo Query, pero esa información no se incluye en el payload actual. Solo se envían los datos fundamentales de los tickers rankeados."
        else:
            screeners_note = None

        # Calcular métricas de sobrevaloración/venta con datos disponibles
        forward_pe = metrics.get("forward_pe")
        erp_inverse = calculate_erp_inverse(forward_pe)

        # Calcular Free Cash Flow Yield para mediano/largo plazo
        free_cashflow = metrics.get("free_cashflow")
        market_cap = metrics.get("market_cap")
        fcf_yield = None
        if free_cashflow is not None and market_cap is not None and market_cap > 0:
            fcf_yield = free_cashflow / market_cap

        # Calcular divergencia precio/margen si hay datos de series históricas
        price_change_pct = metrics.get("price_change_pct")
        margin_change_pct = metrics.get("margin_change_pct")
        price_margin_divergence = calculate_price_margin_divergence(price_change_pct, margin_change_pct)

        # Calcular métricas técnicas (RSI, EMA, Bollinger) si hay datos históricos
        # Reutilizamos las funciones de earnings_screener
        import pandas as pd
        import yfinance as yf

        rsi_14 = None
        rsi_20 = None
        ema_breakdown = None

        try:
            # Intentar obtener datos históricos para cálculos técnicos
            ticker_obj = yf.Ticker(entry.ticker)
            history = ticker_obj.history(period="2y")  # 2 años para suficiente historia

            if not history.empty and len(history) >= 21:
                closes = history["Close"]

                # RSI diario con 14 y 20 periodos (etiquetas honestas; no son
                # RSI semanal/mensual reales, que requerirían resampling).
                if len(closes) >= 14:
                    rsi_14 = _calculate_rsi(closes, period=14)
                if len(closes) >= 20:
                    rsi_20 = _calculate_rsi(closes, period=20)

                # EMA breakdown: ruptura de EMA de 21 días
                if len(closes) >= 21:
                    ema_21 = _calculate_ema(closes, period=21)
                    historical_price = closes.iloc[-1]
                    if ema_21 is not None and historical_price is not None:
                        # Si precio < EMA21, hay ruptura bajista
                        ema_breakdown = historical_price < ema_21
        except Exception:
            # Si falla el cálculo técnico, dejar como None
            pass

        # per_z_score requiere PE histórico real (serie de EPS), que no está
        # disponible en este flujo. No se fabrica una serie simulada: sin dato
        # real la métrica queda ausente para que la IA no decida sobre ruido.
        per_z_score = None

        # Calcular ev_ebitda_vs_sector si hay datos de comparables
        ev_ebitda_vs_sector = None
        try:
            from investmentops.config import load_config
            cfg = load_config()
            comparables_provider = FMPComparablesProvider()
            comparables_data = comparables_provider.fetch(ticker)

            if comparables_data and comparables_data.payload:
                peers = comparables_data.payload.get("peers", [])
                if peers:
                    # Calcular promedio EV/EBITDA del sector usando los comparables
                    ev_ebitda_values = []
                    for peer in peers:
                        peer_ev_ebitda = peer.get("evEbitda")
                        if peer_ev_ebitda is not None:
                            ev_ebitda_values.append(peer_ev_ebitda)

                    if ev_ebitda_values:
                        sector_avg_ev_ebitda = sum(ev_ebitda_values) / len(ev_ebitda_values)
                        current_ev_ebitda = metrics.get("ev_ebitda")
                        if current_ev_ebitda is not None:
                            ev_ebitda_vs_sector = calculate_ev_ebitda_vs_sector(current_ev_ebitda, sector_avg_ev_ebitda)
        except Exception:
            # Si falla la obtención de comparables, dejar como None
            pass

        # Calcular roic_vs_wacc si hay datos disponibles
        roic_vs_wacc = None
        roic = metrics.get("roic")
        if roic is not None:
            # Aproximación de WACC usando datos disponibles
            # WACC = (E/V) * Re + (D/V) * Rd * (1 - Tc)
            # E/V = ratio equity to value (usamos debt_to_equity inverso)
            # Re = cost of equity (aprox: risk_free_rate + beta * market_risk_premium)
            # Rd = cost of debt (aprox: current interest rates)
            # Tc = corporate tax rate (aprox: 21% US)

            try:
                beta = getattr(entry, "beta", None) or 1.0
                debt_to_equity = metrics.get("debt_to_equity")
                risk_free_rate = 0.04  # 4% como default
                market_risk_premium = 0.06  # 6% como default
                corporate_tax_rate = 0.21  # 21% US

                if debt_to_equity is not None:
                    # Calcular E/V y D/V
                    equity_ratio = 1.0 / (1.0 + debt_to_equity)
                    debt_ratio = debt_to_equity / (1.0 + debt_to_equity)

                    # Cost of equity (CAPM)
                    cost_of_equity = risk_free_rate + beta * market_risk_premium

                    # Cost of debt (aprox 6% actual)
                    cost_of_debt = 0.06

                    # WACC
                    wacc = (equity_ratio * cost_of_equity) + (debt_ratio * cost_of_debt * (1 - corporate_tax_rate))

                    roic_vs_wacc = calculate_roic_vs_wacc(roic, wacc)
            except Exception:
                # Si falla el cálculo de WACC, dejar como None
                pass

        # Actualizar metrics con las nuevas métricas
        metrics["erp_inverse"] = erp_inverse
        metrics["fcf_yield"] = fcf_yield
        metrics["price_margin_divergence"] = price_margin_divergence
        metrics["rsi_14"] = rsi_14
        metrics["rsi_20"] = rsi_20
        metrics["ema_breakdown"] = ema_breakdown
        metrics["per_z_score"] = per_z_score
        metrics["ev_ebitda_vs_sector"] = ev_ebitda_vs_sector
        metrics["roic_vs_wacc"] = roic_vs_wacc

        available_metrics: list[str] = []
        missing_metrics: list[str] = []
        for metric_name, metric_value in (
            ("current_price", current_price),
            ("target_price", target_price),
            ("backtest_return", backtest_return),
            ("momentum_7d", momentum_7d),
            ("momentum_30d", momentum_30d),
            ("momentum_90d", momentum_90d),
            ("volume_spike", volume_spike),
            ("dividend_yield", dividend_yield),
            # Nuevas métricas de liquidez
            ("current_ratio", metrics.get("current_ratio")),
            ("liquidity_score", metrics.get("liquidity_score")),
            # Nuevas métricas de flujo de caja
            ("free_cashflow", metrics.get("free_cashflow")),
            ("operating_cashflow", metrics.get("operating_cashflow")),
            # Nuevas métricas de rentabilidad
            ("profit_margins", metrics.get("profit_margins")),
            ("operating_margins", metrics.get("operating_margins")),
            ("return_on_assets", metrics.get("return_on_assets")),
            # Nuevas métricas de calidad calculadas
            ("quality_score", metrics.get("quality_score")),
            ("profitability_score", metrics.get("profitability_score")),
            ("consistency_score", metrics.get("consistency_score")),
            ("margin_consistency", metrics.get("margin_consistency")),
            ("roe_consistency", metrics.get("roe_consistency")),
            ("cashflow_consistency", metrics.get("cashflow_consistency")),
            # Nuevas métricas de crecimiento
            ("revenue_growth", metrics.get("revenue_growth")),
            ("earnings_growth", metrics.get("earnings_growth")),
            # Nuevas métricas de deuda
            ("debt_to_equity", metrics.get("debt_to_equity")),
            # Nuevas métricas institucionales
            ("institutional_percent", metrics.get("institutional_percent")),
            ("institutional_score", metrics.get("institutional_score")),
            # Nuevas métricas de valoración
            ("price_to_sales", metrics.get("price_to_sales")),
            # Métricas de sobrevaloración/venta
            ("per_z_score", metrics.get("per_z_score")),
            ("erp_inverse", metrics.get("erp_inverse")),
            ("ev_ebitda_vs_sector", metrics.get("ev_ebitda_vs_sector")),
            ("price_margin_divergence", metrics.get("price_margin_divergence")),
            ("roic_vs_wacc", metrics.get("roic_vs_wacc")),
            ("rsi_14", metrics.get("rsi_14")),
            ("rsi_20", metrics.get("rsi_20")),
            ("ema_breakdown", metrics.get("ema_breakdown")),
            # Métricas clave para mediano/largo plazo
            ("fcf_yield", metrics.get("fcf_yield")),
            # Advertencias
            ("warnings", metrics.get("warnings")),
            # Nota sobre disponibilidad de métricas específicas
            ("consistency_metrics_note", "Las métricas de consistencia específicas (margin/roe/cashflow) solo se calculan cuando hay suficientes datos históricos y márgenes positivos. Algunas empresas pueden no tener estos datos disponibles por su naturaleza financiera o por falta de información en balance sheet."),
            # Nota sobre screeners
            ("screeners_note", screeners_note if not screeners else None),
            # Nuevas métricas de price_statistics (solo datos útiles, no señales binarias)
            ("recommended_buy_price", metrics.get("recommended_buy_price")),
            ("recommended_sell_price", metrics.get("recommended_sell_price")),
            ("current_percentile", metrics.get("current_percentile")),
            ("position_classification", metrics.get("position_classification")),
            ("volatility", volatility),  # NEW: Use volatility from DiscoveryEntry
            ("drawdown", metrics.get("drawdown")),
        ):
            # Skip explanatory note entries from availability lists
            if metric_name.endswith("_note"):
                continue
            if metric_value is not None:
                available_metrics.append(metric_name)
            else:
                missing_metrics.append(metric_name)
        pass

        universe.append(
            {
                "ticker": entry.ticker,
                "score": entry.score,
                "current_price": current_price,
                "target_price": target_price,
                "backtest_return": backtest_return,
                "momentum_7d": momentum_7d,
                "momentum_30d": momentum_30d,
                "momentum_90d": momentum_90d,
                "momentum_reversal": momentum_reversal,
                "volume_spike": volume_spike,
                "dividend_yield": dividend_yield,
                "preanalysis_reason": metrics.get("preanalysis_reason"),
                "screener_score": screener_info,
                "screeners": screeners,
                "category_scores": {
                    "growth": metrics.get("growth_score"),
                    "quality": metrics.get("quality_score"),
                    "valuation": metrics.get("valuation_score"),
                    "momentum": metrics.get("momentum_score"),
                    "risk": metrics.get("risk_score"),
                    "consistency": metrics.get("consistency_score"),
                    "data_quality": metrics.get("data_quality"),
                },
                "market_cap": metrics.get("market_cap"),
                "revenue": metrics.get("revenue"),
                "net_income": metrics.get("net_income"),
                "debt": metrics.get("debt"),
                "forward_pe": metrics.get("forward_pe"),
                "return_on_equity": metrics.get("return_on_equity"),
                # Nuevas métricas de liquidez
                "current_ratio": metrics.get("current_ratio"),
                "liquidity_score": metrics.get("liquidity_score"),
                # Nuevas métricas de flujo de caja
                "free_cashflow": metrics.get("free_cashflow"),
                "operating_cashflow": metrics.get("operating_cashflow"),
                "fcf_yield": metrics.get("fcf_yield"),  # Free Cash Flow Yield para mediano/largo plazo
                # Nuevas métricas de rentabilidad
                "profit_margins": metrics.get("profit_margins"),
                "operating_margins": metrics.get("operating_margins"),
                "return_on_assets": metrics.get("return_on_assets"),
                # Nuevas métricas de calidad calculadas
                "quality_score": metrics.get("quality_score"),
                "profitability_score": metrics.get("profitability_score"),
                "consistency_score": metrics.get("consistency_score"),
                "margin_consistency": metrics.get("margin_consistency"),
                "roe_consistency": metrics.get("roe_consistency"),
                "cashflow_consistency": metrics.get("cashflow_consistency"),
                # Nuevas métricas de crecimiento
                "revenue_growth": metrics.get("revenue_growth"),
                "earnings_growth": metrics.get("earnings_growth"),
                # Nuevas métricas de deuda
                "debt_to_equity": metrics.get("debt_to_equity"),
                # Nuevas métricas institucionales
                "institutional_percent": metrics.get("institutional_percent"),
                "institutional_score": metrics.get("institutional_score"),
                # Nuevas métricas de valoración
                "price_to_sales": metrics.get("price_to_sales"),
                # Métricas de sobrevaloración/venta
                "per_z_score": metrics.get("per_z_score"),
                "erp_inverse": metrics.get("erp_inverse"),
                "ev_ebitda_vs_sector": metrics.get("ev_ebitda_vs_sector"),
                "price_margin_divergence": metrics.get("price_margin_divergence"),
                "roic_vs_wacc": metrics.get("roic_vs_wacc"),
                "rsi_14": metrics.get("rsi_14"),
                "rsi_20": metrics.get("rsi_20"),
                "ema_breakdown": metrics.get("ema_breakdown"),
                # Advertencias y razones
                "warnings": metrics.get("warnings"),
                # Métricas de price_statistics (solo datos útiles, NO señales binarias para evitar contradicciones)
                "recommended_buy_price": metrics.get("recommended_buy_price"),
                "recommended_sell_price": metrics.get("recommended_sell_price"),
                "current_percentile": metrics.get("current_percentile"),
                "position_classification": metrics.get("position_classification"),
                # NEW: Use volatility, sector, beta from DiscoveryEntry (not from metrics)
                "volatility": volatility,
                "sector": sector,
                "beta": beta,
                "drawdown": metrics.get("drawdown"),
                "available_metrics": available_metrics,
                "missing_metrics": missing_metrics,
                "target_mean_price": metrics.get("target_mean_price"),
                "analyst_count": metrics.get("analyst_count"),
                "data_quality": metrics.get("data_quality"),
            }
        )

    return {
        "portfolio_profile": {
            "cash": portfolio_cash,
            "risk_profile": risk_profile,
            "cash_buffer": cash_buffer,
            "portfolio_value": portfolio_value,
            "holdings_count": len(holdings_list),
            "holdings_tickers": list(holdings_list),
            "fractional_shares_allowed": True,
            "investment_horizon": PORTFOLIO_INVESTMENT_HORIZON,
        },
        "positions": portfolio_positions,
        "universe_size": len(full_entries),  # Número real de empresas enviadas a la IA
        "universe": universe,
        "ranked_candidates": candidates,
        "candidate_actions": action_items,
        "analysis_context": build_analysis_context(
            available_sections=available_sections,
            missing_sections=missing_sections,
            notes=(
                f"Perfil de riesgo: {risk_profile}.",
                f"Efectivo disponible: {portfolio_cash:.2f}.",
                f"Horizonte de inversión: {PORTFOLIO_INVESTMENT_HORIZON}; los targets de analistas son referencias aproximadas de 12 meses.",
                "Si algunas métricas no están disponibles en yfinance, menciónalo como una limitación.",
                "El usuario puede comprar acciones fraccionarias; sugiere asignaciones basadas en porcentajes y no solo en cantidades enteras de acciones.",
            ),
        ),
    }


AI_SUMMARY_SHORTLIST_LIMIT = 30
PORTFOLIO_PRICE_HISTORY_YEARS = 2
PORTFOLIO_INVESTMENT_HORIZON = "12-24 meses"


def _build_ai_signal_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Crea una vista limpia del payload para la IA sin notas de debug ni ruido.

    El payload completo sigue existiendo para compatibilidad y depuración, pero
    el modelo recibe una versión reducida con los campos que realmente importan
    para tomar una decisión de trading o portfolio.
    """
    context = data.get("analysis_context") or {}
    notes = context.get("notes") or ()
    clean_notes: list[str] = []
    for note in notes:
        text = str(note)
        lowered = text.lower()
        if "screeners" in lowered or "consistency" in lowered:
            continue
        clean_notes.append(text)

    fraction_note = next((note for note in clean_notes if "fraccion" in note.lower()), None)
    if fraction_note is not None:
        clean_notes = [note for note in clean_notes if note != fraction_note]
        clean_notes.insert(0, fraction_note)
    clean_notes = clean_notes[:4]

    ranked_candidates = data.get("ranked_candidates") or []
    clean_candidates: list[dict[str, Any]] = []
    for item in ranked_candidates[:AI_SUMMARY_SHORTLIST_LIMIT]:
        if not isinstance(item, dict):
            continue
        candidate = {
            "ticker": item.get("ticker"),
            "score": item.get("score"),
            "current_price": item.get("current_price"),
            "target_price": item.get("target_price"),
            "rsi_14": item.get("rsi_14"),
            "ema_9": item.get("ema_9"),
            "ema_21": item.get("ema_21"),
            "ema_signal": item.get("ema_signal"),
            "bollinger_upper": item.get("bollinger_upper"),
            "bollinger_lower": item.get("bollinger_lower"),
            "bollinger_position": item.get("bollinger_position"),
            "rvol": item.get("rvol"),
            "rvol_signal": item.get("rvol_signal"),
            "current_volume": item.get("current_volume"),
            "average_volume": item.get("average_volume"),
            "liquidity_score": item.get("liquidity_score"),
            "backtest_return": item.get("backtest_return"),
            "momentum_7d": item.get("momentum_7d"),
            "momentum_30d": item.get("momentum_30d"),
            "momentum_90d": item.get("momentum_90d"),
            "momentum_reversal": item.get("momentum_reversal"),
            "volume_spike": item.get("volume_spike"),
            "market_cap": item.get("market_cap"),
            "revenue": item.get("revenue"),
            "net_income": item.get("net_income"),
            "debt": item.get("debt"),
            "beta": item.get("beta"),
            "volatility": item.get("volatility"),
            "sector": item.get("sector"),
            "dividend_yield": item.get("dividend_yield"),
            "forward_pe": item.get("forward_pe"),
            "return_on_equity": item.get("return_on_equity"),
            "price_to_book": item.get("price_to_book"),
            "price_to_sales": item.get("price_to_sales"),
            "revenue_growth": item.get("revenue_growth"),
            "earnings_growth": item.get("earnings_growth"),
            "profit_margins": item.get("profit_margins"),
            "operating_margins": item.get("operating_margins"),
            "free_cashflow": item.get("free_cashflow"),
            "fcf_yield": item.get("fcf_yield"),
            "debt_to_equity": item.get("debt_to_equity"),
            "roic": item.get("roic"),
            "peg_ratio": item.get("peg_ratio"),
            "ev_ebitda": item.get("ev_ebitda"),
            "ev_sales": item.get("ev_sales"),
            "per_z_score": item.get("per_z_score"),
            "erp_inverse": item.get("erp_inverse"),
            "ev_ebitda_vs_sector": item.get("ev_ebitda_vs_sector"),
            "price_margin_divergence": item.get("price_margin_divergence"),
            "roic_vs_wacc": item.get("roic_vs_wacc"),
            "rsi_20": item.get("rsi_20"),
            "ema_breakdown": item.get("ema_breakdown"),
            "current_percentile": item.get("current_percentile"),
            "position_classification": item.get("position_classification"),
            "drawdown": item.get("drawdown"),
            "recommendation_key": item.get("recommendation_key"),
            "category_scores": item.get("category_scores") or {},
            "preanalysis_reason": item.get("preanalysis_reason"),
            "warnings": item.get("warnings"),
            "screeners": item.get("screeners") or [],
            "screener_score": item.get("screener_score"),
            "sector_news": item.get("sector_news") or {},
            "company_news": item.get("company_news") or [],
            "analyst_ratings": item.get("analyst_ratings") or {},
            "target_mean_price": item.get("target_mean_price"),
            "analyst_count": item.get("analyst_count"),
            "data_quality": item.get("data_quality"),
            "available_metrics": item.get("available_metrics") or [],
            "missing_metrics": item.get("missing_metrics") or [],
        }
        clean_candidates.append(candidate)

    universe = data.get("universe") or []
    clean_universe: list[dict[str, Any]] = []
    for item in universe[:AI_SUMMARY_SHORTLIST_LIMIT]:
        if not isinstance(item, dict):
            continue
        
        # NEW: Get SEC Edgar data for regulatory context
        ticker = item.get("ticker")
        sec_data = None
        if ticker:
            try:
                from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights
                
                # Get recent filings metadata (limit to 3 for context)
                filings_meta = fetch_filings_metadata(ticker, limit=3)
                if filings_meta:
                    latest_filing = filings_meta[0]
                    sec_data = {
                        "latest_filing_form": latest_filing.get("form"),
                        "latest_filing_date": latest_filing.get("filing_date"),
                        "latest_filing_href": latest_filing.get("filing_href"),
                    }
                    
                    # Get insights for risk assessment (only if available)
                    insights = analyze_filings_for_insights(ticker, limit=1)
                    if insights:
                        ins = insights[0]
                        sec_data["has_material_8k"] = ins.get("material_8k", False)
                        sec_data["guidance_change"] = ins.get("guidance_change")
                        # Don't include MD&A excerpt in AI payload to avoid noise
            except Exception:
                # Don't block AI if SEC data fails - financial data is sufficient
                sec_data = None
        
        clean_universe.append({
            "ticker": item.get("ticker"),
            "score": item.get("score"),
            "current_price": item.get("current_price"),
            "target_price": item.get("target_price"),
            "backtest_return": item.get("backtest_return"),
            "momentum_7d": item.get("momentum_7d"),
            "momentum_30d": item.get("momentum_30d"),
            "momentum_90d": item.get("momentum_90d"),
            "momentum_reversal": item.get("momentum_reversal"),
            "volume_spike": item.get("volume_spike"),
            "market_cap": item.get("market_cap"),
            "forward_pe": item.get("forward_pe"),
            "return_on_equity": item.get("return_on_equity"),
            "quality_score": item.get("quality_score"),
            "data_quality": item.get("data_quality"),
            "revenue_growth": item.get("revenue_growth"),
            "earnings_growth": item.get("earnings_growth"),
            "debt_to_equity": item.get("debt_to_equity"),
            "institutional_percent": item.get("institutional_percent"),
            "screeners": item.get("screeners") or [],
            "screener_score": item.get("screener_score"),  # NEW: Add explicit screener_score
            "available_metrics": item.get("available_metrics") or [],
            "missing_metrics": item.get("missing_metrics") or [],
            # NEW: Include volatility, sector, beta
            "volatility": item.get("volatility"),
            "sector": item.get("sector"),
            "beta": item.get("beta"),
            # NEW: Enhanced data from 3 providers for AI confidence
            "profit_margins": item.get("profit_margins"),
            "operating_margins": item.get("operating_margins"),
            "return_on_assets": item.get("return_on_assets"),
            "dividend_yield": item.get("dividend_yield"),
            "current_ratio": item.get("current_ratio"),
            "price_to_book": item.get("price_to_book"),
            "price_to_sales": item.get("price_to_sales"),
            "consistency_score": item.get("consistency_score"),
            "margin_consistency": item.get("margin_consistency"),
            "roe_consistency": item.get("roe_consistency"),
            "cashflow_consistency": item.get("cashflow_consistency"),
            "recommended_buy_price": item.get("recommended_buy_price"),
            "recommended_sell_price": item.get("recommended_sell_price"),
            "current_percentile": item.get("current_percentile"),
            "position_classification": item.get("position_classification"),
            "drawdown": item.get("drawdown"),
            # NEW: SEC Edgar data for regulatory context (complements financial data)
            "sec_data": sec_data,
        })

    action_items = data.get("candidate_actions") or []
    clean_actions: list[dict[str, Any]] = []
    for action in action_items:
        if not isinstance(action, dict):
            continue
        clean_actions.append({
            "ticker": action.get("ticker"),
            "action": action.get("action"),
            "current_price": action.get("current_price"),
            "target_price": action.get("target_price"),
            "buy_price": action.get("buy_price"),
            "sell_price": action.get("sell_price"),
            "suggested_shares": action.get("suggested_shares"),
            "reason": action.get("reason"),
        })

    return {
        "portfolio_profile": data.get("portfolio_profile") or {},
        "price_recommendations": data.get("price_recommendations") or {},
        "positions": data.get("positions") or [],
        "analysis_context": {
            "available_sections": context.get("available_sections") or [],
            "missing_sections": context.get("missing_sections") or [],
            "notes": clean_notes,
            "partial_data_is_normal": True,
            # NEW: Add data sources information for AI confidence
            "data_sources": {
                "primary": "Financial Modeling Prep (FMP)",
                "fallback_1": "yfinance",
                "fallback_2": "Alpha Vantage",
                "sec_filings": "SEC EDGAR",
                "description": "Data from multiple providers with automatic fallback for maximum coverage"
            },
            # NEW: Add analyst ratings context if available
            "analyst_ratings_available": any(
                isinstance(ev, dict)
                and (bool(ev.get("analyst_ratings")) or ev.get("target_mean_price") is not None)
                for ev in ranked_candidates
            ),
            # NEW: Add sector news context if available
            "sector_news_available": bool(context.get("has_sector_news")) or any(
                isinstance(ev, dict) and bool(ev.get("sector_news")) for ev in ranked_candidates
            ),
        },
        "precision_focus": {
            "use_only_signal_data": True,
            "ignore_debug_notes": True,
            "prefer_ranked_candidates": True,
        },
        "market_regime": data.get("market_regime") or {},
        "universe_size": data.get("universe_size"),
        "ranked_candidates": clean_candidates,
        "universe": clean_universe,
        "candidate_actions": clean_actions,
    }


def _classify_market_regime(price: float | None, sma200: float | None) -> str:
    """Clasifica el régimen de mercado según el S&P 500 vs su SMA200.

    ``"RISK_ON"`` si el índice está por encima de su media móvil de 200 días,
    ``"RISK_OFF"`` si está por debajo, y ``"UNKNOWN"`` si no hay datos.
    """
    if price is None or sma200 is None or sma200 <= 0:
        return "UNKNOWN"
    return "RISK_ON" if price > sma200 else "RISK_OFF"


_MARKET_REGIME_CACHE: dict[str, Any] | None = None


def _fetch_market_regime() -> dict[str, Any]:
    """Régimen de mercado: S&P 500 vs su media móvil de 200 días.

    Base estadística (AQR / O'Neil): cuando el S&P 500 cotiza por debajo de su
    SMA200, la mayoría de las acciones cae con el índice y las estrategias de
    momentum/compra fallan con más frecuencia. En ese régimen conviene
    priorizar efectivo. Se cachea a nivel de módulo para no refetchearlo por
    cada resumen.
    """
    global _MARKET_REGIME_CACHE
    if _MARKET_REGIME_CACHE is not None:
        return _MARKET_REGIME_CACHE
    result: dict[str, Any] = {
        "regime": "UNKNOWN",
        "spx_above_sma200": None,
        "spx_price": None,
        "sma200": None,
    }
    try:
        import yfinance as yf
        import pandas as pd

        benchmark = yf.Ticker("^GSPC")
        history = benchmark.history(period="1y", interval="1d")
        closes = pd.to_numeric(history["Close"], errors="coerce").dropna()
        if len(closes) >= 200:
            price = float(closes.iloc[-1])
            sma200 = float(closes.tail(200).mean())
            result = {
                "regime": _classify_market_regime(price, sma200),
                "spx_above_sma200": price > sma200,
                "spx_price": round(price, 2),
                "sma200": round(sma200, 2),
            }
    except Exception:
        pass
    _MARKET_REGIME_CACHE = result
    return result


def _summarize_portfolio_with_ai(
    selected: Sequence[DiscoveryEntry],
    ranked_candidates: Sequence[tuple[str, float]],
    actions: Sequence[PortfolioAction],
    portfolio_cash: float,
    risk_profile: str,
    cash_buffer: float,
    portfolio_value: float,
    positions: Sequence[PortfolioPosition],
    holdings_list: Sequence[str],
    *,
    universe_size: int | None = None,
    config: dict[str, Any] | None = None,
) -> str | None:
    try:
        cfg = config if config is not None else load_config()
        prompt = load_prompt("portfolio")
        custom_instruction = (
            "\n\nFORMATO ESTRICTO DEL RESUMEN: "
            "No muestres razonamiento paso a paso ni deliberaciones internas. Evalúa las 30 empresas recibidas antes de decidir. "
            "Responde solo con: 1) decisión global BUY, HOLD o WAIT; 2) todas las compras que realmente cumplan los criterios, "
            "sin un límite artificial de cantidad; "
            "3) efectivo que se usaría y efectivo que se conservaría; 4) una razón breve y datos clave por acción; "
            "5) condición que invalidaría cada acción. Si ninguna empresa cumple los criterios de entrada, responde WAIT "
            "y di explícitamente que conservar el efectivo es la decisión correcta. Nunca recomiendes comprar solo porque hay efectivo disponible. "
            "\n\nINSTRUCCIÓN PARA RECOMENDACIONES DE PRECIOS: "
            "Para CADA empresa que recomiendes comprar o mantener, debes incluir siempre dos precios: "
            "1) PRECIO DE ENTRADA (entry_price): el único precio con el que vale la pena COMPRAR o aumentar posición. "
            "2) PRECIO DE SALIDA (exit_price): el precio con el que debe VENDER la posición si se alcanza. "
            "Formato esperado: 'Ticker: COMPRAR a $XX.XX (entrada) | VENDER a $YY.YY (salida) | Razón: [breve explicación]'. "
            "Si recomiendas MANTENER, proporciona solo el exit_price. "
            "Si recomiendas VENDER, proporciona solo el precio al que ya se debió haber vendido. "
            "El objetivo es que el trader tenga precios específicos para tomar acciones concretas. "
            "HORIZONTE OBLIGATORIO: evalúa las compras para 12-24 meses como máximo. "
            "Trata target_mean_price como referencia aproximada de 12 meses, no como promesa ni como objetivo de largo plazo. "
            "Si la evidencia solo sirve para más de 2 años, responde WAIT y dilo explícitamente. "
            "MOMENTUM PARA VENDER O REDUCIR POSICIONES EXISTENTES: para decidir VENDER usa principalmente momentum_7d (semanal), "
            "no momentum_30d/90d. Un momentum_30d positivo puede deberse solo a un pico de inicios de mes mientras la semana "
            "ya está cayendo; en ese caso momentum_reversal estará marcado y debes VENDER/REDUCIR aunque el 30d siga verde. "
            "El 30d/90d sirve para la tendencia de 12-24 meses (compras), no para el timing de salida. "
            "RÉGIMEN DE MERCADO: revisa market_regime. Si regime == 'RISK_OFF' (S&P 500 bajo su media móvil de 200 días), "
            "reduce la agresividad y prioriza conservar efectivo aunque haya candidatos con buen score."
        )
        prompt = f"{prompt}{custom_instruction}"
        selection = resolve_agent_provider("portfolio", cfg)
        try:
            provider = build_ai_provider(selection.provider, config=cfg, timeout=600.0)
        except TypeError:
            provider = build_ai_provider(selection.provider, config=cfg)
            if hasattr(provider, "_timeout"):
                provider._timeout = 600.0
        # Keep the AI summary payload at 30 companies so it receives more
        # evidence without exceeding a manageable token budget.
        ai_selected = _slice_portfolio_shortlist(
            selected,
            AI_SUMMARY_SHORTLIST_LIMIT,
            config=cfg,
        )
        data = _build_portfolio_summary_data(
            selected=ai_selected,
            ranked_candidates=ranked_candidates,
            actions=actions,
            portfolio_cash=portfolio_cash,
            risk_profile=risk_profile,
            cash_buffer=cash_buffer,
            portfolio_value=portfolio_value,
            positions=positions,
            holdings_list=holdings_list,
            all_entries=ai_selected,
        )
        # Add price recommendation context to the payload
        data["price_recommendations"] = {
            "entry_price_label": "Único precio con el que vale la pena comprar o aumentar posición",
            "exit_price_label": "Precio con el que debe vender la posición si se alcanza",
            "investment_horizon": PORTFOLIO_INVESTMENT_HORIZON,
            "target_price_horizon": "Los targets de analistas son referencias aproximadas de 12 meses; no son objetivos de más de 2 años.",
            "format_expected": "Ticker: COMPRAR a $XX.XX (entrada) | VENDER a $YY.YY (salida) | Razón: [explicación]",
        }
        # Régimen de mercado (S&P 500 vs SMA200) como contexto de riesgo.
        data["market_regime"] = _fetch_market_regime()

        if (cfg.get("output") or {}).get("save_ai_payloads", False):
            import json as _json
            with open('.tmp_last_ai_payload.json', 'w', encoding='utf-8') as _f:
                _f.write(_json.dumps(data, default=str, ensure_ascii=False, indent=2))

        ai_payload = _build_ai_signal_payload(data)
        ai_payload["command_type"] = "portfolio"
        if (cfg.get("output") or {}).get("save_ai_payloads", False):
            import json as _json
            with open('.tmp_last_ai_signal_payload.json', 'w', encoding='utf-8') as _f:
                _f.write(_json.dumps(ai_payload, default=str, ensure_ascii=False, indent=2))
        response = provider.complete(prompt, data=ai_payload)
        raw_response = str(response.content)
        compacted = _compact_portfolio_ai_summary(raw_response)
        known_tickers = [entry.ticker for entry in ai_selected]

        # 1) Acciones explícitas "TICKER: COMPRAR/VENDER..." — señal fuerte.
        if _parse_ai_portfolio_actions(raw_response, known_tickers):
            return compacted

        # 2) Descartar deliberación/eco de instrucciones ANTES de interpretar
        # una palabra suelta como decisión (evita falsos positivos del tipo
        # "1) BUY, 2) HOLD, 3) WAIT" dentro de un párrafo de razonamiento).
        lowered_response = raw_response.lower()
        if any(
            marker in lowered_response
            for marker in (
                "we need to",
                "according to the instructions",
                "the command_type is",
                "we have cash",
                "let's analyze",
                "i will analyze",
                "según las instrucciones",
                "vamos a analizar",
                "necesitamos analizar",
                "tenemos que",
            )
        ):
            return None

        # 3) Decisión global explícita: "Decisión global: BUY" o lista numerada
        # "1) BUY" (formato que devuelven algunos modelos). Con MULTILINE para
        # anclar los números al inicio de línea.
        decision_pattern = re.compile(
            r"(?:"
            r"(?:decisi[oó]n(?:\s+global|\s+principal)?|decision|recommendation|recomendaci[oó]n)\s*[:\-]\s*"
            r"|^\s*\d+\s*[\)\.\-]\s*"
            r")"
            r"(?:\*\*)?\s*(BUY|COMPRAR|WAIT|HOLD|SELL|ESPERAR|MANTENER|VENDER)\b",
            re.IGNORECASE | re.MULTILINE,
        )
        if decision_pattern.search(raw_response):
            return compacted
        return None
    except Exception as exc:
        # Log the specific error for debugging and return error message
        import logging
        error_msg = f"Error generando resumen de IA: {type(exc).__name__}: {str(exc)}"
        logging.error(error_msg)
        return error_msg


def _compact_portfolio_ai_summary(text: str) -> str:
    """Conserva la conclusión accionable y su justificación resumida."""
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    decision_pattern = re.compile(
        r"(?:decisi[oó]n(?:\s+global|\s+principal)?|decision)\s*[:\-]\s*"
        r"(?:\*\*)?\s*(BUY|SELL|HOLD|WAIT|COMPRAR|VENDER|MANTENER|ESPERAR)\b",
        re.IGNORECASE,
    )
    action_pattern = re.compile(
        r"^(?:[-*]\s*)?(?:\*\*)?[A-Z][A-Z0-9.-]{0,9}\*{0,2}\s*:\s*\*{0,2}\s*"
        r"(?:COMPRAR|BUY|VENDER|SELL|MANTENER|HOLD|ESPERAR|WAIT)\b",
        re.IGNORECASE,
    )
    natural_action_pattern = re.compile(
        r"^(?:[-*]\s*)?(?:COMPRAR|BUY|VENDER|SELL|MANTENER|HOLD|ESPERAR|WAIT)\b"
        r"(?:\s*$|\s+[0-9]+(?:\.[0-9]+)?\s+(?:acciones?|shares?)\b"
        r"|\s+(?:de|en|for)\s+(?:\*\*)?[A-Z][A-Z0-9.-]{0,9}\b)",
        re.IGNORECASE,
    )
    labelled_action_pattern = re.compile(
        r"^(?:[-*]\s*)?(?:\*\*)?(?:acci[oó]n|raz[oó]n)(?:\*\*)?\s*:",
        re.IGNORECASE,
    )
    compacted: list[str] = []
    for line in lines:
        lowered = line.lower()
        if any(
            marker in lowered
            for marker in (
                "we need to",
                "we should analyze",
                "let's analyze",
                "i will analyze",
                "according to the instructions",
                "step-by-step",
                "deliberation",
                "razonamiento interno",
                "voy a analizar",
                "debemos analizar",
            )
        ):
            continue
        decision_match = decision_pattern.search(line)
        if decision_match:
            decision = decision_match.group(1).upper()
            compacted.append(f"**Decisión global:** {decision}")
            continue
        if action_pattern.match(line) or natural_action_pattern.match(line):
            compacted.append(line)
            continue
        if labelled_action_pattern.match(line):
            compacted.append(line)
            continue
        if lowered.startswith(("- efectivo", "efectivo", "- cash", "cash")):
            compacted.append(line)
            continue
        if any(
            label in lowered
            for label in (
                "motivo",
                "razón",
                "reason",
                "riesgo",
                "risk",
                "invalid",
                "invalidación",
                "condición",
                "condition",
                "entrada",
                "salida",
                "conservar el efectivo",
            )
        ):
            compacted.append(line)
    return "\n".join(compacted[: AI_SUMMARY_SHORTLIST_LIMIT + 2]) or (lines[0] if lines else "WAIT\n- Motivo: La IA no entregó una decisión ejecutable.")


def _parse_ai_portfolio_actions(
    text: str,
    known_tickers: Sequence[str],
) -> list[dict[str, Any]]:
    """Extrae acciones explícitas de la respuesta compacta de la IA."""
    known = {ticker.upper() for ticker in known_tickers}
    explicit_pattern = re.compile(
        r"(?:^|[-*]\s*)([A-Z][A-Z0-9.-]{0,9})\s*:\s*"
        r"(COMPRAR|BUY|VENDER|SELL|MANTENER|HOLD|ESPERAR|WAIT)\b",
        re.IGNORECASE,
    )
    natural_pattern = re.compile(
        r"^(?:[-*]\s*)?(COMPRAR|BUY|VENDER|SELL|MANTENER|HOLD|ESPERAR|WAIT)\b"
        r"(?:\s+[0-9]+(?:\.[0-9]+)?\s+(?:acciones?|shares?))?"
        r"(?:\s+(?:de|en|for)\s+)?(?:\*\*)?([A-Z][A-Z0-9.-]{0,9})\b",
        re.IGNORECASE,
    )
    actions: list[dict[str, Any]] = []
    action_by_ticker: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        normalized_line = line.strip().replace("**", "")
        normalized_line = re.sub(r"^[-*]\s+", "", normalized_line)
        match = explicit_pattern.search(normalized_line) or natural_pattern.search(normalized_line)
        if match is None:
            continue
        if match.re is explicit_pattern:
            ticker = match.group(1).upper()
            action_text = match.group(2).upper()
        else:
            action_text = match.group(1).upper()
            ticker = match.group(2).upper()
        if ticker not in known:
            continue
        action = {
            "COMPRAR": "buy", "BUY": "buy",
            "VENDER": "sell", "SELL": "sell",
            "MANTENER": "hold", "HOLD": "hold",
            "ESPERAR": "wait", "WAIT": "wait",
        }[action_text]
        prices = [float(value) for value in re.findall(r"\$([0-9]+(?:\.[0-9]+)?)", line)]
        parsed_action = {
            "ticker": ticker,
            "action": action,
            "buy_price": prices[0] if action == "buy" and prices else None,
            "sell_price": (
                prices[-1]
                if action in {"buy", "sell"} and prices and (action == "sell" or len(prices) > 1)
                else None
            ),
        }
        previous = action_by_ticker.get(ticker)
        if previous is None or any(
            parsed_action[key] is not None for key in ("buy_price", "sell_price")
        ):
            action_by_ticker[ticker] = parsed_action
    return list(action_by_ticker.values())

def _reconcile_actions_with_ai(
    ai_summary: str,
    actions: Sequence[PortfolioAction],
    *,
    portfolio_cash: float,
    cash_buffer: float,
    portfolio_value: float,
    max_position_pct: float,
) -> tuple[list[PortfolioAction], str | None]:
    """Hace que las acciones finales sigan la selección explícita de la IA."""
    parsed = _parse_ai_portfolio_actions(ai_summary, [action.ticker for action in actions])
    if not parsed:
        return [
            replace(action, action="hold" if action.held_shares and action.held_shares > 0 else "wait", suggested_shares=None, reason="La IA no entregó una decisión ejecutable.")
            for action in actions
        ], "ai_authoritative"

    decisions = {item["ticker"]: item for item in parsed}
    remaining_cash = max(0.0, portfolio_cash - cash_buffer)
    remaining_buy_decisions = sum(item["action"] == "buy" for item in parsed)
    reconciled: list[PortfolioAction] = []
    for current in actions:
        decision = decisions.get(current.ticker.upper())
        if decision is None and current.held_shares and current.held_shares > 0:
            reconciled.append(current)
            continue
        if decision is None:
            reconciled.append(
                replace(current, action="wait", suggested_shares=None, reason="No fue seleccionada por la IA.")
            )
            continue

        if decision["action"] != "buy":
            reconciled.append(
                replace(
                    current,
                    action=decision["action"],
                    buy_price=decision["buy_price"] or current.buy_price,
                    sell_price=decision["sell_price"] or current.sell_price,
                    suggested_shares=None,
                    reason="Acción seleccionada explícitamente por la IA.",
                )
            )
            continue

        price = current.current_price
        equal_budget = remaining_cash / remaining_buy_decisions if remaining_buy_decisions else 0.0
        budget = min(equal_budget, max(0.0, portfolio_value * max_position_pct))
        remaining_buy_decisions -= 1
        shares = round(budget / price, 3) if price and price > 0 else 0.0
        if shares <= 0:
            reconciled.append(
                replace(current, action="wait", suggested_shares=None, reason="La IA la seleccionó, pero no hay presupuesto ejecutable.")
            )
            continue
        cost = shares * float(price)
        remaining_cash = max(0.0, remaining_cash - cost)
        reconciled.append(
            replace(
                current,
                action="buy",
                buy_price=current.current_price,
                sell_price=decision["sell_price"] or current.sell_price,
                suggested_shares=shares,
                reason="Seleccionada explícitamente por la IA y validada por presupuesto.",
            )
        )

    return reconciled, "ai_authoritative"


def _summarize_review_with_ai(
    portfolio_positions: Sequence[PortfolioPosition],
    current_prices: dict[str, float],
    portfolio_value: float,
    portfolio_cash: float,
    risk_profile: str,
    *,
    ticker_results: Mapping[str, tuple[ResearchResult, list[tuple[str, str]]]] | None = None,
    config: dict[str, Any] | None = None,
) -> str | None:
    """Genera un resumen de IA para el review del portafolio con recomendaciones de entry/exit.
    
    Parameters
    ----------
    portfolio_positions:
        Lista de posiciones actuales del portafolio.
    current_prices:
        Diccionario de precios actuales por ticker.
    portfolio_value:
        Valor total del portafolio.
    portfolio_cash:
        Efectivo disponible en el portafolio.
    risk_profile:
        Perfil de riesgo del portafolio.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    str | None
        Resumen de IA con recomendaciones o None si hay error.
    """
    try:
        cfg = config if config is not None else load_config()
        prompt = load_prompt("portfolio")
        custom_instruction = (
            "\n\nINSTRUCCIÓN PARA PORTFOLIO REVIEW: "
            "Este es un PORTFOLIO REVIEW, NO una búsqueda de nuevas inversiones. "
            "Analiza únicamente las posiciones ACTUALES del portafolio y proporciona recomendaciones de mantenimiento. "
            "NO menciones 'ranking de candidatos', 'universe', o 'nuevas inversiones' porque NO están disponibles. "
            "Solo analiza las posiciones existentes que se proporcionan en el campo 'positions'. "
            "Para CADA posición, proporciona SIEMPRE dos precios clave: "
            "1) HOLD ABOVE (precio mínimo): mantener la posición si el precio está por ENCIMA de este nivel. "
            "2) SELL IF BELOW (precio de salida): VENDER si el precio cae DEBAJO de este nivel. "
            "Formato esperado: 'Ticker: MANTENER si está > $XX.XX | VENDER si cae < $YY.YY | Razón: [breve explicación]'. "
            "Si el precio actual está en nivel de alerta, marca con ***. "
            "El objetivo es que el trader sepa exactamente cuándo mantener y cuándo liquidar cada posición."
            "\n\nIMPORTANTE SOBRE NOTICIAS: "
            "Se proporcionan DOS tipos de noticias para cada posición: "
            "1) Noticias de la EMPRESA: información específica de la empresa. "
            "2) Noticias del SECTOR: tendencias macro de la industria (contexto indirecto). "
            "Las noticias casi siempre afectan a las empresas de manera INDIRECTA (ej. noticias del sector, competidores, macroeconomía). "
            "Tu trabajo es INTERPRETAR este impacto indirecto, no tomar las noticias al pie de la letra. "
            "Pregúntate: ¿Cómo afecta esta noticia al sector? ¿Es algo específico de la empresa o es una tendencia de la industria? "
            "¿El impacto es directo o indirecto? "
            "Las noticias NO deben ser el factor principal para tomar decisiones, sino un complemento. "
            "Si hay noticias negativas, puede mencionarlas como contexto adicional, pero la decisión "
            "debe basarse principalmente en fundamentales, precios técnicos y perfil de riesgo del portafolio. "
            "Si hay noticias muy negativas que sugieran un cambio fundamental, puedes mencionarlo como "
            "un factor adicional a considerar, pero mantén el foco en HOLD ABOVE y SELL IF BELOW."
            "\n\nDATOS TÉCNICOS DISPONIBLES: "
            "Se proporcionan métricas técnicas para cada posición: percentil histórico, clasificación de precio, "
            "volatilidad, drawdown, y volume_spike. Úsalos para fundamentar tus recomendaciones de HOLD ABOVE y SELL IF BELOW. "
            "Un drawdown alto o volatilidad elevada puede justificar niveles de salida más conservadores. "
            "Un volume_spike alto puede indicar cambios importantes en el sentimiento del mercado. "
            "Las peak_risk_flags no obligan a vender: sobrecompra, percentil alto o aceleración pueden coexistir con una tendencia alcista válida. "
            "PRIORIDAD DE MOMENTUM PARA VENDER/HOLD: el momentum semanal (momentum_7d) es la señal principal de timing; momentum_30d/90d son solo contexto de tendencia. "
            "Si momentum_7d < 0 (o existe el flag weekly_momentum_reversal) mientras momentum_30d/90d siguen positivos, el impulso reciente ya se agotó: "
            "el 30d positivo puede ser solo un pico de inicios de mes que la semana actual ya está devolviendo. En ese caso RECOMIENDA VENDER PARCIALMENTE o REDUCIR "
            "y baja el HOLD ABOVE, aunque el 30d siga verde. "
            "Solo recomienda VENDER PARCIALMENTE o REDUCIR cuando además exista pérdida de momentum semanal, ruptura de EMA, deterioro fundamental, noticia negativa material o una extensión extrema con reversión confirmada. "
            "Una empresa puede estar sobrecomprada y seguir subiendo; distingue riesgo de corrección de evidencia suficiente para liquidar. "
            "Cuando la ola siga viva, estima también un TARGET DE CONTINUACIÓN para tomar ganancias: combina resistencia reciente, banda superior de Bollinger, rango/volatilidad, momentum, volumen, sentimiento/noticias y target de analistas. "
            "No uses automáticamente P25, percentil alto o una caída fija como precio de venta; indica un rango razonable, la confianza de la estimación y la señal que confirmaría que la ola terminó. "
            "Usa también analyst_context y sec_context como evidencia complementaria, nunca como sustituto de precio y fundamentales."
            "\n\nSUBIDA REPENTINA (campo sudden_move): "
            "Si una posición tiene sudden_move.detected == true, investiga POR QUÉ subió de golpe: "
            "1) Si hay una explicación lógica (earnings, guidance al alza, upgrade de analistas, fusión/adquisición, "
            "aprobación regulatoria, contrato) que justifica que SIGA subiendo, evalúa MANTENER y sube el HOLD ABOVE. "
            "2) Si NO hay explicación lógica (sin noticias, sin filings, sin catalizador) y la subida fue brusca (>=8-10%), "
            "trátalo como un desliz/especulación probable y RECOMIENDA VENDER o REDUCIR con un SELL IF BELOW cercano al nivel del salto. "
            "3) Si change_since_surge es negativo, trátalo como una alerta de pérdida de impulso, no como una orden de venta. "
            "Evalúa la magnitud de la pérdida, soporte, fundamentales y horizonte antes de recomendar reducir o vender."
        )
        prompt = f"{prompt}{custom_instruction}"
        selection = resolve_agent_provider("portfolio", cfg)
        provider = build_ai_provider(selection.provider, config=cfg)
        
        # Obtener noticias para las posiciones como información complementaria
        from investmentops.core.orchestrator import fetch_and_normalize_news, _fetch_sector_news
        from investmentops.analysis_engines.price_statistics import calculate_price_statistics as calc_price_stats
        from investmentops.discovery import _volume_spike, _fetch_price_history
        import yfinance as yf
        
        news_analysis: dict[str, dict[str, Any]] = {}
        sector_news_analysis: dict[str, dict[str, Any]] = {}
        technical_metrics: dict[str, dict[str, Any]] = {}
        
        for position in portfolio_positions:
            try:
                # Obtener noticias de la empresa
                news_list = fetch_and_normalize_news(position.ticker, config=cfg)
                if news_list:
                    news_analysis[position.ticker] = {
                        "recent_news_count": len(news_list),
                        "headlines": [n.title for n in news_list[:5]],  # Últimas 5 noticias
                        "published_dates": [str(n.published_at) for n in news_list[:5]],
                        "sources": [n.source for n in news_list[:5]],
                        "sentiment_summary": "Noticias disponibles para análisis complementario"
                    }
                else:
                    news_analysis[position.ticker] = {"recent_news_count": 0, "headlines": [], "sentiment_summary": "No disponible"}
                
                # Obtener noticias del sector (contexto macro)
                sector_news_list = _fetch_sector_news(position.ticker, max_news=3)
                if sector_news_list:
                    sector_news_analysis[position.ticker] = {
                        "sector_news_count": len(sector_news_list),
                        "headlines": [n["title"] for n in sector_news_list],
                        "published_dates": [str(n["published_date"]) for n in sector_news_list],
                        "sources": [n["source"] for n in sector_news_list],
                        "context": "Noticias del sector para análisis de tendencias macro"
                    }
                else:
                    sector_news_analysis[position.ticker] = {"sector_news_count": 0, "headlines": [], "context": "No disponible"}
                
                # Calcular métricas técnicas
                try:
                    price_stats = calc_price_stats(position.ticker, years=5)
                    if price_stats:
                        technical_metrics[position.ticker] = {
                            "current_percentile": price_stats.current_percentile,
                            "position_classification": price_stats.position_classification,
                            "recommended_buy_price": price_stats.recommended_buy_price,
                            "recommended_sell_price": price_stats.recommended_sell_price,
                            "volatility": price_stats.volatility,
                            "drawdown": price_stats.drawdown,
                        }
                except Exception:
                    technical_metrics[position.ticker] = {}

                try:
                    history = yf.Ticker(position.ticker).history(period="1y", auto_adjust=True)
                    closes = history["Close"].dropna() if not history.empty else None
                    if closes is not None and len(closes) >= 21:
                        ema_21 = _calculate_ema(closes, period=21)
                        ema_50 = _calculate_ema(closes, period=50)
                        upper_band, lower_band = _calculate_bollinger_bands(closes)
                        current_close = float(closes.iloc[-1])
                        tech = technical_metrics.setdefault(position.ticker, {})
                        tech.update({
                            "rsi_14": _calculate_rsi(closes, period=14),
                            "rsi_20": _calculate_rsi(closes, period=20),
                            "ema_21": ema_21,
                            "ema_50": ema_50,
                            "ema_breakdown": bool(
                                ema_21 is not None and current_close < ema_21
                            ),
                            "bollinger_upper": upper_band,
                            "bollinger_lower": lower_band,
                            "bollinger_position": (
                                _interpret_bollinger_position(current_close, upper_band, lower_band)
                                if upper_band is not None and lower_band is not None
                                else None
                            ),
                            "momentum_7d": (
                                current_close / float(closes.iloc[-6]) - 1.0
                                if len(closes) > 5 else None
                            ),
                            "momentum_30d": (
                                current_close / float(closes.iloc[-22]) - 1.0
                                if len(closes) > 21 else None
                            ),
                            "momentum_90d": (
                                current_close / float(closes.iloc[-64]) - 1.0
                                if len(closes) > 63 else None
                            ),
                        })
                except Exception:
                    pass
                
                # Calcular volume_spike
                try:
                    df_60 = _fetch_price_history(position.ticker, days=60)
                    vs = _volume_spike(df_60)
                    if vs is not None and position.ticker in technical_metrics:
                        technical_metrics[position.ticker]["volume_spike"] = vs
                except Exception:
                    pass

                # Detectar subida repentina y buscar su explicación
                try:
                    from investmentops.analysis_engines.sudden_move import analyze_sudden_move
                    sudden_move_data = analyze_sudden_move(position.ticker, config=cfg)
                    if sudden_move_data and sudden_move_data.get("detected"):
                        technical_metrics[position.ticker]["sudden_move"] = sudden_move_data
                except Exception:
                    pass
                    
            except Exception:
                # Si falla obtener noticias o métricas, continuar sin ellas
                news_analysis[position.ticker] = {"recent_news_count": 0, "headlines": [], "sentiment_summary": "No disponible"}
                sector_news_analysis[position.ticker] = {"sector_news_count": 0, "headlines": [], "context": "No disponible"}
                technical_metrics[position.ticker] = {}
        
        positions_data: list[dict[str, Any]] = []
        for position in portfolio_positions:
            current_price = current_prices.get(position.ticker)
            position_value = (current_price * position.shares) if current_price else 0.0
            weight = (position_value / portfolio_value * 100) if portfolio_value > 0 else 0.0
            pnl_pct = 0.0
            if current_price and position.average_cost and position.average_cost > 0:
                pnl_pct = ((current_price - position.average_cost) / position.average_cost) * 100
            
            position_news = news_analysis.get(position.ticker, {"recent_news_count": 0, "headlines": [], "sentiment_summary": "No disponible"})
            position_sector_news = sector_news_analysis.get(position.ticker, {"sector_news_count": 0, "headlines": [], "context": "No disponible"})
            position_tech = technical_metrics.get(position.ticker, {})
            position_result = (ticker_results or {}).get(position.ticker)
            company_metadata = (
                getattr(position_result[0].company, "metadata", {})
                if position_result and position_result[0].company
                else {}
            )
            sec_context: dict[str, Any] = {}
            try:
                from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights

                filings = fetch_filings_metadata(position.ticker, limit=3)
                if filings:
                    sec_context["recent_filings"] = filings
                insights = analyze_filings_for_insights(position.ticker, limit=1)
                if insights:
                    sec_context["insights"] = insights[0]
            except Exception:
                sec_context = {}
            peak_risk_flags: list[str] = []
            momentum_7d = position_tech.get("momentum_7d")
            momentum_30d = position_tech.get("momentum_30d")
            momentum_reversal = bool(
                isinstance(momentum_7d, (int, float))
                and isinstance(momentum_30d, (int, float))
                and momentum_30d > 0
                and momentum_7d < 0
            )
            if isinstance(position_tech.get("current_percentile"), (int, float)) and position_tech["current_percentile"] >= 90:
                peak_risk_flags.append("historical_price_percentile_high")
            if isinstance(position_tech.get("rsi_14"), (int, float)) and position_tech["rsi_14"] >= 70:
                peak_risk_flags.append("daily_rsi_overbought")
            if isinstance(position_tech.get("rsi_20"), (int, float)) and position_tech["rsi_20"] >= 70:
                peak_risk_flags.append("daily_rsi20_overbought")
            if position_tech.get("bollinger_position") == "above_upper":
                peak_risk_flags.append("above_upper_bollinger")
            if isinstance(position_tech.get("volume_spike"), (int, float)) and position_tech["volume_spike"] >= 2.0:
                peak_risk_flags.append("volume_acceleration")
            if isinstance(position_tech.get("momentum_7d"), (int, float)) and position_tech["momentum_7d"] >= 0.10:
                peak_risk_flags.append("one_week_acceleration")
            if momentum_reversal:
                peak_risk_flags.append("weekly_momentum_reversal")
            
            position_tech_filtered = {
                "current_percentile": position_tech.get("current_percentile"),
                "position_classification": position_tech.get("position_classification"),
                "recommended_buy_price": position_tech.get("recommended_buy_price"),
                "recommended_sell_price": position_tech.get("recommended_sell_price"),
                "volatility": position_tech.get("volatility"),
                "drawdown": position_tech.get("drawdown"),
                "volume_spike": position_tech.get("volume_spike"),
                "rsi_14": position_tech.get("rsi_14"),
                "rsi_20": position_tech.get("rsi_20"),
                "ema_21": position_tech.get("ema_21"),
                "ema_50": position_tech.get("ema_50"),
                "ema_breakdown": position_tech.get("ema_breakdown"),
                "bollinger_upper": position_tech.get("bollinger_upper"),
                "bollinger_lower": position_tech.get("bollinger_lower"),
                "bollinger_position": position_tech.get("bollinger_position"),
                "momentum_7d": position_tech.get("momentum_7d"),
                "momentum_30d": position_tech.get("momentum_30d"),
                "momentum_90d": position_tech.get("momentum_90d"),
                "momentum_reversal": momentum_reversal,
                "peak_risk_flags": peak_risk_flags,
                "sudden_move": position_tech.get("sudden_move"),
            }
            
            positions_data.append({
                "ticker": position.ticker,
                "shares": position.shares,
                "average_cost": position.average_cost,
                "current_price": current_price,
                "position_value": position_value,
                "weight": weight,
                "pnl_pct": pnl_pct,
                # Add entry/exit prices if available
                "suggested_entry_price": getattr(position, "suggested_entry_price", None),
                "suggested_exit_price": getattr(position, "suggested_exit_price", None),
                # Add news analysis as complementary information
                "news_analysis": position_news,
                # Add sector news for macro context
                "sector_news_analysis": position_sector_news,
                "analyst_context": {
                    "earnings_estimate": company_metadata.get("earnings_estimate"),
                    "revenue_estimate": company_metadata.get("revenue_estimate"),
                    "target_upside_pct": company_metadata.get("target_upside_pct"),
                },
                "sec_context": sec_context,
                # Add technical metrics for better price recommendations (FILTRADO para portfolio review)
                "technical_metrics": position_tech_filtered,
            })

        fundamental_analysis: dict[str, list[dict[str, Any]]] = {}
        for ticker, (result, _) in (ticker_results or {}).items():
            fundamental_analysis[ticker] = [
                {
                    "analysis_id": analysis.analysis_id,
                    "findings": analysis.findings,
                    "supporting_metrics": analysis.supporting_metrics,
                    "limitations": analysis.limitations,
                }
                for analysis in result.analysis_results
                if analysis.analysis_id in {"financial_health", "quality", "value", "valuation", "growth"}
            ]
        
        data = {
            "review_type": "portfolio_review",
            "portfolio_value": portfolio_value,
            "risk_profile": risk_profile,
            "num_positions": len(portfolio_positions),
            "positions": positions_data[:20],
            "fundamental_analysis": fundamental_analysis,
            "price_recommendations": {
                "hold_above": "Precio mínimo para mantener la posición",
                "sell_if_below": "Precio en el que debe VENDER si cae",
                "format_expected": "Ticker: MANTENER si > $XX.XX | VENDER si < $YY.YY | Razón: [explicación]",
            },
            # Add portfolio context similar to portfolio command
            "portfolio_profile": {
                "cash": portfolio_cash,
                "risk_profile": risk_profile,
                "portfolio_value": portfolio_value,
                "holdings_count": len(portfolio_positions),
                "holdings_tickers": [p.ticker for p in portfolio_positions],
            },
            # Explicitly indicate NO universe or candidates for review mode
            "universe": [],
            "ranked_candidates": [],
            "universe_size": 0,
            "command_type": "portfolio_review",
        }

        response = provider.complete(prompt, data=data)
        return response.content
    except Exception as exc:
        import logging
        error_msg = f"Error generando resumen de review con IA: {type(exc).__name__}: {str(exc)}"
        logging.error(error_msg)
        return None


def _render_portfolio_final_decision(recommendation: PortfolioRecommendation) -> list[str]:
    """Construye un cierre ejecutable a partir de acciones estructuradas."""
    lines = [
        "## Decisión final del portafolio",
        "",
        f"**Decisión global:** {recommendation.recommendation.upper()}",
        f"**Efectivo disponible:** ${recommendation.cash:.2f}",
        "",
    ]

    buy_actions = [action for action in recommendation.actions if action.action == "buy"]
    sell_actions = [action for action in recommendation.actions if action.action == "sell"]
    hold_actions = [action for action in recommendation.actions if action.action == "hold"]
    remaining_cash = float(recommendation.cash)

    if buy_actions:
        lines.append("### Acciones a considerar en orden de prioridad")
        selected_buys = 0
        for action in buy_actions:
            cost = (
                float(action.suggested_shares) * float(action.current_price)
                if action.suggested_shares is not None and action.current_price is not None
                else None
            )
            if cost is not None and cost > remaining_cash:
                continue
            lines.append(
                f"- **{action.ticker}: COMPRAR**; entrada máxima ${action.buy_price:.2f}"
                if action.buy_price is not None
                else f"- **{action.ticker}: COMPRAR**"
            )
            if action.sell_price is not None:
                lines.append(f"  - Salida objetivo: ${action.sell_price:.2f}")
            if action.suggested_shares is not None and cost is not None:
                lines.append(f"  - Acciones: {action.suggested_shares}; importe: ${cost:.2f}")
                remaining_cash -= cost
            lines.append(f"  - Motivo: {action.reason}")
            selected_buys += 1
        if selected_buys == 0:
            lines.append("- No hay compras ejecutables dentro del efectivo disponible.")
        lines.append(f"- Efectivo restante estimado: ${max(0.0, remaining_cash):.2f}")
        lines.append("")

    if sell_actions:
        lines.append("### Posiciones a revisar")
        for action in sell_actions:
            lines.append(f"- **{action.ticker}: VENDER**; {action.reason}")
        lines.append("")

    if hold_actions:
        lines.append("### Posiciones a mantener")
        for action in hold_actions:
            lines.append(f"- **{action.ticker}: MANTENER**; {action.reason}")
        lines.append("")

    lines.append(
        "Esta decisión resume las acciones estructuradas y los límites de efectivo "
        "calculados por el sistema; el texto de IA se conserva arriba como contexto."
    )
    lines.append("")
    return lines


def save_portfolio_report(
    recommendation: PortfolioRecommendation,
    *,
    output_dir: str | Path | None = None,
    config: dict[str, Any] | None = None,
    preanalysis_rows: Sequence[dict[str, Any]] | None = None,
    ai_shortlist_size: int | None = None,
) -> Path:
    cfg = config if config is not None else {}
    if output_dir is not None:
        output_directory = Path(output_dir)
    else:
        output_directory = Path(cfg.get("output", {}).get("output_dir", "."))
    output_directory.mkdir(parents=True, exist_ok=True)

    report_path = output_directory / "portfolio_report.md"
    portfolio_value = float(recommendation.cash)
    for action in recommendation.actions:
        if action.market_value is not None:
            portfolio_value += float(action.market_value)

    lines: list[str] = [
        "# Portfolio Report",
        "",
        f"**Generado:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        "",
        "## Recomendación final",
        "",
        f"**Decisión:** {recommendation.recommendation.upper()}",
        "",
        recommendation.rationale,
        "",
        f"- Efectivo disponible: {recommendation.cash:.2f}",
        f"- Perfil de riesgo: {recommendation.risk_profile}",
        f"- Valor estimado del portafolio: {portfolio_value:.2f}",
        "",
        "## Universo analizado",
        "",
        f"Total de empresas evaluadas: **{len(recommendation.portfolio_tickers)}**.",
    ]
    if ai_shortlist_size is not None:
        lines.append(f"Shortlist enviado a IA: **{ai_shortlist_size}** empresas.")
    lines.append("")

    if preanalysis_rows:
        lines.extend(["## Preanálisis determinista", ""])
        shortlist_limit = ai_shortlist_size or len(preanalysis_rows)
        for index, row in enumerate(preanalysis_rows, start=1):
            metrics = row.get("metrics") or {}
            selected = index <= shortlist_limit
            lines.append(
                f"### {index}. {row['ticker']} "
                f"({'seleccionada para IA' if selected else 'descartada'})"
            )
            lines.append(f"- Score preanálisis: {float(row.get('preanalysis_score', 0.0)):.4f}")
            lines.append(f"- Score screeners: {float(row.get('screener_score', 0.0)):.2f}")
            screeners = row.get("screeners") or []
            if screeners:
                lines.append(f"- Screeners: {', '.join(screeners)}")
            lines.append(f"- Motivo: {row.get('reason', 'n/d')}")
            lines.append(
                "- Componentes: "
                f"growth={metrics.get('growth_score', 'n/d')}, "
                f"quality={metrics.get('quality_score', 'n/d')}, "
                f"valuation={metrics.get('valuation_score', 'n/d')}, "
                f"momentum={metrics.get('momentum_score', 'n/d')}, "
                f"risk={metrics.get('risk_score', 'n/d')}, "
                f"consistency={metrics.get('consistency_score', 'n/d')}"
            )

            preanalysis_market_cap = metrics.get('market_cap')
            preanalysis_market_cap_source = metrics.get('market_cap_source')
            preanalysis_market_cap_text = _format_numeric_usd(preanalysis_market_cap) or 'n/a'
            if preanalysis_market_cap_source == 'estimated' and preanalysis_market_cap is not None:
                preanalysis_market_cap_text = f"{preanalysis_market_cap_text} (estimated)"
            elif preanalysis_market_cap_source == 'unavailable':
                preanalysis_market_cap_text = 'n/a'
            
            lines.append(
                "- Fundamentales: "
                f"market_cap={preanalysis_market_cap_text}, "
                f"revenue={_format_numeric_usd(metrics.get('revenue')) or 'n/a'}, "
                f"net_income={_format_numeric_usd(metrics.get('net_income')) or 'n/a'}, "
                f"debt={_format_numeric_usd(metrics.get('debt')) or 'n/d'}"
            )
            lines.append("")

    lines.extend(["## Ranking final", ""])
    if recommendation.ranked_candidates:
        for index, (ticker, score) in enumerate(recommendation.ranked_candidates, start=1):
            lines.append(f"{index}. **{ticker}** — score={score:.4f}")
    else:
        lines.append("Sin candidatos disponibles.")
    lines.append("")

    lines.extend(
        [
            "## Shortlist (evidencia enviada a IA)",
            "",
        ]
    )
    if recommendation.shortlist_evidence:
        for evidence in recommendation.shortlist_evidence:
            ticker = str(evidence.get("ticker") or "-")
            score = evidence.get("score")
            category_scores = evidence.get("category_scores") or {}
            score_text = (
                f"{float(score):.4f}"
                if isinstance(score, (int, float)) and isfinite(float(score))
                else str(score)
            )
            lines.append(f"### {ticker} (score={score_text})")
            lines.append(
                "- Scores: "
                f"relativo={evidence.get('relative_score', score_text)}, "
                f"absoluto={evidence.get('absolute_score', 'n/d')}, "
                f"preanálisis={evidence.get('preanalysis_score', 'n/d')}, "
                f"calidad_datos={category_scores.get('data_quality', 'n/d')}"
            )
            lines.append(
                "- Categorías: "
                f"momentum={category_scores.get('momentum', 'n/d')}, "
                f"valuation={category_scores.get('valuation', 'n/d')}, "
                f"growth={category_scores.get('growth', 'n/d')}, "
                f"quality={category_scores.get('quality', 'n/d')}, "
                f"risk={category_scores.get('risk', 'n/d')}, "
                f"consistency={category_scores.get('consistency', 'n/d')}"
            )
            market_cap = evidence.get('market_cap_usd')
            market_cap_source = evidence.get('market_cap_source')
            market_cap_text = _format_numeric_usd(market_cap) or 'n/a'
            if market_cap_source == 'estimated' and market_cap is not None:
                market_cap_text = f"{market_cap_text} (estimated)"
            elif market_cap_source == 'unavailable':
                market_cap_text = 'n/a'
            
            lines.append(
                "- Datos: "
                f"price={_format_numeric_usd(evidence.get('current_price_usd')) or 'n/a'}, "
                f"market_cap={market_cap_text}, "
                f"revenue={_format_numeric_usd(evidence.get('revenue_usd')) or 'n/a'}, "
                f"net_income={_format_numeric_usd(evidence.get('net_income_usd')) or 'n/a'}, "
                f"debt={_format_numeric_usd(evidence.get('debt_usd')) or 'n/a'}, "
                f"forward_pe={evidence.get('forward_pe', 'n/a')}, "
                f"momentum_30d={evidence.get('momentum_30d', 'n/a')}, "
                f"volume_spike={evidence.get('volume_spike', 'n/a')}, "
                f"current_ratio={evidence.get('current_ratio', 'n/a')}, "
                f"liquidity_score={evidence.get('liquidity_score', 'n/a')}, "
                f"free_cashflow={_format_numeric_usd(evidence.get('free_cashflow')) or 'n/a'}, "
                f"profit_margins={evidence.get('profit_margins', 'n/a')}, "
                f"return_on_assets={evidence.get('return_on_assets', 'n/a')}, "
                f"quality_score={evidence.get('quality_score', 'n/a')}, "
                f"consistency_score={evidence.get('consistency_score', 'n/a')}"
            )
            # Añadir último filing SEC disponible para trazabilidad (consulta en vivo, sin caché)
            try:
                from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights

                filings_meta = fetch_filings_metadata(ticker, limit=1)
                if filings_meta:
                    fm = filings_meta[0]
                    form = fm.get("form") or "n/d"
                    fdate = fm.get("filing_date") or "n/d"
                    href = fm.get("filing_href")
                    if href:
                        lines.append(f"- Último filing SEC: {form} ({fdate}) — {href}")
                    else:
                        lines.append(f"- Último filing SEC: {form} ({fdate})")

                    # low-noise: fetch short insights only if there is a potential alert
                    insights = analyze_filings_for_insights(ticker, limit=1)
                    if insights:
                        ins = insights[0]
                        alerts = []
                        if ins.get("material_8k"):
                            alerts.append("material 8-K detectado")
                        if ins.get("guidance_change"):
                            gc = ins.get("guidance_change")
                            alerts.append(f"cambio guidance: {gc}")
                        if alerts:
                            lines.append(f"- SEC insights: {', '.join(alerts)}")
                            # include MD&A short excerpt if present (concise)
                            mdna = ins.get("mdna_excerpt")
                            if mdna:
                                excerpt = mdna.replace('\n', ' ').strip()
                                if len(excerpt) > 280:
                                    excerpt = excerpt[:277].rsplit(' ', 1)[0] + '...'
                                lines.append(f"- MD&A (excerpt): {excerpt}")
            except Exception:
                # No blockeamos la generación de reporte por fallos en SEC/EDGAR
                pass
            
            # Add strengths, weaknesses, and alerts
            net_income = evidence.get('net_income_usd')
            consistency = category_scores.get('consistency', 'n/d')
            momentum = category_scores.get('momentum', 'n/d')
            
            alerts = []
            if net_income is not None and net_income < 0:
                alerts.append("pérdidas operativas")
            if isinstance(consistency, (int, float)) and consistency < 0.2 and consistency > 0:
                alerts.append("consistencia histórica muy baja")
            if isinstance(momentum, (int, float)) and momentum < 0.1:
                alerts.append("momentum extremadamente bajo")
            
            if alerts:
                lines.append(f"- Alertas: {', '.join(alerts)}")
            
            # Add strengths/weaknesses based on category scores
            strengths = []
            weaknesses = []
            
            if isinstance(category_scores.get('growth'), (int, float)):
                if category_scores['growth'] >= 0.8:
                    strengths.append("crecimiento excepcional")
                elif category_scores['growth'] >= 0.6:
                    strengths.append("crecimiento sólido")
                elif category_scores['growth'] < 0.3:
                    weaknesses.append("crecimiento bajo")
            
            if isinstance(category_scores.get('quality'), (int, float)):
                if category_scores['quality'] >= 0.7:
                    strengths.append("calidad financiera alta")
                elif category_scores['quality'] < 0.4:
                    weaknesses.append("calidad financiera moderada")
            
            if isinstance(category_scores.get('valuation'), (int, float)):
                if category_scores['valuation'] >= 0.6:
                    strengths.append("valoración atractiva")
                elif category_scores['valuation'] < 0.3:
                    weaknesses.append("valoración exigente")
            
            if isinstance(category_scores.get('consistency'), (int, float)):
                if category_scores['consistency'] >= 0.7:
                    strengths.append("historial estable")
                elif category_scores['consistency'] < 0.3:
                    weaknesses.append("historial volátil")
            
            if strengths:
                lines.append(f"- Fortalezas: {', '.join(strengths)}")
            if weaknesses:
                lines.append(f"- Debilidades: {', '.join(weaknesses)}")
            
            lines.append("")
    else:
        lines.append("Sin evidencia de shortlist disponible.")
        lines.append("")

    lines.extend(["## Acciones sugeridas", ""])
    if recommendation.actions:
        remaining_cash = float(recommendation.cash)
        for action in recommendation.actions:
            allocation_pct = None
            allocation_value = None
            if (
                action.suggested_shares is not None
                and action.current_price is not None
                and portfolio_value > 0
            ):
                allocation_value = float(action.suggested_shares) * float(action.current_price)
                allocation_pct = (allocation_value / portfolio_value) * 100.0
            lines.append(f"### {action.ticker} — **{action.action.upper()}**")
            lines.append(f"- Motivo: {action.reason}")
            lines.append(
                f"- Precio actual: {action.current_price if action.current_price is not None else 'n/d'}"
            )
            lines.append(
                f"- Precio objetivo: {action.target_price if action.target_price is not None else 'n/d'}"
            )
            lines.append(
                f"- Límite inferior del objetivo (-5%): {action.buy_price if action.buy_price is not None else 'n/d'} | "
                f"Límite superior del objetivo (+5%): {action.sell_price if action.sell_price is not None else 'n/d'}"
            )
            
            # Add statistical price analysis if available
            if hasattr(action, 'price_statistics') and action.price_statistics is not None:
                ps = action.price_statistics
                lines.append("- Análisis estadístico de precio:")
                if ps.current_percentile is not None:
                    lines.append(f"  - Percentil histórico: {ps.current_percentile:.1f}%")
                if ps.position_classification is not None:
                    lines.append(f"  - Posición: {ps.position_classification}")
                if ps.recommended_buy_price is not None:
                    lines.append(f"  - Referencia de compra (P25 últimos 12 meses): ${ps.recommended_buy_price:.2f}")
                if ps.recommended_sell_price is not None:
                    lines.append(f"  - Referencia de venta (P75 últimos 12 meses): ${ps.recommended_sell_price:.2f}")
                # Eliminamos señales binarias para no confundir a la IA con contradicciones
                # if ps.buy_signal is not None:
                #     lines.append(f"  - Señal de compra: {ps.buy_signal}")
                # if ps.sell_signal is not None:
                #     lines.append(f"  - Señal de venta: {ps.sell_signal}")
            
            lines.append(f"- Acciones actuales: {action.held_shares:g}")
            if action.suggested_shares is not None:
                lines.append(f"- Acciones sugeridas: {action.suggested_shares}")
            if allocation_pct is not None and allocation_value is not None:
                lines.append(
                    f"- Asignación sugerida: {allocation_value:.2f} "
                    f"({allocation_pct:.1f}% del portafolio)"
                )
            if action.action == "buy" and allocation_value is not None:
                remaining_cash = max(0.0, remaining_cash - allocation_value)
            lines.append("")
        lines.append(f"**Efectivo restante estimado:** {remaining_cash:.2f}")
    else:
        lines.append("Sin acciones derivadas.")
    lines.append("")

    lines.extend(["## Resumen de IA", ""])
    if recommendation.ai_summary:
        # Check if it's an error message (starts with "Error generando resumen de IA")
        if recommendation.ai_summary.startswith("Error generando resumen de IA"):
            lines.append(f"**Error:** {recommendation.ai_summary}")
        else:
            lines.append(recommendation.ai_summary)
    else:
        lines.append(
            "La IA no devolvió una conclusión accionable; se muestra la decisión del sistema como fallback."
        )
    lines.append("")

    # Sección: Decisión final del portafolio (basada en acciones estructuradas)
    decision_section_start = len(lines)
    lines.extend(["## Decisión final del portafolio", ""])
    
    if recommendation.ai_summary:
        lines.append(f"**Decisión global: {recommendation.recommendation.upper()}**")
        lines.append("")
        executable_actions = [
            action for action in recommendation.actions
            if action.action in {"buy", "sell", "hold"}
        ]
        if executable_actions:
            lines.append("### Acción ejecutable")
            for action in executable_actions:
                details = [action.action.upper(), action.ticker]
                if action.suggested_shares is not None:
                    details.append(f"{action.suggested_shares:g} acciones")
                if action.buy_price is not None:
                    details.append(f"entrada ${action.buy_price:.2f}")
                if action.sell_price is not None:
                    details.append(f"salida ${action.sell_price:.2f}")
                lines.append(f"- {' | '.join(details)}")
        else:
            lines.append("- No hay ninguna operación ejecutable; conservar el efectivo.")
        lines.append("")
        lines.append("El detalle de la respuesta de IA se conserva en la sección anterior.")
    else:
        # Fallback: usar la recomendación determinista del sistema
        lines.append("### Decisión del sistema (sin análisis de IA disponible)")
        lines.append(f"**Decisión global: {recommendation.recommendation.upper()}**")
        lines.append("")
        
        # Explicación basada en las acciones sugeridas
        buy_actions = [a for a in recommendation.actions if a.action == "buy"]
        sell_actions = [a for a in recommendation.actions if a.action == "sell"]
        hold_actions = [a for a in recommendation.actions if a.action == "hold"]
        
        if recommendation.recommendation == "buy" and buy_actions:
            lines.append("### Plan de acción sugerido")
            lines.append("Comprar en el siguiente orden de prioridad:")
            for i, action in enumerate(buy_actions, 1):
                lines.append(f"{i}. **{action.ticker}**: {action.reason}")
                if action.suggested_shares and action.current_price:
                    value = float(action.suggested_shares) * float(action.current_price)
                    lines.append(f"   - Acciones sugeridas: {action.suggested_shares}")
                    lines.append(f"   - Valor aproximado: ${value:.2f}")
            lines.append("")
            
            # Distribución de efectivo
            if buy_actions:
                total_buy_value = 0.0
                for action in buy_actions:
                    if action.suggested_shares is not None and action.current_price is not None:
                        value = float(action.suggested_shares) * float(action.current_price)
                        total_buy_value += value
                
                if total_buy_value > 0 and portfolio_value > 0:
                    lines.append("### Distribución de efectivo sugerida")
                    for action in buy_actions:
                        if action.suggested_shares is not None and action.current_price is not None:
                            value = float(action.suggested_shares) * float(action.current_price)
                            pct = (value / portfolio_value) * 100.0
                            lines.append(f"- {pct:.1f}% {action.ticker}")
                    
                    remaining_cash = float(recommendation.cash) - total_buy_value
                    if remaining_cash > 0:
                        cash_pct = (remaining_cash / portfolio_value) * 100.0
                        lines.append(f"- {cash_pct:.1f}% efectivo (conservar)")
                lines.append("")
        
        elif recommendation.recommendation == "sell" and sell_actions:
            lines.append("### Plan de acción sugerido")
            lines.append("Vender las siguientes posiciones:")
            for action in sell_actions:
                lines.append(f"- **{action.ticker}**: {action.reason}")
            lines.append("")
        
        elif recommendation.recommendation in ["hold", "wait"]:
            lines.append("### Plan de acción sugerido")
            lines.append("Mantener posiciones actuales y conservar efectivo.")
            if hold_actions:
                lines.append("Posiciones a mantener:")
                for action in hold_actions:
                    lines.append(f"- **{action.ticker}**: {action.reason}")
            lines.append("")
        
        # Nivel de confianza (0-10): escala limpia y documentada, suma exacta 10.
        confidence_score = 0
        # Base: ranking (1) + shortlist (2) + acciones (2)
        if recommendation.ranked_candidates:
            confidence_score += 1
        if recommendation.shortlist_evidence:
            confidence_score += 2
        if recommendation.actions:
            confidence_score += 2
        # Profundidad: >= 3 candidatos rankeados
        if len(recommendation.ranked_candidates) >= 3:
            confidence_score += 1
        # Precisión: estadísticas de precio en las acciones sugeridas
        price_stats_count = sum(1 for a in recommendation.actions if getattr(a, 'price_statistics', None) is not None)
        if price_stats_count >= max(1, len(recommendation.actions) // 3 if recommendation.actions else 1):
            confidence_score += 1
        # Consistencia: métricas históricas específicas presentes en la shortlist
        consistency_count = sum(
            1 for ev in recommendation.shortlist_evidence or ()
            if ev.get('margin_consistency') is not None
            or ev.get('roe_consistency') is not None
            or ev.get('cashflow_consistency') is not None
        )
        if recommendation.shortlist_evidence and consistency_count >= max(1, len(recommendation.shortlist_evidence) // 4):
            confidence_score += 1
        # Calidad: screeners identificados
        screener_presence = any((ev.get('screener_score') or 0) > 0 for ev in recommendation.shortlist_evidence or ())
        if screener_presence:
            confidence_score += 1
        # Riesgo: volatilidad disponible en las estadísticas de precio
        volatility_available = any(
            getattr(a, "price_statistics", None) is not None
            and getattr(a.price_statistics, "volatility", None) is not None
            for a in recommendation.actions
        )
        if volatility_available:
            confidence_score += 1
        # Sector disponible en la shortlist (informativo, para la sección de datos)
        sector_available = any(ev.get("sector") is not None for ev in recommendation.shortlist_evidence or ())
        confidence_score = min(10, confidence_score)

        lines.append(
            f"**Completitud de datos del sistema: {confidence_score}/10** "
            "(sin análisis de IA: refleja solo la cobertura de datos, no una opinión de IA)"
        )
        lines.append("")
        
        # NEW: Agregar detalle de fuentes de datos para aumentar confianza
        lines.append("## Fuentes de datos utilizadas")
        lines.append("")
        lines.append("El análisis utiliza datos de múltiples proveedores con fallback automático:")
        lines.append("- **Financial Modeling Prep (FMP):** Principal para analyst ratings, earnings calendar, ratios")
        lines.append("- **yfinance:** Fallback para datos de precios, sector, beta, earnings history")
        lines.append("- **Alpha Vantage:** Último fallback para fundamentales y precios si FMP/yfinance fallan")
        lines.append("- **SEC EDGAR:** Datos regulatorios de filings 10-K, 10-Q, 8-K para contexto de riesgo")
        lines.append("")
        
        # NEW: Agregar métricas de disponibilidad de datos para transparencia
        lines.append("## Disponibilidad de datos en el análisis")
        lines.append("")
        data_availability = {
            "ranking_y_shortlist": len(recommendation.ranked_candidates) > 0 and len(recommendation.shortlist_evidence or []) > 0,
            "acciones_específicas": len(recommendation.actions) > 0,
            "estadísticas_de_precios": price_stats_count > 0,
            "métricas_de_consistencia": consistency_count > 0,
            "screeners_de_calidad": screener_presence,
            "volatilidad_de_riesgo": volatility_available,
            "información_de_sector": sector_available,
        }
        
        lines.append("Datos clave disponibles:")
        for metric, available in data_availability.items():
            status = "OK" if available else "MISSING"
            metric_name = metric.replace("_", " ").title()
            lines.append(f"- {status} {metric_name}")
        lines.append("")
        
        # Explicación del nivel de confianza: debe coincidir exactamente con
        # la suma usada arriba (10 puntos en total).
        lines.append("## Explicación del nivel de confianza")
        lines.append("")
        lines.append(f"El nivel de confianza ({confidence_score}/10) se basa en:")
        lines.append("- Base: ranking (1) + shortlist (2) + acciones sugeridas (2) = 5 puntos")
        lines.append("- Profundidad: >= 3 candidatos rankeados (1 punto)")
        lines.append("- Precisión: Estadísticas de precios (1 punto)")
        lines.append("- Consistencia: Métricas históricas específicas (1 punto)")
        lines.append("- Calidad: Screeners identificados (1 punto)")
        lines.append("- Riesgo: Volatilidad disponible (1 punto)")
        lines.append("")
        lines.append("10/10 = máximo de datos disponibles para decisiones informadas.")
        lines.append("")

    if recommendation.ai_summary:
        del lines[decision_section_start:]
        lines.extend(_render_portfolio_final_decision(recommendation))
    
    lines.append("")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def review_portfolio(
    portfolio: PortfolioProfile,
    *,
    config: dict[str, Any] | None = None,
    output_dir: str | Path | None = None,
) -> Path:
    """Analiza únicamente el portafolio actual y genera recomendaciones de mantenimiento.
    
    Este comando NO busca nuevas inversiones ni construye un universo de empresas.
    Solo analiza las posiciones existentes del portafolio y genera recomendaciones
    de mantenimiento (mantener, vender parcialmente, vender completamente, esperar).
    
    Parameters
    ----------
    portfolio:
        El perfil del portafolio actual del usuario.
    config:
        Configuración del proyecto.
    output_dir:
        Directorio donde guardar el reporte de review.
        
    Returns
    -------
    Path
        Ruta del archivo Markdown generado con el review del portafolio.
    """
    from investmentops.data_layer.portfolio import PortfolioPosition
    
    if not portfolio.positions:
        # Portafolio vacío
        output_path = Path(output_dir or "reports") / "portfolio_review.md"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        lines = [
            "# Review del Portafolio",
            "",
            "## Portafolio Vacío",
            "",
            "No hay posiciones activas en el portafolio actual.",
            "",
            "## Resumen Ejecutivo",
            "",
            "- Estado general: Portafolio vacío",
            "- Nivel de riesgo: N/A",
            "- Diversificación: N/A",
            "- Próxima revisión: Cuando se agreguen posiciones",
        ]
        
        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return output_path
    
    # Obtener tickers de las posiciones actuales
    portfolio_tickers = [position.ticker for position in portfolio.positions]
    
    # Ejecutar análisis completo para cada ticker del portafolio
    ticker_results: dict[str, tuple[ResearchResult, list[tuple[str, str]]]] = {}
    
    for ticker in portfolio_tickers:
        try:
            result = investigate(ticker, config=config)
            
            # Fetch analyst estimates and target momentum as COMPLEMENTARY
            try:
                fmp_estimates = _fetch_fmp_estimates(ticker, config=config)
                if fmp_estimates and result.company:
                    # Add estimates to company metadata or metrics
                    if not hasattr(result.company, 'metadata'):
                        result.company.metadata = {}
                    result.company.metadata['earnings_estimate'] = fmp_estimates.get("earnings_estimate")
                    result.company.metadata['revenue_estimate'] = fmp_estimates.get("revenue_estimate")
            except Exception:
                pass
            
            try:
                target_momentum = _fetch_yfinance_target_momentum(ticker)
                if target_momentum and result.company:
                    if not hasattr(result.company, 'metadata'):
                        result.company.metadata = {}
                    result.company.metadata['target_upside_pct'] = target_momentum.get("target_upside_pct")
            except Exception:
                pass
            
            ticker_results[ticker] = (result, [])
        except Exception as exc:
            ticker_results[ticker] = (
                ResearchResult(
                    company=__import__('investmentops.data_layer.domain').Company(ticker=ticker, name=ticker, sector=None, market=None),
                    analysis_results=[],
                    failures=[ResearchFailure(stage="investigation", identifier=ticker, reason=str(exc))],
                    generated_at=__import__('datetime').datetime.now(),
                ),
                [("investigation", str(exc))]
            )
    
    # Obtener precios actuales para calcular ganancias/pérdidas
    current_prices: dict[str, float] = {}
    try:
        import yfinance as yf
        for ticker in portfolio_tickers:
            try:
                asset = yf.Ticker(ticker)
                info = getattr(asset, "info", None) or {}
                if isinstance(info, dict):
                    price = info.get("currentPrice") or info.get("regularMarketPrice")
                    if price is not None:
                        current_prices[ticker] = float(price)
                        continue
                history = asset.history(period="5d", interval="1d", auto_adjust=True)
                if history is not None and not history.empty:
                    close = history["Close"].dropna()
                    if not close.empty:
                        current_prices[ticker] = float(close.iloc[-1])
            except Exception:
                pass
    except Exception:
        pass
    
    # Construir el reporte
    output_path = Path(output_dir or "reports") / "portfolio_review.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    lines = [
        "# Review del Portafolio",
        "",
        f"**Fecha y hora de generación:** {__import__('datetime').datetime.now().isoformat()}",
        f"**Perfil de riesgo:** {portfolio.risk_profile}",
        f"**Efectivo disponible:** ${portfolio.cash:,.2f}",
        f"**Número de posiciones:** {len(portfolio.positions)}",
        "",
        "## Fuentes de Datos Utilizadas",
        "",
        "**Datos financieros:**",
        "- Financial Modeling Prep (FMP): fundamentales, ratios, analyst ratings",
        "- yfinance: precios, momentum, datos de mercado",
        "- Alpha Vantage: datos financieros complementarios",
        "",
        "**Datos regulatorios:**",
        "- SEC EDGAR: filings (10-K, 10-Q, 8-K), guidance, material events",
        "",
        "## Análisis por Posición",
        "",
    ]
    
    # Calcular valor total del portafolio
    portfolio_value = portfolio.cash
    position_values: dict[str, float] = {}
    
    for position in portfolio.positions:
        current_price = current_prices.get(position.ticker)
        if current_price is not None:
            position_value = position.shares * current_price
            position_values[position.ticker] = position_value
            portfolio_value += position_value
        else:
            position_values[position.ticker] = 0.0
    
    # Analizar cada posición
    strong_positions: list[str] = []
    weak_positions: list[str] = []
    
    # NEW: Store recommendations for executive summary
    position_recommendations: list[dict[str, str]] = []
    rendered_news_tickers: set[str] = set()
    
    for position in portfolio.positions:
        ticker = position.ticker
        current_price = current_prices.get(ticker)
        position_value = position_values.get(ticker, 0.0)
        position_weight = (
            position_value / portfolio_value * 100
            if current_price is not None and portfolio_value > 0
            else None
        )
        
        result, failures = ticker_results.get(ticker, (None, []))
        
        lines.append(f"### {ticker}")
        lines.append("")
        lines.append(f"**Cantidad:** {position.shares}")
        
        # Función auxiliar para formatear valores numéricos
        def _format_value(value: float | None, *, prefix: str = "$", suffix: str = "") -> str:
            if value is None:
                return "N/D"
            try:
                if __import__('math').isnan(value) or __import__('math').isinf(value):
                    return "N/D (valor inválido)"
                return f"{prefix}{value:,.2f}{suffix}"
            except Exception:
                return "N/D"
        
        lines.append(f"**Precio promedio:** {_format_value(position.average_cost)}")
        lines.append(f"**Precio actual:** {_format_value(current_price)}")
        
        if current_price and position.average_cost:
            try:
                unrealized_pnl = (current_price - position.average_cost) * position.shares
                unrealized_pnl_pct = ((current_price - position.average_cost) / position.average_cost * 100) if position.average_cost > 0 else 0
                if __import__('math').isnan(unrealized_pnl) or __import__('math').isinf(unrealized_pnl) or __import__('math').isnan(unrealized_pnl_pct) or __import__('math').isinf(unrealized_pnl_pct):
                    lines.append("**Ganancia/Pérdida no realizada:** N/D (cálculo inválido)")
                else:
                    lines.append(f"**Ganancia/Pérdida no realizada:** {_format_value(unrealized_pnl)} ({unrealized_pnl_pct:+.2f}%)")
            except Exception:
                lines.append("**Ganancia/Pérdida no realizada:** N/D (error de cálculo)")
        
        lines.append(f"**Valor de la posición:** {_format_value(position_value)}")
        
        try:
            if position_weight is None:
                lines.append("**Peso en el portafolio:** N/D (falta precio actual)")
            elif __import__('math').isnan(position_weight) or __import__('math').isinf(position_weight):
                lines.append("**Peso en el portafolio:** N/D (cálculo inválido)")
            else:
                lines.append(f"**Peso en el portafolio:** {position_weight:.2f}%")
        except Exception:
            lines.append("**Peso en el portafolio:** N/D (error de cálculo)")
        
        lines.append("")

        # Análisis estadístico de precio
        if result and result.price_statistics is not None:
            ps = result.price_statistics
            lines.append("**Análisis Estadístico de Precio:**")
            if ps.current_price is not None:
                lines.append(f"- Precio actual: ${ps.current_price:.2f}")
            if ps.current_percentile is not None:
                lines.append(f"- Percentil histórico: {ps.current_percentile:.1f}%")
            if ps.position_classification is not None:
                lines.append(f"- Posición: {ps.position_classification}")
            if ps.recommended_buy_price is not None:
                lines.append(f"- Referencia de compra (P25 últimos 12 meses): ${ps.recommended_buy_price:.2f}")
            if ps.recommended_sell_price is not None:
                lines.append(f"- Referencia de venta (P75 últimos 12 meses): ${ps.recommended_sell_price:.2f}")
            # Eliminamos señales binarias para no confundir a la IA con contradicciones
            # if ps.buy_signal is not None:
            #     lines.append(f"- Señal de compra: {ps.buy_signal}")
            # if ps.sell_signal is not None:
            #     lines.append(f"- Señal de venta: {ps.sell_signal}")
            if ps.price_confidence is not None:
                lines.append(f"- Confianza: {ps.price_confidence}")
            lines.append("")

        # Momentum (complementario): calcular a partir de yfinance si está disponible
        try:
            try:
                import yfinance as yf
            except Exception:
                yf = None

            if yf is not None:
                try:
                    m7, m30, m90, mscore = _portfolio_price_momentum(yf.Ticker(ticker))
                    if m7 is not None or m30 is not None or m90 is not None:
                        lines.append("**Momentum:**")
                        if m7 is not None:
                            lines.append(f"- Retorno 7d: {m7:+.2%}")
                        if m30 is not None:
                            lines.append(f"- Retorno 30d: {m30:+.2%}")
                        if m90 is not None:
                            lines.append(f"- Retorno 90d: {m90:+.2%}")
                        lines.append(f"- Momentum score: {mscore:.2f}")
                        # breve interpretación
                        if mscore >= 0.6:
                            lines.append("Lectura de momentum: Positivo (impulso reciente)")
                        elif mscore <= 0.25:
                            lines.append("Lectura de momentum: Débil/negativo")
                        else:
                            lines.append("Lectura de momentum: Neutro/moderado")
                        lines.append("")
                except Exception:
                    # Si falla el cálculo de momentum, no detener el reporte
                    pass
        except Exception:
            pass

        # NEW: Detección de subida repentina (ej. +8-10% en un día) y búsqueda
        # de su explicación (noticias, filings SEC, volumen). Si la subida no
        # tiene explicación lógica se tratará como probable desliz/especulación.
        sudden_move: dict[str, Any] = {}
        try:
            from investmentops.analysis_engines.sudden_move import analyze_sudden_move
            sudden_move = analyze_sudden_move(ticker, config=config) or {}
        except Exception:
            sudden_move = {}

        if sudden_move.get("detected"):
            lines.append("**⚠️ Subida Repentina Detectada:**")
            surge_pct = sudden_move.get("surge_pct")
            surge_date = sudden_move.get("surge_date")
            if surge_pct is not None:
                date_suffix = f" el {surge_date}" if surge_date else ""
                lines.append(f"- Salto máximo reciente: +{surge_pct:.1%} en {sudden_move.get('spread_days') or 1} día(s){date_suffix}")
            change_since = sudden_move.get("change_since_surge")
            if change_since is not None:
                lines.append(f"- Variación desde el salto: {change_since:+.1%}")
            if sudden_move.get("volume_spike") is not None:
                lines.append(f"- Volumen relativo: {sudden_move['volume_spike']:.1f}x")
            if sudden_move.get("reason"):
                lines.append(f"- Explicación encontrada: {sudden_move['reason']}")
            elif sudden_move.get("reasoning"):
                lines.append(f"- {sudden_move['reasoning']}")
            evidence = sudden_move.get("evidence") or {}
            news_titles = evidence.get("company_news_titles") or []
            if news_titles:
                lines.append(f"- Noticias recientes de la empresa: {len(news_titles)}")
                for title in news_titles[:3]:
                    lines.append(f"  - {title[:120]}")
            sec_forms = evidence.get("sec_forms") or []
            if sec_forms:
                lines.append(f"- Filings SEC recientes: {', '.join(sec_forms[:4])}")
            lines.append(f"- **Veredicto:** {sudden_move.get('recommendation') or 'REVISAR'} — {sudden_move.get('reasoning') or ''}")
            lines.append("")

        # NEW: SEC Edgar Data (contexto regulatorio complementario)
        try:
            from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights
            
            filings_meta = fetch_filings_metadata(ticker, limit=3)
            if filings_meta:
                latest_filing = filings_meta[0]
                lines.append("**Contexto Regulatorio SEC Edgar:**")
                lines.append(f"- Último filing: {latest_filing.get('form')} ({latest_filing.get('filing_date')})")
                if latest_filing.get("filing_href"):
                    lines.append(f"- Enlace: {latest_filing.get('filing_href')}")
                
                insights = analyze_filings_for_insights(ticker, limit=1)
                if insights:
                    ins = insights[0]
                    if ins.get("material_8k"):
                        lines.append("- ⚠️ Material 8-K detectado (catalyst/riesgo importante)")
                    if ins.get("guidance_change"):
                        lines.append(f"- Cambio en guidance: {ins.get('guidance_change')}")
                lines.append("- (SEC data complementa datos financieros, no los reemplaza)")
                lines.append("")
        except Exception:
            pass  # No bloquear si SEC falla

        # Análisis fundamental
        if result and result.analysis_results:
            lines.append("**Análisis Fundamental:**")
            for analysis in result.analysis_results:
                findings = analysis.findings
                if isinstance(findings, str):
                    lines.append(f"- {findings[:300]}...")
                elif isinstance(findings, (list, tuple)):
                    lines.append(f"- {' '.join(str(x) for x in findings)[:300]}...")
                else:
                    lines.append(f"- {str(findings)[:300]}...")
        else:
            lines.append("**Análisis Fundamental:**")
            lines.append("- Análisis no disponible o falló")
        lines.append("")
        
        # NEW: Add analyst ratings as complement (not primary)
        analyst_ratings_available = False
        target_mean_price = None
        analyst_count = None
        if result and result.analysis_results:
            for analysis in result.analysis_results:
                metrics = getattr(analysis, "supporting_metrics", None)
                if metrics and isinstance(metrics, dict):
                    target_mean_price = metrics.get("target_mean_price")
                    analyst_count = metrics.get("analyst_count")
                    if target_mean_price is not None or analyst_count is not None:
                        analyst_ratings_available = True
                        break
        
        if analyst_ratings_available:
            lines.append("")
            lines.append("**Analyst Ratings (complementario):**")
            if target_mean_price is not None:
                lines.append(f"- Precio objetivo promedio: ${target_mean_price:.2f}")
            if analyst_count is not None:
                lines.append(f"- Número de analistas: {analyst_count}")
            lines.append("- (Analyst ratings son complemento, no criterio principal)")
            lines.append("- Fundamentales y valoración son más importantes que analistas")
            lines.append("")
        
        # NEW: Add screener score as quality context
        screener_score = None
        if result and result.analysis_results:
            for analysis in result.analysis_results:
                metrics = getattr(analysis, "supporting_metrics", None)
                if metrics and isinstance(metrics, dict):
                    screener_score = metrics.get("screener_score")
                    if screener_score is not None:
                        break
        
        if screener_score is not None:
            lines.append("")
            lines.append(f"**Screener Score:** {screener_score:.1f}")
            lines.append("- (Indica calidad basada en screeners de valor y crecimiento)")
            lines.append("- Screeners institucionales: undervalued_growth, strong_undervalued, morningstar_five_star")
            lines.append("")
        
        # Detectar sentimiento en noticias relevantes, si el análisis de noticias está presente
        # NEW: Prioritize most recent news with higher weight
        weighted_pos = 0.0
        weighted_neg = 0.0
        sentiment = None  # Declare outside try block for later use
        
        try:
            pos_tokens = ["positivo", "optimista", "fuerte", "sólido", "saludable", "confianza", "mejora", "crecimiento", "aumento", "superó", "rentable", "positive", "optimistic", "strong", "solid", "healthy", "confidence", "improves", "growth", "increase", "beat", "profitable"]
            neg_tokens = ["negativo", "pesimista", "débil", "preocupación", "incertidumbre", "reto", "caída", "debilidad", "disminuye", "falla", "recorte", "miedo", "venta", "deterioro", "declive", "problema", "riesgo", "negative", "pessimistic", "weak", "concern", "uncertainty", "fall", "decline", "miss", "cut", "risk", "loss"]
            
            news_items_with_dates = []
            
            for analysis in result.analysis_results:
                sm = getattr(analysis, "supporting_metrics", None)
                if not sm or not isinstance(sm, dict):
                    continue
                relevant = sm.get("relevant_news")
                if not relevant:
                    continue
                
                # Collect all news items with their dates
                for item in relevant:
                    news_date = item.get("published_at") or item.get("date") or item.get("published")
                    news_items_with_dates.append({
                        "item": item,
                        "date": news_date,
                    })
            
            # Sort by date (most recent first)
            if news_items_with_dates:
                from datetime import datetime, timezone
                now = datetime.now(timezone.utc)
                
                def parse_date(date_str):
                    if not date_str:
                        return None
                    try:
                        # Try common date formats
                        for fmt in ["%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"]:
                            try:
                                return datetime.strptime(date_str, fmt)
                            except ValueError:
                                continue
                        return None
                    except Exception:
                        return None
                
                news_items_with_dates.sort(
                    key=lambda x: parse_date(x["date"]) or datetime.min,
                    reverse=True
                )
                
                # Calculate weighted sentiment (more recent = higher weight)
                for idx, news_item in enumerate(news_items_with_dates):
                    item = news_item["item"]
                    date_str = news_item["date"]
                    parsed_date = parse_date(date_str)
                    
                    # Weight decreases with age (most recent = weight 1.0, older = lower)
                    if parsed_date:
                        days_old = (now - parsed_date).days if parsed_date.tzinfo else (now - parsed_date.replace(tzinfo=timezone.utc)).days
                        weight = max(0.1, 1.0 - (days_old / 30.0))  # Decay over 30 days
                    else:
                        weight = 0.5  # Default weight if no date
                    
                    text = f"{item.get('title','')} {item.get('summary','') or ''}".lower()
                    for t in pos_tokens:
                        if t in text:
                            weighted_pos += weight
                    for t in neg_tokens:
                        if t in text:
                            weighted_neg += weight

            sentiment = None
            if weighted_pos + weighted_neg > 0:
                if weighted_pos > weighted_neg:
                    sentiment = "positive"
                    lines.append("Noticias recientes muestran sentimiento positivo.")
                    lines.append("Ponderación por fecha: más recientes tienen más peso.")
                    lines.append("Sentimiento estimado del mercado: Positivo.")
                elif weighted_neg > weighted_pos:
                    sentiment = "negative"
                    lines.append("Noticias recientes muestran sentimiento negativo.")
                    lines.append("Ponderación por fecha: más recientes tienen más peso.")
                    lines.append("Sentimiento estimado del mercado: Negativo.")
                else:
                    sentiment = "neutral"
                    lines.append("Noticias recientes muestran sentimiento neutral.")
                    lines.append("Ponderación por fecha: más recientes tienen más peso.")
                    lines.append("Sentimiento estimado del mercado: Neutral.")
            else:
                # no añadir nada si no hay tokens que determinar
                pass
        except Exception:
            pass
        lines.append("")
        
        # NEW: Add Key Risks section based on negative news
        try:
            if sentiment == "negative" and weighted_neg > 2.0:
                lines.append("**⚠️ Riesgos Clave Identificados:**")
                lines.append("- Noticias negativas recientes sugieren riesgos potenciales")
                lines.append("- Monitorear de cerca los catalysts negativos identificados")
                lines.append("- Considerar reducción de exposición si el sentimiento empeora")
                lines.append("")
        except Exception:
            pass
        
        # NEW: Add temporal notes based on news catalysts
        try:
            if sentiment == "positive" and weighted_pos > 2.0:
                lines.append("**📈 Nota Temporal:**")
                lines.append("- Catalysts positivos recientes pueden impulsar el precio")
                lines.append("- Considerar aprovechar momentum si fundamentales lo justifican")
                lines.append("")
            elif sentiment == "negative" and weighted_neg > 2.0:
                lines.append("**📉 Nota Temporal:**")
                lines.append("- Catalysts negativos recientes pueden presionar el precio")
                lines.append("- Considerar proteger posición o reducir exposición si persiste")
                lines.append("")
        except Exception:
            pass

        if failures:
            lines.append("**Errores en el análisis:**")
            for stage, reason in failures:
                lines.append(f"- {stage}: {reason}")
            lines.append("")
        
        # Determinar estado de la posición basado en evidencia del análisis
        status = "MANTENER"
        confidence = "Media"
        reasons = []
        action = "Mantener la posición actual. Revisar nuevamente en 30 días."
        sell_quantity = None
        sell_condition = None
        change_conditions = []
        review_timeline = "30 días"
        
        # NEW: Calculate numerical confidence score for transparency (0-5 scale)
        position_confidence_score = 0
        if result and result.price_statistics is not None:
            ps = result.price_statistics
            if ps.current_price is not None:
                position_confidence_score += 1
            if ps.current_percentile is not None:
                position_confidence_score += 1
            if ps.recommended_buy_price is not None:
                position_confidence_score += 1
            if ps.recommended_sell_price is not None:
                position_confidence_score += 1
        
        # Add fundamental data availability (updated fundamentals)
        has_fundamentals = False
        if result and result.analysis_results:
            for analysis in result.analysis_results:
                if analysis.analysis_id in ["quality", "value", "growth"]:
                    has_fundamentals = True
                    break
        if has_fundamentals:
            position_confidence_score += 1
        
        # Add SEC data availability (already fetched above, check if available)
        try:
            from investmentops.sec_edgar import fetch_filings_metadata
            filings_meta = fetch_filings_metadata(ticker, limit=1)
            if filings_meta:
                position_confidence_score += 1
        except Exception:
            pass
        
        # Add news/sentiment availability
        has_news = False
        if result and result.analysis_results:
            for analysis in result.analysis_results:
                metrics = getattr(analysis, "supporting_metrics", None)
                if metrics and isinstance(metrics, dict):
                    relevant_news = metrics.get("relevant_news")
                    if relevant_news and len(relevant_news) > 0:
                        has_news = True
                        break
        if has_news:
            position_confidence_score += 1
        
        # Cap at 7 for improved scale (was 5, now 7 with fundamentals and news)
        position_confidence_score = min(7, position_confidence_score)
        
        # NEW: Tactical Analysis Section (price vs fundamentals, momentum, volatility, historical behavior, RSI)
        tactical_analysis = {
            "price_vs_fundamentals": None,
            "momentum_signal": None,
            "volatility_assessment": None,
            "historical_behavior": None,
            "rsi_assessment": None,
            "tactical_recommendation": None,
            "probability_risk": None,
        }
        
        if result and result.price_statistics is not None:
            ps = result.price_statistics
            
            # Price vs fundamentals assessment
            if ps.current_percentile is not None and ps.current_price is not None:
                if ps.current_percentile > 80:
                    tactical_analysis["price_vs_fundamentals"] = "Sobrevalorado temporalmente (percentil > 80)"
                elif ps.current_percentile < 20:
                    tactical_analysis["price_vs_fundamentals"] = "Infravalorado temporalmente (percentil < 20)"
                else:
                    tactical_analysis["price_vs_fundamentals"] = "Valoración razonable (percentil 20-80)"
            
            # Momentum signal
            if result and result.analysis_results:
                for analysis in result.analysis_results:
                    metrics = getattr(analysis, "supporting_metrics", None)
                    if metrics and isinstance(metrics, dict):
                        momentum_30d = metrics.get("momentum_30d")
                        if momentum_30d is not None:
                            if momentum_30d > 0.15:
                                tactical_analysis["momentum_signal"] = "Momentum fuerte positivo (>15%)"
                            elif momentum_30d > 0.05:
                                tactical_analysis["momentum_signal"] = "Momentum moderado positivo (5-15%)"
                            elif momentum_30d < -0.15:
                                tactical_analysis["momentum_signal"] = "Momentum fuerte negativo (<-15%)"
                            elif momentum_30d < -0.05:
                                tactical_analysis["momentum_signal"] = "Momentum moderado negativo (-5% a -15%)"
                            else:
                                tactical_analysis["momentum_signal"] = "Momentum neutro (-5% a 5%)"
                            break
            
            # Volatility assessment
            if result and result.analysis_results:
                for analysis in result.analysis_results:
                    metrics = getattr(analysis, "supporting_metrics", None)
                    if metrics and isinstance(metrics, dict):
                        volatility = metrics.get("volatility")
                        if volatility is not None:
                            if volatility > 0.40:
                                tactical_analysis["volatility_assessment"] = "Volatilidad alta (>40%) - riesgo elevado"
                            elif volatility > 0.25:
                                tactical_analysis["volatility_assessment"] = "Volatilidad moderada (25-40%)"
                            elif volatility > 0.15:
                                tactical_analysis["volatility_assessment"] = "Volatilidad normal (15-25%)"
                            else:
                                tactical_analysis["volatility_assessment"] = "Volatilidad baja (<15%) - riesgo reducido"
                            break
            
            # Historical behavior (drawdown)
            drawdown = getattr(ps, "drawdown", None)
            if drawdown is not None:
                if drawdown > 0.30:
                    tactical_analysis["historical_behavior"] = "Drawdown histórico alto (>30%) - alta volatilidad"
                elif drawdown > 0.15:
                    tactical_analysis["historical_behavior"] = "Drawdown histórico moderado (15-30%)"
                else:
                    tactical_analysis["historical_behavior"] = "Drawdown histórico bajo (<15%) - comportamiento estable"
            
            # RSI assessment (extreme overbought/oversold)
            if result and result.analysis_results:
                for analysis in result.analysis_results:
                    metrics = getattr(analysis, "supporting_metrics", None)
                    if metrics and isinstance(metrics, dict):
                        rsi = metrics.get("rsi")
                        if rsi is not None:
                            if rsi > 70:
                                tactical_analysis["rsi_assessment"] = f"RSI: {rsi:.1f} (SOBRECOMPRA EXTREMA - probabilidad muy alta de retroceso técnico)"
                            elif rsi > 60:
                                tactical_analysis["rsi_assessment"] = f"RSI: {rsi:.1f} (Sobrecompra moderada - riesgo de corrección)"
                            elif rsi < 30:
                                tactical_analysis["rsi_assessment"] = f"RSI: {rsi:.1f} (SOBREVENTA EXTREMA - posible rebote técnico)"
                            elif rsi < 40:
                                tactical_analysis["rsi_assessment"] = f"RSI: {rsi:.1f} (Sobreventa moderada - posible rebote)"
                            else:
                                tactical_analysis["rsi_assessment"] = f"RSI: {rsi:.1f} (Neutro)"
                            break
        
        # Tactical recommendation based on combined analysis - for long-term portfolio review
        if tactical_analysis["price_vs_fundamentals"] and tactical_analysis["momentum_signal"]:
            price_fund = tactical_analysis["price_vs_fundamentals"]
            momentum = tactical_analysis["momentum_signal"]
            rsi = tactical_analysis["rsi_assessment"]
            
            # Peak detection logic - identify historical tops (useful for taking profits in long-term)
            if ps.current_percentile is not None and ps.current_percentile > 90:
                tactical_analysis["tactical_recommendation"] = "VENDER EN PICO HISTÓRICO (percentil > 90% = máximo histórico)"
                tactical_analysis["probability_risk"] = "Probabilidad muy alta de caída posterior, riesgo elevado de perder ganancias"
            elif ps.current_percentile is not None and ps.current_percentile > 85:
                tactical_analysis["tactical_recommendation"] = "VENDER PARCIALMENTE (percentil > 85% = cerca de pico histórico)"
                tactical_analysis["probability_risk"] = "Probabilidad alta de caída, riesgo alto de perder ganancias"
            elif rsi and "SOBRECOMPRA EXTREMA" in rsi:
                tactical_analysis["tactical_recommendation"] = "VENDER EN SOBRECOMPRA EXTREMA (RSI > 70) - alto riesgo de retroceso técnico"
                tactical_analysis["probability_risk"] = "Probabilidad muy alta de corrección técnica"
            elif "Sobrevalorado" in price_fund and "positivo" in momentum:
                tactical_analysis["tactical_recommendation"] = "Considerar VENDER PARCIALMENTE/TOMAR GANANCIAS (precio alto + momentum fuerte)"
                tactical_analysis["probability_risk"] = "Probabilidad media de corrección, riesgo moderado de perder ganancias"
            elif "Sobrevalorado" in price_fund and "negativo" in momentum:
                tactical_analysis["tactical_recommendation"] = "VENDER (precio alto + momentum negativo = señal de venta en pico)"
                tactical_analysis["probability_risk"] = "Probabilidad muy alta de caída, riesgo elevado"
            elif "Infravalorado" in price_fund and "positivo" in momentum:
                tactical_analysis["tactical_recommendation"] = "Oportunidad táctica de COMPRAR/AUMENTAR (precio bajo + momentum positivo)"
                tactical_analysis["probability_risk"] = "Probabilidad alta de subida, riesgo moderado"
            elif "Infravalorado" in price_fund and "negativo" in momentum:
                tactical_analysis["tactical_recommendation"] = "ESPERAR (precio bajo pero momentum negativo = entrada riesgosa)"
                tactical_analysis["probability_risk"] = "Probabilidad incierta, riesgo de caer más antes de subir"
            elif "razonable" in price_fund and "positivo" in momentum:
                tactical_analysis["tactical_recommendation"] = "MANTENER con monitoreo (valoración razonable + momentum positivo)"
                tactical_analysis["probability_risk"] = "Probabilidad favorable, riesgo bajo"
            else:
                tactical_analysis["tactical_recommendation"] = "MANTENER (sin señal táctica clara)"
                tactical_analysis["probability_risk"] = "Probabilidad neutra, riesgo moderado"
        
        # NEW: Add Tactical Analysis section to report
        if any(tactical_analysis.values()):
            lines.append("**Análisis Táctico (Picos Históricos, Precio vs Fundamentales, Momentum, RSI):**")
            if tactical_analysis["price_vs_fundamentals"]:
                lines.append(f"- {tactical_analysis['price_vs_fundamentals']}")
            if tactical_analysis["momentum_signal"]:
                lines.append(f"- {tactical_analysis['momentum_signal']}")
            if tactical_analysis["volatility_assessment"]:
                lines.append(f"- {tactical_analysis['volatility_assessment']}")
            if tactical_analysis["historical_behavior"]:
                lines.append(f"- {tactical_analysis['historical_behavior']}")
            if tactical_analysis["rsi_assessment"]:
                lines.append(f"- {tactical_analysis['rsi_assessment']}")
            if tactical_analysis["tactical_recommendation"]:
                lines.append(f"- **Recomendación Táctica:** {tactical_analysis['tactical_recommendation']}")
            if tactical_analysis["probability_risk"]:
                lines.append(f"- **Probabilidad/Riesgo:** {tactical_analysis['probability_risk']}")
            lines.append("- *Nota: Análisis táctico complementa análisis fundamental a largo plazo. RSI > 70 indica sobrecompra extrema con alta probabilidad de retroceso técnico. Percentil > 90% indica pico histórico.*")
            lines.append("")
        
        # NEW: Add SEC Insider Trading data if available (Form 4 - insider buys/sells)
        try:
            from investmentops.sec_edgar import fetch_filings_metadata
            # Try to get Form 4 filings (insider trading)
            insider_filings = fetch_filings_metadata(ticker, limit=5)
            if insider_filings:
                form_4_count = sum(1 for f in insider_filings if f.get("form") == "4")
                if form_4_count > 0:
                    lines.append("**Actividad de Insider Trading (SEC Form 4):**")
                    lines.append(f"- {form_4_count} filing(s) de insider trading recientes")
                    lines.append("- (Analizar insider buys/sells para señales de confianza)")
                    lines.append("")
        except Exception:
            pass
        
        # NEW: Add Alpha Vantage technical indicators if available
        try:
            if result and result.analysis_results:
                for analysis in result.analysis_results:
                    metrics = getattr(analysis, "supporting_metrics", None)
                    if metrics and isinstance(metrics, dict):
                        # Check for Alpha Vantage technical data
                        rsi = metrics.get("rsi")
                        macd = metrics.get("macd")
                        if rsi or macd:
                            lines.append("**Indicadores Técnicos (Alpha Vantage):**")
                            if rsi is not None:
                                if rsi > 70:
                                    lines.append(f"- RSI: {rsi:.1f} (Sobrecompra - posible corrección)")
                                elif rsi < 30:
                                    lines.append(f"- RSI: {rsi:.1f} (Sobreventa - posible rebote)")
                                else:
                                    lines.append(f"- RSI: {rsi:.1f} (Neutro)")
                            if macd is not None:
                                if macd > 0:
                                    lines.append(f"- MACD: {macd:.2f} (Positivo - tendencia alcista)")
                                else:
                                    lines.append(f"- MACD: {macd:.2f} (Negativo - tendencia bajista)")
                            lines.append("")
                            break
        except Exception:
            pass
        
        # NEW: Add FMP insider trading data if available
        try:
            if result and result.analysis_results:
                for analysis in result.analysis_results:
                    metrics = getattr(analysis, "supporting_metrics", None)
                    if metrics and isinstance(metrics, dict):
                        # Check for FMP insider trading data
                        insider_purchases = metrics.get("insider_purchases")
                        insider_sales = metrics.get("insider_sales")
                        if insider_purchases is not None or insider_sales is not None:
                            lines.append("**Insider Trading (FMP):**")
                            if insider_purchases is not None:
                                lines.append(f"- Compras de insiders: ${insider_purchases:,.0f}")
                            if insider_sales is not None:
                                lines.append(f"- Ventas de insiders: ${insider_sales:,.0f}")
                            if insider_purchases and insider_sales:
                                if insider_purchases > insider_sales:
                                    lines.append("- Net: Insiders comprando más que vendiendo (señal positiva)")
                                else:
                                    lines.append("- Net: Insiders vendiendo más que comprando (señal cautelosa)")
                            lines.append("")
                            break
        except Exception:
            pass
        
        # Lógica de decisión basada en métricas cuantitativas (NO búsqueda de palabras)
        # Usar datos reales (price statistics, momentum, metrics) en lugar de análisis de texto
        fundamental_signals = {
            "quality_positive": False,
            "quality_negative": False,
            "valuation_cheap": False,
            "valuation_expensive": False,
            "growth_positive": False,
            "growth_negative": False,
        }
        
        # Usar métricas cuantitativas del análisis para determinar señales
        if result and result.analysis_results:
            for analysis in result.analysis_results:
                metrics = getattr(analysis, "supporting_metrics", None)
                if metrics and isinstance(metrics, dict):
                    # Quality signal basado en métricas cuantitativas
                    quality_score = metrics.get("quality_score")
                    if quality_score is not None:
                        if quality_score > 0.6:
                            fundamental_signals["quality_positive"] = True
                        elif quality_score < 0.4:
                            fundamental_signals["quality_negative"] = True
                    
                    # Valuation signal basado en métricas cuantitativas
                    valuation_score = metrics.get("valuation_score")
                    if valuation_score is not None:
                        if valuation_score > 0.6:
                            fundamental_signals["valuation_cheap"] = True
                        elif valuation_score < 0.4:
                            fundamental_signals["valuation_expensive"] = True
                    
                    # Growth signal basado en métricas cuantitativas
                    growth_score = metrics.get("growth_score")
                    if growth_score is not None:
                        if growth_score > 0.6:
                            fundamental_signals["growth_positive"] = True
                        elif growth_score < 0.4:
                            fundamental_signals["growth_negative"] = True
        
        # Lógica de decisión basada en evidencia combinada
        # Sentiment influence: only complement decisions based on fundamentals
        # (do not override fundamental/action logic). We will adjust confidence
        # or review timeline modestly when sentiment contradicts fundamentals.
        sentiment_influence = None
        try:
            sentiment_influence = sentiment  # may be None
        except Exception:
            sentiment_influence = None

        if current_price and position.average_cost:
            pnl_pct = ((current_price - position.average_cost) / position.average_cost * 100) if position.average_cost > 0 else 0
            
            # Caso: Ganancia significativa + fundamentales deteriorados
            if pnl_pct > 20 and (fundamental_signals["quality_negative"] or fundamental_signals["valuation_expensive"]):
                status = "VENDER PARCIALMENTE"
                confidence = "Alta"
                reasons.append(f"Ganancia del {pnl_pct:.1f}% pero fundamentales debilitados")
                sell_quantity = position.shares // 2  # Mitad de la posición
                action = f"Vender {sell_quantity} acciones (50% de la posición) para asegurar ganancias. Mantener el resto si la tesis sigue vigente."
                sell_condition = f"Se recomienda vender parcialmente entre ${current_price * 0.95:,.2f} y ${current_price * 1.05:,.2f}"
                change_conditions.append("Si los fundamentales mejoran significativamente, reconsiderar mantener la posición completa")
                review_timeline = "14 días"
            
            # Caso: Ganancia significativa + fundamentales sólidos
            elif pnl_pct > 20 and fundamental_signals["quality_positive"]:
                status = "MANTENER"
                confidence = "Alta"
                reasons.append(f"Ganancia del {pnl_pct:.1f}% con fundamentales sólidos")
                action = "Mantener la posición completa. Los fundamentales justifican continuar la inversión."
                sell_condition = f"Considerar vender parcialmente si el precio supera ${current_price * 1.30:,.2f}"
                change_conditions.append("Si la calidad fundamental se deteriora significativamente, reconsiderar la posición")
                review_timeline = "30 días"
            
            # Caso: Ganancia significativa sin señal clara de fundamentales
            elif pnl_pct > 20:
                status = "MANTENER"
                confidence = "Media"
                reasons.append(f"Ganancia del {pnl_pct:.1f}% sin señales claras de fundamentales")
                action = "Mantener la posición. Considerar tomar ganancias parciales si el precio sube más del 30%."
                sell_condition = f"Considerar ventas parciales por encima de ${current_price * 1.30:,.2f}"
                review_timeline = "30 días"
            
            # Caso: Pérdida severa + fundamentales negativos
            elif pnl_pct < -25 and (fundamental_signals["quality_negative"] or fundamental_signals["growth_negative"]):
                status = "VENDER"
                confidence = "Alta"
                reasons.append(f"Pérdida severa del {pnl_pct:.1f}% con deterioro fundamental")
                sell_quantity = position.shares  # Toda la posición
                action = f"Vender las {position.shares} acciones para limitar pérdidas. La tesis de inversión ya no se sostiene."
                change_conditions.append("Solo reconsiderar si hay mejora dramática en fundamentales o catalysts positivos")
                review_timeline = "7 días"
            
            # Caso: Pérdida severa sin señal clara
            elif pnl_pct < -25:
                status = "VENDER PARCIALMENTE"
                confidence = "Alta"
                reasons.append(f"Pérdida severa del {pnl_pct:.1f}%")
                sell_quantity = position.shares // 2
                action = f"Vender {sell_quantity} acciones (50% de la posición) para limitar pérdidas. Reevaluar la tesis de inversión."
                change_conditions.append("Si se identifica la causa de la caída y es temporal, reconsiderar mantener")
                review_timeline = "14 días"
            
            # Una pérdida de 10% activa revisión de tesis, no una orden de venta.
            # Esta rama va después de las pérdidas severas para preservar su prioridad.
            elif pnl_pct <= PORTFOLIO_REVIEW_LOSS_THRESHOLD_PCT:
                status = "REVISAR"
                confidence = "Media"
                reasons.append(
                    f"Umbral de revisión activado: P&L de {pnl_pct:.2f}% "
                    f"(umbral {PORTFOLIO_REVIEW_LOSS_THRESHOLD_PCT:.0f}%)"
                )
                if fundamental_signals["quality_positive"]:
                    reasons.append("Los fundamentales positivos apoyan la tesis, pero no anulan la revisión por pérdida")
                elif fundamental_signals["quality_negative"] or fundamental_signals["growth_negative"]:
                    reasons.append("Las señales fundamentales negativas aumentan el riesgo de la tesis")
                else:
                    reasons.append("Sin evidencia fundamental concluyente a favor o en contra")
                action = "Revisar la tesis y los riesgos; este umbral no implica vender automáticamente."
                change_conditions.append("Considerar venta si hay deterioro fundamental adicional")
                review_timeline = "14 días"
            
            # Caso: Rango normal de PnL
            else:
                if fundamental_signals["quality_positive"]:
                    status = "MANTENER"
                    confidence = "Alta"
                    reasons.append("Fundamentales sólidos")
                    action = "Mantener la posición. Los fundamentales justifican continuar la inversión."
                elif fundamental_signals["quality_negative"]:
                    status = "REDUCIR"
                    confidence = "Media"
                    reasons.append("Fundamentales debilitados")
                    sell_quantity = position.shares // 3
                    action = f"Considerar vender {sell_quantity} acciones (33% de la posición) para reducir exposición."
                    change_conditions.append("Si los fundamentales mejoran, reconsiderar mantener la posición completa")
                    review_timeline = "21 días"
                else:
                    status = "MANTENER"
                    confidence = "Media"
                    reasons.append("Sin señales claras de acción")
                    action = "Mantener la posición. Revisar regularmente."
                    review_timeline = "30 días"
                # Apply sentiment influence only as a complement: reduce confidence or shorten review timeline
                if sentiment_influence == "negative" and confidence == "Alta":
                    confidence = "Media"
                    reasons.append("Alerta: sentimiento de noticias reciente negativo — vigilar de cerca")
                    # shorten review timeline when sentiment contradicts positive fundamentals
                    if review_timeline == "30 días":
                        review_timeline = "14 días"
                elif sentiment_influence == "positive" and confidence == "Media":
                    confidence = "Alta"
                    reasons.append("Sentimiento positivo reciente — apoyo a la tesis fundamental")
        
        # Caso: No hay precio actual disponible
        else:
            status = "REVISAR"
            confidence = "Baja"
            reasons.append("No se pudo obtener el precio actual; el cálculo de P&L no está disponible")
            reasons.append("El umbral de pérdida no puede evaluarse hasta disponer de un precio actual")
            action = "No se puede determinar la acción sin precio actual. Revisar cuando esté disponible."
            review_timeline = "Cuando esté disponible el precio"
        
        # Apply price-entry quality gating: if statistics indicate the
        # current price is a poor entry, reduce confidence and suggest
        # waiting rather than adding to the position.
        try:
            metrics_for_entry = {}
            if result and getattr(result, "price_statistics", None) is not None:
                ps_local = result.price_statistics
                metrics_for_entry["current_percentile"] = getattr(ps_local, "current_percentile", None)
                metrics_for_entry["position_classification"] = getattr(ps_local, "position_classification", None)
                metrics_for_entry["recommended_buy_price"] = getattr(ps_local, "recommended_buy_price", None)
        except Exception:
            metrics_for_entry = {}

        try:
            if not _is_price_entry_ok(metrics_for_entry):
                # Add explanatory reason and lower confidence
                if "Precio de entrada no favorable" not in " ".join(reasons):
                    reasons.append("Precio de entrada no favorable según estadísticas históricas — preferir esperar entradas adicionales.")
                if confidence == "Alta":
                    confidence = "Media"
                elif confidence == "Media":
                    confidence = "Baja"
                # If we were going to maintain, recommend waiting to add more
                if status == "MANTENER":
                    action = "Considerar esperar para añadir más posiciones: el precio actual no es favorable para entrada."
                    review_timeline = "14 días"
        except Exception:
            pass

        # Sobreescribir por concentración excesiva
        if position_weight is not None and position_weight > 30:
            status = "REDUCIR"
            confidence = "Alta"
            if "Concentración excesiva" not in reasons:
                reasons.insert(0, f"Concentración excesiva ({position_weight:.1f}% del portafolio)")
            sell_quantity = int(position.shares * 0.25)  # 25% de la posición
            action = f"Vender {sell_quantity} acciones (25% de la posición) para reducir concentración."
            change_conditions.append("Revisar concentración cuando se agreguen nuevas posiciones")
            review_timeline = "21 días"
        
        # Una subida repentina es evidencia contextual para la IA, no una orden
        # determinista de venta que pueda materializar una pérdida pequeña.
        if sudden_move.get("detected"):
            surge_recommendation = sudden_move.get("recommendation")
            surge_reasoning = sudden_move.get("reasoning") or ""
            if not any("subida repentina" in r.lower() for r in reasons):
                reasons.append(surge_reasoning or "Subida repentina detectada; requiere revisión")
            if surge_recommendation == "REVISAR" and review_timeline == "30 días":
                review_timeline = "14 días"
        
        lines.append(f"**Estado:** {status}")
        lines.append(f"**Confianza (cualitativa):** {confidence}")
        lines.append(f"**Confianza (datos disponibles):** {position_confidence_score}/7")
        lines.append("")
        lines.append("**Razones:**")
        for reason in reasons:
            lines.append(f"- {reason}")
        if not reasons:
            lines.append("- Sin señales claras de acción inmediata")
        lines.append("")
        lines.append("**Acción sugerida:**")
        lines.append(f"- {action}")
        
        if sell_quantity is not None:
            lines.append(f"- **Cantidad a vender:** {sell_quantity} acciones")
        
        if sell_condition is not None:
            lines.append(f"- **Condición de venta:** {sell_condition}")
        
        if change_conditions:
            lines.append("**Condiciones que cambiarían la recomendación:**")
            for condition in change_conditions:
                lines.append(f"- {condition}")
        
        lines.append(f"- **Próxima revisión:** {review_timeline}")
        lines.append("")
        
        # NEW: Store recommendation for executive summary
        position_recommendations.append({
            "ticker": ticker,
            "status": status,
            "confidence": confidence,
            "action": action,
            "position_weight": f"{position_weight:.1f}%" if position_weight is not None else "N/D",
        })
        
        # Incluir insights SEC/EDGAR de forma concisa y solo si hay alertas
        try:
            from investmentops.sec_edgar import analyze_filings_for_insights
            insights = analyze_filings_for_insights(ticker, limit=1)
            if insights:
                ins = insights[0]
                sec_alerts = []
                if ins.get("material_8k"):
                    sec_alerts.append("material 8-K detectado")
                if ins.get("guidance_change"):
                    sec_alerts.append(f"cambio guidance: {ins.get('guidance_change')}")
                if sec_alerts:
                    lines.append("**SEC filings (alertas):**")
                    lines.append(f"- {', '.join(sec_alerts)}")
                    mdna = ins.get("mdna_excerpt")
                    if mdna:
                        snippet = mdna.replace('\n', ' ').strip()
                        if len(snippet) > 260:
                            snippet = snippet[:257].rsplit(' ', 1)[0] + '...'
                        lines.append(f"- MD&A: {snippet}")
                    lines.append("")
        except Exception:
            pass
        
        # Agregar sección de noticias como información complementaria
        try:
            from investmentops.core.orchestrator import fetch_and_normalize_news, _fetch_sector_news
            news_section_added = False
            news_available = False
            sector_news_available = False
            for position in portfolio.positions:
                try:
                    if position.ticker in rendered_news_tickers:
                        continue
                    rendered_news_tickers.add(position.ticker)
                    news_list = fetch_and_normalize_news(position.ticker, config=config)
                    sector_news_list = _fetch_sector_news(position.ticker, max_news=3)
                    
                    if news_list or sector_news_list:
                        if not news_section_added:
                            lines.append("## Noticias Recientes (Información Complementaria)")
                            lines.append("")
                            lines.append("*Nota: Las noticias se proporcionan como información complementaria. No deben ser el factor principal para tomar decisiones de inversión.*")
                            lines.append("")
                            news_section_added = True
                        
                        if news_list:
                            news_available = True
                            lines.append(f"### {position.ticker} - Últimas Noticias")
                            lines.append("")
                            
                            # NEW: Filter news by relevance keywords
                            relevant_keywords = ["earnings", "guidance", "merger", "acquisition", "regulation", "lawsuit", "product", "revenue", "profit", "dividend", "guidance", "fda", "approval", "launch", "expansion", "contract", "partnership"]
                            filtered_news = [news for news in news_list if any(kw in news.title.lower() for kw in relevant_keywords)]
                            
                            # Show filtered news if available, otherwise show top 3
                            display_news = filtered_news[:3] if filtered_news else news_list[:3]
                            
                            # NEW: Consolidate news by sentiment
                            pos_tokens_news = ["positivo", "optimista", "fuerte", "sólido", "saludable", "confianza", "mejora", "crecimiento", "aumento", "superó", "rentable", "beat", "exceed", "strong", "growth", "profit", "gain", "up", "rally"]
                            neg_tokens_news = ["negativo", "pesimista", "débil", "preocupación", "incertidumbre", "reto", "caída", "debilidad", "disminuye", "falla", "recorte", "miedo", "venta", "deterioro", "declive", "problema", "riesgo", "miss", "down", "loss", "drop", "concern", "risk"]
                            
                            positive_news = []
                            negative_news = []
                            neutral_news = []
                            
                            for news in display_news:
                                title_lower = news.title.lower()
                                has_pos = any(kw in title_lower for kw in pos_tokens_news)
                                has_neg = any(kw in title_lower for kw in neg_tokens_news)
                                
                                if has_pos and not has_neg:
                                    positive_news.append(news)
                                elif has_neg and not has_pos:
                                    negative_news.append(news)
                                else:
                                    neutral_news.append(news)
                            
                            # Display consolidated news by sentiment
                            if positive_news:
                                lines.append("**📈 Noticias Positivas Recientes:**")
                                for news in positive_news:
                                    lines.append(f"- **{news.title}**")
                                    lines.append(f"  *Fecha: {news.published_at}*")
                                    lines.append(f"  *Fuente: {news.source}*")
                                    lines.append("")
                            
                            if negative_news:
                                lines.append("**📉 Noticias Negativas Recientes:**")
                                for news in negative_news:
                                    lines.append(f"- **{news.title}**")
                                    lines.append(f"  *Fecha: {news.published_at}*")
                                    lines.append(f"  *Fuente: {news.source}*")
                                    lines.append("")
                            
                            if neutral_news:
                                lines.append("**⚪ Noticias Neutras Recientes:**")
                                for news in neutral_news:
                                    lines.append(f"- **{news.title}**")
                                    lines.append(f"  *Fecha: {news.published_at}*")
                                    lines.append(f"  *Fuente: {news.source}*")
                                    lines.append("")
                            
                            if filtered_news:
                                lines.append("*Noticias filtradas por relevancia y consolidadas por sentimiento*")
                                lines.append("")
                        
                        if sector_news_list:
                            sector_news_available = True
                            macro_terms = ("interest rate", "rates", "tariff", "war", "sanction", "oil", "copper", "gold", "commodity", "tasa de interés", "arancel", "guerra", "sanción", "materia prima")
                            macro_news = [
                                news for news in sector_news_list
                                if any(
                                    re.search(rf"\b{re.escape(term)}\b", str(news.get("title", "")).lower())
                                    for term in macro_terms
                                )
                            ]
                            industry_news = [news for news in sector_news_list if news not in macro_news]
                            if industry_news:
                                lines.append(f"### {position.ticker} - Noticias del Sector")
                                lines.append("")
                            for news in industry_news[:3]:
                                lines.append(f"- **{news['title']}**")
                                lines.append(f"  *Fecha: {news['published_date']}*")
                                lines.append(f"  *Fuente: {news['source']}*")
                                lines.append("")
                            if macro_news:
                                lines.append(f"### {position.ticker} - Noticias Macroeconómicas Relacionadas")
                                lines.append("")
                            for news in macro_news[:3]:
                                lines.append(f"- **{news['title']}**")
                                lines.append(f"  *Fecha: {news['published_date']}*")
                                lines.append(f"  *Fuente: {news['source']}*")
                                lines.append("")
                except Exception:
                    continue
            
            if not news_section_added:
                lines.append("## Noticias Recientes (Información Complementaria)")
                lines.append("")
                lines.append("*No hay noticias recientes disponibles para las posiciones del portafolio.*")
                lines.append("")
            elif not news_available and not sector_news_available:
                lines.append("*No hay noticias recientes disponibles para las posiciones del portafolio.*")
                lines.append("")
        except Exception:
            pass
        
        # Clasificar para resumen
        if status == "MANTENER" and confidence == "Alta":
            strong_positions.append(ticker)
        elif status in ["VENDER PARCIALMENTE", "REDUCIR"]:
            weak_positions.append(ticker)
    
    # Resumen ejecutivo
    lines.append("## Resumen Ejecutivo")
    lines.append("")
    
    # Determinar estado general del portafolio
    if len(portfolio.positions) == 0:
        portfolio_status = "Portafolio vacío"
    elif len(portfolio.positions) == 1:
        portfolio_status = "Concentrado en una sola posición"
    elif len(strong_positions) >= len(weak_positions) and len(portfolio.positions) >= 3:
        portfolio_status = "Diversificado y equilibrado"
    elif len(strong_positions) >= len(weak_positions):
        portfolio_status = "Mayormente equilibrado pero podría mejorar diversificación"
    else:
        portfolio_status = "Requiere atención"
    
    lines.append(f"**Estado general del portafolio:** {portfolio_status}")
    lines.append(f"**Nivel de riesgo:** {portfolio.risk_profile}")
    
    # Validar valor total del portafolio
    try:
        if __import__('math').isnan(portfolio_value) or __import__('math').isinf(portfolio_value):
            lines.append("**Valor total del portafolio:** N/D (cálculo inválido)")
        else:
            lines.append(f"**Valor total del portafolio:** ${portfolio_value:,.2f}")
    except Exception:
        lines.append("**Valor total del portafolio:** N/D (error de cálculo)")
    
    lines.append(f"**Diversificación:** {len(portfolio.positions)} posición{'es' if len(portfolio.positions) != 1 else ''}")
    
    if len(portfolio.positions) == 1:
        lines.append("**Advertencia:** Portafolio concentrado en una sola posición. Considerar diversificar.")
    elif len(portfolio.positions) < 3:
        lines.append("**Nota:** Portafolio con baja diversificación. Considerar agregar más posiciones.")
    
    lines.append("")
    
    if strong_positions:
        lines.append("**Posiciones fuertes:**")
        for ticker in strong_positions:
            lines.append(f"- {ticker}")
        lines.append("")
    
    if weak_positions:
        lines.append("**Posiciones que requieren atención:**")
        for ticker in weak_positions:
            lines.append(f"- {ticker}")
        lines.append("")
    
    # NEW: Add immediate actions summary
    lines.append("## Acciones Inmediatas a Tomar")
    lines.append("")
    lines.append("*Resumen de qué hacer con cada posición (priorizado por urgencia)*")
    lines.append("")
    
    # Sort by urgency: VENDER COMPLETAMENTE > VENDER PARCIALMENTE > REDUCIR > REVISAR > MANTENER
    urgency_order = {
        "VENDER": 0,
        "VENDER COMPLETAMENTE": 0,
        "VENDER PARCIALMENTE": 1,
        "REDUCIR": 2,
        "REVISAR": 3,
        "MANTENER": 4,
    }
    
    sorted_recommendations = sorted(
        position_recommendations,
        key=lambda x: urgency_order.get(x["status"], 99)
    )
    
    for rec in sorted_recommendations:
        ticker = rec["ticker"]
        status = rec["status"]
        confidence = rec["confidence"]
        action = rec["action"]
        weight = rec["position_weight"]
        
        # Add emoji for quick visual identification
        emoji = ""
        if status in {"VENDER", "VENDER COMPLETAMENTE"}:
            emoji = "🔴"
        elif status == "VENDER PARCIALMENTE":
            emoji = "🟠"
        elif status == "REDUCIR":
            emoji = "🟡"
        elif status == "REVISAR":
            emoji = "🟡"
        elif status == "MANTENER":
            emoji = "🟢"
        
        lines.append(f"### {emoji} {ticker} - {status}")
        lines.append("")
        lines.append(f"**Peso en portafolio:** {weight}")
        lines.append(f"**Confianza:** {confidence}")
        lines.append(f"**Acción:** {action}")
        lines.append("")
    
    lines.append("---")
    lines.append("")
    
    lines.append("**Riesgos principales:**")
    lines.append("- Concentración excesiva en posiciones individuales")
    lines.append("- Volatilidad del mercado")
    lines.append("- Cambios en fundamentales de las empresas")
    lines.append("")
    
    lines.append("**Próxima fecha recomendada para revisar:** 30 días")
    lines.append("")
    
    # Generar resumen con IA
    ai_summary = _summarize_review_with_ai(
        portfolio.positions,
        current_prices,
        portfolio_value,
        portfolio.cash,
        portfolio.risk_profile,
        ticker_results=ticker_results,
        config=config,
    )
    
    if ai_summary:
        lines.append("## Análisis de IA - Recomendaciones de Entry/Exit")
        lines.append("")
        lines.append("*La IA es análisis complementario; el estado estructurado anterior se calcula con reglas deterministas y no se reemplaza aunque la IA discrepe.*")
        lines.append("")
        lines.append(ai_summary)
        lines.append("")
    
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def recommend_portfolio(
    tickers: Sequence[str],
    *,
    config: dict[str, Any] | None = None,
    top_n: int = 5,
    backtest_days: int | None = 90,
    portfolio: PortfolioProfile | None = None,
    holdings: Sequence[str] | None = None,
    use_ai_summary: bool = False,
    save_report: bool = False,
    output_dir: str | Path | None = None,
    preanalysis_context: dict[str, dict[str, Any]] | None = None,
) -> PortfolioRecommendation:
    """Genera una recomendación sintética sobre un universo de tickers.

    Reutiliza `discover()` para prefiltrar el universo y luego aplica un
    ranking cuantitativo adicional por categorías antes de convertir el
    resultado en una conclusión accionable. El objetivo es mantener la
    lógica simple, determinista y compatible con el comportamiento ya
    existente del proyecto: sin introducir un nuevo motor de IA, sino
    usando el `discover()` y la información de backtest ya presentes.

    Si se proporcionan `holdings`, la recomendación se contextualiza con
    un portafolio ya existente y se sugieren acciones por ticker (comprar,
    vender o esperar) a partir del puntaje y de los precios objetivos de
    yfinance cuando están disponibles.

    Cuando `use_ai_summary=True`, el resumen de IA recibe el universo
    prefiltrado evaluado (hasta los mejores 20-50 tickers según configuración)
    y no el universo original completo. El ranking final sigue usando solo los
    mejores `top_n` tickers para mantener la salida concisa.
    """
    if not tickers:
        return PortfolioRecommendation(
            portfolio_tickers=(),
            ranked_candidates=(),
            recommendation="wait",
            rationale="No hay tickers disponibles para recomendar.",
            cash=portfolio.cash if portfolio is not None else 0.0,
            risk_profile=portfolio.risk_profile if portfolio is not None else "balanced",
            holdings_tickers=tuple(holdings or ()),
        )

    from investmentops.discovery import DiscoveryEntry, discover

    if portfolio is None:
        holdings_list = list(
            dict.fromkeys(h.strip().upper() for h in (holdings or ()) if h and h.strip())
        )
        portfolio_cash = 0.0
        risk_profile = "balanced"
        positions: dict[str, PortfolioPosition] = {}
    else:
        holdings_list = [position.ticker for position in portfolio.positions]
        portfolio_cash = float(portfolio.cash)
        risk_profile = portfolio.risk_profile
        positions = {position.ticker: position for position in portfolio.positions}

    max_position_pct, sell_pressure_pct = _risk_defaults(risk_profile)
    if portfolio is not None and portfolio.max_position_pct is not None:
        max_position_pct = portfolio.max_position_pct
    cash_buffer = portfolio.cash_buffer if portfolio is not None else 0.0

    # Portfolio configuration section (allows toggling expensive heuristics)
    portfolio_cfg = _portfolio_config_section(config)
    compute_consistency_metrics = bool(portfolio_cfg.get("compute_consistency_metrics", False))
    compute_price_statistics = bool(portfolio_cfg.get("compute_price_statistics", False))

    prefilter_n = _calculate_portfolio_prefilter_size(len(tickers), config=config)
    preanalysis_rows_for_report = []
    if preanalysis_context is not None:
        preanalysis_rows = _build_portfolio_preanalysis_rows(
            tickers,
            preanalysis_context=preanalysis_context,
            config=config,
            holdings_tickers=set(holdings_list),
        )
        preanalysis_rows_for_report = preanalysis_rows
        # Log universe statistics for debugging
        logging.info(f"Portfolio universe stats: tickers_from_screener={len(tickers)}, "
                    f"candidates_after_preanalysis_and_deduplication={len(preanalysis_rows)}")
        selected_entries = [
            DiscoveryEntry(
                ticker=row["ticker"],
                score=float(row["preanalysis_score"]),
                metrics={
                    **row["metrics"],
                    "current_price": row["metrics"].get("current_price"),
                    "target_mean_price": row["metrics"].get("target_mean_price"),
                    "preanalysis_reason": row["reason"],
                },
            )
            for row in preanalysis_rows[:prefilter_n]
        ]
    else:
        preanalysis_rows_for_report = []
        discover_top_n = prefilter_n if prefilter_n < len(tickers) else None
        # If an AI summary of the full universe is requested, call discover
        # without limiting top_n and without running backtests so the AI
        # receives the full prefiltered universe; otherwise preserve the
        # configured prefilter/backtest behaviour.
        discover_top_n_for_call = None if use_ai_summary else discover_top_n
        backtest_for_call = None if use_ai_summary else backtest_days
        selected_entries = discover(
            tickers,
            config=config,
            top_n=discover_top_n_for_call,
            backtest_days=backtest_for_call,
        )

    valid_entries = [
        entry
        for entry in selected_entries
        if entry.score is not None
        and isinstance(entry.score, (int, float))
        and isfinite(entry.score)
        and (
            entry.ticker in set(holdings_list)
            or passes_min_price((entry.metrics or {}).get("current_price"), config)
        )
    ]
    
    # Calcular price_statistics para cada entry (opt-in via config para evitar llamadas externas en tests)
    from investmentops.analysis_engines.price_statistics import calculate_price_statistics as calc_price_stats
    from investmentops.discovery import _volume_spike, _fetch_price_history
    import yfinance as yf
    import numpy as np
    
    for entry in valid_entries:
        try:
            # Calcular price_statistics y volume_spike solo si está activado en configuración
            if compute_price_statistics:
                try:
                    price_stats = calc_price_stats(
                        entry.ticker, years=PORTFOLIO_PRICE_HISTORY_YEARS
                    )
                    if price_stats and entry.metrics is not None:
                        entry.metrics["price_statistics"] = price_stats
                        # Agregar solo métricas útiles de price_statistics al nivel superior (NO señales binarias)
                        entry.metrics["recommended_buy_price"] = price_stats.recommended_buy_price
                        entry.metrics["recommended_sell_price"] = price_stats.recommended_sell_price
                        entry.metrics["current_percentile"] = price_stats.current_percentile
                        entry.metrics["position_classification"] = price_stats.position_classification
                        entry.metrics["volatility"] = price_stats.volatility
                        entry.metrics["drawdown"] = price_stats.drawdown
                        logging.info(f"Price statistics calculadas para {entry.ticker}")
                except Exception as e:
                    logging.warning(f"Error calculando price_statistics para {entry.ticker}: {e}")

                # Calcular volume_spike si no está disponible
                if entry.metrics is not None and entry.metrics.get("volume_spike") is None:
                    try:
                        df_60 = _fetch_price_history(entry.ticker, days=60)
                        vs = _volume_spike(df_60)
                        if vs is not None:
                            entry.metrics["volume_spike"] = vs
                            logging.info(f"Volume spike calculado para {entry.ticker}: {vs:.2f}x")
                    except Exception as e:
                        logging.warning(f"Error calculando volume_spike para {entry.ticker}: {e}")
            
            # Fetch analyst estimates (earnings, revenue) as COMPLEMENTARY (SIEMPRE ejecutar, no depende de compute_price_statistics)
            if entry.metrics is not None:
                try:
                    fmp_estimates = _fetch_fmp_estimates(entry.ticker, config=config)
                    if fmp_estimates:
                        entry.metrics["earnings_estimate"] = fmp_estimates.get("earnings_estimate")
                        entry.metrics["revenue_estimate"] = fmp_estimates.get("revenue_estimate")
                        logging.info(f"FMP estimates obtenidas para {entry.ticker}")
                except Exception as e:
                    logging.warning(f"Error obteniendo FMP estimates para {entry.ticker}: {e}")
                
                # Fetch target momentum (expectations momentum) as COMPLEMENTARY (SIEMPRE ejecutar)
                try:
                    target_momentum = _fetch_yfinance_target_momentum(entry.ticker)
                    if target_momentum:
                        entry.metrics["target_upside_pct"] = target_momentum.get("target_upside_pct")
                        logging.info(f"Target momentum obtenido para {entry.ticker}: {target_momentum.get('target_upside_pct')}")
                except Exception as e:
                    logging.warning(f"Error obteniendo target momentum para {entry.ticker}: {e}")
            
            # Calcular métricas de consistencia específicas vía yfinance SI está activado en configuración.
            # Por defecto este comportamiento está desactivado para preservar determinismo en tests.
            if entry.metrics is not None and compute_consistency_metrics:
                try:
                    ticker_obj = yf.Ticker(entry.ticker)
                    financials = ticker_obj.financials

                    # Obtener series temporales
                    revenue_series = financials.loc['Total Revenue'].dropna().values
                    net_income_series = financials.loc['Net Income Common Stockholders'].dropna().values

                    logging.info(f"  {entry.ticker}: revenue_years={len(revenue_series)}, net_income_years={len(net_income_series)}")

                    # Calcular series de márgenes
                    min_length = min(len(revenue_series), len(net_income_series))
                    margin_series = []
                    for i in range(min_length):
                        if revenue_series[i] > 0:
                            margin_series.append(net_income_series[i] / revenue_series[i])

                    # Calcular consistencia de márgenes
                    if len(margin_series) > 1:
                        mean_margin = np.mean(margin_series)
                        std_margin = np.std(margin_series)

                        if mean_margin > 0:
                            # Coeficiente de variación invertido (mayor = más consistente)
                            consistency = 1 - (std_margin / mean_margin)
                            consistency = max(0.0, min(1.0, consistency))  # Normalizar entre 0 y 1
                            entry.metrics["margin_consistency"] = consistency
                            logging.info(f"Margin consistency calculada para {entry.ticker}: {consistency:.3f}")
                        else:
                            logging.warning(f"Margin consistency no calculada para {entry.ticker}: mean_margin <= 0")
                    else:
                        logging.warning(f"Margin consistency no calculada para {entry.ticker}: margin_years={len(margin_series)}")

                    # Calcular roe_consistency específico (testado con BZ)
                    balance = ticker_obj.balance_sheet
                    if 'Stockholders Equity' in balance.index:
                        equity_series = balance.loc['Stockholders Equity'].dropna().values
                        logging.info(f"  {entry.ticker}: equity_years={len(equity_series)}")

                        if len(equity_series) > 1 and len(net_income_series) > 1:
                            min_length = min(len(equity_series), len(net_income_series))
                            roe_series = []
                            for i in range(min_length):
                                if equity_series[i] > 0:
                                    roe_series.append(net_income_series[i] / equity_series[i])

                            if len(roe_series) > 1:
                                mean_roe = np.mean(roe_series)
                                std_roe = np.std(roe_series)

                                if mean_roe > 0:
                                    roe_consistency = 1 - (std_roe / mean_roe)
                                    roe_consistency = max(0.0, min(1.0, roe_consistency))
                                    entry.metrics["roe_consistency"] = roe_consistency
                                    logging.info(f"ROE consistency calculada para {entry.ticker}: {roe_consistency:.3f}")
                                else:
                                    logging.warning(f"ROE consistency no calculada para {entry.ticker}: mean_roe <= 0")
                            else:
                                logging.warning(f"ROE consistency no calculada para {entry.ticker}: roe_years={len(roe_series)}")
                        else:
                            logging.warning(f"ROE consistency no calculada para {entry.ticker}: equity_years={len(equity_series)}, net_income_years={len(net_income_series)}")
                    else:
                        logging.warning(f"ROE consistency no calculada para {entry.ticker}: no Stockholders Equity data")

                    # Calcular cashflow_consistency específico (testado con BZ)
                    cashflow = ticker_obj.cash_flow
                    if 'Free Cash Flow' in cashflow.index:
                        cf_series = cashflow.loc['Free Cash Flow'].dropna().values
                        logging.info(f"  {entry.ticker}: cashflow_years={len(cf_series)}")

                        if len(cf_series) > 1:
                            mean_cf = np.mean(cf_series)
                            std_cf = np.std(cf_series)

                            if mean_cf > 0:
                                cf_consistency = 1 - (std_cf / mean_cf)
                                cf_consistency = max(0.0, min(1.0, cf_consistency))
                                entry.metrics["cashflow_consistency"] = cf_consistency
                                logging.info(f"Cashflow consistency calculada para {entry.ticker}: {cf_consistency:.3f}")
                            else:
                                logging.warning(f"Cashflow consistency no calculada para {entry.ticker}: mean_cf <= 0")
                        else:
                            logging.warning(f"Cashflow consistency no calculada para {entry.ticker}: cashflow_years={len(cf_series)}")
                    else:
                        logging.warning(f"Cashflow consistency no calculada para {entry.ticker}: no Free Cash Flow data")

                except Exception as e:
                    logging.warning(f"Error calculando consistency metrics para {entry.ticker}: {e}")
                    import traceback
                    logging.warning(f"Traceback: {traceback.format_exc()}")
                    # Continuar sin estas métricas específicas si fallan
                    pass
                    
        except Exception as e:
            logging.warning(f"Error calculando price_statistics para {entry.ticker}: {e}")
            # Si falla el cálculo de price_statistics, continuamos sin él
            pass
    
    # Calcular métricas de consistencia específicas solo para la shortlist (entries que se enviarán a la IA)
    # TEMPORALMENTE DESACTIVADO - está causando errores exit code 1
    # TODO: Investigar por qué _portfolio_preanalysis_from_yfinance falla en este contexto

    # Defer normalization/fetching of fundamentals until we know we need
    # them for category-based ranking. This avoids provider calls that
    # would change ordering when only score-based ordering is expected.
    normalized_candidates: dict[str, tuple[NormalizedCompanyData | None, list[tuple[str, str]]]] = {}

    if preanalysis_context is not None:
        ranked_by_categories = _rank_portfolio_candidates(
            valid_entries,
            normalized_candidates={},
            config=config,
        )
        selected_entries = ranked_by_categories
        selected = _slice_portfolio_shortlist(ranked_by_categories, top_n, config=config)
        ranked_tickers = {entry.ticker: index for index, entry in enumerate(ranked_by_categories)}
        preanalysis_rows_for_report.sort(
            key=lambda row: ranked_tickers.get(row["ticker"], len(ranked_tickers))
        )
    else:
        # If there are no explicit category metrics and no meaningful
        # normalized fundamentals available, fall back to the original
        # score-first ordering to preserve legacy behavior and tests.
        def _has_category_input(entries_list, normalized_map) -> bool:
            for en in entries_list:
                metrics = en.metrics or {}
                if any(
                    key in metrics
                    for key in (
                        "momentum_7d",
                        "momentum_30d",
                        "momentum_90d",
                        "volume_spike",
                        "forward_pe",
                        "forwardPE",
                        "price_to_book",
                        "priceToBook",
                        "pb",
                        "earnings_quarterly_growth",
                        "earningsQuarterlyGrowth",
                        "revenue_growth_annual",
                        "dividend_yield",
                        "dividendYield",
                        "trailingAnnualDividendYield",
                        "trailing_annual_dividend_yield",
                        "beta",
                        "profit_margins",
                        "debt_to_equity",
                    )
                ):
                    return True
                normalized, _ = (normalized_map or {}).get(en.ticker, (None, []))
                if normalized is not None:
                    market_data = getattr(normalized, "market_data", None)
                    statement = getattr(normalized, "financial_statement", None)
                    if (
                        (getattr(market_data, "multiples", None) and len(getattr(market_data, "multiples", {})) > 0)
                        or getattr(market_data, "market_cap", None) is not None
                        or getattr(statement, "revenue", None) is not None
                        or getattr(statement, "net_income", None) is not None
                    ):
                        return True
            return False

        if not _has_category_input(valid_entries, None):
            selected = sorted(
                valid_entries,
                key=lambda entry: (
                    entry.score if isinstance(entry.score, (int, float)) else 0.0,
                    entry.ticker,
                ),
                reverse=True,
            )
            selected = _slice_portfolio_shortlist(selected, top_n, config=config)
        else:
            # Build normalized candidates only when category inputs exist.
            # However, if the entry already contains category metrics, prefer
            # those and avoid calling external providers (keeps tests hermetic).
            category_keys = (
                "momentum_7d",
                "momentum_30d",
                "momentum_90d",
                "volume_spike",
                "forward_pe",
                "forwardPE",
                "price_to_book",
                "priceToBook",
                "pb",
                "earnings_quarterly_growth",
                "earningsQuarterlyGrowth",
                "revenue_growth_annual",
                "dividend_yield",
                "dividendYield",
                "trailingAnnualDividendYield",
                "trailing_annual_dividend_yield",
                "beta",
                "profit_margins",
                "debt_to_equity",
            )
            # If every candidate already has deep category metrics, avoid
            # external normalization and rely on the provided metrics only.
            deep_metric_keys = (
                "forward_pe",
                "forwardPE",
                "price_to_book",
                "priceToBook",
                "pb",
                "earnings_quarterly_growth",
                "earningsQuarterlyGrowth",
                "profit_margins",
                "debt_to_equity",
                "beta",
            )
            all_have_deep = all(
                any(k in (entry.metrics or {}) for k in deep_metric_keys)
                for entry in valid_entries
            )

            if all_have_deep:
                for entry in valid_entries:
                    # Build synthetic NormalizedCompanyData from yfinance metrics
                    # to preserve fundamental data that would otherwise appear as n/a
                    metrics = entry.metrics or {}
                    synthetic_normalized = None
                    synthetic_failures: list[tuple[str, str]] = []
                    
                    # Try to build FinancialStatement from available metrics
                    revenue = _safe_portfolio_metric(metrics.get("revenue"))
                    net_income = _safe_portfolio_metric(metrics.get("net_income"))
                    debt = _safe_portfolio_metric(metrics.get("debt"))
                    free_cash_flow = _safe_portfolio_metric(metrics.get("free_cashflow"))
                    operating_cash_flow = _safe_portfolio_metric(metrics.get("operating_cashflow"))
                    
                    if revenue is not None and net_income is not None and debt is not None:
                        try:
                            from datetime import date
                            from investmentops.data_layer.financial_statements import FinancialStatement
                            synthetic_statement = FinancialStatement(
                                revenue=float(revenue),
                                net_income=float(net_income),
                                debt=float(debt),
                                source="yfinance",
                                period_end=date.today(),
                                free_cash_flow=float(free_cash_flow) if free_cash_flow is not None else None,
                                operating_cash_flow=float(operating_cash_flow) if operating_cash_flow is not None else None,
                            )
                        except Exception:
                            synthetic_statement = None
                            synthetic_failures.append(("financial_statement", "Failed to build from yfinance metrics"))
                    else:
                        synthetic_statement = None
                        synthetic_failures.append(("financial_statement", "Missing required fields from yfinance metrics"))
                    
                    # Try to build MarketData from available metrics
                    price = _safe_portfolio_metric(metrics.get("current_price"))
                    market_cap = _safe_portfolio_metric(metrics.get("market_cap"))
                    
                    if price is not None and market_cap is not None:
                        try:
                            from datetime import date
                            from investmentops.data_layer.market_data import MarketData
                            synthetic_market_data = MarketData(
                                price=float(price),
                                market_cap=float(market_cap),
                                multiples={},  # yfinance multiples are in metrics, not in multiples dict
                                source="yfinance",
                                as_of=date.today(),
                            )
                        except Exception:
                            synthetic_market_data = None
                            synthetic_failures.append(("market_data", "Failed to build from yfinance metrics"))
                    else:
                        synthetic_market_data = None
                        synthetic_failures.append(("market_data", "Missing required fields from yfinance metrics"))
                    
                    if synthetic_statement is not None or synthetic_market_data is not None:
                        synthetic_normalized = NormalizedCompanyData(
                            financial_statement=synthetic_statement,
                            market_data=synthetic_market_data,
                        )
                    
                    normalized_candidates[entry.ticker] = (synthetic_normalized, synthetic_failures)
            else:
                for entry in valid_entries:
                    metrics = entry.metrics or {}
                    # If the entry doesn't include category metrics, skip fetching
                    # normalized fundamentals (keeps quick score-first path).
                    if not any(k in metrics for k in category_keys):
                        normalized_candidates[entry.ticker] = (None, [])
                        continue
                    try:
                        normalized, failures = fetch_and_normalize_partial(
                            entry.ticker,
                            config=config,
                            provider=None,
                        )
                    except Exception:
                        normalized = None
                        failures = []
                    normalized_candidates[entry.ticker] = (normalized, failures)

            ranked_by_categories = _rank_portfolio_candidates(
                valid_entries,
                normalized_candidates=normalized_candidates,
                config=config,
            )
            selected = _slice_portfolio_shortlist(ranked_by_categories, top_n, config=config)

    # Prepare the list sent to the AI. When `use_ai_summary` is True,
    # prefer the preanalysis entries (if available) or the selected list,
    # but ensure we send at most AI_SUMMARY_SHORTLIST_LIMIT tickers and try
    # to pad to that many using other valid entries when possible so the AI
    # receives a consistent amount of evidence.
    if use_ai_summary:
        source_list = selected_entries if 'selected_entries' in locals() and selected_entries else selected
        ai_selected = _slice_portfolio_shortlist(
            source_list,
            AI_SUMMARY_SHORTLIST_LIMIT,
            config=config,
        )
        # If we have fewer than the target, try to pad from valid_entries preserving order
        if len(ai_selected) < AI_SUMMARY_SHORTLIST_LIMIT and 'valid_entries' in locals():
            existing = {e.ticker for e in ai_selected}
            padding = [e for e in valid_entries if e.ticker not in existing]
            ai_selected = _slice_portfolio_shortlist(
                list(ai_selected) + padding,
                AI_SUMMARY_SHORTLIST_LIMIT,
                config=config,
            )
        selected_for_payload = ai_selected
    else:
        selected_for_payload = selected

    if backtest_days and selected:
        from investmentops.discovery import realistic_backtest

        bt = realistic_backtest([e.ticker for e in selected], days=backtest_days)
        for e in selected:
            if bt:
                e.backtest_return = bt.get("per_ticker_return", {}).get(e.ticker)
                e.metrics["backtest_total_return"] = bt.get("total_return")
                e.metrics["backtest_cagr"] = bt.get("cagr")
                e.metrics["backtest_max_drawdown"] = bt.get("max_drawdown")

    shortlist_evidence = _build_portfolio_shortlist_evidence(
        selected_for_payload if use_ai_summary else selected,
        normalized_candidates=normalized_candidates,
    )
    
    # Verify shortlist uniqueness
    shortlist_tickers = [e.get("ticker") for e in shortlist_evidence]
    assert len(shortlist_tickers) == len(set(shortlist_tickers)), \
        f"Duplicate tickers in shortlist evidence: {shortlist_tickers}"
    assert len(shortlist_evidence) <= AI_SUMMARY_SHORTLIST_LIMIT, \
        f"Shortlist evidence exceeds {AI_SUMMARY_SHORTLIST_LIMIT} entries: {len(shortlist_evidence)}"

    ranked_candidates = []
    for entry in selected:
        # Prefer the category/global score when available (set by
        # `_rank_portfolio_candidates`) to reflect the adjusted ranking;
        # fall back to the raw `entry.score` when not present.
        score = getattr(entry, "category_global_score", None)
        if score is None:
            score = entry.score
        if score is None or not isinstance(score, (int, float)):
            continue
        if not isfinite(score):
            continue
        ranked_candidates.append((entry.ticker, score))
    
    # Sort by score descending to ensure correct ranking order
    ranked_candidates.sort(key=lambda x: x[1], reverse=True)
    
    # Verify ranking order invariant
    scores = [score for _, score in ranked_candidates]
    assert scores == sorted(scores, reverse=True), \
        "Ranked candidates are not properly sorted by score"

    selected_by_ticker = {entry.ticker: entry for entry in selected}
    actions: list[PortfolioAction] = []
    current_positions_value = 0.0
    for ticker, position in positions.items():
        entry = selected_by_ticker.get(ticker)
        if entry is None:
            continue
        candidate_price = entry.metrics.get("current_price")
        if isinstance(candidate_price, (int, float)):
            current_positions_value += float(candidate_price) * float(position.shares)

    portfolio_value = portfolio_cash + current_positions_value

    remaining_buy_cash = max(0.0, portfolio_cash - cash_buffer)
    for ticker, score in ranked_candidates:
        entry = selected_by_ticker.get(ticker)
        metrics = entry.metrics if entry is not None else {}
        current_price = metrics.get("current_price")
        target_price = metrics.get("target_mean_price") or metrics.get("target_price")
        if not isinstance(current_price, (int, float)):
            current_price = None
        if not isinstance(target_price, (int, float)):
            target_price = None

        position = positions.get(ticker)
        held_shares = float(position.shares) if position is not None else 0.0
        average_cost = position.average_cost if position is not None else None
        market_value = current_price * held_shares if current_price is not None else None
        unrealized_pnl = None
        unrealized_pnl_pct = None
        if market_value is not None and average_cost is not None and held_shares > 0:
            cost_basis = average_cost * held_shares
            unrealized_pnl = market_value - cost_basis
            if cost_basis > 0:
                unrealized_pnl_pct = unrealized_pnl / cost_basis

        target_position_value = portfolio_value * max_position_pct if portfolio_value > 0 else None
        buy_price = None
        sell_price = None
        if target_price is not None:
            buy_price = target_price * 0.95
            sell_price = target_price * 1.05

        is_held = ticker in holdings_list
        available_cash = remaining_buy_cash
        suggested_shares = None
        if current_price is not None and current_price > 0 and target_price is not None:
            if target_position_value is not None:
                headroom = max(0.0, target_position_value - (market_value or 0.0))
                suggested_shares = int(min(available_cash, headroom) / current_price)
            elif available_cash > 0:
                suggested_shares = int((available_cash * 0.25) / current_price)

        # `ranked_candidates` guarda `category_global_score` (0-1) cuando se
        # rankeó por categorías, o el `entry.score` firmado de discover() en el
        # camino legado. Usar el mismo umbral para ambas escalas producía
        # señales muertas (p. ej. "score <= -0.10" nunca se cumple en [0,1]).
        is_category_score = getattr(entry, "category_global_score", None) is not None
        weak_ranking = score <= 0.30 if is_category_score else score <= -0.10
        good_ranking = score >= 0.55 if is_category_score else score >= 0.05

        # Reversión reciente de momentum: la semana (7d) ya cae aunque el mes
        # (30d) siga positivo. Es señal de agotamiento para vender, incluso
        # cuando el ranking mensual no luzca débil.
        recent_momentum_reversal = False
        if metrics is not None:
            m7 = metrics.get("momentum_7d")
            m30 = metrics.get("momentum_30d")
            recent_momentum_reversal = bool(metrics.get("momentum_reversal")) or (
                isinstance(m7, (int, float)) and isinstance(m30, (int, float)) and m7 < 0 < m30
            )

        strong_sell = is_held and (
            weak_ranking
            or recent_momentum_reversal
            or (
                current_price is not None
                and target_price is not None
                and current_price > target_price * (1.0 + sell_pressure_pct)
            )
        )
        # Evaluate entry quality: prefer not to buy if current price appears
        # clearly overvalued according to available price statistics or
        # valuation signals. Momentum remains complementary only.
        valuation_score_metric = None
        # Only interpret valuation metrics when present; do not coerce
        # missing keys to 0.0 which would incorrectly mark entries as overvalued.
        val_raw = metrics.get("valuation_score") if metrics is not None else None
        if val_raw is None:
            val_raw = metrics.get("valuation") if metrics is not None else None
        if val_raw is not None:
            try:
                valuation_score_metric = float(val_raw)
            except Exception:
                valuation_score_metric = None

        # La decisión debe ver las mismas estadísticas de precio que después
        # muestra el reporte. Si el flujo opt-in (compute_price_statistics) no
        # las dejó en metrics, calcularlas una vez y reutilizarlas tanto para
        # decidir como para el PortfolioAction (evita recomendar BUY sobre una
        # acción que el reporte marcaría EXPENSIVE/VERY_EXPENSIVE).
        price_statistics = None
        if metrics.get("current_percentile") is None or metrics.get("position_classification") is None:
            try:
                from investmentops.analysis_engines.price_statistics import calculate_price_statistics
                price_statistics = calculate_price_statistics(
                    ticker, years=PORTFOLIO_PRICE_HISTORY_YEARS
                )
                if price_statistics is not None:
                    metrics["current_percentile"] = price_statistics.current_percentile
                    metrics["position_classification"] = price_statistics.position_classification
                    metrics["recommended_buy_price"] = price_statistics.recommended_buy_price
                    metrics["recommended_sell_price"] = price_statistics.recommended_sell_price
                    metrics["volatility"] = price_statistics.volatility
                    metrics["drawdown"] = price_statistics.drawdown
            except Exception:
                price_statistics = None

        current_percentile = metrics.get("current_percentile")
        position_classification = metrics.get("position_classification")

        price_entry_ok = True
        # If percentile indicates very expensive, mark as not OK
        if isinstance(current_percentile, (int, float)) and current_percentile >= 90:
            price_entry_ok = False
        if isinstance(position_classification, str) and position_classification.upper() in ("VERY_EXPENSIVE", "EXPENSIVE"):
            price_entry_ok = False
        # If valuation score is very low (indicates poor valuation), avoid buying
        if valuation_score_metric is not None and valuation_score_metric < 0.15:
            price_entry_ok = False

        entry_evidence_ok = (
            isinstance(current_percentile, (int, float))
            and current_percentile < 70
        ) or (
            valuation_score_metric is not None
            and valuation_score_metric >= 0.60
        )

        strong_buy = (
            not is_held
            and good_ranking
            and target_price is not None
            and current_price is not None
            and current_price <= target_price * 0.95
            and available_cash > 0
            and price_entry_ok
            and entry_evidence_ok
            and metrics.get("revenue") is not None
            and metrics.get("net_income") is not None
            and metrics.get("revenue") > 0
            and metrics.get("net_income") > 0
            and float(metrics.get("data_quality", 0.0) or 0.0) >= 0.70
            and (
                metrics.get("forward_pe") is not None
                or metrics.get("price_to_sales") is not None
            )
        )

        if strong_sell:
            action = "sell"
            if recent_momentum_reversal and not weak_ranking:
                reason = "Está en tu portafolio y el momentum semanal ya se revirtió (7d cae con 30d aún positivo): el impulso reciente se agotó."
            else:
                reason = "Está en tu portafolio y el sesgo actual es claramente débil o el precio ya supera demasiado el objetivo."
            if suggested_shares is None and held_shares > 0:
                suggested_shares = max(1, int(max(1.0, held_shares * 0.5)))
        elif strong_buy:
            action = "buy"
            reason = "Aparece bien rankeado y el precio actual aún está por debajo de un objetivo definido."
            if suggested_shares is None and current_price is not None and current_price > 0:
                budget = target_position_value if target_position_value is not None else available_cash * 0.25
                suggested_shares = int(min(available_cash, budget) / current_price)
        elif (
            not is_held
            and good_ranking
            and target_price is not None
            and current_price is not None
            and current_price <= target_price * 0.95
            and available_cash > 0
            and not price_entry_ok
        ):
            # Candidate looks interesting by score/target but entry price is unattractive
            action = "wait"
            reason = (
                "Candidato bien rankeado pero la calidad de entrada es pobre (precio alto/percentil elevado). "
                "Esperar corrección o retroceso antes de comprar."
            )
        elif is_held:
            action = "hold"
            reason = "Está en tu portafolio y no hay una señal clara y fuerte para cambiar la posición ahora."
        else:
            action = "wait"
            reason = "Falta un objetivo de precio claro o no hay suficiente evidencia para una acción más directa."

        if action == "buy" and (suggested_shares or 0) <= 0:
            action = "wait"
            suggested_shares = None
            reason = "La oportunidad no tiene presupuesto suficiente para una compra ejecutable."

        if action == "buy" and suggested_shares is not None and current_price is not None:
            remaining_buy_cash = max(
                0.0,
                remaining_buy_cash - (suggested_shares * float(current_price)),
            )
        elif action not in {"buy", "sell"}:
            suggested_shares = None

        # Reutilizar las estadísticas de precio ya calculadas para la decisión;
        # solo se recalculan si no se obtuvieron antes (p. ej. cuando
        # compute_price_statistics ya las dejó en metrics sin objeto propio).
        if price_statistics is None:
            try:
                from investmentops.analysis_engines.price_statistics import calculate_price_statistics
                price_statistics = calculate_price_statistics(
                    ticker, years=PORTFOLIO_PRICE_HISTORY_YEARS
                )
            except Exception:
                pass

        actions.append(
            PortfolioAction(
                ticker=ticker,
                held_shares=held_shares,
                average_cost=average_cost,
                market_value=market_value,
                unrealized_pnl=unrealized_pnl,
                unrealized_pnl_pct=unrealized_pnl_pct,
                action=action,
                current_price=current_price,
                target_price=target_price,
                buy_price=current_price if action == "buy" else buy_price,
                sell_price=sell_price,
                suggested_shares=suggested_shares,
                reason=reason,
                price_statistics=price_statistics,
            )
        )

    if not ranked_candidates:
        return PortfolioRecommendation(
            portfolio_tickers=tuple(tickers),
            ranked_candidates=(),
            recommendation="hold",
            rationale="No se pudo obtener un ranking útil con los tickers recibidos.",
            cash=portfolio_cash,
            risk_profile=risk_profile,
            holdings_tickers=tuple(holdings_list),
            ai_summary=None,
            shortlist_evidence=(),
        )

    top_ticker, top_score = ranked_candidates[0]

    sell_count = sum(1 for action in actions if action.action == "sell")
    buy_count = sum(1 for action in actions if action.action == "buy")

    # `ranked_candidates` puede llevar scores de categoría (0-1, camino de
    # preanálisis/market) o scores firmados de discover() (camino legado de
    # file/watchlist). Normalizar los umbrales según la escala usada evita
    # ramas muertas (p. ej. "negative_count" siempre 0 en la escala 0-1).
    category_scored = any(
        getattr(selected_by_ticker.get(t), "category_global_score", None) is not None
        for t, _ in ranked_candidates
    )
    if category_scored:
        top_is_bullish = top_score >= 0.55
        half_are_bullish = sum(1 for _, s in ranked_candidates if s >= 0.55) >= max(2, len(ranked_candidates) // 2)
        half_are_weak = sum(1 for _, s in ranked_candidates if s < 0.30) >= max(2, len(ranked_candidates) // 2)
        top_is_weak = top_score < 0.30
    else:
        top_is_bullish = top_score >= 0.05
        half_are_bullish = sum(1 for _, s in ranked_candidates if s >= 0.0) >= max(2, len(ranked_candidates) // 2)
        half_are_weak = sum(1 for _, s in ranked_candidates if s < 0.0) >= max(2, len(ranked_candidates) // 2)
        top_is_weak = top_score <= -0.05

    if sell_count > buy_count and sell_count >= max(1, len(actions) // 3):
        recommendation = "sell"
    elif buy_count > 0 and half_are_bullish and top_is_bullish:
        recommendation = "buy"
    elif half_are_weak and top_is_weak:
        recommendation = "sell"
    else:
        recommendation = "wait" if buy_count == 0 and sell_count == 0 else "hold"

    rationale_lines = [
        f"Universo analizado: {len(tickers)} empresa(s).",
        f"Shortlist determinista enviado a IA: {len(selected_for_payload)} empresa(s).",
        f"Mejor candidato: {top_ticker} con score {top_score:.4f}.",
        f"Entre los {len(ranked_candidates)} candidatos finales hay {buy_count} acción(es) "
        f"de compra, {sell_count} de venta y el resto de mantener/esperar.",
    ]
    if preanalysis_context is not None and 'preanalysis_rows_for_report' in locals():
        # Add detailed universe statistics
        rationale_lines.append(
            f"Estadísticas del universo: {len(tickers)} tickers del screener, "
            f"{len(preanalysis_rows_for_report)} tras preanálisis y deduplicación, "
            f"{len(selected_for_payload)} seleccionados para IA."
        )
    if preanalysis_context is not None:
        rationale_lines.append(
            "El ranking prioriza calidad, crecimiento, valoración, riesgo, momentum "
            "y consistencia histórica sin favorecer solo market cap o momentum extremo."
        )
    else:
        rationale_lines.append(
            "Se prioriza el ranking cuantitativo y el backtest simple "
            "para construir la recomendación final."
        )

    if holdings_list:
        rationale_lines.append(
            f"El portafolio actual aporta contexto adicional con {len(holdings_list)} ticker(s) en cartera."
        )
    if portfolio_cash > 0:
        rationale_lines.append(f"Efectivo disponible para operar: {portfolio_cash:.2f}.")
    rationale_lines.append(f"Perfil de riesgo: {risk_profile}.")

    ai_summary = None
    if use_ai_summary:
        ai_summary = _summarize_portfolio_with_ai(
            selected=selected_for_payload,
            ranked_candidates=ranked_candidates,
            actions=actions,
            portfolio_cash=portfolio_cash,
            risk_profile=risk_profile,
            cash_buffer=cash_buffer,
            portfolio_value=portfolio_value,
            positions=list(positions.values()),
            holdings_list=holdings_list,
            universe_size=len(tickers),
            config=config,
        )

        if ai_summary:
            actions, ai_decision_mode = _reconcile_actions_with_ai(
                ai_summary,
                actions,
                portfolio_cash=portfolio_cash,
                cash_buffer=cash_buffer,
                portfolio_value=portfolio_value,
                max_position_pct=max_position_pct,
            )
            if ai_decision_mode == "ai_authoritative":
                buy_count = sum(1 for action in actions if action.action == "buy" and (action.suggested_shares or 0) > 0)
                sell_count = sum(1 for action in actions if action.action == "sell")
                recommendation = "sell" if sell_count > buy_count and sell_count else "buy" if buy_count else "hold" if any(action.action == "hold" for action in actions) else "wait"


    report_path = None
    if save_report:
        report_path = save_portfolio_report(
            PortfolioRecommendation(
                portfolio_tickers=tuple(tickers),
                ranked_candidates=tuple(ranked_candidates),
                recommendation=recommendation,
                rationale=" ".join(rationale_lines),
                cash=portfolio_cash,
                risk_profile=risk_profile,
                holdings_tickers=tuple(holdings_list),
                ai_summary=ai_summary,
                actions=tuple(actions),
                shortlist_evidence=tuple(shortlist_evidence),
            ),
            output_dir=output_dir,
            config=config,
            preanalysis_rows=preanalysis_rows_for_report if preanalysis_context is not None else None,
            ai_shortlist_size=len(selected_for_payload) if use_ai_summary else None,
        )

    rationale = " ".join(rationale_lines)

    return PortfolioRecommendation(
        portfolio_tickers=tuple(tickers),
        ranked_candidates=tuple(ranked_candidates),
        recommendation=recommendation,
        rationale=rationale,
        cash=portfolio_cash,
        risk_profile=risk_profile,
        holdings_tickers=tuple(holdings_list),
        ai_summary=ai_summary,
        actions=tuple(actions),
        report_path=report_path,
        shortlist_evidence=tuple(shortlist_evidence),
    )


def run_watchlist(
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    news_provider: FMPNewsProvider | None = None,
    output_dir: str | Path | None = None,
    formats: Sequence[str] | None = None,
    watchlist_path: str | Path | None = None,
) -> WatchlistRunResult:
    """Re-investiga todas las empresas de la watchlist local, detecta qué
    cambió desde la última ejecución, y genera sus reportes.

    Cubre la tarea "Implementar ese comando reutilizando el flujo de la
    Fase 8, incorporando la detección de cambios" (TASKS.md, Fase 9,
    "Orquestador y CLI"), sobre la decisión ya fijada en
    `investmentops/cli/AUTOMATED_RUN_CLI.md`: no se introduce ningún
    comando ni flag nuevo — este mismo `run_watchlist` (ya existente
    desde la Fase 8) se extiende para incorporar la detección de cambios.

    Para cada ticker de la watchlist local (vía
    `investmentops.data_layer.watchlist.list_watchlist`), en el mismo
    orden:

    1. Obtiene los datos normalizados actuales (`fetch_and_normalize`
       para `FinancialStatement`/`MarketData`; `fetch_and_normalize_news`
       para `News`). Un fallo de cualquiera de las dos consultas
       (`DataProviderError`/`NormalizationError`) no detiene el resto del
       flujo para este ticker: simplemente no hay dato de ese tipo con el
       que comparar ni que cachear en este paso.
    2. Compara esos datos contra el histórico cacheado de la ejecución
       anterior (`investmentops.core.change_detection.detect_changes`,
       Fase 9, ya implementado; no dispara ninguna consulta externa
       adicional) y traduce el resultado a un `ChangeSummary` legible
       (`mark_changes`).
    3. Guarda en la caché local los datos obtenidos con éxito
       (`save_financial_statement`/`save_market_data`/`save_news`, ya
       existentes desde las Fases 1/4), sobrescribiendo el histórico
       anterior — la comparación del paso 2 ya ocurrió contra el valor
       previo a esta escritura.
    4. Ejecuta `investigate_and_generate_reports(ticker, ...)` (Fase 2/8,
       sin modificar), que internamente reutiliza `investigate` con su
       propio manejo de fallos parciales.

    Un ticker problemático (datos incompletos, fallo de un agente) no
    detiene la re-investigación de los demás, mismo criterio ya aplicado
    por `compare` (Fase 5) y por la versión anterior de esta misma
    función (Fase 8).

    Parameters
    ----------
    config:
        Configuración ya cargada, propagada a `list_watchlist`,
        `fetch_and_normalize`, `fetch_and_normalize_news`,
        `detect_changes`, las funciones `save_*` de caché, y a cada
        llamada de `investigate_and_generate_reports`.
    provider:
        Proveedor de datos fundamentales ya construido, propagado a
        `fetch_and_normalize` y a cada llamada de
        `investigate_and_generate_reports`.
    news_provider:
        Proveedor de noticias ya construido, propagado a
        `fetch_and_normalize_news` y a cada llamada de
        `investigate_and_generate_reports`.
    output_dir:
        Ruta al directorio donde guardar los reportes de cada empresa,
        propagada tal cual a cada llamada de
        `investigate_and_generate_reports`.
    formats:
        Qué formato(s) de reporte generar para cada empresa, propagado
        tal cual a `investigate_and_generate_reports`.
    watchlist_path:
        Ruta al archivo de watchlist, propagada tal cual a
        `list_watchlist`.

    Returns
    -------
    WatchlistRunResult
        `tickers`, `results`, `report_paths` y `change_summaries` (nuevo
        en esta tarea), los cuatro en el mismo orden. Si la watchlist
        está vacía, los cuatro campos son listas vacías, sin lanzar
        ninguna excepción.

    Raises
    ------
    ValueError, ReportError, ConfigError
        Ver `investigate_and_generate_reports`/`generate_reports`.
    WatchlistError
        Ver `investmentops.data_layer.watchlist.list_watchlist`, si el
        archivo de watchlist existe pero está corrupto.
    CacheError
        Ver `investmentops.core.change_detection.detect_changes` (vía
        `get_research_detail`), si el archivo de caché existe pero está
        corrupto.
    """
    tickers = list_watchlist(watchlist_path=watchlist_path, config=config)

    results: list[ResearchResult] = []
    report_paths: list[list[Path]] = []
    change_summaries: list[ChangeSummary] = []

    for ticker in tickers:
        try:
            company_data = fetch_and_normalize(ticker, config=config, provider=provider)
            current_financial_statement: FinancialStatement | None = (
                company_data.financial_statement
            )
            current_market_data: MarketData | None = company_data.market_data
        except (DataProviderError, NormalizationError):
            current_financial_statement = None
            current_market_data = None

        try:
            current_news: list[News] | None = fetch_and_normalize_news(
                ticker, config=config, provider=news_provider
            )
        except (DataProviderError, NormalizationError):
            current_news = None

        change_result = detect_changes(
            ticker,
            current_news=current_news,
            current_market_data=current_market_data,
            config=config,
        )
        change_summaries.append(mark_changes(change_result))

        if current_financial_statement is not None:
            save_financial_statement(ticker, current_financial_statement, config=config)
        if current_market_data is not None:
            save_market_data(ticker, current_market_data, config=config)
        if current_news is not None:
            save_news(ticker, current_news, config=config)

        result, paths = investigate_and_generate_reports(
            ticker,
            config=config,
            provider=provider,
            news_provider=news_provider,
            output_dir=output_dir,
            formats=formats,
        )
        results.append(result)
        report_paths.append(paths)

    return WatchlistRunResult(
        tickers=tickers,
        results=results,
        report_paths=report_paths,
        change_summaries=change_summaries,
    )