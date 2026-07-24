# investmentops/data_layer/PORTFOLIO_DATA_REVIEW.md
# Revisión: el histórico no incluye datos de portafolio (Fase 7)

Cubre la tarea "Confirmar que el histórico no incluye datos de
portafolio (posiciones, montos, rendimientos), conforme a `GOALS.md`"
(TASKS.md, Fase 7, "Modelo de histórico").

Esta tarea es de **revisión/documentación**, no de código: audita el
estado actual del sistema (modelos de dominio, caché, decisión de
`HISTORY_MODEL.md`) para confirmar que el histórico de investigaciones
—tal como quedó definido en la tarea anterior de esta misma sección—
respeta la exclusión explícita de `GOALS.md`:

> "No administra portafolios. No hace seguimiento de posiciones,
> rendimientos, aportes, ni rebalanceo."

## Qué se revisó

### 1. Los tres campos ya decididos en `HISTORY_MODEL.md`

`investmentops/data_layer/HISTORY_MODEL.md` (tarea anterior de esta
misma sección) ya fija, explícitamente, los únicos tres campos que
expondrá el histórico: `ticker` (identidad de la empresa), `fecha`
(aproximación a la última investigación) y `análisis ejecutados`
(tipos de datos disponibles, no cifras). Ninguno de los tres es, ni
deriva de, un dato de posición, monto invertido, aporte, rendimiento ni
rebalanceo. El propio documento ya lo deja dicho en su sección "Qué NO
se expone": *"Cualquier dato de portafolio (posiciones, montos,
rendimientos): la caché de datos normalizados nunca ha guardado ese
tipo de información."* Esta tarea confirma esa afirmación revisando el
código real, no solo la documentación de diseño.

### 2. Modelos de dominio que alimentan la caché

Se revisaron los cinco modelos de dominio normalizados que hoy persiste
`investmentops.data_layer.cache` (ver `CACHE.md` y sus extensiones en
Fases 3-5), campo por campo:

| Modelo | Campos | ¿Dato de portafolio? |
|---|---|---|
| `FinancialStatement` (`investmentops/data_layer/financial_statements.py`) | `revenue`, `net_income`, `debt`, `source`, `period_end` | No — cifras de la propia empresa, no del usuario |
| `MarketData` (`investmentops/data_layer/market_data.py`) | `price`, `market_cap`, `multiples`, `source`, `as_of` | No — cotización de mercado, no una posición del usuario |
| `FinancialStatementSeries` (`investmentops/data_layer/financial_statement_series.py`) | `ticker`, `statements: Sequence[FinancialStatement]` | No — serie histórica de la empresa, mismos campos que arriba |
| `News` (`investmentops/data_layer/news.py`) | `title`, `summary`, `source`, `published_at`, `url` | No — contenido editorial, sin relación con posiciones |
| `Comparables`/`PeerComparable` (`investmentops/data_layer/comparables.py`) | `ticker`, `financial_statement`, `market_data` (por par) | No — mismos dos modelos ya revisados, para empresas pares |

Ninguno de los cinco modelos tiene, ni ha tenido en ninguna fase
anterior, un campo como `shares_owned`, `cost_basis`, `quantity`,
`amount_invested`, `return`, `pnl` o equivalente. Esto es coherente con
`ARCHITECTURE.md` ("Fuera de alcance de esta arquitectura"): *"No se
define ningún módulo de ejecución de órdenes ni integración
transaccional con Tyba, Trii u otros brókers."*

### 3. Estructura de la caché (`investmentops/data_layer/cache.py`)

Las cinco secciones que persiste `<TICKER>.json` (`financial_statement`,
`market_data`, `financial_statement_series`, `news`, `comparables`) son,
en cada caso, una serialización directa de los modelos de dominio ya
revisados en el punto 2, más el metadato propio de la caché `cached_at`
(fecha de escritura de esa sección, no un dato financiero). No existe
ninguna sección adicional, presente o prevista, que registre montos
invertidos, cantidad de acciones poseídas, ni rendimiento del usuario.

### 4. Config y modelo de dominio "Empresa"

Se revisó también `Company` (`investmentops/data_layer/domain.py`,
`ticker`/`name`/`sector`/`market`) y `config.local.toml`/
`config.example.toml`: ninguno de los dos contiene, ni tiene una sección
prevista para, datos de portafolio del usuario. La configuración local
solo guarda credenciales de proveedores y preferencias de salida (ver
`CONFIGURATION.md`).

## Conclusión

El histórico, tal como está definido (`HISTORY_MODEL.md`) y tal como lo
respalda el código real (`investmentops.data_layer.cache` y los cinco
modelos de dominio que persiste), **no incluye ningún dato de
portafolio** — ni posiciones, ni montos, ni aportes, ni rendimientos, ni
rebalanceo. Esto es consistente, sin ninguna excepción encontrada, con
la exclusión explícita de `GOALS.md` y con `ARCHITECTURE.md`, "Fuera de
alcance de esta arquitectura".

No se requirió ningún cambio de código para esta tarea: es una
auditoría que confirma un comportamiento ya correcto, documentada aquí
como registro explícito, mismo criterio ya aplicado en
`investmentops/reports/VERDICT_REVIEW.md` (Fase 6).

## Fuera de alcance de esta tarea

- Cualquier cambio de código: no se detectó ningún problema que lo
  requiriera.
- La función de consulta que liste el histórico (tarea separada y
  siguiente de esta misma sección, "Capa de datos" > "Implementar una
  función de consulta que liste las investigaciones previas guardadas
  en caché/histórico").