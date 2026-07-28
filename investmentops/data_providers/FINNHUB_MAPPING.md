# investmentops/data_providers/FINNHUB_MAPPING.md
# Finnhub — mapeo de endpoints a los tres tipos de datos crudos (Fase 10)

Cubre la tarea "Elegir y documentar el mapeo de endpoints de Finnhub a
los tres tipos de datos crudos que ya combina
`FMPFundamentalsProvider.fetch` (estado de resultados, balance general,
cotización), en un documento nuevo
`investmentops/data_providers/FINNHUB_MAPPING.md`, sin implementar
código todavía" (TASKS.md, Fase 10, "Primer proveedor de datos
fundamentales alternativo (Finnhub)").

Esta tarea es de **diseño/documentación**, no de código: decide qué
endpoints de Finnhub corresponden a cada uno de los tres tipos de datos
crudos que ya combina `FMPFundamentalsProvider.fetch` en un único
`payload` (`income_statement`, `balance_sheet_statement`, `quote`, ver
`investmentops/data_providers/fundamentals.py`), antes de implementar
`FinnhubFundamentalsProvider` (tarea siguiente de esta misma sección).
No se crea todavía `investmentops/data_providers/finnhub.py`, no se
modifica `factory.py`, y no se escribe ninguna prueba en esta tarea.

## Por qué este mapeo importa antes de escribir código

