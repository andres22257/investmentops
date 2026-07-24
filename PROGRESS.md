# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "Modelo de watchlist" → "Definir la estructura de almacenamiento
local de la watchlist (lista de tickers, sin datos de portafolio)."
(TASKS.md).

### Qué se implementó

Tarea de diseño/documentación, mismo patrón ya usado en `CACHE.md`/
`HISTORY_MODEL.md`. Se creó `investmentops/data_layer/WATCHLIST_MODEL.md`,
que decide:

- **Formato:** un único archivo JSON, `watchlist.json` (no un archivo
  por ticker como la caché, ya que la watchlist es una lista única
  compartida).
- **Ubicación:** ruta configurable vía nueva sección `[watchlist].path`
  en `config.local.toml`, con `watchlist.json` en la raíz del proyecto
  como valor por defecto, sin versionarse.
- **Estructura:** `{"tickers": [...]}`, un arreglo de tickers
  normalizados a mayúsculas, sin duplicados, preservando el orden de
  inserción, sin ningún campo de frescura ni de portafolio.
- **Confirmación explícita** de que ningún campo se acerca a gestión de
  portafolio (cantidad, precio de compra, fecha, rendimiento), conforme
  a la exclusión de `GOALS.md` y al mismo criterio ya aplicado en
  `PORTFOLIO_DATA_REVIEW.md` (Fase 7).

No se tocó ningún código: es una decisión de diseño, sin implementación
todavía (las funciones de la capa de datos son las tareas siguientes de
esta misma sección).

## Archivos creados o modificados

Creados:
- `investmentops/data_layer/WATCHLIST_MODEL.md`

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "Capa de datos" → "Implementar la función para agregar un ticker
a la watchlist local." (sobre la estructura ya decidida en
`WATCHLIST_MODEL.md`).