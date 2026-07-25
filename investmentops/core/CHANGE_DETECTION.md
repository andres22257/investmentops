# investmentops/core/CHANGE_DETECTION.md
# Detección de cambios — qué se considera "cambio relevante" (Fase 9)

Cubre la tarea "Definir qué se considera 'cambio relevante' desde la
última ejecución (ej. nuevas noticias, variación de valoración por
encima de un umbral)" (TASKS.md, Fase 9, "Detección de cambios").

Esta tarea es de **diseño/documentación**, no de código: decide qué
constituye un "cambio relevante" para el MVP de esta fase, antes de
implementar la comparación real (tarea siguiente de esta misma sección,
"Implementar la comparación entre el resultado de investigación actual
y el guardado en el histórico de la ejecución anterior para el mismo
ticker").

## Qué hay disponible para comparar

`investmentops.data_layer.history.get_research_detail` (Fase 7, ya
implementada) expone, para un ticker, los datos normalizados ya
cacheados de la investigación anterior (`ResearchDetail`:
`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables`, cada uno `None` si nunca se cacheó esa sección).
`investigate(ticker, ...)` produce, en cada ejecución nueva, los mismos
tipos de datos normalizados (internamente, antes de invocar a los
agentes de IA) más los `AnalysisResult` interpretados.

## Restricción de partida: la comparación debe basarse en datos normalizados, no en hallazgos de IA

`investmentops/data_layer/HISTORY_MODEL.md` (Fase 7) ya documentó esta
limitación: la caché **no** persiste los `AnalysisResult`/hallazgos que
produce `investigate(...)` (ni el texto interpretado por los agentes de
IA, ni sus `supporting_metrics`), solo los datos normalizados de
*entrada* que se le pasan a esos agentes. Por lo tanto, "qué cambió
desde la última ejecución" no puede compararse a nivel de
interpretación de IA (ej. "el hallazgo de salud financiera dice algo
distinto a la vez anterior"): eso requeriría persistir texto generado
por IA de cada ejecución, algo que el proyecto no hace y que esta tarea
no introduce (sería alcance nuevo, no pedido por `TASKS.md`).

En su lugar, la detección de cambios se define exclusivamente sobre los
**datos normalizados ya cacheados** (`ResearchDetail`) comparados contra
los datos normalizados recién obtenidos en la ejecución actual — mismo
principio ya aplicado en todo el proyecto de no inventar una capacidad
sobre datos que no existen (ver `FINANCIAL_HEALTH_METRICS.md`,
`NEWS_RELEVANCE.md`).

## Decisión: dos criterios de cambio relevante para el MVP

### 1. Nuevas noticias

Una noticia de la investigación actual se considera **nueva** (y por lo
tanto un cambio relevante) si su `url` (identificador único y estable
de cada `News`, ver `investmentops.data_layer.News`) **no aparece** entre
las noticias del `ResearchDetail.news` cacheado de la ejecución
anterior para el mismo ticker.

- Se usa `url` como identificador de comparación (no `title` ni
  `published_at`+`title`): es el único campo de `News` pensado
  explícitamente como referencia única a la noticia original (ver
  `investmentops.data_layer.news`, docstring de `News.url`), mientras
  que dos noticias distintas podrían compartir título o fecha de
  publicación por coincidencia.
- **Si `ResearchDetail.news` es `None`** (nunca se cacheó ninguna
  noticia para este ticker, ej. primera investigación, o se investigó
  sin `news_provider`): no hay base de comparación. Este caso **no** se
  trata como "todas las noticias actuales son nuevas" (eso sería
  inventar una comparación contra un estado que nunca existió, mismo
  principio de "no aproximar con datos que no corresponden" ya aplicado
  en `FINANCIAL_HEALTH_METRICS.md`/`VALUATION_METRICS.md`): se declara
  explícitamente como "sin base para detectar noticias nuevas", tarea
  de ensamblado (implementación futura) a cargo de expresarlo como
  limitación, no como ausencia de cambios.
- Si `ResearchDetail.news == []` (se cacheó una lista vacía: se
  consultó y no había noticias entonces), sí es una base de comparación
  válida: cualquier noticia presente ahora es nueva.

### 2. Variación de valoración por encima de un umbral

Se compara `MarketData.price` (precio de cotización) entre el
`ResearchDetail.market_data` cacheado de la ejecución anterior y el
`MarketData` recién normalizado en la ejecución actual, calculando la
variación relativa:

    price_change = (price_new - price_old) / abs(price_old)

Si `abs(price_change)` supera un **umbral relativo** (por defecto
**5%**, `0.05`), se considera un cambio relevante de valoración.

- **Por qué `price`, no `price_to_earnings`/`price_to_sales`:**
  `MarketData.price` siempre está disponible cuando hay un
  `MarketData` cacheado, mientras que los múltiplos de valoración
  (`ValuationMetrics.price_to_earnings`/`price_to_sales`) pueden ser
  `None` según los datos financieros del periodo (ver
  `VALUATION_METRICS.md`, casos `net_income <= 0`/`revenue == 0`). Usar
  el precio directamente evita depender de una condición adicional
  (que el múltiplo haya sido calculable en ambos momentos) para poder
  detectar el cambio más básico y siempre disponible: cuánto se movió
  la cotización.
- **Umbral por defecto: 5%.** Mismo criterio de "valor por defecto
  razonable, sin caso de uso concreto que justifique uno distinto" ya
  aplicado a `DEFAULT_RELEVANCE_WINDOW_DAYS` (`NEWS_RELEVANCE.md`) y
  `DEFAULT_MAX_AGE` (`CACHE.md`): no es una clave nueva de
  `config.local.toml`, sino un parámetro explícito de la función que
  implemente esta comparación (tarea siguiente), ajustable por quien la
  invoque.
- **Caso `price_old == 0`:** no calculable (división por cero). Mismo
  criterio ya aplicado en todo el proyecto: se declara como "no
  calculable" en vez de lanzar una excepción o aproximar un valor. En la
  práctica no debería ocurrir (un precio de mercado de una empresa
  cotizada no es cero), pero se documenta explícitamente para que la
  implementación no lo pase por alto.
- **Si `ResearchDetail.market_data` es `None`** (nunca se cacheó
  `market_data` para este ticker): no hay base de comparación, mismo
  criterio que para noticias — se declara explícitamente la ausencia de
  base de comparación, no se asume "sin cambio" ni "cambio total".

## Qué queda fuera del MVP de esta tarea

- **Cambios en `FinancialStatement`** (ingresos, beneficio neto, deuda) o
  en `FinancialStatementSeries`: `ROADMAP.md`/`TASKS.md` solo mencionan
  "nuevas noticias" y "variación de valoración" como ejemplos; no hay
  hoy un caso de uso que pida además detectar, por ejemplo, una
  actualización de estados financieros trimestrales. Añadirlo sería
  alcance no pedido por esta tarea. Si en el futuro se determina
  necesario, sería una extensión explícita y posterior de esta
  definición, mismo criterio ya aplicado repetidamente en el proyecto
  (ver `TREND_METRICS.md`, "Aceleración/desaceleración... descartado
  para el MVP").
- **Cambios en `Comparables`** (empresas pares nuevas, cambios en sus
  métricas): mismo motivo — no forma parte de los ejemplos ya dados en
  `TASKS.md`/`ROADMAP.md`, y el motor de comparables todavía ni siquiera
  está conectado al flujo principal de `investigate` (ver
  `investmentops/reports/markdown.py`, "Conectar el motor de comparables
  con investigate()... no forma parte de esta tarea").
- **Cualquier umbral de "relevancia" basado en el propio contenido de la
  noticia** (ej. solo contar como cambio las noticias sobre resultados
  financieros): ya descartado explícitamente en `NEWS_RELEVANCE.md`
  ("sin filtrado temático... el sistema no inventa una señal que no
  existe"), mismo principio aplica aquí.
- **Persistir o mostrar un histórico de variaciones de precio en el
  tiempo** (ej. una serie de "cuánto cambió cada día"): fuera de
  alcance; esta tarea solo compara **dos** puntos (la ejecución anterior
  cacheada vs. la actual), no construye una serie temporal nueva de
  precios (eso ya existe, para ingresos/beneficios, como el motor de
  tendencias de la Fase 3, con una fuente de datos distinta).

## Resumen de la definición

| Criterio                  | Comparación                                              | Umbral/condición                          | Caso sin base de comparación                    |
|----------------------------|-----------------------------------------------------------|---------------------------------------------|----------------------------------------------------|
| Nuevas noticias            | `News.url` actual no presente en `ResearchDetail.news`    | Cualquier URL nueva cuenta como cambio      | `ResearchDetail.news is None` → sin base, no "todo es nuevo" |
| Variación de valoración    | `(price_new - price_old) / abs(price_old)`                 | `abs(price_change) > 0.05` (5%, por defecto) | `ResearchDetail.market_data is None` → sin base; `price_old == 0` → no calculable |

## Fuera de alcance de esta tarea

- La implementación real de la comparación (tarea siguiente, "Implementar
  la comparación entre el resultado de investigación actual y el
  guardado en el histórico de la ejecución anterior para el mismo
  ticker").
- El marcado de qué elementos cambiaron respecto a la ejecución previa
  en una estructura de resultado concreta: tarea separada y siguiente de
  la misma sección.
- La sintaxis del comando "automatizado" y su conexión con esta
  detección de cambios: tareas separadas y posteriores de "Orquestador y
  CLI" en esta misma fase.
- La presentación de "cambios desde la última ejecución" en los reportes
  Markdown/HTML: tareas separadas y posteriores de "Reportes" en esta
  misma fase.