`investmentops.data_layer.normalization.financial_statement_from_raw`/
`market_data_from_raw` (Fase 1) ya asumen una forma concreta de
`payload`: un dict con las claves `"income_statement"`,
`"balance_sheet_statement"` y `"quote"`, cada una una **lista** de
periodos/cotizaciones (el primer elemento es "el más reciente", ver ese
módulo). Para que `FinnhubFundamentalsProvider` sea intercambiable con
`FMPFundamentalsProvider` sin tocar la capa de normalización ni los
agentes de análisis (conforme a `ARCHITECTURE.md`, "Extensibilidad sin
reescritura"), su `payload` debe adoptar exactamente esa misma forma,
aunque los endpoints y campos crudos de Finnhub sean distintos de los de
FMP.

Esta tarea fija ese mapeo de endpoints -> forma esperada, dejando la
traducción campo a campo (`revenue`, `netIncome`, `totalDebt`, `price`,
`marketCap`, `timestamp`, ver más abajo) para la tarea de implementación
siguiente.

## Endpoints de Finnhub relevantes

Finnhub no expone los tres tipos de datos con la misma estructura que
FMP (dos endpoints de estados financieros + un endpoint de cotización):
combina estados financieros en un único endpoint de "reportes", y separa
precio de mercado y capitalización en dos endpoints distintos.

### 1. Estado de resultados y balance general -> `/stock/financials-reported`

Un único endpoint, `GET /stock/financials-reported`, devuelve los
estados financieros reportados por la propia empresa (10-K/10-Q en
EE. UU.), estructurados por periodo. Cada periodo del arreglo `"data"`
trae, entre otros campos, tres bloques:

- `"report"."ic"` (income statement): lista de conceptos línea a línea
  del estado de resultados, cada uno con `"concept"`/`"label"`/`"value"`
  (ej. ingresos totales, utilidad neta).
- `"report"."bs"` (balance sheet): lista equivalente para el balance
  general (ej. activos totales, pasivos totales, deuda).
- `"report"."cf"` (cash flow): flujo de caja, no usado por este proyecto
  hoy (`FinancialStatement` no tiene un campo de flujo de caja).

Parámetros relevantes: `symbol` (ticker), `freq` (`"annual"` |
`"quarterly"`, equivalente a `period` en `FMPFundamentalsProvider`).

**Mapeo:**

| Payload de `FMPFundamentalsProvider` | Endpoint de Finnhub | Campo(s) de origen |
|---|---|---|
| `income_statement` (lista de periodos) | `/stock/financials-reported` | Cada elemento de `"data"`, tomando `"report"."ic"` para extraer ingresos/utilidad neta (ver "Diferencia estructural" abajo) |
| `balance_sheet_statement` (lista de periodos) | `/stock/financials-reported` (mismo endpoint, misma respuesta) | Cada elemento de `"data"`, tomando `"report"."bs"` para extraer deuda total |

Ambas secciones de `payload` (`income_statement`,
`balance_sheet_statement`) provienen de la **misma** llamada HTTP a
Finnhub (a diferencia de FMP, que usa dos endpoints separados): el
cliente concreto hará una única consulta a
`/stock/financials-reported` y construirá ambas listas a partir de la
misma respuesta, una por cada periodo de `"data"`.

### 2. Cotización (precio) -> `/quote`

`GET /quote?symbol=<ticker>` devuelve la cotización más reciente:
`"c"` (precio actual/último cierre), `"h"`/`"l"`/`"o"` (máximo, mínimo,
apertura del día), `"pc"` (cierre anterior) y `"t"` (timestamp Unix en
segundos de la cotización). **No incluye capitalización de mercado.**

### 3. Capitalización de mercado -> `/stock/profile2`

`GET /stock/profile2?symbol=<ticker>` devuelve el perfil de la empresa,
incluyendo `"marketCapitalization"` (capitalización de mercado, en
millones de la moneda de cotización — a diferencia de FMP, que la
entrega en unidades absolutas; la conversión de unidades es
responsabilidad de la tarea de implementación siguiente, no de este
mapeo) junto con otros campos de perfil (nombre, industria, moneda) no
usados por este proyecto hoy.

**Mapeo:**

| Payload de `FMPFundamentalsProvider` | Endpoint(s) de Finnhub | Campo(s) de origen |
|---|---|---|
| `quote` (lista con la cotización más reciente) | `/quote` + `/stock/profile2` (dos llamadas combinadas) | `/quote`: `"c"` (precio), `"t"` (timestamp); `/stock/profile2`: `"marketCapitalization"` |

A diferencia de `income_statement`/`balance_sheet_statement` (una sola
llamada), `quote` requiere **dos** llamadas HTTP a Finnhub, combinadas
por el cliente concreto en un único elemento de la lista `"quote"` del
`payload` (mismo criterio que ya usa `FMPFundamentalsProvider.fetch`
para combinar tres endpoints propios en un único `payload`).

## Diferencia estructural: FMP entrega campos con nombre fijo, Finnhub entrega conceptos por línea

FMP ya entrega, para `income-statement`/`balance-sheet-statement`,
campos con nombre fijo y estable (`"revenue"`, `"netIncome"`,
`"totalDebt"`), que `financial_statement_from_raw` lee directamente por
clave. Finnhub, en cambio, entrega `"ic"`/`"bs"` como una **lista de
conceptos** (cada uno con su propio `"concept"`/`"label"`/`"value"`,
sin una clave fija por concepto), ya que el formato es el de un reporte
XBRL/10-K reestructurado, no una tabla de columnas fijas.

Esto significa que el cliente concreto de Finnhub (tarea de
implementación siguiente) deberá **buscar dentro de la lista** de
conceptos el ítem correspondiente a ingresos totales, utilidad neta y
deuda total (por `"concept"`/`"label"`, ej. `"Revenues"`,
`"NetIncomeLoss"`, `"Liabilities"` u otro identificador equivalente
según la taxonomía usada por la empresa reportante), en vez de leer una
clave fija — a diferencia de `FMPFundamentalsProvider.fetch`, que sí lee
`"revenue"`/`"netIncome"`/`"totalDebt"` directamente. Esta tarea de
mapeo **no** fija todavía los identificadores de concepto exactos a
buscar (pueden variar entre empresas/taxonomías): decidir esa búsqueda
concreta —y cómo manejar el caso en que el concepto no aparezca para una
empresa dada— es parte de la tarea de implementación siguiente, no de
esta.

De todas formas, el `payload["income_statement"]`/
`payload["balance_sheet_statement"]` que construya el cliente concreto
de Finnhub deberá exponer, para cada periodo, los mismos campos con
nombre fijo ya esperados por `financial_statement_from_raw`
(`"revenue"`, `"netIncome"`, `"totalDebt"`, `"date"`): es
responsabilidad del cliente **traducir** de la estructura de conceptos
de Finnhub a esa forma fija, no de la capa de normalización adaptarse a
un formato nuevo.

## Resumen del mapeo

| Tipo de dato crudo (payload) | Endpoint(s) de Finnhub | Notas |
|---|---|---|
| `income_statement` | `/stock/financials-reported` (`"report"."ic"`) | Requiere traducir conceptos por línea a `"revenue"`/`"netIncome"` con nombre fijo |
| `balance_sheet_statement` | `/stock/financials-reported` (`"report"."bs"`, misma llamada) | Requiere traducir conceptos por línea a `"totalDebt"` con nombre fijo |
| `quote` | `/quote` + `/stock/profile2` (dos llamadas) | Combina precio (`/quote`) y capitalización (`/stock/profile2`) en un único elemento |

## Fuera de alcance de esta tarea

- Implementar `FinnhubFundamentalsProvider` (tarea siguiente de esta
  misma sección, ver TASKS.md): la traducción real de conceptos por
  línea a campos con nombre fijo, el manejo de errores (red,
  autenticación, ticker inexistente, concepto no encontrado), la
  conversión de unidades de `marketCapitalization`, y la construcción
  final de `RawProviderData`.
- Registrar `"finnhub"` en `investmentops/data_providers/factory.py`:
  tarea separada y posterior de la misma sección.
- Determinar si Finnhub soporta series históricas (`fetch_historical`)
  de forma nativa sobre `/stock/financials-reported` (que ya admite
  varios periodos vía `freq`): tarea separada, explícitamente
  desglosada más adelante en esta misma sección de `TASKS.md`
  ("Confirmar... si `FinnhubFundamentalsProvider` soporta series
  históricas").
- Cualquier sección de configuración nueva (`[data_providers.
  fundamentals_finnhub]` o el nombre que se decida) en
  `config.example.toml`/`CONFIGURATION.md`: se agregará como parte de la
  tarea de implementación del cliente concreto, no de este mapeo.
- Noticias o comparables vía Finnhub: fuera de alcance de toda la Fase
  10 (ver TASKS.md, "Fuera de alcance de esta fase").