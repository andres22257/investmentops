# investmentops/data_layer/WATCHLIST_MODEL.md
# Watchlist — estructura de almacenamiento local (Fase 8)

Cubre la tarea "Definir la estructura de almacenamiento local de la
watchlist (lista de tickers, sin datos de portafolio)" (TASKS.md, Fase
8, "Modelo de watchlist").

Esta tarea es de **diseño/documentación**, no de código: decide el
formato, la ubicación y la estructura del archivo que persistirá la
watchlist local, antes de implementar las funciones de la capa de datos
(tareas siguientes de esta misma sección: agregar, quitar, listar) y los
comandos de CLI correspondientes.

## Qué es la watchlist (y qué NO es)

`GOALS.md` excluye explícitamente la gestión de portafolio: *"No
administra portafolios. No hace seguimiento de posiciones, rendimientos,
aportes, ni rebalanceo."* `ROADMAP.md`, Fase 8, ya lo deja claro: la
watchlist es una lista de **empresas de interés** para poder
re-investigarlas de una sola vez (Fase 8) o de forma automatizada (Fase
9) — no un registro de qué se compró, cuánto, ni cuándo.

Por lo tanto, la watchlist es, deliberadamente, la estructura más simple
posible: **una lista de tickers**, sin ningún campo adicional que pueda
interpretarse como dato de portafolio (cantidad de acciones, precio de
compra, fecha de adquisición, monto invertido, rendimiento). Mismo
criterio de "no inventar un dato que no corresponde" ya aplicado
repetidamente en el proyecto (ver `FINANCIAL_HEALTH_METRICS.md`,
`PORTFOLIO_DATA_REVIEW.md`).

## Decisión: un único archivo JSON, `watchlist.json`

A diferencia de la caché de datos normalizados (`investmentops.data_layer.cache`,
ver `CACHE.md`), que usa **un archivo por ticker** porque cada ticker
tiene su propio conjunto de datos normalizados independientes, la
watchlist es **una única lista** compartida por todo el sistema (no hay
"una watchlist por empresa"). Por eso se elige un **único archivo**,
`watchlist.json`, en vez de replicar el patrón de archivo-por-ticker.

Motivos para el formato JSON (mismo criterio ya aplicado en `CACHE.md`
para la caché y en `CONFIGURATION.md` para la configuración):

- **Sin dependencias nuevas.** `json` es parte de la librería estándar
  de Python.
- **Legible y depurable.** Un archivo de texto simple, inspeccionable
  directamente sin herramientas adicionales.
- **Consistente con el resto del proyecto.** Toda la persistencia local
  ya usada (caché de datos normalizados) es JSON; introducir un formato
  distinto (ej. CSV, TOML) para la watchlist no aportaría ninguna
  ventaja y rompería la uniformidad ya establecida.

## Ubicación

- **Ruta configurable**, siguiendo el mismo patrón ya usado por
  `[cache].path` y `[output].output_dir` (ver `CONFIGURATION.md`): una
  nueva sección `[watchlist]` en `config.local.toml`/`config.example.toml`,
  con la clave `path`.
- **Valor por defecto:** `watchlist.json`, en la raíz del proyecto (no
  dentro de `.investmentops_cache/`, ya excluido de git): la watchlist no
  es un dato normalizado derivado de un proveedor externo (que sí podría
  regenerarse borrando la caché), sino una lista de interés del usuario
  que debe persistir independientemente de que la caché se limpie. Por
  la misma razón que `config.local.toml`, este archivo **no se
  versiona**: se agregará el patrón `watchlist.json` al `.gitignore` en
  la tarea de implementación siguiente (fuera de alcance de esta tarea
  de diseño).

## Estructura del archivo

```json
{
  "tickers": ["AAPL", "MSFT", "ECOPETROL.CL"]
}
```

- Un único objeto con la clave `"tickers"`, cuyo valor es un arreglo de
  cadenas de texto (los tickers), sin ningún campo adicional. No hay
  `"cached_at"` ni ningún otro metadato: a diferencia de la caché de
  datos normalizados (que necesita saber "qué tan reciente" es un dato
  para decidir si refrescarlo), la watchlist no tiene una noción de
  frescura — es simplemente la lista vigente de empresas de interés del
  usuario en este momento.
- **Normalización:** cada ticker se guarda normalizado a mayúsculas,
  mismo criterio ya usado en toda la capa de datos (`FMPFundamentalsProvider.fetch`,
  `investmentops.data_layer.cache`) para que "AAPL" y "aapl" no se
  traten como dos entradas distintas.
- **Sin duplicados:** la estructura no admite el mismo ticker repetido
  dos veces (la función de "agregar", tarea siguiente, deberá ser
  idempotente: agregar un ticker ya presente no debe duplicarlo).
- **Orden:** se preserva el orden de inserción (no se reordena
  alfabéticamente), para que el usuario controle en qué orden aparecen
  sus empresas de interés — mismo criterio de "no imponer un orden que
  el usuario no pidió" ya aplicado en `COMPARABLES_PROVIDER.md` ("la
  lista de pares... se usa tal cual la entrega FMP").
- **Watchlist vacía:** `{"tickers": []}` es un estado válido (el usuario
  no tiene ninguna empresa marcada todavía), no un error. Si el archivo
  no existe todavía (primera vez que se usa el sistema), se trata de la
  misma forma que una watchlist vacía, sin necesidad de crear el archivo
  hasta la primera escritura.

## Qué se deja fuera deliberadamente

- **Cualquier dato de portafolio** (cantidad de acciones, precio de
  compra, fecha de adquisición, monto invertido, rendimiento): confirmado
  como fuera de alcance por `GOALS.md` y ya auditado en
  `PORTFOLIO_DATA_REVIEW.md` para el histórico; el mismo principio aplica
  aquí con más razón, ya que la watchlist es la estructura con más riesgo
  de "deslizarse" hacia gestión de portafolio si no se limita
  explícitamente.
- **Metadatos de cuándo se agregó cada ticker:** no hay hoy un caso de
  uso concreto que lo requiera (ej. ordenar por fecha de interés). Si en
  el futuro se necesita, sería una extensión explícita y posterior, no
  algo que deba anticiparse aquí (mismo criterio de "no sobre-diseñar
  antes de tener el caso de uso real" ya aplicado repetidamente en el
  proyecto, ver `investmentops/data_layer/market_data.py`).
- **Cualquier dato normalizado de la empresa** (nombre, sector, cifras
  financieras): la watchlist solo guarda el identificador (`ticker`); el
  resto de la información ya se obtiene, cuando se re-investiga, a través
  del pipeline existente (`fetch_and_normalize`, `investigate`).

## Fuera de alcance de esta tarea

- Las funciones de la capa de datos para agregar/quitar/listar tickers
  de la watchlist: tareas separadas y siguientes de esta misma sección
  ("Capa de datos").
- La sintaxis y los comandos de CLI: tareas separadas y posteriores de
  la sección "CLI" de esta misma fase.
- Actualizar `config.example.toml`/`CONFIGURATION.md` con la nueva
  sección `[watchlist]`, y agregar `watchlist.json` al `.gitignore`: se
  harán como parte de la tarea de implementación siguiente ("Implementar
  la función para agregar un ticker a la watchlist local"), no de esta
  decisión de diseño.
- El comando para re-investigar toda la watchlist de una sola vez (Fase
  8, sección "CLI") y la detección de cambios (Fase 9): tareas separadas
  y posteriores.