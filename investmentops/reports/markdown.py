# investmentops/reports/markdown.py
"""Generador de reportes en Markdown.

Cubre, hasta ahora, doce tareas de TASKS.md, Fase 2 ("Generador Markdown"),
Fase 3 ("Reportes"), Fase 4 ("Reportes"), Fase 5 ("Reportes"), Fase 6
("Reportes") y Fase 9 ("Reportes"):

- "Implementar la plantilla base de reporte en Markdown (encabezados,
  secciones vacías)." (ya completada, ver PROGRESS.md).
- "Implementar el volcado de los hallazgos de salud financiera en la
  sección correspondiente." (ya completada, ver PROGRESS.md).
- "Implementar el volcado de los hallazgos de valoración en la sección
  correspondiente." (ya completada, ver PROGRESS.md).
- "Implementar la sección de fuentes/procedencia (qué proveedor, qué
  fecha) al final del reporte." (ya completada, ver PROGRESS.md).
- "Implementar el guardado del archivo Markdown generado en una ruta
  local configurable." (ya completada, ver PROGRESS.md).
- "Añadir la sección 'Evolución de ingresos y beneficios' a la plantilla
  Markdown, conforme al formato ya decidido." (ya completada, ver
  PROGRESS.md).
- "Añadir la sección 'Noticias recientes relevantes' a la plantilla
  Markdown." (ya completada, ver PROGRESS.md).
- "Añadir la sección 'Comparables del sector' a la plantilla Markdown."
  (ya completada, ver PROGRESS.md).
- "Adaptar el generador Markdown para soportar un reporte de comparación
  (varias empresas) además del reporte individual." (ya completada, ver
  PROGRESS.md).
- "Añadir la sección 'Lecturas por estrategia de inversión' a la
  plantilla Markdown, presentando cada estrategia por separado." (ya
  completada, ver PROGRESS.md).
- "Añadir a la plantilla de reporte (Markdown y HTML) una sección
  opcional de 'cambios desde la última ejecución'." (esta tarea).

## Dónde vive la procedencia de IA

`investmentops/reports/REPORT_SECTIONS.md` ya fija, para cada sección de
análisis ("Salud financiera", "Valoración"), un orden de cuatro partes:
hallazgos → métricas de soporte → limitaciones → **procedencia de la
interpretación de IA** (`provenance`: proveedor y modelo). Esta tarea
implementa exactamente esa cuarta parte, dentro de `_render_analysis_body`
(reutilizada, sin cambios de firma, por ambas secciones), en vez de
introducir una sección nueva y separada al final del documento: el título
de la tarea en `TASKS.md` ("al final del reporte") se satisface en el
sentido de "al final de cada bloque de análisis", que es el diseño ya
documentado y más específico de `REPORT_SECTIONS.md`.

Además del proveedor y modelo (`ai_provider`, `ai_model`), se incluye la
fecha de generación (`generated_at`), conforme a lo que pide literalmente
la tarea en `TASKS.md` ("qué proveedor, qué fecha"): `AnalysisProvenance`
ya expone ese dato y no hay razón para omitirlo del reporte.

Si el agente correspondiente no completó su análisis, la sección sigue
sin ningún contenido (ni hallazgos, ni métricas, ni procedencia): mismo
comportamiento ya usado en las tareas anteriores.

## Sección "Evolución de ingresos y beneficios"

Cubre la tarea "Añadir la sección 'Evolución de ingresos y beneficios' a
la plantilla Markdown, conforme al formato ya decidido" (TASKS.md, Fase
3, "Reportes"), sobre el formato ya fijado en
`investmentops/reports/TREND_PRESENTATION.md`.

`_find_analysis` (ya generalizada, no acoplada a ningún `analysis_id`
concreto) ahora también se usa para buscar, dentro de
`ResearchResult.analysis_results`, el `AnalysisResult` con
`analysis_id == "trend_analysis"` (ver
`investmentops.analysis_engines.trends.AGENT_ID` y su conversión en
`investmentops.core.orchestrator._trend_analysis_result_to_analysis_result`).
Este resultado sigue siendo un `AnalysisResult` normal (con una
`AnalysisProvenance` centinela, `ai_provider="none"`,
`ai_model="deterministic"`, ver `TREND_INTEGRATION.md`), por lo que no
requiere ningún tipo ni contrato nuevo.

A diferencia de "Salud financiera"/"Valoración" (que vuelcan
`supporting_metrics` como una lista plana `- clave: valor`), esta
sección reemplaza esa lista por una **tabla Markdown** para las dos
claves que son mapeos por periodo
(`revenue_growth_by_period`/`net_income_growth_by_period`, ver
`TREND_PRESENTATION.md`, "Decisión: tabla simple, una fila por
periodo").

Orden dentro de la sección (mismo orden fijado en `TREND_PRESENTATION.md`):
hallazgos → tabla (omitida si ambos mapeos están vacíos) → limitaciones →
procedencia.

## Sección "Noticias recientes relevantes"

Cubre la tarea "Añadir la sección 'Noticias recientes relevantes' a la
plantilla Markdown" (TASKS.md, Fase 4, "Reportes"). A diferencia de la
sección de tendencia, `TASKS.md` no desglosó una tarea de diseño previa
y separada para el formato de esta sección (solo existen las dos tareas
de implementación, Markdown y HTML); la decisión de formato se toma aquí
mismo, documentada en este docstring.

`NEWS_RELEVANCE_AGENT_ID` (``"news_relevance"``, el mismo identificador
usado en `investmentops.analysis_engines.news_relevance.AGENT_ID` y
propagado tal cual por
`investmentops.core.orchestrator._news_relevance_result_to_analysis_result`
al convertir su resultado a `AnalysisResult`) se reutiliza junto con
`_find_analysis` (ya genérica) para localizar el `AnalysisResult`
correspondiente. Es un `AnalysisResult` normal, con una
`AnalysisProvenance` centinela (`ai_provider="none"`,
`ai_model="deterministic"`, mismo criterio ya justificado en
`TREND_INTEGRATION.md` y reutilizado sin una nueva decisión de diseño
para este motor).

`supporting_metrics["relevant_news"]` es una lista de dicts (`title`,
`summary`, `source`, `published_at`, `url`), no un mapeo de escalares
por periodo (a diferencia de la tabla de tendencia) ni un puñado de
escalares sueltos (a diferencia de salud financiera/valoración): cada
noticia trae demasiado texto libre (título + resumen + fuente + fecha +
URL) para caber legiblemente en una fila de tabla. Por eso esta sección
usa una **lista Markdown**, un ítem por noticia relevante:

    - **<título>** (<fuente>, <fecha ISO 8601>): <resumen> ([Leer más](<url>))

- Un ítem por elemento de `relevant_news`, en el mismo orden en que ya
  vienen (preservado desde `filter_relevant_news`, ver
  `investmentops.analysis_engines.news_relevance`).
- La lista se omite por completo si `relevant_news` está vacía (ninguna
  noticia relevante, o ninguna noticia en absoluto): en ese caso basta
  con el hallazgo ya generado por `_describe_relevant_news_count`
  ("No se encontraron noticias recientes relevantes en los últimos N
  día(s).").
- Los `findings` (un único hallazgo con la cantidad de noticias
  encontradas) y la procedencia (línea "Generado por: ...") reutilizan
  exactamente el mismo formato de texto ya usado por las demás
  secciones.

Orden dentro de la sección: hallazgos → lista de noticias relevantes
(omitida si está vacía) → limitaciones → procedencia.

## Sección "Comparables del sector"

Cubre la tarea "Añadir la sección 'Comparables del sector' a la
plantilla Markdown" (TASKS.md, Fase 5, "Reportes"). Mismo criterio que
"Noticias recientes relevantes": `TASKS.md` no desglosó una tarea de
diseño separada para el formato de esta sección; la decisión se toma
aquí mismo.

`COMPARABLES_AGENT_ID` (``"comparables"``, el mismo identificador usado
en `investmentops.analysis_engines.comparables.AGENT_ID` y propagado tal
cual por
`investmentops.core.orchestrator._comparables_analysis_result_to_analysis_result`
al convertir su resultado a `AnalysisResult`) se reutiliza junto con
`_find_analysis` (ya genérica) para localizar el `AnalysisResult`
correspondiente. Es un `AnalysisResult` normal, con una
`AnalysisProvenance` centinela (`ai_provider="none"`,
`ai_model="deterministic"`, mismo criterio ya usado por los motores de
tendencia y noticias relevantes: este motor tampoco invoca ningún
proveedor de IA, ver `investmentops.analysis_engines.comparables`, "Por
qué no se usa AnalysisResult/AnalysisProvenance").

`supporting_metrics` de este motor tiene una forma distinta a las demás
secciones: `{"company": {...}, "comparisons": {...}}` (ver
`investmentops.analysis_engines.comparables.assemble_comparables_analysis`).
Esta sección la vuelca en dos partes:

1. **Métricas de la empresa** (`supporting_metrics["company"]`, sin la
   clave `"ticker"`): un puñado de escalares (`net_margin`,
   `debt_to_revenue`, `price_to_earnings`, `price_to_sales`), volcados
   como lista plana `- clave: valor`, mismo formato ya usado por "Salud
   financiera"/"Valoración" — a diferencia de la tendencia (que no
   repite su agregado escalar porque ya está en el texto de los
   hallazgos), aquí sí aporta información nueva: el valor concreto de
   cada métrica de la empresa investigada, que los hallazgos no
   detallan explícitamente (solo narran cuántos pares quedan por
   encima/debajo).
2. **Tabla comparativa** (`supporting_metrics["comparisons"]`, un mapeo
   de nombre de métrica a una lista de comparaciones por par): se
   combina en una única tabla Markdown, una fila por combinación
   (métrica, par), mismo criterio de "tabla en vez de lista plana para
   datos multidimensionales" ya aplicado por la tabla de variación
   periodo a periodo de tendencia:
    Métrica     | Par  | Valor empresa | Valor par | Posición
    ------------+------+---------------+-----------+------------
    net_margin  | MSFT | 0.15          | 0.2       | por_debajo
Los valores `None` (métrica no calculable para la empresa o el par)
   y las posiciones `None` (no comparable) se muestran como `"—"`, mismo
   símbolo ya usado por la tabla de tendencia para variaciones no
   calculables. La tabla se omite por completo si `comparisons` no tiene
   ninguna entrada en ninguna métrica (la empresa no tiene pares, ver
   `investmentops.analysis_engines.comparables.NO_PEERS_LIMITATION`): en
   ese caso basta con el hallazgo ya generado y la limitación
   correspondiente.

Orden dentro de la sección: hallazgos → métricas propias de la empresa
(omitida si no hay ninguna) → tabla comparativa (omitida si no hay pares) →
limitaciones → procedencia de IA (centinela).

## Reporte de comparación (varias empresas)

Cubre la tarea "Adaptar el generador Markdown para soportar un reporte
de comparación (varias empresas) además del reporte individual"
(TASKS.md, Fase 5, "Reportes"). No hay una tarea de diseño previa y
separada para el formato de este reporte; la decisión se toma aquí
mismo, mismo criterio ya aplicado a "Noticias recientes relevantes"/
"Comparables del sector".

### Decisión de formato: reutilizar `render_markdown` por empresa, anidado bajo un encabezado de comparación

`render_markdown_comparison(tickers, results)` no define una estructura
nueva y paralela para el reporte comparativo (ej. una tabla única con
todas las métricas de todas las empresas lado a lado). En su lugar,
reutiliza, sin modificarlo, `render_markdown` para producir el reporte
individual completo de cada empresa (`ResearchResult`), y los anida bajo
un único documento de comparación, desplazando un nivel cada encabezado
Markdown de nivel 1 o 2 que produce `render_markdown` (`# ` -> `## `,
`## ` -> `### `, vía `_shift_markdown_headings`) para que la jerarquía
del documento quede correcta:

    # Comparación: AAPL, MSFT
    ## Investigación: AAPL
    ### Salud financiera
    ...
    ## Investigación: MSFT
    ### Salud financiera
    ...

Se elige esta reutilización, en vez de una tabla comparativa
escalar-por-escalar (ya cubierta, para una única empresa frente a sus
pares, por la sección "Comparables del sector" del reporte individual),
por dos motivos:

- **No hay ningún cálculo comparativo nuevo que ensamblar en esta
  tarea.** `investmentops.core.orchestrator.compare` ya deja explícito
  que no calcula ningún posicionamiento relativo entre las empresas
  comparadas — solo ejecuta `investigate(...)` para cada una. El
  posicionamiento relativo ya existe, por separado, como el motor de
  comparables (`run_comparables_engine`), y no está conectado a este
  flujo (ver PROGRESS.md). Reproducir aquí una tabla comparativa
  escalar-por-escalar duplicaría, sin ninguna fuente de datos nueva,
  algo que ese motor ya hace mejor (con posición relativa explícita, no
  solo el valor crudo de cada empresa).
- **Ninguna empresa pierde ninguna sección de su reporte individual.**
  Un usuario que compara dos empresas normalmente quiere ver el análisis
  completo de cada una (salud financiera, valoración, tendencia,
  noticias, comparables, lecturas por estrategia), no solo un resumen
  recortado — reutilizar `render_markdown` tal cual garantiza eso sin
  reimplementar ninguna de sus secciones.

### Por qué recibe `tickers`/`results` sueltos y no un `ComparisonResult`

`investmentops.core.orchestrator.ComparisonResult` no se importa aquí:
`investmentops.core.orchestrator` ya importa `investmentops.reports`
(`render_markdown`, `render_html`, `save_markdown_report`,
`save_html_report`) para `generate_reports`/
`investigate_and_generate_reports`, por lo que importar `ComparisonResult`
desde este módulo crearía un ciclo de importación
(`core.orchestrator` -> `reports` -> `reports.markdown` ->
`core.orchestrator`). Esta función acepta en su lugar los dos campos que
expone `ComparisonResult` (`tickers`, `results`) como parámetros
sueltos: quien la invoque (el orquestador, la CLI) puede pasarle
`comparison.tickers`/`comparison.results` directamente, sin que este
módulo dependa del tipo concreto que los agrupa.

### Manejo de listas vacías o desalineadas

Esta función no valida que `len(tickers) == len(results)` ni que los
tickers coincidan con `result.company.ticker` de cada `ResearchResult`:
`ComparisonResult` ya garantiza esa correspondencia por construcción
(`compare(...)` produce un `ResearchResult` por cada ticker, en el mismo
orden). El título del documento (`# Comparación: ...`) usa `tickers`
(los solicitados originalmente, sin normalizar, ver
`ComparisonResult.tickers`); el cuerpo usa `results` (uno por empresa,
cada uno ya con su propio ticker normalizado en `result.company.ticker`,
visible en su propio encabezado `## Investigación: <ticker>` ya
producido por `render_markdown`).

## Sección "Lecturas por estrategia de inversión"

Cubre la tarea "Añadir la sección 'Lecturas por estrategia de inversión'
a la plantilla Markdown, presentando cada estrategia por separado"
(TASKS.md, Fase 6, "Reportes"). Mismo criterio que "Noticias recientes
relevantes"/"Comparables del sector": `TASKS.md` no desglosó una tarea
de diseño separada para el formato de esta sección; la decisión se toma
aquí mismo.

A diferencia de los motores de tendencia/noticias relevantes/comparables
(que no invocan IA y usan una `AnalysisProvenance` centinela), los tres
agentes de estrategia (`value`, `growth`, `quality`, Fase 6) ya invocan
un proveedor de IA real y devuelven un `AnalysisResult` con exactamente
la misma forma que "Salud financiera"/"Valoración": hallazgos, un puñado
de `supporting_metrics` escalares, limitaciones y `provenance` genuina.
Por eso esta sección **reutiliza sin modificarla** `_render_analysis_body`
(la misma función ya usada por esas dos secciones), en vez de escribir
un volcado nuevo — a diferencia de tendencia/noticias/comparables, que sí
necesitaron su propio volcado por tener formas de `supporting_metrics`
distintas (mapeos por periodo, listas de dicts, estructuras anidadas).

### Estructura: un encabezado de sección + una subsección por estrategia

    ## Lecturas por estrategia de inversión

    ### Value investing
    <hallazgos, métricas, limitaciones, procedencia>

    ### Growth investing
    <hallazgos, métricas, limitaciones, procedencia>

    ### Calidad (quality investing)
    <hallazgos, métricas, limitaciones, procedencia>

Cada estrategia tiene su **propio encabezado de nivel 3**, presentado
siempre (esté o no presente su `AnalysisResult`), igual criterio ya
usado por los encabezados de nivel 2 de las demás secciones: esto es lo
que garantiza, conforme a `GOALS.md` ("presentadas como opiniones
contrastables entre sí, no como una única verdad"), que ninguna lectura
se fusione con otra ni con un veredicto único — cada estrategia queda
visualmente delimitada y reconocible por sí sola, incluso si alguna no
se completó para esta investigación.

`_STRATEGY_SECTIONS` fija el orden y las tres estrategias a presentar
(`value` → `growth` → `quality`, mismo orden en que se listan en
`STRATEGIES.md`/se invocan en `investigate`), junto con la etiqueta
legible de cada una. Añadir una estrategia nueva en el futuro (fuera de
alcance de esta tarea, ver `STRATEGIES.md`) implicaría sumar una entrada
a esta tupla, sin tocar el resto de la función.

Si ninguna de las tres estrategias está presente en `analysis_results`
(ej. se investigó con un `provider`/`DataProvider` de prueba inyectado,
que no las incluye, ver `investmentops.core.orchestrator.investigate`),
la sección conserva solo los tres encabezados vacíos (`### Value
investing`, `### Growth investing`, `### Calidad (quality investing)`),
sin ningún contenido debajo — mismo comportamiento ya usado por el resto
de secciones del reporte.

## Sección opcional "Cambios desde la última ejecución" (Fase 9, esta tarea)

Cubre la tarea "Añadir a la plantilla de reporte (Markdown y HTML) una
sección opcional de 'cambios desde la última ejecución'" (TASKS.md, Fase
9, "Reportes"), sobre el `ChangeSummary` ya producido por
`investmentops.core.change_detection.mark_changes` (Fase 9, "Detección
de cambios", ya implementado).

A diferencia de las demás secciones (todas derivadas de un
`AnalysisResult` dentro de `ResearchResult.analysis_results`), este
`ChangeSummary` no forma parte de `ResearchResult` en absoluto: se
calcula por separado, hoy únicamente dentro de
`investmentops.core.orchestrator.run_watchlist` (Fase 9, "Orquestador y
CLI"), comparando los datos normalizados actuales contra el histórico
cacheado. Por eso `render_markdown` gana un parámetro **opcional**,
`change_summary: ChangeSummary | None = None`, en vez de intentar
derivarlo del propio `ResearchResult` (que no lo expone ni debe
exponerlo: no es un resultado de análisis, ver
`investmentops/core/CHANGE_DETECTION.md`).

- **`change_summary=None` (por defecto):** la sección se omite por
  completo (ni siquiera se imprime un encabezado vacío) — a diferencia
  de las secciones de análisis (que siempre muestran su encabezado
  aunque el `AnalysisResult` correspondiente esté ausente), aquí no hay
  ningún "encabezado siempre presente" que mostrar: la mayoría de
  investigaciones (`investigate`, fuera del flujo de `watchlist run`)
  simplemente no tienen ningún `ChangeSummary` que mostrar, y no tendría
  sentido anunciar una sección vacía que ni siquiera aplica a ese flujo.
  Esto preserva sin cambios la salida de todo el código ya existente que
  llama a `render_markdown(result)` sin este parámetro.
- **`change_summary` presente:** se agrega, como **última sección** del
  documento, `## Cambios desde la última ejecución`, con una lista `-
  descripción` por cada entrada de `change_summary.descriptions` si
  `change_summary.has_changes` es `True`, o el texto explícito
  `"(sin cambios detectados, o sin histórico previo con el que
  comparar)"` si es `False` — mismo criterio de "no confundir ausencia
  de base de comparación con ausencia de cambios" ya aplicado por
  `mark_changes` y por `format_watchlist_run_result`
  (`investmentops.cli`).
- Esta sección **solo contextualiza** los cambios ya detectados
  (noticias nuevas, variación de valoración): no agrega ninguna
  interpretación, síntesis ni sugerencia de acción propia; el texto de
  cada descripción ya viene generado por plantilla determinista desde
  `mark_changes`, sin pasar por ningún proveedor de IA.

Equivalente HTML: ver `investmentops.reports.html.render_html`, mismo
parámetro `change_summary` y mismo criterio de omisión/presentación.

## Guardado del archivo Markdown generado (`save_markdown_report`)

`save_markdown_report` escribe el texto ya renderizado por
`render_markdown` a un archivo local, en una ruta configurable. Sigue
exactamente el mismo patrón ya usado por
`investmentops.data_layer.cache._save_section` / `_resolve_cache_dir`
para la caché de datos normalizados:

1. **Resolución de la ruta de destino**, en este orden de prioridad:
   - `output_dir` recibido explícitamente (útil sobre todo para pruebas,
     sin depender de `config.local.toml` real en disco).
   - `[output].output_dir` en la configuración ya cargada (`config`) o,
     si tampoco se indica, en `investmentops.config.load_config()`. Esta
     clave ya está documentada en `CONFIGURATION.md` y presente en
     `config.example.toml` (`output_dir = "reports/"`) desde la Fase 1,
     pero hasta ahora no tenía ningún consumidor real.
   - `DEFAULT_OUTPUT_DIR` (``"reports/"``, el mismo valor de ejemplo ya
     usado en `config.example.toml`) si ninguna de las anteriores aplica.
2. **Creación del directorio** si no existe (`Path.mkdir(parents=True,
   exist_ok=True)`), igual criterio que la caché.
3. **Nombre del archivo:** `<TICKER>.md`, con el ticker normalizado a
   mayúsculas, consistente con la convención ya usada por la caché de
   datos normalizados (`<TICKER>.json`, ver
   `investmentops/data_layer/CACHE.md`) — un archivo por empresa, fácil
   de ubicar y de sobrescribir en investigaciones sucesivas del mismo
   ticker.
4. **Escritura del archivo** en UTF-8, sobrescribiendo por completo
   cualquier contenido previo del mismo ticker (una investigación nueva
   reemplaza el reporte anterior, sin necesidad de versionado: no hay
   evidencia todavía de un caso de uso que lo requiera).

Cualquier fallo (ticker vacío, fallo de E/S al crear el directorio o al
escribir el archivo) se señala mediante `ReportError`, nunca dejando
escapar una excepción específica de `pathlib`/E/S sin traducir, mismo
criterio ya aplicado por `CacheError` en
`investmentops.data_layer.cache`.

Fuera de alcance de este módulo:
- El generador HTML: ver `investmentops.reports.html`, que implementa el
  equivalente exacto de esta tarea.
- Conectar el motor de comparables (`run_comparables_engine`) con
  `investigate()`: no forma parte de esta tarea; hoy ningún
  `ResearchResult` real incluye un `AnalysisResult` con
  `analysis_id="comparables"` (ver `investmentops/core/orchestrator.py`).
- Conectar `render_markdown_comparison`/`save_markdown_report` con el
  orquestador o con la CLI para un nuevo formato de salida de `compare`:
  tarea separada y posterior de `TASKS.md`.
- Conectar `render_markdown(..., change_summary=...)` con
  `run_watchlist`/`format_watchlist_run_result`: no forma parte de esta
  tarea (que solo agrega la sección a la plantilla); esa conexión, si se
  hace, sería una tarea separada y posterior.
- Confirmar explícitamente que la sección nunca emite una sugerencia de
  acción: tarea separada y siguiente de la misma sección de `TASKS.md`
  ("Confirmar que esta sección solo contextualiza cambios, sin emitir
  ninguna sugerencia de acción").
- Gráficos o visualizaciones: fuera de alcance del MVP.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Sequence

from investmentops.analysis_engines.contracts import AnalysisResult
from investmentops.config import ConfigError, load_config
from investmentops.core.change_detection import ChangeSummary
from investmentops.core.research_result import ResearchResult
from investmentops.sec_edgar import fetch_filings_metadata

#: Identificador del agente de salud financiera, el mismo usado en
#: `investmentops.analysis_engines.financial_health.AGENT_ID`. No se
#: importa directamente desde ese módulo para no acoplar este generador
#: a la implementación concreta del agente (basta con el identificador
#: de texto, ya estable como parte de `AnalysisResult.analysis_id`).
FINANCIAL_HEALTH_AGENT_ID = "financial_health"

#: Identificador del agente de valoración, el mismo usado en
#: `investmentops.analysis_engines.valuation.AGENT_ID`. Mismo criterio
#: que `FINANCIAL_HEALTH_AGENT_ID`: no se importa desde el módulo del
#: agente para no acoplar este generador a su implementación concreta.
VALUATION_AGENT_ID = "valuation"

#: Identificador del motor de evolución de ingresos y beneficios, el
#: mismo usado en `investmentops.analysis_engines.trends.AGENT_ID` (y
#: propagado tal cual por
#: `investmentops.core.orchestrator._trend_analysis_result_to_analysis_result`
#: al convertir su resultado a `AnalysisResult`). Mismo criterio que los
#: dos identificadores anteriores: no se importa desde el módulo del
#: motor para no acoplar este generador a su implementación concreta.
TREND_ANALYSIS_AGENT_ID = "trend_analysis"

#: Identificador del motor de noticias relevantes, el mismo usado en
#: `investmentops.analysis_engines.news_relevance.AGENT_ID` (y propagado
#: tal cual por
#: `investmentops.core.orchestrator._news_relevance_result_to_analysis_result`
#: al convertir su resultado a `AnalysisResult`). Mismo criterio que los
#: identificadores anteriores: no se importa desde el módulo del motor
#: para no acoplar este generador a su implementación concreta.
NEWS_RELEVANCE_AGENT_ID = "news_relevance"

#: Identificador del motor de posicionamiento relativo, el mismo usado
#: en `investmentops.analysis_engines.comparables.AGENT_ID` (y propagado
#: tal cual por
#: `investmentops.core.orchestrator._comparables_analysis_result_to_analysis_result`
#: al convertir su resultado a `AnalysisResult`). Mismo criterio que los
#: identificadores anteriores: no se importa desde el módulo del motor
#: para no acoplar este generador a su implementación concreta.
COMPARABLES_AGENT_ID = "comparables"
SHORT_TERM_TRADING_AGENT_ID = "short_term_trading"

#: Identificador del agente de estrategia "value", el mismo usado en
#: `investmentops.analysis_engines.value.AGENT_ID`. A diferencia de
#: `TREND_ANALYSIS_AGENT_ID`/`NEWS_RELEVANCE_AGENT_ID`/`COMPARABLES_AGENT_ID`
#: (motores sin `provenance` real), este agente ya invoca un proveedor de
#: IA real (ver "Sección 'Lecturas por estrategia de inversión'" en el
#: docstring del módulo), por lo que su `AnalysisResult` se presenta
#: reutilizando `_render_analysis_body` sin ninguna adaptación adicional.
VALUE_AGENT_ID = "value"

#: Identificador del agente de estrategia "growth", el mismo usado en
#: `investmentops.analysis_engines.growth.AGENT_ID`. Mismo criterio que
#: `VALUE_AGENT_ID`.
GROWTH_AGENT_ID = "growth"

#: Identificador del agente de estrategia "calidad", el mismo usado en
#: `investmentops.analysis_engines.quality.AGENT_ID`. Mismo criterio que
#: `VALUE_AGENT_ID`/`GROWTH_AGENT_ID`.
QUALITY_AGENT_ID = "quality"

#: Estrategias a presentar en la sección "Lecturas por estrategia de
#: inversión", en el orden en que se muestran (mismo orden en que se
#: listan en `STRATEGIES.md`/se invocan en `investigate`). Cada entrada
#: es `(analysis_id, etiqueta_legible)`. Agregar una estrategia nueva en
#: el futuro implicaría sumar una entrada aquí, sin tocar el resto de
#: `render_markdown`.
_STRATEGY_SECTIONS: tuple[tuple[str, str], ...] = (
    (VALUE_AGENT_ID, "Value investing"),
    (GROWTH_AGENT_ID, "Growth investing"),
    (QUALITY_AGENT_ID, "Calidad (quality investing)"),
)

#: Valor por defecto si no se indica una ruta de salida explícita ni se
#: puede leer `[output].output_dir` desde `config.local.toml` (mismo
#: valor documentado como ejemplo en `config.example.toml`, sección
#: `[output]`).
DEFAULT_OUTPUT_DIR = "reports/"

#: Texto usado en la sección opcional "Cambios desde la última
#: ejecución" cuando `change_summary.has_changes` es `False` (sin
#: cambios relevantes detectados, o sin histórico previo con el que
#: comparar). Mismo texto ya usado por
#: `investmentops.cli.format_watchlist_run_result`, para que la consola
#: y los reportes describan la misma ausencia de forma consistente.
NO_CHANGES_MESSAGE = (
    "(sin cambios detectados, o sin histórico previo con el que comparar)"
)


class ReportError(RuntimeError):
    """Error al guardar un reporte generado en disco.

    Cubre el caso de un ticker vacío (para el que no existe un nombre de
    archivo válido) y cualquier fallo de E/S al crear el directorio de
    salida configurado o al escribir el archivo del reporte. Mismo
    criterio ya aplicado por `investmentops.data_layer.cache.CacheError`
    para la caché de datos normalizados.
    """


def _find_analysis(
    result: ResearchResult, analysis_id: str
) -> AnalysisResult | None:
    """Busca, dentro de `result.analysis_results`, el análisis con `analysis_id`.

    Devuelve ``None`` si ese agente no completó su análisis (no aparece
    en la lista), en cuyo caso la sección correspondiente del reporte
    conserva solo su encabezado vacío. Funciona igual para cualquier
    `analysis_id` (``"financial_health"``, ``"valuation"``,
    ``"trend_analysis"``, ``"news_relevance"``, ``"comparables"``,
    ``"value"``, ``"growth"``, ``"quality"``): no está acoplada a ningún
    agente concreto.
    """
    return next(
        (analysis for analysis in result.analysis_results if analysis.analysis_id == analysis_id),
        None,
    )


def _render_analysis_body(analysis: AnalysisResult) -> list[str]:
    """Construye las líneas de hallazgos, métricas, limitaciones y
    procedencia de IA de un análisis.

    Orden fijado en `REPORT_SECTIONS.md`: hallazgos → métricas de
    soporte → limitaciones → procedencia de la interpretación de IA
    (proveedor, modelo y fecha de generación). Reutilizada por "Salud
    financiera", "Valoración" y las tres subsecciones de "Lecturas por
    estrategia de inversión" (`value`/`growth`/`quality`, ver "Sección
    'Lecturas por estrategia de inversión'" en el docstring del módulo):
    no depende del `analysis_id` concreto, solo asume la forma común de
    `AnalysisResult` con `supporting_metrics` planos. No se usa para
    "Evolución de ingresos y beneficios", "Noticias recientes
    relevantes" ni "Comparables del sector": esas secciones reemplazan
    el volcado plano de `supporting_metrics` por una tabla o una lista
    (ver `_render_trend_analysis_body`, `_render_news_relevance_body`,
    `_render_comparables_body`).
    """
    lines: list[str] = []

    for finding in analysis.findings:
        lines.append(finding)
    lines.append("")

    if analysis.supporting_metrics:
        lines.append("**Métricas de soporte:**")
        lines.append("")
        for key, value in analysis.supporting_metrics.items():
            lines.append(f"- {key}: {_format_metric_value(value)}")
        lines.append("")

    if analysis.limitations:
        lines.append("**Limitaciones:**")
        lines.append("")
        for limitation in analysis.limitations:
            lines.append(f"- {limitation}")
        lines.append("")

    provenance = analysis.provenance
    lines.append(
        f"**Generado por:** {provenance.ai_provider} ({provenance.ai_model}) "
        f"el {provenance.generated_at.isoformat()}"
    )
    lines.append("")

    return lines


def _format_metric_value(value: Any) -> str:
    """Evita filtrar NaN/inf y conserva valores legibles en el reporte."""
    if isinstance(value, float):
        if not math.isfinite(value):
            return "No disponible"
        return str(value)
    if isinstance(value, dict):
        return str({key: _format_metric_value(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return str([_format_metric_value(item) for item in value])
    return str(value)


def _format_growth_percentage(value: Any) -> str:
    """Formatea una variación relativa (ej. ``0.083``) como porcentaje con signo.

    Devuelve ``"—"`` si `value` es ``None`` (periodo base en cero, ver
    `TREND_METRICS.md`), conforme a `TREND_PRESENTATION.md`, "Formato del
    valor". El signo siempre se muestra explícitamente (``+`` o ``-``),
    con un decimal.
    """
    if value is None or not isinstance(value, (int, float)) or not math.isfinite(value):
        return "—"
    return f"{value * 100:+.1f}%"


def _format_optional_ratio(value: Any) -> str:
    """Formatea un ratio (ej. ``0.083``) como porcentaje sin signo forzado.

    Devuelve ``"—"`` si `value` es ``None`` (estadística no calculable),
    mismo símbolo ya usado por `_format_growth_percentage` y
    `_format_comparable_value`.
    """
    if value is None or not isinstance(value, (int, float)) or not math.isfinite(value):
        return "—"
    return f"{value * 100:.1f}%"


#: Etiquetas legibles de las estadísticas agregadas de la serie que se
#: vuelcan como tabla resumen en la sección "Evolución de ingresos y
#: beneficios", en el orden en que se muestran. Solo incluye las
#: expresables como porcentaje; el resto (`net_margin_trend`,
#: `period_count`) ya aparecen en el texto de `findings`.
_TREND_STATISTICS_LABELS: tuple[tuple[str, str], ...] = (
    ("cagr_revenue", "CAGR de ingresos"),
    ("cagr_net_income", "CAGR de beneficios"),
    ("revenue_growth_volatility", "Volatilidad de la variación de ingresos"),
    ("net_income_growth_volatility", "Volatilidad de la variación de beneficios"),
    ("revenue_growth_consistency", "Periodos con ingresos al alza"),
    ("net_income_growth_consistency", "Periodos con beneficios al alza"),
    ("net_margin_latest", "Margen neto (último periodo)"),
    ("net_margin_change", "Cambio del margen neto"),
    ("net_margin_slope", "Pendiente del margen neto"),
    ("net_margin_trend", "Tendencia del margen neto"),
    ("revenue_max_drawdown", "Peor caída acumulada de ingresos"),
    ("net_income_max_drawdown", "Peor caída acumulada de beneficios"),
    ("profitable_period_ratio", "Periodos con beneficio positivo"),
    ("period_count", "Periodos analizados"),
)


def _render_trend_analysis_body(analysis: AnalysisResult) -> list[str]:
    """Construye las líneas de la sección "Evolución de ingresos y beneficios".

    Orden fijado en `TREND_PRESENTATION.md`: hallazgos → tabla de
    variación periodo a periodo (omitida si no hay datos) → limitaciones
    → procedencia de IA (centinela). A diferencia de
    `_render_analysis_body`, `supporting_metrics` no se vuelca como lista
    plana: las claves `revenue_growth_by_period`/
    `net_income_growth_by_period` (mapeos con un elemento por periodo) se
    combinan en una única tabla Markdown, una fila por periodo. Las
    claves `revenue_trend`/`net_income_trend` (tendencia agregada) no se
    repiten aparte: ya están incluidas en el texto de `findings` (ver
    `investmentops.analysis_engines.trends._describe_trend`).
    """
    lines: list[str] = []

    for finding in analysis.findings:
        lines.append(finding)
    lines.append("")

    revenue_by_period: dict[str, Any] = analysis.supporting_metrics.get(
        "revenue_growth_by_period", {}
    )
    net_income_by_period: dict[str, Any] = analysis.supporting_metrics.get(
        "net_income_growth_by_period", {}
    )

    if revenue_by_period or net_income_by_period:
        lines.append("| Periodo | Ingresos (var.) | Beneficios (var.) |")
        lines.append("|---|---|---|")
        for period_end in revenue_by_period:
            revenue_growth = revenue_by_period.get(period_end)
            net_income_growth = net_income_by_period.get(period_end)
            lines.append(
                f"| {period_end} | {_format_growth_percentage(revenue_growth)} "
                f"| {_format_growth_percentage(net_income_growth)} |"
            )
        lines.append("")

    if any(analysis.supporting_metrics.get(key) is not None for key, _ in _TREND_STATISTICS_LABELS):
        lines.append("**Resumen estadístico de la serie:**")
        lines.append("")
        lines.append("| Estadística | Valor |")
        lines.append("|---|---|")
        for key, value in (
            (key, analysis.supporting_metrics[key])
            for key, _ in _TREND_STATISTICS_LABELS
            if analysis.supporting_metrics.get(key) is not None
        ):
            label = dict(_TREND_STATISTICS_LABELS)[key]
            formatted = (
                str(value)
                if key in {"net_margin_trend", "period_count"}
                else _format_optional_ratio(value)
            )
            lines.append(f"| {label} | {formatted} |")
        lines.append("")

    if analysis.limitations:
        lines.append("**Limitaciones:**")
        lines.append("")
        for limitation in analysis.limitations:
            lines.append(f"- {limitation}")
        lines.append("")

    provenance = analysis.provenance
    lines.append(
        f"**Generado por:** {provenance.ai_provider} ({provenance.ai_model}) "
        f"el {provenance.generated_at.isoformat()}"
    )
    lines.append("")

    return lines


def _render_news_relevance_body(analysis: AnalysisResult) -> list[str]:
    """Construye las líneas de la sección "Noticias recientes relevantes".

    Orden: hallazgos → lista de noticias relevantes (omitida si no hay
    ninguna) → limitaciones → procedencia de IA (centinela). A diferencia
    de `_render_analysis_body`, `supporting_metrics` no se vuelca como
    lista plana: la clave `relevant_news` (una lista de dicts, no un
    escalar ni un mapeo por periodo) se vuelca como una lista Markdown,
    un ítem por noticia, ver "Sección 'Noticias recientes relevantes'"
    en el docstring del módulo.
    """
    lines: list[str] = []

    for finding in analysis.findings:
        lines.append(finding)
    lines.append("")

    relevant_news: list[dict[str, Any]] = analysis.supporting_metrics.get(
        "relevant_news", []
    )

    if relevant_news:
        for item in relevant_news:
            title = item.get("title", "")
            source = item.get("source", "")
            published_at = item.get("published_at", "")
            summary = item.get("summary", "")
            url = item.get("url", "")
            lines.append(
                f"- **{title}** ({source}, {published_at}): {summary} "
                f"([Leer más]({url}))"
            )
        lines.append("")

    if analysis.limitations:
        lines.append("**Limitaciones:**")
        lines.append("")
        for limitation in analysis.limitations:
            lines.append(f"- {limitation}")
        lines.append("")

    provenance = analysis.provenance
    lines.append(
        f"**Generado por:** {provenance.ai_provider} ({provenance.ai_model}) "
        f"el {provenance.generated_at.isoformat()}"
    )
    lines.append("")

    return lines


def _format_comparable_value(value: Any) -> str:
    """Formatea el valor de una métrica en la tabla comparativa.

    Devuelve ``"—"`` si `value` es ``None`` (métrica no calculable para
    la empresa o el par, ver
    `investmentops.analysis_engines.comparables.calculate_entity_metrics`),
    mismo símbolo ya usado por `_format_growth_percentage` para
    variaciones no calculables. A diferencia de esa función, aquí no se
    convierte a porcentaje: las cuatro métricas comparadas
    (`net_margin`, `debt_to_revenue`, `price_to_earnings`,
    `price_to_sales`) tienen unidades distintas (ratios, múltiplos), por
    lo que se muestra el valor crudo, igual que ya hace el volcado plano
    de `supporting_metrics` en `_render_analysis_body`.
    """
    if value is None:
        return "—"
    return str(value)


def _format_comparable_position(position: Any) -> str:
    """Formatea la posición relativa de una comparación en la tabla.

    Devuelve ``"—"`` si `position` es ``None`` (comparación no posible
    por falta de datos, ver
    `investmentops.analysis_engines.comparables.compare_metric`).
    """
    if position is None:
        return "—"
    return str(position)


def _render_comparables_body(analysis: AnalysisResult) -> list[str]:
    """Construye las líneas de la sección "Comparables del sector".

    Orden: hallazgos → métricas propias de la empresa investigada (lista
    plana, igual criterio que "Salud financiera"/"Valoración") → tabla
    comparativa por métrica y par (omitida si no hay ningún par) →
    limitaciones → procedencia de IA (centinela). Ver "Sección
    'Comparables del sector'" en el docstring del módulo para el
    criterio completo de formato.
    """
    lines: list[str] = []

    for finding in analysis.findings:
        lines.append(finding)
    lines.append("")

    company_metrics: dict[str, Any] = analysis.supporting_metrics.get("company", {})
    company_metric_items = [
        (key, value) for key, value in company_metrics.items() if key != "ticker"
    ]
    if company_metric_items:
        lines.append("**Métricas de la empresa:**")
        lines.append("")
        for key, value in company_metric_items:
            lines.append(f"- {key}: {_format_metric_value(value)}")
        lines.append("")

    comparisons: dict[str, list[dict[str, Any]]] = analysis.supporting_metrics.get(
        "comparisons", {}
    )
    has_any_comparison = any(comparisons.get(name) for name in comparisons)

    if has_any_comparison:
        lines.append("| Métrica | Par | Valor empresa | Valor par | Posición |")
        lines.append("|---|---|---|---|---|")
        for metric_name, entries in comparisons.items():
            for entry in entries:
                lines.append(
                    f"| {metric_name} | {entry.get('peer_ticker', '')} | "
                    f"{_format_comparable_value(entry.get('company_value'))} | "
                    f"{_format_comparable_value(entry.get('peer_value'))} | "
                    f"{_format_comparable_position(entry.get('position'))} |"
                )
        lines.append("")

    peer_statistics: dict[str, dict[str, Any]] = analysis.supporting_metrics.get(
        "peer_statistics", {}
    )
    statistics_rows = [
        (name, stats)
        for name, stats in peer_statistics.items()
        if stats.get("median") is not None
    ]
    if statistics_rows:
        lines.append("**Posición frente a la distribución del grupo:**")
        lines.append("")
        lines.append(
            "| Métrica | Empresa | Mediana pares | Mín. | Máx. | Percentil | "
            "vs. mediana |"
        )
        lines.append("|---|---|---|---|---|---|---|")
        for name, stats in statistics_rows:
            lines.append(
                f"| {name} | {_format_comparable_value(stats.get('company_value'))} "
                f"| {_format_comparable_value(stats.get('median'))} "
                f"| {_format_comparable_value(stats.get('minimum'))} "
                f"| {_format_comparable_value(stats.get('maximum'))} "
                f"| {_format_optional_ratio(stats.get('percentile'))} "
                f"| {_format_growth_percentage(stats.get('vs_median'))} |"
            )
        lines.append("")

    if analysis.limitations:
        lines.append("**Limitaciones:**")
        lines.append("")
        for limitation in analysis.limitations:
            lines.append(f"- {limitation}")
        lines.append("")

    provenance = analysis.provenance
    lines.append(
        f"**Generado por:** {provenance.ai_provider} ({provenance.ai_model}) "
        f"el {provenance.generated_at.isoformat()}"
    )
    lines.append("")

    return lines


def _format_metric_value(value: Any) -> str:
    """Evita filtrar NaN/inf y conserva valores legibles en el reporte."""
    if isinstance(value, float):
        if not math.isfinite(value):
            return "No disponible"
        return str(value)
    if isinstance(value, dict):
        return str({key: _format_metric_value(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return str([_format_metric_value(item) for item in value])
    return str(value)


def render_markdown(
    result: ResearchResult,
    *,
    change_summary: ChangeSummary | None = None,
    concise: bool = False,
) -> str:
    """Renderiza un `ResearchResult` como reporte Markdown.

    Construye el encabezado (identidad de la empresa investigada y fecha
    de ensamblado) y las secciones "Salud financiera", "Valoración",
    "Evolución de ingresos y beneficios", "Noticias recientes
    relevantes", "Comparables del sector" y "Lecturas por estrategia de
    inversión", conforme al orden fijado en
    `investmentops/reports/REPORT_SECTIONS.md` (las dos primeras) y a la
    ubicación ya usada por `investmentops.core.orchestrator.investigate`
    para los resultados de los motores/agentes posteriores (agregados
    después de valoración, en ese orden, en
    `ResearchResult.analysis_results`).

    Las seis secciones ya vuelcan su contenido completo cuando el(los)
    `AnalysisResult` correspondiente(s) están presentes. "Salud
    financiera" y "Valoración" vuelcan hallazgos, métricas de soporte
    (lista plana), limitaciones y procedencia de la interpretación de
    IA. "Evolución de ingresos y beneficios" vuelca hallazgos, una tabla
    de variación periodo a periodo, limitaciones y procedencia
    (centinela). "Noticias recientes relevantes" vuelca hallazgos, una
    lista de noticias relevantes (una por ítem), limitaciones y
    procedencia (centinela). "Comparables del sector" vuelca hallazgos,
    las métricas propias de la empresa, una tabla comparativa por
    métrica y par, limitaciones y procedencia (centinela). "Lecturas por
    estrategia de inversión" presenta, cada una en su propia subsección
    de nivel 3, las lecturas de `value`, `growth` y `quality` (ver
    "Sección 'Lecturas por estrategia de inversión'" en el docstring del
    módulo), reutilizando el mismo volcado plano ya usado por "Salud
    financiera"/"Valoración" (estos tres agentes ya invocan un proveedor
    de IA real, con `AnalysisProvenance` genuina).

    Además, si se indica `change_summary` (ver "Sección opcional
    'Cambios desde la última ejecución'" en el docstring del módulo), se
    agrega como última sección del documento. Si no se indica (valor por
    defecto, `None`), esa sección se omite por completo, preservando sin
    cambios la salida de todo el código ya existente que invoca esta
    función.

    Todavía no se incluye la sección condicional de "Fallos parciales"
    (tarea separada, fuera del alcance definido para "Generador
    Markdown" en `TASKS.md`; ya cubierta en texto plano de consola por
    `investmentops.cli.format_research_result`, Fase 1).

    Parameters
    ----------
    result:
        El `ResearchResult` ya ensamblado (ver
        `investmentops.core.orchestrator.investigate`).
    change_summary:
        El `ChangeSummary` ya calculado (ver
        `investmentops.core.change_detection.mark_changes`), típicamente
        producido dentro de `investmentops.core.orchestrator.run_watchlist`
        al comparar la investigación actual contra el histórico cacheado.
        Opcional: si no se indica, no se agrega ninguna sección de
        cambios al reporte.

    Returns
    -------
    str
        Texto Markdown del reporte, terminado en un único salto de línea
        final.
    """
    lines: list[str] = []

    lines.append(f"# Investigación: {result.company.ticker}")
    lines.append("")

    identity_details = [
        detail
        for detail in (result.company.name, result.company.sector, result.company.market)
        if detail
    ]
    if identity_details:
        lines.append(" · ".join(identity_details))
        lines.append("")

    lines.append(f"Generado: {result.generated_at.isoformat()}")
    lines.append("")

    if concise:
        summary_result = _find_analysis(result, "research_summary")
        lines.append("## Decisión")
        lines.append("")
        if summary_result is not None and summary_result.findings:
            decision_text = "\n\n".join(summary_result.findings).strip()
            if decision_text.lower().startswith("## decisión\n"):
                decision_text = decision_text.split("\n", 1)[-1].lstrip()
            lines.extend(decision_text.splitlines())
        else:
            lines.append("- **Acción:** NO INVERTIR")
            lines.append("- **Motivo:** No se pudo generar una decisión ejecutiva confiable.")
            lines.append("- **Qué debe confirmarse:** Disponibilidad de datos y análisis completo.")
        if result.failures:
            lines.append("")
            lines.append("**Avisos:** " + "; ".join(failure.reason for failure in result.failures))
        return "\n".join(lines).rstrip("\n") + "\n"

    if result.price_statistics is not None:
        statistics = result.price_statistics
        lines.append("## Estadísticas históricas de precio")
        lines.append("")
        lines.append(f"- Precio actual: {statistics.current_price if statistics.current_price is not None else 'n/a'}")
        lines.append(f"- Percentil actual: {statistics.current_percentile if statistics.current_percentile is not None else 'n/a'}")
        lines.append(f"- Clasificación: {statistics.position_classification or 'n/a'}")
        lines.append(f"- P10/P25/P50/P75/P90: {statistics.p10}, {statistics.p25}, {statistics.p50}, {statistics.p75}, {statistics.p90}")
        lines.append(f"- SMA50/SMA200: {statistics.sma50}, {statistics.sma200}")
        lines.append(f"- Volatilidad: {statistics.volatility if statistics.volatility is not None else 'n/a'}")
        lines.append(f"- Drawdown actual/máximo: {statistics.drawdown}, {statistics.max_drawdown}")
        lines.append(f"- Observaciones: {statistics.observations}")
        lines.append("")

    # Intento de mostrar un filing SEC reciente (si está disponible).
    try:
        filings = fetch_filings_metadata(result.company.ticker, limit=1)
        if filings:
            f = filings[0]
            if f.get("form") or f.get("filing_date") or f.get("filing_href"):
                form = f.get("form") or "form"
                date_txt = f.get("filing_date") or "n/a"
                href = f.get("filing_href")
                if href:
                    lines.append(f"Último filing SEC: {form} ({date_txt}) — [ver filing]({href})")
                else:
                    lines.append(f"Último filing SEC: {form} ({date_txt})")
                lines.append("")
                # low-noise: add concise SEC insights if present
                try:
                    from investmentops.sec_edgar import analyze_filings_for_insights
                    insights = analyze_filings_for_insights(result.company.ticker, limit=1)
                    if insights:
                        ins = insights[0]
                        alerts = []
                        if ins.get("material_8k"):
                            alerts.append("material 8-K detectado")
                        if ins.get("guidance_change"):
                            alerts.append(f"cambio guidance: {ins.get('guidance_change')}")
                        if alerts:
                            lines.append(f"**SEC insights:** {', '.join(alerts)}")
                            mdna = ins.get("mdna_excerpt")
                            if mdna:
                                snippet = mdna.replace('\n', ' ').strip()
                                if len(snippet) > 300:
                                    snippet = snippet[:297].rsplit(' ', 1)[0] + '...'
                                lines.append(f"**MD&A (excerpt):** {snippet}")
                            lines.append("")
                except Exception:
                    pass
    except Exception:
        # Silencioso en caso de fallo de red o parsing; el resto del reporte sigue
        pass

    lines.append("## Salud financiera")
    lines.append("")
    financial_health_result = _find_analysis(result, FINANCIAL_HEALTH_AGENT_ID)
    if financial_health_result is not None:
        lines.extend(_render_analysis_body(financial_health_result))
    else:
        lines.append("No disponible: el análisis de salud financiera no pudo completarse.")
        lines.append("")

    lines.append("## Valoración")
    lines.append("")
    valuation_result = _find_analysis(result, VALUATION_AGENT_ID)
    if valuation_result is not None:
        lines.extend(_render_analysis_body(valuation_result))
    else:
        lines.append("No disponible: el análisis de valoración no pudo completarse.")
        lines.append("")

    lines.append("## Evolución de ingresos y beneficios")
    lines.append("")
    trend_analysis_result = _find_analysis(result, TREND_ANALYSIS_AGENT_ID)
    if trend_analysis_result is not None:
        lines.extend(_render_trend_analysis_body(trend_analysis_result))
    else:
        lines.append("No disponible: no se obtuvo una serie histórica suficiente.")
        lines.append("")

    lines.append("## Noticias recientes relevantes")
    lines.append("")
    news_relevance_result = _find_analysis(result, NEWS_RELEVANCE_AGENT_ID)
    if news_relevance_result is not None:
        lines.extend(_render_news_relevance_body(news_relevance_result))
    else:
        lines.append("No disponible: no se pudieron obtener noticias recientes.")
        lines.append("")

    lines.append("## Trading de corto plazo")
    lines.append("")
    trading_result = _find_analysis(result, SHORT_TERM_TRADING_AGENT_ID)
    if trading_result is not None:
        lines.extend(_render_analysis_body(trading_result))
    else:
        lines.append("No disponible: no se pudo construir el contexto táctico.")
        lines.append("")

    lines.append("## Comparables del sector")
    lines.append("")
    comparables_result = _find_analysis(result, COMPARABLES_AGENT_ID)
    if comparables_result is not None:
        lines.extend(_render_comparables_body(comparables_result))
    else:
        lines.append("No disponible: no se pudieron obtener comparables del sector.")
        lines.append("")

    lines.append("## Lecturas por estrategia de inversión")
    lines.append("")
    for agent_id, label in _STRATEGY_SECTIONS:
        lines.append(f"### {label}")
        lines.append("")
        strategy_result = _find_analysis(result, agent_id)
        if strategy_result is not None:
            lines.extend(_render_analysis_body(strategy_result))
        else:
            lines.append("No disponible: esta lectura estratégica no pudo completarse.")
            lines.append("")

    lines.append("## Escenarios (1-2 años)")
    lines.append("")
    scenarios_result = _find_analysis(result, "scenarios")
    if scenarios_result is not None and scenarios_result.findings:
        for finding in scenarios_result.findings:
            lines.append(f"- {finding}")
        lines.append("")
        lines.append(
            "**Nota:** proyección determinista calculada en código (sin IA); "
            "múltiplo constante. Se invalida si el crecimiento realizado cae "
            "por debajo del escenario bajista."
        )
        lines.append("")
    else:
        lines.append("No disponible: no se pudo proyectar escenarios a 1-2 años.")
        lines.append("")

    summary_result = _find_analysis(result, "research_summary")
    lines.append("## Resumen ejecutivo")
    lines.append("")
    if summary_result is not None:
        summary_lines = list(summary_result.findings)
        if summary_lines and summary_lines[0].lstrip().lower().startswith("## resumen ejecutivo"):
            summary_lines[0] = summary_lines[0].split("\n", 1)[-1]
        for summary in summary_lines:
            lines.append(summary)
        lines.append("")
        lines.append(
            f"**Generado por:** {summary_result.provenance.ai_provider} "
            f"({summary_result.provenance.ai_model}) el "
            f"{summary_result.provenance.generated_at.isoformat()}"
        )
        lines.append("")
    else:
        lines.append("No disponible: la IA no pudo generar el resumen ejecutivo.")
        lines.append("")

    if change_summary is not None:
        lines.append("## Cambios desde la última ejecución")
        lines.append("")
        if change_summary.has_changes:
            for description in change_summary.descriptions:
                lines.append(f"- {description}")
        else:
            lines.append(NO_CHANGES_MESSAGE)
        lines.append("")

    if result.failures:
        lines.append("## Fallos parciales")
        lines.append("")
        for failure in result.failures:
            lines.append(f"- [{failure.stage}] {failure.identifier}: {failure.reason}")
        lines.append("")

    return "\n".join(lines).rstrip("\n") + "\n"


def _shift_markdown_headings(markdown_text: str) -> str:
    """Desplaza un nivel cada encabezado Markdown de nivel 1 o 2.

    Usada por `render_markdown_comparison` para anidar el reporte
    individual completo de cada empresa (ya renderizado por
    `render_markdown`, que solo usa encabezados `# ` y `## `) bajo el
    encabezado de nivel superior del documento de comparación
    (`# Comparación: ...`), ver "Reporte de comparación" en el docstring
    del módulo.

    Solo transforma líneas que empiezan exactamente con ``"# "`` (nivel
    1) o ``"## "`` (nivel 2) — las únicas dos profundidades que produce
    `render_markdown` a nivel superior (las subsecciones de "Lecturas
    por estrategia de inversión" ya usan `### `, un nivel más profundo,
    y no se ven afectadas por este desplazamiento) — sumando un ``#``
    adicional a cada una (``"# "`` -> ``"## "``, ``"## "`` -> ``"### "``).
    Ambos prefijos son mutuamente excluyentes (una línea que empieza con
    ``"## "`` no empieza con ``"# "``, ya que el segundo carácter es
    ``#``, no un espacio), por lo que no hay ambigüedad sobre cuál
    aplicar. El resto del texto (párrafos, listas, tablas, líneas en
    blanco, y los encabezados `### ` ya existentes) queda intacto.

    Parameters
    ----------
    markdown_text:
        Texto Markdown ya renderizado (típicamente la salida de
        `render_markdown(result)`).

    Returns
    -------
    str
        El mismo texto, con cada encabezado de nivel 1 o 2 desplazado un
        nivel hacia abajo.
    """
    shifted_lines: list[str] = []
    for line in markdown_text.split("\n"):
        if line.startswith("## ") or line.startswith("# "):
            shifted_lines.append("#" + line)
        else:
            shifted_lines.append(line)
    return "\n".join(shifted_lines)


def _comparison_score_label(result: ResearchResult) -> str:
    """Calcula una etiqueta legible de atractivo cuantitativo para la empresa.

    Esta vista no reemplaza la lógica de motor de comparables ni la
    evaluación completa de valor: es una síntesis de ayuda para el
    documento de comparación, basada en los resultados ya disponibles
    en el `ResearchResult` de cada empresa.
    """
    valuation = _find_analysis(result, VALUATION_AGENT_ID)
    financial_health = _find_analysis(result, FINANCIAL_HEALTH_AGENT_ID)
    growth = _find_analysis(result, GROWTH_AGENT_ID)
    quality = _find_analysis(result, QUALITY_AGENT_ID)

    pe = None
    if valuation is not None and isinstance(valuation.supporting_metrics, dict):
        pe = valuation.supporting_metrics.get("price_to_earnings")

    net_margin = None
    if financial_health is not None and isinstance(financial_health.supporting_metrics, dict):
        net_margin = financial_health.supporting_metrics.get("net_margin")
    elif quality is not None and isinstance(quality.supporting_metrics, dict):
        net_margin = quality.supporting_metrics.get("net_margin")

    debt_to_revenue = None
    if quality is not None and isinstance(quality.supporting_metrics, dict):
        debt_to_revenue = quality.supporting_metrics.get("debt_to_revenue")
    elif financial_health is not None and isinstance(financial_health.supporting_metrics, dict):
        debt_to_revenue = financial_health.supporting_metrics.get("debt_to_revenue")

    revenue_trend = None
    if growth is not None and isinstance(growth.supporting_metrics, dict):
        revenue_trend = growth.supporting_metrics.get("revenue_trend")

    positives = 0
    if isinstance(pe, (int, float)) and pe is not None and pe <= 20:
        positives += 1
    if isinstance(net_margin, (int, float)) and net_margin is not None and net_margin >= 0.15:
        positives += 1
    if isinstance(revenue_trend, str) and revenue_trend.lower() == "positive":
        positives += 1

    if positives >= 2:
        return "alto"
    if positives == 1:
        return "medio"
    return "bajo"


def _comparison_quality_label(result: ResearchResult) -> str:
    """Devuelve una etiqueta legible de calidad para la comparación."""
    financial_health = _find_analysis(result, FINANCIAL_HEALTH_AGENT_ID)
    quality = _find_analysis(result, QUALITY_AGENT_ID)

    net_margin = None
    if quality is not None and isinstance(quality.supporting_metrics, dict):
        net_margin = quality.supporting_metrics.get("net_margin")
    elif financial_health is not None and isinstance(financial_health.supporting_metrics, dict):
        net_margin = financial_health.supporting_metrics.get("net_margin")

    debt_to_revenue = None
    if quality is not None and isinstance(quality.supporting_metrics, dict):
        debt_to_revenue = quality.supporting_metrics.get("debt_to_revenue")
    elif financial_health is not None and isinstance(financial_health.supporting_metrics, dict):
        debt_to_revenue = financial_health.supporting_metrics.get("debt_to_revenue")

    if isinstance(net_margin, (int, float)) and net_margin is not None and net_margin >= 0.15:
        if isinstance(debt_to_revenue, (int, float)) and debt_to_revenue is not None and debt_to_revenue <= 0.5:
            return "buena"
        return "aceptable"
    return "débil"


def _comparison_growht_label(result: ResearchResult) -> str:
    """Devuelve una etiqueta legible de crecimiento para la comparación."""
    growth = _find_analysis(result, GROWTH_AGENT_ID)
    revenue_trend = None
    if growth is not None and isinstance(growth.supporting_metrics, dict):
        revenue_trend = growth.supporting_metrics.get("revenue_trend")

    if isinstance(revenue_trend, str):
        trend = revenue_trend.lower()
        if trend == "positive":
            return "positivo"
        if trend == "negative":
            return "débil"
    return "sin tendencia clara"


def _comparison_valuation_label(result: ResearchResult) -> str:
    """Devuelve una etiqueta legible de valoración para la comparación."""
    valuation = _find_analysis(result, VALUATION_AGENT_ID)
    pe = None
    if valuation is not None and isinstance(valuation.supporting_metrics, dict):
        pe = valuation.supporting_metrics.get("price_to_earnings")

    if isinstance(pe, (int, float)) and pe is not None:
        if pe <= 20:
            return "atractivo"
        if pe <= 30:
            return "equilibrado"
        return "caro"
    return "sin P/E"


def _comparison_cash_flow_label(result: ResearchResult) -> str:
    """Devuelve una etiqueta legible de flujo de caja para la comparación."""
    financial_health = _find_analysis(result, FINANCIAL_HEALTH_AGENT_ID)
    free_cash_flow = None
    operating_cash_flow = None
    if financial_health is not None and isinstance(financial_health.supporting_metrics, dict):
        free_cash_flow = financial_health.supporting_metrics.get("free_cash_flow")
        operating_cash_flow = financial_health.supporting_metrics.get("operating_cash_flow")

    if isinstance(free_cash_flow, (int, float)) and free_cash_flow is not None and free_cash_flow > 0:
        if isinstance(operating_cash_flow, (int, float)) and operating_cash_flow is not None and operating_cash_flow > 0:
            return "fuerte"
        return "positivo"
    if isinstance(operating_cash_flow, (int, float)) and operating_cash_flow is not None and operating_cash_flow > 0:
        return "aceptable"
    if isinstance(free_cash_flow, (int, float)) and free_cash_flow is not None and free_cash_flow < 0:
        return "débil"
    return "sin flujo claro"


def _build_comparison_opportunity_lines(results: Sequence[ResearchResult]) -> list[str]:
    """Construye una síntesis comparativa de oportunidades de inversión.

    La sección de comparación no se limita a anidar los reportes
    individuales: además del score cuantitativo, resalta los tiradores
    de decisión clave ya presentes en el `ResearchResult` para cada
    empresa (valoración, crecimiento y calidad).
    """
    lines: list[str] = []
    if not results:
        return lines

    lines.append("## Oportunidades de inversión")
    lines.append("")
    lines.append("**Score cuantitativo**")
    lines.append("")

    for result in results:
        ticker = result.company.ticker
        score_label = _comparison_score_label(result)
        lines.append(f"- {ticker}: {score_label}")

    lines.append("")
    lines.append("**Pistas de comparación**")
    lines.append("")

    for result in results:
        ticker = result.company.ticker
        valuation_label = _comparison_valuation_label(result)
        growth_label = _comparison_growht_label(result)
        quality_label = _comparison_quality_label(result)
        cash_flow_label = _comparison_cash_flow_label(result)
        lines.append(
            f"- {ticker}: Valoración {valuation_label}, Crecimiento {growth_label}, Calidad {quality_label}, Flujo de caja {cash_flow_label}"
        )

    lines.append("")
    return lines


def render_markdown_comparison(
    tickers: Sequence[str], results: Sequence[ResearchResult]
) -> str:
    """Renderiza un reporte de comparación (varias empresas) en Markdown.

    Ver "Reporte de comparación (varias empresas)" en el docstring del
    módulo para la decisión de formato completa: reutiliza
    `render_markdown` para el reporte individual completo de cada
    empresa, anidándolos bajo un único documento de comparación
    (`# Comparación: <tickers>`), con los encabezados de cada reporte
    individual desplazados un nivel (vía `_shift_markdown_headings`) para
    que la jerarquía del documento quede correcta.

    Parameters
    ----------
    tickers:
        Los tickers solicitados para la comparación, en el mismo orden
        recibido (ej. `ComparisonResult.tickers`), usados únicamente
        para el título del documento.
    results:
        Un `ResearchResult` por empresa, en el mismo orden (ej.
        `ComparisonResult.results`), cada uno renderizado íntegramente
        vía `render_markdown` y anidado bajo su propio subtítulo
        (`## Investigación: <ticker>`, ya producido por `render_markdown`
        y desplazado un nivel).

    Returns
    -------
    str
        Texto Markdown del reporte comparativo, terminado en un único
        salto de línea final. Si `results` está vacío, el documento
        contiene únicamente el título de comparación.
    """
    lines: list[str] = []
    lines.append(f"# Comparación: {', '.join(tickers)}")
    lines.append("")

    lines.extend(_build_comparison_opportunity_lines(results))

    for result in results:
        individual_report = render_markdown(result)
        lines.append(_shift_markdown_headings(individual_report))
        lines.append("")

    return "\n".join(lines).rstrip("\n") + "\n"


def _resolve_output_dir(
    output_dir: str | Path | None, config: dict[str, Any] | None
) -> Path:
    if output_dir is not None:
        return Path(output_dir)

    if config is not None:
        cfg = config
    else:
        try:
            cfg = load_config()
        except ConfigError:
            cfg = {}

    configured_path = cfg.get("output", {}).get("output_dir")
    return Path(configured_path or DEFAULT_OUTPUT_DIR)

def save_markdown_report(
    ticker: str,
    content: str,
    *,
    output_dir: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> Path:
    """Guarda el texto Markdown ya renderizado (`render_markdown`) en disco.

    Parameters
    ----------
    ticker:
        Identificador de la empresa investigada (ej. ``"AAPL"``). Se
        normaliza a mayúsculas para el nombre del archivo, mismo criterio
        ya usado por la caché de datos normalizados (ver
        `investmentops.data_layer.cache`).
    content:
        El texto Markdown ya generado (típicamente la salida de
        `render_markdown(result)`), escrito tal cual, sin modificarlo.
    output_dir:
        Ruta al directorio donde guardar el reporte. Si no se indica, se
        resuelve desde `config.local.toml` (sección `[output]`, clave
        `output_dir`, ver CONFIGURATION.md).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco (ver `investmentops.config`).

    Returns
    -------
    Path
        La ruta del archivo `<TICKER>.md` escrito.

    Raises
    ------
    ReportError
        Si el ticker está vacío (o son solo espacios), o si ocurre un
        fallo de E/S al crear el directorio de salida o al escribir el
        archivo.
    ConfigError
        Si `output_dir` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    if not ticker or not ticker.strip():
        raise ReportError("El ticker no puede estar vacío.")

    resolved_dir = _resolve_output_dir(output_dir, config)

    try:
        resolved_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ReportError(
            f"No se pudo crear el directorio de reportes '{resolved_dir}': {exc}"
        ) from exc

    file_path = resolved_dir / f"{ticker.strip().upper()}.md"

    try:
        file_path.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise ReportError(
            f"No se pudo escribir el archivo de reporte '{file_path}': {exc}"
        ) from exc

    return file_path