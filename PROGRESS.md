# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Implementar ese comando, reutilizando el orquestador
existente para cada ticker de la lista." (TASKS.md). Con esta tarea se
completa la Fase 8 en su totalidad (Modelo, Capa de datos, CLI).

### Qué se implementó

Sobre la sintaxis ya fijada en `investmentops/cli/WATCHLIST_RUN_CLI.md`:

- **`WatchlistRunResult`/`run_watchlist`** en
  `investmentops/core/orchestrator.py`: `run_watchlist(...)` reutiliza
  `list_watchlist` (Fase 8, "Capa de datos", sin modificarla) para
  obtener los tickers actuales de la watchlist, e
  `investigate_and_generate_reports` (Fase 2, sin modificarla) para
  cada uno, en el mismo orden, agregando los resultados en un
  `WatchlistRunResult` (`tickers`, `results`, `report_paths`).
  Conforme a `ROADMAP.md`, Fase 8 ("re-investigar de una sola vez todas
  las empresas de la watchlist y generar sus reportes"), el comando
  **siempre genera reportes** (ambos formatos por defecto, propagable
  vía el parámetro `formats`, sin ningún flag para omitirlos). Un
  ticker con fallos parciales no detiene la re-investigación de los
  demás, mismo criterio ya aplicado por `compare` (Fase 5).
- **Acción `run`** agregada al mismo `watchlist_subparsers` ya usado
  por `add`/`remove`/`list` (`build_parser`, sin argumentos, mismo
  criterio ya usado por `watchlist list`), sin modificar las tres
  acciones existentes.
- **`dispatch`** reconoce `args.watchlist_action == "run"` e invoca
  `run_watchlist(config=config, provider=provider,
  output_dir=output_dir)`, devolviendo el `WatchlistRunResult` tal cual.
- **`format_watchlist_run_result`** en `investmentops/cli/__init__.py`:
  indica explícitamente si la watchlist está vacía; en caso contrario,
  reutiliza `format_research_result` (sin modificarla) para el
  contenido de cada empresa, agregando las rutas de sus reportes
  generados y un separador visual entre empresas.
- **`investmentops/__main__.py`** (`main()`): dentro de
  `args.command == "watchlist"`, ahora distingue
  `args.watchlist_action == "run"` (imprime
  `format_watchlist_run_result(...)`) de `"add"`/`"remove"`/`"list"`
  (imprimen `format_watchlist(...)`, sin cambios).

No se modificó `list_watchlist`, `investigate`,
`investigate_and_generate_reports`, `compare`, ni ninguna otra pieza ya
existente del orquestador o de la capa de datos: cambio puramente
aditivo.

## Archivos creados o modificados

Modificados:
- `investmentops/core/orchestrator.py` (nuevo import
  `list_watchlist`; nuevo dataclass `WatchlistRunResult` y función
  `run_watchlist` al final del archivo)
- `investmentops/cli/__init__.py` (nuevos imports `WatchlistRunResult`/
  `run_watchlist`; acción `run` en `build_parser`; rama `"run"` en
  `dispatch`; nueva función `format_watchlist_run_result`)
- `investmentops/__main__.py` (import de `format_watchlist_run_result`;
  `main()` distingue `args.watchlist_action` dentro de `"watchlist"`)
- `TASKS.md` (una tarea marcada como completada; Fase 8 completa)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Automatización diaria" → "Definir el mecanismo local a usar
para programar la ejecución (scheduler del sistema operativo), sin
introducir un servidor." (primera tarea pendiente de esa fase, de
diseño/documentación).