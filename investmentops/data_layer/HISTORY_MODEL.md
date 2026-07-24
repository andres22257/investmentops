# investmentops/data_layer/HISTORY_MODEL.md
# Modelo de histórico — campos expuestos al usuario (Fase 7)

Cubre la tarea "Definir qué campos del histórico ya guardado (desde la
capa de normalización/caché) se expondrán al usuario (empresa, fecha,
análisis ejecutados)" (TASKS.md, Fase 7, "Modelo de histórico").

Esta tarea es de **diseño/documentación**, no de código: decide qué
campos del histórico ya persistido por la capa de caché
(`investmentops.data_layer.cache`, ver `CACHE.md`) se expondrán al
usuario a través del futuro comando de listado (TASKS.md, Fase 7, "CLI"
> "Implementar el comando de listado"), antes de implementar la función
de consulta (tarea siguiente de esta misma sección, "Implementar una
función de consulta que liste las investigaciones previas guardadas en
caché/histórico").

## Qué hay disponible hoy en la caché

Conforme a `investmentops/data_layer/CACHE.md` (Fase 1) y sus extensiones
en Fases 3-5: existe **un archivo JSON por ticker**
(`<cache_path>/<TICKER>.json`), con hasta cinco secciones posibles —
`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables` — cada una con su propio campo `cached_at` (fecha
y hora, UTC, ISO 8601, en que se escribió *esa sección concreta*). El
ticker en sí no está duplicado dentro del JSON: se identifica por el
nombre del archivo.

No existe hoy ningún índice ni archivo adicional que liste "qué tickers
tienen algo cacheado": esa función de consulta es, precisamente, la
tarea siguiente de esta misma sección (deberá recorrer el directorio de
caché, ver "Fuera de alcance" más abajo).

## Limitación importante: la caché no guarda resultados de análisis (hallazgos de IA)

La capa de caché persiste **datos normalizados de entrada** para los
agentes de análisis (`FinancialStatement`, `MarketData`,
`FinancialStatementSeries`, `News`, `Comparables`), no los
`AnalysisResult`/`ResearchResult` que produce `investigate(...)`
(hallazgos, métricas de soporte, limitaciones, procedencia de IA). Esos
resultados se generan en memoria en cada llamada a `investigate` y solo
persisten, si el usuario pidió `--format`, como archivos de reporte
(`<TICKER>.md`/`<TICKER>.html` en `[output].output_dir`) — y estos se
**sobrescriben** en cada investigación nueva del mismo ticker (ver
`save_markdown_report`/`save_html_report`, "sobrescribe por completo
cualquier contenido previo... no hay evidencia todavía de un caso de uso
que requiera versionado").

Esto significa que, a partir de la caché de datos normalizados, no es
posible reconstruir con precisión "qué agentes de análisis se
ejecutaron con éxito" en una investigación pasada (ej. si el agente de
valoración falló por un `AIProviderError` mientras salud financiera sí
completó su análisis, ver `ResearchFailure`). Lo que sí es reconstruible
es **qué tipos de datos se obtuvieron y normalizaron** para ese ticker,
que es una aproximación razonable pero no idéntica a "qué análisis se
ejecutaron" — se documenta aquí explícitamente esta distinción, en vez
de presentarla como si fuera equivalente.

## Decisión: tres campos, derivados de lo que la caché ya registra por ticker

1. **Empresa (`ticker`)**: el identificador de la empresa, tomado del
   nombre del archivo `<TICKER>.json` (ya normalizado a mayúsculas por
   `save_*`/`load_*`, ver `CACHE.md`). No requiere ningún dato nuevo.

2. **Fecha**: el `cached_at` **más reciente** entre todas las secciones
   presentes en el archivo de ese ticker (es decir, la última vez que se
   obtuvo *cualquier* dato para esa empresa). Se elige el máximo, y no
   una lista de fechas por sección, porque el propósito de esta fecha es
   responder "¿cuándo fue la última vez que investigué esta empresa?",
   una pregunta única, no un desglose por tipo de dato. Se documenta
   explícitamente que esta fecha es una **aproximación** a
   `ResearchResult.generated_at` de la última investigación (que no se
   persiste en ningún lugar): puede no coincidir exactamente si, por
   ejemplo, la investigación completó su ensamblado unos segundos
   después de la última consulta a un proveedor.

3. **Análisis ejecutados** (interpretado, dada la limitación de arriba,
   como **tipos de datos disponibles** para esa empresa): la lista de
   secciones presentes en el archivo (`financial_statement`,
   `market_data`, `financial_statement_series`, `news`, `comparables`),
   traducida a una etiqueta legible para el usuario (ej. "datos
   fundamentales", "datos de mercado", "serie histórica", "noticias",
   "comparables"). Esto le indica al usuario qué información ya se
   obtuvo para esa empresa, sin afirmar que un agente de IA concreto
   completó su interpretación sobre esos datos — mismo criterio de "no
   inventar un dato que no está disponible" ya aplicado en todo el
   proyecto (ver `FINANCIAL_HEALTH_METRICS.md`, `NEWS_RELEVANCE.md`,
   etc.).

Ningún campo adicional (ej. cifras concretas de `revenue`/`price`, o el
texto de `findings`) se expone en el histórico: esta tarea define
únicamente el **listado** (empresa, fecha, tipos de datos disponibles);
recuperar el **detalle completo** de una investigación anterior sin
volver a ejecutarla es la tarea separada y posterior de esta misma
sección ("Implementar una función que recupere el detalle de una
investigación previa específica").

## Qué NO se expone (relevante también para la tarea siguiente de esta sección)

- Ninguna cifra financiera cruda ni interpretación de IA (ver "Qué hay
  disponible" arriba): el listado es deliberadamente ligero (empresa +
  fecha + tipos de datos), no un resumen del contenido de cada sección.
- El campo interno `cached_at` de cada sección individual no se expone
  tal cual (solo su máximo, ver punto 2); mostrar las cinco fechas por
  separado sería ruido para una vista de listado.
- Cualquier dato de portafolio (posiciones, montos, rendimientos): la
  caché de datos normalizados nunca ha guardado ese tipo de información
  (no existe ningún campo de esa naturaleza en `FinancialStatement`,
  `MarketData`, `FinancialStatementSeries`, `News` ni `Comparables`).
  Confirmar esto explícitamente contra `GOALS.md` es la tarea separada y
  siguiente de esta misma sección ("Confirmar que el histórico no
  incluye datos de portafolio..."), no de esta.

## Fuera de alcance de esta tarea

- La función de consulta que recorra el directorio de caché y liste
  estos tres campos por ticker: tarea separada y siguiente de esta misma
  sección ("Implementar una función de consulta que liste las
  investigaciones previas guardadas en caché/histórico").
- La función que recupere el detalle completo de una investigación
  anterior: tarea separada y posterior de la misma sección.
- Confirmar la ausencia de datos de portafolio: tarea separada,
  inmediatamente siguiente en `TASKS.md` (ver arriba).
- La sintaxis y el comando de CLI para exponer este listado al usuario:
  tareas separadas y posteriores de la sección "CLI" de esta misma fase.